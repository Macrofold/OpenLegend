#include "OpenLegendInventoryGestures.h"
#include "Framework/Application/SlateApplication.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendMenuStyle.h"
#include "InputCoreTypes.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

namespace OpenLegend
{
TSharedRef<FInventoryDrag> FInventoryDrag::Start(TSharedPtr<FInventoryMove> Source)
{
    auto Drag = MakeShared<FInventoryDrag>();
    Drag->Move = MoveTemp(Source);
    Drag->Construct();
    return Drag;
}

TSharedPtr<SWidget> FInventoryDrag::GetDefaultDecorator() const
{
    // The drag can outlive the source window or the permission to see its contents.
    return SNew(SBorder).BorderImage(&FMenuStyle::Get().Hud).Padding(6)
        .Visibility_Lambda([Source = Move] { return Source->Current() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
        [SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(String(Move->Record, TEXT("name"))))];
}

static bool QuickModifier(const FInputEvent& Event)
{
    return Event.IsShiftDown() && !Event.IsControlDown() && !Event.IsAltDown() && !Event.IsCommandDown();
}

FReply SInventoryTile::OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
    if (Event.GetKey() != EKeys::Enter || !QuickModifier(Event) || !PrepareQuickMove)
        return SButton::OnKeyDown(Geometry, Event);
    if (!Event.IsRepeat()) PrepareQuickMove().ExecuteIfBound();
    return FReply::Handled();
}

FReply SInventoryTile::OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event)
{
    if (Event.GetEffectingButton() != EKeys::LeftMouseButton) return SButton::OnMouseButtonDown(Geometry, Event);
    if (QuickModifier(Event) && PrepareQuickMove)
    {
        // Pin on press, commit on release. Drag detection or capture loss
        // supersedes the click even when the pointer returns to this tile.
        QuickMove = PrepareQuickMove();
        return FReply::Handled().CaptureMouse(SharedThis(this)).SetUserFocus(SharedThis(this), EFocusCause::Mouse)
            .DetectDrag(SharedThis(this), EKeys::LeftMouseButton);
    }
    auto Reply = SButton::OnMouseButtonDown(Geometry, Event);
    if (Begin) Reply.DetectDrag(SharedThis(this), EKeys::LeftMouseButton);
    return Reply;
}

FReply SInventoryTile::OnMouseButtonDoubleClick(const FGeometry& Geometry, const FPointerEvent& Event)
{
    // A fast reply may already have filled the same cell with another item.
    if (QuickModifier(Event) && Event.GetEffectingButton() == EKeys::LeftMouseButton) return FReply::Handled();
    return SButton::OnMouseButtonDoubleClick(Geometry, Event);
}

FReply SInventoryTile::OnMouseButtonUp(const FGeometry& Geometry, const FPointerEvent& Event)
{
    if (Event.GetEffectingButton() != EKeys::LeftMouseButton || !QuickMove.IsBound())
        return SButton::OnMouseButtonUp(Geometry, Event);
    auto Commit = MoveTemp(QuickMove);
    if (HasMouseCapture() && Geometry.IsUnderLocation(Event.GetScreenSpacePosition())) Commit.ExecuteIfBound();
    return FReply::Handled().ReleaseMouseCapture();
}

void SInventoryTile::OnMouseCaptureLost(const FCaptureLostEvent& Event)
{
    QuickMove.Unbind();
    SButton::OnMouseCaptureLost(Event);
}

FReply SInventoryTile::OnDragDetected(const FGeometry&, const FPointerEvent&)
{
    QuickMove.Unbind();
    if (const auto Source = Begin ? Begin() : nullptr)
    {
        return FReply::Handled().BeginDragDrop(FInventoryDrag::Start(Source));
    }
    return FReply::Handled().ReleaseMouseCapture();
}

namespace
{
class SMatchingStacks final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SMatchingStacks) {} SLATE_END_ARGS()
    void Construct(const FArguments&, UOpenLegendSession& SessionOwner, FObject Source, FString SourceContainer,
        TFunction<bool()> IsCurrent, TFunction<void(FObject)> OnSelect)
    {
        Session = &SessionOwner;
        Item = MoveTemp(Source);
        Container = MoveTemp(SourceContainer);
        Current = MoveTemp(IsCurrent);
        Select = MoveTemp(OnSelect);
        FindButton = MakeButton(TEXT("Find matching stacks"), [this] { Read({}); });
        ChildSlot[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[FindButton.ToSharedRef()]
            + SVerticalBox::Slot().AutoHeight()[SAssignNew(Rows, SVerticalBox)]];
    }
private:
    TSharedRef<SButton> MakeButton(const FString& Label, TFunction<void()> Click)
    {
        const FText Text = FText::FromString(Label);
        return SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(Text).AccessibleText(Text)
            .IsEnabled_Lambda([this] { return !bPending && Current(); })
            .OnClicked_Lambda([this, Click = MoveTemp(Click)] { if (!bPending && Current()) Click(); return FReply::Handled(); });
    }
    void Read(const FString& Cursor)
    {
        if (!Session.IsValid() || !Current() || bPending) return;
        const auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("containerId"), Container);
        Body->SetStringField(TEXT("mergeSourceId"), String(Item, TEXT("id")));
        if (!Cursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), Cursor);
        bPending = Session->Read(EOpenLegendRead::Inventory, Body,
            [Weak = TWeakPtr<SMatchingStacks>(SharedThis(this))](int32 Code, FObject Page)
            {
                const auto Self = Weak.Pin();
                if (!Self) return;
                Self->bPending = false;
                if (!Self->Current()) return;
                auto& Results = *Self->Rows;
                // The initiating button survives result updates. If this was a page
                // change, recover focus only when it was on a row being removed.
                const bool bRestoreFocus = Results.HasFocusedDescendants();
                Results.ClearChildren();
                if (bRestoreFocus)
                    FSlateApplication::Get().SetKeyboardFocus(Self->FindButton, EFocusCause::Navigation);
                if (Code != 200 || !Bool(Page, TEXT("ok")))
                {
                    Results.AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                        .Text(FText::FromString(TEXT("Could not check for matching stacks.")))];
                    return;
                }
                const auto& Items = Array(Page, TEXT("items"));
                if (Items.IsEmpty()) Results.AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(TEXT("No matching stacks on this page.")))];
                for (const auto& Value : Items)
                {
                    const auto Target = Record(Value);
                    if (!Target) continue;
                    const FString Label = TEXT("Merge into ") + String(Target, TEXT("name"))
                        + FString::Printf(TEXT(" × %.0f"), NumberOr(Target, TEXT("quantity"), 0));
                    Results.AddSlot().AutoHeight()[Self->MakeButton(Label, [Weak, Target] { if (auto W = Weak.Pin()) W->Select(Target); })];
                }
                const auto Next = String(Page, TEXT("next"));
                if (!Next.IsEmpty()) Results.AddSlot().AutoHeight()[Self->MakeButton(TEXT("More matching stacks"),
                    [Weak, Next] { if (auto W = Weak.Pin()) W->Read(Next); })];
            });
    }
    TWeakObjectPtr<UOpenLegendSession> Session;
    TSharedPtr<SButton> FindButton;
    TSharedPtr<SVerticalBox> Rows;
    FObject Item;
    FString Container;
    TFunction<bool()> Current;
    TFunction<void(FObject)> Select;
    bool bPending = false;
};
}

TSharedRef<SWidget> MakeMatchingStacks(UOpenLegendSession& Session, FObject Item, const FString& Container,
    TFunction<bool()> Current, TFunction<void(FObject)> Select)
{
    return SNew(SMatchingStacks, Session, Item, Container, MoveTemp(Current), MoveTemp(Select));
}
}
