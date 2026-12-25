#include "OpenLegendScene.h"
#include "Components/BillboardComponent.h"
#include "Components/MeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"

void AOpenLegendScene::SetHoveredContact(const FString& Contact)
{
    if (!RevealPass || Contact == HoveredContact) return;
    const FString Previous = MoveTemp(HoveredContact);
    HoveredContact = Contacts.Contains(Contact) ? Contact : FString();
    if (const auto* Before = Contacts.Find(Previous))
        RefreshReveal(Before->Art, Before->Mesh.Get(), &Before->Foot);
    if (const auto* Current = Contacts.Find(HoveredContact))
        RefreshReveal(Current->Art, Current->Mesh.Get(), &Current->Foot, true);
    RevealMaterial->SetScalarParameterValue(TEXT("HoverEnabled"), HoveredContact.IsEmpty() ? 0.f : 1.f);
    RevealPass->bEnabled = bRevealActive || !HoveredContact.IsEmpty();
}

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
        RevealPass->bEnabled = Active || !HoveredContact.IsEmpty();
        for (const auto& Shape : ProtectedGround)
            if (Shape.IsValid()) Shape->SetRenderCustomDepth(Active);
    }
    RefreshReveal(OwnArt,OwnBody,nullptr);
    for (auto& Pair : Contacts) RefreshReveal(Pair.Value.Art,Pair.Value.Mesh.Get(),&Pair.Value.Foot,Pair.Key==HoveredContact);
}

void AOpenLegendScene::RefreshReveal(const FBodyArt& Art, UStaticMeshComponent* Body, const FVector* Foot, bool bHovered) const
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
    // Stencil 255 belongs to the hovered silhouette. The remaining values
    // still encode existing reveal strength and zero still occludes.
    const int32 Stencil = bHovered ? 255 : FMath::RoundToInt(254*Strength);
    const auto Apply = [this,Stencil,bHovered](UPrimitiveComponent* Shape, bool bDraw)
    {
        if (!Shape) return;
        const bool bWriteDepth = bDraw && (bRevealActive || bHovered);
        Shape->SetRenderCustomDepth(bWriteDepth);
        if (bWriteDepth) Shape->SetCustomDepthStencilValue(Stencil);
    };
    Apply(Body,Art.Parts.IsEmpty() && !Art.Illustration.IsValid());
    Apply(Art.PictureMask.Get(),true);
    for (const auto& Part : Art.Parts) Apply(Part.Get(),true);
}

void AOpenLegendScene::AttachPictureSurface(FBodyArt& Art, UBillboardComponent& Picture, double Height, bool bReceiveLight, bool bLying)
{
    if (!RevealPass || !MaskPlane || !Picture.Sprite) return;
    auto* Mask = Art.PictureMask.Get();
    if (!Mask)
    {
        // The same cutout receives daylight, casts a silhouette and supports reveal.
        // A lit flame keeps the original self-lit animated billboard.
        Mask = NewObject<UStaticMeshComponent>(this);
        Mask->SetStaticMesh(MaskPlane);
        // A trunk can force the shoulder camera inside its own character.
        // Cull only that cutout for close views without changing the sweep.
        if (&Art == &OwnArt) Mask->MinDrawDistance = 110.f;
        Mask->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mask->SetCanEverAffectNavigation(false);
        Mask->SetCastShadow(bReceiveLight);
        Mask->SetRenderInMainPass(bReceiveLight);
        Mask->SetRenderInDepthPass(bReceiveLight);
        Mask->SetupAttachment(&Picture);
        Mask->SetAbsolute(false,true,true);
        Mask->SetMaterial(0,UMaterialInstanceDynamic::Create(PictureMaskMaterial,this));
        Mask->RegisterComponent();
        Art.PictureMask = Mask;
        Picture.SetVisibility(!bReceiveLight);
    }
    auto* Material = CastChecked<UMaterialInstanceDynamic>(Mask->GetMaterial(0));
    const float SheetWidth = Picture.Sprite->GetSizeX();
    const float Width = Picture.UL > 0 ? Picture.UL : SheetWidth;
    const float Centimetres = Height*100;
    Material->SetTextureParameterValue(TEXT("Picture"),Picture.Sprite);
    Material->SetVectorParameterValue(TEXT("SizeCm"), FLinearColor(
        Centimetres*Width/Picture.Sprite->GetSizeY(), Centimetres, bLying ? 1 : 0, 0));
    Material->SetVectorParameterValue(TEXT("Frame"), FLinearColor(Width/SheetWidth,Picture.U/SheetWidth,0,0));
    Mask->SetWorldScale3D(FVector(Height*FMath::Max(1.f,Width/Picture.Sprite->GetSizeY())));
}
