#include "OpenLegendScene.h"
#include "Components/BillboardComponent.h"
#include "Components/MeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"

void AOpenLegendScene::SetRevealPreferences(const FOpenLegendReveal& Preferences)
{
    Reveal = Preferences;
    UpdateRevealMode();
}

void AOpenLegendScene::SetHeldReveal(bool bHeld)
{
    if (bHeld == bHeldReveal) return;
    bHeldReveal = bHeld;
    UpdateRevealMode();
}

void AOpenLegendScene::ProtectGround(UPrimitiveComponent* Shape)
{
    if (!Shape || !RevealPass) return;
    ProtectedGround.Add(Shape);
    Shape->SetRenderCustomDepth(bRevealActive);
}

void AOpenLegendScene::UpdateRevealMode()
{
    if (!RevealPass) return;
    const bool Active = bHeldReveal || Reveal.Mode != TEXT("off");
    if (Active != bRevealActive)
    {
        bRevealActive = Active;
        RevealPass->bEnabled = Active;
        for (const auto& Shape : ProtectedGround)
            if (Shape.IsValid()) Shape->SetRenderCustomDepth(Active);
    }
    RefreshReveal(OwnArt,OwnBody,nullptr);
    for (auto& Pair : Contacts) RefreshReveal(Pair.Value.Art,Pair.Value.Mesh.Get(),&Pair.Value.Foot);
}

void AOpenLegendScene::RefreshReveal(const FBodyArt& Art, UStaticMeshComponent* Body, const FVector* Foot) const
{
    if (!RevealPass || !Body) return;
    // A zero stencil still protects a nearer person, object or ground surface.
    // Only the current sight projection owns contact components.
    float Strength = 0;
    if (bHeldReveal) Strength = .95f;
    else if (bRevealActive && !Foot) Strength = Reveal.Strength;
    else if (bRevealActive && RevealOrigin && Reveal.Mode == TEXT("nearby") && Foot)
    {
        const float Distance = FVector::Dist(*RevealOrigin,*Foot);
        const float Feather = FMath::Min(1.5f,Reveal.Radius*.3f);
        Strength = Reveal.Strength*FMath::Clamp((Reveal.Radius-Distance)/Feather,0.f,1.f);
    }
    const int32 Stencil = FMath::RoundToInt(255*Strength);
    const auto Apply = [this,Stencil](UPrimitiveComponent* Shape, bool bDraw)
    {
        if (!Shape) return;
        Shape->SetRenderCustomDepth(bRevealActive && bDraw);
        if (bRevealActive && bDraw) Shape->SetCustomDepthStencilValue(Stencil);
    };
    Apply(Body,Art.Parts.IsEmpty() && !Art.Illustration.IsValid());
    Apply(Art.PictureMask.Get(),true);
    for (const auto& Part : Art.Parts) Apply(Part.Get(),true);
}

void AOpenLegendScene::AttachPictureMask(FBodyArt& Art, UBillboardComponent& Picture, double Height)
{
    if (!RevealPass || !MaskPlane || !Picture.Sprite) return;
    auto* Mask = Art.PictureMask.Get();
    if (!Mask)
    {
        // Unreal's sprite draw has no custom-depth pass. Reuse the exact crop,
        // alpha and camera-facing dimensions in that pass only.
        Mask = NewObject<UStaticMeshComponent>(this);
        Mask->SetStaticMesh(MaskPlane);
        Mask->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mask->SetCanEverAffectNavigation(false);
        Mask->SetCastShadow(false);
        Mask->SetRenderInMainPass(false);
        Mask->SetRenderInDepthPass(false);
        Mask->SetupAttachment(&Picture);
        Mask->SetAbsolute(false,true,true);
        Mask->SetMaterial(0,UMaterialInstanceDynamic::Create(PictureMaskMaterial,this));
        Mask->RegisterComponent();
        Art.PictureMask = Mask;
    }
    auto* Material = CastChecked<UMaterialInstanceDynamic>(Mask->GetMaterial(0));
    const float SheetWidth = Picture.Sprite->GetSizeX();
    const float Width = Picture.UL > 0 ? Picture.UL : SheetWidth;
    const float Centimetres = Height*100;
    Material->SetTextureParameterValue(TEXT("Picture"),Picture.Sprite);
    Material->SetVectorParameterValue(TEXT("SizeCm"), FLinearColor(Centimetres*Width/Picture.Sprite->GetSizeY(),Centimetres,0,0));
    Material->SetVectorParameterValue(TEXT("Frame"), FLinearColor(Width/SheetWidth,Picture.U/SheetWidth,0,0));
    Mask->SetWorldScale3D(FVector(Height*FMath::Max(1.f,Width/Picture.Sprite->GetSizeY())));
}
