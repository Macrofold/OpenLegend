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


def import_static_contacts(sources):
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
    for number, (key, source) in enumerate(sources.items()):
        meshes = [asset for asset in import_assets(Path(source), f"/Game/CurrentArt/Contact{number}", options)
                  if isinstance(asset, unreal.StaticMesh)]
        if len(meshes) != 1:
            raise RuntimeError(f"Expected one assembled static mesh for {key}.")
        contacts[key] = meshes[0].get_path_name()
    return contacts


def import_model(source, destination, fit=None):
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
    for name in ("Idle", "Run"):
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
    return [
        clips["Idle"],
        clips["Run"],
        *sorted(mesh.get_path_name() for mesh in meshes),
    ]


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


def make_terrain_material(ground_paint):
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "TerrainTiles", "/Game/CurrentArt/Presentation", unreal.Material, unreal.MaterialFactoryNew()
    )
    graph = unreal.MaterialEditingLibrary
    node = lambda kind: graph.create_material_expression(material, kind)
    position = node(unreal.MaterialExpressionWorldPosition)
    # Tile centres are integral metres. UE X points along map Z, and UE Y along -X.
    half_tile = node(unreal.MaterialExpressionConstant2Vector)
    half_tile.set_editor_property("r", 50.0)
    half_tile.set_editor_property("g", -50.0)
    offset = node(unreal.MaterialExpressionAdd)
    scale = node(unreal.MaterialExpressionVectorParameter)
    scale.set_editor_property("parameter_name", "TileScale")
    axes = node(unreal.MaterialExpressionComponentMask)
    axes.set_editor_property("r", True)
    axes.set_editor_property("g", True)
    uv = node(unreal.MaterialExpressionMultiply)
    tiles = node(unreal.MaterialExpressionTextureSampleParameter2D)
    tiles.set_editor_property("parameter_name", "TileColors")
    tiles.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    for source, output, target, pin in (
        (position, "XY", offset, "A"), (half_tile, "", offset, "B"),
        (scale, "", axes, ""), (offset, "", uv, "A"), (axes, "", uv, "B"),
        (uv, "", tiles, ""),
    ):
        if not graph.connect_material_expressions(source, output, target, pin):
            raise RuntimeError(f"Could not bind the terrain material input {target.get_name()}.{pin}.")
    # World-aligned paint uses the browser's 32 source pixels per metre. Alpha
    # selects the public tile treatment. Solid surfaces leave PaintGround at zero.
    grass, earth = [node(unreal.MaterialExpressionTextureObject) for _ in range(2)]
    for sample, kind in ((grass, "grass"), (earth, "earth")):
        path = import_texture(ground_paint[kind], "/Game/CurrentArt/Presentation")
        sample.set_editor_property("texture", unreal.load_asset(path))
    origin = node(unreal.MaterialExpressionScalarParameter)
    origin.set_editor_property("parameter_name", "MapHeight")
    enable = node(unreal.MaterialExpressionScalarParameter)
    enable.set_editor_property("parameter_name", "PaintGround")
    border = node(unreal.MaterialExpressionScalarParameter)
    border.set_editor_property("parameter_name", "BorderGrass")
    water = node(unreal.MaterialExpressionTextureObjectParameter)
    water.set_editor_property("parameter_name", "WaterDetails")
    water.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    width = node(unreal.MaterialExpressionScalarParameter)
    width.set_editor_property("parameter_name", "MapWidth")
    water_on = node(unreal.MaterialExpressionScalarParameter)
    water_on.set_editor_property("parameter_name", "PaintWater")
    water_daylight = node(unreal.MaterialExpressionScalarParameter)
    water_daylight.set_editor_property("parameter_name", "WaterDaylight")
    water_daylight.set_editor_property("default_value", 1.0)
    layer = node(unreal.MaterialExpressionCustom)
    layer.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for name in ("tile", "coord", "grass", "earth", "mapHeight", "enable", "border",
                 "water", "mapWidth", "waterOn", "waterDaylight"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    layer.set_editor_property("inputs", inputs)
    outputs = []
    for name in ("GroundOcclusion", "PaintSpecular"):
        item = unreal.CustomOutput()
        item.set_editor_property("output_name", name)
        item.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
        outputs.append(item)
    layer.set_editor_property("additional_outputs", outputs)
    layer.set_editor_property("code", """
        // Painted grass absorbs diffuse sky fill underneath real cast shadows.
        // The other materials sharing this graph retain their own sky response.
        float grassCover = max(border, enable * saturate(1 - tile.a * 2));
        GroundOcclusion = lerp(1, .09, grassCover);
        PaintSpecular = lerp(.5, .025, grassCover);
        float2 uv = float2(-coord.y * .01 + .5, mapHeight - .5 - coord.x * .01);
        float3 grassColor = Texture2DSample(grass, grassSampler, uv / 16).rgb * float3(2.25, 2.60, 2.95);
        float3 earthColor = Texture2DSample(earth, earthSampler, uv / 4).rgb;
        float3 surface = lerp(grassColor, earthColor, saturate(tile.a * 2));
        surface = lerp(lerp(tile.rgb, surface, enable * saturate(2 - 2 * tile.a)), grassColor, border);
        if (waterOn < .5) return surface;
        float2 dimensions = float2(4 * mapHeight, mapWidth);
        float2 cell = floor(float2(coord.x, -coord.y) * .01 + .5);
        float2 first = (float2(cell.x * 4, cell.y) + .5) / dimensions;
        float4 a = Texture2DSampleLevel(water, waterSampler, first, 0);
        if (a.a < .25) return surface;
        float2 pixels = floor(uv * 32);
        if (a.a < .75) {
            float band = frac(sin(dot(float2(cell.y, floor(pixels.y / 2)), float2(7.1, 51.3))) * 24735.6);
            float shore = frac(uv.x) * 32;
            if (shore < 1 + band * 2) return Texture2DSampleLevel(water, waterSampler, first + float2(1/dimensions.x,0), 0).rgb;
            return shore < 2 + band * 5 ? a.rgb : surface;
        }
        PaintSpecular = .025;
        // Carry the painted daylight ripples in diffuse color. Limit their sky
        // response so lifting the day river doesn't wash out the night water.
        GroundOcclusion = .64;
        float row = frac(sin(pixels.y * 17.3) * 3167.82);
        float2 stroke = float2(floor((pixels.x + row * 13) / 9), pixels.y);
        float mark = frac(sin(dot(stroke, float2(37.5,11.13))) * 18435.7);
        if (mark >= .58 && frac((pixels.x + row * 13)/9) <= .8) {
            float index = floor(frac(mark * 17.2) * 4);
            surface = Texture2DSampleLevel(water, waterSampler, first + float2(index / dimensions.x, 0), 0).rgb;
        }
        // Keep the exposed river's daylight paint. Under cool sky fill the
        // blue ripples stay legible without taking the green hue of the bank.
        float3 lowLight = lerp(float3(.68, .56, .8), 1, waterDaylight);
        return surface * float3(1.40, 1.55, 1.43) * lowLight;
    """)
    for source, output, name in ((tiles, "RGBA", "tile"), (position, "XY", "coord"),
                                  (grass, "", "grass"), (earth, "", "earth"),
                                  (origin, "", "mapHeight"), (enable, "", "enable"), (border, "", "border"),
                                  (water, "", "water"), (width, "", "mapWidth"),
                                  (water_on, "", "waterOn"), (water_daylight, "", "waterDaylight")):
        if not graph.connect_material_expressions(source, output, layer, name):
            raise RuntimeError(f"Could not bind the painted ground input {name}.")
    tint = node(unreal.MaterialExpressionVectorParameter)
    tint.set_editor_property("parameter_name", "SurfaceTint")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    paint = node(unreal.MaterialExpressionMultiply)
    if not (graph.connect_material_expressions(layer, "", paint, "A")
            and graph.connect_material_expressions(tint, "", paint, "B")
            and graph.connect_material_property(paint, "", unreal.MaterialProperty.MP_BASE_COLOR)
            and graph.connect_material_property(layer, "GroundOcclusion", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
            and graph.connect_material_property(layer, "PaintSpecular", unreal.MaterialProperty.MP_SPECULAR)):
        raise RuntimeError("Could not bind the authored surface colors.")
    return save_compiled_material(material)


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
    """One masked leaf shader for the selected scenery; bark keeps its imported material."""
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
    leaf_response = node(unreal.MaterialExpressionConstant3Vector)
    leaf_response.set_editor_property("constant", unreal.LinearColor(2.65, 2.48, 2.05))
    diffuse = node(unreal.MaterialExpressionMultiply)
    wire(painted, "", diffuse, "A")
    wire(leaf_response, "", diffuse, "B")
    result(diffuse, "", unreal.MaterialProperty.MP_BASE_COLOR)
    result(diffuse, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    matte = node(unreal.MaterialExpressionConstant)
    matte.set_editor_property("r", .025)
    result(matte, "", unreal.MaterialProperty.MP_SPECULAR)
    alpha = node(unreal.MaterialExpressionMultiply)
    wire(leaf, "A", alpha, "A")
    coords = node(unreal.MaterialExpressionTextureCoordinate)
    coords.set_editor_property("coordinate_index", 1)
    opacity = node(unreal.MaterialExpressionComponentMask)
    opacity.set_editor_property("r", False)
    opacity.set_editor_property("g", True)
    wire(coords, "", opacity, "")
    wire(opacity, "", alpha, "B")
    result(alpha, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    scale = node(unreal.MaterialExpressionPerInstanceCustomData)
    position = node(unreal.MaterialExpressionWorldPosition)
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
        float bend = weight.x * weight.x * height * (1 + 6 * exp(-.45 * height)) * .45;
        return float3(.51,-.86,0) * bend * gust;
    """)
    for source, output, name in ((coords, "", "weight"), (scale, "", "height"),
                                  (position, "XY", "pos"), (time, "", "seconds")):
        wire(source, output, sway, name)
    result(sway, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    save_compiled_material(material)
    return material


def dress_leaves(mesh, source, master, destination):
    gltf = json.loads(Path(source).read_text())
    styles = {m["name"]: m for m in gltf["materials"]}
    for slot, entry in enumerate(mesh.get_editor_property("static_materials")):
        key = str(entry.get_editor_property("imported_material_slot_name"))
        if not key.startswith("Foliage"):
            continue
        paint = styles[key]
        pbr = paint["pbrMetallicRoughness"]
        instance = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            key + "Canopy", destination, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        editor = unreal.MaterialEditingLibrary
        editor.set_material_instance_parent(instance, master)
        editor.set_material_instance_vector_parameter_value(instance, "Tint", unreal.LinearColor(*pbr["baseColorFactor"]))
        if "baseColorTexture" in pbr:
            image = gltf["textures"][pbr["baseColorTexture"]["index"]]["source"]
            name = Path(gltf["images"][image]["uri"]).stem
            texture = unreal.load_asset(f"{destination}/{Path(source).stem}/Textures/{name}")
            if not texture:
                raise RuntimeError(f"Imported foliage texture {name} is missing from {destination}.")
            editor.set_material_instance_texture_parameter_value(instance, "Leaf", texture)
        overrides = instance.get_editor_property("base_property_overrides")
        overrides.set_editor_property("override_opacity_mask_clip_value", True)
        overrides.set_editor_property("opacity_mask_clip_value", paint.get("alphaCutoff", 0.01))
        instance.set_editor_property("base_property_overrides", overrides)
        editor.update_material_instance(instance)
        unreal.EditorAssetLibrary.save_loaded_asset(instance)
        mesh.set_material(slot, instance)


def import_scenery(source, destination, master):
    meshes = [asset for asset in import_assets(Path(source), destination) if isinstance(asset, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one static scenery mesh for {source}.")
    mesh = meshes[0]
    # The Python commandlet loads the mesh editor class without starting its UI
    # subsystem. Its section methods operate only on the mesh passed to them.
    editor = unreal.get_default_object(unreal.StaticMeshEditorSubsystem)
    dress_leaves(mesh, source, master, destination)
    slots = mesh.get_editor_property("static_materials")
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    prepare_material_usage(slots, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    has_solid_section = False
    for section in range(mesh.get_num_sections(0)):
        slot = editor.get_lod_material_slot(mesh, 0, section)
        if not 0 <= slot < len(slots):
            raise RuntimeError(f"Missing scenery material for {source} section {section}.")
        name = str(slots[slot].get_editor_property("imported_material_slot_name"))
        if not name.startswith(("Solid", "Foliage")):
            raise RuntimeError(f"Missing scenery material role in {source} section {section}.")
        solid = name.startswith("Solid")
        has_solid_section |= solid
        if editor.is_section_collision_enabled(mesh, 0, section) != solid:
            editor.enable_section_collision(mesh, solid, 0, section)
    # Use the same selected wood triangles for pointer rays and the camera sphere.
    # The importer's default convex hull would obstruct the space between branches.
    if has_solid_section:
        mesh.get_editor_property("body_setup").set_editor_property(
            "collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        )
    if not assets.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Could not save scenery collision for {source}.")
    return mesh.get_path_name()


def run(request):
    plan = json.loads(request.read_text(encoding="utf-8"))
    bindings = {}
    for number, (appearance, source) in enumerate(plan["models"].items()):
        bindings[appearance] = import_model(
            Path(source), f"/Game/CurrentArt/Model{number}", plan.get("combatFits", {}).get(appearance)
        )
    if plan.get("onlyCombatFits"):
        return
    scenery = {}
    canopy = foliage_material()
    for number, (appearance, source) in enumerate(plan["scenery"].items()):
        scenery[appearance] = import_scenery(source, f"/Game/CurrentArt/Scenery{number}", canopy)
    illustrations = {
        appearance: import_texture(source, f"/Game/CurrentArt/Illustration{number}")
        for number, (appearance, source) in enumerate(plan["illustrations"].items())
    }
    map_texture = import_texture(plan["map"], "/Game/CurrentArt/Map")
    frames = {style: import_texture(source, f"/Game/CurrentArt/CharacterFrame{number}")
              for number, (style, source) in enumerate(plan["characterFrames"].items())}
    seal = import_texture(plan["menuSeal"], "/Game/CurrentArt/Interface")
    request.with_name("art-bindings.json").write_text(
        json.dumps({**make_reveal_materials(), "readerArt": {key: import_texture(path, "/Game/CurrentArt/ReaderArt")
                                for key, path in plan["readerArt"].items()},
                    "contacts": import_static_contacts(plan["contacts"]),
                    "terrainMaterial": make_terrain_material(plan["groundPaint"]), "scenery": scenery, "models": bindings,
                    "characterFrames": frames, "illustrations": illustrations, "map": map_texture, "menuSeal": seal}),
        encoding="utf-8",
    )


run(Path(__file__).with_name("art-request.json"))
