// Copyright Open Legend contributors
//
// The weather this player is shown. The server sends the conditions at both ends of a
// stretch of at most half a game hour. This component plays that stretch on the displayed
// clock and hands one eased reading per frame to every part that draws or sounds.
//
// - Everything here is presentation. Losing it changes nothing in the world.
// - Motion uses real seconds that stop while the game is paused. The game clock runs 60
//   times faster, which would turn gusts into flicker.
// - Distances are added up frame by frame and wrapped. Speed times a clock would jump
//   whenever the speed changes.
// - Without the weather assets the sky, the sound and the readings still work. Surfaces,
//   falling rain and mist are what is lost, and each missing asset is logged once.
// Contract: docs/projects/weather-tech-design.md#unreal-client
#pragma once

#include "Components/ActorComponent.h"
#include "OpenLegendJson.h"
#include "OpenLegendWeather.generated.h"

class IConsoleObject;
class UOpenLegendLightning;
class UOpenLegendPrecipitation;
class UOpenLegendShelterMap;
class UOpenLegendSnowTrail;
class UOpenLegendWeatherSound;
class UMaterialParameterCollection;
class UPrimitiveComponent;

// Conditions at one moment. Shares run from 0 to 1.
struct FOpenLegendAir
{
    float Cloud = .15f;
    float Rain = 0.f;
    float Snow = 0.f;
    float Celsius = 15.f;
    float WindMetres = 1.5f;
    float WindFromDegrees = 235.f; // Compass: 0 north, 90 east. May pass 360.
    float Gust = 0.f;
    float Fog = 0.f;
    float Storm = 0.f;
    float Sight = 1.f; // Share of clear-air sight left. The server decides it.
    float GroundWet = 0.f;
    float SnowCentimetres = 0.f;

    // Wind directions blend the short way round.
    static FOpenLegendAir Mix(const FOpenLegendAir& From, const FOpenLegendAir& To, float Share);
    // The largest visible difference between two readings. 0.01 cannot be seen.
    static float Difference(const FOpenLegendAir& A, const FOpenLegendAir& B);
};

struct FOpenLegendFlash
{
    int64 Id = 0;          // The same on every client. Seeds the shape of the bolt.
    double At = 0.;        // Displayed game seconds.
    double WarnsAt = 0.;   // Strikes only.
    float Power = 1.f;     // 0.5 to 1.
    bool bStrike = false;
    FVector Foot = FVector::ZeroVector; // Strikes only. Scene centimetres.
    float HeightMetres = 0.f;           // Strikes only.
    float BearingDegrees = 0.f;         // Distant only. Compass degrees from the viewer.
    float Metres = 0.f;                 // Distant only.
};

struct FOpenLegendScorch
{
    int64 Id = 0;
    double At = 0.;
    double Until = 0.; // Faded away by then.
    FVector Foot = FVector::ZeroVector;
};

// One frame of weather, eased and ready to use.
struct FOpenLegendWeatherFrame
{
    FOpenLegendAir Air;
    double GameSeconds = 0.; // Displayed clock.
    double GameRate = 0.;    // Game seconds per real second. 0 while paused.
    float Seconds = 0.f;     // Real seconds since the last frame. 0 while paused.
    double Motion = 0.;      // Real unpaused seconds since the world opened.
    FVector2D WindToward = FVector2D(1., 0.); // Unit direction in the scene's ground plane.
    float Gusting = 0.f;     // -1 to 1 at the player now. The same gust that bends the grass.
    FVector Place = FVector::ZeroVector; // Where the player is drawn, at the feet.
    FVector Eye = FVector::ZeroVector;
    FRotator Gaze = FRotator::ZeroRotator;
    float Roofed = 0.f;      // Share of the sky over the player hidden by a roof.
    float Daylight = 1.f;    // 0 at night, 1 by day.
    bool bCalm = false;      // Reduce motion.
    bool bSoftFlashes = false;
    int32 Quality = 3;       // Effects quality, 0 to 4.
};

UCLASS()
class UOpenLegendWeather final : public UActorComponent
{
    GENERATED_BODY()

public:
    UOpenLegendWeather();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Delta, ELevelTick Kind, FActorComponentTickFunction* Tick) override;

    // A new view arrived. An absent weather object means a world without weather, which
    // keeps an ordinary fair sky and shows no label.
    void Receive(const OpenLegend::FObject& Clock, double DisplayedSeconds, double GameRate);
    // Forget everything when the player leaves a world.
    void Forget();
    // Terrain, structures or scenery changed shape: redraw the shelter picture. Land is the
    // ground plan in scene centimetres. No shapes means no land.
    void ShapesChanged(TArray<TWeakObjectPtr<UPrimitiveComponent>> Shapes, const FBox2D& Land);
    // Where the player is drawn. Roof cover, gusts and snow trails are read around it.
    void SetPlace(const FVector& Foot) { Frame.Place = Foot; }
    // The scene's own daylight share, needed by water, snow and flashes.
    void SetDaylight(float Share) { Frame.Daylight = Share; }
    // Someone drawn moved on the ground. Feet are scene centimetres.
    void Stepped(const FVector& Foot, float RadiusCentimetres);

    // Share of the sky over someone standing here that a roof hides. Costs five line traces.
    float RoofOver(const FVector& Foot) const;

    bool HasWeather() const { return bHasWeather; }
    // The share of clear-air sight behind the last view's own sight radius. The server has
    // already shortened that radius, so divide by this before applying the shown share.
    float SightOfLastView() const { return Sent(ClockSeconds).Sight; }
    const FOpenLegendWeatherFrame& Shown() const { return Frame; }
    // 0 to 1: how much every light flash brightens clouds, fog and ground this frame.
    float FlashGlow() const;
    // Direction from the player towards the newest flash. Up when there has been none.
    FVector FlashToward() const;
    // How far the gusts have travelled, in centimetres. Wraps at OpenLegendGustPeriod.
    FVector2D GustTravel() const { return Travel; }
    // Runs after each eased reading, so the scene can blend its sky once per change.
    TFunction<void()> OnChanged;

private:
    struct FMoment
    {
        double At = 0.;
        FOpenLegendAir Air;
    };

    bool ReadReport(const OpenLegend::FObject& Source);
    // The server's own numbers, and the same with any preview laid over them.
    FOpenLegendAir Sent(double GameSeconds) const;
    FOpenLegendAir Reading(double GameSeconds) const;
    void EaseFromShown();
    void MeasureRoof(float RealSeconds);
    void WriteShaderValues();
    void ShowParts(float RealSeconds);
#if !UE_BUILD_SHIPPING
    void Preview(const TArray<FString>& Args);
    void PreviewFlash(bool bStrike);
#endif

    FOpenLegendWeatherFrame Frame;
    bool bHasWeather = false;

    // The stretch being played and the clock it is played on.
    OpenLegend::FObject Report;
    FMoment From, To;
    TArray<FOpenLegendFlash> Flashes;
    TArray<FOpenLegendScorch> Scorches;
    double ClockSeconds = 0.;
    double ClockAt = 0.;
    // The picture that a disagreeing stretch eases away from.
    FOpenLegendAir Eased;
    float Easing = 0.f;
    bool bFresh = true;

    float RoofedTarget = 0.f;
    float UntilRoof = 0.f;
    FVector2D Travel = FVector2D::ZeroVector;
    // Remembered blizzard windward plaster: direction blown toward and share (0-1). Accumulates in
    // wind-driven snow (>3 m/s), stays fixed after the wind stops, and sheds above 0 C or in rain.
    FVector2D PlasterToward = FVector2D(1., 0.);
    float PlasterAmount = 0.f;
    double Rhythm = 0.;
#if !UE_BUILD_SHIPPING
    TMap<int32, float> PreviewAir; // By place in the table of readings.
    IConsoleObject* PreviewCommand = nullptr;
#endif

    UPROPERTY() TObjectPtr<UMaterialParameterCollection> ShaderValues;
    UPROPERTY() TObjectPtr<UOpenLegendShelterMap> Shelter;
    UPROPERTY() TObjectPtr<UOpenLegendPrecipitation> Falling;
    UPROPERTY() TObjectPtr<UOpenLegendLightning> Lightning;
    UPROPERTY() TObjectPtr<UOpenLegendWeatherSound> Sound;
    UPROPERTY() TObjectPtr<UOpenLegendSnowTrail> Trail;
};

// Wind as a share of its present speed, -1 to 1, at one place and moment. WeatherSurface.ush
// holds the same function under the same name. Change both together.
float OpenLegendGust(const FVector2D& PlaceCentimetres, const FVector2D& TravelCentimetres);

// Every wave in the gust fits this many centimetres, so wrapping its travel never shows.
constexpr double OpenLegendGustPeriod = 40960.;

// Loads one picture, material or value table made by tools/import_current_art.py. A packaged
// game always contains them, so a missing one is a broken import and is logged as an error.
template <class T>
T* LoadOpenLegendWeatherAsset(const TCHAR* Name)
{
    const FString Path = FString::Printf(TEXT("/Game/CurrentArt/Presentation/%s.%s"), Name, Name);
    auto* Asset = LoadObject<T>(nullptr, *Path, FStringView(), LOAD_NoWarn | LOAD_Quiet);
    if (!Asset) UE_LOG(LogTemp, Error, TEXT("Weather asset missing: %s. Import the current art again."), *Path);
    return Asset;
}
