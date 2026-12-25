// Copyright Open Legend contributors
//
// Tracks pressed into lying snow around the player: a soft hollow for each step with a raised
// rim, left by every person and animal drawn on this screen. Falling snow fills them in.
//
// - The picture slides in whole texels, on a grid fixed to the world. Any smaller step would
//   blur old tracks a little more each time the player moves.
// - Steps are pressed on the processor and only the changed rectangle is sent, so a quiet
//   scene and a summer cost nothing.
// - Callers report movement without saying who moved. The nearest recent step of the same size
//   is taken as the same walker, which is enough to alternate left and right feet.
// - Tracks live only on this client. They are never sent and are never evidence.
// Contract: docs/projects/weather-tech-design.md#snow-trails
#pragma once

#include "Components/ActorComponent.h"
#include "OpenLegendSnowTrail.generated.h"

class UTextureRenderTarget2D;
struct FOpenLegendWeatherFrame;

UCLASS()
class UOpenLegendSnowTrail final : public UActorComponent
{
    GENERATED_BODY()

public:
    virtual void BeginPlay() override;
    // Someone drawn stands at Foot after moving. Snow is the depth in centimetres.
    void Stepped(const FVector& Foot, float RadiusCentimetres, float Snow);
    void Show(const FOpenLegendWeatherFrame& Frame, const FVector& Place);
    void Forget();

    // Value for TrailArea. A is 0 while no track lies.
    FLinearColor Area = FLinearColor(0.f, 0.f, 0.f, 0.f);

private:
    struct FWalker
    {
        FVector2D Foot;
        float Radius = 0.f;
        bool bLeft = false;
    };

    // Along is the direction of travel. Depth runs from 0 to 1.
    void Press(const FVector2D& At, const FVector2D& Along, float HalfLong, float HalfWide, float Depth);
    void Follow(const FVector& Place);
    void Fill(int32 Levels);
    void Send();

    TArray<uint8> Marks; // Hollow, rim. Empty while no track lies.
    FIntPoint Corner = FIntPoint::ZeroValue; // World texel at the picture's first texel.
    FIntRect Changed;
    TArray<FWalker> Walkers;
    float Filling = 0.f;

    UPROPERTY() TObjectPtr<UTextureRenderTarget2D> Picture;
};
