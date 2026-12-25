#include "OpenLegendPrecipitation.h"

#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "OpenLegendWeather.h"
#include "ProceduralMeshComponent.h"

// Named, because a combined build puts several files into one scope.
namespace OpenLegendFalling
{
    enum ELayer { RainNear, RainWide, SnowNear, SnowWide, Curtains, Splashes, Drips, GroundSnow, LayerCount };

    struct FLayer
    {
        FOpenLegendFall::EKind Kind;
        int32 Quads;
        double Side, Tall; // Centimetres.
        bool bPairs;
    };
    // The near boxes fill the usual frame. The wide ones carry a zoomed-out view and depth.
    constexpr FLayer Layers[LayerCount] = {
        {FOpenLegendFall::Drop, 10000, 2560., 1280., false},
        {FOpenLegendFall::Drop, 8000, 6144., 1536., false},
        {FOpenLegendFall::Flake, 8000, 2560., 1280., false},
        {FOpenLegendFall::Flake, 7000, 6144., 1536., false},
        {FOpenLegendFall::Sheet, 28, 15360., 2560., false},
        {FOpenLegendFall::Splash, 3500, 2560., 512., true},
        {FOpenLegendFall::Drip, 6000, 2560., 512., false},
        {FOpenLegendFall::Drift, 1200, 4096., 512., false},
    };
    constexpr double FallWrap = 32. * 30720.;
    constexpr double ClockWrap = 2000. * UE_DOUBLE_PI;

    double Wrapping(double Value, double Period) { return Value - Period * FMath::FloorToDouble(Value / Period); }
    float EaseIn(float Low, float High, float Value) { return FMath::SmoothStep(Low, High, Value); }
}

void FOpenLegendFall::Write(UMaterialInstanceDynamic& Paint) const
{
    const auto Set = [&Paint](const TCHAR* Name, const FVector& Value, double W)
    {
        Paint.SetVectorParameterValue(Name, FLinearColor(float(Value.X), float(Value.Y), float(Value.Z), float(W)));
    };
    Set(TEXT("Center"), Center, Share);
    Set(TEXT("Box"), Box, double(Kind));
    Set(TEXT("Fallen"), Fallen, Clock);
    Set(TEXT("Speed"), Speed, Exposure);
    Set(TEXT("Size"), FVector(Width, Length, Opacity), LeastPixels);
    Set(TEXT("Breeze"), FVector(Flutter, Eddies, Banding), Mode);
    Paint.SetVectorParameterValue(TEXT("Tint"), Tint);
}

void FOpenLegendFall::AddQuads(UProceduralMeshComponent& Mesh, int32 Section, int32 Count, const FVector& Box, bool bPairs)
{
    const FVector2D Corners[] = {{-1., -1.}, {1., -1.}, {1., 1.}, {-1., 1.}};
    FRandomStream Chance(1 + Section);
    TArray<FVector> Points;
    TArray<int32> Faces;
    TArray<FVector2D> Corner, SeedA, SeedB, SeedC;
    const int32 Parts = bPairs ? 2 : 1;
    Points.Reserve(Count * Parts * 4);
    Faces.Reserve(Count * Parts * 6);
    for (auto* Seeds : {&Corner, &SeedA, &SeedB, &SeedC}) Seeds->Reserve(Count * Parts * 4);
    for (int32 I = 0; I < Count; ++I)
    {
        const FVector Seed(Chance.FRand(), Chance.FRand(), Chance.FRand());
        const double Vary = Chance.FRand();
        for (int32 Part = 0; Part < Parts; ++Part)
        {
            const int32 First = Points.Num();
            for (const FVector2D& At : Corners)
            {
                // The shader moves every corner. This place only gives the mesh its bounds.
                Points.Add((Seed - FVector(.5)) * Box);
                Corner.Add(At);
                SeedA.Emplace(Seed.X, Seed.Y);
                // An even rank lets the shader show any share of the quads.
                SeedB.Emplace(Seed.Z, (I + .5) / Count);
                SeedC.Emplace(Vary, Part);
            }
            Faces.Append({First, First + 1, First + 2, First, First + 2, First + 3});
        }
    }
    Mesh.CreateMeshSection_LinearColor(Section, Points, Faces, {}, Corner, SeedA, SeedB, SeedC, {}, {}, false);
}

UProceduralMeshComponent* FOpenLegendFall::NewMesh(AActor& Owner)
{
    auto* Made = NewObject<UProceduralMeshComponent>(&Owner);
    Made->SetupAttachment(Owner.GetRootComponent());
    Made->SetAbsolute(true, true, true);
    Made->SetCanEverAffectNavigation(false);
    Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Made->SetCastShadow(false);
    Made->SetReceivesDecals(false);
    Made->bUseComplexAsSimpleCollision = false;
    return Made;
}

FOpenLegendWatched::FOpenLegendWatched(const UWorld& World, const FOpenLegendWeatherFrame& Frame)
{
    const FVector Look = Frame.Gaze.Vector();
    // A level gaze may meet nothing for a kilometre. What matters is then the land close by.
    const double Farthest = Look.Z < -.3 ? 12000. : 1200.;
    // Where the gaze meets the level the player stands on. Not a collision trace: one that
    // misses the ground puts all the rain far below the land, where nobody can see it.
    const double Above = Frame.Eye.Z - Frame.Place.Z;
    Distance = Look.Z < 0. && Above > 0. ? FMath::Clamp(Above / -Look.Z, 100., Farthest) : Farthest;
    Ground = Frame.Eye + Look * Distance;
    Ground.Z = Frame.Place.Z;
    HalfHeight = .41 * Distance;
    if (const auto* Player = World.GetFirstPlayerController(); Player && Player->PlayerCameraManager)
    {
        const auto& View = Player->PlayerCameraManager->GetCameraCacheView();
        bFlat = View.ProjectionMode == ECameraProjectionMode::Orthographic;
        // This game's cameras keep their height when the window changes shape.
        HalfHeight = bFlat ? .5 * View.OrthoWidth
            : Distance * FMath::Tan(FMath::DegreesToRadians(.5 * View.FOV)) / FMath::Max(.5f, View.AspectRatio);
    }
}

void UOpenLegendPrecipitation::Build()
{
    using namespace OpenLegendFalling;
    bBuilt = true;
    auto* Paint = LoadOpenLegendWeatherAsset<UMaterialInterface>(TEXT("Falling"));
    if (!Paint) return;
    Mesh = FOpenLegendFall::NewMesh(*GetOwner());
    for (int32 I = 0; I < LayerCount; ++I)
    {
        const auto& Layer = Layers[I];
        FOpenLegendFall::AddQuads(*Mesh, I, Layer.Quads, FVector(Layer.Side, Layer.Side, Layer.Tall), Layer.bPairs);
        Paints.Add(UMaterialInstanceDynamic::Create(Paint, this));
        Mesh->SetMaterial(I, Paints.Last());
        Mesh->SetMeshSectionVisible(I, false);
    }
    Mesh->RegisterComponent();
}

void UOpenLegendPrecipitation::ShowLayer(int32 Layer, FOpenLegendFall Fall)
{
    const bool bShown = Fall.Share > .002f && Fall.Opacity > .004f;
    if (Mesh->IsMeshSectionVisible(Layer) != bShown) Mesh->SetMeshSectionVisible(Layer, bShown);
    if (!bShown) return;
    const auto& Known = OpenLegendFalling::Layers[Layer];
    Fall.Kind = Known.Kind;
    Fall.Box = FVector(Known.Side, Known.Side, Known.Tall);
    Fall.Clock = Rhythm;
    Fall.Write(*Paints[Layer]);
}

void UOpenLegendPrecipitation::Show(const FOpenLegendWeatherFrame& Frame, float Flash)
{
    using namespace OpenLegendFalling;
    if (!bBuilt) Build();
    if (!Mesh) return;

    const auto& Air = Frame.Air;
    const float Cover = FMath::Min(1.f, Air.SnowCentimetres / 3.f);
    // Roofs go on dripping after rain, and drip while snow melts. Below freezing they do not.
    const float Dripping = FMath::Max(Air.Rain, .4f * EaseIn(.45f, .95f, Air.GroundWet)) * EaseIn(-.5f, 1.5f, Air.Celsius);
    // Only a strong wind over dry, cold snow lifts it off the ground.
    const float Lifted = Frame.bCalm ? 0.f
        : EaseIn(.35f, .9f, Cover) * EaseIn(5.f, 10.f, Air.WindMetres) * (1.f - EaseIn(-1.f, 1.f, Air.Celsius));
    const bool bAny = Air.Rain > .002f || Air.Snow > .002f || Dripping > .01f || Lifted > .01f;
    if (!bAny)
    {
        // Hidden sections cost nothing. The mesh itself stays ready, so the first drops of a
        // shower do not wait for it to be uploaded again.
        for (int32 I = 0; I < LayerCount; ++I)
            if (Mesh->IsMeshSectionVisible(I)) Mesh->SetMeshSectionVisible(I, false);
        return;
    }

    // Reduced motion keeps the information and calms the picture: fewer, slower, no swirl.
    const double Pace = Frame.bCalm ? .55 : 1.;
    const float Swirl = Frame.bCalm ? 0.f : 1.f;
    const float Gusts = Air.Gust * Swirl;
    const double Blown = 100. * Air.WindMetres * (1. + .5 * Gusts * Frame.Gusting) * Pace;
    const float Sleet = FMath::Min(Air.Rain, Air.Snow) / FMath::Max3(Air.Rain, Air.Snow, .01f);
    const FVector RainSpeed(Frame.WindToward * (.6 * Blown), -FMath::Lerp(620., 900., double(Air.Rain)) * Pace);
    // Half-melted flakes are small, grey and quick.
    const FVector SnowSpeed(Frame.WindToward * (.9 * Blown),
        -FMath::Lerp(105., 150., double(Air.Snow)) * (1. + 1.7 * Sleet) * Pace);
    const auto Advance = [&Frame](FVector& Fallen, const FVector& Speed)
    {
        Fallen += Speed * double(Frame.Seconds);
        Fallen = FVector(Wrapping(Fallen.X, FallWrap), Wrapping(Fallen.Y, FallWrap), Wrapping(Fallen.Z, FallWrap));
    };
    Advance(RainFallen, RainSpeed);
    Advance(SnowFallen, SnowSpeed);
    Rhythm = Wrapping(Rhythm + Frame.Seconds, ClockWrap);

    const FOpenLegendWatched Watched(*GetWorld(), Frame);
    // Quads are placed by the shader. The mesh itself only has to stay near enough to be drawn.
    if (FVector::DistSquared(Mesh->GetComponentLocation(), Watched.Ground) > FMath::Square(300.))
        Mesh->SetWorldLocation(Watched.Ground);

    const FVector Look = Frame.Gaze.Vector();
    // The middle of a box on the line of sight, from the ground up. Seen from high above, a box
    // centred on the ground itself would leave the lower part of the picture empty.
    const auto Around = [&](double Side, double Tall)
    {
        const double Middle = Watched.Ground.Z + .5 * Tall - 100.;
        const double Crossing = Look.Z < -.2 ? (Middle - Frame.Eye.Z) / Look.Z : 0.;
        const FVector At = Frame.Eye + Look * FMath::Clamp(Crossing, FMath::Min(Watched.Distance, .3 * Side), Watched.Distance);
        return FVector(At.X, At.Y, Middle);
    };

    constexpr float DetailShares[] = {.35f, .55f, .8f, 1.f, 1.f};
    const int32 Quality = FMath::Clamp(Frame.Quality, 0, 4);
    const float Detail = DetailShares[Quality] * (Frame.bCalm ? .5f : 1.f);
    const float Firmer = FMath::Pow(Detail, -.3f);
    // Zoomed far out, the near box would show as a dense patch in the middle.
    const float Close = 1.f - EaseIn(800.f, 1500.f, float(Watched.HalfHeight));
    const float Banding = .45f * Gusts;
    // Lightning catches every drop in the air, or the brighter land would hide them.
    const float Caught = .8f * Flash;
    const float NightGlow = .008f + .022f * (1.f - Frame.Daylight) + .3f * Caught;
    // Drops and flakes pass on light from the whole sky, which their one light reading misses.
    // Without it they are drawn darker than the ground, snow looks like ash and a night downpour looks dry.
    const float RainGlow = FMath::Lerp(.09f, .55f, Frame.Daylight) + Caught;
    const float SnowGlow = FMath::Lerp(.18f, .75f, Frame.Daylight) + Caught;
    // Moonlit land is blue. Plain grey drops and flakes look tan against it.
    const FLinearColor Sky = FMath::Lerp(FLinearColor(.60f, .80f, 1.15f), FLinearColor::White, Frame.Daylight);

    {
        FOpenLegendFall Rain;
        Rain.Center = Around(Layers[RainNear].Side, Layers[RainNear].Tall);
        Rain.Share = FMath::Pow(Air.Rain, .8f) * Detail * FMath::Lerp(.35f, 1.f, Close);
        Rain.Fallen = RainFallen;
        Rain.Speed = RainSpeed;
        Rain.Exposure = .034f;
        Rain.Width = FMath::Lerp(.95f, 1.35f, Air.Rain);
        Rain.Length = FMath::Lerp(9.f, 16.f, Air.Rain);
        Rain.Opacity = FMath::Lerp(.30f, .44f, Air.Rain) * Firmer;
        Rain.Banding = Banding;
        Rain.Tint = FLinearColor(.70f, .76f, .82f) * Sky;
        Rain.Tint.A = RainGlow;
        ShowLayer(RainNear, Rain);
        Rain.Center = Around(Layers[RainWide].Side, Layers[RainWide].Tall);
        Rain.Share = FMath::Pow(Air.Rain, .8f) * Detail;
        Rain.Width *= 1.5f;
        Rain.Length *= 1.8f;
        Rain.Opacity *= .85f;
        ShowLayer(RainWide, Rain);
    }
    {
        FOpenLegendFall Snow;
        Snow.Center = Around(Layers[SnowNear].Side, Layers[SnowNear].Tall);
        Snow.Share = FMath::Pow(Air.Snow, .75f) * Detail * FMath::Lerp(.35f, 1.f, Close);
        Snow.Fallen = SnowFallen;
        Snow.Speed = SnowSpeed;
        // Still air grows big loose flakes. Wind breaks them up and draws them out. From the usual
        // camera, white on white, only length and sweeping bands tell a blizzard from calm snowfall.
        const float Driven = FMath::Min(1.f, Air.WindMetres / 11.f);
        Snow.Exposure = FMath::Lerp(.018f, .040f, Driven * Driven);
        Snow.Width = FMath::Lerp(3.2f, 2.7f, Driven) * FMath::Lerp(1.f, .62f, Sleet);
        Snow.Opacity = FMath::Min(1.f, FMath::Lerp(.84f, .58f, Sleet) * Firmer);
        Snow.Flutter = 9.f * Swirl * (1.f - .7f * Sleet);
        Snow.Eddies = Swirl * (1.f - .8f * Sleet) * (12.f + 4.5f * FMath::Min(Air.WindMetres, 14.f) * (.35f + .65f * Air.Gust));
        Snow.Banding = FMath::Lerp(Banding, .85f * Swirl, Driven * Driven);
        Snow.Tint = FMath::Lerp(FLinearColor(.92f, .95f, 1.f), FLinearColor(.72f, .78f, .84f), Sleet) * Sky;
        Snow.Tint.A = SnowGlow;
        ShowLayer(SnowNear, Snow);
        Snow.Center = Around(Layers[SnowWide].Side, Layers[SnowWide].Tall);
        Snow.Share = FMath::Pow(Air.Snow, .75f) * Detail;
        Snow.Width *= 1.45f;
        Snow.Eddies *= 1.4f;
        ShowLayer(SnowWide, Snow);
    }
    {
        // Seen from above a curtain is a floating sheet, so only a lowered camera shows them.
        const bool bSnowy = Air.Snow > Air.Rain;
        const float Heavy = FMath::Pow(FMath::Max(Air.Rain, .9f * Air.Snow), 1.3f);
        FOpenLegendFall Veil;
        Veil.Center = FVector(FVector2D(Frame.Eye) + FVector2D(Look).GetSafeNormal() * 4600., Watched.Ground.Z);
        Veil.Share = Quality < 2 || Frame.bCalm ? 0.f : FMath::Min(1.f, 20.f * Heavy) * (.35f + .65f * Heavy);
        Veil.Fallen = bSnowy ? SnowFallen : RainFallen;
        Veil.Speed = bSnowy ? SnowSpeed : RainSpeed;
        // A curtain hangs from the cloud. Even a blizzard only slants it.
        Veil.Speed.Z = FMath::Min(Veil.Speed.Z, -1.1 * Veil.Speed.Size2D());
        Veil.Width = 900.f;
        Veil.Length = 2600.f;
        Veil.Opacity = .15f * Heavy * EaseIn(-.42f, -.16f, float(Look.Z));
        Veil.Banding = Banding;
        Veil.Tint = bSnowy ? FLinearColor(.84f, .87f, .92f, 0.f) : FLinearColor(.60f, .66f, .72f, 0.f);
        ShowLayer(Curtains, Veil);
    }
    {
        FOpenLegendFall Splash;
        Splash.Center = Watched.Ground;
        // Drops sink into a snow blanket without a splash.
        Splash.Share = Quality == 0 ? 0.f
            : FMath::Pow(Air.Rain, .8f) * Detail * (1.f - Cover) * FMath::Lerp(.15f, 1.f, Close);
        Splash.Width = FMath::Lerp(8.f, 15.f, Air.Rain);
        Splash.Length = FMath::Lerp(8.f, 16.f, Air.Rain);
        Splash.Opacity = FMath::Lerp(.26f, .42f, Air.Rain) * Firmer;
        Splash.Banding = Banding;
        Splash.Mode = .25f + .75f * Air.GroundWet;
        Splash.Tint = FLinearColor(.74f, .80f, .86f, NightGlow);
        ShowLayer(Splashes, Splash);

        FOpenLegendFall Drip;
        Drip.Center = Watched.Ground;
        Drip.Share = Quality == 0 ? 0.f : FMath::Pow(Dripping, .7f) * Detail * FMath::Lerp(.15f, 1.f, Close);
        Drip.Exposure = .024f;
        Drip.Width = 1.1f;
        Drip.Length = 3.f;
        Drip.Opacity = .5f;
        Drip.Tint = Splash.Tint;
        ShowLayer(Drips, Drip);
    }
    {
        FOpenLegendFall Drift;
        Drift.Center = Watched.Ground;
        Drift.Share = Quality < 2 ? 0.f : Lifted * Detail;
        Drift.Fallen = SnowFallen;
        Drift.Width = 70.f;
        Drift.Length = 290.f;
        Drift.Opacity = .34f * Lifted;
        Drift.Banding = .8f * Gusts;
        Drift.Tint = FLinearColor(.86f, .90f, .96f, 0.f);
        ShowLayer(GroundSnow, Drift);
    }
}
