#include "OpenLegendShelterMap.h"

#include "Algo/AllOf.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/Actor.h"
#include "OpenLegendWeather.h"

namespace
{
    // The surface shaders know this size too: OLShelterSide in tools/WeatherSurface.ush.
    constexpr int32 ShelterSide = 2048;
    // Keeps rain and wetness correct just past the edge of the map.
    constexpr double EdgeCentimetres = 400.;
    // Building work changes shapes several times in a row. One picture answers them all.
    constexpr float SettleSeconds = .25f;
    constexpr float SecondLookSeconds = 2.f;
    constexpr float LongestWaitSeconds = 12.f;
}

void UOpenLegendShelterMap::BeginPlay()
{
    Super::BeginPlay();
    Picture = LoadOpenLegendWeatherAsset<UTextureRenderTarget2D>(TEXT("ShelterHeight"));
    if (!Picture) return;
    if (Picture->SizeX != ShelterSide || Picture->SizeY != ShelterSide || Picture->GetFormat() != PF_R32_FLOAT)
        Picture->InitCustomFormat(ShelterSide, ShelterSide, PF_R32_FLOAT, true);
    Camera = NewObject<USceneCaptureComponent2D>(GetOwner(), TEXT("ShelterCamera"));
    Camera->SetupAttachment(GetOwner()->GetRootComponent());
    Camera->TextureTarget = Picture;
    Camera->CaptureSource = SCS_SceneDepth;
    Camera->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
    Camera->bCaptureEveryFrame = false;
    Camera->bCaptureOnMovement = false;
    Camera->ProjectionType = ECameraProjectionMode::Orthographic;
    // The engine would otherwise move the near plane to suit a view target.
    Camera->bAutoCalculateOrthoPlanes = false;
    Camera->bUpdateOrthoPlanes = false;
    Camera->LODDistanceFactor = .1f;
    auto& Flags = Camera->ShowFlags;
    Flags.SetLighting(false);
    Flags.SetDynamicShadows(false);
    Flags.SetGlobalIllumination(false);
    Flags.SetAmbientOcclusion(false);
    Flags.SetSkyLighting(false);
    Flags.SetFog(false);
    Flags.SetVolumetricFog(false);
    Flags.SetAtmosphere(false);
    Flags.SetCloud(false);
    Flags.SetTranslucency(false);
    Flags.SetParticles(false);
    Flags.SetDecals(false);
    Flags.SetPostProcessing(false);
    Flags.SetAntiAliasing(false);
    Flags.SetMotionBlur(false);
    Camera->RegisterComponent();
}

void UOpenLegendShelterMap::Redraw(TArray<TWeakObjectPtr<UPrimitiveComponent>> Shapes, const FBox2D& Land)
{
    Catching = MoveTemp(Shapes);
    if (Catching.IsEmpty() || !Land.bIsValid)
    {
        TakesLeft = 0;
        Area.A = 0.f;
        return;
    }
    // The old picture stays in use for the moment it takes to make the next one. A different
    // land cannot use it.
    if (Land != Ground) Area.A = 0.f;
    Ground = Land;
    TakesLeft = 2;
    Wait = SettleSeconds;
    Patience = LongestWaitSeconds;
}

bool UOpenLegendShelterMap::CanDrawAll() const
{
    return Algo::AllOf(Catching, [](const auto& Shape)
    {
        const auto* Part = Shape.Get();
        return !Part || !Part->IsRegistered() || !Part->IsVisible() || Part->bHiddenInGame
            || (Part->GetSceneProxy() && !Part->IsPSOPrecaching());
    });
}

void UOpenLegendShelterMap::Show(float RealSeconds)
{
    if (!Camera || !TakesLeft) return;
    Wait -= RealSeconds;
    if (Wait > 0.f) return;
    if (TakesLeft == 2 && Patience > 0.f && !CanDrawAll())
    {
        Patience -= SettleSeconds;
        Wait = SettleSeconds;
        return;
    }
    Take();
    --TakesLeft;
    Wait = SecondLookSeconds;
}

void UOpenLegendShelterMap::Take()
{
    double Top = -UE_BIG_NUMBER, Low = UE_BIG_NUMBER;
    for (const auto& Shape : Catching)
        if (const auto* Part = Shape.Get(); Part && Part->IsVisible() && !Part->bHiddenInGame)
        {
            const FBox Box = Part->Bounds.GetBox();
            Top = FMath::Max(Top, Box.Max.Z);
            Low = FMath::Min(Low, Box.Min.Z);
        }
    if (Top < Low) return;
    Top += 100.;
    const double Side = Ground.GetSize().GetMax() + 2. * EdgeCentimetres;
    const FVector2D Middle = Ground.GetCenter();
    Camera->OrthoWidth = float(Side);
    Camera->MaxViewDistanceOverride = float(Top - Low + 100.);
    // Looking down with this roll, right in the picture is +X and down is +Y.
    Camera->SetWorldLocationAndRotation(FVector(Middle, Top), FRotator(-90., -90., 0.));
    // One assignment. ShowOnlyComponent searches the whole list for every tile it adds.
    Camera->ShowOnlyComponents = Catching;
    Camera->CaptureSceneDeferred();
    const FVector2D Corner = Middle - FVector2D(Side * .5);
    Area = FLinearColor(float(Corner.X), float(Corner.Y), float(1. / Side), 1.f);
    Span = FLinearColor(float(Top), -1.f, float(Side / ShelterSide), 0.f);
}
