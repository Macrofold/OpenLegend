"""Import the released models and map using the stock Unreal editor commandlet."""

import json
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


def import_model(source, destination):
    assets = import_assets(source, destination)
    meshes = [
        asset
        for asset in assets
        if isinstance(asset, (unreal.StaticMesh, unreal.SkeletalMesh))
    ]
    if not meshes:
        raise RuntimeError(f"No renderable mesh was imported from {source.name}.")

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
    return [
        clips["Idle"],
        clips["Run"],
        *sorted(mesh.get_path_name() for mesh in meshes),
    ]


def import_texture(source, destination):
    textures = [asset for asset in import_assets(Path(source), destination)
                if isinstance(asset, unreal.Texture2D)]
    if len(textures) != 1:
        raise RuntimeError(f"Expected one texture from {source}.")
    return textures[0].get_path_name()


def make_terrain_material():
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
    tint = node(unreal.MaterialExpressionVectorParameter)
    tint.set_editor_property("parameter_name", "SurfaceTint")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    paint = node(unreal.MaterialExpressionMultiply)
    if not (graph.connect_material_expressions(tiles, "RGB", paint, "A")
            and graph.connect_material_expressions(tint, "", paint, "B")
            and graph.connect_material_property(paint, "", unreal.MaterialProperty.MP_BASE_COLOR)):
        raise RuntimeError("Could not bind the authored surface colors.")
    errors = graph.recompile_material(material)
    if errors:
        raise RuntimeError(f"The terrain material did not compile: {', '.join(errors)}")
    if not unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(material):
        raise RuntimeError("Could not save the authored terrain material.")
    return material.get_path_name()


def prepare_instanced_materials(slots, assets):
    # Stock glTF imports material instances. Cook the instanced mesh shaders on
    # those local instances so bark textures and masked foliage survive packaging.
    editor = unreal.MaterialEditingLibrary
    usage = unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    for slot in slots:
        material = slot.get_editor_property("material_interface")
        if not editor.has_material_usage(material, usage):
            editor.set_material_usage_override(material, usage, True, True)
            if not editor.has_material_usage(material, usage) or not assets.save_loaded_asset(material):
                raise RuntimeError(f"Could not prepare an instanced scenery material: {material.get_path_name()}")


def import_scenery(source, destination):
    meshes = [asset for asset in import_assets(Path(source), destination) if isinstance(asset, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one static scenery mesh for {source}.")
    mesh = meshes[0]
    # The Python commandlet loads the mesh editor class without starting its UI
    # subsystem. Its section methods operate only on the mesh passed to them.
    editor = unreal.get_default_object(unreal.StaticMeshEditorSubsystem)
    slots = mesh.get_editor_property("static_materials")
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    prepare_instanced_materials(slots, assets)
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
    scenery = {}
    for number, (appearance, source) in enumerate(plan["scenery"].items()):
        scenery[appearance] = import_scenery(source, f"/Game/CurrentArt/Scenery{number}")
    bindings = {}
    for number, (appearance, source) in enumerate(plan["models"].items()):
        bindings[appearance] = import_model(
            Path(source), f"/Game/CurrentArt/Model{number}"
        )
    illustrations = {
        appearance: import_texture(source, f"/Game/CurrentArt/Illustration{number}")
        for number, (appearance, source) in enumerate(plan["illustrations"].items())
    }
    map_texture = import_texture(plan["map"], "/Game/CurrentArt/Map")
    frames = {style: import_texture(source, f"/Game/CurrentArt/CharacterFrame{number}")
              for number, (style, source) in enumerate(plan["characterFrames"].items())}
    seal = import_texture(plan["menuSeal"], "/Game/CurrentArt/Interface")
    request.with_name("art-bindings.json").write_text(
        json.dumps({"readerArt": {key: import_texture(path, "/Game/CurrentArt/ReaderArt")
                                for key, path in plan["readerArt"].items()},
                    "contacts": import_static_contacts(plan["contacts"]),
                    "terrainMaterial": make_terrain_material(), "scenery": scenery, "models": bindings,
                    "characterFrames": frames, "illustrations": illustrations, "map": map_texture, "menuSeal": seal}),
        encoding="utf-8",
    )


run(Path(__file__).with_name("art-request.json"))
