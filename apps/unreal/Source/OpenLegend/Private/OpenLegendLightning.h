// Copyright Open Legend contributors
//
// Draws lightning: bolts, the seconds of crackling before a strike, sparks, smoke and burns.
// The scene owns the light that a flash throws over the land and reads Glow() for it.
//
// - A flash is shown once, when the displayed clock passes its moment in ordinary play. After
//   a pause, a reconnect or a jump in time, flashes that are already over stay unseen.
// - At most two flashes light the picture in any second. A third still draws its bolt.
//   One smooth rise and fall per flash. Nothing here may flicker.
// - The flash ID seeds the shape, so everyone sees the same bolt.
// - A flash ages in real time, even while paused, so that no pause can hold a bright picture.
// - The light at a struck tree casts shadows. Without them it would light rooms through roofs.
// Contract: docs/projects/weather-tech-design.md#lightning-and-thunder
#pragma once

#include "Components/ActorComponent.h"
#include "OpenLegendLightning.generated.h"

class UDecalComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UProceduralMeshComponent;
struct FOpenLegendFall;
struct FOpenLegendFlash;
struct FOpenLegendScorch;
struct FOpenLegendWeatherFrame;

struct FOpenLegendThunder
{
    double DelaySeconds = 0.; // Real, unpaused seconds until it is heard.
    float Metres = 0.f;
    float Power = 1.f;
    bool bStrike = false;
    float BearingDegrees = 0.f; // Compass degrees from the place being watched.
};

UCLASS()
class UOpenLegendLightning final : public UActorComponent
{
    GENERATED_BODY()

public:
    // Call once per frame, paused or not.
    void Show(const FOpenLegendWeatherFrame& Frame, const TArray<FOpenLegendFlash>& Flashes,
        const TArray<FOpenLegendScorch>& Scorches);
    // 0 to 1: how brightly flashes light the land, clouds and mist this frame. The limit on
    // flashes and the soft-flash setting are already applied.
    float Glow() const { return Shine; }

    TFunction<void(const FOpenLegendThunder&)> OnThunder;

private:
    struct FBolt
    {
        float Age = 0.f; // Real seconds.
        float Power = 0.f;
        float Light = 0.f; // On the land. 0 for a flash over the limit.
        float Bright = 0.f; // Of the drawn bolt. 0 for a glow inside the clouds.
        bool bStrike = false;
        bool bBusy = false;
    };
    struct FScar
    {
        TWeakObjectPtr<UDecalComponent> Ground, Trunk;
    };
    static constexpr int32 MostBolts = 3;
    static constexpr int32 MostSmoke = 3;

    void Build();
    void Clear();
    void Notice(const FOpenLegendWeatherFrame& Frame, const TArray<FOpenLegendFlash>& Flashes);
    void Start(const FOpenLegendWeatherFrame& Frame, const FOpenLegendFlash& Flash);
    void ShowBolts(const FOpenLegendWeatherFrame& Frame, float Real);
    void ShowTree(const FOpenLegendWeatherFrame& Frame, const TArray<FOpenLegendFlash>& Flashes);
    void ShowScars(const FOpenLegendWeatherFrame& Frame, const TArray<FOpenLegendScorch>& Scorches);
    UDecalComponent* NewScar(const FVector& Place, const FRotator& Into, const FVector& HalfSize, bool bBark);
    void ShowEmbers(int32 Section, const FOpenLegendFall* Fall);

    UPROPERTY() TObjectPtr<UProceduralMeshComponent> Bolts;
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> BoltPaints;
    UPROPERTY() TObjectPtr<UProceduralMeshComponent> Embers;
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> EmberPaints;
    UPROPERTY() TObjectPtr<UPointLightComponent> TreeLight;

    FBolt Shown[MostBolts];
    TMap<int64, double> Passed; // Flash IDs that are over or shown, with their moments.
    TArray<double> Starts;      // Real moments of flashes that lit the picture.
    TMap<int64, FScar> Scars;
    // The last strike shown, for its sparks and light.
    FVector StruckFoot = FVector::ZeroVector;
    float StruckHeight = 0.f;
    float SinceStruck = 1000.f; // Unpaused real seconds.
    float StrikeLight = 0.f;
    float Shine = 0.f;
    double Clock = 0.;
    double RealAt = 0.;
    bool bStarted = false;
    bool bBuilt = false;
};
