"""Import the released models and map using the stock Unreal editor commandlet."""

import json
import math
from pathlib import Path

import unreal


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


def import_texture(source, destination):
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


def make_terrain_material(ground_paint, substrate, scans):
    """Build a lit, world-aligned surface shared by slabs, prisms and outcrops."""
    destination = "/Game/CurrentArt/Presentation"
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "TerrainTiles", destination, unreal.Material, unreal.MaterialFactoryNew()
    )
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
    properties = {
        "GroundOcclusion": unreal.MaterialProperty.MP_AMBIENT_OCCLUSION,
        "PaintSpecular": unreal.MaterialProperty.MP_SPECULAR,
        "SurfaceRoughness": unreal.MaterialProperty.MP_ROUGHNESS,
        "SurfaceNormal": unreal.MaterialProperty.MP_NORMAL,
    }
    outputs = []
    for name in properties:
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
            and graph.connect_material_expressions(tint, "", paint, "B")
            and graph.connect_material_property(paint, "", unreal.MaterialProperty.MP_BASE_COLOR)
            and all(graph.connect_material_property(layer, key, prop) for key, prop in properties.items())):
        raise RuntimeError("Could not bind outdoor material outputs.")
    return {"terrainMaterial": save_compiled_material(material),
            "riverMaterial": make_river_material(destination, inputs["grain"].get_editor_property("texture"))}


def make_river_material(destination, grain):
    """Cook the native Single Layer Water pass, using the same detail atlas as the bed."""
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "RiverSurface", destination, unreal.Material, unreal.MaterialFactoryNew())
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
    waves.set_editor_property("code", Path(__file__).with_name("RiverSurface.ush").read_text(encoding="utf-8"))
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


def connect_shader(material, name, inputs, outputs):
    """Run one .ush file as the whole material. The first output is the shader's return value."""
    graph = unreal.MaterialEditingLibrary
    expr = graph.create_material_expression(material, unreal.MaterialExpressionCustom)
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
    expr.set_editor_property("code", Path(__file__).with_name(name + ".ush").read_text(encoding="utf-8"))
    for key, value in inputs.items():
        if not graph.connect_material_expressions(value, "", expr, key):
            raise RuntimeError(f"Could not connect {name}.{key}")
    for key, prop in outputs.items():
        if not graph.connect_material_property(expr, key, getattr(unreal.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(f"Could not wire {name}.{prop}")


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
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.Material, unreal.MaterialFactoryNew())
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
                          sceneZ=node(unreal.MaterialExpressionSceneDepth))
            outputs = {"": "EMISSIVE_COLOR", "Coverage": "OPACITY"}
        connect_shader(material, name, inputs, outputs)
        save_compiled_material(material)
    return surface, material.get_path_name()


def make_building_materials(surfaces):
    """Lit scans for the three surfaces a building part can have, and the light its plan is drawn with."""
    folder = "/Game/CurrentArt/Building"
    graph = unreal.MaterialEditingLibrary
    made = {}
    def new(name):
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.Material, unreal.MaterialFactoryNew())
        return material, lambda kind: graph.create_material_expression(material, kind)
    for name, scan in surfaces.items():
        material, node = new("Building" + name)
        outputs = {"Color": [("RGB", None)], "Normal": [("RGB", "NORMAL")],
                   "Finish": [("R", "AMBIENT_OCCLUSION"), ("G", "ROUGHNESS")]}
        for kind, pins in outputs.items():
            texture = unreal.load_asset(import_texture(scan[kind], folder))
            sampler = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
            if kind != "Color":
                texture.set_editor_property("srgb", False)
                normal = kind == "Normal"
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP
                                            if normal else unreal.TextureCompressionSettings.TC_MASKS)
                sampler = (unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal
                           else unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
                if not unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(texture, False):
                    raise RuntimeError(f"Could not save the {name} {kind} map.")
            sample = node(unreal.MaterialExpressionTextureSample)
            sample.set_editor_property("texture", texture)
            sample.set_editor_property("sampler_type", sampler)
            if kind == "Color":
                tint = node(unreal.MaterialExpressionConstant3Vector)
                tint.set_editor_property("constant", unreal.LinearColor(*scan["tint"], 1))
                paint = node(unreal.MaterialExpressionMultiply)
                if not (graph.connect_material_expressions(sample, "RGB", paint, "A")
                        and graph.connect_material_expressions(tint, "", paint, "B")):
                    raise RuntimeError(f"Could not tint {name}.")
                sample, pins = paint, [("", "BASE_COLOR")]
            for pin, prop in pins:
                if not graph.connect_material_property(sample, pin, getattr(unreal.MaterialProperty, "MP_" + prop)):
                    raise RuntimeError(f"Could not wire {name}.{prop}")
        made[name] = save_compiled_material(material)
    material, node = new("BuildingPlan")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ALPHA_COMPOSITE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    inputs = {"worldCm": node(unreal.MaterialExpressionWorldPosition), "normal": node(unreal.MaterialExpressionVertexNormalWS),
              "towardEye": node(unreal.MaterialExpressionCameraVectorWS), "time": node(unreal.MaterialExpressionTime),
              "exitZ": node(unreal.MaterialExpressionPixelDepth), "sceneZ": node(unreal.MaterialExpressionSceneDepth)}
    for index, name in enumerate(("uv", "size", "look"), 1):
        inputs[name] = node(unreal.MaterialExpressionTextureCoordinate)
        inputs[name].set_editor_property("coordinate_index", index)
    for name, parameter in (("ground", "GroundHeight"), ("drawnAt", "DrawnAt"), ("still", "ReducedMotion")):
        inputs[name] = node(unreal.MaterialExpressionScalarParameter)
        inputs[name].set_editor_property("parameter_name", parameter)
    connect_shader(material, "BuildingPlan", inputs, {"": "EMISSIVE_COLOR", "Coverage": "OPACITY"})
    made["Plan"] = save_compiled_material(material)
    return made


def make_reveal_materials():
    """The nearest protected silhouette wins, including alpha-cut illustrations."""
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    graph = unreal.MaterialEditingLibrary
    def new(name):
        return tools.create_asset(name, "/Game/CurrentArt/Presentation", unreal.Material, unreal.MaterialFactoryNew())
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

    mask = new("PictureSilhouette")
    mask.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mask.set_editor_property("two_sided", True)
    mask.set_editor_property("opacity_mask_clip_value", .5)
    def node(kind):
        return graph.create_material_expression(mask, kind)
    def vector(name):
        value = node(unreal.MaterialExpressionVectorParameter)
        value.set_editor_property("parameter_name", name)
        return value
    tex = node(unreal.MaterialExpressionTextureSampleParameter2D)
    tex.set_editor_property("parameter_name", "Picture")
    tex.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    uv = node(unreal.MaterialExpressionTextureCoordinate)
    frame_uv = node(unreal.MaterialExpressionCustom)
    frame_uv.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    frame_uv.set_editor_property("inputs", custom_inputs("uv", "frame"))
    frame_uv.set_editor_property("code", "return float2(uv.x * frame.x + frame.y, uv.y);")
    wire(uv, "", frame_uv, "uv")
    wire(vector("Frame"), "", frame_uv, "frame")
    wire(frame_uv, "", tex, "")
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
    extent = vector("SizeCm")
    wire(extent, "", normal, "extent")
    matte = node(unreal.MaterialExpressionConstant)
    for source, output, prop in ((tex, "RGB", unreal.MaterialProperty.MP_BASE_COLOR),
                                 (tex, "A", unreal.MaterialProperty.MP_OPACITY_MASK),
                                 (matte, "", unreal.MaterialProperty.MP_SPECULAR),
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

    tone = new("SceneryReveal")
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
    path = "/Game/CurrentArt/Presentation"
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    material = tools.create_asset("Canopy", path, unreal.Material, unreal.MaterialFactoryNew())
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
    result(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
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
    result(diffuse, "", unreal.MaterialProperty.MP_BASE_COLOR)
    transmitted = node(unreal.MaterialExpressionMultiply)
    transmitted.set_editor_property("const_b", .81)
    wire(diffuse, "", transmitted, "A")
    result(transmitted, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    matte = node(unreal.MaterialExpressionConstant)
    matte.set_editor_property("r", .13)
    result(matte, "", unreal.MaterialProperty.MP_SPECULAR)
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
        return mask * nearFade * lerp(1.,smoothstep(.006,.022,max(albedo.r,max(albedo.g,albedo.b))),keying);
    """)
    wire(position, "", edge, "site")
    wire(node(unreal.MaterialExpressionCameraPositionWS), "", edge, "eye")
    wire(leaf, "RGB", edge, "albedo")
    wire(alpha, "", edge, "mask")
    wire(cut, "", edge, "keying")
    result(edge, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    scale = node(unreal.MaterialExpressionPerInstanceCustomData)
    time = node(unreal.MaterialExpressionTime)
    sway = node(unreal.MaterialExpressionCustom)
    sway.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for name in ("weight", "height", "pos", "seconds"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    sway.set_editor_property("inputs", inputs)
    sway.set_editor_property("code", """
        float phase = dot(pos.xy, float2(.003,-.005));
        float gust = sin(phase + seconds * 1.35) + .25 * sin(phase * 2.8 + seconds * 3);
        float bend = weight.x * weight.x * height * (1 + 8 * exp(-.45 * height)) * .56;
        gust += .18*sin(8.2*phase + seconds*3.25 + weight.x*4.);
        return float3(.51,-.86,0) * bend * gust;
    """)
    for source, output, name in ((coords, "", "weight"), (scale, "", "height"),
                                  (position, "XY", "pos"), (time, "", "seconds")):
        wire(source, output, sway, name)
    result(sway, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    save_compiled_material(material)
    return material


def bark_material(scans):
    """Weather the existing trunk geometry at world scale, retaining each imported wood tint."""
    graph = unreal.MaterialEditingLibrary
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "Trunk", "/Game/CurrentArt/Presentation", unreal.Material, unreal.MaterialFactoryNew())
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
        texture = unreal.load_asset(import_texture(source, "/Game/CurrentArt/Presentation"))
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
    if not graph.connect_material_property(wood, "Relief", unreal.MaterialProperty.MP_NORMAL):
        raise RuntimeError("Could not connect the bark relief.")
    matte = node(unreal.MaterialExpressionScalarParameter)
    matte.set_editor_property("parameter_name", "WoodRoughness")
    matte.set_editor_property("default_value", .89)
    if not (graph.connect_material_property(wood, "", unreal.MaterialProperty.MP_BASE_COLOR)
            and graph.connect_material_property(matte, "", unreal.MaterialProperty.MP_ROUGHNESS)):
        raise RuntimeError("Could not connect wood shading.")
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
    plan = json.loads(request.read_text(encoding="utf-8"))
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
    request.with_name("art-bindings.json").write_text(
        json.dumps({**make_reveal_materials(), "readerArt": {key: import_texture(path, "/Game/CurrentArt/ReaderArt")
                                for key, path in plan["readerArt"].items()},
                    "contacts": import_static_contacts(plan["contacts"], plan["hearths"], hearth),
                    "fireVolume": fire, "building": make_building_materials(plan["building"]), "clips": clips,
                    **make_terrain_material(plan["groundPaint"], plan["substrate"], plan["surfaceScans"]), "scenery": scenery, "models": bindings,
                    "characterFrames": frames, "illustrations": illustrations, "map": map_texture, "menuSeal": seal}),
        encoding="utf-8",
    )


run(Path(__file__).with_name("art-request.json"))
