#include "OpenLegendWeather.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendGlass.h"
#include "OpenLegendLightning.h"
#include "OpenLegendPrecipitation.h"
#include "OpenLegendSettings.h"
#include "OpenLegendShelterMap.h"
#include "OpenLegendSnowTrail.h"
#include "OpenLegendWeatherSound.h"
#include "Scalability.h"
#if !UE_BUILD_SHIPPING
#include "HAL/IConsoleManager.h"
#endif

using namespace OpenLegend;

namespace
{
    constexpr float EaseSeconds = 2.f;
    // Below this a new stretch continues what is on screen.
    constexpr float Disagrees = .02f;
    // A frame that took longer than this was a stall. Rain should not leap to catch up.
    constexpr float LongestFrame = .25f;
    // Unreal's own rays test triangles unless told not to. Sloped ground and roofs have only a
    // solid shape, so such a ray passes straight through them.
    constexpr bool HitsTriangles = false;
    // Shader clocks wrap here. Any rhythm that is a whole multiple of .001 inside a sine fits.
    constexpr double RhythmPeriod = 2000. * UE_DOUBLE_PI;
    // Snow this deep hides open ground.
    constexpr float CoveringCentimetres = 3.f;

    // The one list of readings, by the names the server sends. Whole is the change that
    // counts as much as going from no cloud to full cloud.
    struct FAirReading
    {
        const TCHAR* Name;
        float FOpenLegendAir::* Value;
        float Whole;
    };
    constexpr FAirReading AirReadings[] = {
        {TEXT("cloud"), &FOpenLegendAir::Cloud, 1.f},
        {TEXT("rain"), &FOpenLegendAir::Rain, 1.f},
        {TEXT("snow"), &FOpenLegendAir::Snow, 1.f},
        {TEXT("temperature"), &FOpenLegendAir::Celsius, 40.f},
        {TEXT("wind"), &FOpenLegendAir::WindMetres, 12.f},
        {TEXT("windFrom"), &FOpenLegendAir::WindFromDegrees, 180.f},
        {TEXT("gust"), &FOpenLegendAir::Gust, 1.f},
        {TEXT("fog"), &FOpenLegendAir::Fog, 1.f},
        {TEXT("storm"), &FOpenLegendAir::Storm, 1.f},
        {TEXT("sight"), &FOpenLegendAir::Sight, 1.f},
        {TEXT("groundWet"), &FOpenLegendAir::GroundWet, 1.f},
        {TEXT("snowCentimetres"), &FOpenLegendAir::SnowCentimetres, 12.f},
    };
    constexpr float FOpenLegendAir::* WindBearing = &FOpenLegendAir::WindFromDegrees;

    double WrapEvery(double Value, double Period) { return Value - Period * FMath::FloorToDouble(Value / Period); }

    // Compass bearing, 0 north and 90 east, as a direction on the scene's ground plane.
    // North is the world's -z, which is the scene's -X. East is the world's +x, the scene's -Y.
    FVector2D TowardBearing(double Degrees)
    {
        double Sine, Cosine;
        FMath::SinCos(&Sine, &Cosine, FMath::DegreesToRadians(Degrees));
        return FVector2D(-Cosine, -Sine);
    }

    template <class T>
    T* AddPart(AActor& Owner)
    {
        auto* Part = NewObject<T>(&Owner);
        Part->RegisterComponent();
        return Part;
    }
}

FOpenLegendAir FOpenLegendAir::Mix(const FOpenLegendAir& From, const FOpenLegendAir& To, float Share)
{
    FOpenLegendAir Result;
    for (const auto& Reading : AirReadings)
    {
        const float Start = From.*Reading.Value, End = To.*Reading.Value;
        Result.*Reading.Value = Start
            + Share * (Reading.Value == WindBearing ? FMath::FindDeltaAngleDegrees(Start, End) : End - Start);
    }
    return Result;
}

float FOpenLegendAir::Difference(const FOpenLegendAir& A, const FOpenLegendAir& B)
{
    float Largest = 0.f;
    for (const auto& Reading : AirReadings)
    {
        const float Start = A.*Reading.Value, End = B.*Reading.Value;
        const float Change = Reading.Value == WindBearing ? FMath::FindDeltaAngleDegrees(Start, End) : End - Start;
        Largest = FMath::Max(Largest, FMath::Abs(Change) / Reading.Whole);
    }
    return Largest;
}

float OpenLegendGust(const FVector2D& PlaceCentimetres, const FVector2D& TravelCentimetres)
{
    const FVector2D P = (PlaceCentimetres - TravelCentimetres) * (UE_DOUBLE_TWO_PI / OpenLegendGustPeriod);
    return float(.55 * FMath::Sin(7. * P.X + 3. * P.Y + 1.3 * FMath::Sin(5. * P.Y - 2. * P.X))
        + .30 * FMath::Sin(15. * P.X - 12. * P.Y + 1.7)
        + .15 * FMath::Sin(31. * P.X + 23. * P.Y + 4.1));
}

UOpenLegendWeather::UOpenLegendWeather()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    // After the camera has moved. Rain placed around last frame's camera would swim.
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UOpenLegendWeather::BeginPlay()
{
    Super::BeginPlay();
    ShaderValues = LoadOpenLegendWeatherAsset<UMaterialParameterCollection>(TEXT("Weather"));
    auto& Owner = *GetOwner();
    Shelter = AddPart<UOpenLegendShelterMap>(Owner);
    Trail = AddPart<UOpenLegendSnowTrail>(Owner);
    Falling = AddPart<UOpenLegendPrecipitation>(Owner);
    Lightning = AddPart<UOpenLegendLightning>(Owner);
    Sound = AddPart<UOpenLegendWeatherSound>(Owner);
    Lightning->OnThunder = [this](const FOpenLegendThunder& Thunder) { Sound->Thunder(Thunder); };
#if !UE_BUILD_SHIPPING
    PreviewCommand = IConsoleManager::Get().RegisterConsoleCommand(TEXT("ol.Weather"),
        TEXT("Preview weather on this screen only: ol.Weather cloud=1 rain=0.8 storm=1 wind=11 sight=0.7 ")
        TEXT("| off | flash | strike. Fields: cloud rain snow temperature wind windFrom gust fog storm sight ")
        TEXT("groundWet snowCentimetres"),
        FConsoleCommandWithArgsDelegate::CreateUObject(this, &UOpenLegendWeather::Preview), ECVF_Default);
#endif
}

void UOpenLegendWeather::EndPlay(const EEndPlayReason::Type Reason)
{
#if !UE_BUILD_SHIPPING
    if (PreviewCommand) IConsoleManager::Get().UnregisterConsoleObject(PreviewCommand);
    PreviewCommand = nullptr;
#endif
    OnChanged = nullptr;
    if (Lightning) Lightning->OnThunder = nullptr;
    Super::EndPlay(Reason);
}

bool UOpenLegendWeather::ReadReport(const FObject& NewReport)
{
    const auto ReadMoment = [](const FObject& Source, FMoment& Moment)
    {
        if (!Number(Source, TEXT("at"), Moment.At)) return false;
        for (const auto& Reading : AirReadings)
        {
            double Value;
            if (!Number(Source, Reading.Name, Value)) return false;
            Moment.Air.*Reading.Value = float(Value);
        }
        return true;
    };
    FMoment NewFrom, NewTo;
    if (!ReadMoment(Object(NewReport, TEXT("from")), NewFrom) || !ReadMoment(Object(NewReport, TEXT("to")), NewTo))
        return false;

    TArray<FOpenLegendFlash> NewFlashes;
    for (const auto& Value : Array(NewReport, TEXT("lightning")))
    {
        const auto Source = Record(Value);
        auto& Flash = NewFlashes.AddDefaulted_GetRef();
        double Id, Power;
        if (!Number(Source, TEXT("id"), Id) || !Number(Source, TEXT("at"), Flash.At)
            || !Number(Source, TEXT("power"), Power)) return false;
        Flash.Id = int64(Id);
        Flash.Power = float(Power);
        Flash.bStrike = String(Source, TEXT("kind")) == TEXT("strike");
        if (Flash.bStrike)
        {
            FVector Foot;
            double Height;
            if (!Point(Source, Foot) || !Number(Source, TEXT("height"), Height)
                || !Number(Source, TEXT("warnsAt"), Flash.WarnsAt)) return false;
            Flash.Foot = ToScene(Foot);
            Flash.HeightMetres = float(Height);
        }
        else
        {
            double Degrees, Metres;
            if (!Number(Source, TEXT("bearing"), Degrees) || !Number(Source, TEXT("metres"), Metres)) return false;
            Flash.BearingDegrees = float(Degrees);
            Flash.Metres = float(Metres);
        }
    }
    TArray<FOpenLegendScorch> NewScorches;
    for (const auto& Value : Array(NewReport, TEXT("scorches")))
    {
        const auto Source = Record(Value);
        auto& Scorch = NewScorches.AddDefaulted_GetRef();
        double Id;
        FVector Foot;
        if (!Number(Source, TEXT("id"), Id) || !Number(Source, TEXT("at"), Scorch.At)
            || !Number(Source, TEXT("until"), Scorch.Until) || !Point(Source, Foot)) return false;
        Scorch.Id = int64(Id);
        Scorch.Foot = ToScene(Foot);
    }
    From = NewFrom;
    To = NewTo;
    Flashes = MoveTemp(NewFlashes);
    Scorches = MoveTemp(NewScorches);
    return true;
}

void UOpenLegendWeather::Receive(const FObject& Clock, double DisplayedSeconds, double GameRate)
{
    if (!Clock) return;
    ClockSeconds = DisplayedSeconds;
    ClockAt = FPlatformTime::Seconds();
    Frame.GameRate = GameRate;
    Frame.GameSeconds = DisplayedSeconds;
    SetComponentTickEnabled(true);

    const auto NewReport = Object(Clock, TEXT("weather"));
    if (NewReport == Report && !bFresh) return;
    Report = NewReport;
    if (!NewReport)
    {
        bHasWeather = false;
        From = To = FMoment();
        Flashes.Reset();
        Scorches.Reset();
    }
    else if (ReadReport(NewReport)) bHasWeather = true;
    else
    {
        // Keep the last known sky. A wrong one would lie about danger and shelter.
        UE_LOG(LogTemp, Warning, TEXT("Ignored a weather report with a missing or invalid field."));
        return;
    }
    if (bFresh) Frame.Air = Reading(DisplayedSeconds);
    else EaseFromShown();
    bFresh = false;
}

void UOpenLegendWeather::Forget()
{
    Report.Reset();
    From = To = FMoment();
    Flashes.Reset();
    Scorches.Reset();
    bHasWeather = false;
    bFresh = true;
    Easing = 0.f;
    RoofedTarget = UntilRoof = 0.f;
    PlasterToward = FVector2D(1., 0.);
    PlasterAmount = 0.f;
    const float Daylight = Frame.Daylight;
    const FVector Place = Frame.Place;
    Frame = FOpenLegendWeatherFrame();
    Frame.Daylight = Daylight;
    Frame.Place = Place;
    if (!Falling) return;
    Trail->Forget();
    Shelter->Redraw({}, FBox2D(ForceInit));
    ShowParts(0.f);
    WriteShaderValues();
    SetComponentTickEnabled(false);
}

void UOpenLegendWeather::ShapesChanged(TArray<TWeakObjectPtr<UPrimitiveComponent>> Shapes, const FBox2D& Land)
{
    if (Shelter) Shelter->Redraw(MoveTemp(Shapes), Land);
}

void UOpenLegendWeather::Stepped(const FVector& Foot, float RadiusCentimetres)
{
    if (Trail) Trail->Stepped(Foot, RadiusCentimetres, Frame.Air.SnowCentimetres);
}

float UOpenLegendWeather::FlashGlow() const
{
    return Lightning ? Lightning->Glow() : 0.f;
}

FVector UOpenLegendWeather::FlashToward() const
{
    const FOpenLegendFlash* Newest = nullptr;
    for (const auto& Flash : Flashes)
        if (Flash.At <= Frame.GameSeconds && (!Newest || Flash.At > Newest->At)) Newest = &Flash;
    if (!Newest) return FVector::UpVector;
    // The bright channel hangs well above the struck treetop, so shadows stay on the ground.
    if (Newest->bStrike)
        return (Newest->Foot + FVector(0., 0., 100. * Newest->HeightMetres + 1800.) - Frame.Place)
            .GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    // Later strokes of one flash start from other parts of the cloud, so its shadows shift.
    const double Age = Frame.GameRate > 0. ? (Frame.GameSeconds - Newest->At) / Frame.GameRate : 0.;
    const double Shift = Frame.bCalm ? 0. : 14. * FMath::Min(Age, 1.);
    const FVector2D Along = TowardBearing(Newest->BearingDegrees + Shift);
    const double Rise = FMath::DegreesToRadians(FMath::Clamp(
        FMath::RadiansToDegrees(FMath::Atan2(1600., double(Newest->Metres))), 34., 60.));
    return FVector(Along * FMath::Cos(Rise), FMath::Sin(Rise));
}

FOpenLegendAir UOpenLegendWeather::Sent(double GameSeconds) const
{
    const double Length = To.At - From.At;
    const float Share = Length > 0. ? float(FMath::Clamp((GameSeconds - From.At) / Length, 0., 1.)) : 1.f;
    return FOpenLegendAir::Mix(From.Air, To.Air, Share);
}

FOpenLegendAir UOpenLegendWeather::Reading(double GameSeconds) const
{
    FOpenLegendAir Air = Sent(GameSeconds);
#if !UE_BUILD_SHIPPING
    for (const auto& Entry : PreviewAir) Air.*AirReadings[Entry.Key].Value = Entry.Value;
#endif
    return Air;
}

void UOpenLegendWeather::EaseFromShown()
{
    // A stretch that continues the last one starts where the picture already is.
    if (FOpenLegendAir::Difference(Frame.Air, Reading(Frame.GameSeconds)) < Disagrees) return;
    Eased = Frame.Air;
    Easing = EaseSeconds;
}

float UOpenLegendWeather::RoofOver(const FVector& Foot) const
{
    // The camera's own channel: roofs and walls stop it. People, leaves and branches do not.
    const FCollisionQueryParams Solid(NAME_None, HitsTriangles);
    int32 Covered = 0;
    const FVector Head = Foot + FVector(0., 0., 120.);
    const FVector2D Spots[] = {{0., 0.}, {45., 0.}, {-45., 0.}, {0., 45.}, {0., -45.}};
    for (const auto& Spot : Spots)
    {
        const FVector Start = Head + FVector(Spot, 0.);
        Covered += GetWorld()->LineTraceTestByChannel(Start, Start + FVector(0., 0., 3000.), ECC_Camera, Solid);
    }
    return float(Covered) / UE_ARRAY_COUNT(Spots);
}

void UOpenLegendWeather::MeasureRoof(float RealSeconds)
{
    UntilRoof -= RealSeconds;
    if (UntilRoof <= 0.f)
    {
        UntilRoof = .3f;
        RoofedTarget = RoofOver(Frame.Place);
        Frame.Quality = Scalability::GetEffectsQualityDirect(true);
        Frame.bCalm = IsGlassMotionReduced();
        Frame.bSoftFlashes = OpenLegendSoftFlashes();
    }
    Frame.Roofed = FMath::FInterpTo(Frame.Roofed, RoofedTarget, RealSeconds, 5.f);
}

void UOpenLegendWeather::TickComponent(float Delta, ELevelTick Kind, FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta, Kind, Tick);
    const float Passed = FMath::Min(Delta, LongestFrame);
    Frame.GameSeconds = ClockSeconds + FMath::Max(0., FPlatformTime::Seconds() - ClockAt) * Frame.GameRate;
    Frame.Seconds = Frame.GameRate > 0. ? Passed : 0.f;
    Frame.Motion += Frame.Seconds;

    const FOpenLegendAir Now = Reading(Frame.GameSeconds);
    // Easing is a cross-fade, not motion, so a change made while paused still shows.
    Easing = FMath::Max(0.f, Easing - Passed);
    Frame.Air = Easing > 0.f
        ? FOpenLegendAir::Mix(Eased, Now, FMath::SmoothStep(0.f, 1.f, 1.f - Easing / EaseSeconds)) : Now;

    const auto& Air = Frame.Air;
    Frame.WindToward = -TowardBearing(Air.WindFromDegrees);
    const double Step = Frame.Seconds;
    // Shaders rebuild last frame's gust from exactly this speed. Keep it 100 times the wind.
    Travel += Frame.WindToward * (100. * Air.WindMetres * Step);
    Travel = FVector2D(WrapEvery(Travel.X, OpenLegendGustPeriod), WrapEvery(Travel.Y, OpenLegendGustPeriod));
    Frame.Gusting = OpenLegendGust(FVector2D(Frame.Place), Travel);
    Rhythm = WrapEvery(Rhythm + Step, RhythmPeriod);

    // Remembered windward snow plaster (WX27): builds in blowing snow (> 3 m/s) at freezing temps,
    // holds its direction after the blizzard ends, and melts off above 0 C or in rain.
    if (Air.Snow <= .01f && Air.SnowCentimetres <= .1f)
    {
        PlasterAmount = 0.f;
    }
    else if (Air.Snow > .05f && Air.WindMetres > 3.f && Air.Celsius <= .5f)
    {
        const float Accrete = Air.Snow * FMath::SmoothStep(3.f, 10.f, Air.WindMetres)
            * (1.f - FMath::SmoothStep(-.5f, 1.f, Air.Celsius));
        const double Turn = PlasterAmount < .05f ? 1. : FMath::Clamp(double(Accrete * Passed * .4f), 0., 1.);
        PlasterToward = (PlasterToward * (1. - Turn) + Frame.WindToward * Turn).GetSafeNormal();
        PlasterAmount = FMath::Clamp(PlasterAmount + Accrete * Passed * .14f, 0.f, 1.f);
    }
    else if (PlasterAmount > 0.f)
    {
        const float Shed = .10f * FMath::Clamp(Air.Celsius / 4.f, 0.f, 1.f) + .25f * Air.Rain;
        PlasterAmount = FMath::Max(0.f, PlasterAmount - Shed * Passed);
    }

    if (const auto* Player = GetWorld()->GetFirstPlayerController(); Player && Player->PlayerCameraManager)
    {
        const auto& View = Player->PlayerCameraManager->GetCameraCacheView();
        Frame.Eye = View.Location;
        Frame.Gaze = View.Rotation;
    }
    MeasureRoof(Passed);
    ShowParts(Passed);
    WriteShaderValues();
    if (OnChanged) OnChanged();
}

void UOpenLegendWeather::ShowParts(float RealSeconds)
{
    Shelter->Show(RealSeconds);
    Trail->Show(Frame);
    // Before the rain, which is lit by this frame's flash.
    Lightning->Show(Frame, Flashes, Scorches);
    Falling->Show(Frame, FlashGlow());
    for (const auto& Flash : Flashes)
        if (Flash.bStrike && Frame.GameSeconds >= Flash.WarnsAt && Frame.GameSeconds < Flash.At)
            Sound->Warn(Flash.Foot, float((Frame.GameSeconds - Flash.WarnsAt) / (Flash.At - Flash.WarnsAt)));
    Sound->Show(Frame);
}

void UOpenLegendWeather::WriteShaderValues()
{
    auto* Values = ShaderValues ? GetWorld()->GetParameterCollectionInstance(ShaderValues) : nullptr;
    if (!Values) return;
    const auto& Air = Frame.Air;
    const auto Write = [Values](const TCHAR* Name, float R, float G, float B, float A)
    {
        Values->SetVectorParameterValue(Name, FLinearColor(R, G, B, A));
    };
    Write(TEXT("Sky"), Air.Rain, Air.Snow, Air.Fog, Air.Storm);
    // Hollows fill only once the ground cannot drink any more, and are the first to dry.
    Write(TEXT("Ground"), Air.GroundWet, FMath::Min(1.f, Air.SnowCentimetres / CoveringCentimetres),
        Air.SnowCentimetres, FMath::SmoothStep(.5f, 1.f, Air.GroundWet));
    Write(TEXT("Wind"), float(Frame.WindToward.X), float(Frame.WindToward.Y), Air.WindMetres, Air.Gust);
    Write(TEXT("Gust"), float(Travel.X), float(Travel.Y), float(Rhythm), Frame.bCalm ? 0.f : 1.f);
    Write(TEXT("ShelterArea"), Shelter->Area.R, Shelter->Area.G, Shelter->Area.B, Shelter->Area.A);
    // Moving plants need last frame's pose for clean edges. While paused it equals this one.
    Write(TEXT("ShelterSpan"), Shelter->Span.R, Shelter->Span.G, Shelter->Span.B, Frame.Seconds > 0.f ? 1.f : 0.f);
    Write(TEXT("TrailArea"), Trail->Area.R, Trail->Area.G, Trail->Area.B, Trail->Area.A);
    Write(TEXT("Plaster"), float(PlasterToward.X), float(PlasterToward.Y), PlasterAmount, 0.f);
}

#if !UE_BUILD_SHIPPING
void UOpenLegendWeather::Preview(const TArray<FString>& Args)
{
    for (const auto& Arg : Args)
    {
        if (Arg == TEXT("off")) PreviewAir.Reset();
        else if (Arg == TEXT("flash") || Arg == TEXT("strike")) PreviewFlash(Arg == TEXT("strike"));
        else
        {
            FString Name, Value;
            const bool bPair = Arg.Split(TEXT("="), &Name, &Value) && Value.IsNumeric();
            int32 Field = INDEX_NONE;
            for (int32 I = 0; bPair && I < int32(UE_ARRAY_COUNT(AirReadings)); ++I)
                if (Name == AirReadings[I].Name) Field = I;
            if (Field == INDEX_NONE)
            {
                UE_LOG(LogTemp, Warning, TEXT("ol.Weather does not know '%s'. Try: ol.Weather cloud=1 rain=0.8"), *Arg);
                continue;
            }
            PreviewAir.Add(Field, FCString::Atof(*Value));
        }
    }
    EaseFromShown();
}

void UOpenLegendWeather::PreviewFlash(bool bStrike)
{
    const FVector2D Ahead(FRotator(0., Frame.Gaze.Yaw, 0.).Vector());
    auto& Flash = Flashes.AddDefaulted_GetRef();
    Flash.Id = FMath::Rand32();
    Flash.At = Frame.GameSeconds;
    Flash.Power = FMath::FRandRange(.75f, 1.f);
    Flash.bStrike = bStrike;
    if (!bStrike)
    {
        Flash.BearingDegrees = float(FMath::RadiansToDegrees(FMath::Atan2(-Ahead.Y, -Ahead.X)))
            + FMath::FRandRange(-35.f, 35.f);
        Flash.Metres = FMath::FRandRange(500.f, 2600.f);
        return;
    }
    // Nine metres ahead, warned for three real seconds.
    Flash.WarnsAt = Frame.GameSeconds;
    Flash.At += 3. * FMath::Max(1., Frame.GameRate);
    Flash.HeightMetres = 9.f;
    Flash.Foot = Frame.Place + FVector(Ahead * 900., 0.);
    FHitResult Ground;
    if (GetWorld()->LineTraceSingleByChannel(Ground, Flash.Foot + FVector(0., 0., 200.),
        Flash.Foot - FVector(0., 0., 1500.), ECC_Camera, FCollisionQueryParams(NAME_None, HitsTriangles)))
        Flash.Foot = Ground.ImpactPoint;
    Scorches.Add({Flash.Id, Flash.At, Flash.At + 3. * 86400., Flash.Foot});
}
#endif
