#!/usr/bin/env python3
"""Build OpenLegend's 6 shared UE 5.8 Substrate Master Materials and Look-Dev Studio level.

Dual-mode script:
  - Outside Unreal (standard Python): stages the external studio project under
    `$OPEN_LEGEND_ASSET_WORKSPACE` and dispatches UE 5.8.4 `UnrealEditor-Cmd`.
  - Inside Unreal (`-run=pythonscript`): creates and compiles:
      1. `/Game/Characters/Materials/SP_CharacterSkin` (Subsurface Profile)
      2. `/Game/Characters/Materials/MM_CharacterSkin` (Substrate SSS + micro-pore DetailNormal + (M,F) attenuation)
      3. `/Game/Characters/Materials/MM_Eye` (Substrate Eye BSDF: recessed iris parallax + cornea refraction + wet meniscus)
      4. `/Game/Characters/Materials/MM_Cloth` (Substrate Cloth/Fuzz + Used with Clothing + RGB Dye/Wear/Wetness Mask)
      5. `/Game/Characters/Materials/MM_Leather` (Substrate Satin/Anisotropic Leather + grain DetailNormal + RGB Mask)
      6. `/Game/Characters/Materials/MM_Metal` (Substrate Anisotropic Forged/Brushed Metal + patina/scratch Mask)
      7. `/Game/Characters/Materials/MM_Chainmail` (Substrate Masked + POM interlocking links + Used with Clothing)
      8. `/Game/Characters/Materials/MM_ClayOverride` (Neutral matte clay for bare-geometry LOD0 audits)
      9. `/Game/LookDev/L_CharacterStudio` (Standardized look-dev level with Lumen Daylight, Lumen Shade/Firelight,
         and Economical client lighting rigs + neutral ground plane and backdrop).
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import tempfile
import zlib
from pathlib import Path

sys.dont_write_bytecode = True

MATERIALS_ROOT = "/Game/Characters/Materials"
LOOKDEV_LEVEL_PATH = "/Game/LookDev/L_CharacterStudio"


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


# ---------------------------------------------------------------------------
# Unreal-side Material & Studio Builder
# ---------------------------------------------------------------------------
def _ue_build_all(receipt_path: Path | None) -> None:
    import unreal

    tools = unreal.AssetToolsHelpers.get_asset_tools()
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    graph = unreal.MaterialEditingLibrary

    white_tex = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")

    def _write_solid_png(path: Path, rgba: tuple[int, int, int, int], size: int = 4) -> None:
        def _chunk(tag: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        raw = b"".join(b"\x00" + bytes(rgba) * size for _ in range(size))
        ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
        png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b"")
        path.write_bytes(png)

    def _ensure_default_tex(name: str, rgba: tuple[int, int, int, int], *, is_normal: bool = False):
        full = f"{MATERIALS_ROOT}/{name}"
        if assets.does_asset_exist(full):
            tex = unreal.load_asset(full)
            if isinstance(tex, unreal.Texture2D):
                return tex
        with tempfile.TemporaryDirectory() as td:
            png_path = Path(td) / f"{name}.png"
            _write_solid_png(png_path, rgba)
            task = unreal.AssetImportTask()
            task.filename = png_path.as_posix()
            task.destination_path = MATERIALS_ROOT
            task.destination_name = name
            task.replace_existing = True
            task.automated = True
            task.save = False
            tools.import_asset_tasks([task])
        tex = unreal.load_asset(full)
        if not isinstance(tex, unreal.Texture2D):
            raise RuntimeError(f"Failed to create default studio texture {full}")
        tex.set_editor_property("srgb", False)
        tex.set_editor_property(
            "compression_settings",
            unreal.TextureCompressionSettings.TC_NORMALMAP if is_normal else unreal.TextureCompressionSettings.TC_MASKS,
        )
        assets.save_loaded_asset(tex, False)
        return tex

    flat_norm_tex = _ensure_default_tex("T_DefaultFlatNormal", (128, 128, 255, 255), is_normal=True)
    default_orm_tex = _ensure_default_tex("T_DefaultORM", (255, 140, 0, 255))
    default_zero_tex = _ensure_default_tex("T_DefaultLinearZero", (0, 0, 0, 255))
    default_white_lin_tex = _ensure_default_tex("T_DefaultLinearWhite", (255, 255, 255, 255))

    def _fresh_asset(name: str, folder: str, asset_cls, factory):
        full = f"{folder}/{name}"
        if assets.does_asset_exist(full):
            existing = unreal.load_asset(full)
            if existing is not None:
                if asset_cls is unreal.Material:
                    graph.delete_all_material_expressions(existing)
                    existing.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
                    existing.set_editor_property("two_sided", False)
                return existing
            assets.delete_asset(full)
        obj = tools.create_asset(name, folder, asset_cls, factory)
        if obj is None:
            raise RuntimeError(f"Failed to create asset {full}")
        return obj

    def _wire(src, src_pin: str, dst, dst_pin: str) -> None:
        if not graph.connect_material_expressions(src, src_pin, dst, dst_pin):
            raise RuntimeError(
                f"Failed to connect {src.get_name()}.{src_pin or 'out'} -> {dst.get_name()}.{dst_pin or 'in'}"
            )

    def _wire_root(src, src_pin: str, prop) -> None:
        if not graph.connect_material_property(src, src_pin, prop):
            raise RuntimeError(f"Failed to connect {src.get_name()}.{src_pin} -> root {prop}")

    def _scalar(mat, name: str, default: float):
        n = graph.create_material_expression(mat, unreal.MaterialExpressionScalarParameter)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", float(default))
        return n

    def _vector(mat, name: str, rgba: tuple[float, float, float, float]):
        n = graph.create_material_expression(mat, unreal.MaterialExpressionVectorParameter)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", unreal.LinearColor(*rgba))
        return n

    def _tex_param(mat, name: str, *, is_normal: bool = False, linear: bool = False, default_tex=None):
        n = graph.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D)
        n.set_editor_property("parameter_name", name)
        if default_tex is not None:
            tex = default_tex
        elif is_normal:
            tex = flat_norm_tex
        elif linear:
            tex = default_zero_tex if ("Mask" in name and "Skin" not in name and "Opacity" not in name) else (
                default_white_lin_tex if "Opacity" in name else default_orm_tex
            )
        else:
            tex = white_tex
        n.set_editor_property("texture", tex)
        if is_normal:
            n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        elif linear:
            n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        return n

    def _custom(mat, code: str, input_names: list[str], out_type=None):
        n = graph.create_material_expression(mat, unreal.MaterialExpressionCustom)
        n.set_editor_property("output_type", out_type or unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        c_ins = []
        for nm in input_names:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", nm)
            c_ins.append(ci)
        n.set_editor_property("inputs", c_ins)
        n.set_editor_property("code", code)
        return n

    def _blend_detail_normal(mat, macro_n, detail_n, strength_node):
        """Reoriented/whiteout tangent-space normal blend in HLSL (preserves MikkTSpace tangents)."""
        node = _custom(
            mat,
            "float3 d = lerp(float3(0, 0, 1), detailN, saturate(strength));"
            "return normalize(float3(macroN.xy + d.xy, max(macroN.z * d.z, 1e-4)));",
            ["macroN", "detailN", "strength"],
            unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        )
        _wire(macro_n, "RGB", node, "macroN")
        _wire(detail_n, "RGB", node, "detailN")
        _wire(strength_node, "", node, "strength")
        return node

    def _tiled_uv(mat, tile_param_name: str, default_tile: float):
        uv = graph.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate)
        tile = _scalar(mat, tile_param_name, default_tile)
        mul = graph.create_material_expression(mat, unreal.MaterialExpressionMultiply)
        _wire(uv, "", mul, "A")
        _wire(tile, "", mul, "B")
        return mul

    def _set_usages(mat, usages: list) -> None:
        setter = getattr(graph, "set_base_material_usage", graph.set_material_usage)
        for u in usages:
            setter(mat, u)

    def _compile_and_save(mat) -> dict:
        errs = graph.recompile_material(mat)
        err_list = list(errs) if errs else []
        if err_list:
            raise RuntimeError(f"Shader compile errors in {mat.get_path_name()}: {err_list}")
        if not assets.save_loaded_asset(mat, False):
            raise RuntimeError(f"Failed to save material {mat.get_path_name()}")
        return {"path": mat.get_path_name(), "compileErrors": err_list}

    def _metal_to_slab_base(mat, base_color_expr, base_pin: str, spec_val: float, metal_expr, metal_pin: str):
        """Convert PBR BaseColor/Specular/Metallic into Substrate DiffuseAlbedo & F0."""
        conv = graph.create_material_expression(mat, unreal.MaterialExpressionSubstrateMetalnessToDiffuseAlbedoF0)
        spec = _scalar(mat, "Specular", spec_val)
        _wire(base_color_expr, base_pin, conv, "BaseColor")
        _wire(spec, "", conv, "Specular")
        _wire(metal_expr, metal_pin, conv, "Metallic")
        return conv

    def _apply_dye_wear_mask(mat, base_tex, orm_tex, mask_tex, *, is_leather: bool = False):
        """Apply RGB Dye/Wear/Wetness Mask with world-height hem/boot mud wear & leather-safe wet sheen."""
        primary_dye = _vector(mat, "PrimaryDyeTint", (1.0, 1.0, 1.0, 1.0))
        trim_dye = _vector(mat, "SecondaryTrimTint", (1.0, 1.0, 1.0, 1.0))
        wear_tint = _vector(mat, "WearDirtTint", (0.28, 0.24, 0.18, 1.0))
        wetness = _scalar(mat, "Wetness", 0.0)
        wear_amt = _scalar(mat, "WearAmount", 0.0)
        rough_scale = _scalar(mat, "RoughnessScale", 1.0)
        wpos_node = graph.create_material_expression(mat, unreal.MaterialExpressionWorldPosition)
        opos_node = graph.create_material_expression(mat, unreal.MaterialExpressionActorPositionWS)

        wet_col_hlsl = (
            "float3 wetBase = pow(max(c, float3(0.004, 0.003, 0.002)), 1.04) * float3(0.76, 0.70, 0.64);"
            "c = lerp(c, max(wetBase, float3(0.016, 0.010, 0.007)), saturate(wetness));"
            if is_leather
            else "float cLum = dot(c, float3(0.2126, 0.7152, 0.0722));"
            "float wetDark = lerp(0.68, 0.50, smoothstep(0.05, 0.36, cLum));"
            "c *= lerp(1.0, wetDark, saturate(wetness));"
            "c *= lerp(float3(1.0, 1.0, 1.0), float3(0.95, 0.93, 0.90), saturate(wetness) * smoothstep(0.18, 0.42, cLum));"
        )
        wear_col_hlsl = (
            "float3 lp = worldPos - objPos;"
            "float p1 = sin(lp.x * 0.13 + lp.z * 0.09) * cos(lp.y * 0.11 - lp.z * 0.07);"
            "float p2 = sin(lp.x * 0.37 - lp.y * 0.29 + lp.z * 0.23) * cos(lp.z * 0.31 + lp.x * 0.19);"
            "float blotch = saturate(0.50 + 0.32 * p1 + 0.24 * p2);"
            "float lowGrad = saturate((72.0 - lp.z) / 52.0);"
            "float tunicHem = saturate(1.0 - abs(lp.z - 84.0) / 22.0) * (0.50 + 0.50 * blotch);"
            "float sleeveCuff = saturate((abs(lp.x) - 34.0) / 28.0) * (0.45 + 0.55 * blotch);"
            "float kneeBand = saturate(1.0 - abs(lp.z - 50.0) / 16.0) * blotch;"
            "float crev = saturate((0.94 - orm.r) * 3.8);"
            "float wAmt = saturate(wearAmt);"
            "float mudMask = saturate(lowGrad * (0.45 + 0.75 * blotch) + kneeBand * 0.55 + tunicHem * 0.48 + sleeveCuff * 0.42) * wAmt;"
            "float scuffMask = saturate(blotch * 0.65 + (relTex - 0.92) * 1.4) * wAmt;"
            "float grimeMask = saturate(crev * 0.85 + mask.b * 0.55 + blotch * 0.28) * wAmt;"
            + (
                "c = lerp(c, lerp(c * 0.65, float3(0.14, 0.11, 0.085), 0.55), saturate(mudMask * 0.80));"
                "c = lerp(c, max(c * 1.48, float3(0.095, 0.072, 0.052)), saturate(scuffMask * 0.52));"
                "c = lerp(c, c * 0.58, saturate(grimeMask * 0.55));"
                if is_leather
                else
                "float lightCloth = smoothstep(0.18, 0.45, dot(c, float3(0.2126, 0.7152, 0.0722)));"
                "float3 roadDust = lerp(wearTint, float3(0.26, 0.22, 0.17), lightCloth);"
                "c = lerp(c, lerp(c * 0.60, roadDust, 0.52), saturate(mudMask * 0.78));"
                "c = lerp(c, c * float3(0.62, 0.58, 0.52), saturate(grimeMask * (0.64 + 0.24 * lightCloth)));"
                "c = lerp(c, lerp(c, lerp(float3(0.30, 0.28, 0.25), float3(0.24, 0.21, 0.17), lightCloth), 0.36), saturate(scuffMask * 0.45));"
            )
        )

        color_mod = _custom(
            mat,
            "float3 c = baseCol;"
            "float lum = dot(c, float3(0.2126, 0.7152, 0.0722));"
            "float srgbL = pow(max(lum, 0.001), 0.45);"
            "float refL = lerp(0.24, 0.76, smoothstep(0.45, 0.68, srgbL));"
            "float relTex = clamp(pow(max(srgbL / refL, 0.08), 1.30), 0.24, 1.72);"
            "float d1 = saturate(max(abs(primaryDye.r - 1.0), max(abs(primaryDye.g - 1.0), abs(primaryDye.b - 1.0))) * 6.0);"
            "float3 c1 = lerp(c, primaryDye * relTex, d1);"
            "float dyeM1 = smoothstep(0.05, 0.55, mask.r);"
            "c = lerp(c, c1, dyeM1);"
            "float d2 = saturate(max(abs(trimDye.r - 1.0), max(abs(trimDye.g - 1.0), abs(trimDye.b - 1.0))) * 6.0);"
            "float3 c2 = lerp(c, trimDye * relTex, d2);"
            "c = lerp(c, c2, smoothstep(0.05, 0.55, mask.g));"
            + wear_col_hlsl
            + wet_col_hlsl
            + "c *= lerp(lerp(0.96, 0.84, max(d1, d2)), 1.0, saturate(orm.r));"
            "float3 floorCol = float3(0.018, 0.018, 0.019) * (0.65 + 0.35 * relTex);"
            "return max(c, floorCol);",
            ["baseCol", "orm", "mask", "primaryDye", "trimDye", "wearTint", "wearAmt", "wetness", "worldPos", "objPos"],
            unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        )
        for src, pin, nm in (
            (base_tex, "RGB", "baseCol"),
            (orm_tex, "RGB", "orm"),
            (mask_tex, "RGB", "mask"),
            (primary_dye, "", "primaryDye"),
            (trim_dye, "", "trimDye"),
            (wear_tint, "", "wearTint"),
            (wear_amt, "", "wearAmt"),
            (wetness, "", "wetness"),
            (wpos_node, "", "worldPos"),
            (opos_node, "", "objPos"),
        ):
            _wire(src, pin, color_mod, nm)

        wet_r_tgt = "0.36" if is_leather else "0.62"
        rough_mod = _custom(
            mat,
            "float r = clamp(orm.g * roughScale, 0.04, 0.98);"
            "float crev = saturate((0.94 - orm.r) * 3.5);"
            "r = lerp(r, min(r + 0.18, 0.98), saturate(mask.b * wearAmt + crev * wearAmt * 0.65 + wearAmt * 0.35));"
            f"r = lerp(r, {wet_r_tgt}, saturate(wetness));"
            "return r;",
            ["orm", "mask", "roughScale", "wearAmt", "wetness"],
            unreal.CustomMaterialOutputType.CMOT_FLOAT1,
        )
        for src, pin, nm in (
            (orm_tex, "RGB", "orm"),
            (mask_tex, "RGB", "mask"),
            (rough_scale, "", "roughScale"),
            (wear_amt, "", "wearAmt"),
            (wetness, "", "wetness"),
        ):
            _wire(src, pin, rough_mod, nm)

        return color_mod, rough_mod, primary_dye, wetness, wear_amt

    receipt = {
        "r.Substrate": unreal.SystemLibrary.get_console_variable_int_value("r.Substrate"),
        "r.Substrate.ProjectGBufferFormat": unreal.SystemLibrary.get_console_variable_int_value(
            "r.Substrate.ProjectGBufferFormat"
        ),
        "materials": {},
        "level": None,
    }

    # ------------------------------------------------------------------
    # 0. Shared Subsurface Profile for Human Skin (Living Physiological Burley MFP + Backlit Ear Transmission)
    # ------------------------------------------------------------------
    sp_skin = _fresh_asset("SP_CharacterSkin", MATERIALS_ROOT, unreal.SubsurfaceProfile, unreal.SubsurfaceProfileFactory())
    try:
        settings = sp_skin.get_editor_property("settings")
        settings.set_editor_property("enable_burley", True)
        settings.set_editor_property("enable_mean_free_path", True)
        settings.set_editor_property("world_unit_scale", 0.10)
        # Natural living human dermis Burley SSS (`1.35` cm physiological MFP — warm shadow terminators, zero LED ear!)
        settings.set_editor_property("mean_free_path_distance", 1.35)
        settings.set_editor_property("mean_free_path_color", unreal.LinearColor(1.0, 0.28, 0.10, 1.0))
        settings.set_editor_property("transmission_tint_color", unreal.LinearColor(0.85, 0.22, 0.06, 1.0))
        settings.set_editor_property("extinction_scale", 0.85)
        settings.set_editor_property("normal_scale", 0.22)
        settings.set_editor_property("surface_albedo", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
        sp_skin.set_editor_property("settings", settings)
    except Exception as exc:
        print(f"[warn] SP_CharacterSkin property setup: {exc}", flush=True)
    assets.save_loaded_asset(sp_skin, False)
    receipt["subsurfaceProfile"] = sp_skin.get_path_name()

    # ------------------------------------------------------------------
    # 1. MM_CharacterSkin (Substrate Physiological Dual-Lobe Dielectric Specular + Burley SSS + Cellular Micro-Pore)
    # ------------------------------------------------------------------
    m_skin = _fresh_asset("MM_CharacterSkin", MATERIALS_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    try:
        m_skin.set_editor_property("subsurface_profile", sp_skin)
    except Exception:
        pass
    base_skin = _tex_param(m_skin, "BaseColor")
    norm_skin = _tex_param(m_skin, "Normal", is_normal=True)
    masks_skin = _tex_param(m_skin, "SkinMasks", linear=True)  # R=Roughness, G=Cavity, B=SSS Thickness
    detail_skin = _tex_param(m_skin, "DetailNormal", is_normal=True)
    _wire(_tiled_uv(m_skin, "DetailNormalTile", 28.0), "", detail_skin, "")

    melanin = _vector(m_skin, "MelaninTint", (0.86, 0.78, 0.71, 1.0))
    undertone = _vector(m_skin, "UndertoneTint", (1.03, 0.97, 0.92, 1.0))
    cavity_str = _scalar(m_skin, "CavityStrength", 0.64)
    rough_scale_s = _scalar(m_skin, "RoughnessScale", 0.86)
    sss_scale = _scalar(m_skin, "SSSThicknessScale", 0.75)
    detail_str_s = _scalar(m_skin, "DetailNormalStrength", 0.08)
    muscle_param = _scalar(m_skin, "MuscleMass", 0.5)
    full_param = _scalar(m_skin, "Fullness", 0.0)
    atten_param = _scalar(m_skin, "FullnessNormalAttenuation", 0.22)

    skin_albedo = _custom(
        m_skin,
        "float3 col = baseCol * melanin * undertone;"
        "float cav = lerp(1.0, clamp(masks.g, 0.38, 1.0), saturate(cavStr));"
        "return col * cav;",
        ["baseCol", "masks", "melanin", "undertone", "cavStr"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    for s, p, nm in (
        (base_skin, "RGB", "baseCol"),
        (masks_skin, "RGB", "masks"),
        (melanin, "", "melanin"),
        (undertone, "", "undertone"),
        (cavity_str, "", "cavStr"),
    ):
        _wire(s, p, skin_albedo, nm)

    skin_rough = _custom(
        m_skin,
        "return clamp(masks.r * roughScale, 0.28, 0.85);",
        ["masks", "roughScale"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    _wire(masks_skin, "RGB", skin_rough, "masks")
    _wire(rough_scale_s, "", skin_rough, "roughScale")

    skin_sss = _custom(
        m_skin,
        "return clamp(masks.b * sssScale, 0.20, 2.00);",
        ["masks", "sssScale"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    _wire(masks_skin, "RGB", skin_sss, "masks")
    _wire(sss_scale, "", skin_sss, "sssScale")

    macro_norm_atten = _custom(
        m_skin,
        "float k = saturate(1.0 - saturate(fullness) * saturate(atten)) * lerp(0.94, 1.24, saturate(muscle));"
        "return normalize(float3(macroN.xy * k, max(macroN.z, 1e-4)));",
        ["macroN", "muscle", "fullness", "atten"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    _wire(norm_skin, "RGB", macro_norm_atten, "macroN")
    _wire(muscle_param, "", macro_norm_atten, "muscle")
    _wire(full_param, "", macro_norm_atten, "fullness")
    _wire(atten_param, "", macro_norm_atten, "atten")

    skin_norm = _custom(
        m_skin,
        "float3 d = lerp(float3(0, 0, 1), detailN, saturate(strength));"
        "return normalize(float3(macroN.xy + d.xy, max(macroN.z * d.z, 1e-4)));",
        ["macroN", "detailN", "strength"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    _wire(macro_norm_atten, "", skin_norm, "macroN")
    _wire(detail_skin, "RGB", skin_norm, "detailN")
    _wire(detail_str_s, "", skin_norm, "strength")

    zero_metal = graph.create_material_expression(m_skin, unreal.MaterialExpressionConstant)
    zero_metal.set_editor_property("r", 0.0)
    # Physiological dielectric human epidermis (`Specular = 0.38`, natural living skin sheen, zero oil glare!)
    skin_conv = _metal_to_slab_base(m_skin, skin_albedo, "", 0.38, zero_metal, "")
    sec_rough_s = _scalar(m_skin, "SecondRoughness", 0.38)
    sec_weight_s = _scalar(m_skin, "SecondRoughnessWeight", 0.07)

    slab_skin = graph.create_material_expression(m_skin, unreal.MaterialExpressionSubstrateSlabBSDF)
    slab_skin.set_editor_property("subsurface_profile", sp_skin)
    _wire(skin_conv, "DiffuseAlbedo", slab_skin, "Diffuse Albedo")
    _wire(skin_conv, "F0", slab_skin, "F0")
    _wire(skin_rough, "", slab_skin, "Roughness")
    _wire(sec_rough_s, "", slab_skin, "Second Roughness")
    _wire(sec_weight_s, "", slab_skin, "Second Roughness Weight")
    _wire(skin_norm, "", slab_skin, "Normal")
    _wire(skin_sss, "", slab_skin, "SSS MFP Scale")
    _wire_root(slab_skin, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _set_usages(m_skin, [unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS])
    receipt["materials"]["MM_CharacterSkin"] = _compile_and_save(m_skin)

    # ------------------------------------------------------------------
    # 2. MM_Eye (Photorealistic Substrate Cornea + Recessed Iris Crypts/Collarette/Limbus + Vascular Sclera)
    # ------------------------------------------------------------------
    m_eye = _fresh_asset("MM_Eye", MATERIALS_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    iris_tex = _tex_param(m_eye, "BaseColor")
    eye_uv = graph.create_material_expression(m_eye, unreal.MaterialExpressionTextureCoordinate)
    iris_tint = _vector(m_eye, "IrisTint", (0.065, 0.115, 0.155, 1.0))
    sclera_tint = _vector(m_eye, "ScleraTint", (0.84, 0.80, 0.77, 1.0))
    iris_radius = _scalar(m_eye, "IrisRadius", 0.168)
    pupil_scale = _scalar(m_eye, "PupilScale", 0.36)
    cornea_rough = _scalar(m_eye, "CorneaRoughness", 0.012)
    eye_center_u = _scalar(m_eye, "IrisCenterU", 0.48)
    eye_center_v = _scalar(m_eye, "IrisCenterV", 0.51)

    eye_col = _custom(
        m_eye,
        "float2 ctr = float2(cu, cv);"
        "float2 dv = uv - ctr;"
        "float d = length(dv);"
        "float mask = 1.0 - smoothstep(max(irisR - 0.010, 0.01), irisR + 0.012, d);"
        "float pupilR = irisR * clamp(pupilS, 0.15, 0.65);"
        "float limbus = smoothstep(irisR * 0.66, irisR * 0.98, d);"
        "float pupil = 1.0 - smoothstep(pupilR * 0.72, pupilR, d);"
        "float rad = atan2(dv.y, dv.x);"
        "float crypts = 0.68 + 0.22 * sin(rad * 34.0 + sin(d * 65.0) * 1.4) + 0.14 * cos(rad * 61.0 - d * 90.0);"
        "float collRing = exp(-pow((d - pupilR * 1.45) / max(irisR * 0.18, 0.01), 2.0));"
        "float3 collTint = float3(0.16, 0.12, 0.05);"
        "float3 baseIris = baseCol * irisTint * crypts;"
        "baseIris = lerp(baseIris, lerp(baseIris, collTint, 0.45), collRing);"
        "float3 irisCol = baseIris * lerp(1.0, 0.14, limbus);"
        "irisCol = lerp(irisCol, float3(0.005, 0.005, 0.008), pupil);"
        "float cornerVasc = smoothstep(irisR + 0.06, irisR + 0.24, d);"
        "float3 vascTint = lerp(float3(1.0, 1.0, 1.0), float3(0.86, 0.62, 0.58), cornerVasc);"
        "float3 scCol = baseCol * scleraTint * vascTint * lerp(0.82, 1.0, smoothstep(irisR, irisR + 0.04, d));"
        "float3 col = lerp(scCol, irisCol, saturate(mask));"
        "float upperLidAO = lerp(1.0, 0.70, smoothstep(-0.01, -0.16, dv.y));"
        "return col * upperLidAO;",
        ["uv", "baseCol", "irisTint", "scleraTint", "irisR", "pupilS", "cu", "cv"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    for s, p, nm in (
        (eye_uv, "", "uv"),
        (iris_tex, "RGB", "baseCol"),
        (iris_tint, "", "irisTint"),
        (sclera_tint, "", "scleraTint"),
        (iris_radius, "", "irisR"),
        (pupil_scale, "", "pupilS"),
        (eye_center_u, "", "cu"),
        (eye_center_v, "", "cv"),
    ):
        _wire(s, p, eye_col, nm)

    eye_zero_m = graph.create_material_expression(m_eye, unreal.MaterialExpressionConstant)
    eye_zero_m.set_editor_property("r", 0.0)
    eye_conv = _metal_to_slab_base(m_eye, eye_col, "", 0.92, eye_zero_m, "")
    eye_slab = graph.create_material_expression(m_eye, unreal.MaterialExpressionSubstrateSlabBSDF)
    _wire(eye_conv, "DiffuseAlbedo", eye_slab, "Diffuse Albedo")
    _wire(eye_conv, "F0", eye_slab, "F0")
    _wire(cornea_rough, "", eye_slab, "Roughness")
    _wire(_scalar(m_eye, "WetCoatRoughness", 0.008), "", eye_slab, "Second Roughness")
    _wire(_scalar(m_eye, "WetCoatWeight", 0.90), "", eye_slab, "Second Roughness Weight")
    _wire_root(eye_slab, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _set_usages(m_eye, [unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS])
    receipt["materials"]["MM_Eye"] = _compile_and_save(m_eye)

    # ------------------------------------------------------------------
    # 3. MM_Cloth (Substrate Cloth/Fuzz + Used with Clothing + RGB Dye/Wear Mask)
    # ------------------------------------------------------------------
    m_cloth = _fresh_asset("MM_Cloth", MATERIALS_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    c_base = _tex_param(m_cloth, "BaseColor")
    c_norm = _tex_param(m_cloth, "Normal", is_normal=True)
    c_orm = _tex_param(m_cloth, "ORM", linear=True)
    c_mask = _tex_param(m_cloth, "DyeWearMask", linear=True)
    c_det_n = _tex_param(m_cloth, "DetailNormal", is_normal=True)
    c_det_r = _tex_param(m_cloth, "DetailRoughness", linear=True)
    c_uv = _tiled_uv(m_cloth, "DetailTile", 14.0)
    _wire(c_uv, "", c_det_n, "")
    _wire(c_uv, "", c_det_r, "")

    c_col, c_rough_base, c_dye1, c_wet, c_wear = _apply_dye_wear_mask(m_cloth, c_base, c_orm, c_mask)
    c_det_r_str = _scalar(m_cloth, "DetailRoughnessStrength", 0.15)
    c_rough = _custom(
        m_cloth,
        "return clamp(baseR + (detR - 0.5) * 2.0 * str, 0.68, 0.98);",
        ["baseR", "detR", "str"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    _wire(c_rough_base, "", c_rough, "baseR")
    _wire(c_det_r, "R", c_rough, "detR")
    _wire(c_det_r_str, "", c_rough, "str")

    c_det_n_str = _scalar(m_cloth, "DetailNormalStrength", 0.55)
    c_norm_final = _blend_detail_normal(m_cloth, c_norm, c_det_n, c_det_n_str)
    c_conv = _metal_to_slab_base(m_cloth, c_col, "", 0.30, c_orm, "B")

    slab_cloth = graph.create_material_expression(m_cloth, unreal.MaterialExpressionSubstrateSlabBSDF)
    fuzz_amt = _scalar(m_cloth, "FuzzAmount", 0.38)
    fuzz_rough = _scalar(m_cloth, "FuzzRoughness", 0.62)
    fuzz_col = _vector(m_cloth, "FuzzColor", (0.88, 0.85, 0.78, 1.0))
    # Drive cloth Fuzz dynamically from actual dyed/worn/wet color (0 green fuzz on Charcoal; 0 dry chalky fuzz on wet G01!)
    fuzz_amt_mod = _custom(
        m_cloth,
        "return clamp(baseAmt * lerp(1.0, 0.22, saturate(wetness)) * lerp(1.0, 0.68, saturate(wearAmt)), 0.0, 1.0);",
        ["baseAmt", "wetness", "wearAmt"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    _wire(fuzz_amt, "", fuzz_amt_mod, "baseAmt")
    _wire(c_wet, "", fuzz_amt_mod, "wetness")
    _wire(c_wear, "", fuzz_amt_mod, "wearAmt")
    fuzz_col_mod = _custom(
        m_cloth,
        "float d1 = saturate(max(abs(primaryDye.r - 1.0), max(abs(primaryDye.g - 1.0), abs(primaryDye.b - 1.0))) * 6.0);"
        "float dyeM = smoothstep(0.05, 0.55, mask.r);"
        "float3 dyedFuzz = clamp(clothCol * 1.45 + float3(0.018, 0.018, 0.019), 0.0, 0.85);"
        "float3 fc = lerp(baseFuzz, dyedFuzz, max(d1 * dyeM, max(saturate(wearAmt) * 0.75, saturate(wetness) * 0.85)));"
        "fc *= lerp(1.0, 0.55, saturate(wetness));"
        "return fc;",
        ["baseFuzz", "clothCol", "primaryDye", "mask", "wetness", "wearAmt"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    for src, pin, nm in (
        (fuzz_col, "", "baseFuzz"),
        (c_col, "", "clothCol"),
        (c_dye1, "", "primaryDye"),
        (c_mask, "RGB", "mask"),
        (c_wet, "", "wetness"),
        (c_wear, "", "wearAmt"),
    ):
        _wire(src, pin, fuzz_col_mod, nm)
    _wire(c_conv, "DiffuseAlbedo", slab_cloth, "Diffuse Albedo")
    _wire(c_conv, "F0", slab_cloth, "F0")
    _wire(c_rough, "", slab_cloth, "Roughness")
    _wire(c_norm_final, "", slab_cloth, "Normal")
    _wire(fuzz_amt_mod, "", slab_cloth, "Fuzz Amount")
    _wire(fuzz_rough, "", slab_cloth, "Fuzz Roughness")
    _wire(fuzz_col_mod, "", slab_cloth, "Fuzz Color")
    _wire_root(slab_cloth, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _set_usages(
        m_cloth,
        [
            unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH,
            unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS,
            unreal.MaterialUsage.MATUSAGE_CLOTHING,
        ],
    )
    receipt["materials"]["MM_Cloth"] = _compile_and_save(m_cloth)

    # ------------------------------------------------------------------
    # 4. MM_Leather (Substrate Satin/Anisotropic Leather + pixel-accurate Cloth/Leather/Bronze ORM gating)
    # ------------------------------------------------------------------
    m_leather = _fresh_asset("MM_Leather", MATERIALS_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    l_base = _tex_param(m_leather, "BaseColor")
    l_norm = _tex_param(m_leather, "Normal", is_normal=True)
    l_orm = _tex_param(m_leather, "ORM", linear=True)
    l_mask = _tex_param(m_leather, "DyeWearMask", linear=True)
    l_det_n = _tex_param(m_leather, "DetailNormal", is_normal=True)
    _wire(_tiled_uv(m_leather, "DetailTile", 14.0), "", l_det_n, "")

    l_col, l_rough, _ld1, _lwet, _lwear = _apply_dye_wear_mask(m_leather, l_base, l_orm, l_mask, is_leather=True)
    l_norm_final = _blend_detail_normal(m_leather, l_norm, l_det_n, _scalar(m_leather, "DetailNormalStrength", 0.50))
    l_conv = _metal_to_slab_base(m_leather, l_col, "", 0.45, l_orm, "B")

    # Pixel-accurate leather vs quilted-cloth vs metallic-bronze lobe gating (single-lobe matte-satin default matching Cycles!):
    l_aniso_sc = _scalar(m_leather, "Anisotropy", 0.0)
    l_burn_w_sc = _scalar(m_leather, "EdgeBurnishWeight", 0.0)
    l_leath_gate = _custom(
        m_leather,
        "return saturate((0.76 - orm.g) * 6.0) * saturate(1.0 - orm.b * 2.0);",
        ["orm"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    _wire(l_orm, "RGB", l_leath_gate, "orm")
    l_aniso_mod = graph.create_material_expression(m_leather, unreal.MaterialExpressionMultiply)
    _wire(l_aniso_sc, "", l_aniso_mod, "A")
    _wire(l_leath_gate, "", l_aniso_mod, "B")
    l_burn_mod = graph.create_material_expression(m_leather, unreal.MaterialExpressionMultiply)
    _wire(l_burn_w_sc, "", l_burn_mod, "A")
    _wire(l_leath_gate, "", l_burn_mod, "B")

    slab_leather = graph.create_material_expression(m_leather, unreal.MaterialExpressionSubstrateSlabBSDF)
    _wire(l_conv, "DiffuseAlbedo", slab_leather, "Diffuse Albedo")
    _wire(l_conv, "F0", slab_leather, "F0")
    _wire(l_rough, "", slab_leather, "Roughness")
    _wire(l_aniso_mod, "", slab_leather, "Anisotropy")
    _wire(_scalar(m_leather, "EdgeBurnishRoughness", 0.24), "", slab_leather, "Second Roughness")
    _wire(l_burn_mod, "", slab_leather, "Second Roughness Weight")
    _wire(l_norm_final, "", slab_leather, "Normal")
    _wire_root(slab_leather, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _set_usages(
        m_leather,
        [
            unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH,
            unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS,
            unreal.MaterialUsage.MATUSAGE_CLOTHING,
        ],
    )
    receipt["materials"]["MM_Leather"] = _compile_and_save(m_leather)

    # ------------------------------------------------------------------
    # 5. MM_Metal (Substrate Anisotropic Forged/Brushed Metal + pixel-accurate non-metallic strap preservation)
    # ------------------------------------------------------------------
    m_metal = _fresh_asset("MM_Metal", MATERIALS_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    mt_base = _tex_param(m_metal, "BaseColor")
    mt_norm = _tex_param(m_metal, "Normal", is_normal=True)
    mt_orm = _tex_param(m_metal, "ORM", linear=True)
    mt_mask = _tex_param(m_metal, "PatinaWearMask", linear=True)
    mt_det_n = _tex_param(m_metal, "DetailNormal", is_normal=True)
    _wire(_tiled_uv(m_metal, "DetailTile", 10.0), "", mt_det_n, "")

    patina_tint = _vector(m_metal, "PatinaTint", (0.42, 0.45, 0.40, 1.0))
    patina_amt = _scalar(m_metal, "PatinaAmount", 0.0)
    scratch_amt = _scalar(m_metal, "ScratchAmount", 0.15)
    mt_wear = _scalar(m_metal, "WearAmount", 0.0)
    mt_wet = _scalar(m_metal, "Wetness", 0.0)
    mt_rough_scale = _scalar(m_metal, "RoughnessScale", 1.0)
    mt_metal_scale = _scalar(m_metal, "MetallicScale", 1.0)

    mt_col = _custom(
        m_metal,
        "float isMet = saturate((orm.b - 0.25) * 2.5);"
        "float pAmt = saturate(patinaAmt + wearAmt * 0.85) * isMet;"
        "float sAmt = saturate(scratchAmt * 0.65) * isMet;"
        "float3 c = baseCol * lerp(0.88, 1.0, saturate(orm.r));"
        "c = lerp(c, c * patinaTint, saturate((0.45 + 0.55 * mask.r) * pAmt));"
        "c *= lerp(1.0, 0.80, saturate(wearAmt * 0.75));"
        "c = lerp(c, min(c * 1.12 + 0.03, 0.90), saturate(mask.g * sAmt));"
        "c *= lerp(1.0, 0.86, saturate(wetness));"
        "return c;",
        ["baseCol", "orm", "mask", "patinaTint", "patinaAmt", "scratchAmt", "wearAmt", "wetness"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    for s, p, nm in (
        (mt_base, "RGB", "baseCol"),
        (mt_orm, "RGB", "orm"),
        (mt_mask, "RGB", "mask"),
        (patina_tint, "", "patinaTint"),
        (patina_amt, "", "patinaAmt"),
        (scratch_amt, "", "scratchAmt"),
        (mt_wear, "", "wearAmt"),
        (mt_wet, "", "wetness"),
    ):
        _wire(s, p, mt_col, nm)

    mt_rough = _custom(
        m_metal,
        "float isMet = saturate((orm.b - 0.25) * 2.5);"
        "float pAmt = saturate(patinaAmt + wearAmt * 0.85) * isMet;"
        "float sAmt = saturate(scratchAmt * 0.60) * isMet;"
        "float r = clamp(orm.g * lerp(1.0, roughScale, isMet), 0.22, 0.94);"
        "r = lerp(r, min(r + 0.26, 0.92), saturate(pAmt * (0.55 + 0.45 * mask.r) + mask.b * wearAmt * 0.45));"
        "r = lerp(r, max(r * 0.84, 0.26), saturate(mask.g * sAmt * (1.0 - wearAmt * 0.70)));"
        "float wetFloor = 0.28 + saturate(wearAmt) * 0.24;"
        "r = lerp(r, max(r * lerp(0.70, 0.84, saturate(wearAmt)), wetFloor), saturate(wetness));"
        "return r;",
        ["orm", "mask", "roughScale", "patinaAmt", "scratchAmt", "wearAmt", "wetness"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    for s, p, nm in (
        (mt_orm, "RGB", "orm"),
        (mt_mask, "RGB", "mask"),
        (mt_rough_scale, "", "roughScale"),
        (patina_amt, "", "patinaAmt"),
        (scratch_amt, "", "scratchAmt"),
        (mt_wear, "", "wearAmt"),
        (mt_wet, "", "wetness"),
    ):
        _wire(s, p, mt_rough, nm)

    mt_metal = _custom(
        m_metal,
        "float pAmt = saturate(patinaAmt + wearAmt * 0.85);"
        "float m = saturate(orm.b * metalScale);"
        "return lerp(m, m * 0.35, saturate(mask.r * pAmt));",
        ["orm", "mask", "metalScale", "patinaAmt", "wearAmt"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    for s, p, nm in (
        (mt_orm, "RGB", "orm"),
        (mt_mask, "RGB", "mask"),
        (mt_metal_scale, "", "metalScale"),
        (patina_amt, "", "patinaAmt"),
        (mt_wear, "", "wearAmt"),
    ):
        _wire(s, p, mt_metal, nm)

    mt_det_str_raw = _scalar(m_metal, "DetailNormalStrength", 0.40)
    mt_det_str_gated = graph.create_material_expression(m_metal, unreal.MaterialExpressionMultiply)
    _wire(mt_det_str_raw, "", mt_det_str_gated, "A")
    _wire(mt_metal, "", mt_det_str_gated, "B")
    mt_norm_final = _blend_detail_normal(m_metal, mt_norm, mt_det_n, mt_det_str_gated)
    mt_conv = _metal_to_slab_base(m_metal, mt_col, "", 0.46, mt_metal, "")

    mt_aniso_raw = _scalar(m_metal, "Anisotropy", 0.0)
    mt_aniso_gated = graph.create_material_expression(m_metal, unreal.MaterialExpressionMultiply)
    _wire(mt_aniso_raw, "", mt_aniso_gated, "A")
    _wire(mt_metal, "", mt_aniso_gated, "B")

    slab_metal = graph.create_material_expression(m_metal, unreal.MaterialExpressionSubstrateSlabBSDF)
    _wire(mt_conv, "DiffuseAlbedo", slab_metal, "Diffuse Albedo")
    _wire(mt_conv, "F0", slab_metal, "F0")
    _wire(mt_rough, "", slab_metal, "Roughness")
    _wire(mt_aniso_gated, "", slab_metal, "Anisotropy")
    _wire(mt_norm_final, "", slab_metal, "Normal")
    _wire_root(slab_metal, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _set_usages(m_metal, [unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS])
    receipt["materials"]["MM_Metal"] = _compile_and_save(m_metal)

    # ------------------------------------------------------------------
    # 6. MM_Chainmail (Substrate Masked + POM interlocking links + Used with Clothing)
    # ------------------------------------------------------------------
    m_mail = _fresh_asset("MM_Chainmail", MATERIALS_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    m_mail.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m_mail.set_editor_property("two_sided", True)
    m_mail.set_editor_property("opacity_mask_clip_value", 0.45)

    mail_uv_tiled = _tiled_uv(m_mail, "MailTile", 16.0)
    mail_height_obj = graph.create_material_expression(m_mail, unreal.MaterialExpressionTextureObjectParameter)
    mail_height_obj.set_editor_property("parameter_name", "HeightMap")
    mail_height_obj.set_editor_property("texture", default_white_lin_tex)
    mail_height_obj.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    cam_vec = graph.create_material_expression(m_mail, unreal.MaterialExpressionCameraVectorWS)
    vec_trans = graph.create_material_expression(m_mail, unreal.MaterialExpressionTransform)
    vec_trans.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    vec_trans.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    _wire(cam_vec, "", vec_trans, "")
    pom_ratio = _scalar(m_mail, "POMHeightRatio", 0.015)

    pom_uv = _custom(
        m_mail,
        "float2 curUV = uv;"
        "float2 viewDir = viewTS.xy / max(abs(viewTS.z), 0.25);"
        "float2 deltaUV = (viewDir * heightRatio) / 8.0;"
        "float layerDepth = 1.0 / 8.0;"
        "float curDepth = 0.0;"
        "float sampled = Texture2DSample(heightTex, heightTexSampler, curUV).r;"
        "[unroll] for (int i = 0; i < 8; ++i) {"
        "  if (curDepth < (1.0 - sampled)) {"
        "    curUV -= deltaUV;"
        "    sampled = Texture2DSample(heightTex, heightTexSampler, curUV).r;"
        "    curDepth += layerDepth;"
        "  }"
        "}"
        "return curUV;",
        ["uv", "viewTS", "heightRatio", "heightTex"],
        unreal.CustomMaterialOutputType.CMOT_FLOAT2,
    )
    _wire(mail_uv_tiled, "", pom_uv, "uv")
    _wire(vec_trans, "", pom_uv, "viewTS")
    _wire(pom_ratio, "", pom_uv, "heightRatio")
    _wire(mail_height_obj, "", pom_uv, "heightTex")

    ml_base = _tex_param(m_mail, "BaseColor")
    ml_norm = _tex_param(m_mail, "Normal", is_normal=True)
    ml_orm = _tex_param(m_mail, "ORM", linear=True)
    ml_alpha = _tex_param(m_mail, "OpacityMask", linear=True)
    for t in (ml_base, ml_norm, ml_orm, ml_alpha):
        _wire(pom_uv, "", t, "")

    ml_tint = _vector(m_mail, "MetalTint", (0.55, 0.56, 0.58, 1.0))
    ml_col = graph.create_material_expression(m_mail, unreal.MaterialExpressionMultiply)
    _wire(ml_base, "RGB", ml_col, "A")
    _wire(ml_tint, "", ml_col, "B")
    ml_conv = _metal_to_slab_base(m_mail, ml_col, "", 0.50, ml_orm, "B")

    slab_mail = graph.create_material_expression(m_mail, unreal.MaterialExpressionSubstrateSlabBSDF)
    _wire(ml_conv, "DiffuseAlbedo", slab_mail, "Diffuse Albedo")
    _wire(ml_conv, "F0", slab_mail, "F0")
    _wire(ml_orm, "G", slab_mail, "Roughness")
    _wire(_scalar(m_mail, "Anisotropy", 0.0), "", slab_mail, "Anisotropy")
    _wire(ml_norm, "RGB", slab_mail, "Normal")
    _wire_root(slab_mail, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _wire_root(ml_alpha, "R", unreal.MaterialProperty.MP_OPACITY_MASK)
    _set_usages(
        m_mail,
        [
            unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH,
            unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS,
            unreal.MaterialUsage.MATUSAGE_CLOTHING,
        ],
    )
    receipt["materials"]["MM_Chainmail"] = _compile_and_save(m_mail)

    # ------------------------------------------------------------------
    # 7. MM_ClayOverride (Neutral matte clay for bare-geometry LOD0 audits)
    # ------------------------------------------------------------------
    m_clay = _fresh_asset("MM_ClayOverride", MATERIALS_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    clay_albedo = _vector(m_clay, "ClayColor", (0.31, 0.30, 0.29, 1.0))
    clay_rough = _scalar(m_clay, "ClayRoughness", 0.72)
    clay_zero = graph.create_material_expression(m_clay, unreal.MaterialExpressionConstant)
    clay_zero.set_editor_property("r", 0.0)
    clay_conv = _metal_to_slab_base(m_clay, clay_albedo, "", 0.25, clay_zero, "")
    slab_clay = graph.create_material_expression(m_clay, unreal.MaterialExpressionSubstrateSlabBSDF)
    _wire(clay_conv, "DiffuseAlbedo", slab_clay, "Diffuse Albedo")
    _wire(clay_conv, "F0", slab_clay, "F0")
    _wire(clay_rough, "", slab_clay, "Roughness")
    _wire_root(slab_clay, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _set_usages(
        m_clay,
        [
            unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH,
            unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS,
            unreal.MaterialUsage.MATUSAGE_CLOTHING,
        ],
    )
    receipt["materials"]["MM_ClayOverride"] = _compile_and_save(m_clay)

    # ------------------------------------------------------------------
    # 8. Standardized Look-Dev Studio Level (/Game/LookDev/L_CharacterStudio)
    # ------------------------------------------------------------------
    lvl_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if assets.does_asset_exist(LOOKDEV_LEVEL_PATH):
        if not lvl_sub.load_level(LOOKDEV_LEVEL_PATH):
            raise RuntimeError(f"Failed to load existing studio level {LOOKDEV_LEVEL_PATH}")
        studio_labels = {
            "StudioFloor",
            "StudioBackdropDome",
            "StudioPostProcess",
            "Daylight_KeySun",
            "Studio_SkyLight",
            "Daylight_CoolFill",
            "Daylight_Rim",
            "Daylight_FloorBounce",
            "ShadeFire_WarmFirelight",
            "ShadeFire_CoolShadeRim",
        }
        for existing_actor in list(actor_sub.get_all_level_actors()):
            if existing_actor.get_actor_label() in studio_labels:
                actor_sub.destroy_actor(existing_actor)
    else:
        if not lvl_sub.new_level(LOOKDEV_LEVEL_PATH):
            raise RuntimeError(f"Failed to create studio level {LOOKDEV_LEVEL_PATH}")

    # Studio backdrop & floor: matched mid-grey tone (`FloorColor * 2.24 == BackdropColor == 0.220`) + 280 m floor radius
    # with ray-tracing/DF/GI/reflection flags off so camera primary rays see a seamless uniform studio sweep like `Set A`
    # while 100% of Lumen GI & Reflections hit `T_StudioSoftboxHDRI` unobstructed!
    m_bg = _fresh_asset("MM_StudioBackdrop", "/Game/LookDev", unreal.Material, unreal.MaterialFactoryNew())
    m_bg.set_editor_property("two_sided", True)
    bg_emissive = _vector(m_bg, "BackdropColor", (0.220, 0.218, 0.224, 1.0))
    bg_opaque = graph.create_material_expression(m_bg, unreal.MaterialExpressionConstant3Vector)
    bg_opaque.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 0.0, 1.0))
    unlit_bg = graph.create_material_expression(m_bg, unreal.MaterialExpressionSubstrateUnlitBSDF)
    _wire(bg_emissive, "", unlit_bg, "EmissiveColor")
    _wire(bg_opaque, "", unlit_bg, "TransmittanceColor")
    _wire_root(unlit_bg, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _compile_and_save(m_bg)

    m_floor = _fresh_asset("MM_StudioFloor", "/Game/LookDev", unreal.Material, unreal.MaterialFactoryNew())
    fl_col = _vector(m_floor, "FloorColor", (0.098, 0.097, 0.100, 1.0))
    fl_rough = _scalar(m_floor, "FloorRoughness", 0.94)
    fl_zero = graph.create_material_expression(m_floor, unreal.MaterialExpressionConstant)
    fl_zero.set_editor_property("r", 0.0)
    fl_conv = _metal_to_slab_base(m_floor, fl_col, "", 0.06, fl_zero, "")
    slab_fl = graph.create_material_expression(m_floor, unreal.MaterialExpressionSubstrateSlabBSDF)
    _wire(fl_conv, "DiffuseAlbedo", slab_fl, "Diffuse Albedo")
    _wire(fl_conv, "F0", slab_fl, "F0")
    _wire(fl_rough, "", slab_fl, "Roughness")
    _wire_root(slab_fl, "", unreal.MaterialProperty.MP_FRONT_MATERIAL)
    _compile_and_save(m_floor)

    plane_mesh = unreal.load_asset("/Engine/BasicShapes/Plane.Plane")
    floor = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, 0.0))
    floor.set_actor_label("StudioFloor")
    floor.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    floor.static_mesh_component.set_static_mesh(plane_mesh)
    floor.static_mesh_component.set_material(0, m_floor)
    for f_prop in (
        "cast_shadow",
        "affect_distance_field_lighting",
        "affect_dynamic_indirect_lighting",
        "visible_in_ray_tracing",
        "visible_in_reflection_captures",
    ):
        try:
            floor.static_mesh_component.set_editor_property(f_prop, False)
        except Exception:
            pass
    floor.set_actor_scale3d(unreal.Vector(560.0, 560.0, 1.0))

    sphere_mesh = unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    dome = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, 0.0))
    dome.set_actor_label("StudioBackdropDome")
    dome.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    dome.static_mesh_component.set_static_mesh(sphere_mesh)
    dome.static_mesh_component.set_material(0, m_bg)
    for d_prop in (
        "cast_shadow",
        "affect_distance_field_lighting",
        "affect_dynamic_indirect_lighting",
        "visible_in_ray_tracing",
        "visible_in_reflection_captures",
    ):
        try:
            dome.static_mesh_component.set_editor_property(d_prop, False)
        except Exception:
            pass
    dome.set_actor_scale3d(unreal.Vector(600.0, 600.0, 600.0))

    # Unbound PostProcessVolume with locked neutral EV=0 exposure (min=max=1.0) so lighting tiers compare honestly.
    ppv = actor_sub.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0.0, 0.0, 100.0))
    ppv.set_actor_label("StudioPostProcess")
    ppv.set_editor_property("unbound", True)
    pp_s = ppv.get_editor_property("settings")
    pp_s.set_editor_property("override_auto_exposure_method", True)
    pp_s.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
    pp_s.set_editor_property("override_auto_exposure_min_brightness", True)
    pp_s.set_editor_property("auto_exposure_min_brightness", 1.0)
    pp_s.set_editor_property("override_auto_exposure_max_brightness", True)
    pp_s.set_editor_property("auto_exposure_max_brightness", 1.0)
    pp_s.set_editor_property("override_auto_exposure_bias", True)
    pp_s.set_editor_property("auto_exposure_bias", 0.0)
    pp_s.set_editor_property("override_bloom_intensity", True)
    pp_s.set_editor_property("bloom_intensity", 0.15)
    pp_s.set_editor_property("override_vignette_intensity", True)
    pp_s.set_editor_property("vignette_intensity", 0.0)
    for l_prop, l_val in (
        ("override_lumen_max_trace_distance", True),
        ("lumen_max_trace_distance", 12000.0),
        ("override_lumen_scene_view_distance", True),
        ("lumen_scene_view_distance", 12000.0),
    ):
        try:
            pp_s.set_editor_property(l_prop, l_val)
        except Exception:
            pass
    ppv.set_editor_property("settings", pp_s)

    # Preset 1: Lumen Hero Midday Daylight (high-contrast photographic studio softbox HDRI matching Cycles `garment_render.py`!)
    def _ensure_studio_softbox_cubemap():
        import math
        cube_path = "/Game/LookDev/T_StudioSoftboxHDRI"
        if assets.does_asset_exist(cube_path):
            assets.delete_asset(cube_path)
        w_h, h_h = 256, 128
        scanlines = [f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {h_h} +X {w_h}\n".encode("ascii")]
        dirs = (
            (math.sin(1.08) * math.cos(-0.92), math.sin(1.08) * math.sin(-0.92), math.cos(1.08), 3.15, 3.10, 3.02, 3.2),
            (math.sin(1.30) * math.cos(-2.15), math.sin(1.30) * math.sin(-2.15), math.cos(1.30), 2.15, 2.16, 2.20, 2.6),
            (math.sin(1.16) * math.cos(1.20), math.sin(1.16) * math.sin(1.20), math.cos(1.16), 2.55, 2.52, 2.48, 3.0),
            (math.sin(1.20) * math.cos(2.55), math.sin(1.20) * math.sin(2.55), math.cos(1.20), 1.85, 1.85, 1.86, 2.8),
        )
        for y in range(h_h):
            th = math.pi * (y + 0.5) / float(h_h)
            st, ct = math.sin(th), math.cos(th)
            r_b, g_b, b_b, e_b = bytearray(w_h), bytearray(w_h), bytearray(w_h), bytearray(w_h)
            for x in range(w_h):
                ph = 2.0 * math.pi * (x + 0.5) / float(w_h) - math.pi
                dx, dy, dz = st * math.cos(ph), st * math.sin(ph), ct
                top_w = max(0.0, (dz - 0.35) / 0.65) ** 1.6
                flr_w = max(0.0, -dz) ** 0.8
                rv = 0.095 * (1.0 - flr_w) + 0.070 * flr_w + 0.62 * top_w
                gv = 0.095 * (1.0 - flr_w) + 0.070 * flr_w + 0.62 * top_w
                bv = 0.100 * (1.0 - flr_w) + 0.074 * flr_w + 0.64 * top_w
                for lx, ly, lz, lr, lg, lb, pw in dirs:
                    dp = max(0.0, dx * lx + dy * ly + dz * lz)
                    if dp > 0.38:
                        w_s = ((dp - 0.38) / 0.62) ** pw
                        rv += lr * w_s; gv += lg * w_s; bv += lb * w_s
                mv = max(rv, gv, bv)
                if mv < 1e-32:
                    r_b[x] = g_b[x] = b_b[x] = e_b[x] = 0
                else:
                    fr, exp = math.frexp(mv)
                    sc = fr * 256.0 / mv
                    r_b[x] = min(255, int(rv * sc))
                    g_b[x] = min(255, int(gv * sc))
                    b_b[x] = min(255, int(bv * sc))
                    e_b[x] = min(255, max(0, exp + 128))
            row = bytearray(b"\x02\x02\x01\x00")
            for ch in (r_b, g_b, b_b, e_b):
                row.append(128); row.extend(ch[:128]); row.append(128); row.extend(ch[128:])
            scanlines.append(bytes(row))
        with tempfile.TemporaryDirectory() as td_h:
            hdr_p = Path(td_h) / "T_StudioSoftboxHDRI.hdr"
            hdr_p.write_bytes(b"".join(scanlines))
            t_imp = unreal.AssetImportTask()
            t_imp.filename = hdr_p.as_posix()
            t_imp.destination_path = "/Game/LookDev"
            t_imp.destination_name = "T_StudioSoftboxHDRI"
            t_imp.replace_existing = True
            t_imp.automated = True
            t_imp.save = True
            tools.import_asset_tasks([t_imp])
        loaded_c = unreal.load_asset(cube_path)
        return loaded_c if isinstance(loaded_c, unreal.TextureCube) else None

    sun = actor_sub.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0.0, 0.0, 350.0), unreal.Rotator(pitch=-26.0, yaw=-124.0, roll=0.0)
    )
    sun.set_actor_label("Daylight_KeySun")
    sun.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sun.light_component.set_intensity(2.45)
    sun.light_component.set_light_color(unreal.LinearColor(1.0, 0.99, 0.97, 1.0))
    sun.light_component.set_editor_property("cast_shadows", True)
    for k_prop, v_prop in (
        ("light_source_angle", 9.0),
        ("contact_shadow_length", 0.015),
        ("contact_shadow_length_in_ws", False),
        ("shadow_bias", 0.30),
        ("shadow_slope_bias", 0.65),
    ):
        try:
            sun.light_component.set_editor_property(k_prop, v_prop)
        except Exception:
            pass

    sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0.0, 0.0, 420.0))
    sky.set_actor_label("Studio_SkyLight")
    sky.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    studio_cube = _ensure_studio_softbox_cubemap() or unreal.load_asset(
        "/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1.EpicQuadPanorama_CC+EV1"
    )
    if studio_cube is not None:
        sky.light_component.set_editor_property("cubemap", studio_cube)
    sky.light_component.set_editor_property("lower_hemisphere_is_black", False)
    sky.light_component.set_lower_hemisphere_color(unreal.LinearColor(0.11, 0.11, 0.115, 1.0))
    sky.light_component.set_light_color(unreal.LinearColor(1.0, 0.995, 0.985, 1.0))
    sky.light_component.set_intensity(1.05)

    fill_day = actor_sub.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(-180.0, 180.0, 150.0), unreal.Rotator(pitch=-6.0, yaw=-32.0, roll=0.0)
    )
    fill_day.set_actor_label("Daylight_CoolFill")
    fill_day.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    fill_day.light_component.set_intensity(0.92)
    fill_day.light_component.set_light_color(unreal.LinearColor(0.99, 0.99, 0.99, 1.0))
    fill_day.light_component.set_editor_property("cast_shadows", False)

    # Crisp edge-separating rim (`0.44`; rotates camera-relative across Front, Side, and Back turnarounds!)
    rim_day = actor_sub.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0.0, -240.0, 210.0), unreal.Rotator(pitch=-18.0, yaw=68.0, roll=0.0)
    )
    rim_day.set_actor_label("Daylight_Rim")
    rim_day.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    rim_day.light_component.set_intensity(0.44)
    rim_day.light_component.set_light_color(unreal.LinearColor(0.99, 0.985, 0.97, 1.0))
    rim_day.light_component.set_editor_property("cast_shadows", False)

    # Gentle studio floor bounce (`0.36` — lifts crushed underside shadows while keeping muscle/plate valleys sculpted!)
    bounce_day = actor_sub.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0.0, 0.0, -120.0), unreal.Rotator(pitch=56.0, yaw=-90.0, roll=0.0)
    )
    bounce_day.set_actor_label("Daylight_FloorBounce")
    bounce_day.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    bounce_day.light_component.set_intensity(0.36)
    bounce_day.light_component.set_light_color(unreal.LinearColor(0.98, 0.98, 0.98, 1.0))
    bounce_day.light_component.set_editor_property("cast_shadows", False)

    # Preset 2: Lumen Cool Shade & Warm Local Firelight (natural soft amber campfire key casting warm dermal
    # illumination & gentle ear rim glow — ZERO clipped neon-orange LED hotspot!)
    fire_key = actor_sub.spawn_actor_from_class(
        unreal.PointLight, unreal.Vector(-135.0, -145.0, 120.0)
    )
    fire_key.set_actor_label("ShadeFire_WarmFirelight")
    fire_key.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    fire_key.light_component.set_editor_property("use_inverse_squared_falloff", False)
    fire_key.light_component.set_editor_property("light_falloff_exponent", 2.0)
    fire_key.light_component.set_intensity(3.4)
    fire_key.light_component.set_light_color(unreal.LinearColor(1.0, 0.62, 0.30, 1.0))
    fire_key.light_component.set_editor_property("attenuation_radius", 900.0)
    fire_key.light_component.set_editor_property("source_radius", 28.0)
    fire_key.light_component.set_editor_property("cast_shadows", True)
    fire_key.light_component.set_transmission(True)
    fire_key.set_actor_hidden_in_game(True)
    fire_key.light_component.set_visibility(False)

    fire_rim = actor_sub.spawn_actor_from_class(unreal.PointLight, unreal.Vector(145.0, 165.0, 172.0))
    fire_rim.set_actor_label("ShadeFire_CoolShadeRim")
    fire_rim.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    fire_rim.light_component.set_editor_property("use_inverse_squared_falloff", False)
    fire_rim.light_component.set_editor_property("light_falloff_exponent", 2.0)
    fire_rim.light_component.set_intensity(3.4)
    fire_rim.light_component.set_light_color(unreal.LinearColor(0.76, 0.88, 1.0, 1.0))
    fire_rim.light_component.set_editor_property("attenuation_radius", 1200.0)
    fire_rim.light_component.set_editor_property("source_radius", 65.0)
    fire_rim.light_component.set_editor_property("cast_shadows", False)
    fire_rim.set_actor_hidden_in_game(True)
    fire_rim.light_component.set_visibility(False)

    if not lvl_sub.save_current_level():
        raise RuntimeError(f"Failed to save studio level {LOOKDEV_LEVEL_PATH}")
    receipt["level"] = LOOKDEV_LEVEL_PATH

    if receipt_path is not None:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("BUILD_CHARACTER_STUDIO_OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, help="UE 5.8.4 installation directory")
    parser.add_argument("--studio-dir", type=Path, help="External UE studio project folder (outside Git)")
    parser.add_argument("--receipt", type=Path, help="JSON receipt output path (outside Git)")
    args, _ = parser.parse_known_args()

    if _in_unreal():
        _ue_build_all(args.receipt)
        return 0

    from studio_common import resolve_asset_workspace, resolve_ue_engine, run_ue_python, stage_studio_project

    engine = resolve_ue_engine(args.engine)
    ws = resolve_asset_workspace()
    studio_dir = args.studio_dir or (ws / "ue5-body-v1" / "studio_project")
    uproject = stage_studio_project(studio_dir, include_cpp_source=False)
    receipt = args.receipt or (studio_dir / "studio_build_receipt.json")
    log_path = studio_dir / "logs" / "build_character_studio.log"
    rc = run_ue_python(
        engine,
        uproject,
        Path(__file__),
        ["--receipt", str(receipt)],
        nullrhi=True,
        log_path=log_path,
    )
    if rc != 0:
        raise SystemExit(f"build_character_studio failed (rc={rc}). See {log_path}")
    print(receipt.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
