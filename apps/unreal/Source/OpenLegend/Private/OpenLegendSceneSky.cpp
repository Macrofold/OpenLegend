// What the weather does to the scene's sky, light and air. UpdateDaylight in OpenLegendScene.cpp
// works out the sky that the hour alone would give. This file lays the weather over it.
//
// - A fair day (cloud up to .15, no rain, snow, storm or fog) shows the hour's sky unchanged.
//   That look is approved work. Every term here must be zero for it.
// - The usual camera looks down and shows no sky, so weather is told on the ground: weaker and
//   softer sunlight, fading shadows, passing cloud shadows, and mist between the trees.
// - Clouds take light away from the day only. At dusk and night the ground keeps at least the
//   light it has under a clear sky, so people, paths and dangers stay readable in a storm.
// - Height fog thickens with distance from the camera. The mist pass hides things by their
//   distance from the player, and is what matches the sight the server allows.
// - Changing some light and fog values makes the engine rebuild them, so they are written only
//   when the weather has changed enough to see.
// - People and animals keep the materials of their model files. Rain and snow show on them as one
//   thin overlay, drawn only on figures that are wet or snowy.
// Contract: docs/projects/weather-tech-design.md#sky-and-light
#include "OpenLegendScene.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendWeather.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
    // Weather below this change cannot be seen.
    constexpr float LeastSeenChange = .003f;
    constexpr float FaintestGlow = .002f;
    // The mist never becomes a solid wall, so the shape of the land still shows a little.
    constexpr float ThickestMist = .94f;

    // Clouds from the first that dim the sun to a closed grey sky.
    float Overcast(const FOpenLegendAir& Air) { return FMath::SmoothStep(.30f, .92f, Air.Cloud); }
    // Separate clouds with sun between them. This is when their shadows cross the land.
    float Broken(const FOpenLegendAir& Air)
    {
        return FMath::SmoothStep(.30f, .45f, Air.Cloud) * (1.f - FMath::SmoothStep(.75f, .95f, Air.Cloud));
    }
    float LyingSnow(const FOpenLegendAir& Air) { return FMath::Min(1.f, Air.SnowCentimetres / 3.f); }

    // The colour of thick air by day.
    FLinearColor DayMurk(const FOpenLegendAir& Air)
    {
        FLinearColor Murk = FMath::Lerp(FLinearColor(.42f, .46f, .50f), FLinearColor(.36f, .41f, .46f), Air.Rain);
        Murk = FMath::Lerp(Murk, FLinearColor(.43f, .48f, .55f), Air.Snow);
        Murk = FMath::Lerp(Murk, FLinearColor(.46f, .51f, .56f), Air.Fog * (1.f - FMath::Max(Air.Rain, Air.Snow)));
        // Heavy greenish grey, the colour that says a storm is close.
        return FMath::Lerp(Murk, FLinearColor(.20f, .245f, .25f), .85f * Air.Storm);
    }

    // Trees and grass keep out no rain, and the shelter picture would turn a wood into a roof.
    bool HasLeaves(const UPrimitiveComponent& Shape)
    {
        for (int32 Slot = 0; Slot < Shape.GetNumMaterials(); ++Slot)
            if (const auto* Paint = Shape.GetMaterial(Slot); Paint && Paint->GetBlendMode() == BLEND_Masked) return true;
        return false;
    }
}

void AOpenLegendScene::RefreshShelter()
{
    if (ShelterRevision == GeometryRevision) return;
    ShelterRevision = GeometryRevision;
    auto Shapes = Geometry;
    for (const auto& Shape : Scenery)
        if (Shape.IsValid() && !HasLeaves(*Shape)) Shapes.Add(Shape);
    for (const auto& Entry : Contacts) Shapes.Append(Entry.Value.AssemblyPieces);
    // World x runs to the scene's -Y and world z to its X.
    const FBox2D Land = bHasGeometry
        ? FBox2D(FVector2D(0., -100. * MapWidth), FVector2D(100. * MapHeight, 0.)) : FBox2D(ForceInit);
    Weather->ShapesChanged(MoveTemp(Shapes), Land);
}

void AOpenLegendScene::SettleOnFigures()
{
    const auto& Frame = Weather->Shown();
    const auto& Air = Frame.Air;
    SinceSettled += Frame.Seconds;
    if (SinceSettled < .5f || !CoatPaint) return;
    const float Passed = SinceSettled;
    SinceSettled = 0.f;
    const float Lying = LyingSnow(Air);
    const auto Cover = [this](const auto& Parts, float Wet, float Snowy, float Open, bool bLiving, bool bInstanced)
    {
        const bool bShow = Wet > 0.f || Snowy > 0.f || (Open > 0.f && (bLiving || !bInstanced));
        // Compute one combined vertical span across all sub-parts (e.g., Mutable head/torso/dress)
        // so foot/boot snow stays at the figure's ground level rather than repeating on upper part seams.
        float FootZ = 0.f, TopZ = 0.f;
        if (!bInstanced && bShow)
        {
            bool bAnyBounds = false;
            for (const auto& Part : Parts)
            {
                if (!Part.IsValid()) continue;
                const FBoxSphereBounds Box = Part->Bounds;
                const float MinZ = float(Box.Origin.Z - Box.BoxExtent.Z);
                const float MaxZ = float(Box.Origin.Z + Box.BoxExtent.Z);
                if (!bAnyBounds) { FootZ = MinZ; TopZ = MaxZ; bAnyBounds = true; }
                else { FootZ = FMath::Min(FootZ, MinZ); TopZ = FMath::Max(TopZ, MaxZ); }
            }
        }
        for (const auto& Part : Parts)
        {
            if (!Part.IsValid()) continue;
            const bool bActive = bInstanced ? (Wet + Snowy > 0.f) : bShow;
            Part->SetOverlayMaterial(bActive ? CoatPaint.Get() : nullptr);
            Part->SetCustomPrimitiveDataVector4(0, FVector4(Wet, Snowy, FootZ, TopZ));
            Part->SetCustomPrimitiveDataFloat(4, bLiving ? -Open : Open);
        }
    };
    const auto CoverPicture = [](UPrimitiveComponent* Mask, float Wet, float Snowy, float Open, bool bLiving)
    {
        if (!Mask) return;
        Mask->SetCustomPrimitiveDataVector4(0, FVector4(Wet, Snowy, Open, bLiving ? 1.f : 0.f));
    };
    const auto Settle = [&](FBodyArt& Art, const FVector& Foot)
    {
        // Living people darken in rain, catch light snow during snowfall, and carry subtle boot/hem snow
        // when standing in lying snow. Clothes made by the wardrobe darken by themselves.
        const bool bFalling = Air.Rain + Air.Snow > .02f;
        const bool bLyingOpen = Lying > .02f;
        if (!bFalling && !bLyingOpen && Art.Wet + Art.Snowy <= 0.f) return;
        const float Open = (bFalling || bLyingOpen) ? 1.f - Weather->RoofOver(Foot) : 0.f;
        const float Wet = Art.Mutable ? 0.f : FMath::Min(1.f, 2.5f * Air.Rain) * Open;
        const float TargetSnow = FMath::Clamp(1.6f * (Air.Snow - Air.Rain), 0.f, 1.f) * Open;
        // Rain soaks in within half a minute, dries over two and washes snow off. Snow is shaken off sooner.
        Art.Wet = FMath::FInterpConstantTo(Art.Wet, Wet, Passed, Wet > Art.Wet ? 1.f / 30.f : 1.f / 120.f);
        Art.Snowy = FMath::FInterpConstantTo(Art.Snowy, TargetSnow, Passed, TargetSnow > Art.Snowy ? 1.f / 40.f : 1.f / 15.f);
        const float ShowOpen = (Art.Wet > 0.f || Art.Snowy > 0.f || Lying > .02f) ? Open : 0.f;
        Cover(Art.Parts, Art.Wet, Art.Snowy, ShowOpen, true, false);
        CoverPicture(Art.PictureMask.Get(), Art.Wet, Art.Snowy, ShowOpen, true);
    };
    // Instanced rocks & scattered pebbles compute roof shelter and ground height directly in OLCoat.
    Cover(SceneryRocks, Air.GroundWet, Lying, 1.f, false, true);
    const auto SettleOnThing = [&](FBodyArt& Art, UStaticMeshComponent* FallbackMesh, const FVector& Foot)
    {
        const bool bAny = Air.GroundWet > .02f || Lying > .02f || Air.Snow > .02f;
        if (!bAny && Art.Wet + Art.Snowy <= 0.f) return;
        // The hearth's own material already answers the weather; masked-leaf bushes use ContactLeaf/ScanCutout.
        if (Art.Paths.StartsWith(TEXT("staticFire|")) || Art.Parts.ContainsByPredicate(
            [](const auto& Part) { return Part.IsValid() && HasLeaves(*Part); })) return;
        const float Open = bAny ? 1.f - Weather->RoofOver(Foot) : 0.f;
        Art.Wet = Air.GroundWet * Open;
        Art.Snowy = Lying * Open;
        if (!Art.Parts.IsEmpty())
            Cover(Art.Parts, Art.Wet, Art.Snowy, bAny ? Open : 0.f, false, false);
        else if (Art.PictureMask.IsValid())
            CoverPicture(Art.PictureMask.Get(), Art.Wet, Art.Snowy, bAny ? Open : 0.f, false);
        else if (FallbackMesh && FallbackMesh->IsVisible())
        {
            TArray<TWeakObjectPtr<UMeshComponent>, TInlineAllocator<1>> One = { FallbackMesh };
            Cover(One, Art.Wet, Art.Snowy, bAny ? Open : 0.f, false, false);
        }
    };
    Settle(OwnArt, OwnSceneLocation);
    // Only living people and animals have a walk blocker.
    for (auto& Entry : Contacts)
    {
        const FVector Foot = OpenLegend::ToScene(Entry.Value.ShownFoot);
        if (Entry.Value.WalkBlocker.IsValid()) Settle(Entry.Value.Art, Foot);
        else SettleOnThing(Entry.Value.Art, Entry.Value.Mesh.Get(), Foot);
    }
}

void AOpenLegendScene::MoveClouds()
{
    auto* Paint = Clouds->IsVisible() ? Cast<UMaterialInstanceDynamic>(Clouds->GetMaterial()) : nullptr;
    if (!Paint) return;
    const auto& Frame = Weather->Shown();
    const double Passed = Frame.bCalm ? 0. : Frame.Seconds, Wind = Frame.Air.WindMetres;
    // The whole layer travels with the wind while its detail streams through it. The usual
    // breeze of 1.5 m/s keeps the detail at the speed of the approved clear sky.
    CloudPlace += Frame.WindToward * ((8. + 3. * Wind) * Passed / (1000. * SkyKilometres));
    CloudShape += FVector(-UE_DOUBLE_SQRT_2 * Frame.WindToward, .5) * ((.4 + .4 * Wind) * Passed);
    Paint->SetVectorParameterValue(TEXT("Layout_GlobalTexturePlacement"),
        FLinearColor(float(CloudPlace.X), float(CloudPlace.Y), 0.f, 0.f));
    // The stock material multiplies this speed by all the time since the world began, so a
    // change of wind would throw the clouds across the sky. Dividing by that time leaves only
    // the distance added up here.
    if (const double Time = GetWorld()->GetTimeSeconds(); Time > .1)
        Paint->SetVectorParameterValue(TEXT("Layout_WindControls"),
            FLinearColor(float(CloudShape.X / Time), float(CloudShape.Y / Time), float(CloudShape.Z / Time), 1.f / 3.f));
}

void AOpenLegendScene::ShowFlash(float Glow)
{
    // Its shadow shaders compile when it is first drawn. Spend that second as the storm
    // gathers, too faint to see, so the first flash is not a stutter.
    const bool bWarming = FlashWarming > 0.f && Weather->Shown().Air.Storm > .1f;
    if (bWarming) FlashWarming -= Weather->Shown().Seconds;
    const bool bLit = Glow > FaintestGlow || bWarming;
    if (bLit)
    {
        FlashLight->SetWorldRotation((-Weather->FlashToward()).Rotation());
        FlashLight->SetIntensity(FMath::Max(.001f, Glow * FMath::Lerp(2.4f, 3.2f, HourSky.Day)));
    }
    FlashLight->SetVisibility(bLit);
}

void AOpenLegendScene::ShowMist(float Glow)
{
    const auto& Frame = Weather->Shown();
    const auto& Air = Frame.Air;
    const float Cover = MistPaint && OwnBody ? ThickestMist * FMath::SmoothStep(0.f, .42f, 1.f - Air.Sight) : 0.f;
    MistPass->bEnabled = Cover > 0.f || Air.GroundWet > 0.f;
    // The engine searches the picture for reflections on anything smoother than this. From a high camera that
    // smears a person at a puddle into a brown block, so on wet ground only the river stays smooth enough.
    MistPass->Settings.ScreenSpaceReflectionMaxRoughness = FMath::Lerp(.6f, .3f, FMath::SmoothStep(0.f, .5f, Air.GroundWet));
    if (!MistPaint) return;
    // Without weight the mist is not drawn.
    MistPass->Settings.WeightedBlendables.Array[0].Weight = Cover > 0.f ? 1.f : 0.f;
    if (Cover <= 0.f) return;
    const FVector Eye = OwnSceneLocation + FVector(0., 0., 90. * OwnHeight);
    MistPaint->SetVectorParameterValue(TEXT("Viewer"), FLinearColor(float(Eye.X), float(Eye.Y), float(Eye.Z),
        float(100. * ClearSightMetres * FMath::Max(Air.Sight, .02f))));
    FLinearColor Lit = FMath::Lerp(FLinearColor(.035f, .045f, .070f) * (1.f + .8f * LyingSnow(Air)),
        DayMurk(Air), HourSky.Day);
    Lit += FLinearColor(.16f, .08f, .045f) * (HourSky.Afterglow * (1.f - .7f * Overcast(Air)));
    Lit += FLinearColor(.42f, .48f, .58f) * Glow;
    Lit.A = Cover;
    MistPaint->SetVectorParameterValue(TEXT("Mist"), Lit);
    // Thin mist lies in the low ground. Thick mist, rain and snow fill the air.
    const float Low = Air.Fog / FMath::Max(Air.Fog + 2.f * FMath::Max(Air.Rain, Air.Snow), UE_KINDA_SMALL_NUMBER)
        * (1.f - FMath::SmoothStep(.45f, .90f, Air.Fog));
    const FVector2D Drift = Frame.bCalm ? FVector2D::ZeroVector : Weather->GustTravel();
    MistPaint->SetVectorParameterValue(TEXT("MistDrift"),
        FLinearColor(float(Drift.X), float(Drift.Y), Low, float(OwnSceneLocation.Z)));
    // Warm sunlit in-scattering direction & strength (strongest in morning/afternoon valley mist).
    const FVector TowardSun = Sun ? -Sun->GetForwardVector() : FVector(0., 0., 1.);
    const float SunGlow = FMath::Min(1.f, (HourSky.Day + .45f * HourSky.Afterglow) * (1.f - .65f * Overcast(Air))
        * FMath::Max(Air.Fog, .25f * FMath::Max(Air.Rain, Air.Snow)));
    MistPaint->SetVectorParameterValue(TEXT("MistSun"),
        FLinearColor(float(TowardSun.X), float(TowardSun.Y), float(TowardSun.Z), SunGlow));
}

void AOpenLegendScene::BlendWeather(bool bForce)
{
    const auto& Frame = Weather->Shown();
    const auto& Air = Frame.Air;
    const float Glow = Weather->FlashGlow();
    ShowFlash(Glow);
    ShowMist(Glow);
    if (!HourSky.bSun) return;

    // Both setters return at once when nothing changed. Half-metre steps keep a walk uphill
    // from rebuilding the fog on every frame.
    if (Air.Fog > 0.f) Horizon->SetSecondFogHeightOffset(float(FMath::GridSnap(OwnSceneLocation.Z, 50.)));
    // Keep camera-distance height fog behind the player when weather fog is active so it does not
    // wash out the foreground on top of OLMist; on clear days keep the approved 1100 cm start.
    const bool bFogHides = !MistPaint && Air.Sight < 1.f;
    const bool bPushHorizon = bFogHides || Air.Fog > .12f;
    Horizon->SetStartDistance(bPushHorizon
        ? float(FMath::GridSnap(FVector::Dist(Frame.Eye, OwnSceneLocation), 100.)) : 1100.f);

    if (!bForce && Glow == BlendedGlow && FOpenLegendAir::Difference(Air, BlendedAir) < LeastSeenChange) return;
    if (Glow > FaintestGlow && BlendedGlow <= FaintestGlow) FlashSlice = FMath::FRand();
    BlendedAir = Air;
    BlendedGlow = Glow;

    const auto& Hour = HourSky;
    const float Day = Hour.Day, Dark = 1.f - Day;
    const float Grey = Overcast(Air), Gaps = Broken(Air), White = LyingSnow(Air);
    const float Falling = FMath::Max(Air.Rain, Air.Snow);
    const float FogSoft = FMath::SmoothStep(.15f, .85f, Air.Fog);
    // Thick fog scatters direct sunlight like overcast cloud, softening harsh shadows (zero on clear days).
    const float Haze = FMath::Max(Grey, .88f * FogSoft);
    const float Thick = FMath::Max3(Grey, Falling, Air.Fog);

    // Sun and moon. Bright snow would burn out under the full clear sun.
    const float SunShare = FMath::Lerp(1.f, .20f, Grey) * (1.f - .44f * FogSoft * (1.f - .5f * Grey))
        * (1.f - .55f * Air.Storm) * (1.f - .22f * White * Day);
    Sun->SetIntensity(Hour.Sun * SunShare);
    Sun->SetLightColor(FMath::Lerp(Hour.SunColor, FLinearColor(.93f, .96f, 1.f), .8f * Grey));
    Sun->SetVolumetricScatteringIntensity(Hour.SunScattering * (1.f - .7f * Grey));
    Sun->SetLightSourceAngle(FMath::Lerp(.54f, 8.5f, Haze));
    Moon->SetIntensity(Hour.Moon * (1.f - .8f * Haze) * (1.f + .5f * White * (1.f - Haze)));
    // These rebuild the light, so they move in small steps.
    Sun->SetShadowAmount(FMath::GridSnap(FMath::Lerp(FMath::Lerp(1.f, .24f, Haze), .16f, Air.Storm * Grey), 1.f / 64.f));
    bool bRebuild = false;
    const auto Hold = [&bRebuild](auto& Held, const auto& Next)
    {
        if (Held == Next) return;
        Held = Next;
        bRebuild = true;
    };
    Hold(Sun->ContactShadowCastingIntensity, .76f - FMath::GridSnap(.52f * Haze, .02f));
    // With physical water specular (0.255) and height-varying roughness, keep most of the sun's
    // sparkle on wet puddles, grit and bark while gently capping broad ortho-camera noon glare.
    Hold(Sun->SpecularScale, 1.f - FMath::GridSnap(.28f * Air.GroundWet, .02f));
    // Broken cloud darkens the land in patches. The engine's cloud shadow map reaches 150 km each
    // way by default, and working it out took a quarter of the frame. A quarter of that reach
    // with a quarter of the texels a side leaves the usual 600 m to a texel for a sixteenth of
    // the work, and a clear day looks the same. Broken cloud needs an edge that can be seen to
    // pass, so there it is 40 m.
    const float Patches = FMath::Lerp(.30f, .70f, Gaps) * (1.f - FMath::SmoothStep(.80f, .97f, Air.Cloud));
    Hold(Sun->CloudShadowOnSurfaceStrength, .30f + FMath::GridSnap(Patches - .30f, .02f));
    const float Sharp = FMath::GridSnap(FMath::SmoothStep(0.f, .25f, Gaps), .1f);
    Hold(Sun->CloudShadowExtent, FMath::Lerp(37.5f, 10.f, Sharp));
    Hold(Sun->CloudShadowMapResolutionScale, FMath::Lerp(.25f, 1.f, Sharp));
    // The sun also lights the clouds and the sky. Give back most of what the ground lost, or a
    // grey noon would have a night sky.
    Hold(Sun->CloudScatteredLuminanceScale,
        FLinearColor::White * (1.f + FMath::GridSnap(FMath::Pow(SunShare, -.7f) - 1.f, .05f)));
    if (bRebuild) Sun->MarkRenderStateDirty();
    const float SkyShare = FMath::Lerp(1.f, .62f, Grey) * (1.f - .30f * Air.Storm);
    FLinearColor SkyLight = FLinearColor::White * (SkyShare / SunShare);
    SkyLight.A = 1.f;
    Sky->SetSkyAndAerialPerspectiveLuminanceFactor(SkyLight);
    Sky->SetSkyLuminanceFactor(FMath::Lerp(FLinearColor(.58f, .87f, 1.34f), FLinearColor(.90f, 1.f, 1.10f), Grey));

    // Light from the whole sky. It fills the shadows that the sun no longer casts.
    FLinearColor Fill = FMath::Lerp(Hour.AmbientColor, FLinearColor(.74f, .83f, .94f), .75f * Grey * Day);
    Fill = FMath::Lerp(Fill, FLinearColor(.60f, .74f, .72f), .6f * Air.Storm * Day);
    float Strength = Hour.Ambient * (1.f + .06f * Grey + .08f * FogSoft * (1.f - Grey))
        * (1.f - (.28f * Air.Storm + .10f * Air.Rain + .15f * White) * Day);
    Strength += Dark * (.10f * Grey + .07f * Falling);
    // Lying snow throws night light back up, which is why a snowy night is easy to see in.
    Strength *= 1.f + .55f * White * Dark;
    Ambient->SetLightColor(FMath::Lerp(Fill, FLinearColor(.80f, .87f, 1.f), FMath::Min(1.f, .7f * Glow)));
    Ambient->SetIntensity(Strength + .8f * Glow);

    // Distant air. Warm light at the ends of the day survives only through gaps in the cloud.
    const FLinearColor Murk = FMath::Lerp(FLinearColor(.012f, .018f, .036f), DayMurk(Air), Day)
        + FLinearColor(.16f, .072f, .035f) * (Hour.Afterglow * (1.f - .7f * Grey));
    Horizon->SetFogInscatteringColor(FMath::Lerp(Hour.FogColor, Murk, Thick) + FLinearColor(.26f, .30f, .36f) * Glow);
    Horizon->SetDirectionalInscatteringColor(Hour.FogGlow * (1.f - Grey));
    // When OLMist handles player-centered sight fog, keep Horizon's density moderate so it adds
    // soft volumetric aerial perspective to distant hills/trees without double-whitening the foreground.
    float Density = Hour.FogDensity + .045f * Air.Rain + .055f * Air.Snow + .032f * Air.Fog;
    // Unreal's fog lets a twentieth of the light through after 62.35 / density metres.
    if (bFogHides) Density = FMath::Max(Density, 62.35f / float(ClearSightMetres * FMath::Max(Air.Sight, .02f)));
    Horizon->SetFogDensity(Density);
    Horizon->SetSecondFogDensity(.11f * Air.Fog * (1.f - .5f * FMath::SmoothStep(.45f, .90f, Air.Fog)));
    // Sun glints on water need a sun.
    UpdateWaterDaylight(Day * (1.f - .6f * Grey));

    auto* Paint = Clouds->IsVisible() ? Cast<UMaterialInstanceDynamic>(Clouds->GetMaterial()) : nullptr;
    if (!Paint) return;
    const float More = FMath::Clamp((Air.Cloud - .15f) / .85f, 0.f, 1.f);
    Paint->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"), -.105f + .16f * More + .36f * More * More * More);
    Paint->SetScalarParameterValue(TEXT("Cloud_GlobalDensity"), .012f * (1.f + 1.6f * Grey + 1.2f * Air.Storm));
    // Heaps, sheets, wisps and rain clouds. A closed sky is mostly sheets.
    Paint->SetVectorParameterValue(TEXT("Layout_CloudType"), FLinearColor(1.f, 1.f + .8f * Grey, 1.f, 2.f));
    Paint->SetScalarParameterValue(TEXT("StormClouds"), FMath::Max(Air.Storm, .35f * Air.Rain));
    // Lightning inside the cloud, in a different part of it for each flash.
    Paint->SetVectorParameterValue(TEXT("Storm_LightningMasks"), FLinearColor(.32f, 5.f, .5f, 1.f));
    Paint->SetVectorParameterValue(TEXT("Storm_LightningAnim"), FLinearColor(0.f, 0.f, FlashSlice, 1.f));
    Paint->SetVectorParameterValue(TEXT("Storm_LightningColor"), FLinearColor(2.f, 1.8f, 2.f, 10.f * Glow));
}
