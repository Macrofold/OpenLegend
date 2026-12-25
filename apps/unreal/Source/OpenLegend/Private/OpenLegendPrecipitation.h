// Copyright Open Legend contributors
//
// Draws what falls: rain, snow, sleet, far curtains, splashes, roof drips and ground snow.
// One mesh holds every quad. tools/WeatherFall.ush places them in the world on the GPU, so the
// game thread only writes a few numbers per frame.
//
// - The usual camera is high, so quads gather along the line of sight near the ground, not
//   around the lens. Rain then passes in front of and behind people, trees and roofs.
// - Distances fallen are added up here and wrapped. Every box fits into FallWrap a multiple
//   of 32 times, because each drop falls at a whole number of 32nds of the common speed.
// - Rain and snow keep separate distances, so sleet can fall at two speeds.
// - Fewer quads at low quality are drawn a little stronger, so the weather reads the same.
// Contract: docs/projects/weather-tech-design.md#falling-rain-and-snow
#pragma once

#include "Components/ActorComponent.h"
#include "OpenLegendPrecipitation.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class UProceduralMeshComponent;
class UWorld;
struct FOpenLegendWeatherFrame;

// Settings of one group of quads. FOLFall in tools/WeatherFall.ush is the same struct, and
// numbers the kinds in the same order.
struct FOpenLegendFall
{
    enum EKind { Drop, Flake, Sheet, Splash, Drip, Drift, Smoke, Spark };

    EKind Kind = Drop;
    FVector Center = FVector::ZeroVector;
    float Share = 0.f;            // Of the quads, 0 to 1.
    FVector Box = FVector(100.);  // Centimetres.
    FVector Fallen = FVector::ZeroVector;
    double Clock = 0.;
    FVector Speed = FVector::ZeroVector; // Centimetres a second.
    float Exposure = 0.f;         // Seconds of motion drawn as a streak.
    float Width = 1.f;
    float Length = 1.f;
    float Opacity = 1.f;
    // Thinner quads are widened and made fainter. Nothing smooths them after they are drawn,
    // and a slanted line under two pixels breaks into dashes.
    float LeastPixels = 2.f;
    float Flutter = 0.f;
    float Eddies = 0.f;
    float Banding = 0.f;          // How much gusts thicken and thin it, 0 to 1.
    float Mode = 0.f;
    FLinearColor Tint = FLinearColor::White; // Alpha is light of its own.

    void Write(UMaterialInstanceDynamic& Paint) const;
    // Adds quads that this material can place. Pairs share their place: droplets and a ring.
    static void AddQuads(UProceduralMeshComponent& Mesh, int32 Section, int32 Count, const FVector& Box, bool bPairs = false);
    // A bare mesh for such quads: no collision, shadows or decals. Not registered yet.
    static UProceduralMeshComponent* NewMesh(AActor& Owner);
};

// The place the camera is watching.
struct FOpenLegendWatched
{
    FOpenLegendWatched(const UWorld& World, const FOpenLegendWeatherFrame& Frame);
    // Centimetres covered by one pixel at a distance from the camera, on a screen of 1080 lines.
    double Pixel(double Away) const { return (bFlat ? HalfHeight : HalfHeight * Away / Distance) / 540.; }

    FVector Ground;
    double Distance = 0.;   // From the camera.
    double HalfHeight = 0.; // Of the picture, in centimetres, at that distance.
    bool bFlat = false;     // The usual overhead camera has no perspective.
};

UCLASS()
class UOpenLegendPrecipitation final : public UActorComponent
{
    GENERATED_BODY()

public:
    // Call once per frame, paused or not. Flash is how much lightning lights the land, 0 to 1.
    void Show(const FOpenLegendWeatherFrame& Frame, float Flash);

private:
    void Build();
    void ShowLayer(int32 Layer, FOpenLegendFall Fall);

    UPROPERTY() TObjectPtr<UProceduralMeshComponent> Mesh;
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Paints;
    FVector RainFallen = FVector::ZeroVector;
    FVector SnowFallen = FVector::ZeroVector;
    double Rhythm = 0.;
    bool bBuilt = false;
};
