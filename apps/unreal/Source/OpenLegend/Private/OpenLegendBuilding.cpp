#include "OpenLegendPlayer.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

namespace
{
TSharedRef<STextBlock> BuildText(const FString& Text, bool bMuted = false)
{
    const auto& Style = FMenuStyle::Get();
    return SNew(STextBlock).Font(Style.Body(10.5f)).ColorAndOpacity(bMuted ? Style.Muted : Style.Ink)
        .Text(FText::FromString(Text)).AutoWrapText(true).LineHeightPercentage(1.15f);
}

bool IsBuildingPaused(const UOpenLegendSession* Session)
{
    return Session && Bool(Object(Session->GetView(), TEXT("clock")), TEXT("paused"));
}
}

TSharedRef<SWidget> AOpenLegendPlayer::BuildConstructionPanel()
{
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(BoundaryBuildChoices, SVerticalBox)]
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(BuildChoices, SVerticalBox)];
}

void AOpenLegendPlayer::ReadBuildChoices()
{
    const uint64 Generation = ++BuildRequest;
    BuildDefinition.Reset();
    const auto View = Session() ? Session()->GetView() : nullptr;
    const FString Scope = String(Object(View, TEXT("access")), TEXT("scope"));
    const FString Timeline = String(View, TEXT("saveTimeline"));
    const bool bRetain = SameWireText(Scope, BuildScope) && SameWireText(Timeline, BuildTimeline)
        && BuildChoices->NumSlots() > 0;
    if (!bRetain)
    {
        BuildChoices->ClearChildren();
        BuildChoices->AddSlot().AutoHeight().Padding(0, 12)[BuildText(TEXT("Reading building choices…"), true)];
    }
    BuildScope = Scope;
    BuildTimeline = Timeline;
    ReadBoundaryBuildChoices();
    const auto Weak = TWeakObjectPtr<AOpenLegendPlayer>(this);
    const auto ShowFailure = [Weak, Generation] {
        if (auto* Player = Weak.Get(); Player && Player->BuildReadIsCurrent(Generation))
        {
            Player->BuildChoices->ClearChildren();
            Player->BuildChoices->AddSlot().AutoHeight().Padding(0, 8)[BuildText(TEXT("Building choices could not be read."))];
            Player->BuildChoices->AddSlot().AutoHeight().HAlign(HAlign_Left)[SNew(SMenuCrestButton)
                .Text(FText::FromString(TEXT("Try again"))).OnClicked_Lambda([Weak] {
                    if (auto* Owner = Weak.Get()) Owner->ReadBuildChoices();
                    return FReply::Handled();
                })];
        }
    };
    const bool bStarted = Session() && Session()->Read(TEXT("/api/construction/hearths"), [Weak, Generation, ShowFailure](int32 Code, FObject Result)
    {
        auto* Owner = Weak.Get();
        if (!Owner || !Owner->BuildReadIsCurrent(Generation)) return;
        if (Code != 200 || !Result) { ShowFailure(); return; }
        Owner->BuildChoices->ClearChildren();
        const auto& Style = FMenuStyle::Get();
        const bool bAuthorized = Bool(Result, TEXT("authorized"));
        const auto& Available = Array(Result, TEXT("choices"));
        if (Available.IsEmpty() && String(Result, TEXT("boundaryLabel")).IsEmpty())
            Owner->BuildChoices->AddSlot().AutoHeight()[BuildText(TEXT("No building plans are available here."))];
        for (const auto& Row : Available)
        {
            const auto Choice = Record(Row);
            const auto Definition = Object(Choice, TEXT("definition"));
            if (!Definition) continue;
            const auto PlanName = String(Choice, TEXT("name"));
            const auto ActionLabel = String(Choice, TEXT("actionLabel"));
            const auto Description = String(Choice, TEXT("description"));
            const auto Help = String(Choice, TEXT("help"));
            const auto Glyph = String(Choice, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
            const auto Requirements = FText::Format(FText::FromString(TEXT("{0} × {1}. {2} seconds of work, plus walking.")),
                FText::AsNumber(NumberOr(Choice, TEXT("inputQuantity"), 0)), FText::FromString(String(Choice, TEXT("inputName"))),
                FText::AsNumber(NumberOr(Choice, TEXT("workSeconds"), 0))).ToString();
            const auto CanPick = [Weak, Generation, bAuthorized] {
                const auto* Player = Weak.Get();
                return Player && Player->BuildReadIsCurrent(Generation) && Player->CanSubmitCommand()
                    && bAuthorized && !IsBuildingPaused(Player->Session());
            };
            const auto Choose = SNew(SMenuCrestButton).Text(FText::FromString(TEXT("Choose a place")))
                .OnClicked_Lambda([Weak, Definition, ActionLabel, CanPick] {
                    if (auto* Player = Weak.Get(); Player && CanPick() && Player->ShowMenu(EOpenLegendMenuPage::Closed))
                    {
                        Player->BuildDefinition = Definition;
                        Player->BuildAction = ActionLabel;
                        Player->bPickingBuildSite = true;
                        Player->Outcome = TEXT("Click a spot on the ground. Escape cancels.");
                    }
                    return FReply::Handled();
                });
            Choose->SetEnabled(TAttribute<bool>::CreateLambda(CanPick));
            Owner->BuildChoices->AddSlot().AutoHeight().Padding(0, 6, 0, 12)[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[SNew(SBox)
                        .WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(*Glyph))]]
                    + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Font(Style.Eyebrow(10.5f)).ColorAndOpacity(Style.Ink)
                        .Text(FText::FromString(PlanName)).AutoWrapText(true)]]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[BuildText(Description)]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[BuildText(Requirements)]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 14)[BuildText(Help)]
                + SVerticalBox::Slot().AutoHeight()[SNew(SBox).MinDesiredHeight(36)[Choose]]];
        }
        if (!bAuthorized)
        {
            const auto Reason = String(Result, TEXT("reason"));
            if (!Reason.IsEmpty()) Owner->BuildChoices->AddSlot().AutoHeight()[BuildText(Reason, true)];
        }
        Owner->BuildChoices->AddSlot().AutoHeight()[SNew(SBox).Visibility_Lambda([Weak] {
            return Weak.IsValid() && IsBuildingPaused(Weak->Session()) ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
        })[BuildText(TEXT("Resume the world to choose a place or start work."), true)]];
    });
    if (!bStarted) ShowFailure();
}

bool AOpenLegendPlayer::BuildOwnsCurrentView() const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    return View && MenuPage == EOpenLegendMenuPage::Building
        && BuildTimeline.Equals(String(View, TEXT("saveTimeline")), ESearchCase::CaseSensitive)
        && BuildScope.Equals(String(Object(View, TEXT("access")), TEXT("scope")), ESearchCase::CaseSensitive);
}

bool AOpenLegendPlayer::BuildReadIsCurrent(uint64 Request) const
{
    return Request == BuildRequest && BuildOwnsCurrentView();
}

void AOpenLegendPlayer::ReviewBuildSite(const FVector& Position, const FString& Support)
{
    bPickingBuildSite = false;
    if (ReviewBoundaryBuildSite(Position, Support)) return;
    if (!BuildDefinition || !Session() || !CanSubmitCommand()) return;
    auto Definition = BuildDefinition;
    const FString Label = BuildAction;
    const FString Scope = BuildScope, Timeline = BuildTimeline;
    if (!ShowMenu(EOpenLegendMenuPage::Building) || !SameWireText(Scope, BuildScope) || !SameWireText(Timeline, BuildTimeline)) return;
    // Cancel the catalogue read from opening Building. This selection now owns the visible page.
    const uint64 Request = ++BuildRequest;
    auto Plan = MakeShared<FJsonObject>();
    auto Point = EncodePoint(Position);
    Point->SetStringField(TEXT("surfaceId"), Support);
    Plan->SetObjectField(TEXT("definition"), MakeShared<FJsonObject>(*Definition));
    Plan->SetObjectField(TEXT("site"), Point);
    TWeakObjectPtr<AOpenLegendPlayer> Weak(this);
    BuildChoices->ClearChildren();
    BuildChoices->AddSlot().AutoHeight().Padding(0, 8)[BuildText(TEXT("Checking this place…"), true)];
    const auto ShowReview = [Weak, Request, Plan, Label, Definition](int32 Code, FObject Result)
    {
        auto* Owner = Weak.Get();
        if (!Owner || !Owner->BuildReadIsCurrent(Request)) return;
        const auto& Style = FMenuStyle::Get();
        Owner->BuildChoices->ClearChildren();
        const bool bAccepted = Code == 200 && Bool(Result, TEXT("ok"));
        const auto Message = String(Result, TEXT("message"));
        const auto Materials = Object(Result, TEXT("materialReview"));
        const auto ReviewDigest = String(Materials, TEXT("digest"));
        const auto& Claimed = Array(Materials, TEXT("materials"));
        bool bCanReviewClaims = !Materials || (!Claimed.IsEmpty() && !ReviewDigest.IsEmpty());
        Owner->BuildChoices->AddSlot().AutoHeight().Padding(0, 4, 0, 10)[SNew(STextBlock)
            .Font(Style.Title(15)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
            .Text(FText::FromString(bAccepted ? TEXT("Ready to build") : TEXT("This place could not be used")))];
        if (!Message.IsEmpty()) Owner->BuildChoices->AddSlot().AutoHeight().Padding(0, 0, 0, 14)[BuildText(Message)];
        for (const auto& Entry : Claimed)
        {
            const auto Material = Record(Entry);
            const auto Name = String(Material, TEXT("name"));
            const auto Source = String(Material, TEXT("source"));
            const auto Concern = String(Material, TEXT("concern"));
            if (Name.IsEmpty() || Concern.IsEmpty())
            {
                bCanReviewClaims = false;
                continue;
            }
            const auto Details = FText::AsNumber(NumberOr(Material, TEXT("quantity"), 0.)).ToString()
                + TEXT(" × ") + Name + (Source.IsEmpty() ? FString() : TEXT(" · ") + Source);
            Owner->BuildChoices->AddSlot().AutoHeight()[BuildText(Details)];
            Owner->BuildChoices->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[BuildText(Concern)];
        }
        if (bAccepted && !bCanReviewClaims)
            Owner->BuildChoices->AddSlot().AutoHeight()[BuildText(TEXT("Could not review the materials for this work."))];
        if (bAccepted && bCanReviewClaims)
            Owner->BuildChoices->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[SNew(SBox).MinDesiredHeight(36)
                [SNew(SButton).ButtonStyle(&Style.Primary).TextStyle(&Style.ControlLabel).Text(FText::FromString(Label))
                .IsEnabled_Lambda([Weak, Request] {
                    const auto* Player = Weak.Get();
                    return Player && Player->BuildReadIsCurrent(Request) && Player->CanSubmitCommand()
                        && !IsBuildingPaused(Player->Session());
                })
                .OnClicked_Lambda([Weak, Request, Plan, ReviewDigest]
                {
                    if (auto* Player = Weak.Get(); Player && Player->BuildReadIsCurrent(Request) && !IsBuildingPaused(Player->Session()))
                    {
                        auto Command = MakeShared<FJsonObject>();
                        Command->SetStringField(TEXT("type"), TEXT("place-hearth"));
                        auto Reviewed = MakeShared<FJsonObject>(*Plan);
                        if (!ReviewDigest.IsEmpty()) Reviewed->SetStringField(TEXT("reviewDigest"), ReviewDigest);
                        Command->SetObjectField(TEXT("hearthPlan"), Reviewed);
                        if (Player->SubmitCommand(Command)) Player->ShowMenu(EOpenLegendMenuPage::Closed);
                    }
                    return FReply::Handled();
                })]];
        Owner->BuildChoices->AddSlot().AutoHeight()[SNew(SBox).MinDesiredHeight(32)
            [SNew(SButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.ControlLabel).Text(FText::FromString(TEXT("Choose another place")))
            .IsEnabled_Lambda([Weak, Request] {
                const auto* Player = Weak.Get();
                return Player && Player->BuildReadIsCurrent(Request) && Player->CanSubmitCommand()
                    && !IsBuildingPaused(Player->Session());
            }).OnClicked_Lambda([Weak, Request, Definition, Label] {
                if (auto* Player = Weak.Get(); Player && Player->BuildReadIsCurrent(Request) && Player->ShowMenu(EOpenLegendMenuPage::Closed))
                {
                    Player->BuildDefinition = Definition;
                    Player->BuildAction = Label;
                    Player->bPickingBuildSite = true;
                    Player->Outcome = TEXT("Click a spot on the ground. Escape cancels.");
                }
                return FReply::Handled();
            })]];
    };
    if (!Session()->Send(TEXT("/api/construction/hearth-preview"), Plan, ShowReview)) ShowReview(0, nullptr);
}
