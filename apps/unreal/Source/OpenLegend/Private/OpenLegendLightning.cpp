#include "OpenLegendLightning.h"

#include "Components/DecalComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "OpenLegendPrecipitation.h"
#include "OpenLegendWeather.h"
#include "ProceduralMeshComponent.h"

// Named, because a combined build puts several files into one scope.
namespace OpenLegendBolts
{
    constexpr double SoundMetresPerSecond = 343.;
    // A bolt stands for a third of a second. Its light on the land fades a little later.
    constexpr float BoltSeconds = .36f;
    constexpr float FullSeconds = .7f;
    constexpr float SoftSeconds = 1.6f;
    constexpr float SoftPeak = .12f;
    constexpr double LimitSeconds = 1.05;
    constexpr int32 LimitStarts = 2;
    // Further ahead than this between two frames and the clock has jumped, not run.
    constexpr double LongestStep = 1.5;
    // Set back further than this, an earlier moment was loaded. A server that runs behind
    // sets the clock back by a few seconds, and its last strike must not play again.
    constexpr double EarlierMoment = 20.;
    constexpr float SparkSeconds = 2.2f;
    // Smoke for a game hour and a half, which is ninety real seconds.
    constexpr double SmokeGameSeconds = 5400.;
    constexpr int32 MostScars = 12;
    enum EEmber { Crackle, Burst, Smoke };

    float EaseIn(float Low, float High, float Value) { return FMath::SmoothStep(Low, High, Value); }

    // Just off the side the camera sees, so the trunk neither shades nor hides what is put there.
    FVector Beside(const FOpenLegendWeatherFrame& Frame, const FVector& Foot, double Up)
    {
        return Foot + (-Frame.Gaze.Vector()).GetSafeNormal2D() * 75. + FVector(0., 0., Up);
    }

    // Light on the land over one flash: one rise, one fall.
    float Curve(float Age, bool bSoft)
    {
        if (bSoft) return SoftPeak * EaseIn(0.f, .4f, Age) * (1.f - EaseIn(.45f, SoftSeconds, Age));
        return EaseIn(0.f, .05f, Age) * FMath::Exp(-7.5f * FMath::Max(0.f, Age - .05f)) * (1.f - EaseIn(.45f, FullSeconds, Age));
    }

    struct FShape
    {
        FRandomStream Chance;
        const FOpenLegendWeatherFrame& Frame;
        const FOpenLegendWatched& Watched;
        double Finest;   // Length of the smallest kink.
        double HalfWide; // Of the whole soft strip. The bright core is about a seventh of it.
        TArray<FVector> Points;
        TArray<int32> Faces;
        TArray<FVector2D> Across;
        TArray<FLinearColor> Paint;

        // A camera-facing strip. It narrows and fades towards the tip of a branch.
        void Strip(const TArray<FVector>& Path, double Wide, float Bright, bool bFades)
        {
            const FVector Gaze = Frame.Gaze.Vector();
            for (int32 I = 0; I < Path.Num(); ++I)
            {
                const FVector Along = Path[FMath::Min(I + 1, Path.Num() - 1)] - Path[FMath::Max(I - 1, 0)];
                const FVector ToPoint = Watched.bFlat ? Gaze : Path[I] - Frame.Eye;
                const FVector Sideways = FVector::CrossProduct(Along, ToPoint).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
                const double Left = bFades ? 1. - double(I) / (Path.Num() - 1) : 1.;
                const double Half = Wide * (.45 + .55 * Left);
                const FLinearColor Shade(1.f, 1.f, 1.f, Bright * float(Left));
                Points.Add(Path[I] - Sideways * Half);
                Points.Add(Path[I] + Sideways * Half);
                Across.Emplace(-1., 0.);
                Across.Emplace(1., 0.);
                Paint.Add(Shade);
                Paint.Add(Shade);
                if (!I) continue;
                const int32 Here = Points.Num() - 2;
                Faces.Append({Here - 2, Here - 1, Here, Here, Here - 1, Here + 1});
            }
        }

        // Splits a line again and again and pushes each middle sideways, then grows branches.
        void Fork(const FVector& From, const FVector& To, double Rough, double Wide, float Bright, int32 Branches, bool bFades)
        {
            const FVector Whole = To - From;
            const double Length = Whole.Size();
            if (Length < Finest) return;
            const FVector Along = Whole / Length;
            TArray<FVector> Path{From, To};
            double Sway = Rough * Length;
            for (double Part = Length; Part > Finest && Path.Num() < 600; Part *= .5, Sway *= .66)
            {
                TArray<FVector> Finer;
                Finer.Reserve(Path.Num() * 2);
                for (int32 I = 0; I + 1 < Path.Num(); ++I)
                {
                    Finer.Add(Path[I]);
                    Finer.Add((Path[I] + Path[I + 1]) * .5
                        + FVector::VectorPlaneProject(Chance.GetUnitVector(), Along) * Sway);
                }
                Finer.Add(Path.Last());
                Path = MoveTemp(Finer);
            }
            Strip(Path, Wide, Bright, bFades);
            for (int32 I = 0; I < Branches; ++I)
            {
                const double At = Chance.FRandRange(.08f, .78f);
                const FVector Root = Path[FMath::Clamp(int32(At * Path.Num()), 0, Path.Num() - 1)];
                const FVector Out = FVector::VectorPlaneProject(Chance.GetUnitVector(), Along).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
                const FVector Way = (Along + Out * Chance.FRandRange(.45f, 1.05f)).GetSafeNormal();
                const double Reach = Length * Chance.FRandRange(.12f, .34f) * (1. - .5 * At);
                Fork(Root, Root + Way * Reach, Rough * 1.15, Wide * .55, Bright * float(Chance.FRandRange(.5f, .85f)), Branches / 4, true);
            }
        }
    };
}

void UOpenLegendLightning::Build()
{
    using namespace OpenLegendBolts;
    bBuilt = true;
    auto& Owner = *GetOwner();
    if (auto* Paint = LoadOpenLegendWeatherAsset<UMaterialInterface>(TEXT("Bolt")))
    {
        Bolts = FOpenLegendFall::NewMesh(Owner);
        for (int32 I = 0; I < MostBolts; ++I)
        {
            BoltPaints.Add(UMaterialInstanceDynamic::Create(Paint, this));
            Bolts->SetMaterial(I, BoltPaints.Last());
        }
        Bolts->RegisterComponent();
    }
    if (auto* Paint = LoadOpenLegendWeatherAsset<UMaterialInterface>(TEXT("Falling")))
    {
        Embers = FOpenLegendFall::NewMesh(Owner);
        const int32 Counts[] = {110, 150};
        for (int32 I = 0; I < Smoke + MostSmoke; ++I)
        {
            // Generous bounds: the shader moves these to whichever tree was struck.
            FOpenLegendFall::AddQuads(*Embers, I, I < Smoke ? Counts[I] : 26, FVector(16000., 16000., 4000.));
            EmberPaints.Add(UMaterialInstanceDynamic::Create(Paint, this));
            Embers->SetMaterial(I, EmberPaints.Last());
            Embers->SetMeshSectionVisible(I, false);
        }
        Embers->RegisterComponent();
    }
    TreeLight = NewObject<UPointLightComponent>(&Owner);
    TreeLight->SetMobility(EComponentMobility::Movable);
    TreeLight->SetupAttachment(Owner.GetRootComponent());
    TreeLight->SetAbsolute(true, true, true);
    TreeLight->SetUseInverseSquaredFalloff(false);
    TreeLight->SetIntensityUnits(ELightUnits::Unitless);
    TreeLight->SetLightFalloffExponent(3.f);
    TreeLight->SetSourceRadius(12.f);
    TreeLight->SetCastShadows(true);
    TreeLight->SetVisibility(false);
    TreeLight->RegisterComponent();
}

void UOpenLegendLightning::Clear()
{
    for (int32 I = 0; I < MostBolts; ++I)
    {
        Shown[I] = FBolt();
        if (Bolts) Bolts->ClearMeshSection(I);
    }
    Passed.Reset();
    SinceStruck = 1000.f;
    bStarted = false;
}

void UOpenLegendLightning::Notice(const FOpenLegendWeatherFrame& Frame, const TArray<FOpenLegendFlash>& Flashes)
{
    using namespace OpenLegendBolts;
    const double Now = Frame.GameSeconds, Before = Clock;
    // Real seconds the displayed clock moved.
    const double Step = Frame.GameRate > 0. ? (Now - Before) / Frame.GameRate : 0.;
    const bool bEarlier = Step < -EarlierMoment;
    const bool bRunning = bStarted && Frame.GameRate > 0. && !bEarlier && Step < LongestStep;
    Clock = Now;
    bStarted = true;
    if (bEarlier) // Its storm is still to come.
        for (auto It = Passed.CreateIterator(); It; ++It)
            if (It.Value() > Now) It.RemoveCurrent();
    for (auto It = Passed.CreateIterator(); It; ++It)
        if (It.Value() < Now - 7200.) It.RemoveCurrent();
    for (const auto& Flash : Flashes)
    {
        if (Flash.At > Now || Passed.Contains(Flash.Id)) continue;
        Passed.Add(Flash.Id, Flash.At);
        // News of a flash may arrive a moment after it. Older than that, it is over.
        if (bRunning && Flash.At > FMath::Min(Now, Before) - LongestStep * Frame.GameRate) Start(Frame, Flash);
    }
}

void UOpenLegendLightning::Start(const FOpenLegendWeatherFrame& Frame, const FOpenLegendFlash& Flash)
{
    using namespace OpenLegendBolts;
    const FOpenLegendWatched Watched(*GetWorld(), Frame);
    FOpenLegendThunder Thunder;
    Thunder.Power = Flash.Power;
    Thunder.bStrike = Flash.bStrike;
    Thunder.Metres = Flash.Metres;
    Thunder.BearingDegrees = Flash.BearingDegrees;
    if (Flash.bStrike)
    {
        const FVector Away = Flash.Foot - Watched.Ground;
        Thunder.Metres = float(Away.Size() / 100.);
        // North is the scene's -X and east its -Y.
        Thunder.BearingDegrees = float(FMath::RadiansToDegrees(FMath::Atan2(-Away.Y, -Away.X)));
    }
    Thunder.DelaySeconds = Thunder.Metres / SoundMetresPerSecond;
    if (OnThunder) OnThunder(Thunder);

    const double Real = FPlatformTime::Seconds();
    Starts.RemoveAll([Real](double At) { return Real - At > LimitSeconds; });
    const bool bLights = Starts.Num() < LimitStarts;
    if (bLights) Starts.Add(Real);
    const float Light = !bLights ? 0.f
        : Flash.Power * (Flash.bStrike ? 1.f : FMath::Lerp(1.f, .42f, FMath::Clamp((Flash.Metres - 300.f) / 3200.f, 0.f, 1.f)));
    if (Flash.bStrike)
    {
        StruckFoot = Flash.Foot;
        StruckHeight = 100.f * Flash.HeightMetres;
        SinceStruck = 0.f;
    }

    int32 Slot = 0;
    for (int32 I = 0; I < MostBolts; ++I)
    {
        if (!Shown[I].bBusy) { Slot = I; break; }
        if (Shown[I].Age > Shown[Slot].Age) Slot = I;
    }
    auto& Bolt = Shown[Slot];
    Bolt = FBolt();
    Bolt.bBusy = true;
    Bolt.bStrike = Flash.bStrike;
    Bolt.Power = Flash.Power;
    Bolt.Light = Light;
    // Alight in its first picture, so that sparks and scar never come before it.
    Bolt.Age = 1.f / 60.f;
    if (!Bolts) return;
    Bolts->ClearMeshSection(Slot);

    FShape Shape{FRandomStream(int32(GetTypeHash(Flash.Id))), Frame, Watched};
    if (Flash.bStrike)
    {
        const FVector Top = Flash.Foot + FVector(0., 0., .96 * StruckHeight);
        const double Pixel = Watched.Pixel(FMath::Max(300., FVector::Dist(Frame.Eye, Top)));
        Shape.Finest = FMath::Max(28., 5. * Pixel);
        Shape.HalfWide = FMath::Max(26., 9. * Pixel);
        // From above the picture's edge down to the crown, then along the trunk to the ground.
        const double Turn = Shape.Chance.FRandRange(0.f, UE_TWO_PI);
        const FVector Lean(FMath::Cos(Turn), FMath::Sin(Turn), 0.);
        const FVector Cloud = Top + Lean * 3000. + FVector(0., 0., 14000.);
        // The high camera sees only the last metres, so those carry branches of their own.
        const FVector Near = Top + Lean * 280. + FVector(0., 0., 1500.);
        Shape.Fork(Cloud, Near, .12, Shape.HalfWide, 1.f, 9, false);
        Shape.Fork(Near, Top, .14, Shape.HalfWide, 1.f, 8, false);
        Shape.Fork(Top, Flash.Foot, .05, Shape.HalfWide * .7, .8f, 0, false);
        Bolt.Bright = 1.f;
    }
    else
    {
        // A third of distant flashes stay inside the cloud. A high camera sees no horizon.
        const bool bHidden = Shape.Chance.FRand() < .35f;
        if (bHidden || Frame.Gaze.Vector().Z < (Watched.bFlat ? -.3 : -.7)) return;
        const double Bearing = FMath::DegreesToRadians(double(Flash.BearingDegrees)), Away = 100. * Flash.Metres;
        const FVector Below = Watched.Ground + FVector(-FMath::Cos(Bearing), -FMath::Sin(Bearing), 0.) * Away;
        const double Pixel = Watched.Pixel(Away);
        Shape.Finest = 5. * Pixel;
        Shape.HalfWide = 7. * Pixel;
        const FVector Cloud = Below + FVector(Shape.Chance.FRandRange(-26000.f, 26000.f),
            Shape.Chance.FRandRange(-26000.f, 26000.f), Shape.Chance.FRandRange(75000.f, 110000.f));
        Shape.Fork(Cloud, Below, .11, Shape.HalfWide, 1.f, 9, false);
        // Rain and mist between here and there swallow it.
        Bolt.Bright = .8f * FMath::Lerp(.15f, 1.f, Frame.Air.Sight) * FMath::Lerp(1.f, .55f, FMath::Min(1.f, Flash.Metres / 4000.f));
    }
    BoltPaints[Slot]->SetScalarParameterValue(TEXT("Strength"), 0.f);
    Bolts->CreateMeshSection_LinearColor(Slot, Shape.Points, Shape.Faces, {}, Shape.Across, {}, {}, {}, Shape.Paint, {}, false);
}

void UOpenLegendLightning::ShowBolts(const FOpenLegendWeatherFrame& Frame, float Real)
{
    using namespace OpenLegendBolts;
    Shine = StrikeLight = 0.f;
    for (int32 I = 0; I < MostBolts; ++I)
    {
        auto& Bolt = Shown[I];
        if (!Bolt.bBusy) continue;
        const float Light = Bolt.Light * Curve(Bolt.Age, Frame.bSoftFlashes);
        // The brightest wins. Adding them up would pass full brightness.
        Shine = FMath::Max(Shine, Light);
        if (Bolt.bStrike) StrikeLight = FMath::Max(StrikeLight, Light);
        if (Bolt.Bright > 0.f)
            BoltPaints[I]->SetScalarParameterValue(TEXT("Strength"), (Frame.bSoftFlashes ? 3.f : 13.f) * Bolt.Power * Bolt.Bright
                * EaseIn(0.f, .035f, Bolt.Age) * (1.f - EaseIn(.14f, BoltSeconds, Bolt.Age)));
        Bolt.Age += Real;
        if (Bolt.Bright > 0.f && Bolt.Age > BoltSeconds + .05f)
        {
            Bolt.Bright = 0.f;
            Bolts->ClearMeshSection(I);
        }
        if (Bolt.Age > SoftSeconds) Bolt.bBusy = false;
    }
}

void UOpenLegendLightning::ShowEmbers(int32 Section, const FOpenLegendFall* Fall)
{
    if (!Embers) return;
    const bool bShown = Fall && Fall->Share > 0.f;
    if (Embers->IsMeshSectionVisible(Section) != bShown) Embers->SetMeshSectionVisible(Section, bShown);
    if (!bShown) return;
    if (FVector::DistSquared(Embers->GetComponentLocation(), Fall->Center) > FMath::Square(3000.))
        Embers->SetWorldLocation(Fall->Center);
    Fall->Write(*EmberPaints[Section]);
}

void UOpenLegendLightning::ShowTree(const FOpenLegendWeatherFrame& Frame, const TArray<FOpenLegendFlash>& Flashes)
{
    using namespace OpenLegendBolts;
    SinceStruck += Frame.Seconds;
    const FOpenLegendFlash* Next = nullptr;
    for (const auto& Flash : Flashes)
        if (Flash.bStrike && Flash.WarnsAt <= Frame.GameSeconds && Flash.At > Frame.GameSeconds
            && !Passed.Contains(Flash.Id) && (!Next || Flash.At < Next->At)) Next = &Flash;

    float Brightness = 0.f, Radius = 0.f;
    FVector Lamp = FVector::ZeroVector;
    if (Next)
    {
        const float Share = float(FMath::Clamp((Frame.GameSeconds - Next->WarnsAt) / FMath::Max(1., Next->At - Next->WarnsAt), 0., 1.));
        const float Height = 100.f * Next->HeightMetres;
        FOpenLegendFall Fall;
        Fall.Kind = FOpenLegendFall::Spark;
        Fall.Center = Next->Foot;
        Fall.Share = FMath::Lerp(.2f, 1.f, Share * Share) * (Frame.bCalm ? .5f : 1.f);
        Fall.Box = FVector(24., 24., Height * FMath::Lerp(.12f, .95f, Share));
        Fall.Clock = FMath::Fmod(Frame.Motion, 6000.);
        Fall.Width = 1.3f;
        Fall.Length = 17.f;
        Fall.Opacity = .45f + .5f * Share;
        Fall.Tint = FLinearColor(.58f, .70f, 1.f, 9.f);
        ShowEmbers(Crackle, &Fall);
        // It breathes slowly. A flicker would be a flash of its own.
        const float Breath = .85f + .15f * float(FMath::Sin(Frame.Motion * 5.));
        Brightness = (.4f + 3.6f * Share * Share) * Breath;
        Radius = 460.f;
        Lamp = Beside(Frame, Next->Foot, FMath::Min(320.f, Height * (.12f + .4f * Share)));
    }
    else ShowEmbers(Crackle, nullptr);

    if (SinceStruck < SparkSeconds)
    {
        FOpenLegendFall Fall;
        Fall.Kind = FOpenLegendFall::Spark;
        Fall.Center = StruckFoot;
        Fall.Share = Frame.bCalm ? .4f : 1.f;
        Fall.Box = FVector(16., 16., .9 * StruckHeight);
        Fall.Clock = SinceStruck;
        Fall.Exposure = .022f;
        Fall.Width = 1.7f;
        Fall.Length = 5.f;
        Fall.Mode = 1.f;
        Fall.Tint = FLinearColor(1.f, .50f, .16f, 12.f);
        ShowEmbers(Burst, &Fall);
    }
    else ShowEmbers(Burst, nullptr);

    if (StrikeLight > .001f)
    {
        Brightness = 10.f * StrikeLight;
        Radius = 2400.f;
        Lamp = Beside(Frame, StruckFoot, FMath::Min(260.f, .4f * StruckHeight));
    }
    const bool bLit = Brightness > .001f;
    if (TreeLight->IsVisible() != bLit) TreeLight->SetVisibility(bLit);
    if (!bLit) return;
    TreeLight->SetWorldLocation(Lamp);
    TreeLight->SetAttenuationRadius(Radius);
    TreeLight->SetLightColor(FLinearColor(.66f, .76f, 1.f));
    TreeLight->SetIntensity(Brightness);
}

UDecalComponent* UOpenLegendLightning::NewScar(const FVector& Place, const FRotator& Into, const FVector& HalfSize, bool bBark)
{
    auto* Paint = LoadOpenLegendWeatherAsset<UMaterialInterface>(TEXT("Scorch"));
    if (!Paint) return nullptr;
    auto* Scar = NewObject<UDecalComponent>(GetOwner());
    Scar->SetupAttachment(GetOwner()->GetRootComponent());
    Scar->SetAbsolute(true, true, true);
    Scar->DecalSize = HalfSize;
    Scar->SetFadeScreenSize(.0005f);
    auto* Mark = UMaterialInstanceDynamic::Create(Paint, Scar);
    Mark->SetScalarParameterValue(TEXT("Bark"), bBark ? 1.f : 0.f);
    Scar->SetDecalMaterial(Mark);
    Scar->SetWorldLocationAndRotation(Place, Into);
    Scar->RegisterComponent();
    return Scar;
}

void UOpenLegendLightning::ShowScars(const FOpenLegendWeatherFrame& Frame, const TArray<FOpenLegendScorch>& Scorches)
{
    using namespace OpenLegendBolts;
    // Newest first. The oldest burns go when a long storm leaves too many.
    TArray<const FOpenLegendScorch*, TInlineAllocator<16>> Burnt;
    for (const auto& Scorch : Scorches)
        if (Scorch.At <= Frame.GameSeconds) Burnt.Add(&Scorch);
    Burnt.Sort([](const FOpenLegendScorch& A, const FOpenLegendScorch& B) { return A.At > B.At; });
    if (Burnt.Num() > MostScars) Burnt.SetNum(MostScars);

    for (auto It = Scars.CreateIterator(); It; ++It)
    {
        if (Burnt.ContainsByPredicate([&It](const FOpenLegendScorch* Scorch) { return Scorch->Id == It.Key(); })) continue;
        for (const auto& Part : {It.Value().Ground, It.Value().Trunk})
            if (Part.IsValid()) Part->DestroyComponent();
        It.RemoveCurrent();
    }
    for (const auto* Scorch : Burnt)
    {
        auto* Scar = Scars.Find(Scorch->Id);
        if (!Scar)
        {
            FRandomStream Chance(int32(GetTypeHash(Scorch->Id)));
            // Wide enough to pass the roots, which cover more than half a metre.
            const double Size = Chance.FRandRange(130.f, 175.f);
            // A decal faces along its own X axis.
            FVector Out = (-Frame.Gaze.Vector()).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
            Out = Out.RotateAngleAxis(Chance.FRandRange(-50.f, 50.f), FVector::UpVector);
            Scar = &Scars.Add(Scorch->Id);
            Scar->Ground = NewScar(Scorch->Foot, FRotator(-90., Chance.FRandRange(0.f, 360.f), 0.), FVector(55., Size, Size * .86), false);
            // Down the near half of the trunk. Black on dark wet bark cannot be seen, bare wood can.
            Scar->Trunk = NewScar(Scorch->Foot + Out * 38. + FVector(0., 0., 190.), (-Out).Rotation(), FVector(44., 21., 200.), true);
        }
        const float Strength = EaseIn(0.f, 36.f, float(Frame.GameSeconds - Scorch->At))
            * EaseIn(0.f, .5f, float((Scorch->Until - Frame.GameSeconds) / FMath::Max(1., Scorch->Until - Scorch->At)));
        for (const auto& Part : {Scar->Ground, Scar->Trunk})
            if (auto* Paint = Part.IsValid() ? Cast<UMaterialInstanceDynamic>(Part->GetDecalMaterial()) : nullptr)
                Paint->SetScalarParameterValue(TEXT("Strength"), Strength);
    }
    for (int32 I = 0; I < MostSmoke; ++I)
    {
        const double Age = Burnt.IsValidIndex(I) ? Frame.GameSeconds - Burnt[I]->At : SmokeGameSeconds;
        if (Age >= SmokeGameSeconds)
        {
            ShowEmbers(Smoke + I, nullptr);
            continue;
        }
        FOpenLegendFall Fall;
        Fall.Kind = FOpenLegendFall::Smoke;
        Fall.Center = Beside(Frame, Burnt[I]->Foot, 0.);
        Fall.Share = 1.f;
        // From the trunk to well over the crown. The usual camera cannot see the foot of a tree.
        Fall.Box = FVector(40., 40., 420.);
        Fall.Clock = FMath::Fmod(Frame.Motion, 6000.);
        Fall.Speed = FVector(Frame.WindToward * (40. + 70. * FMath::Min(Frame.Air.WindMetres, 12.f)),
            950. / (1. + .10 * Frame.Air.WindMetres));
        Fall.Width = 330.f;
        Fall.Opacity = .42f * EaseIn(0.f, 60.f, float(Age)) * (1.f - EaseIn(1500.f, float(SmokeGameSeconds), float(Age)))
            * (1.f - .4f * Frame.Air.Rain);
        // Mostly steam, so it is paler than the wood behind it.
        Fall.Tint = FLinearColor(.70f, .69f, .67f, 0.f);
        ShowEmbers(Smoke + I, &Fall);
    }
}

void UOpenLegendLightning::Show(const FOpenLegendWeatherFrame& Frame, const TArray<FOpenLegendFlash>& Flashes,
    const TArray<FOpenLegendScorch>& Scorches)
{
    if (!bBuilt) Build();
    // The player left the world. The next one has its own storm and its own clock.
    if (Frame.GameSeconds <= 0. && Flashes.IsEmpty() && bStarted) Clear();
    const double RealNow = FPlatformTime::Seconds();
    const float Real = float(FMath::Clamp(RealNow - RealAt, 0., .1));
    RealAt = RealNow;
    Notice(Frame, Flashes);
    ShowBolts(Frame, Real);
    ShowTree(Frame, Flashes);
    ShowScars(Frame, Scorches);
}
