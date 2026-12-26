"""Import the released models and map using the stock Unreal editor commandlet.

Everything binary that the game shows is generated here and never committed. Add "onlyMaterials": true to
art-request.json to rebuild only the generated materials over a finished import. That takes minutes instead
of an hour and keeps every imported texture, mesh and material instance.

Weather: WeatherSurface.ush holds the shared functions and is pasted above the shader nodes that call it.
- Materials remember the identity of each shared weather value, so an existing collection is kept and updated.
- Metal allows 16 samplers and the ground uses them all. Weather reads its two pictures without a sampler.
- Rain, snow and bolts are drawn after depth of field, because the mist is drawn before it and would hide them.
"""

import functools
import json
import math
from pathlib import Path

import unreal

PRESENTATION = "/Game/CurrentArt/Presentation"

# The shared weather values, in centimetres unless noted. The defaults are a dry day with the usual breeze, so
# a surface looks as it did before weather until the game writes the first reading.
# Contract: docs/projects/weather-tech-design.md#shared-shader-values
WEATHER_VALUES = {
    "Sky": (0, 0, 0, 0),                # Rain, snowfall, fog, storm.
    "Ground": (0, 0, 0, 0),             # Wetness, snow cover, snow depth, puddle level.
    "Wind": (-.574, -.819, 1.5, 0),     # Direction blown towards, metres a second, gustiness.
    "Gust": (0, 0, 0, 1),               # Travel, clock in seconds, motion.
    "ShelterArea": (0, 0, 0, 0),        # Corner, 1 / size, valid.
    "ShelterSpan": (0, -1, 6.25, 1),    # Height looked down from, direction, texel, clock running.
    "TrailArea": (0, 0, 0, 0),          # Centre, 1 / size, valid.
    "Plaster": (1, 0, 0, 0),            # Remembered blizzard wind direction (xy) and windward snow share (z).
}
# Every weather node starts with this line and takes these seven values as inputs.
AIR = "FOLAir Air = { Sky, Ground, Wind, Gust, ShelterArea, ShelterSpan, Plaster };\n"
AIR_VALUES = ("Sky", "Ground", "Wind", "Gust", "ShelterArea", "ShelterSpan", "Plaster")

# The scans without transparency store the empty space around a plant as black. This is 0 there and 1 on the plant.
SCAN_EDGE = "smoothstep(.006,.022,max(albedo.r,max(albedo.g,albedo.b)))"

# Set while only materials are rebuilt. Imported textures are then used as they are.
materials_only = False


def import_assets(source, destination, options=None):
    task = unreal.AssetImportTask()
    task.filename = str(source)
    task.destination_path = destination
    task.automated = True
    task.save = True
    if options:
        task.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return task.get_objects()


def prepare_material_usage(slots, usage):
    """Enable and save shader usage for the materials bound to this imported mesh."""
    editor = unreal.MaterialEditingLibrary
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    for slot in slots:
        material = slot.get_editor_property("material_interface")
        if not material or editor.has_material_usage(material, usage):
            continue
        # Keep usage on the imported instance instead of changing its shared glTF parent.
        if isinstance(material, unreal.MaterialInstanceConstant):
            editor.set_material_usage_override(material, usage, True, True)
        elif isinstance(material, unreal.Material):
            editor.set_base_material_usage(material, usage, True)
        if not editor.has_material_usage(material, usage) or not assets.save_loaded_asset(material):
            raise RuntimeError(f"Could not save {usage} for {material.get_path_name()}.")


def keep_source_detail(mesh):
    # Interchange can enable Nanite even when the project disables it. Its
    # fallback lost small disconnected pieces on Metal SM5, including twigs.
    editor = unreal.get_default_object(unreal.StaticMeshEditorSubsystem)
    settings = editor.get_nanite_settings(mesh)
    if settings.get_editor_property("enabled"):
        settings.set_editor_property("enabled", False)
        editor.set_nanite_settings(mesh, settings, True)


def scan_cutout_material():
    """Lit cutout for gatherable plants made from the grass scan. Its parameters carry the glTF names."""
    material = new_material("ScanCutout")
    material.set_editor_property("two_sided", True)
    choose(material, "blend_mode", "BLEND_Masked")
    picture = unreal.MaterialEditingLibrary.create_material_expression(
        material, unreal.MaterialExpressionTextureSampleParameter2D)
    picture.set_editor_property("parameter_name", "BaseColorTexture")
    picture.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    # The picture's smaller copies mix the black padding into the thin parts, so give those the plant's own brightness.
    albedo = shader_node(material, "return albedo * max(1, .08 / max(max(albedo.r, albedo.g), max(albedo.b, .001)));",
                         {"albedo": (picture, "RGB")}, library=())
    attach(shader_node(material, f"return {SCAN_EDGE};", {"albedo": (picture, "RGB")}, returns=1, library=()),
           "", "OPACITY_MASK")
    scalar = unreal.MaterialExpressionScalarParameter
    rough = parameter(material, scalar, "RoughnessFactor", .9)
    spec = shader_node(material, "return .5 * factor;", {"factor": parameter(material, scalar, "SpecularFactor", 1)},
                       returns=1, library=())
    node = lambda kind: unreal.MaterialEditingLibrary.create_material_expression(material, kind)
    weather = shader_node(material, AIR + """
        FOLSurface S = { paint, up, rough, spec, 1 };
        float Open = OLOpenSky(Heights, Air, pos, up);
        FOLAir Local = Air;
        Local.Ground.rg *= Open;
        Local.Ground.b *= Open;
        OLLeafWeather(S, Local, float3(max(0, pos.z - OLRoofHeight(Heights, Air.ShelterArea, Air.ShelterSpan, pos.xy)), 1, 0), .75);
        FinalRough = S.Rough;
        FinalSpec = S.Spec;
        return S.Color;
    """, {"paint": albedo, "up": node(unreal.MaterialExpressionPixelNormalWS), "rough": rough, "spec": spec,
          "pos": node(unreal.MaterialExpressionWorldPosition), **weather_inputs(material, Heights="ShelterHeight")},
        outputs={"FinalRough": 1, "FinalSpec": 1})
    for output, prop in (("", "BASE_COLOR"), ("FinalRough", "ROUGHNESS"), ("FinalSpec", "SPECULAR")):
        attach(weather, output, prop)
    save_compiled_material(material)
    return material


def contact_leaf_material():
    """Lit masked leaf shader for gatherable bushes, ferns and contact saplings with full rain/snow weather."""
    material = new_material("ContactLeaf")
    material.set_editor_property("two_sided", True)
    choose(material, "blend_mode", "BLEND_Masked")
    material.set_editor_property(
        "shading_model",
        next(getattr(unreal.MaterialShadingModel, key) for key in dir(unreal.MaterialShadingModel)
             if key.endswith("_FOLIAGE")),
    )
    node = lambda kind: unreal.MaterialEditingLibrary.create_material_expression(material, kind)
    picture = node(unreal.MaterialExpressionTextureSampleParameter2D)
    picture.set_editor_property("parameter_name", "BaseColorTexture")
    picture.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    normal = node(unreal.MaterialExpressionTextureSampleParameter2D)
    normal.set_editor_property("parameter_name", "NormalTexture")
    normal.set_editor_property("texture", unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"))
    normal.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    attach(normal, "RGB", "NORMAL")
    attach(picture, "A", "OPACITY_MASK")
    tint = parameter(material, unreal.MaterialExpressionVectorParameter, "BaseColorFactor", unreal.LinearColor(1, 1, 1, 1))
    rough = parameter(material, unreal.MaterialExpressionScalarParameter, "RoughnessFactor", .75)
    spec = parameter(material, unreal.MaterialExpressionScalarParameter, "SpecularFactor", .5)
    weather = shader_node(material, AIR + """
        FOLSurface S = { paint * tint.rgb, up, rough, .5 * spec, 1 };
        float Open = OLOpenSky(Heights, Air, pos, up);
        FOLAir Local = Air;
        Local.Ground.rg *= Open;
        Local.Ground.b *= Open;
        float Above = max(0, pos.z - OLRoofHeight(Heights, Air.ShelterArea, Air.ShelterSpan, pos.xy));
        // Bushes & saplings stand above ground snow; only low fronds near the soil get buried.
        float through = OLLeafWeather(S, Local, float3(Above, 1 - smoothstep(45., 110., Above), 0), saturate(Above / 90.));
        FinalRough = S.Rough;
        FinalSpec = S.Spec;
        Transmitted = S.Color * (.75 * through);
        return S.Color;
    """, {"paint": (picture, "RGB"), "tint": tint, "up": node(unreal.MaterialExpressionPixelNormalWS),
          "rough": rough, "spec": spec, "pos": node(unreal.MaterialExpressionWorldPosition),
          **weather_inputs(material, Heights="ShelterHeight")},
        outputs={"FinalRough": 1, "FinalSpec": 1, "Transmitted": 3})
    for output, prop in (("", "BASE_COLOR"), ("FinalRough", "ROUGHNESS"), ("FinalSpec", "SPECULAR"),
                         ("Transmitted", "SUBSURFACE_COLOR")):
        attach(weather, output, prop)
    save_compiled_material(material)
    return material


def weather_contact_leaves(mesh, leaf_master):
    """Wrap masked glTF foliage slots on static contacts (berry bushes, shrubs, ferns, saplings) onto ContactLeaf
    so rain and snow settle on leaves cleanly without translucent overlay filling alpha gaps."""
    editor = unreal.MaterialEditingLibrary
    home = mesh.get_path_name().split("/StaticMeshes/")[0]
    changed = False
    for slot, entry in enumerate(mesh.get_editor_property("static_materials")):
        current = entry.get_editor_property("material_interface")
        if not current or current.get_blend_mode() != unreal.BlendMode.BLEND_MASKED:
            continue
        base = current.get_base_material() if hasattr(current, "get_base_material") else current
        if base and base.get_name() in ("ScanCutout", "ContactLeaf"):
            continue
        if not isinstance(current, unreal.MaterialInstance):
            continue
        picture = editor.get_material_instance_texture_parameter_value(current, "BaseColorTexture")
        if not picture:
            continue
        slot_name = str(entry.get_editor_property("imported_material_slot_name")) or current.get_name()
        name = f"{slot_name}_leaf"
        instance = stored_asset(f"{home}/Materials/{name}") or unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, f"{home}/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        editor.set_material_instance_parent(instance, leaf_master)
        editor.set_material_instance_texture_parameter_value(instance, "BaseColorTexture", picture)
        normal = editor.get_material_instance_texture_parameter_value(current, "NormalTexture")
        if normal:
            editor.set_material_instance_texture_parameter_value(instance, "NormalTexture", normal)
        for factor in ("RoughnessFactor", "SpecularFactor"):
            val = editor.get_material_instance_scalar_parameter_value(current, factor)
            if val is not None and val > 0:
                editor.set_material_instance_scalar_parameter_value(instance, factor, val)
        tint = editor.get_material_instance_vector_parameter_value(current, "BaseColorFactor")
        if tint is not None and (tint.r > 0 or tint.g > 0 or tint.b > 0):
            editor.set_material_instance_vector_parameter_value(instance, "BaseColorFactor", tint)
        cutoff = current.get_opacity_mask_clip_value() if hasattr(current, "get_opacity_mask_clip_value") else .5
        overrides = instance.get_editor_property("base_property_overrides")
        overrides.set_editor_property("override_opacity_mask_clip_value", True)
        overrides.set_editor_property("opacity_mask_clip_value", max(.33, float(cutoff)))
        instance.set_editor_property("base_property_overrides", overrides)
        editor.update_material_instance(instance)
        if not unreal.EditorAssetLibrary.save_loaded_asset(instance, False):
            raise RuntimeError(f"Could not save contact leaf material {instance.get_path_name()}.")
        mesh.set_material(slot, instance)
        changed = True
        unreal.log(f"Contact leaf weather on {mesh.get_name()} slot {slot} ({slot_name}): picture {picture.get_name()}")
    if changed and not unreal.EditorAssetLibrary.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Could not save contact leaf bindings on {mesh.get_path_name()}.")


def cut_out_grass_scan(mesh, cutout):
    """The grass scan has black padding and no transparency, and its source asks for a see-through material. That
    showed the padding as black, and it is drawn after the mist, so the plants stood out of any fog."""
    editor = unreal.MaterialEditingLibrary
    scan = "grass_medium_01"
    home = mesh.get_path_name().split("/StaticMeshes/")[0]
    imported = stored_asset(f"{home}/Materials/{scan}")
    if not imported:
        return
    slots = [slot for slot, entry in enumerate(mesh.get_editor_property("static_materials"))
             if str(entry.get_editor_property("imported_material_slot_name")) == scan]
    picture = editor.get_material_instance_texture_parameter_value(imported, "BaseColorTexture")
    if not slots or not picture or not picture.get_path_name().startswith(home):
        raise RuntimeError(f"The grass scan's material slot or picture is missing from {home}.")
    name = f"{scan}_cutout"
    instance = stored_asset(f"{home}/Materials/{name}") or unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, f"{home}/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    editor.set_material_instance_parent(instance, cutout)
    editor.set_material_instance_texture_parameter_value(instance, "BaseColorTexture", picture)
    for factor in ("RoughnessFactor", "SpecularFactor"):
        editor.set_material_instance_scalar_parameter_value(
            instance, factor, editor.get_material_instance_scalar_parameter_value(imported, factor))
    editor.update_material_instance(instance)
    keep_source_detail(mesh)
    for slot in slots:
        mesh.set_material(slot, instance)
    for asset in (instance, mesh):
        if not unreal.EditorAssetLibrary.save_loaded_asset(asset, False):
            raise RuntimeError(f"Could not save the grass scan cutout on {asset.get_path_name()}.")
    unreal.log(f"Grass scan cutout on {mesh.get_name()}: slots {slots}, picture {picture.get_name()}")


def import_static_contacts(sources, hearths, hearth_material):
    # Keep the stock glTF material/texture import. Bake the source scene’s node
    # transforms into one mesh so multi-part tools and plants retain their assembly.
    default = unreal.load_object(None, "/Interchange/Pipelines/DefaultGLTFAssetsPipeline.DefaultGLTFAssetsPipeline")
    pipeline = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(
        "ContactPipeline", "/Game/ImportSettings", default)
    pipeline.get_editor_property("common_meshes_properties").set_editor_property("bake_meshes", True)
    pipeline.get_editor_property("mesh_pipeline").set_editor_property(
        "combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.VISIBLE_ONLY)
    unreal.EditorAssetLibrary.save_loaded_asset(pipeline)
    options = unreal.InterchangePipelineStackOverride()
    options.set_editor_property("override_pipelines", [
        unreal.SoftObjectPath(pipeline.get_path_name()),
        unreal.SoftObjectPath("/Interchange/Pipelines/DefaultGLTFPipeline.DefaultGLTFPipeline"),
    ])
    cutout = scan_cutout_material()
    leaf = contact_leaf_material()
    contacts = {}
    for number, (key, source) in enumerate((sources | hearths).items()):
        meshes = [asset for asset in import_assets(Path(source), f"/Game/CurrentArt/Contact{number}", options)
                  if isinstance(asset, unreal.StaticMesh)]
        if len(meshes) != 1:
            raise RuntimeError(f"Expected one assembled static mesh for {key}.")
        if key in hearths:
            keep_source_detail(meshes[0])
            meshes[0].set_material(0, hearth_material)
            unreal.log(f"Hearth {key}: {meshes[0].get_num_triangles(0)} triangles, {meshes[0].get_bounds().box_extent} cm half size")
            if not unreal.EditorAssetLibrary.save_loaded_asset(meshes[0]):
                raise RuntimeError(f"Could not save hearth finish on {key}.")
        cut_out_grass_scan(meshes[0], cutout)
        weather_contact_leaves(meshes[0], leaf)
        contacts[key] = meshes[0].get_path_name()
    return contacts


def import_model(source, destination, fit, extra_clips):
    assets = import_assets(source, destination)
    meshes = [
        asset
        for asset in assets
        if isinstance(asset, (unreal.StaticMesh, unreal.SkeletalMesh))
    ]
    if not meshes:
        raise RuntimeError(f"No renderable mesh was imported from {source.name}.")

    # Cook the shaders used when an imported morph deforms a skinned mesh.
    for mesh in meshes:
        if isinstance(mesh, unreal.SkeletalMesh) and mesh.get_all_morph_target_names():
            prepare_material_usage(mesh.get_editor_property("materials"), unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS)

    clips = {}
    for name in ("Idle", "Run", *extra_clips):
        matches = [
            asset
            for asset in assets
            if isinstance(asset, unreal.AnimSequence)
            and asset.get_name().endswith(name)
        ]
        if len(matches) != 1:
            raise RuntimeError(f"Expected one {name} clip from {source.name}.")
        clip = matches[0]
        skeleton = clip.get_editor_property("skeleton")
        if not skeleton or any(
            mesh.get_editor_property("skeleton") != skeleton
            for mesh in meshes
            if isinstance(mesh, unreal.SkeletalMesh)
        ):
            raise RuntimeError(
                f"The {name} clip from {source.name} does not fit its imported parts."
            )
        clips[name] = clip.get_path_name()
    if fit:
        export_combat_fit(fit, assets)
    return [clips["Idle"], clips["Run"], *sorted(mesh.get_path_name() for mesh in meshes)], clips


def export_combat_fit(fit, assets):
    """Sample the actual imported rig. Shape authors supply fitting and phase knots."""
    pose_api = unreal.AnimPoseExtensions
    clip_api = unreal.AnimationLibrary
    meshes = [asset for asset in assets if isinstance(asset, unreal.SkeletalMesh)]
    if not meshes:
        raise ValueError("Fitted combat requires a skeletal mesh.")
    mesh = meshes[0]
    skeleton = mesh.get_editor_property("skeleton")
    if any(part.get_editor_property("skeleton") != skeleton for part in meshes):
        raise ValueError("All fitted mesh parts must share the imported skeleton.")
    options = unreal.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", mesh)
    options.set_editor_property("evaluate_curves", False)
    clips = []
    for key, spec in fit["clips"].items():
        matches = [asset for asset in assets if isinstance(asset, unreal.AnimSequence)
                   and asset.get_name().endswith(spec["assetSuffix"])]
        if len(matches) != 1 or matches[0].get_editor_property("skeleton") != skeleton:
            raise ValueError(f"Missing exact fitted clip {key} on the imported skeleton.")
        phases = spec.get("phases")
        if phases is None:
            samples = spec["samples"]
            if not isinstance(samples, int) or samples <= 0:
                raise ValueError(f"Fitted clip {key} has no sample intervals.")
            phases = [sample / samples for sample in range(samples + 1)]
        if (not phases or phases[0] != 0 or phases[-1] != 1
                or any(not math.isfinite(p) for p in phases)
                or any(a >= b for a, b in zip(phases, phases[1:]))):
            raise ValueError(f"Fitted clip {key} requires increasing phases from 0 to 1.")
        strike = spec.get("strike")
        if strike:
            phases = sorted(set(phases + [strike["beginPhase"], strike["endPhase"]]))
        clips.append((key, matches[0], spec["looping"], phases, strike))
    if not clips or not (fit.get("spheres") or fit.get("regions")):
        raise ValueError("A combat fit requires selected clips and fitted surfaces.")

    # Fit the actual opening pose of the exact rig the game plays. Import can
    # fold scale into the root track differently from the skeleton's bind pose.
    reference_clip = next((clip for key, clip, _, _, _ in clips if key == "idle"), clips[0][1])
    reference = pose_api.get_anim_pose_at_time(reference_clip, 0.0, options)
    available = set(map(str, pose_api.get_bone_names(reference)))

    def imported_bone(name):
        if name in available:
            return name
        # Interchange can replace punctuation in a glTF node name. An exact
        # name always wins. Never resolve an ambiguous normalized name.
        normalized = ''.join(character for character in name.casefold() if character.isalnum())
        matches = [candidate for candidate in available if ''.join(character for character in candidate.casefold()
                   if character.isalnum()) == normalized]
        if len(matches) != 1:
            raise ValueError(f"Fitted joint {name} is missing or ambiguous on the imported rig.")
        return matches[0]

    def game_vector(vector):
        return {"x": -vector.y / 100, "y": vector.z / 100, "z": vector.x / 100}

    def attachment_hand(attachment, key, phase):
        _, clip, *_ = next(row for row in clips if row[0] == key)
        held = pose_api.get_anim_pose_at_time(clip, phase * clip_api.get_sequence_length(clip), options)
        bone = imported_bone(attachment["bone"])
        if not pose_api.is_valid(held):
            raise ValueError(f"Could not sample attachment on {bone} during {key}.")
        return bone, pose_api.get_bone_pose(held, bone, unreal.AnimPoseSpaces.WORLD)

    def mount_binding(attachment, bone, hand, offset, rotation):
        scale = hand.scale3d
        if (not math.isfinite(scale.x) or scale.x <= 0
                or max(abs(scale.x - scale.y), abs(scale.x - scale.z)) > 1e-5):
            raise ValueError(f"Expected uniform positive attachment scale on {bone}.")
        inverse_scale = 1.0 / scale.x
        local = offset * inverse_scale
        return {"appearance": attachment["appearance"], "bone": bone,
                "transform": [local.x, local.y, local.z, *rotation, inverse_scale]}

    spheres = [{**sphere, "bone": imported_bone(sphere["bone"])} for sphere in fit.get("spheres", [])]
    output = Path(fit["export"])
    mounts = {}
    if guard := fit.get("guardAttachment"):
        bone, hand = attachment_hand(guard, fit["motion"]["guard"], 1.0)
        origin = unreal.Vector(*guard["offsetCm"])
        radius = guard["sphereRadiusCm"]
        rotation = hand.rotation
        # Both imports use the same component axes. Keep the plate upright in the
        # held pose, then let the released animation carry it with the off hand.
        mounts["guard"] = mount_binding(guard, bone, hand, rotation.unrotate_vector(origin),
                                        (-rotation.x, -rotation.y, -rotation.z, rotation.w))
        for height, half_width in guard["faceRowsCm"]:
            intervals = math.ceil(half_width * 2 / (1.35 * radius))
            columns = (0,) if not intervals else (half_width * (2 * i / intervals - 1)
                                                    for i in range(intervals + 1))
            for lateral in columns:
                offset = rotation.unrotate_vector(origin + unreal.Vector(lateral, 0, height))
                spheres.append({"key": f"guard-{len(spheres) + 1}", "region": "guard-surface", "bone": bone,
                                "offset": game_vector(offset), "radius": radius / 100,
                                "layer": 0, "guard": True})
    strike_bone = None
    if attachment := fit.get("strikeAttachment"):
        strike_key = attachment["clip"]
        equipment_strike = next(row[-1] for row in clips if row[0] == strike_key)
        if (not equipment_strike or "surface" in equipment_strike
                or not equipment_strike["beginPhase"] <= attachment["phase"] <= equipment_strike["endPhase"]):
            raise ValueError("An equipment mount needs its own fitted strike window.")
        strike_bone, hand = attachment_hand(attachment, strike_key, attachment["phase"])
        # The selected model's blade and this rig's palm both point
        # along local +Z. Subtract the asset grip once for the mount and tip.
        offset = unreal.Vector(*attachment["handGripCm"]) - unreal.Vector(*attachment["assetGripCm"])
        tip = offset + unreal.Vector(*attachment["tipCm"])
        mounts["strike"] = mount_binding(attachment, strike_bone, hand, offset, (0.0, 0.0, 0.0, 1.0))
        equipment_strike["equipment"] = {"itemId": attachment["itemId"], "offset": game_vector(tip),
                                         "radius": attachment["sphereRadiusCm"] / 100}
    for region in fit.get("regions", []):
        name = region["region"]
        bone = imported_bone(region["bone"])
        origin = pose_api.get_bone_pose(reference, bone, unreal.AnimPoseSpaces.WORLD)
        toward = region.get("toward")
        if toward:
            end = pose_api.get_bone_pose(reference, imported_bone(toward), unreal.AnimPoseSpaces.WORLD)
            offset = origin.rotation.unrotate_vector(end.translation - origin.translation)
        else:
            offset = unreal.Vector()
        count = region.get("count", 1)
        for index in range(count):
            spheres.append({"key": f"{name}-{index + 1}", "region": name, "bone": bone,
                            "offset": game_vector(offset * ((index + 0.5) / count)),
                            "radius": region["radius"], "layer": region.get("layer", 0),
                            **({"guard": True} if region.get("guard") else {})})
    parents = {}
    fitted_bones = dict.fromkeys(sphere["bone"] for sphere in spheres)
    if strike_bone:
        fitted_bones[strike_bone] = None
    for bone in fitted_bones:
        chain = list(reversed(clip_api.find_bone_path_to_root(clips[0][1], bone)))
        for index, name in enumerate(chain):
            parents[str(name)] = str(chain[index - 1]) if index else None
    names = list(parents)
    joint_ids = {name: index for index, name in enumerate(names)}
    if strike_bone:
        equipment_strike["equipment"]["joint"] = joint_ids[strike_bone]
    yaw = unreal.Rotator(yaw=fit["modelYawDegrees"]).quaternion()
    accumulated_scale = {}
    rest_scale = {}

    def convert(transform, name):
        scale = transform.scale3d
        uniform = scale.x
        if (uniform <= 0 or max(abs(uniform - scale.y), abs(uniform - scale.z)) > 1e-5
                or abs(uniform - rest_scale.setdefault(name, uniform)) > 1e-5):
            raise ValueError(f"Bake changing or nonuniform scale on {name} before fitting combat. "
                             f"Sample ({scale.x}, {scale.y}, {scale.z}), reference {rest_scale.get(name)}.")
        parent = parents[name]
        parent_scale = accumulated_scale.get(parent, 1.0)
        accumulated_scale[name] = parent_scale * uniform
        t, q = transform.translation * parent_scale, transform.rotation
        if parent is None:
            t, q = yaw.rotate_vector(t), yaw * q
        # Same basis as OpenLegendCoordinates.h. Rotation's axial vector
        # changes sign under this reflected basis while translation does not.
        rotation = [q.y, -q.z, -q.x, q.w]
        divisor = math.copysign(math.sqrt(sum(value * value for value in rotation)),
                                next(value for value in rotation if value != 0))
        return {"translation": game_vector(t), "rotation": [value / divisor for value in rotation]}

    joints = []
    for name in names:
        rest = convert(pose_api.get_bone_pose(reference, name), name)
        parent = parents[name]
        joints.append({"rest": rest} if parent is None else {"parent": joint_ids[parent], "rest": rest})
    fit_clips = []
    clip_bindings = {}
    lengths = {}
    for key, clip, looping, phases, strike in clips:
        length = clip_api.get_sequence_length(clip)
        lengths[key] = length
        tracks = [{"joint": joint_ids[name], "keys": []} for name in names]
        for phase in phases:
            pose = pose_api.get_anim_pose_at_time(clip, phase * length, options)
            if not pose_api.is_valid(pose):
                raise ValueError(f"Could not sample fitted clip {key} at {phase}.")
            for name, track in zip(names, tracks, strict=True):
                transform = convert(pose_api.get_bone_pose(pose, name), name)
                track["keys"].append({"phase": phase, "transform": transform})
        if looping:
            for track in tracks:
                first, last = [track["keys"][index]["transform"] for index in (0, -1)]
                if (any(abs(first["translation"][axis] - last["translation"][axis]) > 1e-5 for axis in "xyz")
                        or abs(sum(a*b for a, b in zip(first["rotation"], last["rotation"], strict=True))) < 1-1e-8):
                    raise ValueError(f"Close the fitted clip loop {key} before export.")
                track["keys"][-1]["transform"] = first
        fit_clips.append({"key": key, "looping": looping, "tracks": tracks, **({"strike": strike} if strike else {})})
        clip_bindings[key] = {"path": clip.get_path_name(), "looping": looping}

    for sphere in spheres:
        sphere["joint"] = joint_ids[sphere.pop("bone")]
    motion = {slot: {"clip": clip, "duration": lengths[clip] * fit["gameSecondsPerClipSecond"]}
              for slot, clip in fit.get("motion", {}).items()}
    output.write_text(json.dumps({"referenceHeight": fit["referenceHeight"], "joints": joints,
                                  "spheres": spheres, "clips": fit_clips, **({"motion": motion} if motion else {})},
                                 allow_nan=False, separators=(",", ":")), encoding="utf-8")
    if mounts:
        output.with_suffix(".mounts.json").write_text(json.dumps(mounts, allow_nan=False), encoding="utf-8")
    output.with_suffix(".clips.json").write_text(json.dumps(clip_bindings), encoding="utf-8")


def stored_asset(path):
    """Loads an asset an earlier step made, or returns nothing. A commandlet does not list the project's files
    when it starts, so list this folder first."""
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([path.rsplit("/", 1)[0]])
    return unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None


def import_texture(source, destination):
    if materials_only:
        texture = stored_asset(f"{destination}/{Path(source).stem}")
        if not texture:
            raise RuntimeError(f"{Path(source).stem} is not imported yet. Run the full import once first.")
        return texture.get_path_name()
    textures = [asset for asset in import_assets(Path(source), destination)
                if isinstance(asset, unreal.Texture2D)]
    if len(textures) != 1:
        raise RuntimeError(f"Expected one texture from {source}.")
    return textures[0].get_path_name()


def save_compiled_material(material):
    """Wait for the edited graph's shaders and save the asset only after a clean compile."""
    errors = unreal.MaterialEditingLibrary.recompile_material(material)
    if errors:
        raise RuntimeError(f"Could not compile {material.get_name()}: {', '.join(errors)}")
    if not unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(material):
        raise RuntimeError(f"Could not save {material.get_name()}.")
    return material.get_path_name()


def new_material(name, folder=PRESENTATION):
    """Creates a material, or empties the one already there so that its instances stay attached to it."""
    material = stored_asset(f"{folder}/{name}")
    if not material:
        return unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.Material, unreal.MaterialFactoryNew())
    unreal.MaterialEditingLibrary.delete_all_material_expressions(material)
    # An empty graph compiles only with the ordinary shading model.
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    return material


def choose(target, name, value):
    """Sets an enum property by its C++ spelling. Python respells these names, and not always as expected."""
    kind = type(target.get_editor_property(name))
    plain = value.replace("_", "").lower()
    matches = [key for key in dir(kind) if key.replace("_", "").lower() == plain]
    if len(matches) != 1:
        raise RuntimeError(f"{kind.__name__} has no single value {value}.")
    target.set_editor_property(name, getattr(kind, matches[0]))


def shader_node(material, code, inputs, returns=3, outputs=None, library=("WeatherSurface.ush",)):
    """Adds a Custom node. Inputs map a name to a node, or to a node and one of its outputs. Outputs map a
    name to its number of channels. Library files hold the functions that the code calls."""
    graph = unreal.MaterialEditingLibrary
    kinds = unreal.CustomMaterialOutputType
    result = graph.create_material_expression(material, unreal.MaterialExpressionCustom)
    result.set_editor_property("output_type", getattr(kinds, f"CMOT_FLOAT{returns}"))
    pins, extras = [], []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    for name, count in (outputs or {}).items():
        extra = unreal.CustomOutput()
        extra.set_editor_property("output_name", name)
        extra.set_editor_property("output_type", getattr(kinds, f"CMOT_FLOAT{count}"))
        extras.append(extra)
    result.set_editor_property("inputs", pins)
    result.set_editor_property("additional_outputs", extras)
    result.set_editor_property("preamble", shader_library(*library))
    result.set_editor_property("code", code)
    for name, source in inputs.items():
        source, output = source if isinstance(source, tuple) else (source, "")
        if not graph.connect_material_expressions(source, output, result, name):
            raise RuntimeError(f"Could not connect {material.get_name()} input {name}.")
    return result


def shader_library(*names):
    return "\n".join(Path(__file__).with_name(name).read_text(encoding="utf-8") for name in names)


def attach(source, output, prop):
    if not unreal.MaterialEditingLibrary.connect_material_property(
            source, output, getattr(unreal.MaterialProperty, f"MP_{prop}")):
        raise RuntimeError(f"Could not connect {source.get_outer().get_name()} to {prop}.")


def parameter(material, kind, name, default=None):
    value = unreal.MaterialEditingLibrary.create_material_expression(material, kind)
    value.set_editor_property("parameter_name", name)
    if default is not None:
        value.set_editor_property("default_value", default)
    return value


def texture_object(material, texture, sampler):
    value = unreal.MaterialEditingLibrary.create_material_expression(material, unreal.MaterialExpressionTextureObject)
    value.set_editor_property("texture", texture)
    value.set_editor_property("sampler_type", sampler)
    return value


@functools.cache
def weather_assets():
    """The shared weather values, and the two pictures the game redraws: roof heights and snow tracks."""
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    values = stored_asset(f"{PRESENTATION}/Weather") or tools.create_asset(
        "Weather", PRESENTATION, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    known = {str(value.get_editor_property("parameter_name")): value
             for value in values.get_editor_property("vector_parameters")}
    vectors = []
    for name, default in WEATHER_VALUES.items():
        vector = known[name].copy() if name in known else unreal.CollectionVectorParameter()
        vector.set_editor_property("parameter_name", name)
        vector.set_editor_property("default_value", unreal.LinearColor(*default))
        vectors.append(vector)
    values.set_editor_property("vector_parameters", vectors)
    made = {"values": values}
    for name, side, pixel in (("ShelterHeight", 2048, "RTF_R32f"), ("SnowTrail", 1024, "RTF_RG8")):
        picture = stored_asset(f"{PRESENTATION}/{name}") or tools.create_asset(
            name, PRESENTATION, unreal.TextureRenderTarget2D, unreal.TextureRenderTargetFactoryNew())
        # The format comes first, because it also decides that the picture is linear.
        choose(picture, "render_target_format", pixel)
        choose(picture, "address_x", "TA_Clamp")
        choose(picture, "address_y", "TA_Clamp")
        for key, value in (("auto_generate_mips", False), ("clear_color", unreal.LinearColor(0, 0, 0, 1)),
                           ("size_x", side), ("size_y", side)):
            picture.set_editor_property(key, value)
        made[name] = picture
    for asset in made.values():
        if not assets.save_loaded_asset(asset, False):
            raise RuntimeError(f"Could not save {asset.get_name()}.")
    return made


def weather_inputs(material, values=AIR_VALUES, **pictures):
    """Shared values for one shader node. Pictures map an input name to ShelterHeight or SnowTrail."""
    made = weather_assets()
    inputs = {}
    for name in values:
        value = unreal.MaterialEditingLibrary.create_material_expression(
            material, unreal.MaterialExpressionCollectionParameter)
        # The collection comes first: naming the value looks up its identity there.
        value.set_editor_property("collection", made["values"])
        value.set_editor_property("parameter_name", name)
        inputs[name] = value
    for name, picture in pictures.items():
        inputs[name] = texture_object(material, made[picture], unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    return inputs


def make_terrain_material(ground_paint, substrate, scans):
    """Build a lit, world-aligned surface shared by slabs, prisms and outcrops."""
    destination = PRESENTATION
    material = new_material("TerrainTiles")
    material.set_editor_property("tangent_space_normal", False)
    graph = unreal.MaterialEditingLibrary
    node = lambda kind: graph.create_material_expression(material, kind)
    inputs = {
        "coord": node(unreal.MaterialExpressionWorldPosition),
        "channel": node(unreal.MaterialExpressionTextureCoordinate),
        "hill": node(unreal.MaterialExpressionVertexColor),
    }
    inputs["FordApproach"] = node(unreal.MaterialExpressionVectorParameter)
    inputs["FordApproach"].set_editor_property("parameter_name", "FordApproach")
    inputs["FordApproach"].set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
    for key in ("MapHeight", "MapWidth", "PaintGround", "BorderGrass", "RiverBed", "Finish"):
        inputs[key] = node(unreal.MaterialExpressionScalarParameter)
        inputs[key].set_editor_property("parameter_name", key)
    for key in ("TileColors", "SurfaceLayers"):
        inputs[key] = node(unreal.MaterialExpressionTextureObjectParameter)
        inputs[key].set_editor_property("parameter_name", key)
        inputs[key].set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    for name, source in {**ground_paint, "grain": substrate, **scans}.items():
        texture = unreal.load_asset(import_texture(source, destination))
        sample = node(unreal.MaterialExpressionTextureObject)
        if name in ("grain", "GroundBlend", "RockJoints") or name.endswith(("Normal", "Arm")):
            # BC5 stores the two signed tangent offsets in RG, ARM is linear
            # occlusion/roughness/metallic. The original DX green is already correct.
            normal = name.endswith("Normal")
            texture.set_editor_property("srgb", False)
            compression = unreal.TextureCompressionSettings
            texture.set_editor_property("compression_settings", compression.TC_NORMALMAP if normal else compression.TC_MASKS)
            if not unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(texture, False):
                raise RuntimeError("Could not save the terrain detail texture.")
            kind = unreal.MaterialSamplerType
            sample.set_editor_property("sampler_type", kind.SAMPLERTYPE_NORMAL if normal else kind.SAMPLERTYPE_MASKS)
        sample.set_editor_property("texture", texture)
        inputs[name] = sample

    layer = node(unreal.MaterialExpressionCustom)
    layer.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    layer.set_editor_property("inputs", pins)
    outputs = []
    for name in ("GroundOcclusion", "PaintSpecular", "SurfaceRoughness", "SurfaceNormal", "BareEarth", "Hollows"):
        item = unreal.CustomOutput()
        item.set_editor_property("output_name", name)
        count = 3 if name == "SurfaceNormal" else 1
        item.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{count}"))
        outputs.append(item)
    layer.set_editor_property("additional_outputs", outputs)
    code = Path(__file__).with_name("OutdoorSurface.ush").read_text(encoding="utf-8")
    if "RockJoints" in scans:
        code = "#define OL_ROCK_JOINTS\n" + code + "\n#undef OL_ROCK_JOINTS\n"
    layer.set_editor_property("code", code)
    for name, source in inputs.items():
        if not graph.connect_material_expressions(source, "", layer, name):
            raise RuntimeError(f"Could not bind the outdoor material input {name}.")
    tint = node(unreal.MaterialExpressionVectorParameter)
    tint.set_editor_property("parameter_name", "SurfaceTint")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    paint = node(unreal.MaterialExpressionMultiply)
    if not (graph.connect_material_expressions(layer, "", paint, "A")
            and graph.connect_material_expressions(tint, "", paint, "B")):
        raise RuntimeError("Could not bind outdoor material outputs.")
    # Weather lies on top of the finished, tinted surface. On a dry day it passes everything through unchanged.
    weather = shader_node(material, AIR + """
        FOLSurface S = { paint, relief, rough, spec, shade };
        // Keep wet/rain off the submerged river bed, while letting snow creep right to the bank and
        // over the rim of frozen still pools (channel.y < 0) in deep snow so no bare brown ring remains.
        float wetEdge = RiverBed > .5 ? 1 - smoothstep(-.35, -.05, channel.x) : 1;
        float stillPool = RiverBed > .5 ? saturate(-channel.y) : 0;
        float snowEdge = RiverBed > .5 ? 1 - smoothstep(-.06, .06 + .18 * stillPool, channel.x) : 1;
        float dry = lerp(wetEdge, snowEdge, smoothstep(.2, .8, Air.Ground.g));
        OLGroundWeather(S, Air, coord, normalize(Parameters.TangentToWorld[2]), normalize(Parameters.CameraVector),
            Heights, Trail, TrailArea, grain, grainSampler, Finish, max(PaintGround, BorderGrass), soil, hollows, dry);
        FinalNormal = S.Normal;
        FinalRough = S.Rough;
        FinalSpec = S.Spec;
        FinalShade = S.Shade;
        return S.Color;
    """, {"paint": paint, "relief": (layer, "SurfaceNormal"), "rough": (layer, "SurfaceRoughness"),
          "spec": (layer, "PaintSpecular"), "shade": (layer, "GroundOcclusion"), "soil": (layer, "BareEarth"),
          "hollows": (layer, "Hollows"),
          **{key: inputs[key] for key in ("coord", "channel", "grain", "Finish", "PaintGround", "BorderGrass", "RiverBed")},
          **weather_inputs(material, (*AIR_VALUES, "TrailArea"), Heights="ShelterHeight", Trail="SnowTrail")},
        outputs={"FinalNormal": 3, "FinalRough": 1, "FinalSpec": 1, "FinalShade": 1})
    for output, prop in (("", "BASE_COLOR"), ("FinalNormal", "NORMAL"), ("FinalRough", "ROUGHNESS"),
                         ("FinalSpec", "SPECULAR"), ("FinalShade", "AMBIENT_OCCLUSION")):
        attach(weather, output, prop)
    return {"terrainMaterial": save_compiled_material(material),
            "riverMaterial": make_river_material(destination, inputs["grain"].get_editor_property("texture"))}


def make_river_material(destination, grain):
    """Cook the native Single Layer Water pass, using the same detail atlas as the bed."""
    material = new_material("RiverSurface", destination)
    material.set_editor_property("tangent_space_normal", False)
    graph = unreal.MaterialEditingLibrary
    node = lambda kind: graph.create_material_expression(material, kind)
    noise = node(unreal.MaterialExpressionTextureObject)
    noise.set_editor_property("texture", grain)
    noise.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    foot = node(unreal.MaterialExpressionVectorParameter)
    foot.set_editor_property("parameter_name", "StepAt")
    foot.set_editor_property("default_value", unreal.LinearColor(0, 0, -5, -5))
    direction = node(unreal.MaterialExpressionTextureCoordinate)
    direction.set_editor_property("coordinate_index", 1)
    inputs = {
        "coord": node(unreal.MaterialExpressionWorldPosition),
        "seconds": node(unreal.MaterialExpressionTime),
        "channel": node(unreal.MaterialExpressionTextureCoordinate),
        "course": direction,
        "grain": noise, "StepAt": foot, "StepTime": foot,
        **weather_inputs(material, ("Sky", "Ground", "Wind", "Gust")),
    }
    for key in ("WaterDaylight", "RippleMotion", "RippleOffset"):
        scalar = node(unreal.MaterialExpressionScalarParameter)
        scalar.set_editor_property("parameter_name", key)
        inputs[key] = scalar
    waves = node(unreal.MaterialExpressionCustom)
    waves.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    waves.set_editor_property("inputs", pins)
    outputs = []
    for name in ("WaterNormal", "WaterRoughness", "SurfaceShare", "BedLight"):
        item = unreal.CustomOutput()
        item.set_editor_property("output_name", name)
        item.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3 if name == "WaterNormal"
                                 else unreal.CustomMaterialOutputType.CMOT_FLOAT1)
        outputs.append(item)
    waves.set_editor_property("additional_outputs", outputs)
    waves.set_editor_property("preamble", shader_library("WeatherSurface.ush"))
    waves.set_editor_property("code", shader_library("RiverSurface.ush"))
    for name, source in inputs.items():
        if not graph.connect_material_expressions(source, "A" if name == "StepTime" else "", waves, name):
            raise RuntimeError(f"Could not wire current input {name}.")
    for key, prop in (("", "BASE_COLOR"), ("WaterNormal", "NORMAL"), ("WaterRoughness", "ROUGHNESS"),
                      ("SurfaceShare", "OPACITY")):
        if not graph.connect_material_property(waves, key, getattr(unreal.MaterialProperty, f"MP_{prop}")):
            raise RuntimeError(f"Could not wire water output {prop}.")
    spec = node(unreal.MaterialExpressionConstant)
    spec.set_editor_property("r", .255)
    if not graph.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR):
        raise RuntimeError("Could not wire the water specular response.")

    # Unreal takes volume coefficients in inverse centimetres. Red light drops
    # off first over the darker bed, leaving the shallow stones nearly neutral.
    scatter = node(unreal.MaterialExpressionConstant3Vector)
    scatter.set_editor_property("constant", unreal.LinearColor(.0015, .0021, .00158))
    absorption = node(unreal.MaterialExpressionConstant3Vector)
    absorption.set_editor_property("constant", unreal.LinearColor(.0135, .0091, .0110))
    phase = node(unreal.MaterialExpressionConstant)
    phase.set_editor_property("r", .18)
    sources = [(scatter, ""), (absorption, ""), (phase, ""), (waves, "BedLight")]
    # Node creation can trigger intermediate compilation. Create the output
    # last and switch shading models only when the volume is connected.
    volume = node(unreal.MaterialExpressionSingleLayerWaterMaterialOutput)
    for pin, (source, output) in zip(graph.get_material_expression_input_names(volume), sources, strict=True):
        if not graph.connect_material_expressions(source, output, volume, pin):
            raise RuntimeError(f"Could not wire the water volume {pin}.")
    model = unreal.MaterialShadingModel
    material.set_editor_property("shading_model", next(getattr(model, key) for key in dir(model)
                                 if key.replace("_", "").endswith("SINGLELAYERWATER")))
    return save_compiled_material(material)


def make_weather_materials(substrate):
    """Rain, snow and splashes, bolts, scorched ground, a wet or snowy coat for people, and mist.

    The game loads each of them by its name in the Presentation folder."""
    grain = stored_asset(f"{PRESENTATION}/{Path(substrate).stem}")
    if not grain:
        raise RuntimeError("Build the terrain material first. The weather materials share its detail texture.")
    kind = unreal.MaterialSamplerType
    vector, scalar = unreal.MaterialExpressionVectorParameter, unreal.MaterialExpressionScalarParameter
    both = ("WeatherSurface.ush", "WeatherFall.ush")

    def start(name, blend, lighting=None):
        material = new_material(name)
        node = lambda kind: unreal.MaterialEditingLibrary.create_material_expression(material, kind)
        choose(material, "blend_mode", blend)
        # Unreal's own choice comes after the mist, and a snowy rock or a scorch would stand out in thick fog.
        choose(material, "translucency_pass", "MTP_BeforeDOF")
        if lighting:
            choose(material, "translucency_lighting_mode", lighting)
        return material, node

    def in_front_of_mist(material, stage):
        choose(material, "translucency_pass", stage)
        material.set_editor_property("two_sided", True)

    # Everything that falls, splashes, drips, drifts, smokes or sparks. One light reading per corner is enough
    # for shapes this small, and takes in the sun, the sky, fires and lightning.
    material, node = start("Falling", "BLEND_Translucent", "TLM_VolumetricPerVertexNonDirectional")
    # Drawn after the picture is smoothed over several frames, which would leave a faint drop and two ghosts of it.
    # Nothing tests depth this late. The soft edge below also hides what is behind something.
    in_front_of_mist(material, "MTP_AfterMotionBlur")
    corner = node(unreal.MaterialExpressionTextureCoordinate)
    inputs = {"corner": corner}
    for index, name in enumerate(("seedA", "seedB", "seedC"), 1):
        inputs[name] = node(unreal.MaterialExpressionTextureCoordinate)
        inputs[name].set_editor_property("coordinate_index", index)
    inputs.update(eye=node(unreal.MaterialExpressionCameraPositionWS), home=node(unreal.MaterialExpressionWorldPosition))
    for name in ("Center", "Box", "Fallen", "Speed", "Size", "Breeze"):
        inputs[name] = (parameter(material, vector, name, unreal.LinearColor(0, 0, 0, 0)), "RGBA")
    place = shader_node(material, AIR + """
        FOLFall Fall = { Center, Box, Fallen, Speed, Size, Breeze };
        return OLFallPlace(corner, seedA, seedB, seedC, eye, Fall, Air, Heights, Look) - home;
    """, {**inputs, **weather_inputs(material, Heights="ShelterHeight")}, outputs={"Look": 4}, library=both)
    look = node(unreal.MaterialExpressionVertexInterpolator)
    if not unreal.MaterialEditingLibrary.connect_material_expressions(place, "Look", look, ""):
        raise RuntimeError("Could not hand the falling shapes to the pixels.")
    which = (inputs["Box"][0], "A")
    shape = shader_node(material, "return OLFallShape(which, corner, look, grain, grainSampler);",
                        {"which": which, "corner": corner, "look": look,
                         "grain": texture_object(material, grain, kind.SAMPLERTYPE_MASKS)}, returns=1, library=both)
    # Soft kinds melt into the ground and into people instead of ending in a hard line.
    soft = shader_node(material, """
        int kind = int(which + .5);
        return kind == OL_SHEET ? 150. : kind == OL_DRIFT ? 18. : kind == OL_SMOKE ? 40. : .5;
    """, {"which": which}, returns=1, library=both)
    fade = node(unreal.MaterialExpressionDepthFade)
    for source, pin in ((shape, "Opacity"), (soft, "FadeDistance")):
        if not unreal.MaterialEditingLibrary.connect_material_expressions(source, "", fade, pin):
            raise RuntimeError(f"Could not connect the soft edge {pin}.")
    # Alpha is light of its own: a little for rain, so that it still reads at night, and a lot for sparks.
    tint = parameter(material, vector, "Tint", unreal.LinearColor(.7, .75, .8, 0))
    own = shader_node(material, "return tint.rgb * tint.a;", {"tint": (tint, "RGBA")}, library=())
    matte = node(unreal.MaterialExpressionConstant)
    matte.set_editor_property("r", 1)
    for source, output, prop in ((place, "", "WORLD_POSITION_OFFSET"), (tint, "RGB", "BASE_COLOR"),
                                 (own, "", "EMISSIVE_COLOR"), (matte, "", "ROUGHNESS"), (fade, "", "OPACITY")):
        attach(source, output, prop)
    save_compiled_material(material)

    # A bolt is a camera-facing strip: a white core inside a faint violet glow.
    material, node = start("Bolt", "BLEND_Additive")
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    in_front_of_mist(material, "MTP_AfterDOF")
    material.set_editor_property("enable_responsive_aa", True)
    paint = node(unreal.MaterialExpressionVertexColor)
    glow = shader_node(material, """
        float x = across.x, edge = saturate(1 - x * x);
        return (exp(-26 * x * x) + .09 * edge * edge * float3(.45,.55,1)) * paint * power * strength;
    """, {"across": node(unreal.MaterialExpressionTextureCoordinate), "paint": paint, "power": (paint, "A"),
          "strength": parameter(material, scalar, "Strength", 0)}, library=())
    attach(glow, "", "EMISSIVE_COLOR")
    save_compiled_material(material)

    # Where lightning struck. Around the foot, black earth with ash thrown outward. Down the trunk, a strip of
    # bark blown off to pale wood between charred edges. All broken edges come from the scanned ground grain.
    material, node = start("Scorch", "BLEND_Translucent")
    choose(material, "material_domain", "MD_DeferredDecal")
    burn = shader_node(material, """
        // A decal's first coordinate runs along its own height, here up the trunk.
        float2 p = uv * 2 - 1, m = bark > .5 ? float2(uv.y * .42, uv.x * 1.3) : coord.xy * .01 + coord.z * .0061;
        float a = Texture2DSample(grain, grainSampler, m / 1.7).b, b = Texture2DSample(grain, grainSampler, m / .47).b;
        float torn = .62 * a + .38 * b - .5;
        float3 black = float3(.011,.010,.009);
        if (bark > .5)
        {
            float reach = abs(p.y) + .8 * torn + .9 * smoothstep(.45, 1, abs(p.x));
            float fibre = Texture2DSampleLevel(grain, grainSampler, float2(uv.y * 1.9, uv.x * .21), 0).b;
            Cover = (1 - smoothstep(.74, .92, reach)) * strength;
            return lerp(lerp(float3(.30,.19,.10), float3(.62,.46,.29), fibre), black, smoothstep(.34, .58, reach));
        }
        float r = length(p);
        // Three whole turns of the grain around the foot, so its ends meet.
        float ray = Texture2DSampleLevel(grain, grainSampler, float2(atan2(p.y, p.x) * .4774648, r * .13), 1).b;
        Cover = (1 - smoothstep(.40, .92, r + .9 * torn)) * strength * .92;
        return lerp(black, float3(.21,.195,.175), smoothstep(.46, .66, ray) * smoothstep(.2, .55, r) * .8);
    """, {"uv": node(unreal.MaterialExpressionTextureCoordinate), "coord": node(unreal.MaterialExpressionWorldPosition),
          "grain": texture_object(material, grain, kind.SAMPLERTYPE_MASKS),
          "bark": parameter(material, scalar, "Bark", 0),
          "strength": parameter(material, scalar, "Strength", 0)}, outputs={"Cover": 1}, library=())
    rough = node(unreal.MaterialExpressionConstant)
    rough.set_editor_property("r", .96)
    for source, output, prop in ((burn, "", "BASE_COLOR"), (burn, "Cover", "OPACITY"), (rough, "", "ROUGHNESS")):
        attach(source, output, prop)
    save_compiled_material(material)

    # People, animals, things and scanned rocks keep the materials from their own model files. This thin coat goes
    # over them as an overlay, so one shader covers them all. The game gives each its own share of wet, snow and bounds.
    material, node = start("WeatherCoat", "BLEND_Translucent", "TLM_Surface")
    usage = unreal.MaterialUsage
    for use in (usage.MATUSAGE_SKELETAL_MESH, usage.MATUSAGE_MORPH_TARGETS, usage.MATUSAGE_INSTANCED_STATIC_MESHES):
        unreal.MaterialEditingLibrary.set_base_material_usage(material, use, True)
    # Each instanced rock carries the height of the river's surface. Everything else counts as above it.
    waterline = node(unreal.MaterialExpressionPerInstanceCustomData)
    waterline.set_editor_property("const_default_value", -1000000.)
    world_pos = node(unreal.MaterialExpressionWorldPosition)
    above = shader_node(material, "return world.z - waterline;", {"world": world_pos, "waterline": waterline}, returns=1)
    height = node(unreal.MaterialExpressionVertexInterpolator)
    if not unreal.MaterialEditingLibrary.connect_material_expressions(above, "", height, ""):
        raise RuntimeError("Could not hand the waterline to the pixels.")
    shares = {
        "height": height,
        "world": world_pos,
        "grain": texture_object(material, grain, kind.SAMPLERTYPE_MASKS),
        **weather_inputs(material, Heights="ShelterHeight"),
    }
    for index, (name, default) in enumerate((("wet", 0.), ("snowy", 0.), ("footZ", 0.), ("topZ", 0.), ("livingOpen", 1.))):
        shares[name] = parameter(material, scalar, name.capitalize(), default)
        shares[name].set_editor_property("use_custom_primitive_data", True)
        shares[name].set_editor_property("primitive_data_index", index)
    coat = shader_node(material, AIR + """
        float dry = saturate(height * .3);
        return OLCoat(world, normalize(Parameters.TangentToWorld[2]), Air, Heights, grain, grainSampler,
            wet * dry, snowy * dry, float3(footZ, topZ, livingOpen), Hides, Rough, Spec);
    """, shares, outputs={"Hides": 1, "Rough": 1, "Spec": 1})
    for output, prop in (("", "BASE_COLOR"), ("Hides", "OPACITY"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR")):
        attach(coat, output, prop)
    save_compiled_material(material)

    # Mist hides what lies beyond the player's sight. It is measured from the player, so it also works from the
    # high camera. The formula multiplies the exposure itself, so Unreal must leave the picture's scale alone.
    material = new_material("WeatherMist")
    node = lambda kind: unreal.MaterialEditingLibrary.create_material_expression(material, kind)
    choose(material, "material_domain", "MD_PostProcess")
    choose(material, "blendable_location", "BL_SceneColorBeforeDOF")
    material.set_editor_property("disable_pre_exposure_scale", True)
    seen = {}
    for name, picture in (("color", "PPI_PostProcessInput0"), ("depth", "PPI_SceneDepth")):
        seen[name] = node(unreal.MaterialExpressionSceneTexture)
        choose(seen[name], "scene_texture_id", picture)
    clear = unreal.LinearColor(0, 0, 0, 0)
    mist = shader_node(material, "return OLMist(color.rgb, depth.r, world, eye, Viewer, Mist, MistDrift, MistSun);", {
        **seen, "world": node(unreal.MaterialExpressionWorldPosition),
        "eye": node(unreal.MaterialExpressionCameraPositionWS),
        **{name: (parameter(material, vector, name, clear), "RGBA") for name in ("Viewer", "Mist", "MistDrift", "MistSun")}})
    attach(mist, "", "EMISSIVE_COLOR")
    save_compiled_material(material)


def make_fire_materials(source):
    """Bake the solid fuel bed and the translucent volume separately so logs occlude flame."""
    folder = "/Game/CurrentArt/Hearth"
    draft = unreal.load_asset(import_texture(source, folder))
    draft.set_editor_property("srgb", False)
    # Neighbouring noise slices must agree exactly across the RG channels.
    draft.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    draft.set_editor_property("never_stream", True)
    if not unreal.EditorAssetLibrary.save_loaded_asset(draft):
        raise RuntimeError("Could not save the fire noise field.")
    graph = unreal.MaterialEditingLibrary
    for name in ("HearthSurface", "FireVolume"):
        material = new_material(name, folder)
        node = lambda kind: graph.create_material_expression(material, kind)
        noise = node(unreal.MaterialExpressionTextureObject)
        noise.set_editor_property("texture", draft)
        noise.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        inputs = {"worldCm": node(unreal.MaterialExpressionWorldPosition), "draft": noise}
        if name == "HearthSurface":
            material.set_editor_property("tangent_space_normal", False)
            surface = material
            region = node(unreal.MaterialExpressionTextureCoordinate)
            region.set_editor_property("coordinate_index", 1)
            inputs.update(tint=node(unreal.MaterialExpressionVertexColor), region=region,
                          uv=node(unreal.MaterialExpressionTextureCoordinate))
            outputs = {"": "BASE_COLOR", "RockNormal": "NORMAL", "Coals": "EMISSIVE_COLOR", "Finish": "ROUGHNESS"}
        else:
            material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ALPHA_COMPOSITE)
            # The exit face can lie behind the ground. Clip at scene depth in the shader.
            material.set_editor_property("disable_depth_test", True)
            material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
            age = node(unreal.MaterialExpressionScalarParameter)
            age.set_editor_property("parameter_name", "FireSeconds")
            inputs.update(age=age, centreCm=node(unreal.MaterialExpressionObjectPositionWS),
                          towardEye=node(unreal.MaterialExpressionCameraVectorWS),
                          exitZ=node(unreal.MaterialExpressionPixelDepth),
                          sceneZ=node(unreal.MaterialExpressionSceneDepth),
                          **weather_inputs(material, ("Wind", "Gust")))
            outputs = {"": "EMISSIVE_COLOR", "Coverage": "OPACITY"}
        expr = node(unreal.MaterialExpressionCustom)
        types = unreal.CustomMaterialOutputType
        expr.set_editor_property("output_type", types.CMOT_FLOAT3)
        pins = []
        for key in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", key)
            pins.append(pin)
        expr.set_editor_property("inputs", pins)
        pins = []
        for key in list(outputs)[1:]:
            pin = unreal.CustomOutput()
            pin.set_editor_property("output_name", key)
            pin.set_editor_property("output_type", types.CMOT_FLOAT1 if key in ("Finish", "Coverage") else types.CMOT_FLOAT3)
            pins.append(pin)
        expr.set_editor_property("additional_outputs", pins)
        if name == "FireVolume":
            expr.set_editor_property("preamble", shader_library("WeatherSurface.ush"))
        expr.set_editor_property("code", shader_library(name + ".ush"))
        for key, value in inputs.items():
            if not graph.connect_material_expressions(value, "", expr, key):
                raise RuntimeError(f"Could not connect {name}.{key}")
        if name == "HearthSurface":
            # Ring stones and cold logs take rain and snow. Glowing coals stay dry.
            weather = shader_node(material, AIR + """
                FOLSurface S = { paint, relief, rough, .5, 1 };
                OLHearthWeather(S, Air, worldCm, normalize(Parameters.TangentToWorld[2]), Heights,
                    dot(coals, float3(1,1,1)), dot(paint, float3(.7,1.4,.3)));
                FinalNormal = S.Normal;
                FinalRough = S.Rough;
                FinalSpec = S.Spec;
                return S.Color;
            """, {"paint": expr, "relief": (expr, "RockNormal"), "rough": (expr, "Finish"), "coals": (expr, "Coals"),
                  "worldCm": inputs["worldCm"], **weather_inputs(material, Heights="ShelterHeight")},
                outputs={"FinalNormal": 3, "FinalRough": 1, "FinalSpec": 1})
            for key, prop in (("", "BASE_COLOR"), ("FinalNormal", "NORMAL"), ("FinalRough", "ROUGHNESS"),
                              ("FinalSpec", "SPECULAR")):
                attach(weather, key, prop)
            outputs = {"Coals": "EMISSIVE_COLOR"}
        for key, prop in outputs.items():
            attach(expr, key, prop)
        save_compiled_material(material)
    return surface, material.get_path_name()


def make_reveal_materials():
    """The nearest protected silhouette wins, including alpha-cut illustrations."""
    graph = unreal.MaterialEditingLibrary
    def wire(source, output, target, name):
        if not graph.connect_material_expressions(source, output, target, name):
            raise RuntimeError(f"Could not connect reveal material input {name}.")
    def custom_inputs(*names):
        inputs = []
        for name in names:
            item = unreal.CustomInput()
            item.set_editor_property("input_name", name)
            inputs.append(item)
        return inputs

    mask = new_material("PictureSilhouette")
    mask.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mask.set_editor_property("two_sided", True)
    mask.set_editor_property("opacity_mask_clip_value", .5)
    def node(kind):
        return graph.create_material_expression(mask, kind)
    def vector(name):
        value = node(unreal.MaterialExpressionVectorParameter)
        value.set_editor_property("parameter_name", name)
        return value
    pic = node(unreal.MaterialExpressionTextureObjectParameter)
    pic.set_editor_property("parameter_name", "Picture")
    pic.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    uv = node(unreal.MaterialExpressionTextureCoordinate)
    frame_vec = vector("Frame")
    extent = vector("SizeCm")
    mask.set_editor_property("tangent_space_normal", False)
    normal = node(unreal.MaterialExpressionCustom)
    normal.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    normal.set_editor_property("inputs", custom_inputs("uv", "extent"))
    # The original painted front has a rounded normal, with a smaller vertical
    # component. Its lighting can change across the figure as a nearby fire moves.
    normal.set_editor_property("code", """
        if (extent.z > .5) return float3(0, 0, 1);
        float across = uv.x * 2 - 1;
        float3 right = normalize(float3(View.ViewRight.xy, 0));
        float3 front = float3(-right.y, right.x, 0);
        return normalize(right * across + front * sqrt(max(.08, 1-across*across))
            + float3(0,0,(.5-uv.y)*.7*extent.y/max(1.,extent.x)));
    """)
    wire(uv, "", normal, "uv")
    wire(extent, "", normal, "extent")
    scalar = unreal.MaterialExpressionScalarParameter
    pic_inputs = {
        "pic": pic, "uv": uv, "frame": frame_vec, "extent": extent,
        "world": node(unreal.MaterialExpressionWorldPosition),
        **weather_inputs(mask),
    }
    for index, name in enumerate(("wet", "snowy", "openSky", "living")):
        pic_inputs[name] = parameter(mask, scalar, name.capitalize(), 0)
        pic_inputs[name].set_editor_property("use_custom_primitive_data", True)
        pic_inputs[name].set_editor_property("primitive_data_index", index)
    painted = shader_node(mask, AIR + """
        float2 fuv = float2(uv.x * frame.x + frame.y, uv.y);
        float4 c = Texture2DSample(pic, picSampler, fuv);
        float aUp1 = uv.y > .028 ? Texture2DSample(pic, picSampler, float2(fuv.x, fuv.y - .028)).a : 0;
        float aUp2 = uv.y > .062 ? Texture2DSample(pic, picSampler, float2(fuv.x, fuv.y - .062)).a : 0;
        float3 col = c.rgb;
        OLPictureWeather(col, Rough, Spec, Air, world, uv, extent.xyz, aUp1, aUp2, float4(wet, snowy, openSky, living));
        Alpha = c.a;
        return col;
    """, pic_inputs, outputs={"Alpha": 1, "Rough": 1, "Spec": 1})
    for source, output, prop in ((painted, "", unreal.MaterialProperty.MP_BASE_COLOR),
                                 (painted, "Alpha", unreal.MaterialProperty.MP_OPACITY_MASK),
                                 (painted, "Rough", unreal.MaterialProperty.MP_ROUGHNESS),
                                 (painted, "Spec", unreal.MaterialProperty.MP_SPECULAR),
                                 (normal, "", unreal.MaterialProperty.MP_NORMAL)):
        if not graph.connect_material_property(source, output, prop):
            raise RuntimeError(f"Could not connect the painted surface to {prop}.")
    facing = node(unreal.MaterialExpressionCustom)
    facing.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    facing.set_editor_property("inputs", custom_inputs("uv", "extent", "centre", "position"))
    facing.set_editor_property("code", """
        float3 right = extent.z > .5 ? float3(0, 1, 0) : View.ViewRight;
        float3 up = extent.z > .5 ? float3(1, 0, 0) : View.ViewUp;
        return centre - position + right * ((uv.x-.5)*extent.x) + up * ((.5-uv.y)*extent.y);
    """)
    for source, name in ((uv, "uv"), (extent, "extent"), (node(unreal.MaterialExpressionObjectPositionWS), "centre"),
                         (node(unreal.MaterialExpressionWorldPosition), "position")):
        wire(source, "", facing, name)
    if not graph.connect_material_property(facing, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("Could not orient the picture reveal toward the camera.")

    tone = new_material("SceneryReveal")
    tone.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    mix = graph.create_material_expression(tone, unreal.MaterialExpressionCustom)
    mix.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mix.set_editor_property("inputs", custom_inputs("original","nearest","world","weight","uv","hover"))
    mix.set_editor_property("code", """
        bool onTarget = weight.r > 254.5;
        float strength = onTarget ? 0 : saturate(weight.r/254);
        float gap = smoothstep(1, 6, nearest.r-world.r);
        float stipple = .80 + .20 * frac(dot(floor(uv.xy * View.ViewSizeAndInvSize.xy),float2(.754877,.569840)));
        float3 result = lerp(original.rgb, float3(.62,.66,.47), strength * gap * stipple);
        if (hover < .5 || onTarget) return result;
        const float2 offsets[4] = {float2(-2,0),float2(2,0),float2(0,-2),float2(0,2)};
        float2 sceneUV = GetDefaultSceneTextureUV(Parameters, PPI_CustomStencil);
        float2 pixel = GetSceneTextureBufferSize(PPI_CustomStencil).zw;
        [unroll] for (int i = 0; i < 4; ++i) {
            float2 tap = ClampSceneTextureUV(sceneUV + offsets[i] * pixel, PPI_CustomStencil);
            if (SceneTextureLookup(Parameters,tap,PPI_CustomStencil,false).r <= 254.5) continue;
            float targetDepth = SceneTextureLookup(Parameters,tap,PPI_CustomDepth,false).r;
            float visibleDepth = SceneTextureLookup(Parameters,tap,PPI_SceneDepth,false).r;
            if (targetDepth <= visibleDepth + 2 && targetDepth <= world.r + 2)
                return float3(.93,.96,.89);
        }
        return result;
    """)
    for name, scene_id in (("original", "PPI_POST_PROCESS_INPUT0"), ("nearest", "PPI_CUSTOM_DEPTH"),
                           ("world", "PPI_SCENE_DEPTH"), ("weight", "PPI_CUSTOM_STENCIL")):
        sample = graph.create_material_expression(tone, unreal.MaterialExpressionSceneTexture)
        sample.set_editor_property("scene_texture_id", getattr(unreal.SceneTextureId, scene_id))
        wire(sample, "", mix, name)
    pos = graph.create_material_expression(tone, unreal.MaterialExpressionScreenPosition)
    wire(pos, "", mix, "uv")
    hover = graph.create_material_expression(tone, unreal.MaterialExpressionScalarParameter)
    hover.set_editor_property("parameter_name", "HoverEnabled")
    wire(hover, "", mix, "hover")
    if not graph.connect_material_property(mix, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not attach the scenery reveal to the world view.")
    return {"pictureMask": save_compiled_material(mask), "sceneReveal": save_compiled_material(tone)}


def foliage_material():
    """One masked leaf shader for the selected scenery; opaque trunks use their own shader."""
    material = new_material("Canopy")
    graph = unreal.MaterialEditingLibrary
    graph.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    material.set_editor_property("shading_model", next(getattr(unreal.MaterialShadingModel, key) for key in dir(unreal.MaterialShadingModel) if key.endswith("_FOLIAGE")))
    node = lambda kind: graph.create_material_expression(material, kind)
    def wire(source, output, target, pin):
        if not graph.connect_material_expressions(source, output, target, pin):
            raise RuntimeError(f"Could not connect leaf material input {pin}")
    def result(source, output, prop):
        if not graph.connect_material_property(source, output, prop):
            raise RuntimeError(f"Could not connect leaf material output {prop}")
    leaf = node(unreal.MaterialExpressionTextureSampleParameter2D)
    leaf.set_editor_property("parameter_name", "Leaf")
    leaf.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    relief = node(unreal.MaterialExpressionTextureSampleParameter2D)
    relief.set_editor_property("parameter_name", "LeafNormal")
    relief.set_editor_property("texture", unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"))
    relief.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    result(relief, "RGB", unreal.MaterialProperty.MP_NORMAL)
    roughness = node(unreal.MaterialExpressionScalarParameter)
    roughness.set_editor_property("parameter_name", "LeafRoughness")
    roughness.set_editor_property("default_value", .5)
    tint = node(unreal.MaterialExpressionVectorParameter)
    tint.set_editor_property("parameter_name", "Tint")
    vertex = node(unreal.MaterialExpressionVertexColor)
    color = node(unreal.MaterialExpressionMultiply)
    wire(leaf, "RGB", color, "A")
    wire(tint, "", color, "B")
    painted = node(unreal.MaterialExpressionMultiply)
    wire(color, "", painted, "A")
    wire(vertex, "", painted, "B")
    # The selected thin-leaf art gathers diffuse light through both faces.
    # Use the foliage shading model so unlit crowns still require sky or a fire.
    position = node(unreal.MaterialExpressionWorldPosition)
    coords = node(unreal.MaterialExpressionTextureCoordinate)
    coords.set_editor_property("coordinate_index", 1)
    diffuse = node(unreal.MaterialExpressionCustom)
    diffuse.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    leaves = []
    for name in ("pigment", "site", "growth"):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        leaves.append(pin)
    diffuse.set_editor_property("inputs", leaves)
    diffuse.set_editor_property("code", """
        float3 p = site * .01;
        float stand = .5 + .31 * sin(dot(p.xy,float2(.74,.28))) + .19 * cos(dot(p.xy,float2(-.32,.61)));
        float hue = .5 + .33 * sin(p.x*.41+p.y*.14+p.z*.5) + .17*cos(p.y*.62-p.x*.3);
        float3 light = lerp(float3(.72,1.01,1.06),float3(1.26,1.11,.84),stand);
        // Growth is the root-to-tip weight also used by wind. Fallen and
        // shaded blades stay cooler while new tips transmit more sunlight.
        float tip = smoothstep(.13,.84,growth.x);
        float3 scatter = lerp(float3(.90,.98,1.04),float3(1.37,1.17,1.06),tip);
        return pigment * light * scatter * lerp(float3(.70,.89,.83),float3(1.17,1.13,.92),hue);
    """)
    wire(painted, "", diffuse, "pigment")
    wire(position, "", diffuse, "site")
    wire(coords, "", diffuse, "growth")
    alpha = node(unreal.MaterialExpressionMultiply)
    wire(leaf, "A", alpha, "A")
    opacity = node(unreal.MaterialExpressionComponentMask)
    opacity.set_editor_property("r", False)
    opacity.set_editor_property("g", True)
    wire(coords, "", opacity, "")
    wire(opacity, "", alpha, "B")
    # The two RGB scans store the empty fringe as black instead of alpha.
    cut = node(unreal.MaterialExpressionScalarParameter)
    cut.set_editor_property("parameter_name", "BlackClip")
    edge = node(unreal.MaterialExpressionCustom)
    edge.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    fringe = []
    for name in ("albedo", "mask", "keying", "site", "eye"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        fringe.append(item)
    edge.set_editor_property("inputs", fringe)
    # Cull only thin leaf cards right against the lens. Trunks still own all
    # original query triangles, and keep their normal shadow and camera response.
    edge.set_editor_property("code", """
        float nearFade = smoothstep(106.,217.,length(site-eye));
        return mask * nearFade * lerp(1.,""" + SCAN_EDGE + """,keying);
    """)
    wire(position, "", edge, "site")
    wire(node(unreal.MaterialExpressionCameraPositionWS), "", edge, "eye")
    wire(leaf, "RGB", edge, "albedo")
    wire(alpha, "", edge, "mask")
    wire(cut, "", edge, "keying")
    result(edge, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    # A plant's own height is known only to its vertices, so they work out how far each point stands above the
    # root and how far wind lays it over, and hand both to the pixels.
    sway = shader_node(material, AIR + """
        float lean;
        float3 offset = OLSway(pos.xy, weight.x, height, seconds, Air, lean);
        Stand = float3(weight.x * height * 100, height > .01 ? 1 - smoothstep(.7, 1.6, height) : 0, lean);
        return offset;
    """, {"weight": coords, "height": node(unreal.MaterialExpressionPerInstanceCustomData), "pos": position,
          "seconds": node(unreal.MaterialExpressionTime), **weather_inputs(material)}, outputs={"Stand": 3})
    result(sway, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    stand = node(unreal.MaterialExpressionVertexInterpolator)
    wire(sway, "Stand", stand, "")
    weather = shader_node(material, AIR + """
        FOLSurface S = { paint, up, rough, .13, 1 };
        float through = OLLeafWeather(S, Air, stand, growth.x);
        FinalRough = S.Rough;
        FinalSpec = S.Spec;
        Transmitted = S.Color * (.81 * through);
        return S.Color;
    """, {"paint": diffuse, "up": node(unreal.MaterialExpressionPixelNormalWS), "rough": roughness, "stand": stand,
          "growth": coords, **weather_inputs(material)},
        outputs={"FinalRough": 1, "FinalSpec": 1, "Transmitted": 3})
    for output, prop in (("", "BASE_COLOR"), ("FinalRough", "ROUGHNESS"), ("FinalSpec", "SPECULAR"),
                         ("Transmitted", "SUBSURFACE_COLOR")):
        attach(weather, output, prop)
    save_compiled_material(material)
    return material


def bark_material(scans):
    """Weather the existing trunk geometry at world scale, retaining each imported wood tint."""
    graph = unreal.MaterialEditingLibrary
    material = new_material("Trunk")
    graph.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    node = lambda kind: graph.create_material_expression(material, kind)
    material.set_editor_property("tangent_space_normal", False)
    wood = node(unreal.MaterialExpressionCustom)
    wood.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in ("pos", "tone", "color", "root", "barkMap", "BarkColor", "BarkNormal",
                 "sourceNormal", "scanned"):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    wood.set_editor_property("inputs", pins)
    out = unreal.CustomOutput()
    out.set_editor_property("output_name", "Relief")
    out.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    wood.set_editor_property("additional_outputs", [out])
    wood.set_editor_property("code", """
        // Project up the shaft in metres. Keep the released UV tint and the
        // actual branch normals while adding the scan's furrows and moss.
        float3 p = pos * .01;
        float3 n = normalize(Parameters.TangentToWorld[2]);
        float2 w = pow(abs(n.xy),4);
        w /= max(w.x+w.y,.001);
        float2 warp = .024 * sin(p.yx * 5.5 + p.z * 2.8);
        float2 a = float2(p.y+warp.x,-p.z*.5);
        float2 b = float2(p.x+warp.y,-p.z*.5) + float2(.47,.18);
        float3 bark = Texture2DSample(BarkColor,BarkColorSampler,a).rgb*w.x
                    + Texture2DSample(BarkColor,BarkColorSampler,b).rgb*w.y;
        float2 nx = Texture2DSample(BarkNormal,BarkNormalSampler,a).rg*2-1;
        float2 ny = Texture2DSample(BarkNormal,BarkNormalSampler,b).rg*2-1;
        float3 delta = float3(ny.x*w.y, nx.x*w.x, -nx.y*w.x - ny.y*w.y);
        Relief = normalize(n + .95 * (delta - n * dot(delta,n)));
        float3 source = tone * color * barkMap;
        float hue = saturate(.43 + .22*sin(p.x*.7) + .28*cos(p.y*.43));
        float3 woodColor = lerp(float3(.84,.88,.81),float3(1.32,1.13,.91),hue);
        float heel = saturate(1 - root.x*4.4 + .11*sin(p.y*13+p.x*21));
        float3 wood = (bark * woodColor * .84 + .018 + .25 * source);
        // On a scanned tree keep the species' own grain and normal. Only
        // weather the lower shaft, with a broken moss line against the litter.
        if (scanned > .5)
        {
            // The height weight is curved for wind on some forms. Keep
            // the green fringe low on those trunks as well.
            float wear = .58 * (1 - smoothstep(.045, .4, root.x));
            float3 grain = mul(sourceNormal, Parameters.TangentToWorld);
            Relief = normalize(lerp(grain, Relief, wear));
            wood = lerp(source, wood, wear);
            heel *= (1 - smoothstep(.045, .14, root.x)) * (.52 + .48 * saturate(bark.g * 7.));
        }
        return wood * lerp(float3(1,1,1),float3(.37,.51,.29),heel);
    """)
    for name, source in scans.items():
        texture = unreal.load_asset(import_texture(source, PRESENTATION))
        sample = node(unreal.MaterialExpressionTextureObject)
        if name.endswith("Normal"):
            texture.set_editor_property("srgb", False)
            texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            if not unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(texture, False):
                raise RuntimeError("Could not save the bark normal map.")
            sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        sample.set_editor_property("texture", texture)
        if not graph.connect_material_expressions(sample, "", wood, name):
            raise RuntimeError(f"Could not bind the bark texture {name}.")
    tint = node(unreal.MaterialExpressionVectorParameter)
    tint.set_editor_property("parameter_name", "Tint")
    uv = node(unreal.MaterialExpressionTextureCoordinate)
    uv.set_editor_property("coordinate_index", 1)
    bark_map = node(unreal.MaterialExpressionTextureSampleParameter2D)
    bark_map.set_editor_property("parameter_name", "Bark")
    bark_map.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    if not graph.connect_material_expressions(bark_map, "RGB", wood, "barkMap"):
        raise RuntimeError("Could not connect the bark atlas.")
    normal = node(unreal.MaterialExpressionTextureSampleParameter2D)
    normal.set_editor_property("parameter_name", "WoodNormal")
    normal.set_editor_property("texture", unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"))
    normal.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    scanned = node(unreal.MaterialExpressionScalarParameter)
    scanned.set_editor_property("parameter_name", "ScannedBark")
    if not (graph.connect_material_expressions(normal, "RGB", wood, "sourceNormal")
            and graph.connect_material_expressions(scanned, "", wood, "scanned")):
        raise RuntimeError("Could not connect scanned wood detail.")
    for src, name in ((node(unreal.MaterialExpressionWorldPosition), "pos"), (tint, "tone"),
                      (node(unreal.MaterialExpressionVertexColor), "color"), (uv, "root")):
        if not graph.connect_material_expressions(src, "", wood, name):
            raise RuntimeError(f"Could not connect bark input {name}.")
    matte = node(unreal.MaterialExpressionScalarParameter)
    matte.set_editor_property("parameter_name", "WoodRoughness")
    matte.set_editor_property("default_value", .89)
    weather = shader_node(material, AIR + """
        // Subtle furrow occlusion on dry bark; OLBarkWeather deepens crevices and adds vertical wet streaks.
        float dryShade = lerp(.78, 1., saturate(dot(paint, float3(.2126,.7152,.0722)) * 5.));
        FOLSurface S = { paint, relief, rough, .20, dryShade };
        OLBarkWeather(S, Air, pos, normalize(Parameters.TangentToWorld[2]), root.x);
        FinalNormal = S.Normal;
        FinalRough = S.Rough;
        FinalSpec = S.Spec;
        FinalShade = S.Shade;
        return S.Color;
    """, {"paint": wood, "relief": (wood, "Relief"), "rough": matte,
          "pos": node(unreal.MaterialExpressionWorldPosition), "root": uv, **weather_inputs(material)},
        outputs={"FinalNormal": 3, "FinalRough": 1, "FinalSpec": 1, "FinalShade": 1})
    for output, prop in (("", "BASE_COLOR"), ("FinalNormal", "NORMAL"), ("FinalRough", "ROUGHNESS"),
                         ("FinalSpec", "SPECULAR"), ("FinalShade", "AMBIENT_OCCLUSION")):
        attach(weather, output, prop)
    save_compiled_material(material)
    return material


def dress_leaves(mesh, source, master, bark, destination, tree):
    gltf = json.loads(Path(source).read_text())
    styles = {m["name"]: m for m in gltf["materials"]}
    for slot, entry in enumerate(mesh.get_editor_property("static_materials")):
        key = str(entry.get_editor_property("imported_material_slot_name"))
        scanned = tree and key.startswith("Decorative")
        trunk = key.startswith("Solid") or scanned
        if not (trunk or key.startswith("Foliage")):
            continue
        paint = styles[key]
        pbr = paint["pbrMetallicRoughness"]
        instance = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            key + "Canopy", destination, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        editor = unreal.MaterialEditingLibrary
        editor.set_material_instance_parent(instance, bark if trunk else master)
        if paint.get("extras", {}).get("scanBlackClip"):
            editor.set_material_instance_scalar_parameter_value(instance, "BlackClip", 1.)
        tint = pbr["baseColorFactor"]
        # Keep the green channel in scanned crowns in balance with the
        # sunlit meadow. The bark and ground cover have independent tints.
        if tree and not trunk:
            tint = [tint[0], .88 * tint[1], tint[2], tint[3]]
        elif paint.get("extras", {}).get("meadow"):
            tint = [1.54 * tint[0], 1.49 * tint[1], 1.28 * tint[2], tint[3]]
        editor.set_material_instance_vector_parameter_value(instance, "Tint", unreal.LinearColor(*tint))
        def imported_texture(slot_info):
            image = gltf["textures"][slot_info["index"]]["source"]
            name = Path(gltf["images"][image]["uri"]).stem
            texture = unreal.load_asset(f"{destination}/{Path(source).stem}/Textures/{name}")
            if not texture:
                raise RuntimeError(f"Imported scenery texture {name} is missing from {destination}.")
            return name, texture
        if scanned:
            _, normal = imported_texture(paint["normalTexture"])
            editor.set_material_instance_texture_parameter_value(instance, "WoodNormal", normal)
            editor.set_material_instance_scalar_parameter_value(instance, "WoodRoughness", pbr["roughnessFactor"])
            editor.set_material_instance_scalar_parameter_value(instance, "ScannedBark", 1.)
        elif "normalTexture" in paint and not trunk:
            _, normal = imported_texture(paint["normalTexture"])
            editor.set_material_instance_texture_parameter_value(instance, "LeafNormal", normal)
            editor.set_material_instance_scalar_parameter_value(instance, "LeafRoughness", pbr["roughnessFactor"])
        # Use half coverage for leaf masks. Preserve that same cut through
        # the mip chain so filtered shadows keep the scanned openings.
        cutoff = paint.get("alphaCutoff", 0.01)
        if tree and not trunk:
            cutoff = max(.5, cutoff)
        if "baseColorTexture" in pbr:
            name, texture = imported_texture(pbr["baseColorTexture"])
            if not trunk and "alphaCutoff" in paint and not paint.get("extras", {}).get("scanBlackClip"):
                # An ordinary average eventually drops every fine fir needle
                # below the mask threshold. Preserve the covered fraction.
                texture.set_editor_property("alpha_coverage_thresholds",
                                            unreal.Vector4(0., 0., 0., cutoff))
                texture.set_editor_property("do_scale_mips_for_alpha_coverage", True)
                if not unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(texture, False):
                    raise RuntimeError(f"Could not save coverage settings for {name}.")
            editor.set_material_instance_texture_parameter_value(instance, "Bark" if trunk else "Leaf", texture)
        overrides = instance.get_editor_property("base_property_overrides")
        if scanned and paint.get("doubleSided"):
            overrides.set_editor_property("override_two_sided", True)
            overrides.set_editor_property("two_sided", True)
        overrides.set_editor_property("override_opacity_mask_clip_value", True)
        overrides.set_editor_property("opacity_mask_clip_value", cutoff)
        instance.set_editor_property("base_property_overrides", overrides)
        editor.update_material_instance(instance)
        unreal.EditorAssetLibrary.save_loaded_asset(instance)
        mesh.set_material(slot, instance)


def import_scenery(source, destination, master, bark, conventional, tree):
    meshes = [asset for asset in import_assets(Path(source), destination) if isinstance(asset, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one static scenery mesh for {source}.")
    mesh = meshes[0]
    # The Python commandlet loads the mesh editor class without starting its UI
    # subsystem. Its section methods operate only on the mesh passed to them.
    editor = unreal.get_default_object(unreal.StaticMeshEditorSubsystem)
    if conventional:
        keep_source_detail(mesh)
    dress_leaves(mesh, source, master, bark, destination, tree)
    slots = mesh.get_editor_property("static_materials")
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    prepare_material_usage(slots, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    has_solid_section = False
    for section in range(mesh.get_num_sections(0)):
        slot = editor.get_lod_material_slot(mesh, 0, section)
        if not 0 <= slot < len(slots):
            raise RuntimeError(f"Missing scenery material for {source} section {section}.")
        name = str(slots[slot].get_editor_property("imported_material_slot_name"))
        # Weathering the bark never adds camera or cursor geometry.
        if not name.startswith(("Solid", "Foliage", "Decorative")):
            raise RuntimeError(f"Missing scenery material role in {source} section {section}.")
        solid = name.startswith("Solid")
        has_solid_section |= solid
        if editor.is_section_collision_enabled(mesh, 0, section) != solid:
            editor.enable_section_collision(mesh, solid, 0, section)
    # Use the same selected wood triangles for pointer rays and the camera sphere.
    # The importer's default convex hull would obstruct the space between branches.
    if not has_solid_section:
        # Projected screen size selects the cheaper decorative scan, independent
        # of query meshes. Always keep the complete shape for close inspection.
        reductions = unreal.StaticMeshReductionOptions()
        reductions.set_editor_property("auto_compute_lod_screen_size", False)
        levels = []
        # The grass scans also form overlapping half-metre clumps. Keep
        # individual flowers near the viewer, then simplify stems sooner
        # than shrubs. Preserve the tree silhouette through the middle view.
        if conventional and Path(source).stem.startswith("Grass"):
            distant = ((.65, .057), (.25, .030), (.075, .014))
        elif conventional and Path(source).stem.startswith("Shrub"):
            distant = ((.68, .022), (.29, .009))
        else:
            distant = ((.58, .115), (.20, .042))
        for ratio, threshold in ((1., 1.), *distant):
            level = unreal.StaticMeshReductionSettings()
            level.set_editor_property("percent_triangles", ratio)
            level.set_editor_property("screen_size", threshold)
            levels.append(level)
        reductions.set_editor_property("reduction_settings", levels)
        if editor.set_lods(mesh, reductions) < 0:
            raise RuntimeError(f"Could not reduce distant scenery for {source}.")
        if conventional:
            if editor.get_nanite_settings(mesh).get_editor_property("enabled"):
                raise RuntimeError(f"Expected conventional LODs for {source}.")
            counts = [mesh.get_num_triangles(i) for i in range(len(levels))]
            unreal.log(f"Scenery render triangles for {Path(source).stem} by LOD: {counts}")
    if has_solid_section:
        mesh.get_editor_property("body_setup").set_editor_property(
            "collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        )
    if not assets.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Could not save scenery collision for {source}.")
    return mesh.get_path_name()


def run(request):
    global materials_only
    plan = json.loads(request.read_text(encoding="utf-8"))
    materials_only = plan.get("onlyMaterials", False)
    if materials_only:
        foliage_material()
        bark_material(plan["barkScans"])
        make_fire_materials(plan["draft"])
        make_reveal_materials()
        scan_cutout_material()
        contact_leaf_material()
        make_terrain_material(plan["groundPaint"], plan["substrate"], plan["surfaceScans"])
        make_weather_materials(plan["substrate"])
        return
    bindings, clips = {}, {}
    for number, (appearance, source) in enumerate(plan["models"].items()):
        bindings[appearance], clips[appearance] = import_model(
            Path(source), f"/Game/CurrentArt/Model{number}", plan.get("combatFits", {}).get(appearance),
            plan.get("extraClips", {}).get(appearance, [])
        )
    if plan.get("onlyCombatFits"):
        return
    scenery = {}
    canopy = foliage_material()
    bark = bark_material(plan["barkScans"])
    for number, (appearance, source) in enumerate(plan["scenery"].items()):
        scenery[appearance] = import_scenery(source, f"/Game/CurrentArt/Scenery{number}", canopy, bark,
                                             appearance in plan["conventionalModels"], appearance in plan["treeModels"])
    illustrations = {
        appearance: import_texture(source, f"/Game/CurrentArt/Illustration{number}")
        for number, (appearance, source) in enumerate(plan["illustrations"].items())
    }
    map_texture = import_texture(plan["map"], "/Game/CurrentArt/Map")
    frames = {style: import_texture(source, f"/Game/CurrentArt/CharacterFrame{number}")
              for number, (style, source) in enumerate(plan["characterFrames"].items())}
    seal = import_texture(plan["menuSeal"], "/Game/CurrentArt/Interface")
    hearth, fire = make_fire_materials(plan["draft"])
    surfaces = make_terrain_material(plan["groundPaint"], plan["substrate"], plan["surfaceScans"])
    make_weather_materials(plan["substrate"])
    request.with_name("art-bindings.json").write_text(
        json.dumps({**make_reveal_materials(), "readerArt": {key: import_texture(path, "/Game/CurrentArt/ReaderArt")
                                for key, path in plan["readerArt"].items()},
                    "contacts": import_static_contacts(plan["contacts"], plan["hearths"], hearth),
                    "fireVolume": fire, "clips": clips,
                    **surfaces, "scenery": scenery, "models": bindings,
                    "characterFrames": frames, "illustrations": illustrations, "map": map_texture, "menuSeal": seal}),
        encoding="utf-8",
    )


run(Path(__file__).with_name("art-request.json"))
