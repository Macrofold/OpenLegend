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
// Contract: docs/projects/weather-tech-design.md#unreal-client
#pragma once

#include "Components/ActorComponent.h"
#include "OpenLegendJson.h"
#include "OpenLegendWeather.generated.h"

class UOpenLegendLightning;
class UOpenLegendPrecipitation;
class UOpenLegendShelterMap;
class UOpenLegendSnowTrail;
class UOpenLegendWeatherSound;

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
    float GroundWet = 0.f;
    float SnowCentimetres = 0.f;

    static FOpenLegendAir Mix(const FOpenLegendAir& From, const FOpenLegendAir& To, float Share);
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
    float Gusting = 0.f;     // -1 to 1 at the camera now. The same gust that bends the grass.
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
    virtual void TickComponent(float Delta, ELevelTick Kind, FActorComponentTickFunction* Tick) override;

    // A new view arrived. An absent weather object means a world without weather, which
    // keeps an ordinary fair sky and shows no label.
    void Receive(const OpenLegend::FObject& Clock, double DisplayedSeconds, double GameRate);
    // Forget everything when the player leaves a world.
    void Forget();
    // Terrain, structures or scenery changed shape: redraw the shelter picture once.
    void ShapesChanged();
    // The scene's own daylight share, needed by water, snow and flashes.
    void SetDaylight(float Share) { Frame.Daylight = Share; }
    // Someone drawn moved on the ground. Feet are scene centimetres.
    void Stepped(const FVector& Foot, float RadiusCentimetres);

    bool HasWeather() const { return bHasWeather; }
    const FOpenLegendWeatherFrame& Shown() const { return Frame; }
    // 0 to 1: how much every light flash brightens clouds, fog and ground this frame.
    float FlashGlow() const;
    // Runs after each eased reading, so the scene can blend its sky once per change.
    TFunction<void()> OnChanged;

private:
    FOpenLegendWeatherFrame Frame;
    bool bHasWeather = false;

    UPROPERTY() TObjectPtr<UOpenLegendShelterMap> Shelter;
    UPROPERTY() TObjectPtr<UOpenLegendPrecipitation> Falling;
    UPROPERTY() TObjectPtr<UOpenLegendLightning> Lightning;
    UPROPERTY() TObjectPtr<UOpenLegendWeatherSound> Sound;
    UPROPERTY() TObjectPtr<UOpenLegendSnowTrail> Trail;
};

// Wind as a share of its present speed, -1 to 1, at one place and moment. WeatherSurface.ush
// holds the same function under the same name. Change both together.
float OpenLegendGust(const FVector2D& PlaceCentimetres, const FVector2D& TravelCentimetres);
