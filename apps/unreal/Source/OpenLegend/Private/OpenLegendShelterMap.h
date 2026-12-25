// Copyright Open Legend contributors
//
// A picture of how high the land and roofs stand, taken from straight above. Rain, splashes,
// puddles and snow read it to tell open ground from shelter.
//
// - Each texel holds the distance in centimetres below the height the picture was taken from.
//   A stored 0-to-1 height would lose the few centimetres that separate a floor from its rain.
// - The scene chooses the shapes. It leaves out leaves, because woods still get wet, and
//   everything that moves.
// - It is taken again only when shapes change. Mac shaders finish compiling after a mesh first
//   exists, and a mesh without its shader is silently absent, so each change takes the picture
//   once when every shape can draw and once more shortly after.
// Contract: docs/projects/weather-tech-design.md#shelter-picture
#pragma once

#include "Components/ActorComponent.h"
#include "OpenLegendShelterMap.generated.h"

class UPrimitiveComponent;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;

UCLASS()
class UOpenLegendShelterMap final : public UActorComponent
{
    GENERATED_BODY()

public:
    virtual void BeginPlay() override;
    // Land is the ground plan in scene centimetres. No shapes forgets the picture.
    void Redraw(TArray<TWeakObjectPtr<UPrimitiveComponent>> Shapes, const FBox2D& Land);
    void Show(float RealSeconds);

    // Values for ShelterArea and ShelterSpan. Area.A is 0 until a picture exists.
    FLinearColor Area = FLinearColor(0.f, 0.f, 0.f, 0.f);
    FLinearColor Span = FLinearColor(0.f, -1.f, 0.f, 0.f);

private:
    bool CanDrawAll() const;
    void Take();

    TArray<TWeakObjectPtr<UPrimitiveComponent>> Catching;
    FBox2D Ground = FBox2D(ForceInit);
    int32 TakesLeft = 0;
    float Wait = 0.f;
    float Patience = 0.f;

    UPROPERTY() TObjectPtr<UTextureRenderTarget2D> Picture;
    UPROPERTY() TObjectPtr<USceneCaptureComponent2D> Camera;
};
