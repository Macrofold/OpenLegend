#include "OpenLegendInventoryGestures.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendMenuStyle.h"
#include "InputCoreTypes.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

namespace OpenLegend
{
TSharedRef<FInventoryDrag> FInventoryDrag::Start(FObject Item, FString Source, FString SourceLabel, FString Scope,
    TFunction<bool()> Current)
{
    auto Drag = MakeShared<FInventoryDrag>();
    Drag->Item = MoveTemp(Item);
    Drag->Source = MoveTemp(Source);
    Drag->SourceLabel = MoveTemp(SourceLabel);
    Drag->Scope = MoveTemp(Scope);
    Drag->Current = MoveTemp(Current);
    Drag->Construct();
    return Drag;
}

TSharedPtr<SWidget> FInventoryDrag::GetDefaultDecorator() const
{
    return SNew(SBorder).BorderImage(&FMenuStyle::Get().Hud).Padding(6)[
        SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(String(Item, TEXT("name"))))];
}

FReply SInventoryTile::OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event)
{
    auto Reply = SButton::OnMouseButtonDown(Geometry, Event);
    if (Begin && Event.GetEffectingButton() == EKeys::LeftMouseButton)
        Reply.DetectDrag(SharedThis(this), EKeys::LeftMouseButton);
    return Reply;
}

FReply SInventoryTile::OnDragDetected(const FGeometry&, const FPointerEvent&)
{
    if (const auto Drag = Begin ? Begin() : nullptr)
    {
        Drag->Origin = SharedThis(this);
        return FReply::Handled().BeginDragDrop(Drag.ToSharedRef());
    }
    return FReply::Unhandled();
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
        ChildSlot[SAssignNew(Rows, SVerticalBox)];
        ShowButton(TEXT("Find matching stacks"), [this] { Read({}); });
    }
private:
    void ShowButton(const FString& Label, TFunction<void()> Click)
    {
        Rows->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
            .Text(FText::FromString(Label)).IsEnabled_Lambda([this] { return !bPending && Current(); })
            .OnClicked_Lambda([this, Click] { if (!bPending && Current()) Click(); return FReply::Handled(); })];
    }
    void Read(const FString& Cursor)
    {
        if (!Session.IsValid() || !Current() || bPending) return;
        const auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("containerId"), Container);
        Body->SetStringField(TEXT("mergeSourceId"), String(Item, TEXT("id")));
        if (!Cursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), Cursor);
        bPending = Session->Send(TEXT("/api/inventory"), Body,
            [Weak = TWeakPtr<SMatchingStacks>(SharedThis(this))](int32 Code, FObject Page)
            {
                const auto Self = Weak.Pin();
                if (!Self) return;
                Self->bPending = false;
                if (!Self->Current()) return;
                Self->Rows->ClearChildren();
                if (Code != 200 || !Bool(Page, TEXT("ok")))
                {
                    Self->ShowButton(TEXT("Retry matching stacks"), [Weak] { if (auto W = Weak.Pin()) W->Read({}); });
                    return;
                }
                const auto& Items = Array(Page, TEXT("items"));
                if (Items.IsEmpty()) Self->Rows->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(TEXT("No matching stacks on this page.")))];
                for (const auto& Value : Items)
                {
                    const auto Target = Record(Value);
                    if (!Target) continue;
                    Self->ShowButton(TEXT("Merge into ") + String(Target, TEXT("name")) + FString::Printf(TEXT(" × %.0f"),
                        NumberOr(Target, TEXT("quantity"), 0)), [Weak, Target] { if (auto W = Weak.Pin()) W->Select(Target); });
                }
                const auto Next = String(Page, TEXT("next"));
                if (!Next.IsEmpty()) Self->ShowButton(TEXT("More matching stacks"), [Weak, Next] { if (auto W = Weak.Pin()) W->Read(Next); });
            });
    }
    TWeakObjectPtr<UOpenLegendSession> Session;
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
