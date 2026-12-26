#include "OpenLegendPlayer.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "OpenLegendScene.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "Framework/Application/SlateUser.h"
#include "Rendering/DrawElementTypes.h"
#include "Serialization/JsonSerializer.h"
#include "Policies/CondensedJsonPrintPolicy.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SViewport.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

AOpenLegendPlayer::EPrimaryClickModifier AOpenLegendPlayer::PrimaryClickModifier()
{
    const auto Keys = FSlateApplication::Get().GetModifierKeys();
#if PLATFORM_MAC
    // Slate on Mac reports physical Command as Control and Control as Command.
    // macOS normally sends Control-click through the secondary button path.
    if (Keys.IsCommandDown()) return EPrimaryClickModifier::Context;
#endif
    return Keys.IsControlDown() ? EPrimaryClickModifier::Shortcut : EPrimaryClickModifier::None;
}

namespace
{
FString HoverWords(const FObject& Body, const FObject& Offer, const FString& Message)
{
    TArray<FString> Lines{String(Body,TEXT("name"))};
    if (Offer)
    {
#if PLATFORM_MAC
        Lines.Add(TEXT("Command-click: ") + String(Offer,TEXT("label")));
#else
        Lines.Add(TEXT("Ctrl-click: ") + String(Offer,TEXT("label")));
#endif
        const auto Reason = String(Offer,TEXT("reason"));
        if (!Reason.IsEmpty()) Lines.Add(Reason);
        for (const auto& Fact : Array(Offer,TEXT("facts")))
        {
            const TArray<TSharedPtr<FJsonValue>>* Pair = nullptr;
            FString Label, Value;
            if (Fact && Fact->TryGetArray(Pair) && Pair->Num()==2 && (*Pair)[0]->TryGetString(Label)
                && (*Pair)[1]->TryGetString(Value)) Lines.Add(Label + TEXT(" — ") + Value);
        }
    }
    else if (!Message.IsEmpty()) Lines.Add(Message);
    const auto& Contents = Array(Body,TEXT("contents"));
    for (int32 I=0; I<FMath::Min(8,Contents.Num()); ++I)
    {
        const auto Stack = Record(Contents[I]);
        FString Item = String(Stack,TEXT("name")) + TEXT(" × ") + FText::AsNumber(NumberOr(Stack,TEXT("quantity"),0)).ToString();
        const auto Condition = String(Object(Stack,TEXT("materialCondition")),TEXT("label"));
        if (!Condition.IsEmpty()) Item += TEXT(" (") + Condition + TEXT(")");
        Lines.Add(Item);
    }
    if (Contents.Num()>8) Lines.Add(FString::Printf(TEXT("+%d more. Look closer for contents and pickup choices."),Contents.Num()-8));
    return FString::Join(Lines,TEXT("\n"));
}

// A primary shortcut can capture only a preview the player has already seen.
class SHoverLabel final : public STextBlock
{
public:
    using FArguments = STextBlock::FArguments;
    TFunction<void()> Published;
    int32 OnPaint(const FPaintArgs& Args,const FGeometry& Geometry,const FSlateRect& Cull,
        FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style,bool Enabled) const override
    {
        const int32 Result = STextBlock::OnPaint(Args,Geometry,Cull,Out,Layer,Style,Enabled);
        if (Published) Published();
        return Result;
    }
};

class SAttackRing final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SAttackRing) {}
        SLATE_ARGUMENT(TSharedPtr<FOpenLegendAttack>, Attack)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args) { Attack=Args._Attack; SetVisibility(EVisibility::HitTestInvisible); }
    FVector2D ComputeDesiredSize(float) const override { return FVector2D(64,64); }
    int32 OnPaint(const FPaintArgs&,const FGeometry& Geo,const FSlateRect&,FSlateWindowElementList& Out,
        int32 Layer,const FWidgetStyle& Style,bool) const override
    {
        if (!Attack) return Layer;
        const auto Size=Attack->Timing();
        if (!Size) return Layer;
        TArray<FVector2f> Ring;
        constexpr int32 Segments=40;
        Ring.Reserve(Segments+1);
        const float R=5.f + 24.f * *Size;
        for (int32 I=0; I<=Segments; ++I)
        {
            const float T=2.f*PI*I/Segments;
            Ring.Emplace(32.f+R*FMath::Cos(T),32.f+R*FMath::Sin(T));
        }
        FSlateDrawElement::MakeLines(Out,Layer,Geo.ToPaintGeometry(),MoveTemp(Ring),ESlateDrawEffect::None,
            Attack->TimingColor().GetColor(Style),true,2);
        return Layer;
    }
private:
    TSharedPtr<FOpenLegendAttack> Attack;
};
}

TSharedRef<SWidget> AOpenLegendPlayer::BuildWorldHover()
{
    const auto& Style=FMenuStyle::Get();
    TSharedRef<SHoverLabel> Label = SNew(SHoverLabel).TextStyle(&Style.Label).WrapTextAt(276)
        .Text_Lambda([this]{return HoverText;});
    Label->Published=[this]{bPreviewPainted=HoverBinding.IsValid();};
    HoverCard = SNew(SJadePane).Padding(FMargin(10,6))[Label];
    return SAssignNew(HoverCanvas,SConstraintCanvas).Visibility(EVisibility::HitTestInvisible)
        + SConstraintCanvas::Slot().Anchors(FAnchors(0,0)).Alignment(FVector2D::ZeroVector).AutoSize(true)
        .Offset_Lambda([this]
        {
            const FVector2D Size=HoverCard->GetDesiredSize();
            const FVector2D Bounds=HoverCanvas ? FVector2D(HoverCanvas->GetCachedGeometry().GetLocalSize()) : FVector2D::ZeroVector;
            double X=WorldPointer.X+16, Y=WorldPointer.Y-12-Size.Y;
            if (X+Size.X>Bounds.X-12) X=WorldPointer.X-16-Size.X;
            if (Y<12) Y=WorldPointer.Y+12;
            return FMargin(FMath::Clamp(X,12.,FMath::Max(12.,Bounds.X-12-Size.X)),FMath::Clamp(Y,12.,FMath::Max(12.,Bounds.Y-12-Size.Y)),0,0);
        })[SNew(SBox).Visibility_Lambda([this] {
            return bWorldPointer && !HoverText.IsEmpty() && (bHoverShortcut || FPlatformTime::Seconds()-HoverSince >= .2)
                ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
        })[HoverCard.ToSharedRef()]]
        + SConstraintCanvas::Slot().Anchors(FAnchors(0,0)).Alignment(FVector2D(.5,.5)).AutoSize(true)
        .Offset_Lambda([this]{return FMargin(WorldPointer.X,WorldPointer.Y,0,0);})
        [SNew(SBox).Visibility_Lambda([this]{return bWorldPointer && !bHoverShortcut && Attack && Attack->IsAttackMode() ?
            EVisibility::HitTestInvisible : EVisibility::Collapsed;})[SNew(SAttackRing).Attack(Attack)]];
}

// Serialize only facts that can change the meaning of a prepared shortcut. Exclude position,
// interpolation and time remaining. The server still checks the signed selection on commit.
FString AOpenLegendPlayer::PrimaryMeaning(const FObject& Body) const
{
    if (!Body || !Session()) return {};
    const auto View=Session()->GetView(), PlayerView=Object(View,TEXT("player"));
    TArray<TSharedPtr<FJsonValue>> Fields;
    const auto Add=[&Fields](const FObject& Row,std::initializer_list<const TCHAR*> Names)
    {
        for (const auto* Key : Names)
        {
            const auto Value=Row ? Row->TryGetField(Key) : nullptr;
            Fields.Add(Value ? Value : MakeShared<FJsonValueNull>());
        }
    };
    Add(Body,{TEXT("id"),TEXT("kind"),TEXT("bodyReference"),TEXT("contextActionRevision"),TEXT("bodyState"),TEXT("bodyRevision"),
        TEXT("health"),TEXT("quantity"),TEXT("actionRevision"),TEXT("canTalk"),TEXT("status")});
    for (const auto* Key : {TEXT("storage"),TEXT("assembly"),TEXT("trade")}) Add(Object(Body,Key),{TEXT("revision")});
    for (const auto& Entry : Array(Body,TEXT("controls"))) Add(Record(Entry),{TEXT("id"),TEXT("command"),TEXT("enabled")});
    for (const auto& Entry : Array(Body,TEXT("statusEffects"))) Add(Record(Entry),{TEXT("id")});
    Add(View,{TEXT("worldId"),TEXT("saveTimeline")});
    Add(PlayerView,{TEXT("id"),TEXT("life"),TEXT("alive"),TEXT("participation"),TEXT("canUseInventory"),TEXT("inventoryRevision"),TEXT("statusEffects")});
    Add(Object(PlayerView,TEXT("equippedTargetItem")),{TEXT("id")});
    Add(Object(PlayerView,TEXT("action")),{TEXT("id")});
    Add(Object(View,TEXT("clock")),{TEXT("paused")});
    Add(Object(View,TEXT("access")),{TEXT("scope"),TEXT("controlling")});
    FString Key;
    FJsonSerializer::Serialize(Fields,TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Key));
    return Key;
}

void AOpenLegendPlayer::ResetWorldHover()
{
    bWorldPointer=false;
    if (HoverId.IsEmpty()) return;
    if (Scene) { Scene->SetHoveredContact({}); Scene->SetHoveredScenery({}); }
    ++HoverGeneration;
    bPreviewPainted=false;
    HoverId.Reset(); HoverMeaning.Reset(); HoverAction.Reset(); HoverBinding.Reset(); HoverBody.Reset();
    HoverText=FText::GetEmpty(); bHoverShortcut=false;
}

bool AOpenLegendPlayer::IsPointerOverWorld() const
{
    const auto* Client = GetWorld() ? GetWorld()->GetGameViewport() : nullptr;
    // On opening or returning to a window Slate can have a cursor position before it has a hovered widget.
    const auto& CursorPath = FSlateApplication::Get().GetCursorUser()->GetLastWidgetsUnderCursor();
    return Client && CursorPath.IsValid() && CursorPath.GetLastWidget().Pin() == Client->GetGameViewportWidget();
}

void AOpenLegendPlayer::UpdateWorldHover()
{
    FVector2D Cursor,Screen;
    if (!Hud || !CanUseWorldControls() || !Steering.CanControl() || OrbitCursor || ContextPopup.IsValid()
        || !IsPointerOverWorld() || !ReadPickCursor(Cursor,Screen))
    { ResetWorldHover(); return; }
    const bool bShowAim = Attack && Attack->ShowsControls();
    const bool bMovedAim = bShowAim && (!LastWorldAimCursor || *LastWorldAimCursor != Cursor);
    const bool bCacheBody = bShowAim && !Attack->HasShotSpread();
    const bool bReadAimBody = bMovedAim && bCacheBody;
    if (bMovedAim) LastWorldAimCursor = Cursor;
    else if (!bShowAim) LastWorldAimCursor.Reset();
    if (!bCacheBody) LastWorldAim.Reset();
    TOptional<FSelectionHit> AimHit;
    if (bReadAimBody)
    {
        FVector RayStart, RayDirection;
        const bool bFitted = Attack->HasPreparedPointStrike() && Scene && Scene->HasFittedCombat()
            && DeprojectScreenPositionToWorld(Cursor.X, Cursor.Y, RayStart, RayDirection);
        AimHit = bFitted ? TraceFittedSelection(Cursor, RayStart, RayDirection) : TraceSelection(Cursor);
        const auto Aim = AimHit ? AimFromHit(*AimHit, Cursor) : TOptional<FOpenLegendAim>{};
        if (Aim) Attack->RememberPreparedPoint(*Aim);
        // Crossing open ground on the way to a button keeps the selected body.
        // A deliberate viewport attack can still aim at a point.
        if (!LastWorldAim || !LastWorldAim->bLiving || (Aim && Aim->bLiving))
            LastWorldAim = Aim;
    }
    WorldPointer=HoverCanvas->GetCachedGeometry().AbsoluteToLocal(Screen);
    bWorldPointer=true;
    const bool Shortcut = !bAttackPointerHeld && PrimaryClickModifier() == EPrimaryClickModifier::Shortcut;
    if (!Shortcut && Attack && Attack->IsAttackMode()) {ResetWorldHover(); bWorldPointer=true; return;}
    const double Now=FPlatformTime::Seconds();
    if (HoverCard && !HoverId.IsEmpty())
    {
        const float Alpha=Shortcut || IsGlassMotionReduced() ? 1.f : FMath::Clamp(float((Now-HoverSince-.2)/.08),0.f,1.f);
        if (HoverCard->GetRenderOpacity()!=Alpha) HoverCard->SetRenderOpacity(Alpha);
        if (Alpha>0 && Scene) { Scene->SetHoveredContact(HoverId); Scene->SetHoveredScenery(HoverId); }
    }
    if (Now<NextHover && Shortcut==bLastHoverModifier) return;
    bLastHoverModifier=Shortcut;
    NextHover=Now+.08;
    const auto Hit=bReadAimBody ? MoveTemp(AimHit) : TraceSelection(Cursor);
    const auto Body=Hit && !Hit->Contact.IsEmpty() ? Scene->CurrentContact(Hit->Contact) : nullptr;
    if (!Body)
    {
        const FString Standing=Hit && !Shortcut ? Hit->Scenery : FString();
        if (Standing.IsEmpty() || !SameWireText(Standing,HoverId)) ResetWorldHover();
        if (Standing.IsEmpty()) return;
        bWorldPointer=true;
        if (HoverId.IsEmpty()) {HoverId=Standing; HoverSince=Now;}
        HoverText=FText::FromString(Scene->SceneryName(Standing));
        return;
    }
    const FString Meaning=Shortcut ? PrimaryMeaning(Body) : FString();
    if (SameWireText(Hit->Contact,HoverId) && SameWireText(Meaning,HoverMeaning) && Shortcut==bHoverShortcut)
    {
        if (!Shortcut && HoverBody.Pin()!=Body) HoverText=FText::FromString(HoverWords(Body,nullptr,{}));
        HoverBody=Body;
        return;
    }
    ++HoverGeneration;
    if (!SameWireText(Hit->Contact,HoverId))
    {
        HoverSince=Now;
        Scene->SetHoveredContact({});
        Scene->SetHoveredScenery({});
    }
    HoverId=Hit->Contact; HoverMeaning=Meaning; bHoverShortcut=Shortcut; HoverBody=Body;
    HoverAction.Reset(); HoverBinding.Reset(); bPreviewPainted=false;
    HoverText=FText::FromString(HoverWords(Body,nullptr,Shortcut ? TEXT("Checking action…") : TEXT("")));
    if (!Shortcut) return;
    const uint64 Generation=HoverGeneration;
    auto Payload=MakeShared<FJsonObject>(); Payload->SetStringField(TEXT("targetId"),HoverId);
    const auto Result=[Weak=TWeakObjectPtr(this),Generation](int32 Status,FObject Response)
    {
        auto* Self=Weak.Get();
        if (!Self || Generation!=Self->HoverGeneration || !Self->Scene || !Self->bWorldPointer) return;
        const auto Body=Self->Scene->CurrentContact(Self->HoverId);
        if (!Body || !SameWireText(Self->HoverMeaning,Self->PrimaryMeaning(Body))) return;
        const auto Catalogue=Object(Response,TEXT("catalogue"));
        const auto Binding=Object(Catalogue,TEXT("primaryAction"));
        const FString Id=String(Catalogue,TEXT("defaultActionId"));
        if (Status==200 && Bool(Response,TEXT("ok")) && Binding && SameWireText(String(Binding,TEXT("targetId")),Self->HoverId)
            && SameWireText(String(Binding,TEXT("actionId")),Id))
            for (const auto& Entry : Array(Catalogue,TEXT("actions")))
            {
                const auto Row=Record(Entry);
                if (SameWireText(String(Row,TEXT("id")),Id)) {Self->HoverAction=Row; Self->HoverBinding=Binding; break;}
            }
        Self->HoverText=FText::FromString(HoverWords(Body,Self->HoverAction,TEXT("No primary action is available.")));
    };
    if (!Session()->Read(EOpenLegendRead::Actions,Payload,Result)) Result(0,nullptr);
}

void AOpenLegendPlayer::BeginPrimaryClick(const FVector2D& Cursor)
{
    bShortcutPressed=true; PressedBinding.Reset();
    const auto Hit=TraceSelection(Cursor);
    if (Hit && SameWireText(Hit->Contact,HoverId) && bPreviewPainted && HoverBinding
        && Bool(HoverAction,TEXT("enabled")) && SameWireText(HoverMeaning,PrimaryMeaning(Scene->CurrentContact(HoverId))))
        PressedBinding=HoverBinding;
    else ShowOutcome(TEXT("Wait for the action to appear before clicking."));
}

void AOpenLegendPlayer::EndPrimaryClick(const FSelectionHit* Hit)
{
    if (!PressedBinding || !Hit || PrimaryClickModifier() != EPrimaryClickModifier::Shortcut
        || !SameWireText(Hit->Contact,HoverId) ||
        HoverBinding!=PressedBinding || !SameWireText(HoverMeaning,PrimaryMeaning(Scene->CurrentContact(HoverId)))) return;
    const auto Choice=HoverAction, Binding=PressedBinding;
    ResetWorldHover();
    RunWorldChoice(Choice,Binding);
}
