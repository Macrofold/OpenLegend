#include "OpenLegendReading.h"
#include "OpenLegendNotes.h"
#include "OpenLegendPlaces.h"
#include "OpenLegendMap.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendMenuPage.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendSettings.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "Layout/WidgetPath.h"
#include "Types/NavigationMetaData.h"
#include "OpenLegendGlass.h"
#include "OpenLegendInventoryGestures.h"
#include "Widgets/Layout/SResponsiveGridPanel.h"
#include "Widgets/SOverlay.h"
#include "OpenLegendArt.h"

#include "Net/OpenLegendSession.h"
#include "Net/OpenLegendWire.h"
#include "OpenLegendJson.h"
#include "Containers/StaticArray.h"
#include "HAL/PlatformTime.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "OpenLegendChoice.h"
#include "OpenLegendDisclosure.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Brushes/SlateColorBrush.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SMenuAnchor.h"
#include "OpenLegendInventoryAmount.h"
#include "Widgets/Input/SSpinBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

#include <initializer_list>

namespace
{
using namespace OpenLegend;

enum class EReading { Closed, Character, Skills, Inventory, Events, Journal, Memories, Plans, Notes, People, Places, Map, ObjectHistory, Activity };
enum class ECharacterSection { Condition, Attributes, Mind };

bool SameReadFields(const FObject& First, const FObject& Second, std::initializer_list<const TCHAR*> Fields)
{
    if (First == Second) return true;
    if (!First || !Second) return false;
    for (const TCHAR* Field : Fields)
    {
        const auto A = First->TryGetField(Field);
        const auto B = Second->TryGetField(Field);
        if (A != B && (!A || !B || *A != *B)) return false;
    }
    return true;
}

const TArray<FMenuChoice>& EventCategories()
{
    static const TArray<FMenuChoice> Options{{TEXT(""), TEXT("All events")}, {TEXT("speech"), TEXT("Speech")},
        {TEXT("actions"), TEXT("Actions")}, {TEXT("conflict"), TEXT("Conflict")},
        {TEXT("body"), TEXT("Body")}, {TEXT("observations"), TEXT("Observations")}};
    return Options;
}

struct FReadKey
{
    FString Scope;
    FString Timeline;
    FString Actor;
    FString Epoch;
    FString Revision;
    FString Disclosure;
    FString Action, Support;
    TSharedPtr<FJsonValue> Stock;
    double Custody = -1.;
    TStaticArray<double, 3> Details{-1.0, -1.0, -1.0};
    bool bCanUseInventory = false;
    bool bItemArt = false;
    bool bPaused = false;

    bool SameOwner(const FReadKey& Other) const
    {
        return Scope.Equals(Other.Scope, ESearchCase::CaseSensitive)
            && Timeline.Equals(Other.Timeline, ESearchCase::CaseSensitive) && SameWireText(Actor, Other.Actor);
    }

    bool operator==(const FReadKey& Other) const
    {
        return SameOwner(Other) && Epoch.Equals(Other.Epoch, ESearchCase::CaseSensitive)
            && Revision.Equals(Other.Revision, ESearchCase::CaseSensitive)
            && Disclosure.Equals(Other.Disclosure, ESearchCase::CaseSensitive) && Details == Other.Details && Custody == Other.Custody
            && SameWireText(Action, Other.Action) && SameWireText(Support, Other.Support) && Stock == Other.Stock
            && bCanUseInventory == Other.bCanUseInventory && bItemArt == Other.bItemArt && bPaused == Other.bPaused;
    }
};

struct FJournalDraftOwner
{
    FString Scope, World, Timeline, Actor;

    bool IsValid() const
    {
        return !Scope.IsEmpty() && !World.IsEmpty() && !Timeline.IsEmpty() && !Actor.IsEmpty();
    }

    bool operator==(const FJournalDraftOwner& Other) const
    {
        return SameWireText(Scope, Other.Scope) && SameWireText(World, Other.World)
            && SameWireText(Timeline, Other.Timeline) && SameWireText(Actor, Other.Actor);
    }
};

FString InventoryLoad(const FObject& Container)
{
    double Load, Capacity;
    return Number(Container, TEXT("load"), Load) && Number(Container, TEXT("capacity"), Capacity)
        ? FString::Printf(TEXT("Load %s / %s"), *FText::AsNumber(Load).ToString(), *FText::AsNumber(Capacity).ToString())
        : FString();
}

// Drag, Move and matching-stack choices all go through the same revision-checked inventory command.
TSharedPtr<FJsonObject> ArrangeItem(const FObject& Item, const FString& TargetId, uint64 TargetRevision,
    uint64 Quantity, bool bMerge, bool bWorldStorage = false)
{
    uint64 ItemRevision, Placement;
    if (!Item || !Quantity || TargetId.IsEmpty() || !OpenLegendWire::ReadRevision(*Item, TEXT("revision"), ItemRevision)
        || !OpenLegendWire::ReadRevision(*Item, TEXT("placementRevision"), Placement)) return nullptr;
    const auto Command = MakeShared<FJsonObject>();
    Command->SetStringField(TEXT("type"), bMerge ? TEXT("merge-item") : TEXT("transfer-item"));
    Command->SetStringField(TEXT("itemId"), String(Item, TEXT("id")));
    Command->SetStringField(TEXT("targetId"), TargetId);
    Command->SetNumberField(TEXT("quantity"), Quantity);
    Command->SetNumberField(TEXT("expectedRevision"), ItemRevision);
    Command->SetNumberField(TEXT("placementRevision"), Placement);
    Command->SetNumberField(TEXT("targetRevision"), TargetRevision);
    if (const auto Bag = Object(Item, TEXT("container")); Bag && !bWorldStorage)
    {
        uint64 Contents;
        if (!OpenLegendWire::ReadRevision(*Bag, TEXT("revision"), Contents)) return nullptr;
        Command->SetNumberField(TEXT("expectedContentsRevision"), Contents);
    }
    const auto Group = Object(Item, TEXT("group"));
    if (!bMerge && Group) Command->SetStringField(TEXT("inventoryGroup"), String(Group, TEXT("token")));
    return Command;
}

bool ContainsMovingBag(const FInventoryMove& Move, const FObject& Destination)
{
    return Object(Move.Record, TEXT("container")) && Array(Destination, TEXT("breadcrumbs")).ContainsByPredicate(
        [&Move](const auto& Entry) { return SameWireText(String(Record(Entry), TEXT("id")), Move.Item); });
}

// One explicitly opened, scoped destination read. Rust supplies each exact
// container revision and still validates capacity, access and ancestry at commit.
class SOpenLegendCarriedMove final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendCarriedMove) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(TSharedPtr<FInventoryMove>, Move)
        SLATE_ARGUMENT(TFunction<bool()>, CanSubmit)
        SLATE_ARGUMENT(TFunction<void(TSharedPtr<FJsonObject>)>, Submit)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        Move = Args._Move;
        CanSubmit = Args._CanSubmit;
        Submit = Args._Submit;
        ChildSlot[
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[
                SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this] { return Status; }).AutoWrapText(true)]
            + SVerticalBox::Slot().AutoHeight()[SAssignNew(Rows, SVerticalBox)]];
    }

    void Start(bool bHasOpenDestinations)
    {
        if (!bHasOpenDestinations) Read(Move->Actor);
        else Button(TEXT("Browse carried bags…"), [this] { Read(Move->Actor); });
    }

private:
    void Read(const FString& Container, const FString& Cursor = {})
    {
        auto* Owner = Session.Get();
        if (!Owner || bLoading || !CanSubmit()) return;
        Rows->ClearChildren();
        Status = FText::FromString(TEXT("Opening inventory…"));
        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("containerId"), Container);
        Body->SetStringField(TEXT("filter"), TEXT("containers"));
        if (!Cursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), Cursor);
        bLoading = Owner->Read(EOpenLegendRead::Inventory, Body,
            [Weak = TWeakPtr<SOpenLegendCarriedMove>(SharedThis(this)), Container](int32 Code, FObject Result)
        {
            if (const auto Self = Weak.Pin()) Self->Finish(Code, Result, Container);
        });
        if (!bLoading) Status = FText::FromString(TEXT("Could not open this container."));
    }

    void Finish(int32 Code, const FObject& Result, const FString& Container)
    {
        bLoading = false;
        if (!Session.IsValid() || !CanSubmit())
        {
            Status = FText::FromString(TEXT("Choose where to move this item again."));
            return;
        }
        const auto Target = Object(Result, TEXT("container"));
        const auto& Path = Array(Result, TEXT("breadcrumbs"));
        uint64 Revision = 0;
        if (Code != 200 || !Bool(Result, TEXT("ok")) || !Target
            || !String(Target, TEXT("id")).Equals(Container, ESearchCase::CaseSensitive)
            || Path.IsEmpty() || !String(Record(Path[0]), TEXT("id")).Equals(Move->Actor, ESearchCase::CaseSensitive)
            || NumberOr(Record(Path[0]), TEXT("revision"), -1.) != NumberOr(Object(Session->GetView(), TEXT("player")), TEXT("inventoryRevision"), -2.)
            || !OpenLegendWire::ReadRevision(*Target, TEXT("revision"), Revision))
        {
            const FString Message = String(Result, TEXT("message"));
            Status = FText::FromString(Message.IsEmpty() ? TEXT("Could not open this container.") : Message);
            return;
        }
        if (ContainsMovingBag(*Move, Result))
        {
            Status = FText::FromString(TEXT("Choose a different container."));
            return;
        }
        Status = FText::FromString(Container.Equals(Move->Actor, ESearchCase::CaseSensitive)
            ? TEXT("Your belongings") : String(Target, TEXT("name")));
        if (const auto Load = InventoryLoad(Target); !Load.IsEmpty())
            Rows->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Load))];
        if (Path.Num() > 1)
        {
            const FString Parent = String(Record(Path[Path.Num() - 2]), TEXT("id"));
            if (!Parent.IsEmpty()) Button(TEXT("Back"), [this, Parent] { Read(Parent); });
        }
        for (const auto& Entry : Array(Result, TEXT("items")))
        {
            const auto Bag = Record(Entry);
            const FString Id = String(Bag, TEXT("id"));
            const FString Name = String(Bag, TEXT("name"));
            if (!Id.IsEmpty() && !Id.Equals(Move->Item, ESearchCase::CaseSensitive)
                && !Name.IsEmpty() && Object(Bag, TEXT("container")))
                Button(TEXT("Open ") + Name, [this, Id] { Read(Id); });
        }
        const FString Next = String(Result, TEXT("next"));
        if (!Next.IsEmpty()) Button(TEXT("More bags"), [this, Container, Next] { Read(Container, Next); });
        if (Container.Equals(Move->Source, ESearchCase::CaseSensitive)) return;

        TSharedPtr<SInventoryAmount> Amount;
        if (Move->Available > 1 && Bool(Move->Record, TEXT("divisible")))
        {
            Rows->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Amount to move")))];
            Rows->AddSlot().AutoHeight()[
                SAssignNew(Amount, SInventoryAmount).Maximum(Move->Available)];
        }
        Button(TEXT("Move here"), [this, Container, Revision, Amount] {
            const auto Quantity = Amount ? Amount->GetAmount() : TOptional<uint64>(Move->Available);
            if (!Quantity) return;
            auto Command = ArrangeItem(Move->Record, Container, Revision, *Quantity, false, Move->bWorldStorage);
            if (!Command) { Status = FText::FromString(TEXT("This item changed. Open its details again.")); return; }
            // The existing command owner retains this operation for receipt recovery.
            Submit(MoveTemp(Command));
        }, Amount);
    }

    void Button(const FString& Label, TFunction<void()> Action, TSharedPtr<SInventoryAmount> Amount = nullptr)
    {
        const auto Enabled = [this, Amount] { return !bLoading && CanSubmit() && (!Amount || Amount->GetAmount().IsSet()); };
        Rows->AddSlot().AutoHeight()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Label))
            .IsEnabled_Lambda(Enabled)
            .OnClicked_Lambda([Enabled, Action = MoveTemp(Action)] {
                if (Enabled()) Action();
                return FReply::Handled();
            })];
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    TSharedPtr<FInventoryMove> Move;
    TFunction<bool()> CanSubmit;
    TFunction<void(TSharedPtr<FJsonObject>)> Submit;
    TSharedPtr<SVerticalBox> Rows;
    FText Status;
    bool bLoading = false;
};

class SInventoryBagWindow final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SInventoryBagWindow) {}
        SLATE_DEFAULT_SLOT(FArguments, Content)
        SLATE_ATTRIBUTE(FText, Title)
        SLATE_ATTRIBUTE(bool, Visible)
        SLATE_ARGUMENT(TFunction<FVector2D()>, WorkspaceBounds)
        SLATE_ARGUMENT(TFunction<double()>, TopInset)
        SLATE_ARGUMENT(TFunction<double()>, BottomInset)
        SLATE_ARGUMENT(int32, Order)
        SLATE_EVENT(FSimpleDelegate, Raise)
        SLATE_EVENT(FSimpleDelegate, Close)
        SLATE_EVENT(FSimpleDelegate, Escape)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Bounds = Args._WorkspaceBounds;
        Inset = Args._TopInset;
        Footer = Args._BottomInset;
        Raise = Args._Raise;
        Dismiss = Args._Escape;
        const auto& Style = FMenuStyle::Get();
        const auto CloseLabel = FText::FromString(TEXT("Close container"));
        const auto WindowOrder = Args._Order;
        Offset = FVector2D(24 * (WindowOrder % 5));
        SetVisibility(TAttribute<EVisibility>::CreateLambda([Shown = Args._Visible] {
            return Shown.Get() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
        }));
        ChildSlot[SNew(SOverlay)
            + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top)
                .Padding(TAttribute<FMargin>::CreateLambda([this] {
                    const auto At = Position();
                    return FMargin(At.X, At.Y, 0, 0);
                }))[SNew(SBox).WidthOverride_Lambda([this] { return FOptionalSize(Extent().X); })
                    .HeightOverride_Lambda([this] { return FOptionalSize(Extent().Y); })
                    [SNew(SJadePane).Padding(16)[SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                                SAssignNew(TitleBar, SBorder).Padding(FMargin(0, 4)).BorderImage(FStyleDefaults::GetNoBrush())
                                .Cursor(TAttribute<TOptional<EMouseCursor::Type>>::CreateLambda([this] {
                                    return TOptional<EMouseCursor::Type>(Compact() ? EMouseCursor::Default : EMouseCursor::CardinalCross);
                                }))[SNew(STextBlock).Font(Style.Title(15)).ColorAndOpacity(Style.Ink).Text(Args._Title)
                                    .OverflowPolicy(ETextOverflowPolicy::Ellipsis)]]
                            + SHorizontalBox::Slot().AutoWidth()[SNew(SBox).WidthOverride(28).HeightOverride(28)
                                [SNew(SButton).ButtonStyle(&Style.Quiet).ContentPadding(0).AccessibleText(CloseLabel)
                                    .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
                                    .HAlign(HAlign_Center).VAlign(VAlign_Center)
                                    .ToolTip(MakeJadeToolTip(CloseLabel)).OnClicked_Lambda([Close = Args._Close] {
                                        Close.ExecuteIfBound(); return FReply::Handled();
                                    })[SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(TEXT("ui-close")))]]]]]
                        + SVerticalBox::Slot().FillHeight(1)[Args._Content.Widget]]]]];
    }

    bool Compact() const { const auto Space = Bounds(); return Space.X < 720 || Space.Y <= 600; }

private:
    FVector2D Extent() const
    {
        const auto Space = Bounds();
        const double AvailableHeight = FMath::Max(1., Space.Y - Inset() - Footer() - 8.);
        if (Compact()) return FVector2D(FMath::Max(1., Space.X - 16.), AvailableHeight);
        return FVector2D(FMath::Clamp(Space.X - 32., 1., 420.), FMath::Min(AvailableHeight, 520.));
    }

    FVector2D Position() const
    {
        if (Compact()) return FVector2D(8, Inset());
        const auto Space = Bounds();
        const auto Size = Extent();
        return FVector2D(FMath::Clamp(Space.X * .5 + 160 + Offset.X, 8., FMath::Max(8., Space.X - Size.X - 8)),
            FMath::Clamp(Inset() + Offset.Y, 8., FMath::Max(8., Space.Y - Size.Y - Footer() - 8)));
    }

    FReply OnPreviewMouseButtonDown(const FGeometry&, const FPointerEvent&) override
    {
        Raise.ExecuteIfBound();
        return FReply::Unhandled();
    }

    void OnFocusChanging(const FWeakWidgetPath& Previous, const FWidgetPath& Next, const FFocusEvent& Event) override
    {
        SCompoundWidget::OnFocusChanging(Previous, Next, Event);
        if (Next.ContainsWidget(this)) Raise.ExecuteIfBound();
    }

    FReply OnPreviewKeyDown(const FGeometry&, const FKeyEvent& Event) override
    {
        if (Event.GetKey() != EKeys::Escape || FSlateApplication::Get().AnyMenusVisible()) return FReply::Unhandled();
        if (!Event.IsRepeat()) Dismiss.ExecuteIfBound();
        return FReply::Handled();
    }

    FReply OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event) override
    {
        if (Compact() || Event.GetEffectingButton() != EKeys::LeftMouseButton
            || !TitleBar->GetCachedGeometry().IsUnderLocation(Event.GetScreenSpacePosition())) return FReply::Unhandled();
        DragStart = Geometry.AbsoluteToLocal(Event.GetScreenSpacePosition());
        Origin = Position();
        return FReply::Handled().CaptureMouse(SharedThis(this));
    }

    FReply OnMouseMove(const FGeometry& Geometry, const FPointerEvent& Event) override
    {
        if (!HasMouseCapture()) return FReply::Unhandled();
        const auto Space = Bounds();
        const auto Size = Extent();
        const auto Next = Origin + Geometry.AbsoluteToLocal(Event.GetScreenSpacePosition()) - DragStart;
        Offset = FVector2D(FMath::Clamp(Next.X, 8., FMath::Max(8., Space.X - Size.X - 8)) - Space.X * .5 - 160,
            FMath::Clamp(Next.Y, 8., FMath::Max(8., Space.Y - Size.Y - Footer() - 8)) - Inset());
        Invalidate(EInvalidateWidgetReason::Layout);
        return FReply::Handled();
    }

    FReply OnMouseButtonUp(const FGeometry&, const FPointerEvent& Event) override
    {
        return HasMouseCapture() && Event.GetEffectingButton() == EKeys::LeftMouseButton
            ? FReply::Handled().ReleaseMouseCapture() : FReply::Unhandled();
    }

    TFunction<FVector2D()> Bounds;
    TFunction<double()> Inset, Footer;
    FSimpleDelegate Raise, Dismiss;
    TSharedPtr<SBorder> TitleBar;
    FVector2D Offset, DragStart, Origin;
};

class SInventoryTransferWindow final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SInventoryTransferWindow) {}
        SLATE_DEFAULT_SLOT(FArguments, Content)
        SLATE_EVENT(FSimpleDelegate, Cancel)
        SLATE_ARGUMENT(TFunction<FVector2D()>, WorkspaceBounds)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Cancel = Args._Cancel;
        const auto Bounds = Args._WorkspaceBounds;
        const auto Navigation = MakeShared<FNavigationMetaData>();
        Navigation->SetNavigationWrap(EUINavigation::Next);
        Navigation->SetNavigationWrap(EUINavigation::Previous);
        SetVisibility(EVisibility::SelfHitTestInvisible);
        static const FSlateColorBrush Scrim(FLinearColor(0, 0, 0, .45f));
        ChildSlot[SNew(SOverlay)
            + SOverlay::Slot()[SNew(SBorder).BorderImage(&Scrim).OnMouseButtonDown_Lambda([](const FGeometry&, const FPointerEvent&) {
                return FReply::Handled();
            })]
            + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(8)[SNew(SBox)
                .WidthOverride_Lambda([Bounds] { return FOptionalSize(FMath::Clamp(Bounds().X - 16., 1., 420.)); })
                .MaxDesiredHeight_Lambda([Bounds] { return FOptionalSize(FMath::Max(1., Bounds().Y - 16.)); })
                [SNew(SJadePane).Padding(24).AddMetaData(Navigation)[SNew(SScrollBox).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)
                    + SScrollBox::Slot()[Args._Content.Widget]]]]];
    }

private:
    FReply OnPreviewKeyDown(const FGeometry&, const FKeyEvent& Event) override
    {
        if (Event.GetKey() != EKeys::Escape) return FReply::Unhandled();
        if (!Event.IsRepeat()) Cancel.ExecuteIfBound();
        return FReply::Handled();
    }

    FSimpleDelegate Cancel;
};

class SOpenLegendReading : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendReading) : _BagReader(false) {}
        SLATE_ARGUMENT(TSharedPtr<SWidget>, Notes)
        SLATE_ARGUMENT(TSharedPtr<SWidget>, Places)
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(TFunction<bool()>, CanSubmitCommand)
        SLATE_ARGUMENT(TFunction<void(TSharedPtr<FJsonObject>)>, SubmitCommand)
        SLATE_ARGUMENT(bool, BagReader)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        Notes = Args._Notes;
        Places = Args._Places;
        CanSubmitCommand = Args._CanSubmitCommand;
        SubmitCommand = Args._SubmitCommand;
        bBagReader = Args._BagReader;
        const auto& Style = FMenuStyle::Get();
        CharacterRows = SNew(SVerticalBox);
        FigurePanel = SNew(SBox);
        CharacterSheet = SNew(SBox);
        LayoutFigure();
        const auto ReadTools = MakeRecordTools();
        const auto HasRecordTools = [this] { return Selected == EReading::Events || (Selected == EReading::Memories && !ShowsMemoryDetail()); };
        const auto ReadStatus = [&](TAttribute<EVisibility> Visibility) {
            return SNew(STextBlock).TextStyle(&Style.Label).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                .Text_Lambda([this] { return ReadError.IsEmpty() ? Status : ReadError; }).Visibility(Visibility);
        };
        Reader = SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[Notes ? Notes.ToSharedRef() : SNullWidget::NullWidget]
                + SVerticalBox::Slot().AutoHeight()[SAssignNew(PlacesDock, SBox)[
                    Places ? Places.ToSharedRef() : SNullWidget::NullWidget]]
                + SVerticalBox::Slot().AutoHeight()[ReadStatus(TAttribute<EVisibility>::CreateLambda([this, HasRecordTools] {
                    return HasRecordTools() || Selected == EReading::Inventory || (ReadError.IsEmpty() && Status.IsEmpty())
                        ? EVisibility::Collapsed : EVisibility::HitTestInvisible;
                }))]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SJadePane).Filigree(true).Padding(FMargin(32, 16))
                    .Visibility_Lambda([this] { return Selected == EReading::Journal && !CurrentStory.IsEmpty()
                        ? EVisibility::Visible : EVisibility::Collapsed; })[
                        SNew(STextBlock).Font(Style.Narration(16)).ColorAndOpacity(Style.Ink)
                            .Text_Lambda([this] { return CurrentStory; }).AutoWrapText(true)]]
                + SVerticalBox::Slot().AutoHeight()[InventoryTools()]
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label)
                    .Text(FText::FromString(TEXT("Updating inventory…")))
                    .Visibility_Lambda([this] {
                        return Selected == EReading::Inventory && InventoryPending && InventoryPending()
                            ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                    })]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 4)[
                    SAssignNew(RecordColumns, SResponsiveGridPanel, 12).ColumnGutter(4).RowGutter(4)]
                + SVerticalBox::Slot().AutoHeight()[SNew(SBox).MinDesiredHeight(18).Visibility_Lambda([this] {
                    return Selected == EReading::Inventory ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                })[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                    .Text_Lambda([this] { return ReadError.IsEmpty() ? Status : ReadError; })]]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[SNew(SButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.Label)
                    .Visibility_Lambda([this] { return Selected == EReading::Inventory || Selected == EReading::ObjectHistory
                        ? EVisibility::Visible : EVisibility::Collapsed; })
                    .Text_Lambda([this] { return FText::FromString(Selected == EReading::Inventory
                        ? TEXT("Object history") : TEXT("Back to belongings")); })
                    .OnClicked_Lambda([this] {
                        ChangeTo(Selected == EReading::Inventory ? EReading::ObjectHistory : EReading::Inventory, bShowCharacter);
                        return FReply::Handled();
                    })]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SHorizontalBox).Visibility_Lambda([this] {
                        return IsPaged() ? EVisibility::Visible : EVisibility::Collapsed;
                    })
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                        .Visibility_Lambda([this] {
                            if ((Selected == EReading::Inventory && !bNeedsInspection)
                                || (Selected == EReading::Events && bHistoricEvents)
                                || (Selected == EReading::Journal && bJournalLoaded
                                    && !SameWireText(LoadedJournalRevision, Key.Revision))) return EVisibility::Visible;
                            return EVisibility::Collapsed;
                        })
                        .Text_Lambda([this] {
                            if (Selected == EReading::Inventory)
                                return FText::FromString(InventoryStart.IsEmpty() ? TEXT("Refresh") : TEXT("First"));
                            return FText::FromString(Selected == EReading::Events ? TEXT("Recent") : TEXT("Read latest entries"));
                        })
                        .IsEnabled_Lambda([this] { return !ActiveRead && !Key.Scope.IsEmpty(); })
                        .OnClicked(this, &SOpenLegendReading::Navigate, false)]
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                        .Text_Lambda([this] {
                            return FText::FromString(Selected == EReading::Inventory ? TEXT("Next") : TEXT("Older"));
                        })
                        .IsEnabled_Lambda([this] {
                            return !ActiveRead && !Key.Scope.IsEmpty() && (Selected != EReading::Inventory || CurrentInventoryPage(InventoryPageId))
                                && (Selected == EReading::Events
                                ? !bHistoricEvents || !EventsCursor.IsEmpty() : NextActivity.IsSet() || Older.IsSet() || !InventoryCursor.IsEmpty() || !RecordCursor.IsEmpty());
                        })
                        .OnClicked(this, &SOpenLegendReading::Navigate, true)]];
        Rows = SNew(SVerticalBox);
        const auto ReadRows = bBagReader ? StaticCastSharedRef<SWidget>(Rows.ToSharedRef())
            : StaticCastSharedRef<SWidget>(SAssignNew(Scroll, SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(8)
                + SScrollBox::Slot()[Rows.ToSharedRef()]);
        ListPane = SNew(SBox).MaxDesiredHeight_Lambda([this] {
            return bBagReader ? FOptionalSize() : FOptionalSize(Selected == EReading::Inventory ? 448.f : 640.f);
        })[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[ReadTools]
            + SVerticalBox::Slot().AutoHeight()[ReadStatus(TAttribute<EVisibility>::CreateLambda([this, HasRecordTools] {
                return HasRecordTools() && (!ReadError.IsEmpty() || !Status.IsEmpty())
                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
            }))]
            + SVerticalBox::Slot().FillHeight(1)[SAssignNew(ReadRegion, SMenuReadRegion)
                .WaitingSince_Lambda([this] { return ActiveRead && !bHasPresentedRows ? Started : 0.; })[ReadRows]]];
        const auto ReadingInset = TAttribute<FMargin>::CreateLambda([this] {
            return bJournal && Selected == EReading::Events ? FMargin(16, 48, 0, 0) : FMargin(0);
        });
        DetailPane = SNew(SBox).MaxDesiredHeight(640)[SNew(SOverlay)
            + SOverlay::Slot().HAlign(HAlign_Left)[SNew(SBox).WidthOverride(1)
                .Visibility_Lambda([this] { return bJournal && Selected == EReading::Events
                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })[SNew(SImage).Image(&Style.Divider)]]
            + SOverlay::Slot().Padding(ReadingInset)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(8)
                + SScrollBox::Slot()[SAssignNew(Detail, SBox)]]
            + SOverlay::Slot().VAlign(VAlign_Top).Padding(ReadingInset)[SNew(STextBlock).TextStyle(&Style.Label)
                .ColorAndOpacity(Style.Muted).AutoWrapText(true)
                .Visibility_Lambda([this] { return bHasDetail ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                .Text(FText::FromString(TEXT("Choose an event to read what happened and what you remember."))) ]];
        LayoutRecords();
        Columns = SNew(SResponsiveGridPanel, 12).ColumnGutter(6).RowGutter(4);
        const auto Body = SAssignNew(BodyScroll, SScrollBox).ScrollBarStyle(&Style.ScrollBar).ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
            .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(8)
            + SScrollBox::Slot()[Columns.ToSharedRef()];
        if (bBagReader) Scroll = Body;
        ChildSlot[SNew(SOverlay)
            + SOverlay::Slot()[SNew(SBox).Visibility_Lambda([this] {
                return Selected == EReading::Map ? EVisibility::Collapsed : EVisibility::SelfHitTestInvisible;
            })[Body]]
            + SOverlay::Slot()[SAssignNew(MapSurface, SBox).Visibility_Lambda([this] {
                return Selected == EReading::Map ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
            })]];
        LayoutColumns();
        SetVisibility(TAttribute<EVisibility>::CreateLambda([this] {
            const auto Raised = ActiveBag.Pin();
            return bMounted && !(Raised && Raised->Compact()) ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
        }));
        if (auto* Owner = Session.Get())
        {
            ViewChanged = Owner->OnViewChanged.AddSP(SharedThis(this), &SOpenLegendReading::ViewChangedNow);
        }
    }

    ~SOpenLegendReading() override
    {
        if (auto* Owner = Session.Get()) Owner->OnViewChanged.Remove(ViewChanged);
    }

private:
    TSharedRef<SWidget> MakeRecordTools()
    {
        const auto& Style = FMenuStyle::Get();
        const auto Search = [this] {
            RecordQuery = RecordSearch->GetText().ToString().TrimStartAndEnd();
            ReloadFirst();
        };
        const auto Options = SNew(SMenuAnchor).Method(EPopupMethod::UseCurrentWindow)
            .ShowMenuBackground(false).Placement(MenuPlacement_BelowAnchor);
        const TWeakPtr<SMenuAnchor> WeakOptions = Options;
        const auto OptionsName = FText::FromString(TEXT("Event filters and time"));
        Options->SetContent(SNew(SBox).WidthOverride(28).HeightOverride(32)[
            SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(3).HAlign(HAlign_Center).VAlign(VAlign_Center)
                .AccessibleText(OptionsName).ToolTip(MakeJadeToolTip(OptionsName)).OnClicked_Lambda([WeakOptions] {
                    if (const auto Menu = WeakOptions.Pin()) Menu->SetIsOpen(!Menu->IsOpen(), true);
                    return FReply::Handled();
                })[SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(TEXT("···")))] ]);
        const auto TimeControls = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6, 4))
            + SWrapBox::Slot()[SAssignNew(EventDay, SSpinBox<int32>).Style(&FMenuStyle::Get().NumberField).Font(FMenuStyle::Get().Body(12)).MinValue(1)
                .MinDesiredWidth(62).Value(1).AccessibleText(FText::FromString(TEXT("Calendar number")))]
            + SWrapBox::Slot()[SAssignNew(EventClock, SEditableTextBox).Style(&Style.Field).MinDesiredWidth(60)
                .HintText(FText::FromString(TEXT("HH:MM"))).AccessibleText(FText::FromString(TEXT("Time")))]
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Jump")))
                .OnClicked_Lambda([this] {
                    FString H, M;
                    if (!EventClock->GetText().ToString().Split(TEXT(":"), &H, &M) || H.IsEmpty() || H.Len() > 2 || M.Len() != 2
                        || !H.IsNumeric() || !M.IsNumeric() || FCString::Atoi(*H) < 0 || FCString::Atoi(*H) > 23
                        || FCString::Atoi(*M) < 0 || FCString::Atoi(*M) > 59)
                    { ReadError = FText::FromString(TEXT("Enter a time from 00:00 to 23:59.")); return FReply::Handled(); }
                    const auto Clock = Object(Session.IsValid() ? Session->GetView() : nullptr, TEXT("clock"));
                    EventAt = (static_cast<double>(EventDay->GetValue()) - 1) * 86400 + FCString::Atoi(*H) * 3600
                        + FCString::Atoi(*M) * 60 - NumberOr(Clock, TEXT("offsetHours"), 0) * 3600;
                    if (*EventAt < 0 || *EventAt > NumberOr(Clock, TEXT("seconds"), 0))
                    { EventAt.Reset(); ReadError = FText::FromString(TEXT("Choose a time that has already passed.")); return FReply::Handled(); }
                    ReloadFirst();
                    return FReply::Handled();
                })]
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Latest")))
                .OnClicked_Lambda([this] { EventAt.Reset(); ReloadFirst(); return FReply::Handled(); })]
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Newer")))
                .Visibility_Lambda([this] { return NewerEvents.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible; })
                .IsEnabled_Lambda([this] { return !ActiveRead; })
                .OnClicked_Lambda([this] { Request(false, 0, true); return FReply::Handled(); })];
        Options->SetMenuContent(SNew(SBox).WidthOverride(258)[SNew(SJadePane).Padding(FMargin(12))[
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[SNew(SMenuChoice).Name(TEXT("Event category")).Options(EventCategories())
                .Current([this] { return EventCategory; }).Change([this](FString Value) {
                    if (Value != EventCategory) { EventCategory = MoveTemp(Value); ReloadFirst(); }
                })]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 4)[SNew(STextBlock).TextStyle(&Style.Label)
                .Visibility_Lambda([this] { return bJournal ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                .Text(FText::FromString(TEXT("Jump to time")))]
            + SVerticalBox::Slot().AutoHeight()[SNew(SBox)
                .Visibility_Lambda([this] { return bJournal ? EVisibility::Visible : EVisibility::Collapsed; })[TimeControls]]
            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted)
                .AutoWrapText(true).Text_Lambda([this] { return ReadError; })
                .Visibility_Lambda([this] { return ReadError.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })]]]);

        return SNew(SBox).Padding(FMargin(0, 0, 4, 12))
            .Visibility_Lambda([this] {
                return Selected == EReading::Events || Selected == EReading::Memories ? EVisibility::Visible : EVisibility::Collapsed;
            })[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[SNew(STextBlock)
                    .Font(Style.Title(18)).ColorAndOpacity(Style.Ink)
                    .Text_Lambda([this] { return FText::FromString(Selected == EReading::Memories ? TEXT("Memories") : TEXT("Events")); })]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[SNew(SBox)
                    .Visibility_Lambda([this] { return Selected == EReading::Events ? EVisibility::Visible : EVisibility::Collapsed; })[Options]]
                + SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Right)[SNew(SBox).WidthOverride(240).MinDesiredHeight(32)[
                    SNew(SOverlay)
                    + SOverlay::Slot()[SAssignNew(RecordSearch, SEditableTextBox).Style(&Style.Field)
                        .Padding(FMargin(34, 4, 8, 4))
                        .HintText_Lambda([this] { return FText::FromString(Selected == EReading::Memories
                            ? TEXT("Search memories…") : TEXT("Search events…")); })
                        .AccessibleText(FText::FromString(TEXT("Search records")))
                        .OnTextCommitted_Lambda([Search](const FText&, ETextCommit::Type Kind) {
                            if (Kind == ETextCommit::OnEnter) Search();
                        })]
                    + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(4, 0, 0, 0)[
                        SNew(SBox).WidthOverride(26).HeightOverride(26)[SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet)
                            .ContentPadding(3).HAlign(HAlign_Center).VAlign(VAlign_Center)
                            .AccessibleText(FText::FromString(TEXT("Search records")))
                            .OnClicked_Lambda([Search] { Search(); return FReply::Handled(); })[
                                SNew(SBox).WidthOverride(14).HeightOverride(14)[SNew(SImage).Image(Style.Icon(TEXT("ui-search")))]]]]]]
                + SHorizontalBox::Slot().AutoWidth().Padding(6, 0, 0, 0)[SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet)
                    .Visibility_Lambda([this] { return Selected == EReading::Memories ? EVisibility::Visible : EVisibility::Collapsed; })
                    .TextStyle(&Style.Label).Text_Lambda([this] {
                        return FText::FromString(bMemoryThoughts ? TEXT("Private thoughts only: on") : TEXT("Private thoughts only: off"));
                    }).OnClicked_Lambda([this] {
                        bMemoryThoughts = !bMemoryThoughts;
                        if (bMemoryThoughts) bMemorySpeechOnly = false;
                        ReloadFirst(); return FReply::Handled();
                    })]
                + SHorizontalBox::Slot().AutoWidth().Padding(6, 0, 0, 0)[SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet)
                    .Visibility_Lambda([this] { return Selected == EReading::Memories ? EVisibility::Visible : EVisibility::Collapsed; })
                    .TextStyle(&Style.Label).Text_Lambda([this] {
                        return FText::FromString(bMemorySpeechOnly ? TEXT("Remembered speech only: on") : TEXT("Remembered speech only: off"));
                    }).OnClicked_Lambda([this] {
                        bMemorySpeechOnly = !bMemorySpeechOnly;
                        if (bMemorySpeechOnly) bMemoryThoughts = false;
                        ReloadFirst(); return FReply::Handled();
                    })]];
    }

    bool IsPaged() const { return Selected == EReading::Events || LoadsOnOpen(); }
    bool LoadsOnOpen() const
    {
        return Selected == EReading::Journal || Selected == EReading::Inventory
            || Selected == EReading::Memories || Selected == EReading::Plans || Selected == EReading::ObjectHistory || Selected == EReading::Activity;
    }

public:
    TFunction<void(const FString&, FObject)> OpenTrade;
    FOpenLegendInspectStorage InspectStorage;
    TFunction<bool()> CanEndTrade;
    TFunction<void()> FindConversation;
    TFunction<FObject()> RetainedJournalCommand;
    TFunction<void(const FString&)> AddJournalSource;
    TFunction<void(const TSharedPtr<FJsonObject>&)> ReadJournalLink;
    TFunction<void()> ReturnToPlans;

    void ChooseJournalSource(const FString& Source)
    {
        JournalSource = Source;
        if (bMounted && PlansPage) RenderPlans();
    }

    void ReviewJournalReminder()
    {
        bIncludeHiddenPlans = true;
        ActiveRead = 0;
        SearchPlans(true);
    }

    void ChooseJournalLink(TSharedPtr<FJsonObject> Link, bool bPreferSpeech)
    {
        if (!ShowsMemoryDetail() && !Link && (!bPreferSpeech || bMemorySpeechOnly)) return;
        if (bPreferSpeech)
        {
            bMemorySpeechOnly = true;
            bMemoryThoughts = false;
        }
        JournalLink = MoveTemp(Link);
        ConversationSource.Reset();
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        JournalLinkScope = String(Object(View, TEXT("access")), TEXT("scope"));
        JournalLinkEpoch = String(View, TEXT("historyEpoch"));
        ActiveRead = 0;
        Invalidate();
        bRefresh = true;
        if (bMounted && Selected == EReading::Memories) ViewChangedNow();
    }

    bool ShowsMemoryDetail() const { return JournalLink || !ConversationSource.IsEmpty(); }

    void ShowNearbySpeech(const FString& Source)
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        if (!View || Selected != EReading::Memories || ActiveRead) return;
        ConversationSource = Source;
        JournalLinkScope = String(Object(View, TEXT("access")), TEXT("scope"));
        JournalLinkEpoch = String(View, TEXT("historyEpoch"));
        ReloadFirst();
    }

    void SetInventoryWriting(TFunction<FObject()> Pending)
    {
        InventoryPending = MoveTemp(Pending);
        CanSubmitCommand = [CanSubmit = CanSubmitCommand, PendingWrite = InventoryPending] {
            return CanSubmit() && !PendingWrite();
        };
    }

    void InventoryWriteResult(const FObject& Command, bool bAccepted, const FString& Message)
    {
        if (Selected != EReading::Inventory) return;
        if (TransferRequest.Pin() == Command)
        {
            TransferRequest.Reset();
            if (bAccepted) CancelTransfer();
            else TransferError = FText::FromString(Message.IsEmpty()
                ? TEXT("Move not confirmed. Check both inventories before trying again.") : Message);
        }
        // Ordered view updates normally drive refresh. An uncertain reply
        // needs a fresh read even if no inventory revision changed.
        if (!bAccepted && Message.IsEmpty())
        {
            InventoryChanged();
            for (const auto& Bag : Bags) Bag.ReaderView->InventoryChanged();
        }
    }

    void InventoryChanged()
    {
        if (Selected == EReading::Inventory) RefreshInventory();
    }

    void JournalWriteResult(const FObject& Command, bool bSaved)
    {
        if (Selected != EReading::Plans) return;
        ViewChangedNow();
        if (bJournalReadDenied || !JournalDraftOwner || Key.Scope.IsEmpty()) return;
        if (bSaved && bMounted && !ActiveRead) Request(false);
        if (bSaved && SameWireText(JournalSource, String(Command, TEXT("journalSource")))) JournalSource.Reset();
        const auto Goal = Object(Command, TEXT("goal"));
        const auto Note = Object(Command, TEXT("journal"));
        const FString Objective = String(Goal, TEXT("objective"));
        if (!Objective.IsEmpty())
        {
            const double First = NumberOr(Goal, TEXT("reviewAfterSeconds"), 0.);
            const double Every = NumberOr(Goal, TEXT("reviewEverySeconds"), 0.);
            const auto ReviewField = Goal->TryGetField(TEXT("reviewAfterSeconds"));
            const bool bClearedReview = ReviewField && ReviewField->IsNull();
            const bool bSentParent = Goal->HasField(TEXT("parentId"));
            if (bSaved && bEditingPlan && SameWireText(PlanText.TrimStartAndEnd(), Objective)
                && FMath::IsNearlyEqual(FCString::Atod(*PlanReviewMinutes) * 60., First)
                && FMath::IsNearlyEqual(FCString::Atod(*PlanReviewRepeats) * 60., Every)
                && bClearPlanReview == bClearedReview
                && bPlanParentEdited == bSentParent && (!bSentParent || SameWireText(PlanParent, String(Goal, TEXT("parentId"))))
                && MatchesGoalDetails(Object(Goal, TEXT("details")))
                && MatchesJournalWrite(PlanBeingEdited, Goal, TEXT("goalId"))) ClearPlanEdit();
            else if (!bSaved && !bEditingPlan)
            {
                bEditingPlan = true;
                PlanText = Objective;
                bPlanTextEdited = true;
                PlanBeingEdited = JournalWriteTarget(Goal, TEXT("goalId"));
                bPlanNeedsCurrentRow = PlanBeingEdited.IsValid();
                PlanReviewMinutes = First > 0. ? FString::SanitizeFloat(First / 60.) : FString();
                PlanReviewRepeats = Every > 0. ? FString::SanitizeFloat(Every / 60.) : FString();
                bClearPlanReview = bClearedReview;
                PlanParent = String(Goal, TEXT("parentId"));
                bPlanParentEdited = bSentParent;
                PlanDetailInputs.Reset();
                if (const auto Details = Object(Goal, TEXT("details")))
                    for (const auto& Property : Details->Values)
                    {
                        const FString Field(*Property.Key);
                        PlanDetailInputs.Add(Field, GoalDetailText(Details, *Field));
                    }
            }
        }
        FString Text;
        if (Note && Note->TryGetStringField(TEXT("text"), Text))
        {
            const double Delay = NumberOr(Note, TEXT("remindAfterSeconds"), 0.);
            const double Every = NumberOr(Note, TEXT("repeatSeconds"), 0.);
            const auto Encounter = Object(Note, TEXT("observeEncounter"));
            const auto Mode = Encounter ? ENoteReminder::Encounter : Delay > 0. ? ENoteReminder::Timed : ENoteReminder::Keep;
            const FString Subject = String(Encounter, TEXT("subjectId"));
            const bool bSameTiming = Mode != ENoteReminder::Timed ||
                (FMath::IsNearlyEqual(FCString::Atod(*PrivateNoteMinutes) * 60., Delay)
                    && FMath::IsNearlyEqual(FCString::Atod(*PrivateNoteRepeats) * 60., Every));
            const bool bSameEncounter = Mode != ENoteReminder::Encounter ||
                (SameWireText(PrivateNoteSubject, Subject) && bRepeatNoteEncounter == Bool(Encounter, TEXT("repeat")));
            if (bSaved && bEditingPrivateNote && SameWireText(PrivateNoteText.TrimStartAndEnd(), Text)
                && PrivateNoteReminder == Mode && bSameTiming && bSameEncounter
                && MatchesJournalWrite(PrivateNoteTarget, Note, TEXT("entryId"))) ClearPrivateNote();
            else if (!bSaved && !bEditingPrivateNote)
            {
                bEditingPrivateNote = true;
                PrivateNoteText = Text;
                bPrivateNoteTextEdited = true;
                bNeedsPrivateNoteText = false;
                PrivateNoteMinutes = Delay > 0. ? FString::SanitizeFloat(Delay / 60.) : FString();
                PrivateNoteRepeats = Every > 0. ? FString::SanitizeFloat(Every / 60.) : FString();
                PrivateNoteReminder = Mode;
                bRepeatNoteEncounter = Bool(Encounter, TEXT("repeat"));
                PrivateNoteTarget = JournalWriteTarget(Note, TEXT("entryId"));
            }
        }
        if (bMounted && PlansPage) RenderPlans();
    }

    TSharedRef<SWidget> InstallInventoryWindows(TFunction<FVector2D()> Bounds, TFunction<double()> TopInset,
        TFunction<double()> BottomInset)
    {
        BagHost = SNew(SOverlay);
        TransferHost = SNew(SBox).Visibility(EVisibility::Collapsed);
        BagBounds = MoveTemp(Bounds);
        BagInset = MoveTemp(TopInset);
        BagFooter = MoveTemp(BottomInset);
        return SNew(SOverlay)
            + SOverlay::Slot()[BagHost.ToSharedRef()]
            + SOverlay::Slot()[TransferHost.ToSharedRef()];
    }

    bool OpenStorage(const FString& Id, FObject Page = {})
    {
        if (!bMounted || !Session.IsValid() || Id.IsEmpty() || Selected != EReading::Inventory) return false;
        if (const auto Owner = BagOwner.Pin()) return Owner->OpenStorage(Id, Page);
        if (!BagHost) return false;
        if (auto* Existing = FindBag(Id))
        {
            auto& ExistingBag = *Existing->ReaderView;
            const FString Root = String(Object(Page, TEXT("inspection")), TEXT("rootId"));
            // Only a deliberate Open can follow a bag between world and carried custody.
            if (Page || !SameWireText(Root, ExistingBag.WorldRoot) || ExistingBag.Selected != EReading::Inventory)
            {
                ++ExistingBag.InventoryChoice;
                ExistingBag.Invalidate();
                ExistingBag.bNeedsInspection = false;
                ExistingBag.InventoryFilter.Reset();
                ExistingBag.InventorySort.Reset();
                ExistingBag.ResetInventorySearch();
                ExistingBag.WorldRoot = Root;
                ExistingBag.InitialInventory = Page;
                if (ExistingBag.Selected == EReading::Inventory) ExistingBag.Request(false);
                else ExistingBag.ChangeTo(EReading::Inventory);
            }
            RaiseBag(*Existing);
            RestoreInventoryFocus(Existing->ReaderView->InventorySearch);
            return true;
        }

        auto& NewBag = Bags.AddDefaulted_GetRef();
        NewBag.Container = Id;
        NewBag.Opener = FSlateApplication::Get().GetKeyboardFocusedWidget();
        NewBag.ReaderView = SNew(SOpenLegendReading).Session(Session.Get()).BagReader(true)
            .CanSubmitCommand(CanSubmitCommand).SubmitCommand(SubmitCommand);
        const auto BagReading = NewBag.ReaderView.ToSharedRef();
        BagReading->BagOwner = SharedThis(this);
        BagReading->InventoryPending = InventoryPending;
        BagReading->OpenTrade = OpenTrade;
        BagReading->InspectStorage = InspectStorage;
        // The new reader is still closed. Seed its owner before ChangeTo builds
        // the first read key or an apparent owner change will erase the bag ID.
        BagReading->Key.Scope = Key.Scope;
        BagReading->Key.Timeline = Key.Timeline;
        BagReading->Key.Actor = Key.Actor;
        BagReading->InventoryContainer = Id;
        BagReading->WorldRoot = String(Object(Page, TEXT("inspection")), TEXT("rootId"));
        BagReading->InitialInventory = MoveTemp(Page);

        const auto WeakOwner = TWeakPtr<SOpenLegendReading>(SharedThis(this));
        const auto WeakReader = TWeakPtr<SOpenLegendReading>(BagReading);
        NewBag.Window = SNew(SInventoryBagWindow).WorkspaceBounds(BagBounds).TopInset(BagInset).BottomInset(BagFooter).Order(Bags.Num()-1)
            .Title_Lambda([WeakReader] {
                const auto BagView = WeakReader.Pin();
                return FText::FromString(BagView && !BagView->InventoryTitle.IsEmpty() ? BagView->InventoryTitle : TEXT("Container"));
            })
            .Visible_Lambda([WeakOwner, WeakReader] {
                const auto RootReader = WeakOwner.Pin();
                const auto CurrentBag = WeakReader.Pin();
                if (!RootReader || !CurrentBag || !RootReader->bMounted) return false;
                const auto TopBag = RootReader->ActiveBag.Pin();
                return !RootReader->IsBagCompact() || (TopBag && RootReader->IsActiveBag(CurrentBag.Get()));
            })
            .Raise(FSimpleDelegate::CreateSP(SharedThis(this), &SOpenLegendReading::ActivateBag, Id))
            .Close(FSimpleDelegate::CreateSP(SharedThis(this), &SOpenLegendReading::CloseBag, Id))
            .Escape(FSimpleDelegate::CreateSP(SharedThis(this), &SOpenLegendReading::DismissBagLayer, Id))
            [BagReading];
        BagHost->AddSlot().Expose(NewBag.Layer)[NewBag.Window.ToSharedRef()];
        RaiseBag(NewBag);
        BagReading->ChangeTo(EReading::Inventory);
        RefreshBagLinks();
        RestoreInventoryFocus(BagReading->InventorySearch);
        return true;
    }

    bool InventoryWindowOwnsFocus() const
    {
        return TransferOwner.IsValid() || (BagHost && BagHost->HasFocusedDescendants());
    }

    bool DismissInventoryLayer()
    {
        if (!bMounted || Selected != EReading::Inventory) return false;
        if (TransferOwner.IsValid()) { CancelTransfer(); return true; }
        const bool bBelongingsFocused = HasFocusedDescendants();
        if (const auto* TopBag = TopBagView(); TopBag
            && (TopBag->Window->Compact() || InventoryWindowOwnsFocus() || bBelongingsFocused))
        {
            DismissBagLayer(TopBag->Container);
            return true;
        }
        return bBelongingsFocused && DismissInventoryDetail();
    }

private:
    struct FBagView
    {
        FString Container;
        TSharedPtr<SOpenLegendReading> ReaderView;
        TSharedPtr<SInventoryBagWindow> Window;
        TWeakPtr<SWidget> Opener;
        SOverlay::FOverlaySlot* Layer = nullptr;
    };

    bool IsBagCompact() const
    {
        const auto Size = BagBounds();
        return Size.X < 720 || Size.Y <= 600;
    }

    FBagView* FindBag(const FString& Id)
    {
        return Bags.FindByPredicate([&Id](const FBagView& Entry) { return SameWireText(Entry.Container, Id); });
    }

    FBagView* TopBagView()
    {
        const auto Raised = ActiveBag.Pin();
        return Raised ? Bags.FindByPredicate([&Raised](const FBagView& Entry) { return Entry.Window == Raised; }) : nullptr;
    }

    bool IsActiveBag(const SOpenLegendReading* BagRead)
    {
        const auto* Top = TopBagView();
        return Top && Top->ReaderView.Get() == BagRead;
    }

    void RaiseBag(FBagView& Entry)
    {
        if (ActiveBag.Pin() == Entry.Window) return;
        ActiveBag = Entry.Window;
        QuickBag = Entry.ReaderView;
        Entry.Layer->SetZOrder(INDEX_NONE);
        SWidget::Invalidate(EInvalidateWidgetReason::Visibility);
    }

    void ActivateBag(FString Id)
    {
        if (auto* Entry = FindBag(Id)) RaiseBag(*Entry);
    }

    void DismissBagLayer(FString Id)
    {
        if (auto* Entry = FindBag(Id); Entry && Entry->ReaderView->DismissInventoryDetail()) return;
        CloseBag(MoveTemp(Id));
    }

    void CloseBag(FString Id)
    {
        auto* Entry = FindBag(Id);
        if (!Entry) return;
        const auto Closing = Entry->Window.ToSharedRef();
        const bool bReturnFocus = Closing->HasFocusedDescendants() || Closing->Compact();
        const auto Opener = Entry->Opener.Pin();
        const bool bWasTop = ActiveBag.Pin() == Entry->Window;
        if (QuickBag.Pin() == Entry->ReaderView) QuickBag.Reset();
        if (TransferUses(*Entry->ReaderView)) ResetTransfer();
        Entry->ReaderView->Suspend();
        BagHost->RemoveSlot(Closing);
        Bags.RemoveAt(int32(Entry - Bags.GetData()));
        if (bWasTop)
        {
            ActiveBag.Reset();
            if (!Bags.IsEmpty()) RaiseBag(Bags.Last());
        }
        RefreshBagLinks();
        if (bReturnFocus) RestoreInventoryFocus(Opener);
    }

    void CloseAllBags()
    {
        ResetTransfer();
        if (Bags.IsEmpty()) return;
        for (auto& Entry : Bags) Entry.ReaderView->Suspend();
        BagHost->ClearChildren();
        ActiveBag.Reset();
        QuickBag.Reset();
        Bags.Reset();
        RefreshBagLinks();
    }

    void ShowBelongings()
    {
        ActiveBag.Reset();
        SWidget::Invalidate(EInvalidateWidgetReason::Visibility);
        RestoreInventoryFocus(InventorySearch);
    }

    bool TransferUses(const SOpenLegendReading& Endpoint) const
    {
        return TransferOwner.IsValid() && (TransferOwner.Pin().Get() == &Endpoint
            || SameWireText(TransferSource, Endpoint.DisplayedContainer));
    }

    void ResetTransfer()
    {
        if (!TransferHost) return;
        TransferOwner.Reset();
        TransferSource.Reset();
        TransferRequest.Reset();
        TransferError = FText::GetEmpty();
        TransferOpener.Reset();
        TransferHost->SetContent(SNullWidget::NullWidget);
        TransferHost->SetVisibility(EVisibility::Collapsed);
    }

    void CancelTransfer()
    {
        const auto Restore = TransferOpener.Pin();
        ResetTransfer();
        RestoreInventoryFocus(Restore);
    }

    void ShowTransfer(const TSharedRef<SOpenLegendReading>& Destination, const FInventoryMove& Move,
        TFunction<bool()> CanMove, TFunction<FObject(uint64)> Send)
    {
        if (!TransferHost || !bMounted) return;
        ResetTransfer();
        TransferOwner = Destination;
        TransferSource = Move.Source;
        TransferOpener = Move.Origin;
        const auto& Style = FMenuStyle::Get();
        const auto Amount = SNew(SInventoryAmount).Maximum(Move.Available);
        const auto Cancel = FSimpleDelegate::CreateSP(SharedThis(this), &SOpenLegendReading::CancelTransfer);
        FString Endpoints = TEXT("From ") + Move.SourceLabel + TEXT("\nTo ") + Destination->InventoryLocationLabel();
        if (const auto Notice = String(Move.Record, TEXT("propertyNotice")); !Notice.IsEmpty())
            Endpoints += TEXT("\n") + Notice;
        if (const auto Notice = String(Object(Destination->PresentedInventory, TEXT("container")), TEXT("propertyNotice")); !Notice.IsEmpty())
            Endpoints += TEXT("\n") + Notice;
        if (const auto Load = InventoryLoad(Object(Destination->PresentedInventory, TEXT("container"))); !Load.IsEmpty())
            Endpoints += TEXT("\n") + Load;
        TransferHost->SetContent(SNew(SInventoryTransferWindow).WorkspaceBounds(BagBounds).Cancel(Cancel)[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Title(18)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                .Text(FText::Format(FText::FromString(TEXT("Move {0}")), FText::FromString(String(Move.Record, TEXT("name"))))) ]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 16)[SNew(STextBlock).Font(Style.Body(10.5f))
                .ColorAndOpacity(Style.Muted).Text(FText::FromString(Endpoints)).AutoWrapText(true)]
            + SVerticalBox::Slot().AutoHeight()[SNew(SBox)
                .IsEnabled_Lambda([this] { return !TransferRequest.IsValid(); })[Amount]]
            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                .Text_Lambda([this, CanMove] {
                    if (TransferRequest.IsValid()) return FText::FromString(TEXT("Moving items…"));
                    if (!TransferError.IsEmpty()) return TransferError;
                    return CanMove() ? FText::GetEmpty() : FText::FromString(TEXT("Check the item and destination before moving."));
                })]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 16, 0, 0)[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)[SNew(SButton).ButtonStyle(&Style.Quiet)
                    .TextStyle(&Style.ControlLabel).Text_Lambda([this] {
                        return FText::FromString(TransferRequest.IsValid() ? TEXT("Close") : TEXT("Cancel"));
                    })
                    .OnClicked_Lambda([Cancel] { Cancel.ExecuteIfBound(); return FReply::Handled(); })]
                + SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&Style.Primary).TextStyle(&Style.ControlLabel)
                    .Text(FText::FromString(TEXT("Move"))).IsEnabled_Lambda([Amount, CanMove] { return Amount->GetAmount() && CanMove(); })
                    .OnClicked_Lambda([this, Amount, CanMove, Send] {
                        if (const auto Chosen = Amount->GetAmount(); Chosen && CanMove())
                        {
                            const auto Sent = Send(*Chosen);
                            if (Sent && InventoryPending && InventoryPending() == Sent)
                            {
                                TransferRequest = Sent;
                                TransferError = FText::GetEmpty();
                            }
                            else TransferError = FText::FromString(TEXT("Could not send the move. Check the item and destination."));
                        }
                        return FReply::Handled();
                    })]]]);
        TransferHost->SetVisibility(EVisibility::SelfHitTestInvisible);
        RestoreInventoryFocus(Amount->EntryWidget());
    }

    void RestoreInventoryFocus(TSharedPtr<SWidget> Opener)
    {
        const auto Root = BagOwner.Pin();
        const auto Overlay = Root ? Root->BagHost : BagHost;
        SWidget& TimerOwner = Overlay ? static_cast<SWidget&>(*Overlay) : *this;
        TimerOwner.RegisterActiveTimer(0, FWidgetActiveTimerDelegate::CreateLambda([Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)),
            Preferred = TWeakPtr<SWidget>(Opener)](double, float) {
            const auto View = Weak.Pin();
            if (!View || !View->bMounted) return EActiveTimerReturnType::Stop;
            auto& Slate = FSlateApplication::Get();
            const auto Widget = Preferred.Pin();
            if (FWidgetPath Path; Widget && Slate.GeneratePathToWidgetUnchecked(Widget.ToSharedRef(), Path, EVisibility::Visible))
                Slate.SetKeyboardFocus(Widget, EFocusCause::SetDirectly);
            else if (auto* Raised = View->TopBagView(); Raised && Raised->Window->Compact())
                Slate.SetKeyboardFocus(Raised->ReaderView->InventorySearch, EFocusCause::SetDirectly);
            else Slate.SetKeyboardFocus(View->InventorySearch, EFocusCause::SetDirectly);
            return EActiveTimerReturnType::Stop;
        }));
    }

    void RefreshBagLinks()
    {
        if (!BagLinks) return;
        BagLinks->ClearChildren();
        const auto& Style = FMenuStyle::Get();
        for (const auto& Mounted : Bags)
        {
            BagLinks->AddSlot()[SNew(SButton).ButtonStyle(&Style.Quiet).ContentPadding(FMargin(6, 3))
                .OnClicked_Lambda([this, Id=Mounted.Container] {
                    if (auto* Entry = FindBag(Id))
                    {
                        RaiseBag(*Entry);
                        RestoreInventoryFocus(Entry->ReaderView->InventorySearch);
                    }
                    return FReply::Handled();
                })
                [SNew(STextBlock).Font(Style.Action(10.5f)).Text_Lambda([Weak = TWeakPtr<SOpenLegendReading>(Mounted.ReaderView)] {
                    const auto ContainerView = Weak.Pin();
                    return FText::FromString(ContainerView && !ContainerView->InventoryTitle.IsEmpty()
                        ? ContainerView->InventoryTitle : TEXT("Container"));
                })]];
        }
    }

    bool DismissInventoryDetail()
    {
        if (!OpenInventoryDetail.IsValid() && !bHasDetail) return false;
        TSharedPtr<SWidget> Target;
        if (const auto* Tile = InventoryTiles.FindByPredicate([this](const auto& Entry) {
            return SameWireText(Entry.Key, InspectedInventoryItem);
        })) Target = Tile->Value.Pin();
        ++InventoryChoice;
        ClearDetail();
        RestoreInventoryFocus(Target);
        return true;
    }

public:
    bool SetPage(EOpenLegendMenuPage Page)
    {
        switch (Page)
        {
        case EOpenLegendMenuPage::Inventory:
        case EOpenLegendMenuPage::Character: return Open(EReading::Character, false);
        case EOpenLegendMenuPage::Skills: return Open(EReading::Skills, false);
        case EOpenLegendMenuPage::Events: return Open(EReading::Events, false);
        case EOpenLegendMenuPage::Notes: return Open(EReading::Notes, false);
        case EOpenLegendMenuPage::Map: return Open(EReading::Map, false);
        default: return Suspend();
        }
    }

    void ShowSpeech()
    {
        RecordQuery.Reset();
        EventAt.Reset();
        RecordSearch->SetText(FText::GetEmpty());
        EventCategory = TEXT("speech");
        ReloadFirst();
    }

    bool Open(EReading Mode, bool InJournal)
    {
        const bool bWasJournal = bJournal;
        bJournal = InJournal;
        if (ChangeTo(Mode, bShowCharacter))
        {
            if (bJournal != bWasJournal) LayoutRecords();
            return true;
        }
        bJournal = bWasJournal;
        return false;
    }

    bool Suspend()
    {
        if (!bMounted) return true;
        if (!OpenAuxiliary(EReading::Closed)) return false;
        bMounted = false;
        // Hidden readers discard callbacks. Resume must be free to request a replacement.
        if (Selected == EReading::Inventory && !bNeedsInspection)
        {
            ++Revision;
            bRefresh = true;
        }
        if (ActiveRead) { ActiveRead = 0; bRefresh = true; }
        ++InventoryChoice;
        ClearGoalImpact();
        ResetTransfer();
        SWidget::Invalidate(EInvalidateWidgetReason::Visibility);
        for (auto& Entry : Bags) Entry.ReaderView->Suspend();
        ReadRegion->ShowImmediately();
        return true;
    }

    void Resume() { ChangeTo(Selected, bShowCharacter); }

private:
    TSharedRef<SWidget> InventoryTools()
    {
        const auto& Style = FMenuStyle::Get();
        TArray<FMenuChoice> Sorts{{TEXT(""), TEXT("Default order")}, {TEXT("name-asc"), TEXT("Name A–Z")},
            {TEXT("name-desc"), TEXT("Name Z–A")}, {TEXT("quantity-desc"), TEXT("Quantity high–low")}};
        auto Filters = SNew(SHorizontalBox);
        struct FFilter { const TCHAR* Value; const TCHAR* Label; const TCHAR* Icon; };
        for (const auto& Filter : {FFilter{TEXT(""), TEXT("All items"), TEXT("ui-all")},
            FFilter{TEXT("equipped"), TEXT("Equipped"), TEXT("ui-check")},
            FFilter{TEXT("containers"), TEXT("Containers"), TEXT("ui-inventory")}})
        {
            const auto Name = FText::FromString(Filter.Label);
            const auto Chosen = [this, Filter] { return InventoryFilter == Filter.Value; };
            TSharedPtr<SMenuToggleButton> FilterButton;
            Filters->AddSlot().AutoWidth().Padding(0, 0, 4, 0)[
                SNew(SBox).WidthOverride(32).HeightOverride(32)[
                    SAssignNew(FilterButton, SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(0)
                    .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
                    .HAlign(HAlign_Fill).VAlign(VAlign_Fill).ToolTip(MakeJadeToolTip(Name)).AccessibleText(Name)
                    .OnClicked_Lambda([this, Filter, Chosen] {
                        if (!Chosen())
                        {
                            InventoryFilter = Filter.Value;
                            RefreshInventory(true);
                        }
                        return FReply::Handled();
                    })[SNew(SBorder).Padding(0).HAlign(HAlign_Center).VAlign(VAlign_Center)
                        .BorderImage_Lambda([Chosen, &Style] {
                            return Chosen() ? &Style.SelectedTile.Normal : FStyleDefaults::GetNoBrush();
                        })[SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage)
                            .Image_Lambda([Chosen, Filter, &Style] { return Style.Icon(Filter.Icon, Chosen()); })]]]]];
            FilterButton->SetAppearPressed(TAttribute<bool>::CreateLambda(Chosen));
        }
        const auto Search = FText::FromString(TEXT("Search inventory"));
        const auto Clear = FText::FromString(TEXT("Clear search"));
        const auto ClearButton = SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(0)
            .AccessibleText(Clear).ToolTip(MakeJadeToolTip(Clear))
            .OnClicked_Lambda([this] {
                const bool bHadQuery = !InventoryQuery.IsEmpty();
                ResetInventorySearch();
                if (bHadQuery) RefreshInventory(true);
                FSlateApplication::Get().SetKeyboardFocus(InventorySearch);
                return FReply::Handled();
            })[SNew(SBox).WidthOverride(12).HeightOverride(12)[SNew(SImage).Image(Style.Icon(TEXT("ui-close")))]];
        const auto SortButton = SNew(SBox).WidthOverride(32).HeightOverride(32)[
            SNew(SMenuChoice).Name(TEXT("Sort inventory")).Icon(TEXT("ui-sort")).Options(MoveTemp(Sorts))
            .Current([this] { return InventorySort; }).Change([this](FString Value) {
                if (Value != InventorySort) { InventorySort = MoveTemp(Value); RefreshInventory(true); }
            })];
        auto Tools = SNew(SVerticalBox).Visibility_Lambda([this] {
            return Selected == EReading::Inventory && !Key.Scope.IsEmpty() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
        });
        if (!bBagReader)
            Tools->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                    SNew(STextBlock).Font(Style.Title(15)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                    .Text_Lambda([this] {
                        return FText::FromString(InventoryTitle.IsEmpty() ? TEXT("Inventory") : InventoryTitle);
                    })]
                + SHorizontalBox::Slot().AutoWidth().Padding(8, 0, 0, 0)[SortButton]];
        Tools->AddSlot().AutoHeight().Padding(0, 0, 0, bBagReader ? 6.f : 0.f)[SAssignNew(InventoryPath, SHorizontalBox)];
        Tools->AddSlot().AutoHeight()[SAssignNew(BagLinks, SWrapBox).PreferredSize(350).UseAllottedSize(true)
            .InnerSlotPadding(FVector2D(4, 4)).Visibility_Lambda([this] {
                return Bags.IsEmpty() ? EVisibility::Collapsed : EVisibility::SelfHitTestInvisible;
            })];
        const auto SearchRow = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[SNew(SBox).MinDesiredHeight(32)[SNew(SOverlay)
                + SOverlay::Slot()[SAssignNew(InventorySearch, SEditableTextBox).Style(&Style.Field)
                    .Font(Style.Body(10.5f)).Padding(FMargin(34, 4, 34, 4)).HintText(Search).AccessibleText(Search)
                    .OnTextCommitted(this, &SOpenLegendReading::SearchInventory)]
                + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(12, 0, 0, 0)[
                    SNew(SBox).WidthOverride(14).HeightOverride(14).Visibility(EVisibility::HitTestInvisible)
                    [SNew(SImage).Image(Style.Icon(TEXT("ui-search")))]]
                + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Center).Padding(0, 0, 4, 0)[
                    SNew(SBox).WidthOverride(24).HeightOverride(24)
                    .Visibility_Lambda([this] {
                        return InventorySearch && !InventorySearch->GetText().IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed;
                    })[ClearButton]]]];
        if (bBagReader) SearchRow->AddSlot().AutoWidth().Padding(6, 0, 0, 0)[SortButton];
        Tools->AddSlot().AutoHeight()[SearchRow];
        Tools->AddSlot().AutoHeight().Padding(0, 8, 0, 8)[Filters];
        return Tools;
    }

    static constexpr int32 RecordSplitWidth = 560;

    void LayoutRecords()
    {
        const bool bSplit = bHasDetail || (bJournal && Selected == EReading::Events);
        if (RecordColumns->GetChildren()->Num() == (bSplit ? 2 : 1)) return;
        RecordColumns->ClearChildren();
        RecordColumns->AddSlot(0).ColumnSpan(0, 12).ColumnSpan(RecordSplitWidth, bSplit ? 7 : 12).VAlign(VAlign_Top)[ListPane.ToSharedRef()];
        if (bSplit)
            RecordColumns->AddSlot(0).ColumnSpan(0, 12).ColumnSpan(RecordSplitWidth, 5).VAlign(VAlign_Top)[DetailPane.ToSharedRef()];
    }

    virtual void Tick(const FGeometry& Geometry, const double Now, const float Delta) override
    {
        SCompoundWidget::Tick(Geometry, Now, Delta);
        if (bMounted && bShowCharacter && UpdateCharacterFit()) LayoutColumns();
    }

    bool UpdateCharacterFit()
    {
        if (!Session.IsValid()) return false;
        const UWorld* World = Session->GetWorld();
        const UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
        if (!Viewport) return false;
        FVector2D Size = OpenLegendHudViewportSize(*Viewport);
        Size /= OpenLegendHudScale(Size);
        const bool bUseSheet = Size.X < 720 || Size.Y <= 600;
        const double Workspace = FMath::Min(1152., Size.X - 48.) - 48.;
        const bool bStackFigure = (bUseSheet ? Workspace : (Workspace - 24.) * 668. / 1080.) < 540.;
        if (bStackFigure != bFigureStacked)
        {
            bFigureStacked = bStackFigure;
            LayoutFigure();
        }
        const bool bChanged = bUseSheet != bUseCharacterSheet;
        bUseCharacterSheet = bUseSheet;
        return bChanged;
    }

    void LayoutFigure()
    {
        CharacterSheet->SetContent(SNullWidget::NullWidget);
        const auto* Divider = &FMenuStyle::Get().Divider;
        if (bFigureStacked)
        {
            CharacterSheet->SetContent(SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[CharacterRows.ToSharedRef()]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 16)[SNew(SBox).HeightOverride(1)[SNew(SImage).Image(Divider)]]
                + SVerticalBox::Slot().AutoHeight()[FigurePanel.ToSharedRef()]);
            return;
        }
        CharacterSheet->SetContent(SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(320).VAlign(VAlign_Top)[CharacterRows.ToSharedRef()]
            + SHorizontalBox::Slot().AutoWidth().Padding(11, 0, 12, 0)[SNew(SBox).WidthOverride(1)[SNew(SImage).Image(Divider)]]
            + SHorizontalBox::Slot().FillWidth(324).VAlign(VAlign_Top)[FigurePanel.ToSharedRef()]);
    }

    // Keep the same reader, dirty editors and focusable controls when changing
    // destinations. Only their columns change between compact and wide layouts.
    void LayoutColumns()
    {
        Columns->ClearChildren();
        if (bShowCharacter)
        {
            const auto* Divider = &FMenuStyle::Get().Divider;
            if (bUseCharacterSheet)
                Columns->AddSlot(0).ColumnSpan(0, 12)[SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[CharacterSheet.ToSharedRef()]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 24, 0, 16)[SNew(SBox).HeightOverride(1)[SNew(SImage).Image(Divider)]]
                    + SVerticalBox::Slot().AutoHeight()[Reader.ToSharedRef()]];
            else
                Columns->AddSlot(0).ColumnSpan(0, 12)[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(668).VAlign(VAlign_Top)[CharacterSheet.ToSharedRef()]
                    + SHorizontalBox::Slot().AutoWidth().Padding(11, 0, 12, 0)[SNew(SBox).WidthOverride(1)[SNew(SImage).Image(Divider)]]
                    + SHorizontalBox::Slot().FillWidth(412).VAlign(VAlign_Top)[Reader.ToSharedRef()]];
            LayoutRecords();
            return;
        }
        Columns->AddSlot(0).ColumnSpan(0, 12).VAlign(VAlign_Top)[Reader.ToSharedRef()];
        LayoutRecords();
    }

    bool OpenAuxiliary(EReading Mode)
    {
        const bool bNeedsNotes = Mode == EReading::Notes || Mode == EReading::People;
        const bool bNeedsPlaces = Mode == EReading::Places || Mode == EReading::Map;
        if ((bNeedsNotes && !Notes) || (bNeedsPlaces && !Places)) return false;
        if (Notes && !bNeedsNotes && !SetOpenLegendNotesOpen(*Notes, false)) return false;
        if (Places && !bNeedsPlaces && !SetOpenLegendPlacesOpen(*Places, false)) return false;
        if (bNeedsNotes && !SetOpenLegendNotesOpen(*Notes, true, Mode == EReading::People)) return false;
        if (bNeedsPlaces && !SetOpenLegendPlacesOpen(*Places, true, Mode == EReading::Map)) return false;
        return true;
    }

    bool ChangeTo(EReading Mode, bool bMindMemories = false)
    {
        const bool bCharacter = Mode == EReading::Character || bMindMemories;
        if (Mode == EReading::Character) Mode = EReading::Inventory;
        const bool bSamePane = Mode == Selected && bCharacter == bShowCharacter;
        if (bMounted && bSamePane) return true;
        if (!OpenAuxiliary(Mode)) return false;
        bMounted = true;
        SWidget::Invalidate(EInvalidateWidgetReason::Visibility);
        if (bSamePane)
        {
            for (auto& Entry : Bags) Entry.ReaderView->Resume();
            ViewChangedNow();
            return true;
        }
        if (bShowCharacter != bCharacter)
        {
            bShowCharacter = bCharacter;
            if (bShowCharacter) UpdateCharacterFit();
            LayoutColumns();
        }
        if (Mode != EReading::Inventory) CloseAllBags();
        if (Selected != Mode) { Sources[0].Reset(); Sources[1].Reset(); }
        if (Places && (Selected == EReading::Map) != (Mode == EReading::Map))
        {
            // Journal Places uses the reader's scroll, but Map owns the entire
            // measured workspace so its controls stay at the actual bottom edge.
            const bool bMap = Mode == EReading::Map;
            (bMap ? PlacesDock : MapSurface)->SetContent(SNullWidget::NullWidget);
            (bMap ? MapSurface : PlacesDock)->SetContent(Places.ToSharedRef());
        }
        Selected = Mode;
        RecordQuery.Reset(); EventCategory.Reset(); EventAt.Reset(); bMemoryThoughts = false;
        RecordSearch->SetText(FText::GetEmpty());
        // Read completions already carry their owning ID. A hidden tab must not
        // hold the next tab's read until its own request finishes or times out.
        ActiveRead = 0;
        Invalidate();
        bRefresh = LoadsOnOpen();
        ViewChangedNow();
        return true;
    }

    FReply Navigate(bool bOlder)
    {
        if (!ActiveRead && IsPaged() && !Key.Scope.IsEmpty())
        {
            if (Selected == EReading::Inventory)
            {
                ++InventoryChoice;
                InventoryStart = bOlder ? InventoryCursor : FString();
                Scroll->ScrollToStart();
            }
            if (Selected == EReading::Plans && !bOlder) { PlanAfter.Reset(); GoalAfter.Reset(); }
            if (Selected == EReading::Events && !bOlder && !FilteredEvents())
            {
                Invalidate();
                ViewChangedNow();
            }
            else Request(bOlder);
        }
        return FReply::Handled();
    }

    static TSharedRef<STextBlock> Heading(const FString& Text)
    {
        return SNew(STextBlock).Text(FText::FromString(Text)).AutoWrapText(true)
            .Font(FMenuStyle::Get().Title(17)).ColorAndOpacity(FMenuStyle::Get().Gold);
    }

    void ClearDetail()
    {
        bHasDetail = false;
        LayoutRecords();
        if (const auto Previous = OpenInventoryDetail.Pin()) Previous->SetContent(SNullWidget::NullWidget);
        OpenInventoryDetail.Reset();
        StyleInventorySelection(InspectedInventoryItem, false);
        InspectedInventoryItem.Reset();
        Detail->SetContent(SNullWidget::NullWidget);
    }

    void StyleInventorySelection(const FString& Id, bool bSelected)
    {
        if (Id.IsEmpty()) return;
        if (const auto* Entry = InventoryTiles.FindByPredicate([&Id](const auto& Tile) { return SameWireText(Tile.Key, Id); }))
            if (const auto Tile = Entry->Value.Pin())
                Tile->SetButtonStyle(&FMenuStyle::Get().ItemSlot(true, bSelected));
    }

    void AddLine(const FString& Line)
    {
        if (Line.IsEmpty()) return;
        Rows->AddSlot().AutoHeight().Padding(0, 2)[
            SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Line)).AutoWrapText(true)];
    }

    void Invalidate()
    {
        ++Revision;
        ClearGoalImpact();
        // Withdraw private names and drafts with either endpoint, including
        // a source whose item tile is still held by a pointer capture.
        if (InventoryPageId)
        {
            const auto Workspace = InventoryWorkspace();
            if (Workspace->TransferUses(*this)) Workspace->ResetTransfer();
        }
        InventoryPageId = InventoryPageRevision = 0;
        PresentedInventory.Reset();
        InventoryTiles.Reset();
        ContainerRevision.Reset();
        DisplayedContainer.Reset();
        InventoryCursor.Reset();
        InventoryStart.Reset();
        InventoryTitle.Reset();
        QuickMoveHint = FText::GetEmpty();
        RecordCursor.Reset();
        NextActivity.Reset();
        Older.Reset();
        Watermark.Reset();
        LastEvents.Reset();
        LastStory.Reset(); LastPractice.Reset(); bRenderedSkills = false;
        EventsCursor.Reset();
        NewerEvents.Reset();
        LoadedJournalRevision.Reset();
        bHistoricEvents = false;
        bJournalLoaded = false;
        bRequestedEvents = false;
        CurrentStory = FText::GetEmpty();
        CurrentRecord.Reset();
        ClearDetail();
        bRefresh = false;
        Status = ReadError = FText::GetEmpty();
        bHasPresentedRows = false;
        ReadRegion->ShowImmediately();
        InventoryPath->ClearChildren();
        Rows->ClearChildren();
        PlanTrade.Reset();
        LastPlanOffers.Reset();
        Scroll->ScrollToStart();
    }

    void ResetInventorySearch()
    {
        InventoryQuery.Reset();
        InventorySearch->SetText(FText::GetEmpty());
    }

    void ClearJournalDrafts()
    {
        JournalDraftOwner.Reset();
        ClearPlanEdit();
        ClearPrivateNote();
        PlanSearchText.Reset();
        PlanDayText.Reset();
        PlanQuery.Reset();
        PlanFrom.Reset();
        PlanBefore.Reset();
        bIncludeHiddenPlans = false;
    }

    void UpdateJournalDraftOwner(const FObject& View, const FObject& Access, const FReadKey& Next)
    {
        // A reconnect gap proves nothing about ownership. The read is cleared below.
        if (!View && Session.IsValid() && Session->IsViewTemporarilyUnavailable()) return;
        FJournalDraftOwner Owner{String(Access, TEXT("privateDraftScope")), String(View, TEXT("worldId")),
            Next.Timeline, Next.Actor};
        const bool bBoundOwner = !Next.Scope.IsEmpty() && Owner.IsValid()
            && SameWireText(String(Access, TEXT("actorId")), Owner.Actor);
        if (bBoundOwner && JournalDraftOwner && *JournalDraftOwner == Owner) return;
        ClearJournalDrafts();
        if (bBoundOwner) JournalDraftOwner = MoveTemp(Owner);
    }

    void WithdrawJournalRead(bool bNewReadScope)
    {
        // Keep the exact write address for off-page edits. The new page
        // supplies current details and fresh contact choices.
        PlanBeingEdited = JournalWriteTarget(PlanBeingEdited, TEXT("id"), TEXT("revision"));
        bPlanNeedsCurrentRow = PlanBeingEdited.IsValid();
        PrivateNoteTarget = JournalWriteTarget(PrivateNoteTarget, TEXT("id"), TEXT("revision"));
        PlanEditor.Reset();
        PrivateNoteEditor.Reset();
        ClearPrivateNotePerson();
        if (bNewReadScope)
        {
            // Re-read an untouched note and require a fresh parent selection.
            if (PrivateNoteTarget && !bPrivateNoteTextEdited) { PrivateNoteText.Reset(); bNeedsPrivateNoteText = true; }
            if (!PlanParent.IsEmpty())
            {
                PlanParent.Reset();
                bPlanParentEdited = false;
            }
        }
        PlanAfter.Reset();
        GoalAfter.Reset();
        JournalSource.Reset();
        PlansPage.Reset();
        PlanReminder.Reset();
    }

    void ViewChangedNow()
    {
        if (Selected == EReading::Closed) return;
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto Player = Object(View, TEXT("player"));
        const auto Access = Object(View, TEXT("access"));
        FString Disclosure;
        FReadKey Next;
        Next.Scope = String(Access, TEXT("scope"));
        Next.Timeline = String(View, TEXT("saveTimeline"));
        Next.Actor = String(Player, TEXT("id"));
        if (Selected == EReading::Journal || Selected == EReading::Events || Selected == EReading::Memories || Selected == EReading::Plans || Selected == EReading::Activity)
        {
            Next.Epoch = String(View, TEXT("historyEpoch"));
            // The history epoch includes the private disclosure revision.
            if (Selected == EReading::Journal) Next.Revision = String(View, TEXT("historyRevision"));
            if (Selected == EReading::Plans)
                Next.Revision = String(Player, TEXT("goalsRevision")) + TEXT("/") + String(Player, TEXT("journalRevision"));
            if (Selected == EReading::Memories && ShowsMemoryDetail())
            {
                if (!SameWireText(JournalLinkScope, Next.Scope) || !SameWireText(JournalLinkEpoch, Next.Epoch))
                {
                    JournalLink.Reset();
                    ConversationSource.Reset();
                }
                // Nearby speech is a snapshot of the selected source. The
                // memory display hint advances every simulation step and can
                // invalidate every reply before it arrives. Keep the privacy
                // epoch above and recheck note links when the Journal changes.
                else if (JournalLink) Next.Revision = String(Player, TEXT("journalRevision"));
            }
        }
        else if (Selected == EReading::Inventory || Selected == EReading::ObjectHistory)
        {
            const auto Hints = Object(Player, TEXT("inventoryReadRevision"));
            Disclosure = String(Hints, TEXT("disclosure"));
            Next.Disclosure = Disclosure;
            if (bShowCharacter) Next.Epoch = String(View, TEXT("historyEpoch"));
            const auto& Details = Array(Hints, TEXT("details"));
            if (Details.Num() == Next.Details.Num())
                for (int32 Index = 0; Index < Details.Num(); ++Index)
                {
                    if (const auto& Value = Details[Index]) Value->TryGetNumber(Next.Details[Index]);
                }
            if (Selected == EReading::Inventory)
            {
                Next.Custody = NumberOr(Player, TEXT("inventoryRevision"), -1.);
                if (InventoryContainer.IsEmpty())
                {
                    // Use the player's own contents revision. Nearby actors changing their stock
                    // must not interrupt this read. The compact stock also reports holds and item edits.
                    Next.Details[0] = Next.Custody;
                    Next.Details[2] = 0;
                    Next.Stock = Player ? Player->TryGetField(TEXT("inventory")) : nullptr;
                }
                Next.Action = String(Object(Player, TEXT("action")), TEXT("id"));
                Next.Support = String(Player, TEXT("supportSurfaceId"));
            }
            Next.bCanUseInventory = Bool(Player, TEXT("canUseInventory"));
            Next.bItemArt = IsInstalledArtRelease(Object(View, TEXT("presentationRelease")));
            Next.bPaused = Bool(Object(View, TEXT("clock")), TEXT("paused"));
        }
        const bool bSameReadOwner = Next.SameOwner(Key);
        const bool bSameReadEpoch = SameWireText(Next.Epoch, Key.Epoch);
        if (Selected == EReading::Plans)
        {
            // Each Journal section owns its reader and read key. Hiding Plans
            // keeps this mode subscribed, so access loss still clears its draft.
            if (!View || !bSameReadOwner) UpdateJournalDraftOwner(View, Access, Next);
            if (!bSameReadOwner || !bSameReadEpoch)
                WithdrawJournalRead(!bSameReadOwner || !SameWireText(OpenLegendWire::HistoryGeneration(Next.Epoch),
                    OpenLegendWire::HistoryGeneration(Key.Epoch)));
        }
        if (!(Next == Key))
        {
            if (!bSameReadOwner || !bSameReadEpoch) { Sources[0].Reset(); Sources[1].Reset(); }
            if (!bSameReadOwner)
            {
                CloseAllBags();
                ResetCharacter();
                ActiveRead = 0;
                if (!bBagReader) InventoryContainer.Reset();
                RecordQuery.Reset(); RecordSearch->SetText(FText::GetEmpty()); EventCategory.Reset(); EventAt.Reset(); InventoryFilter.Reset(); InventorySort.Reset();
                ResetInventorySearch();
            }
            // An unavailable world page stays empty until the next inspection.
            // Changes to someone else's stock cannot restore access.
            if (Selected == EReading::Inventory && bNeedsInspection && bSameReadOwner && SameWireText(Next.Disclosure, Key.Disclosure))
            {
                Key = MoveTemp(Next);
                return;
            }
            bNeedsInspection = false;
            const bool bJournalAppend = Selected == EReading::Journal && bSameReadOwner && bSameReadEpoch;
            // The global membership hint also changes for other actors. Keep
            // a draft disabled through revalidation if our custody and the
            // inspection disclosure are unchanged. Withdraw on access loss.
            const bool bRefreshInventory = Selected == EReading::Inventory && bSameReadOwner
                && SameWireText(Next.Disclosure, Key.Disclosure) && Next.bItemArt == Key.bItemArt
                && (InventoryContainer.IsEmpty() || (Next.Custody >= 0 && Next.Custody == Key.Custody
                    && !Next.Disclosure.IsEmpty() && Next.bCanUseInventory == Key.bCanUseInventory));
            const bool bRefreshPlans = Selected == EReading::Plans && bSameReadOwner && bSameReadEpoch;
            if (Selected == EReading::Plans) ClearGoalImpact();
            Key = MoveTemp(Next);
            // An ordinary append must not move the reader or start another database read.
            // A changed history epoch withdraws every retained private page immediately.
            if (!bJournalAppend)
            {
                if (bRefreshInventory) RefreshInventory();
                else if (bRefreshPlans && PlansPage)
                {
                    PlanAfter.Reset();
                    GoalAfter.Reset();
                    ++Revision; bRefresh = true;
                }
                else
                {
                    Invalidate();
                    bRefresh = LoadsOnOpen();
                }
            }
        }
        if (!bMounted || Selected == EReading::Closed) return;
        if (Key.Scope.IsEmpty())
        {
            Status = FText::FromString(TEXT("Return to play to see your records."));
            return;
        }
        if (bShowCharacter) RenderCharacter(View);
        if (Selected == EReading::Events)
        {
            if (!bHistoricEvents && !FilteredEvents() && !EventAt) RenderEvents(View);
            if (bJournal && !bHistoricEvents && !ActiveRead && !bRequestedEvents) { bRequestedEvents = true; Request(false); }
            else if (bRefresh && !ActiveRead) Request(false);
        }
        else if (Selected == EReading::Skills) RenderSkills(View);
        else
        {
            if (Selected == EReading::Journal) UpdateCurrentStory(View);
            if (Selected == EReading::Plans)
            {
                const auto Reminder = Object(Player, TEXT("journalReminder"));
                if (!SameWireText(String(Reminder, TEXT("id")), String(PlanReminder, TEXT("id")))
                    || NumberOr(Reminder, TEXT("revision"), -1.) != NumberOr(PlanReminder, TEXT("revision"), -1.)
                    || NumberOr(Reminder, TEXT("occurrence"), -1.) != NumberOr(PlanReminder, TEXT("occurrence"), -1.)
                    || NumberOr(Reminder, TEXT("missed"), 0.) != NumberOr(PlanReminder, TEXT("missed"), 0.)
                    || Bool(Reminder, TEXT("otherDue")) != Bool(PlanReminder, TEXT("otherDue"))
                    || !SameWireText(String(Reminder, TEXT("occurrenceKey")), String(PlanReminder, TEXT("occurrenceKey"))))
                {
                    PlanReminder = Reminder;
                    if (PlansPage) RenderPlans();
                }
                RenderPlanTrade(View);
            }
            if (bRefresh && !ActiveRead) Request(false);
        }
    }

    void RenderEvents(const FObject& View)
    {
        const auto Events = View->TryGetField(TEXT("events"));
        if (Events && LastEvents.Pin() == Events) return;
        const bool bFirstPresentation = !bHasPresentedRows;
        Rows->ClearChildren();
        LastEvents = Events;
        RenderEventRows(Array(View, TEXT("events")), TEXT("No recent events."));
        bHasPresentedRows = Rows->NumSlots() > 0;
        if (bJournal && bFirstPresentation && bHasPresentedRows) Scroll->ScrollToEnd();
    }

    void RenderEventRows(const TArray<TSharedPtr<FJsonValue>>& Items, const TCHAR* Empty)
    {
        RenderRecords(Items, true, Empty);
    }

    static bool VisibleEvent(const FObject& Event)
    {
        const auto Presentation = Object(Event, TEXT("presentation"));
        bool bShow;
        return !Presentation || !Presentation->TryGetBoolField(TEXT("displayToPlayer"), bShow) || bShow;
    }

    void RenderRecords(const TArray<TSharedPtr<FJsonValue>>& Items, bool bEvents, const TCHAR* Empty)
    {
        ClearDetail();
        FObject Latest, Chosen;
        FString LastDay;
        for (const auto& Entry : Items)
        {
            const auto RecordValue = Record(Entry);
            const auto Presentation = Object(RecordValue, TEXT("presentation"));
            if (bEvents && !VisibleEvent(RecordValue)) continue;
            const FString Message = RecordText(RecordValue, bEvents);
            if (Message.IsEmpty()) continue;
            Latest = RecordValue;
            const FString Id = String(RecordValue, TEXT("id"));
            if (!Id.IsEmpty() && SameWireText(Id, CurrentRecord)) Chosen = RecordValue;
            FString Icon = String(Presentation, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
            if (Icon.IsEmpty()) Icon = bEvents ? TEXT("ui-events") : TEXT("ui-story");
            FString Day, TimeOfDay;
            GameTime(RecordValue, TEXT("time"), &Day, &TimeOfDay);
            if (!Day.IsEmpty() && !SameWireText(Day, LastDay))
            {
                Rows->AddSlot().AutoHeight().Padding(6, 8, 0, 2)[SNew(STextBlock)
                    .Font(FMenuStyle::Get().Body(10)).ColorAndOpacity(FMenuStyle::Get().Gold).Text(FText::FromString(Day))];
                LastDay = Day;
            }
            const auto& Style = FMenuStyle::Get();
            const auto Text = FText::FromString(Message);
            const auto Row = SNew(SMenuToggleButton).ButtonStyle(&Style.MenuRow).ContentPadding(FMargin(4, 5))
                .HAlign(HAlign_Fill).VAlign(VAlign_Center).AccessibleText(Text)
                .OnClicked_Lambda([this, RecordValue, bEvents] { ShowRecord(RecordValue, bEvents); return FReply::Handled(); })[
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0, 2, 12, 0)[
                        SNew(SBox).WidthOverride(40)[SNew(STextBlock)
                            .Font(Style.Body(9)).ColorAndOpacity(Style.Muted).Text(FText::FromString(TimeOfDay))]]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0, 0, 12, 0)[
                        SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image(Style.Icon(*Icon))]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Top)[
                        SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true).Text(Text)]];
            Row->SetAppearPressed(TAttribute<bool>::CreateLambda([this, Id] {
                return !Id.IsEmpty() && SameWireText(Id, CurrentRecord);
            }));
            Rows->AddSlot().AutoHeight()[SNew(SBox).MinDesiredHeight(bJournal ? 40.f : 30.f)[Row]];
        }
        if (Chosen) ShowRecord(Chosen, bEvents);
        else if (Latest && (!bJournal || !bEvents)) ShowRecord(Latest, bEvents);
        else CurrentRecord.Reset();
        Status = Latest ? FText::GetEmpty() : FText::FromString(Empty);
    }

    static FString RecordText(const FObject& Entry, bool bEvent)
    {
        return bEvent ? OpenLegend::EventWithMapReports(Entry) : String(Entry,TEXT("text"));
    }

    FString GameTime(const FObject& Entry, const TCHAR* Field, FString* OutDay = nullptr, FString* OutTime = nullptr) const
    {
        double Time;
        if (!Number(Entry, Field, Time) || !Session.IsValid()) return {};
        const auto Clock = Object(Session->GetView(), TEXT("clock"));
        const double Local = Time + NumberOr(Clock, TEXT("offsetHours"), 0) * 3600;
        const double Day = FMath::FloorToDouble(Local / 86400);
        const int32 Minutes = FMath::FloorToInt((Local - Day * 86400) / 60);
        const FString Label = String(Clock, TEXT("dayLabel"));
        const FString DayText = FString::Printf(TEXT("%s%s%.0f"), *Label, Label.IsEmpty() ? TEXT("") : TEXT(" "), Day + 1);
        const FString TimeText = FString::Printf(TEXT("%02d:%02d"), Minutes / 60, Minutes % 60);
        if (OutDay) *OutDay = DayText;
        if (OutTime) *OutTime = TimeText;
        return DayText + TEXT(", ") + TimeText;
    }

    void ReadEventSources(const TSharedRef<SVerticalBox>& Output)
    {
        auto* Owner = Session.Get();
        if (!Owner) return;
        TArray<TSharedPtr<FJsonValue>> References;
        for (const auto& Source : Sources)
            if (Source) References.Add(MakeShared<FJsonValueObject>(MakeShared<FJsonObject>(*Source)));
        if (References.IsEmpty()) return;
        const auto RequestData = MakeShared<FJsonObject>();
        RequestData->SetArrayField(TEXT("references"), References);
        Output->ClearChildren();
        const uint64 RequestId = ++EvidenceRead;
        const bool bSent = Owner->Read(EOpenLegendRead::EventSources, RequestData,
            [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Panel = TWeakPtr<SVerticalBox>(Output),
                RequestId, Generation = Revision](int32 Code, FObject Result)
            {
                const auto Self = Weak.Pin();
                const auto Target = Panel.Pin();
                if (!Self || !Target || Self->EvidenceRead != RequestId || Self->Revision != Generation) return;
                Target->ClearChildren();
                if (Code != 200 || !Bool(Result, TEXT("ok")))
                {
                    Target->AddSlot().AutoHeight()[SText(TEXT("These sources could not be opened."))];
                    return;
                }
                for (const auto& Value : Array(Result, TEXT("sources")))
                {
                    const auto Source = Record(Value);
                    for (const TCHAR* Field : {TEXT("sourceLabel"), TEXT("acquisitionLabel"), TEXT("text"),
                            TEXT("inscription"), TEXT("correctionNote"), TEXT("reason")})
                    {
                        const FString Words = String(Source, Field);
                        if (!Words.IsEmpty()) Target->AddSlot().AutoHeight().Padding(0, 2)[SText(Words)];
                    }
                }
            });
        if (!bSent) Output->AddSlot().AutoHeight()[SText(TEXT("These sources could not be opened."))];
    }

    void ShowRecord(const FObject& Entry, bool bEvent)
    {
        CurrentRecord = String(Entry, TEXT("id"));
        const auto Body = SNew(SVerticalBox);
        const auto& Style = FMenuStyle::Get();
        const auto Presentation = Object(Entry, TEXT("presentation"));
        const auto Category = String(Presentation, TEXT("category"));
        const auto* Match = !Category.IsEmpty() ? EventCategories().FindByPredicate(
            [&Category](const auto& Candidate) { return SameWireText(Candidate.Id, Category); }) : nullptr;
        auto Icon = String(Presentation, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
        if (Icon.IsEmpty()) Icon = bEvent ? TEXT("ui-events") : TEXT("ui-story");
        Body->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)[
                SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(*Icon, true))]]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(STextBlock)
                .Font(Style.Body(12)).ColorAndOpacity(Style.Gold)
                .Text(FText::FromString(bEvent ? Match ? Match->Label : TEXT("Event") : TEXT("Story entry"))) ]];
        Body->AddSlot().AutoHeight().Padding(0, 0, 0, 16)[SNew(STextBlock).Font(Style.Body(12))
            .ColorAndOpacity(Style.Ink).LineHeightPercentage(1.4f).AutoWrapText(true)
            .Text(FText::FromString(RecordText(Entry, bEvent)))];
        if (bEvent)
            for (const auto& Value : Array(Entry, TEXT("mapReports")))
            {
                const auto Report = Record(Value);
                if (!Object(Report, TEXT("key"))) continue;
                Body->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[SNew(SButton)
                    .ButtonStyle(&Style.Quiet).TextStyle(&Style.Label)
                    .Text(FText::FromString(TEXT("Show on map · ") + OpenLegend::AreaLabel(Object(Report, TEXT("key")))))
                    .OnClicked_Lambda([this, Report] {
                        if (Places && Open(EReading::Map, false)) FocusOpenLegendReport(*Places, Report);
                        return FReply::Handled();
                    })];
            }
        Body->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&Style.Divider)]];
        auto Fact = [&](const TCHAR* Label, const FString& Value) {
            if (!Value.IsEmpty()) Body->AddSlot().AutoHeight().Padding(0, 2)[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)[SNew(STextBlock)
                    .Font(Style.Body(11)).ColorAndOpacity(Style.Muted).Text(FText::FromString(Label))]
                + SHorizontalBox::Slot().FillWidth(1)[SText(Value)]];
        };
        Fact(TEXT("When"), GameTime(Entry, TEXT("time")));
        TSet<FString> Seen;
        TArray<FString> Names;
        for (const auto& Value : Array(Entry, TEXT("references")))
        {
            const auto Ref = Record(Value);
            const auto Id = String(Ref, TEXT("id"));
            const auto Name = String(Ref, TEXT("label"));
            if (!Name.IsEmpty() && !Seen.Contains(Id)) { Names.Add(Name); Seen.Add(Id); }
        }
        Fact(TEXT("Who"), FString::Join(Names, TEXT(", ")));
        if (const auto Reference = bEvent ? Object(Entry, TEXT("source")) : nullptr)
        {
            const auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 3));
            const auto Output = SNew(SVerticalBox);
            for (int32 Index = 0; Index < 2; ++Index)
                Buttons->AddSlot()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(Index ? TEXT("Compare as source 2") : TEXT("Read as source 1")))
                    .OnClicked_Lambda([this, Index, Reference, Output]
                    {
                        Sources[Index] = Reference;
                        if (SameWireText(String(Sources[1 - Index], TEXT("sourceId")), String(Reference, TEXT("sourceId"))))
                            Sources[1 - Index].Reset();
                        ReadEventSources(Output);
                        return FReply::Handled();
                    })];
            Body->AddSlot().AutoHeight().Padding(0, 5)[SNew(SMenuDisclosure).InitiallyCollapsed(true)
                .HeaderContent()[SText(TEXT("Event details"))].BodyContent()[SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[Buttons] + SVerticalBox::Slot().AutoHeight()[Output]]];
        }
        if (!bEvent && String(Entry, TEXT("status")) == TEXT("pending"))
            Body->AddSlot().AutoHeight().Padding(0, 6)[SText(TEXT("Prose is being prepared. The recorded facts are shown here."))];
        if (!bEvent && String(Entry, TEXT("sourceStatus")) == TEXT("unavailable"))
            Body->AddSlot().AutoHeight().Padding(0, 6)[SText(TEXT("The original source is no longer available."))];
        bHasDetail = true;
        LayoutRecords();
        Detail->SetContent(Body);
    }

    void UpdateCurrentStory(const FObject& View)
    {
        const auto Latest = View->TryGetField(TEXT("narrator"));
        if (Latest && Latest == LastStory.Pin()) return;
        LastStory = Latest;
        CurrentStory = FText::FromString(String(Record(Latest), TEXT("text")));
    }

    static FString DisplayValue(const FObject& Attribute)
    {
        double Value = 0;
        const auto Field = Attribute->TryGetField(TEXT("value"));
        if (!Field || Field->Type != EJson::Number || !Number(Attribute, TEXT("value"), Value))
            return String(Attribute, TEXT("value"));
        FNumberFormattingOptions Format;
        const bool bWhole = Bool(Attribute, TEXT("bodyHealth")) || NumberOr(Attribute, TEXT("max"), 0) >= 100;
        Format.SetMaximumFractionalDigits(bWhole ? 0 : 2);
        return FText::AsNumber(Value, &Format).ToString();
    }

    void RenderSkills(const FObject& View)
    {
        const auto Player = Object(View, TEXT("player"));
        if (!Player) return;
        const auto Practice = Player->TryGetField(TEXT("practice"));
        if (LastPractice.Pin() == Practice && bRenderedSkills) return;
        bRenderedSkills = true;
        LastPractice = Practice;
        Rows->ClearChildren();
        const auto& Style = FMenuStyle::Get();
        const auto& Skills = Array(Player, TEXT("practice"));
        if (!Skills.IsEmpty())
            Rows->AddSlot().AutoHeight().Padding(8, 16, 8, 12)[SNew(STextBlock).Font(Style.Eyebrow(9))
                .ColorAndOpacity(Style.Muted).Text(FText::FromString(TEXT("SKILLS")))];
        for (const auto& Value : Skills)
        {
            const auto Skill = Record(Value);
            Rows->AddSlot().AutoHeight()[SNew(STextBlock).Font(Style.Action(12))
                .ColorAndOpacity(Style.Ink).AutoWrapText(true).Text(FText::FromString(String(Skill, TEXT("name"))))];
            Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 10)[SNew(STextBlock).Font(Style.Action(10.5f))
                .ColorAndOpacity(Style.Ink).Text(FText::FromString(String(Skill, TEXT("rankLabel"))))];
            for (const TCHAR* Field : {TEXT("progressText"), TEXT("authoredStartingText"), TEXT("scope"), TEXT("effect")})
            {
                if (FCString::Strcmp(Field, TEXT("authoredStartingText")) == 0 && !Bool(Skill, TEXT("starting"))) continue;
                const auto Text = String(Skill, Field);
                if (!Text.IsEmpty())
                    Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[SNew(STextBlock).Font(Style.Body(10.5f)).AutoWrapText(true)
                        .ColorAndOpacity(Style.Ink)
                        .Text(FText::FromString(Text))];
            }
            const auto Evidence = SNew(SVerticalBox);
            const auto& Items = Array(Skill, TEXT("evidence"));
            int32 Number = 0;
            for (const auto& Fact : Items)
            {
                const FString Words = String(Skill, TEXT("evidenceItemTemplate"))
                    .Replace(TEXT("{number}"), *FString::FromInt(++Number))
                    .Replace(TEXT("{description}"), *String(Record(Fact), TEXT("description")));
                Evidence->AddSlot().AutoHeight()[SText(Words)];
            }
            Rows->AddSlot().AutoHeight().Padding(0, 8, 0, 0)[SNew(SMenuDisclosure).InitiallyCollapsed(true)
                .HeaderContent()[SNew(STextBlock).Font(Style.Body(10.5f)).ColorAndOpacity(Style.Ink)
                    .Text(FText::FromString(String(Skill, TEXT("evidenceHeading")) + FString::Printf(TEXT(" (%d)"), Items.Num())))]
                .BodyContent()[Evidence]];
            Rows->AddSlot().AutoHeight().Padding(0, 4, 0, 16)[
                SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&Style.Divider)]];
        }
        if (!Rows->NumSlots()) AddLine(TEXT("No practiced skills yet"));
    }

    void ResetAppearance()
    {
        Appearance.Reset();
        if (FigurePanel) FigurePanel->SetContent(SNullWidget::NullWidget);
        LastPortrait.Reset();
        LastPorts.Reset();
        LastRelease.Reset();
        EquipmentName = FText::GetEmpty();
    }

    TSharedRef<SWidget> CharacterAppearance(const FObject& Player, const FObject& View)
    {
        const auto Portrait = Player->TryGetField(TEXT("portrait"));
        const auto PortsField = Player->TryGetField(TEXT("equipmentPorts"));
        const auto Release = View->TryGetField(TEXT("presentationRelease"));
        if (Appearance && Portrait == LastPortrait.Pin() && PortsField == LastPorts.Pin() && Release == LastRelease.Pin())
            return Appearance.ToSharedRef();
        LastPortrait = Portrait;
        LastPorts = PortsField;
        LastRelease = Release;
        EquipmentName = FText::GetEmpty();
        const auto Equipment = SNew(SVerticalBox);
        const bool bHasArt = IsInstalledArtRelease(Object(View, TEXT("presentationRelease")));
        const auto Ports = SNew(SVerticalBox);
        TSharedPtr<SHorizontalBox> Pair;
        int32 Slot = 0;
        for (const auto& Value : Array(Player, TEXT("equipmentPorts")))
        {
            const auto Port = Record(Value);
            const auto Item = Object(Port, TEXT("item"));
            const FString SlotIcon = String(Port, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
            const TCHAR* Fallback = SlotIcon.IsEmpty() ? TEXT("ui-inventory") : *SlotIcon;
            const FString Name = String(Port, TEXT("label")) + TEXT(": ") + (Item ? String(Item, TEXT("name")) : TEXT("Empty"));
            const bool bLeft = Slot++ % 2 == 0;
            if (bLeft) Ports->AddSlot().AutoHeight().Padding(0, Slot == 1 ? 16 : 64, 0, 0)[SAssignNew(Pair, SHorizontalBox)];
            Pair->AddSlot().FillWidth(1).HAlign(bLeft ? HAlign_Left : HAlign_Right)[
                SNew(SBox).WidthOverride(48).HeightOverride(48)[SNew(SMenuToggleButton)
                .ButtonStyle(&FMenuStyle::Get().ItemSlot(Item.IsValid())).ContentPadding(FMargin(4))
                .ToolTip(MakeJadeToolTip(FText::FromString(Name))).AccessibleText(FText::FromString(Name))
                .OnClicked_Lambda([this, Name] { EquipmentName = FText::FromString(Name); return FReply::Handled(); })
                [MakeItemArt(Item ? Item : Port, bHasArt, Item ? 40 : 20, false, Fallback)]]];
        }
        Equipment->AddSlot().AutoHeight()[SNew(SOverlay)
            + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 8, 0, 0)[MakePlayerFigure(Object(Player, TEXT("portrait")), bHasArt, 227)]
            + SOverlay::Slot()[Ports]];
        Equipment->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
            .AutoWrapText(true).Text_Lambda([this] { return EquipmentName; })];
        Appearance = Equipment;
        return Appearance.ToSharedRef();
    }

    void ResetCharacterSection()
    {
        CharacterFields.Reset();
        LastCharacterAttributes.Reset();
        LastCharacterInjuries.Reset();
        LastCharacterScars.Reset();
        LastCharacterOutings.Reset();
        OutingButtons.Reset();
        CharacterStatRows.Reset();
        if (CharacterLeading) CharacterLeading->ClearChildren();
        if (CharacterStats) CharacterStats->ClearChildren();
        if (CharacterSupplement) CharacterSupplement->ClearChildren();
        if (CharacterInjuries) CharacterInjuries->ClearChildren();
        if (CharacterOutings) CharacterOutings->ClearChildren();
    }

    void ResetCharacter()
    {
        ResetCharacterSection();
        if (CharacterTitle) CharacterTitle->SetText(FText::GetEmpty());
        ResetAppearance();
    }

    void BuildCharacterLayout()
    {
        const auto& Style = FMenuStyle::Get();
        CharacterRows->AddSlot().AutoHeight().Padding(0, 0, 0, 16)[SAssignNew(CharacterTitle, STextBlock)
            .Font(Style.Title(21)).ColorAndOpacity(Style.Ink).AutoWrapText(true)];
        auto Tabs = SNew(SHorizontalBox);
        CharacterRows->AddSlot().AutoHeight().Padding(0, 0, 0, 24)[
            SNew(SBorder).BorderImage(&Style.Well).Padding(4)[Tabs]];
        for (const auto Section : {ECharacterSection::Condition, ECharacterSection::Attributes, ECharacterSection::Mind})
        {
            const TCHAR* Label = Section == ECharacterSection::Condition ? TEXT("Condition")
                : Section == ECharacterSection::Attributes ? TEXT("Attributes") : TEXT("Mind");
            const TCHAR* Icon = Section == ECharacterSection::Condition ? TEXT("ui-condition")
                : Section == ECharacterSection::Attributes ? TEXT("ui-attributes") : TEXT("ui-mind");
            TSharedPtr<SMenuToggleButton> Tab;
            const auto Name = FText::FromString(Label);
            const auto SectionSelected = [this, Section] { return CharacterSection == Section; };
            Tabs->AddSlot().FillWidth(1).Padding(1, 0)[
                SNew(SBox).HeightOverride(28)[SAssignNew(Tab, SMenuToggleButton).ButtonStyle(&Style.Quiet)
                .ContentPadding(0).ToolTip(MakeJadeToolTip(Name)).AccessibleText(Name)
                .HAlign(HAlign_Fill).VAlign(VAlign_Fill)
                .OnClicked_Lambda([this, Section]
                {
                    if (CharacterSection != Section && Session.IsValid())
                    {
                        CharacterSection = Section;
                        ResetCharacterSection();
                        RenderCharacter(Session->GetView());
                    }
                    return FReply::Handled();
                })[SNew(SBorder).HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(3)
                    .BorderImage_Lambda([SectionSelected, &Style] {
                        return SectionSelected() ? &Style.SelectedTile.Normal : FStyleDefaults::GetNoBrush();
                    })[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(14).HeightOverride(14)[
                        SNew(SImage).Image_Lambda([SectionSelected, Icon, &Style] { return Style.Icon(Icon, SectionSelected()); })]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(6, 0, 0, 0)[
                        SNew(STextBlock).Font(Style.Action(9.75f)).Text(Name).OverflowPolicy(ETextOverflowPolicy::Ellipsis)
                        .ColorAndOpacity_Lambda([SectionSelected, &Style] { return SectionSelected() ? Style.Gold : Style.Muted; })]]]]];
            if (Section == ECharacterSection::Condition) CharacterConditionTab = Tab;
        }
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterLeading, SVerticalBox)];
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterStats, SVerticalBox)];
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterInjuries, SVerticalBox)];
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterOutings, SVerticalBox)];
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterSupplement, SVerticalBox)];
    }

    struct FCharacterStatRow
    {
        TSharedPtr<SHorizontalBox> Row;
        TSharedPtr<SImage> Icon;
        TSharedPtr<SWidget> IconBox, MeterBox;
        TSharedPtr<SProgressBar> Meter;
        TSharedPtr<STextBlock> Name, Value, Condition;
        FObject Attribute;
        FString Display;
    };

    void UpdateCharacterAttributes(const FObject& Player)
    {
        const auto Attributes = Player->TryGetField(TEXT("attributes"));
        if (Attributes == LastCharacterAttributes.Pin()) return;
        LastCharacterAttributes = Attributes;
        const auto& Entries = Array(Player, TEXT("attributes"));
        const bool bAttributeDetails = CharacterSection == ECharacterSection::Attributes;
        if (CharacterStatRows.Num() != Entries.Num())
        {
            CharacterStats->ClearChildren();
            CharacterStatRows.Reset(Entries.Num());
            for (int32 Index = 0; Index < Entries.Num(); ++Index)
            {
                auto& Stat = CharacterStatRows.AddDefaulted_GetRef();
                Stat.Meter = MakeOpenLegendConditionBar();
                const auto& Style = FMenuStyle::Get();
                Stat.Name = SNew(STextBlock).Font(Style.Action(10.5f)).OverflowPolicy(ETextOverflowPolicy::Ellipsis);
                Stat.Value = SNew(STextBlock).Font(Style.Action(10.5f));
                Stat.Value->SetJustification(ETextJustify::Right);
                auto Row = SAssignNew(Stat.Row, SHorizontalBox);
                if (!bAttributeDetails)
                {
                    Stat.Condition = SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted)
                        .OverflowPolicy(ETextOverflowPolicy::Ellipsis);
                    Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[
                        SAssignNew(Stat.IconBox, SBox).WidthOverride(16).HeightOverride(16)[SAssignNew(Stat.Icon, SImage)]];
                    Row->AddSlot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).MinDesiredWidth(68)[Stat.Name.ToSharedRef()]];
                    Row->AddSlot().FillWidth(1).VAlign(VAlign_Center).Padding(4, 0, 8, 0)[Stat.Condition.ToSharedRef()];
                    Row->AddSlot().FillWidth(1.6f).MaxWidth(120).VAlign(VAlign_Center)[
                        SAssignNew(Stat.MeterBox, SBox).HeightOverride(6)[Stat.Meter.ToSharedRef()]];
                }
                else Row->AddSlot().FillWidth(1).VAlign(VAlign_Center)[Stat.Name.ToSharedRef()];
                Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)[
                    SNew(SBox).MinDesiredWidth(28)[Stat.Value.ToSharedRef()]];
                CharacterStats->AddSlot().AutoHeight()[
                    SNew(SBox).MinDesiredHeight(bAttributeDetails ? 28 : 32)[Row]];
            }
        }

        for (int32 Index = 0; Index < Entries.Num(); ++Index)
        {
            auto& Stat = CharacterStatRows[Index];
            const auto Attribute = Record(Entries[Index]);
            if (!Attribute || Attribute == Stat.Attribute) continue;
            const FString Label = String(Attribute, TEXT("name"));
            const FString Meaning = String(Attribute, TEXT("meaning"));
            const auto Visual = Object(Attribute, TEXT("presentation"));
            const bool bCritical = Bool(Attribute, TEXT("critical"));
            FString Display = DisplayValue(Attribute);
            const FString Unit = String(Attribute, TEXT("unit"));
            if (!Display.IsEmpty() && !Unit.IsEmpty()) Display += TEXT(" ") + Unit;
            if (Display.IsEmpty() && String(Attribute, TEXT("status")) == TEXT("unknown")) Display = TEXT("Unknown");

            const auto Prior = Stat.Attribute;
            const bool bNew = !Prior;
            if (bNew || !SameWireText(Label, String(Prior, TEXT("name")))) Stat.Name->SetText(FText::FromString(Label));
            if (bNew || !SameWireText(Display, Stat.Display)) Stat.Value->SetText(FText::FromString(Display));
            if (bNew || bCritical != Bool(Prior, TEXT("critical")))
            {
                Stat.Name->SetColorAndOpacity(OpenLegendConditionInk(bCritical));
                Stat.Value->SetColorAndOpacity(OpenLegendConditionInk(bCritical));
            }
            const FString Icon = String(Visual, TEXT("icon"));
            if (Stat.Icon && (bNew || !SameWireText(Icon, String(Object(Prior, TEXT("presentation")), TEXT("icon")))))
            {
                const auto* Brush = FMenuStyle::Get().Icon(*Icon.Replace(TEXT("."), TEXT("-")));
                Stat.Icon->SetImage(Brush);
                Stat.IconBox->SetVisibility(Brush->DrawAs != ESlateBrushDrawType::NoDrawType
                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
            }
            const FString Condition = String(Attribute, TEXT("condition"));
            if (Stat.Condition && (bNew || !SameWireText(Condition, String(Prior, TEXT("condition")))))
                Stat.Condition->SetText(FText::FromString(Condition));
            double Value, Min, Max;
            const bool bMeter = !bAttributeDetails && String(Attribute, TEXT("display")) == TEXT("meter")
                && Number(Attribute, TEXT("value"), Value) && Number(Attribute, TEXT("min"), Min)
                && Number(Attribute, TEXT("max"), Max) && Max > Min;
            if (Stat.MeterBox) Stat.MeterBox->SetVisibility(bMeter ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
            if (bMeter) UpdateOpenLegendConditionBar(*Stat.Meter, (Value - Min) / (Max - Min), String(Visual, TEXT("color")), bCritical);

            if (bNew || !SameWireText(Display, Stat.Display) || !SameWireText(Label, String(Prior, TEXT("name")))
                || !SameWireText(Meaning, String(Prior, TEXT("meaning"))) || !SameWireText(Unit, String(Prior, TEXT("unit")))
                || bCritical != Bool(Prior, TEXT("critical"))
                || !SameWireText(String(Attribute, TEXT("condition")), String(Prior, TEXT("condition")))
                || NumberOr(Attribute, TEXT("min"), 0) != NumberOr(Prior, TEXT("min"), 0)
                || NumberOr(Attribute, TEXT("max"), 0) != NumberOr(Prior, TEXT("max"), 0))
                Stat.Row->SetToolTip(MakeOpenLegendConditionTip(Attribute, Display));
            Stat.Attribute = Attribute;
            Stat.Display = MoveTemp(Display);
        }
    }

    TSharedPtr<SButton> AddCharacterAction(const TSharedRef<SVerticalBox>& Panel, const FObject& Option, bool bOffered)
    {
        const auto Command = Object(Option, TEXT("command"));
        const FString Label = String(Option, TEXT("label"));
        if (Label.IsEmpty() || (bOffered && !Command)) return nullptr;
        const FString Reason = String(Option, TEXT("reason"));
        const FString Description = String(Option, TEXT("description"));
        TSharedPtr<SButton> Button;
        Panel->AddSlot().AutoHeight().Padding(0, 2)[
            SAssignNew(Button, SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                .Text(FText::FromString(Label))
                .ToolTip(MakeJadeToolTip(FText::FromString(Reason.IsEmpty() ? Description : Reason)))
                .IsEnabled_Lambda([this, bOffered] { return bOffered && SubmitCommand && CanSubmitCommand && CanSubmitCommand(); })
                .OnClicked_Lambda([this, Command, bOffered] {
                    if (bOffered && Command && SubmitCommand && CanSubmitCommand && CanSubmitCommand())
                        SubmitCommand(MakeShared<FJsonObject>(*Command));
                    return FReply::Handled();
                })];
        if (!bOffered && !Reason.IsEmpty()) Panel->AddSlot().AutoHeight().Padding(0, 2)[SText(Reason)];
        return Button;
    }

    void UpdateCharacterOutings(const FObject& Player)
    {
        const auto Outings = Player->TryGetField(TEXT("outings"));
        const auto Last = LastCharacterOutings;
        if (Outings == Last) return;
        LastCharacterOutings = Outings;
        const auto& Entries = Array(Player, TEXT("outings"));
        const TArray<TSharedPtr<FJsonValue>>* Previous = nullptr;
        // Travel updates its numeric distance while walking. Only changes to displayed
        // terms or command payloads should interrupt a focused outing control.
        if (Last && Last->TryGetArray(Previous) && Previous->Num() == Entries.Num())
        {
            bool bSame = true;
            for (int32 Index = 0; Index < Entries.Num() && bSame; ++Index)
                bSame = SameReadFields(Record((*Previous)[Index]), Record(Entries[Index]), {TEXT("id"), TEXT("companion"),
                    TEXT("status"), TEXT("kind"), TEXT("destination"), TEXT("description"), TEXT("company"),
                    TEXT("deadline"), TEXT("choices")});
            if (bSame) return;
        }
        auto& Slate = FSlateApplication::Get();
        const auto Focus = Slate.GetKeyboardFocusedWidget();
        FString FocusedChoice;
        for (const auto& Pair : OutingButtons)
        {
            if (Focus && Focus == Pair.Value.Pin())
            {
                FocusedChoice = Pair.Key;
                break;
            }
        }
        OutingButtons.Reset();
        CharacterOutings->ClearChildren();

        if (!Entries.IsEmpty()) CharacterOutings->AddSlot().AutoHeight().Padding(0, 8, 0, 4)[Heading(TEXT("Together"))];
        const auto AddLine = [this](const FString& Text)
        {
            if (!Text.IsEmpty()) CharacterOutings->AddSlot().AutoHeight().Padding(0, 2)[SText(Text)];
        };
        for (const auto& Entry : Entries)
        {
            const auto Outing = Record(Entry);
            const auto Companion = String(Outing, TEXT("companion"));
            if (!Companion.IsEmpty()) CharacterOutings->AddSlot().AutoHeight().Padding(0, 4, 0, 2)[Heading(Companion)];
            const FString OutingStatus = String(Outing, TEXT("status"));
            if (OutingStatus == TEXT("pending")) AddLine(TEXT("Invitation pending"));
            else if (OutingStatus == TEXT("accepted")) AddLine(TEXT("Accepted"));
            AddLine(String(Outing, TEXT("destination")));
            AddLine(String(Outing, TEXT("description")));
            AddLine(String(Outing, TEXT("company")));
            const FString Deadline = GameTime(Outing, TEXT("deadline"));
            if (!Deadline.IsEmpty()) AddLine((OutingStatus == TEXT("pending") ? TEXT("Reply by ") : TEXT("Ends ")) + Deadline);
            for (const auto& Value : Array(Outing, TEXT("choices")))
            {
                const auto Choice = Record(Value);
                if (const auto Button = AddCharacterAction(CharacterOutings.ToSharedRef(), Choice, true))
                    OutingButtons.Add(String(Outing, TEXT("id")) + TEXT(":") + String(Choice, TEXT("id")), Button);
            }
        }
        if (!FocusedChoice.IsEmpty())
        {
            const auto* SameChoice = OutingButtons.Find(FocusedChoice);
            const auto Button = SameChoice ? SameChoice->Pin() : nullptr;
            if (!Button || !Slate.SetKeyboardFocus(Button, EFocusCause::Navigation))
                Slate.SetKeyboardFocus(CharacterConditionTab.Pin(), EFocusCause::Navigation);
        }
    }

    void UpdateCharacterInjuries(const FObject& Player)
    {
        const auto InjuryField = Player->TryGetField(TEXT("injuries"));
        const auto ScarField = Player->TryGetField(TEXT("scars"));
        if (InjuryField == LastCharacterInjuries.Pin() && ScarField == LastCharacterScars.Pin()) return;
        LastCharacterInjuries = InjuryField;
        LastCharacterScars = ScarField;
        CharacterInjuries->ClearChildren();
        const auto& Injuries = Array(Player, TEXT("injuries"));
        const auto& Scars = Array(Player, TEXT("scars"));
        if (!Injuries.IsEmpty() || !Scars.IsEmpty())
        {
            CharacterInjuries->AddSlot().AutoHeight().Padding(0, 8, 0, 4)[
                SNew(STextBlock).Font(FMenuStyle::Get().Body(9)).ColorAndOpacity(FMenuStyle::Get().Muted)
                    .Text(FText::FromString(TEXT("INJURIES")))];
        }
        for (const auto& Entry : Injuries)
        {
            const auto Injury = Record(Entry);
            for (const TCHAR* Field : {TEXT("label"), TEXT("explanation")})
            {
                const FString Text = String(Injury, Field);
                if (!Text.IsEmpty()) CharacterInjuries->AddSlot().AutoHeight().Padding(0, 2)[SText(Text)];
            }
            for (const auto& Value : Array(Injury, TEXT("actions")))
            {
                const auto Option = Record(Value);
                AddCharacterAction(CharacterInjuries.ToSharedRef(), Option, Bool(Option, TEXT("enabled")));
            }
        }
        if (!Scars.IsEmpty())
        {
            auto Icons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
            for (const auto& Entry : Scars) Icons->AddSlot()[MakeOpenLegendInjuryIcon(Record(Entry))];
            CharacterInjuries->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[Icons];
        }
    }

    void RenderCharacter(const FObject& View)
    {
        const auto Player = Object(View, TEXT("player"));
        if (!Player) return;
        const auto PreviousFigure = Appearance;
        const auto Figure = CharacterAppearance(Player, View);
        if (PreviousFigure != Appearance) FigurePanel->SetContent(Figure);
        if (!CharacterTitle) BuildCharacterLayout();
        const FString Title = String(Player, TEXT("name"));
        if (!SameWireText(Title, CharacterTitle->GetText().ToString())) CharacterTitle->SetText(FText::FromString(Title));
        if (CharacterSection != ECharacterSection::Mind) UpdateCharacterAttributes(Player);
        if (CharacterSection == ECharacterSection::Condition)
        {
            UpdateCharacterInjuries(Player);
            UpdateCharacterOutings(Player);
        }

        TArray<TSharedPtr<FJsonValue>, TInlineAllocator<10>> Fields;
        if (CharacterSection == ECharacterSection::Mind) Fields.Add(Player->TryGetField(TEXT("traits")));
        else if (CharacterSection == ECharacterSection::Attributes)
            for (const TCHAR* Field : {TEXT("alive"), TEXT("departureNotice")}) Fields.Add(Player->TryGetField(Field));
        else
        {
            for (const TCHAR* Field : {TEXT("alive"), TEXT("statusEffects"), TEXT("action"), TEXT("activity"),
                    TEXT("hasWork"), TEXT("actionAttempts")})
                Fields.Add(Player->TryGetField(Field));
        }
        if (Fields == CharacterFields) return;
        CharacterFields = MoveTemp(Fields);
        CharacterLeading->ClearChildren();
        CharacterSupplement->ClearChildren();
        auto TextLine = [this](const FString& Text) {
            if (!Text.IsEmpty()) CharacterSupplement->AddSlot().AutoHeight().Padding(0, 2)[SText(Text)];
        };
        if (CharacterSection == ECharacterSection::Mind)
        {
            CharacterSupplement->AddSlot().AutoHeight()[Heading(TEXT("Traits"))];
            for (const auto& Entry : Array(Player, TEXT("traits")))
            {
                const auto Trait = Record(Entry);
                CharacterSupplement->AddSlot().AutoHeight()[SNew(SMenuDisclosure).InitiallyCollapsed(true)
                    .HeaderContent()[SText(String(Trait, TEXT("name")))]
                    .BodyContent()[SText(String(Trait, TEXT("description")))]];
            }
            if (Array(Player, TEXT("traits")).IsEmpty()) TextLine(TEXT("No traits recorded."));
            CharacterSupplement->AddSlot().AutoHeight()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                    .Text_Lambda([this] { return FText::FromString(Selected == EReading::Memories
                        ? TEXT("Your belongings") : TEXT("Read memories")); })
                    .OnClicked_Lambda([this] { ChangeTo(Selected == EReading::Memories ? EReading::Character : EReading::Memories, true); return FReply::Handled(); })];
            return;
        }
        const bool bAttributeDetails = CharacterSection == ECharacterSection::Attributes;
        bool bAlive;
        if (Player->TryGetBoolField(TEXT("alive"), bAlive) && !bAlive)
            CharacterLeading->AddSlot().AutoHeight().Padding(0, 2)[SText(TEXT("Cannot act"))];
        if (bAttributeDetails)
        {
            const FString Notice = String(Player, TEXT("departureNotice"));
            if (!Notice.IsEmpty()) CharacterLeading->AddSlot().AutoHeight().Padding(0, 2)[SText(Notice)];
        }
        if (bAttributeDetails) return;
        if (Session.IsValid() && !Array(Player, TEXT("statusEffects")).IsEmpty())
        {
            CharacterSupplement->AddSlot().AutoHeight().Padding(0, 24, 0, 8)[
                SNew(STextBlock).Font(FMenuStyle::Get().Eyebrow(9)).ColorAndOpacity(FMenuStyle::Get().Muted)
                    .Text(FText::FromString(TEXT("STATUSES")))];
            CharacterSupplement->AddSlot().AutoHeight()[MakeOpenLegendStatusTray(*Session.Get(), Player)];
        }
        const auto Action = Object(Player, TEXT("action"));
        const auto Activity = Object(Player, TEXT("activity"));
        const bool bHasWork = Bool(Player, TEXT("hasWork"));
        if (bHasWork || Bool(Action, TEXT("showStatus")))
        {
            FString Work = String(Action, TEXT("label"));
            if (Work.IsEmpty()) Work = String(Activity, TEXT("name"));
            if (Work.IsEmpty() && bHasWork) Work = TEXT("Work is waiting");
            double Progress;
            if (!Work.IsEmpty() && Number(Action, TEXT("progress"), Progress) && Progress > 0)
                Work += TEXT("  ") + FText::AsPercent(Progress).ToString();
            TextLine(Work);
            TextLine(String(Action, TEXT("detail")));
            TextLine(String(Activity, TEXT("reason")));
        }
        const auto Contents = SNew(SVerticalBox);
        for (const auto& Value : Array(Player, TEXT("actionAttempts")))
        {
            const auto Attempt = Record(Value);
            Contents->AddSlot().AutoHeight()[SText(String(Attempt, TEXT("description")))];
            const auto Reason = String(Attempt, TEXT("reason"));
            if (!Reason.IsEmpty()) Contents->AddSlot().AutoHeight()[SText(Reason)];
        }
        Contents->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
            .Text_Lambda([this] { return FText::FromString(Selected == EReading::Activity
                ? TEXT("Back to belongings") : TEXT("Actions and learned activities")); })
            .OnClicked_Lambda([this] { ChangeTo(Selected == EReading::Activity ? EReading::Inventory : EReading::Activity, true);
                return FReply::Handled(); })];
        CharacterSupplement->AddSlot().AutoHeight().Padding(0, 16, 0, 0)[
            SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&FMenuStyle::Get().Divider)]];
        CharacterSupplement->AddSlot().AutoHeight().Padding(0, 4)[SNew(SMenuDisclosure).InitiallyCollapsed(!bShowAbilities)
            .OnAreaExpansionChanged_Lambda([this](bool bOpen) { bShowAbilities = bOpen; })
            .HeaderContent()[SText(TEXT("Actions and abilities"))].BodyContent()[Contents]];
        CharacterSupplement->AddSlot().AutoHeight()[
            SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&FMenuStyle::Get().Divider)]];
    }

    TSharedRef<SWidget> PlanButton(const FString& Text, TFunction<void()> Use, bool bWrite, bool bTradeEnd = false)
    {
        const auto& Style = FMenuStyle::Get();
        return SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.ControlLabel)
            .Text(FText::FromString(Text)).ContentPadding(FMargin(8, 4))
            .IsEnabled_Lambda([this, bWrite, bTradeEnd] {
                const auto View = Session.IsValid() ? Session->GetView() : nullptr;
                if (bTradeEnd) return CanEndTrade && CanEndTrade();
                return !ActiveRead && !GoalImpactRead &&
                    (!bWrite || (ReadError.IsEmpty() && CanSubmitCommand && Bool(Object(View, TEXT("access")), TEXT("controlling"))
                        && CanSubmitCommand()));
            })
            .OnClicked_Lambda([Use = MoveTemp(Use)] { Use(); return FReply::Handled(); });
    }

    static bool EndedPlan(const FObject& Goal)
    {
        const auto Status = String(Goal, TEXT("status"));
        return Status == TEXT("completed") || Status == TEXT("abandoned");
    }

    static bool PlanReviewScheduled(const FObject& Goal)
    {
        const auto Status = String(Goal, TEXT("status"));
        return Status == TEXT("active") || (Status == TEXT("paused") && Bool(Goal, TEXT("reviewWhilePaused")));
    }

    static bool MatchesJournalWrite(const FObject& Target, const FObject& Edit, const TCHAR* IdField)
    {
        return SameWireText(String(Target, TEXT("id")), String(Edit, IdField))
            && NumberOr(Target, TEXT("revision"), -1.) == NumberOr(Edit, TEXT("expectedRevision"), -1.);
    }

    static FObject JournalWriteTarget(const FObject& Edit, const TCHAR* IdField,
        const TCHAR* RevisionField = TEXT("expectedRevision"))
    {
        const auto Id = String(Edit, IdField);
        if (Id.IsEmpty()) return nullptr;
        const auto Target = MakeShared<FJsonObject>();
        Target->SetStringField(TEXT("id"), Id);
        Target->SetNumberField(TEXT("revision"), NumberOr(Edit, RevisionField, -1.));
        return Target;
    }

    static FString GoalDetailText(const FObject& Details, const TCHAR* Field)
    {
        double Value;
        return SameWireText(Field, TEXT("importance")) && Number(Details, Field, Value)
            ? FString::SanitizeFloat(Value) : String(Details, Field);
    }

    bool MatchesGoalDetails(const FObject& Submitted) const
    {
        if (!Submitted) return PlanDetailInputs.IsEmpty();
        if (Submitted->Values.Num() != PlanDetailInputs.Num()) return false;
        for (const auto& Input : PlanDetailInputs)
        {
            const auto Sent = Submitted->TryGetField(Input.Key);
            const auto Text = Input.Value.TrimStartAndEnd();
            if (!Sent) return false;
            if (SameWireText(Input.Key, TEXT("importance")) && !Text.IsEmpty())
            {
                double Raw, Value;
                if (!LexTryParseString(Raw, *Text) || !Sent->TryGetNumber(Value) || Raw != Value) return false;
            }
            else if (!SameWireText(Text, GoalDetailText(Submitted, *Input.Key))) return false;
        }
        return true;
    }

    bool WriteGoalDetails(FJsonObject& Edit)
    {
        if (PlanDetailInputs.IsEmpty()) return true;
        const auto Details = MakeShared<FJsonObject>();
        for (const auto& Input : PlanDetailInputs)
        {
            const auto Text = Input.Value.TrimStartAndEnd();
            if (Text.IsEmpty()) Details->SetField(Input.Key, MakeShared<FJsonValueNull>());
            else if (SameWireText(Input.Key, TEXT("importance")))
            {
                double Importance;
                if (!LexTryParseString(Importance, *Text) || !FMath::IsFinite(Importance) || Importance < 0. || Importance > 10.)
                {
                    Status = FText::FromString(TEXT("Choose an importance from 0 to 10."));
                    return false;
                }
                Details->SetNumberField(Input.Key, Importance);
            }
            else Details->SetStringField(Input.Key, Text);
        }
        Edit.SetObjectField(TEXT("details"), Details);
        return true;
    }

    void RenderGoalDetails(const FObject& Goal, bool bEdit)
    {
        const auto Details = Object(Goal, TEXT("details"));
        if (!bEdit && !Details) return;
        const auto Fields = SNew(SVerticalBox);
        const auto& Style = FMenuStyle::Get();
        static const TPair<const TCHAR*, const TCHAR*> Descriptions[] = {
            {TEXT("reason"), TEXT("Reason")},
            {TEXT("conditions"), TEXT("Conditions")}, {TEXT("progress"), TEXT("Progress")},
            {TEXT("importance"), TEXT("Importance (0–10)")},
        };
        for (const auto& Description : Descriptions)
        {
            const auto Field = Description.Key;
            const auto Label = Description.Value;
            const auto Existing = GoalDetailText(Details, Field);
            if (bEdit)
            {
                const auto* Draft = PlanDetailInputs.Find(Field);
                Fields->AddSlot().AutoHeight()[SNew(SEditableTextBox).Style(&Style.Field)
                    .Text(FText::FromString(Draft ? *Draft : Existing)).HintText(FText::FromString(Label))
                    .AccessibleText(FText::FromString(Label)).OnTextChanged_Lambda([this, Field](const FText& Text) {
                        PlanDetailInputs.Add(Field, Text.ToString());
                    })];
            }
            else if (!Existing.IsEmpty())
                Fields->AddSlot().AutoHeight()[SNew(STextBlock).AutoWrapText(true)
                    .Text(FText::FromString(FString(Label) + TEXT(" · ") + Existing))];
        }
        if (Fields->NumSlots()) Rows->AddSlot().AutoHeight()[SNew(SMenuDisclosure).InitiallyCollapsed(true)
            .HeaderContent()[SText(TEXT("Details"))].BodyContent()[Fields]];
    }

    void BeginPlan(const FObject& Goal)
    {
        bEditingPlan = true;
        PlanBeingEdited = Goal;
        PlanText = String(Goal, TEXT("objective"));
        bPlanTextEdited = false;
        bPlanNeedsCurrentRow = false;
        PlanParent.Reset();
        bPlanParentEdited = false;
        PlanReviewMinutes.Reset();
        PlanReviewRepeats.Reset();
        bClearPlanReview = false;
        PlanDetailInputs.Reset();
        RenderPlans();
        if (PlanEditor) FSlateApplication::Get().SetKeyboardFocus(PlanEditor, EFocusCause::SetDirectly);
    }

    void ClearPlanEdit()
    {
        bEditingPlan = false;
        PlanEditor.Reset();
        PlanText.Reset();
        bPlanTextEdited = false;
        bPlanNeedsCurrentRow = false;
        PlanBeingEdited.Reset();
        PlanParent.Reset();
        bPlanParentEdited = false;
        PlanReviewMinutes.Reset();
        PlanReviewRepeats.Reset();
        bClearPlanReview = false;
        PlanDetailInputs.Reset();
    }

    FObject FindPlan(const FString& Id) const
    {
        if (Id.IsEmpty()) return nullptr;
        for (const auto& Value : Array(PlansPage, TEXT("goals")))
        {
            const auto Goal = Record(Value);
            if (SameWireText(String(Goal, TEXT("id")), Id)) return Goal;
        }
        return nullptr;
    }

    bool HasCurrentPlansPage() const
    {
        return PlansPage && !bRefresh && !ActiveRead && ReadError.IsEmpty();
    }

    bool WriteJournalTiming(FJsonObject& Edit, const FString& Minutes, const FString& Repeats,
        const TCHAR* FirstField, const TCHAR* RepeatField)
    {
        double First = 0., Every = 0.;
        if ((!Minutes.IsEmpty() && (!LexTryParseString(First, *Minutes) || !FMath::IsFinite(First * 60.) || First <= 0.))
            || (!Repeats.IsEmpty() && (First <= 0. || !LexTryParseString(Every, *Repeats) || !FMath::IsFinite(Every * 60.) || Every <= 0.)))
        {
            Status = FText::FromString(TEXT("Use positive numbers and choose a first time before adding repeats."));
            return false;
        }
        if (First > 0.)
        {
            Edit.SetNumberField(FirstField, First * 60.);
            if (Every > 0.) Edit.SetNumberField(RepeatField, Every * 60.);
            else Edit.SetField(RepeatField, MakeShared<FJsonValueNull>());
        }
        return true;
    }

    static bool DraftTargetChanged(const FObject& Target, const FObject& Listed)
    {
        // A page only proves revisions of entries it includes. The command checks the exact target.
        return Target && Listed && NumberOr(Target, TEXT("revision"), -1.) != NumberOr(Listed, TEXT("revision"), -2.);
    }

    void KeepPlanEdits(const FObject& Reviewed)
    {
        if (bPlanNeedsCurrentRow && !HasCurrentPlansPage()) return;
        const auto Current = FindPlan(String(PlanBeingEdited, TEXT("id")));
        if (!Current || EndedPlan(Current) || !SameWireText(String(Reviewed, TEXT("id")), String(Current, TEXT("id")))
            || DraftTargetChanged(Reviewed, Current)) return;
        if (bPlanNeedsCurrentRow)
        {
            // The older version can include withdrawn text even after editing.
            bPlanTextEdited = false;
            PlanDetailInputs.Reset();
            PlanParent.Reset();
            bPlanParentEdited = false;
            JournalSource.Reset();
        }
        PlanBeingEdited = Current;
        if (!bPlanTextEdited) PlanText = String(Current, TEXT("objective"));
        bPlanNeedsCurrentRow = false;
        RenderPlans();
    }

    void SendPlan(const TCHAR* Action, const FObject& Goal)
    {
        if (!PlansPage || ActiveRead || GoalImpactRead || !CanSubmitCommand()) return;
        if (GoalImpact) { ClearGoalImpact(); RenderPlans(); }
        const bool bChangingText = FCString::Strcmp(Action, TEXT("create")) == 0 || FCString::Strcmp(Action, TEXT("revise")) == 0;
        if (bChangingText && Goal && bPlanNeedsCurrentRow) return;
        const FString Text = PlanText.TrimStartAndEnd();
        if (bChangingText && (Text.IsEmpty() || Text.Len() > 500))
        {
            Status = FText::FromString(TEXT("Describe your plan in 1 to 500 characters."));
            return;
        }
        if (bChangingText && Goal)
        {
            const auto Current = FindPlan(String(PlanBeingEdited, TEXT("id")));
            if ((Current && EndedPlan(Current)) || DraftTargetChanged(Goal, Current))
            {
                Status = FText::FromString(TEXT("The plan has changed. Review it before saving."));
                return;
            }
        }
        const auto Edit = MakeShared<FJsonObject>();
        Edit->SetStringField(TEXT("operation"), Action);
        Edit->SetField(TEXT("goalId"), MakeShared<FJsonValueNull>());
        Edit->SetField(TEXT("expectedRevision"), MakeShared<FJsonValueNull>());
        Edit->SetField(TEXT("objective"), MakeShared<FJsonValueNull>());
        if (Goal)
        {
            Edit->SetStringField(TEXT("goalId"), String(Goal, TEXT("id")));
            Edit->SetNumberField(TEXT("expectedRevision"), NumberOr(Goal, TEXT("revision"), -1));
        }
        if (bChangingText)
        {
            Edit->SetStringField(TEXT("objective"), Text);
            if (bPlanParentEdited)
            {
                if (PlanParent.IsEmpty()) Edit->SetField(TEXT("parentId"), MakeShared<FJsonValueNull>());
                else Edit->SetStringField(TEXT("parentId"), PlanParent);
            }
            if (bClearPlanReview)
            {
                Edit->SetField(TEXT("reviewAfterSeconds"), MakeShared<FJsonValueNull>());
                Edit->SetField(TEXT("reviewEverySeconds"), MakeShared<FJsonValueNull>());
            }
            else if (!WriteJournalTiming(*Edit, PlanReviewMinutes.TrimStartAndEnd(), PlanReviewRepeats.TrimStartAndEnd(),
                TEXT("reviewAfterSeconds"), TEXT("reviewEverySeconds"))) return;
            if (!WriteGoalDetails(*Edit)) return;
        }
        const auto Command = MakeShared<FJsonObject>();
        Command->SetStringField(TEXT("type"), TEXT("goal"));
        Command->SetObjectField(TEXT("goal"), Edit);
        if (bChangingText && !JournalSource.IsEmpty()) Command->SetStringField(TEXT("journalSource"), JournalSource);
        if (SameWireText(Action, TEXT("pause")) || SameWireText(Action, TEXT("complete")) || SameWireText(Action, TEXT("abandon")))
        {
            PreviewPlanChange(Command, Edit, String(Goal, TEXT("objective")));
            return;
        }
        SubmitCommand(Command);
    }

    void ClearGoalImpact()
    {
        if (GoalImpactRead) Status = FText::GetEmpty();
        GoalImpactRead = 0;
        GoalImpact.Reset();
        ImpactCommand.Reset();
        ImpactObjective.Reset();
    }

    void PreviewPlanChange(const TSharedPtr<FJsonObject>& Command, const TSharedPtr<FJsonObject>& Edit, const FString& Objective)
    {
        auto* Owner = Session.Get();
        if (!Owner) return;
        const auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("actorId"), Key.Actor);
        Body->SetObjectField(TEXT("previewGoal"), Edit);
        const uint64 Read = ++ReadSequence;
        GoalImpactRead = Read;
        Status = FText::FromString(TEXT("Checking what this plan will affect…"));
        if (!Owner->Read(EOpenLegendRead::Journal, Body,
            [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Read, Command, Objective](int32 Code, FObject Page)
            {
                const auto Reader = Weak.Pin();
                if (!Reader || Reader->GoalImpactRead != Read) return;
                Reader->GoalImpactRead = 0;
                if (!Reader->bMounted || !Reader->CanSubmitCommand()) { Reader->Status = FText::GetEmpty(); return; }
                const FObject Impact = Object(Page, TEXT("impact"));
                const auto Reference = String(Impact, TEXT("reference"));
                if (Code != 200 || !Bool(Page, TEXT("ok")) || Reference.IsEmpty())
                {
                    const auto Message = String(Page, TEXT("message"));
                    Reader->Status = FText::FromString(Message.IsEmpty() ? TEXT("Could not check what this plan will affect.") : Message);
                    return;
                }
                Reader->Status = FText::GetEmpty();
                Command->SetStringField(TEXT("expectedGoalImpact"), Reference);
                if (Array(Impact, TEXT("steps")).IsEmpty()) Reader->SubmitCommand(Command);
                else
                {
                    Reader->GoalImpact = Impact;
                    Reader->ImpactCommand = Command;
                    Reader->ImpactObjective = Objective;
                    Reader->RenderPlans();
                }
            }))
        {
            GoalImpactRead = 0;
            Status = FText::FromString(TEXT("Could not check what this plan will affect."));
        }
    }

    void BeginPrivateNote(const FObject& Note)
    {
        ClearPrivateNote();
        bEditingPrivateNote = true;
        PrivateNoteTarget = Note;
        PrivateNoteText = String(Note, TEXT("text"));
        RenderPlans();
        if (PrivateNoteEditor) FSlateApplication::Get().SetKeyboardFocus(PrivateNoteEditor, EFocusCause::SetDirectly);
    }

    void ClearPrivateNotePerson()
    {
        if (const auto Menu = PrivateNotePersonMenu.Pin()) Menu->SetIsOpen(false);
        PrivateNotePersonMenu.Reset();
        PrivateNoteSubject.Reset();
        PrivateNoteSubjectName.Reset();
    }

    void ClearPrivateNote()
    {
        ClearPrivateNotePerson();
        bEditingPrivateNote = false;
        PrivateNoteTarget.Reset();
        PrivateNoteText.Reset();
        bPrivateNoteTextEdited = false;
        bNeedsPrivateNoteText = false;
        PrivateNoteMinutes.Reset();
        PrivateNoteRepeats.Reset();
        PrivateNoteReminder = ENoteReminder::Keep;
        bRepeatNoteEncounter = false;
        PrivateNoteEditor.Reset();
    }

    FObject CurrentPrivateNote() const
    {
        const auto Id = String(PrivateNoteTarget, TEXT("id"));
        for (const auto& Value : Array(PlansPage, TEXT("entries")))
        {
            const auto Note = Record(Value);
            if (SameWireText(String(Note, TEXT("id")), Id)) return Note;
        }
        return nullptr;
    }

    static bool IsEncounterPerson(const FObject& Contact)
    {
        return String(Contact, TEXT("kind")) == TEXT("actor")
            && String(Object(Contact, TEXT("observation")), TEXT("kind")) == TEXT("current");
    }

    FObject EncounterPerson(const FString& Id) const
    {
        if (Id.IsEmpty()) return nullptr;
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        for (const auto& Value : Array(View, TEXT("entities")))
        {
            const auto Contact = Record(Value);
            if (SameWireText(String(Contact, TEXT("id")), Id) && IsEncounterPerson(Contact)) return Contact;
        }
        return nullptr;
    }

    TSharedRef<SWidget> MakeEncounterPersonMenu()
    {
        const auto& Style = FMenuStyle::Get();
        // Read eligible contacts on opening and check again on selection.
        // An open note does not subscribe to live sight changes just for this menu.
        const auto Menu = SNew(SMenuAnchor).Method(EPopupMethod::UseCurrentWindow).Placement(MenuPlacement_BelowAnchor)
            .OnGetMenuContent_Lambda([this]() -> TSharedRef<SWidget> {
                const auto View = Session.IsValid() ? Session->GetView() : nullptr;
                const auto Scope = String(Object(View, TEXT("access")), TEXT("scope"));
                const auto Choices = SNew(SVerticalBox);
                for (const auto& Value : Array(View, TEXT("entities")))
                {
                    const auto Contact = Record(Value);
                    if (!IsEncounterPerson(Contact)) continue;
                    const auto Id = String(Contact, TEXT("id"));
                    Choices->AddSlot().AutoHeight()[PlanButton(String(Contact, TEXT("name")), [this, Scope, Id] {
                        if (const auto Menu = PrivateNotePersonMenu.Pin()) Menu->SetIsOpen(false);
                        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
                        if (!bEditingPrivateNote || PrivateNoteReminder != ENoteReminder::Encounter
                            || !SameWireText(Scope, String(Object(View, TEXT("access")), TEXT("scope")))) return;
                        const auto Current = EncounterPerson(Id);
                        if (!Current)
                        {
                            Status = FText::FromString(TEXT("Bring the selected person into view before saving."));
                            return;
                        }
                        PrivateNoteSubject = Id;
                        PrivateNoteSubjectName = String(Current, TEXT("name"));
                    }, false)];
                }
                if (!Choices->NumSlots()) Choices->AddSlot().AutoHeight()[SText(TEXT("Bring someone into view to set this reminder."))];
                return SNew(SJadePane).Padding(FMargin(8))[SNew(SBox).MaxDesiredHeight(280)[
                    SNew(SScrollBox) + SScrollBox::Slot()[Choices]]];
            });
        PrivateNotePersonMenu = Menu;
        const TWeakPtr<SMenuAnchor> Weak = Menu;
        Menu->SetContent(SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.ControlLabel)
            .AccessibleText(FText::FromString(TEXT("Choose a person in view")))
            .Text_Lambda([this] { return FText::FromString(PrivateNoteSubjectName.IsEmpty()
                ? FString(TEXT("Choose a person in view")) : PrivateNoteSubjectName); })
            .OnClicked_Lambda([Weak] {
                if (const auto Anchor = Weak.Pin()) Anchor->SetIsOpen(!Anchor->IsOpen(), true);
                return FReply::Handled();
            }));
        return Menu;
    }

    void SendPrivateNote(const FObject& Note, const TCHAR* Change, double ExactSelection = -1., const FString& OccurrenceKey = {})
    {
        if (!PlansPage || ActiveRead || !CanSubmitCommand || !CanSubmitCommand() || !SubmitCommand) return;
        const bool bWrite = FCString::Strcmp(Change, TEXT("save")) == 0;
        const bool bRemove = FCString::Strcmp(Change, TEXT("remove")) == 0;
        const bool bLinkOnly = FCString::Strcmp(Change, TEXT("link")) == 0;
        auto Edit = MakeShared<FJsonObject>();
        if (Note)
        {
            Edit->SetStringField(TEXT("entryId"), String(Note, TEXT("id")));
            Edit->SetNumberField(TEXT("expectedRevision"), NumberOr(Note, TEXT("revision"), -1));
        }
        if (bWrite)
        {
            if (bNeedsPrivateNoteText)
            {
                Status = FText::FromString(TEXT("Find this note before saving, or enter replacement text."));
                return;
            }
            const FString Text = PrivateNoteText.TrimStartAndEnd();
            const FString Minutes = PrivateNoteMinutes.TrimStartAndEnd();
            const FString Repeats = PrivateNoteRepeats.TrimStartAndEnd();
            if (PrivateNoteReminder == ENoteReminder::Timed)
            {
                if (Minutes.IsEmpty())
                {
                    Status = FText::FromString(TEXT("Set the reminder time before saving."));
                    return;
                }
                if (!WriteJournalTiming(*Edit, Minutes, Repeats, TEXT("remindAfterSeconds"), TEXT("repeatSeconds"))) return;
            }
            else if (PrivateNoteReminder == ENoteReminder::Encounter)
            {
                if (!EncounterPerson(PrivateNoteSubject))
                {
                    Status = FText::FromString(TEXT("Choose a person who is in view."));
                    return;
                }
                const auto Condition = MakeShared<FJsonObject>();
                Condition->SetStringField(TEXT("subjectId"), PrivateNoteSubject);
                Condition->SetBoolField(TEXT("repeat"), bRepeatNoteEncounter);
                Edit->SetObjectField(TEXT("observeEncounter"), Condition);
            }
            else if (Text.IsEmpty() && JournalSource.IsEmpty() && !Object(Note, TEXT("encounterReminder"))
                && !NoteHasTime(Note))
            {
                Status = FText::FromString(TEXT("Write a note or choose a reminder."));
                return;
            }
            if (Text.Len() > 2000)
            {
                Status = FText::FromString(TEXT("Keep the note to 2,000 characters."));
                return;
            }
            Edit->SetStringField(TEXT("text"), Text);
        }
        else if (bRemove) Edit->SetBoolField(TEXT("remove"), true);
        else if (SameWireText(Change, TEXT("dismiss")))
        {
            Edit->SetNumberField(TEXT("occurrence"), ExactSelection);
            if (!OccurrenceKey.IsEmpty()) Edit->SetStringField(TEXT("occurrenceKey"), OccurrenceKey);
        }
        else if (SameWireText(Change, TEXT("unlink"))) Edit->SetNumberField(TEXT("removeLink"), ExactSelection);
        else if (SameWireText(Change, TEXT("hide"))) Edit->SetBoolField(TEXT("hidden"), !Bool(Note, TEXT("hidden")));
        else if (!bLinkOnly) Edit->SetField(Object(Note, TEXT("encounterReminder"))
            ? TEXT("observeEncounter") : TEXT("remindAfterSeconds"), MakeShared<FJsonValueNull>());
        const auto Command = MakeShared<FJsonObject>();
        Command->SetStringField(TEXT("type"), TEXT("journal"));
        Command->SetObjectField(TEXT("journal"), Edit);
        if ((bLinkOnly || bWrite) && !JournalSource.IsEmpty()) Command->SetStringField(TEXT("journalSource"), JournalSource);
        SubmitCommand(Command);
    }

    static bool NoteHasTime(const FObject& Note)
    {
        double Time;
        return Number(Note, TEXT("remindAt"), Time);
    }

    void RenderPrivateNotes(bool bCanEdit, const TMap<double, int32>& SharedTimes)
    {
        const auto& Style = FMenuStyle::Get();
        Rows->AddSlot().AutoHeight().Padding(0, 12, 0, 0)[Heading(TEXT("Private notes and reminders"))];
        AddLine(TEXT("Only you can read these. They don’t change what your character knows."));
        if (Bool(PlanReminder, TEXT("otherDue"))) AddLine(TEXT("More than one reminder is due."));
        if (bEditingPrivateNote && bCanEdit)
        {
            const auto Newer = CurrentPrivateNote();
            const bool bStale = DraftTargetChanged(PrivateNoteTarget, Newer);
            if (bNeedsPrivateNoteText && Newer && !bStale)
            {
                PrivateNoteText = String(Newer, TEXT("text"));
                bNeedsPrivateNoteText = false;
            }
            const auto Target = Newer && !bStale ? Newer : PrivateNoteTarget;
            Rows->AddSlot().AutoHeight().Padding(0, 4)[SAssignNew(PrivateNoteEditor, SEditableTextBox)
                .Style(&Style.Field).Text(FText::FromString(PrivateNoteText))
                .HintText(FText::FromString(TEXT("Private note"))).AccessibleText(FText::FromString(TEXT("Private note")))
                .OnTextChanged_Lambda([this](const FText& Text) {
                    if (SameWireText(PrivateNoteText, Text.ToString())) return;
                    PrivateNoteText = Text.ToString();
                    bPrivateNoteTextEdited = true;
                    bNeedsPrivateNoteText = false;
                })];
            const bool bHasReminder = NoteHasTime(Target) || Object(Target, TEXT("encounterReminder"));
            TArray<FMenuChoice> ReminderModes{
                {TEXT("keep"), bHasReminder ? TEXT("Keep current reminder") : TEXT("No reminder")},
                {TEXT("timed"), TEXT("After some time")}, {TEXT("encounter"), TEXT("Next recognized encounter")},
            };
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[SNew(SMenuChoice).Name(TEXT("Reminder"))
                .Options(MoveTemp(ReminderModes)).Current([this] {
                    return FString(PrivateNoteReminder == ENoteReminder::Timed ? TEXT("timed")
                        : PrivateNoteReminder == ENoteReminder::Encounter ? TEXT("encounter") : TEXT("keep"));
                }).Change([this](FString Value) {
                    const auto Mode = Value == TEXT("timed") ? ENoteReminder::Timed
                        : Value == TEXT("encounter") ? ENoteReminder::Encounter : ENoteReminder::Keep;
                    if (Mode == PrivateNoteReminder) return;
                    PrivateNoteReminder = Mode;
                    RenderPlans();
                })];
            if (PrivateNoteReminder == ENoteReminder::Timed)
            {
                Rows->AddSlot().AutoHeight()[SNew(SEditableTextBox).Style(&Style.Field)
                    .Text(FText::FromString(PrivateNoteMinutes))
                    .HintText(FText::FromString(TEXT("Remind me in (game minutes)")))
                    .AccessibleText(FText::FromString(TEXT("Remind me in game minutes")))
                    .OnTextChanged_Lambda([this](const FText& Text) { PrivateNoteMinutes = Text.ToString(); })];
                Rows->AddSlot().AutoHeight()[SNew(SEditableTextBox).Style(&Style.Field)
                    .Text(FText::FromString(PrivateNoteRepeats))
                    .HintText(FText::FromString(TEXT("Repeat every (game minutes, optional)")))
                    .AccessibleText(FText::FromString(TEXT("Repeat every (game minutes, optional)")))
                    .OnTextChanged_Lambda([this](const FText& Text) { PrivateNoteRepeats = Text.ToString(); })];
            }
            else if (PrivateNoteReminder == ENoteReminder::Encounter)
            {
                Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[MakeEncounterPersonMenu()];
                TArray<FMenuChoice> Frequencies{{TEXT("once"), TEXT("Once")}, {TEXT("repeat"), TEXT("Repeat on later encounters")}};
                Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[SNew(SMenuChoice).Name(TEXT("Encounter reminder frequency"))
                    .Options(MoveTemp(Frequencies)).Current([this] { return FString(bRepeatNoteEncounter ? TEXT("repeat") : TEXT("once")); })
                    .Change([this](FString Value) { bRepeatNoteEncounter = Value == TEXT("repeat"); })];
            }
            const auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6.f, 4.f));
            if (bStale)
            {
                AddLine(TEXT("The note changed while you were editing."));
                if (Newer)
                {
                    AddLine(String(Newer, TEXT("text")));
                    Buttons->AddSlot()[PlanButton(TEXT("Keep edits for the current version"), [this, Newer] {
                        PrivateNoteTarget = Newer;
                        if (!bPrivateNoteTextEdited) PrivateNoteText = String(Newer, TEXT("text"));
                        bNeedsPrivateNoteText = false;
                        RenderPlans();
                    }, true)];
                }
            }
            else
                Buttons->AddSlot()[PlanButton(TEXT("Save note"), [this] { SendPrivateNote(PrivateNoteTarget, TEXT("save")); }, true)];
            Buttons->AddSlot()[PlanButton(TEXT("Cancel edits"), [this] { ClearPrivateNote(); RenderPlans(); }, false)];
            Rows->AddSlot().AutoHeight()[Buttons];
        }
        else if (bCanEdit && PlanAfter.IsEmpty())
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Write a note"), [this] { BeginPrivateNote(nullptr); }, true)];

        const auto& Entries = Array(PlansPage, TEXT("entries"));
        if (PlansPage && Entries.IsEmpty() && PlansFiltered()) AddLine(TEXT("No private notes match on this page."));
        for (const auto& Value : Entries)
        {
            const auto Note = Record(Value);
            if (!Note) continue;
            AddLine(String(Note, TEXT("text")));
            if (Bool(Note, TEXT("hidden"))) AddLine(TEXT("Hidden"));
            const auto At = GameTime(Note, TEXT("remindAt"));
            const auto Encounter = Object(Note, TEXT("encounterReminder"));
            const double Every = NumberOr(Note, TEXT("repeatSeconds"), 0.);
            const bool bDue = PlanReminder && SameWireText(String(Note, TEXT("id")), String(PlanReminder, TEXT("id")))
                && NumberOr(Note, TEXT("revision"), -1.) == NumberOr(PlanReminder, TEXT("revision"), -2.);
            if (Encounter) AddLine(bDue ? TEXT("Encounter reminder due") : Bool(Encounter, TEXT("repeat"))
                ? TEXT("Reminds you at recognized encounters") : TEXT("Reminds you at the next recognized encounter"));
            if (!At.IsEmpty())
            {
                const double DueAt = NumberOr(Note, TEXT("remindAt"), 0.);
                Rows->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                    .Text_Lambda([this, DueAt, At] {
                        const auto Clock = Object(Session.IsValid() ? Session->GetView() : nullptr, TEXT("clock"));
                        const bool bDue = NumberOr(Clock, TEXT("seconds"), -1.) >= DueAt;
                        return FText::FromString((bDue ? TEXT("Reminder due ") : TEXT("Reminder ")) + At);
                    })];
                if (SharedTimes.FindRef(DueAt) > 1) AddLine(TEXT("Shares this time with another entry on this page"));
            }
            if (Every > 0.) AddLine(TEXT("Repeats every ") + FText::AsNumber(Every / 60.).ToString() + TEXT(" game minutes"));
            const auto Missed = bDue ? NumberOr(PlanReminder, TEXT("missed"), 0.) : 0.;
            if (Missed > 0.) AddLine(TEXT("Earlier reminders missed ") + FText::AsNumber(Missed).ToString());
            const auto& Links = Array(Note, TEXT("linkSlots"));
            if (ReadJournalLink) for (int32 AtLink = 0; AtLink < Links.Num(); ++AtLink)
            {
                const auto& LinkValue = Links[AtLink];
                double Slot;
                if (!LinkValue || !LinkValue->TryGetNumber(Slot)) continue;
                const auto Link = MakeShared<FJsonObject>();
                Link->SetStringField(TEXT("id"), String(Note, TEXT("id")));
                Link->SetNumberField(TEXT("revision"), NumberOr(Note, TEXT("revision"), -1.));
                Link->SetNumberField(TEXT("index"), Slot);
                const auto LinkActions = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6.f, 4.f));
                LinkActions->AddSlot()[PlanButton(Links.Num() == 1 ? FString(TEXT("Read linked memory"))
                    : FString::Printf(TEXT("Read linked memory %d"), AtLink + 1), [this, Link] { ReadJournalLink(Link); }, false)];
                if (bCanEdit) LinkActions->AddSlot()[PlanButton(Links.Num() == 1 ? FString(TEXT("Remove link"))
                    : FString::Printf(TEXT("Remove link %d"), AtLink + 1), [this, Note, Slot] { SendPrivateNote(Note, TEXT("unlink"), Slot); }, true)];
                Rows->AddSlot().AutoHeight()[LinkActions];
            }
            if (!bCanEdit) continue;
            const auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6.f, 4.f));
            if (!bEditingPrivateNote && !JournalSource.IsEmpty())
                Buttons->AddSlot()[PlanButton(TEXT("Link selected memory"), [this, Note] { SendPrivateNote(Note, TEXT("link")); }, true)];
            if (!bEditingPrivateNote)
                Buttons->AddSlot()[PlanButton(TEXT("Edit note"), [this, Note] { BeginPrivateNote(Note); }, true)];
            if (bDue)
                Buttons->AddSlot()[PlanButton(TEXT("Dismiss reminder"), [this, Note, Occurrence = NumberOr(PlanReminder, TEXT("occurrence"), -1.),
                    OccurrenceKey = String(PlanReminder, TEXT("occurrenceKey"))] {
                    SendPrivateNote(Note, TEXT("dismiss"), Occurrence, OccurrenceKey);
                }, true)];
            if (!At.IsEmpty() || Encounter) Buttons->AddSlot()[PlanButton(Every > 0. || Bool(Encounter, TEXT("repeat"))
                ? TEXT("Stop reminders") : TEXT("Remove reminder"),
                [this, Note] { SendPrivateNote(Note, TEXT("stop")); }, true)];
            Buttons->AddSlot()[PlanButton(Bool(Note, TEXT("hidden")) ? TEXT("Show note") : TEXT("Hide note"),
                [this, Note] { SendPrivateNote(Note, TEXT("hide")); }, true)];
            Buttons->AddSlot()[SNew(SMenuDisclosure).InitiallyCollapsed(true).HeaderContent()[SText(TEXT("Delete note"))]
                .BodyContent()[PlanButton(TEXT("Delete this note"), [this, Note] { SendPrivateNote(Note, TEXT("remove")); }, true)]];
            Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 5)[Buttons];
        }
        if (!PlanAfter.IsEmpty())
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Recent notes"), [this] {
                PlanAfter.Reset(); Request(false);
            }, false)];
        const auto Next = String(PlansPage, TEXT("next"));
        if (!Next.IsEmpty())
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(PlansFiltered() ? TEXT("Search older notes") : TEXT("Older notes"), [this, Next] {
                PlanAfter = Next; Request(false);
            }, false)];
    }

    bool PlansFiltered() const { return !PlanQuery.IsEmpty() || PlanFrom.IsSet(); }

    void SearchPlans(bool bClear = false)
    {
        if (ActiveRead || Key.Scope.IsEmpty()) return;
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto Clock = Object(View, TEXT("clock"));
        const auto Query = bClear ? FString() : PlanSearchText.TrimStartAndEnd();
        const auto Day = bClear ? FString() : PlanDayText.TrimStartAndEnd();
        TOptional<double> Start, End;
        if (!Day.IsEmpty())
        {
            int32 ParsedDay;
            if (!LexTryParseString(ParsedDay, *Day) || ParsedDay < 1)
            {
                Status = FText::FromString(TEXT("Choose a valid scheduled day."));
                return;
            }
            const double Midnight = (static_cast<double>(ParsedDay) - 1.) * 86400.
                - NumberOr(Clock, TEXT("offsetHours"), 0.) * 3600.;
            if (Midnight + 86400. <= 0.)
            {
                Status = FText::FromString(TEXT("Choose a valid scheduled day."));
                return;
            }
            Start = FMath::Max(0., Midnight);
            End = Midnight + 86400.;
        }
        if (Query.Len() > 128)
        {
            Status = FText::FromString(TEXT("Use up to 128 characters to search."));
            return;
        }
        if (bClear) { PlanSearchText.Reset(); PlanDayText.Reset(); }
        PlanQuery = Query;
        PlanFrom = Start;
        PlanBefore = End;
        PlanAfter.Reset();
        GoalAfter.Reset();
        PlansPage.Reset();
        ClearGoalImpact();
        RenderPlans();
        Request(false);
    }

    void RenderPlans()
    {
        const auto& Style = FMenuStyle::Get();
        const bool bFocusEditor = PlanEditor && PlanEditor->HasKeyboardFocus();
        const bool bFocusNote = PrivateNoteEditor && PrivateNoteEditor->HasKeyboardFocus();
        PlanEditor.Reset();
        PrivateNoteEditor.Reset();
        Rows->ClearChildren();
        Rows->AddSlot().AutoHeight()[Heading(TEXT("Your plans"))];
        const auto Search = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6.f, 4.f));
        Search->AddSlot()[SNew(SEditableTextBox).Style(&Style.Field).MinDesiredWidth(190)
            .Text(FText::FromString(PlanSearchText)).HintText(FText::FromString(TEXT("Search plans and notes…")))
            .AccessibleText(FText::FromString(TEXT("Search plans and private notes")))
            .OnTextChanged_Lambda([this](const FText& Text) { PlanSearchText = Text.ToString(); })
            .OnTextCommitted_Lambda([this](const FText&, ETextCommit::Type Commit) { if (Commit == ETextCommit::OnEnter) SearchPlans(); })];
        Search->AddSlot()[SNew(SEditableTextBox).Style(&Style.Field).MinDesiredWidth(110)
            .Text(FText::FromString(PlanDayText)).HintText(FText::FromString(TEXT("Scheduled day")))
            .AccessibleText(FText::FromString(TEXT("Scheduled day")))
            .OnTextChanged_Lambda([this](const FText& Text) { PlanDayText = Text.ToString(); })
            .OnTextCommitted_Lambda([this](const FText&, ETextCommit::Type Commit) { if (Commit == ETextCommit::OnEnter) SearchPlans(); })];
        Search->AddSlot()[PlanButton(TEXT("Search"), [this] { SearchPlans(); }, false)];
        if (PlansFiltered()) Search->AddSlot()[PlanButton(TEXT("Clear filters"), [this] { SearchPlans(true); }, false)];
        Search->AddSlot()[PlanButton(bIncludeHiddenPlans ? TEXT("Hide hidden notes") : TEXT("Show hidden notes"), [this] {
            bIncludeHiddenPlans = !bIncludeHiddenPlans;
            PlanAfter.Reset(); GoalAfter.Reset(); Request(false);
        }, false)];
        Rows->AddSlot().AutoHeight()[Search];
        if (FindConversation)
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Find a conversation"), FindConversation, false)];
        if (const auto Saved = !bJournalReadDenied && JournalDraftOwner && RetainedJournalCommand
            ? RetainedJournalCommand() : nullptr)
        {
            const auto Goal = Object(Saved, TEXT("goal"));
            const FString Id = String(Goal, TEXT("goalId"));
            if (!bEditingPlan && (Id.IsEmpty() || (HasCurrentPlansPage()
                && MatchesJournalWrite(FindPlan(Id), Goal, TEXT("goalId")))))
                AddLine(String(Goal, TEXT("objective")));
            if (!bEditingPrivateNote) AddLine(String(Object(Saved, TEXT("journal")), TEXT("text")));
        }
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const bool bCanEdit = !bJournalReadDenied && JournalDraftOwner
            && Bool(Object(View, TEXT("access")), TEXT("controlling"));
        if (bCanEdit && !JournalSource.IsEmpty())
        {
            AddLine(TEXT("Save the selected memory here or attach it when saving a plan or note."));
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Save linked memory"), [this] { SendPrivateNote(nullptr, TEXT("link")); }, true)];
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Clear selected memory"), [this] { JournalSource.Reset(); RenderPlans(); }, true)];
        }
        if (bCanEdit && GoalImpact && ImpactCommand)
        {
            Rows->AddSlot().AutoHeight()[Heading(ImpactObjective)];
            for (const auto& Value : Array(GoalImpact, TEXT("steps")))
            {
                const auto Step = Record(Value);
                const auto State = String(Step, TEXT("state"));
                const TCHAR* Outcome = State == TEXT("will-stop") ? TEXT("will stop")
                    : State == TEXT("will-wait") ? TEXT("will wait")
                    : State == TEXT("will-continue") ? TEXT("will continue") : TEXT("is already running");
                AddLine(FString::Printf(TEXT("%s %d %s."), Bool(Step, TEXT("suspended")) ? TEXT("Interrupted step") : TEXT("Step"),
                    static_cast<int32>(NumberOr(Step, TEXT("position"), 0.)), Outcome));
            }
            const auto Operation = String(Object(ImpactCommand, TEXT("goal")), TEXT("operation"));
            const TCHAR* Confirm = Operation == TEXT("pause") ? TEXT("Confirm pause")
                : Operation == TEXT("complete") ? TEXT("Confirm completion") : TEXT("Confirm abandon");
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(Confirm, [this] {
                const auto Command = ImpactCommand;
                ClearGoalImpact(); RenderPlans();
                if (Command) SubmitCommand(Command);
            }, true)];
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Keep current plan"), [this] {
                ClearGoalImpact(); RenderPlans();
            }, false)];
        }
        const auto Current = bCanEdit && bEditingPlan && (!bPlanNeedsCurrentRow || HasCurrentPlansPage())
            ? FindPlan(String(PlanBeingEdited, TEXT("id"))) : nullptr;
        const bool bStale = DraftTargetChanged(PlanBeingEdited, Current);
        if (bPlanNeedsCurrentRow && Current && !bStale && !EndedPlan(Current))
        {
            PlanBeingEdited = Current;
            if (!bPlanTextEdited) PlanText = String(Current, TEXT("objective"));
            bPlanNeedsCurrentRow = false;
        }
        if (bCanEdit && bEditingPlan && bPlanNeedsCurrentRow)
        {
            if (!Current) AddLine(TEXT("Find this plan in the Journal to resume editing, or cancel your edits."));
            else if (EndedPlan(Current)) AddLine(TEXT("This plan has ended."));
            else
            {
                AddLine(TEXT("The plan changed. You can keep your timing edits with the current wording."));
                AddLine(String(Current, TEXT("objective")));
                Rows->AddSlot().AutoHeight()[PlanButton(TEXT("Keep timing edits"), [this, Current] { KeepPlanEdits(Current); }, true)];
            }
            Rows->AddSlot().AutoHeight()[PlanButton(TEXT("Cancel edits"), [this] { ClearPlanEdit(); RenderPlans(); }, false)];
        }
        else if (bCanEdit && bEditingPlan)
        {
            const auto Target = Current && !bStale ? Current : PlanBeingEdited;
            const auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6.f, 4.f));
            Rows->AddSlot().AutoHeight().Padding(0, 4)[
                SAssignNew(PlanEditor, SEditableTextBox).Style(&Style.Field)
                .Text(FText::FromString(PlanText)).HintText(FText::FromString(TEXT("What do you want to do?")))
                .AccessibleText(FText::FromString(TEXT("Plan description")))
                .OnTextChanged_Lambda([this](const FText& Text) {
                    if (SameWireText(PlanText, Text.ToString())) return;
                    PlanText = Text.ToString();
                    bPlanTextEdited = true;
                })];
            Rows->AddSlot().AutoHeight()[SNew(SEditableTextBox).Style(&Style.Field)
                .Text(FText::FromString(PlanReviewMinutes)).HintText(FText::FromString(TEXT("Reconsider in (game minutes)")))
                .AccessibleText(FText::FromString(TEXT("Reconsider in game minutes")))
                .OnTextChanged_Lambda([this](const FText& Text) { PlanReviewMinutes = Text.ToString(); bClearPlanReview = false; })];
            Rows->AddSlot().AutoHeight()[SNew(SEditableTextBox).Style(&Style.Field)
                .Text(FText::FromString(PlanReviewRepeats)).HintText(FText::FromString(TEXT("Repeat every (game minutes, optional)")))
                .AccessibleText(FText::FromString(TEXT("Repeat every (game minutes, optional)")))
                .OnTextChanged_Lambda([this](const FText& Text) { PlanReviewRepeats = Text.ToString(); bClearPlanReview = false; })];
            if (bClearPlanReview || !GameTime(Target, TEXT("reviewAt")).IsEmpty())
                Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(bClearPlanReview ? TEXT("Keep scheduled review") : TEXT("Remove scheduled review"), [this] {
                    bClearPlanReview = !bClearPlanReview;
                    if (bClearPlanReview) { PlanReviewMinutes.Reset(); PlanReviewRepeats.Reset(); }
                    RenderPlans();
                }, true)];
            RenderGoalDetails(Target, true);
            TArray<FMenuChoice> Parents{{TEXT(""), TEXT("None")}};
            const FString CurrentParent = String(Target, TEXT("parentId"));
            const FString& SelectedParent = bPlanParentEdited ? PlanParent : CurrentParent;
            bool bFoundParent = SelectedParent.IsEmpty();
            for (const auto& Value : Array(PlansPage, TEXT("goals")))
            {
                const auto Goal = Record(Value);
                const auto Id = String(Goal, TEXT("id"));
                if (EndedPlan(Goal) || SameWireText(Id, String(PlanBeingEdited, TEXT("id")))) continue;
                bFoundParent |= SameWireText(SelectedParent, Id);
                Parents.Add({Id, String(Goal, TEXT("objective"))});
            }
            if (!bFoundParent)
                Parents.Add({SelectedParent, bPlanParentEdited ? TEXT("Selected parent plan") : TEXT("Current parent plan")});
            if (Parents.Num() > 1) Rows->AddSlot().AutoHeight()[SNew(SMenuChoice).Name(TEXT("Part of a plan"))
                .Options(MoveTemp(Parents))
                .Current([this, CurrentParent] { return bPlanParentEdited ? PlanParent : CurrentParent; })
                .Change([this](FString Parent) { PlanParent = MoveTemp(Parent); bPlanParentEdited = true; })];
            if (bStale)
            {
                AddLine(TEXT("The plan changed while you were editing."));
                if (Current) AddLine(String(Current, TEXT("objective")));
                if (Current && !EndedPlan(Current))
                    Buttons->AddSlot()[PlanButton(TEXT("Keep edits for the current version"),
                        [this, Current] { KeepPlanEdits(Current); }, true)];
            }
            else
                Buttons->AddSlot()[PlanButton(PlanBeingEdited ? TEXT("Save changes") : TEXT("Add plan"), [this] {
                    SendPlan(PlanBeingEdited ? TEXT("revise") : TEXT("create"), PlanBeingEdited);
                }, true)];
            Buttons->AddSlot()[PlanButton(TEXT("Cancel edits"), [this] { ClearPlanEdit(); RenderPlans(); }, false)];
            Rows->AddSlot().AutoHeight()[Buttons];
        }
        else if (bCanEdit)
        {
            Rows->AddSlot().AutoHeight()[PlanButton(TEXT("New plan"), [this] { BeginPlan(nullptr); }, true)];
        }
        const auto& Goals = Array(PlansPage, TEXT("goals"));
        TMap<double, int32> SharedTimes;
        const auto CountTimes = [&SharedTimes](const auto& Entries, const TCHAR* Field, bool bGoals) {
            for (const auto& Value : Entries)
            {
                const auto Entry = Record(Value);
                if (bGoals && !PlanReviewScheduled(Entry)) continue;
                double At;
                if (Number(Entry, Field, At)) ++SharedTimes.FindOrAdd(At);
            }
        };
        CountTimes(Goals, TEXT("reviewAt"), true);
        CountTimes(Array(PlansPage, TEXT("entries")), TEXT("remindAt"), false);
        if (Bool(PlansPage, TEXT("scanLimited"))) AddLine(TEXT("Only part of your Journal was searched. Open an older page to continue."));
        if (PlansPage && Goals.IsEmpty()) AddLine(PlansFiltered() ? TEXT("No plans match on this page.") : TEXT("You have no saved plans."));
        for (const bool bPast : {false, true})
        {
            bool bHeading = false;
            for (const auto& Value : Goals)
            {
                const auto Goal = Record(Value);
                if (!Goal || EndedPlan(Goal) != bPast) continue;
                if (bPast && !bHeading)
                {
                    Rows->AddSlot().AutoHeight().Padding(0, 12, 0, 0)[Heading(TEXT("Past plans"))];
                    bHeading = true;
                }
                Rows->AddSlot().AutoHeight().Padding(0, 7, 0, 0)[Heading(String(Goal, TEXT("objective")))];
                const auto GoalStatus = String(Goal, TEXT("status"));
                const bool bActive = GoalStatus == TEXT("active");
                AddLine(bActive ? TEXT("Active") : GoalStatus == TEXT("paused") ? TEXT("Paused")
                    : GoalStatus == TEXT("completed") ? TEXT("Done") : TEXT("Abandoned"));
                const auto At = GameTime(Goal, TEXT("reviewAt"));
                const bool bScheduledReview = PlanReviewScheduled(Goal);
                if (!At.IsEmpty()) AddLine((bScheduledReview ? TEXT("Review ") : TEXT("Saved review time ")) + At);
                double ReviewAt;
                if (bScheduledReview && Number(Goal, TEXT("reviewAt"), ReviewAt) && SharedTimes.FindRef(ReviewAt) > 1)
                    AddLine(TEXT("Shares this time with another entry on this page"));
                const double Every = NumberOr(Goal, TEXT("reviewEverySeconds"), 0.);
                if (Every > 0.) AddLine((bScheduledReview ? TEXT("Repeats every ") : TEXT("Saved repeat interval "))
                    + FText::AsNumber(Every / 60.).ToString() + TEXT(" game minutes"));
                RenderGoalDetails(Goal, false);
                if (!bCanEdit) continue;
                const auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6.f, 4.f));
                if (!bPast && !bEditingPlan)
                    Buttons->AddSlot()[PlanButton(TEXT("Edit"), [this, Goal] { BeginPlan(Goal); }, true)];
                Buttons->AddSlot()[PlanButton(bActive ? TEXT("Pause") : bPast ? TEXT("Reopen") : TEXT("Resume"),
                    [this, Goal, bActive] { SendPlan(bActive ? TEXT("pause") : TEXT("resume"), Goal); }, true)];
                if (!bPast)
                {
                    Buttons->AddSlot()[PlanButton(TEXT("Mark done"), [this, Goal] { SendPlan(TEXT("complete"), Goal); }, true)];
                    Buttons->AddSlot()[PlanButton(TEXT("Abandon"), [this, Goal] { SendPlan(TEXT("abandon"), Goal); }, true)];
                }
                Rows->AddSlot().AutoHeight()[Buttons];
            }
        }
        if (!GoalAfter.IsEmpty())
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Recent plans"), [this] {
                GoalAfter.Reset(); Request(false);
            }, false)];
        const auto GoalNext = String(PlansPage, TEXT("goalNext"));
        if (!GoalNext.IsEmpty())
            Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(PlansFiltered() ? TEXT("Search older plans") : TEXT("Older plans"), [this, GoalNext] {
                GoalAfter = GoalNext; Request(false);
            }, false)];
        RenderPrivateNotes(bCanEdit, SharedTimes);
        Rows->AddSlot().AutoHeight().Padding(0, 8, 0, 0)[SAssignNew(PlanTrade, SBox)];
        LastPlanOffers.Reset();
        RenderPlanTrade(View);
        if (bFocusEditor && PlanEditor) FSlateApplication::Get().SetKeyboardFocus(PlanEditor, EFocusCause::SetDirectly);
        if (bFocusNote && PrivateNoteEditor) FSlateApplication::Get().SetKeyboardFocus(PrivateNoteEditor, EFocusCause::SetDirectly);
    }

    void RenderPlanTrade(const FObject& View)
    {
        if (!PlanTrade) return;
        const auto Player = Object(View, TEXT("player"));
        const auto Current = Player ? Player->TryGetField(TEXT("itemOffers")) : nullptr;
        if (LastPlanOffers.Pin() == Current) return;
        LastPlanOffers = Current;
        const auto& Offers = Array(Player, TEXT("itemOffers"));
        if (Offers.IsEmpty())
        {
            PlanTrade->SetContent(SNullWidget::NullWidget);
            return;
        }
        const auto List = SNew(SVerticalBox);
        for (const auto& Value : Offers)
        {
            const auto Offer = Record(Value);
            const auto Command = Object(Offer, TEXT("command"));
            const auto Op = String(Command, TEXT("handoverOperation"));
            if (Op != TEXT("decline") && Op != TEXT("withdraw")) continue;
            List->AddSlot().AutoHeight().Padding(0, 5, 0, 0)[
                Heading(Bool(Offer, TEXT("incoming")) ? TEXT("Offer to you") : TEXT("Your offer"))];
            for (const auto* Side : {TEXT("give"), TEXT("receive")})
            {
                TArray<FString> Lines;
                for (const auto& Entry : Array(Offer, Side))
                {
                    FString Line;
                    if (Entry && Entry->TryGetString(Line)) Lines.Add(MoveTemp(Line));
                }
                if (Lines.IsEmpty()) continue;
                const FString Text = (SameWireText(Side, TEXT("give")) ? TEXT("You give ") : TEXT("You receive "))
                    + FString::Join(Lines, TEXT(", "));
                List->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(Text)).AutoWrapText(true)];
            }
            const FString At = GameTime(Offer, TEXT("expiresAt"));
            if (!At.IsEmpty())
                List->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(TEXT("Ends ") + At)).AutoWrapText(true)];
            List->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(
                Op == TEXT("decline") ? TEXT("Decline") : TEXT("Withdraw"),
                [this, Command] { if (SubmitCommand && CanEndTrade && CanEndTrade()) SubmitCommand(MakeShared<FJsonObject>(*Command)); },
                true, true)];
        }
        PlanTrade->SetContent(SNew(SMenuDisclosure).InitiallyCollapsed(true)
            .HeaderContent()[SText(TEXT("Trade offers"))].BodyContent()[List]);
    }

    bool FilteredEvents() const { return !RecordQuery.IsEmpty() || !EventCategory.IsEmpty(); }

    void ReloadFirst()
    {
        Invalidate();
        if (Key.Scope.IsEmpty()) return;
        if (ActiveRead) bRefresh = true;
        else Request(false);
    }

    void RefreshInventory(bool bFirst = false)
    {
        if (bNeedsInspection) return;
        if (bFirst) { ++InventoryChoice; InventoryStart.Reset(); Scroll->ScrollToStart(); }
        // Keep the last permitted page in view while its replacements are read.
        // A new request revision immediately retires commands on that page.
        ++Revision;
        InventoryCursor.Reset();
        bRefresh = true;
        if (bMounted && !ActiveRead && !Key.Scope.IsEmpty()) Request(false);
    }

    void Request(bool bOlder, int32 Method = 0, bool bNewer = false)
    {
        auto* Owner = Session.Get();
        if (!Owner || !IsPaged()) return;
        if (Selected == EReading::Plans) ClearGoalImpact();
        bRefresh = false;
        ReadError = FText::GetEmpty();
        const uint64 Read = ++ReadSequence;
        ActiveRead = Read;
        Started = FPlatformTime::Seconds();
        const uint64 Candidate = ++Revision;
        if (Selected == EReading::Inventory)
        {
            if (InitialInventory)
            {
                // Reuse the scoped page that authorized opening or raising this bag.
                const auto Initial = MoveTemp(InitialInventory);
                Finish(Read, Candidate, 200, Initial, Key.Revision, false);
                return;
            }
            if (!Rows->NumSlots()) AddEmptyInventorySlots(MakeInventoryGrid(), 0);
        }
        auto Completion = [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Read, Candidate,
            JournalRevision = Key.Revision, bOlder](int32 Code, FObject Result)
        {
            if (auto Reader = Weak.Pin()) Reader->Finish(Read, Candidate, Code, Result, JournalRevision, bOlder);
        };

        const auto StillReading = [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Read] {
            const auto Self = Weak.Pin();
            return Self && Self->bMounted && Self->ActiveRead == Read;
        };
        bool bSent;
        if (Selected == EReading::Events)
        {
            FString Query;
            TArray<FString> Parameters;
            if (bNewer) Parameters.Add(TEXT("cursor=") + OpenLegendWire::UrlEncode(NewerEvents));
            else if (!bOlder && EventAt) Parameters.Add(TEXT("at=") + FString::SanitizeFloat(*EventAt));
            if (bOlder && !EventsCursor.IsEmpty()) Parameters.Add(TEXT("cursor=") + OpenLegendWire::UrlEncode(EventsCursor));
            if (!RecordQuery.IsEmpty()) Parameters.Add(TEXT("q=") + OpenLegendWire::UrlEncode(RecordQuery));
            if (!EventCategory.IsEmpty()) Parameters.Add(TEXT("category=") + OpenLegendWire::UrlEncode(EventCategory));
            if (Parameters.Num()) Query = TEXT("?") + FString::Join(Parameters, TEXT("&"));
            bSent = Owner->ReadGet(EOpenLegendRead::WorldEvents, Query, MoveTemp(Completion), StillReading);
        }
        else if (Selected == EReading::Journal)
        {
            FString Query;
            if (bOlder && Older.IsSet() && Watermark.IsSet())
            {
                Query = FString::Printf(TEXT("?before=%llu&watermark=%llu"),
                    static_cast<unsigned long long>(Older.GetValue()),
                    static_cast<unsigned long long>(Watermark.GetValue()));
            }
            bSent = Owner->ReadGet(EOpenLegendRead::History, Query, MoveTemp(Completion), StillReading);
        }
        else if (Selected == EReading::Activity)
        {
            auto Body = MakeShared<FJsonObject>();
            Body->SetStringField(TEXT("actorId"), String(Object(Owner->GetView(), TEXT("player")), TEXT("id")));
            Body->SetNumberField(TEXT("after"), bOlder ? NextActivity.Get(-1) : -1);
            Body->SetNumberField(TEXT("methodAfter"), Method);
            bSent = Owner->Read(EOpenLegendRead::ActivityHistory, Body, MoveTemp(Completion), StillReading);
        }
        else if (Selected == EReading::Memories || Selected == EReading::Plans || Selected == EReading::ObjectHistory)
        {
            const bool bMemory = Selected == EReading::Memories;
            auto Body = MakeShared<FJsonObject>();
            if (bMemory || Selected == EReading::Plans)
                Body->SetStringField(TEXT("actorId"), String(Object(Owner->GetView(), TEXT("player")), TEXT("id")));
            if (bMemory && !ConversationSource.IsEmpty()) Body->SetStringField(TEXT("conversationSource"), ConversationSource);
            else if (bMemory && JournalLink) Body->SetObjectField(TEXT("journalLink"), JournalLink);
            else if (bMemory)
            {
                if (!RecordQuery.IsEmpty()) Body->SetStringField(TEXT("query"), RecordQuery);
                Body->SetBoolField(TEXT("thoughts"), bMemoryThoughts);
                if (bMemorySpeechOnly) Body->SetBoolField(TEXT("speechOnly"), true);
            }
            if (bOlder && !ShowsMemoryDetail() && !RecordCursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), RecordCursor);
            if (Selected == EReading::Plans)
            {
                if (!PlanAfter.IsEmpty()) Body->SetStringField(TEXT("after"), PlanAfter);
                if (!GoalAfter.IsEmpty()) Body->SetStringField(TEXT("goalAfter"), GoalAfter);
                if (!PlanQuery.IsEmpty()) Body->SetStringField(TEXT("query"), PlanQuery);
                if (PlanFrom) Body->SetNumberField(TEXT("from"), *PlanFrom);
                if (PlanBefore) Body->SetNumberField(TEXT("before"), *PlanBefore);
                if (bIncludeHiddenPlans) Body->SetBoolField(TEXT("includeHidden"), true);
            }
            bSent = Owner->Read(bMemory ? EOpenLegendRead::Memories : Selected == EReading::ObjectHistory ? EOpenLegendRead::InventoryHistory : EOpenLegendRead::Journal, Body, MoveTemp(Completion), StillReading);
        }
        else
        {
            auto Body = MakeShared<FJsonObject>();
            if (!InventoryContainer.IsEmpty()) Body->SetStringField(TEXT("containerId"), InventoryContainer);
            if (!InventoryQuery.IsEmpty()) Body->SetStringField(TEXT("query"), InventoryQuery);
            if (!InventoryFilter.IsEmpty()) Body->SetStringField(TEXT("filter"), InventoryFilter);
            if (!InventorySort.IsEmpty()) Body->SetStringField(TEXT("sort"), InventorySort);
            if (!InventoryStart.IsEmpty()) Body->SetStringField(TEXT("cursor"), InventoryStart);
            bSent = Owner->Read(EOpenLegendRead::Inventory, Body, MoveTemp(Completion), StillReading);
        }
        if (!bSent)
        {
            ActiveRead = 0;
            ReadError = FText::FromString(TEXT("This page is unavailable."));
        }
    }

    void RevealReadRows()
    {
        if (bMounted && !bHasPresentedRows) ReadRegion->Reveal(Started);
        bHasPresentedRows = true;
    }

    void Finish(uint64 Read, uint64 Candidate, int32 Code, const FObject& Page,
        const FString& JournalRevision, bool bOlder)
    {
        if (ActiveRead != Read) return;
        ActiveRead = 0;
        if (Candidate != Revision)
        {
            if (bMounted && bRefresh && !Key.Scope.IsEmpty()) Request(false);
            return;
        }
        if (Code == 401 || Code == 403)
        {
            if (Selected == EReading::Plans)
            {
                bJournalReadDenied = true;
                ClearJournalDrafts();
                WithdrawJournalRead(true);
            }
            Invalidate();
            ReadError = FText::FromString(TEXT("You no longer have access to this page."));
            return;
        }
        if (Selected == EReading::Activity)
        {
            const auto History = Object(Page, TEXT("page"));
            if (Code != 200 || !Bool(Page, TEXT("ok")) || !History)
            {
                ReadError = FText::FromString(TEXT("Action history is unavailable."));
                return;
            }
            RevealReadRows();
            Rows->ClearChildren();
            Scroll->ScrollToStart();
            NextActivity.Reset();
            AddLine(String(History, TEXT("learningStatus")));
            for (const auto& Entry : Array(History, TEXT("entries"))) AddLine(String(Record(Entry), TEXT("text")));
            if (Array(History, TEXT("entries")).IsEmpty()) AddLine(TEXT("No actions on this page."));
            Rows->AddSlot().AutoHeight().Padding(0, 8, 0, 2)[Heading(TEXT("Personally learned activities"))];
            for (const auto& Entry : Array(History, TEXT("methods"))) AddLine(String(Record(Entry), TEXT("text")));
            if (Array(History, TEXT("methods")).IsEmpty()) AddLine(TEXT("No activities learned yet."));
            double Next;
            if (Number(History, TEXT("next"), Next)) NextActivity = static_cast<int64>(Next);
            if (Number(History, TEXT("methodNext"), Next))
                Rows->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(TEXT("Next learned activities"))).IsEnabled_Lambda([this] { return !ActiveRead; })
                    .OnClicked_Lambda([this, Method = static_cast<int32>(Next)] { Request(false, Method); return FReply::Handled(); })];
            Status = FText::GetEmpty();
            return;
        }
        const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
        const TCHAR* ItemField = Selected == EReading::Events ? TEXT("events")
            : (Selected == EReading::Memories || Selected == EReading::ObjectHistory) ? TEXT("entries") : Selected == EReading::Plans ? TEXT("goals") : TEXT("items");
        // A current page under a different root cannot renew an old window,
        // even when the bag itself has the same identity after a transfer.
        const bool bWrongRoot = bBagReader && Selected == EReading::Inventory
            && Bool(Page, TEXT("ok")) && !MatchesInventoryWindow(Page);
        if (bWrongRoot || Code != 200 || !Page || !Page->TryGetArrayField(ItemField, Items)
            || ((Selected == EReading::Inventory || Selected == EReading::Plans) && !Bool(Page, TEXT("ok"))))
        {
            // A failed page turn leaves the previous same-owner story or event page readable.
            // Inventory commands from a failed refresh stay disabled until a fresh page arrives.
            if (Selected == EReading::Inventory && Code > 0 && Code < 500 && Code != 429)
            {
                const FString Reason = String(Page, TEXT("code"));
                if (!InventoryStart.IsEmpty() && Reason == TEXT("stale-inventory"))
                {
                    // This cursor no longer names a valid page. Start over once.
                    Invalidate();
                    Status = FText::FromString(TEXT("Contents changed. Opening the first page."));
                    Scroll->ScrollToStart();
                    Request(false);
                    return;
                }
                bNeedsInspection = !WorldRoot.IsEmpty() && (bWrongRoot || Reason == TEXT("inventory-unavailable"));
                Invalidate();
                if (!InventoryContainer.IsEmpty()) AddInventoryHome();
                if (!WorldRoot.IsEmpty() && InspectStorage) AddInspectAgain();
            }
            if (Selected == EReading::Plans)
            {
                const FString Reason = String(Page, TEXT("code"));
                if (Code == 401 || Code == 403 || (Code == 409 && Reason == TEXT("history-changed")))
                {
                    // The read can reject access before the stream updates. A
                    // stale scope may still reconnect as the same draft owner.
                    const bool bAccessDenied = Code == 401 || Code == 403;
                    if (bAccessDenied) bJournalReadDenied = true;
                    if (bAccessDenied && Reason != TEXT("stale-scope")) ClearJournalDrafts();
                    WithdrawJournalRead(bAccessDenied);
                    Invalidate();
                }
            }
            const FString Message = String(Page, TEXT("message"));
            ReadError = FText::FromString(Message.IsEmpty()
                ? TEXT("This page is unavailable.") : Message);
            return;
        }

        RevealReadRows();
        if (Selected == EReading::ObjectHistory)
        {
            RecordCursor = String(Page, TEXT("next"));
            Rows->ClearChildren();
            Scroll->ScrollToStart();
            for (const auto& Value : *Items)
            {
                const auto Entry = Record(Value);
                const auto Type = String(Entry, TEXT("type"));
                const TCHAR* Action = Type == TEXT("consume") ? TEXT("consumed") : Type == TEXT("merge")
                    ? TEXT("merged into another lot") : TEXT("split into a new lot");
                AddLine(FString::Printf(TEXT("%s · %s %s"), *String(Entry, TEXT("name")),
                    *FText::AsNumber(NumberOr(Entry, TEXT("quantity"), 0)).ToString(), Action));
            }
            Status = FText::FromString(Items->IsEmpty() ? TEXT("No object history on this page.") : TEXT(""));
            return;
        }
        if (Selected == EReading::Plans)
        {
            if (!JournalDraftOwner)
            {
                const auto View = Session.IsValid() ? Session->GetView() : nullptr;
                UpdateJournalDraftOwner(View, Object(View, TEXT("access")), Key);
            }
            bJournalReadDenied = false;
            PlansPage = Page;
            RenderPlans();
            Status = FText::GetEmpty();
            return;
        }
        if (Selected == EReading::Memories)
        {
            if (!bOlder) { Rows->ClearChildren(); Scroll->ScrollToStart(); }
            RecordCursor = String(Page, TEXT("next"));
            const bool bConversation = !ConversationSource.IsEmpty();
            if (bConversation)
                Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(JournalLink ? TEXT("Back to linked memory") : TEXT("Back to memory search"),
                    [this] { ConversationSource.Reset(); ReloadFirst(); }, false)];
            else if (JournalLink && ReturnToPlans)
                Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Back to Plans"), ReturnToPlans, false)];
            const auto View = Session.IsValid() ? Session->GetView() : nullptr;
            for (const auto& Item : *Items)
            {
                const auto Memory = Record(Item);
                if (bConversation) AddLine(Bool(Memory, TEXT("selected")) ? TEXT("Selected memory") : TEXT("Other heard or spoken turn"));
                AddLine(GameTime(Memory, TEXT("time")));
                AddLine(String(Memory, TEXT("text")));
                if (ShowsMemoryDetail())
                {
                    const auto Reading = GameTime(Memory, TEXT("spokenClockReading"));
                    if (!Reading.IsEmpty())
                    {
                        const auto Through = GameTime(Memory, TEXT("spokenClockThrough"));
                        const FString Time = Through.IsEmpty() ? Reading
                            : FString::Printf(TEXT("between %s and %s"), *Reading, *Through);
                        AddLine(TEXT("If measured from when it was said, the time is ") + Time);
                    }
                }
                const auto Source = String(Memory, TEXT("journalSource"));
                if (!bConversation && Bool(Memory, TEXT("speech")) && !Source.IsEmpty())
                    Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Read nearby speech"), [this, Source] { ShowNearbySpeech(Source); }, false)];
                if (!ShowsMemoryDetail() && AddJournalSource && !Source.IsEmpty() && Bool(Object(View, TEXT("access")), TEXT("controlling")))
                    Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[PlanButton(TEXT("Add to Plans"), [this, Source] { AddJournalSource(Source); }, false)];
            }
            Status = FText::FromString(bConversation ? (Items->Num() <= 1 ? TEXT("Only the selected memory is available here.") : TEXT(""))
                : JournalLink ? (Items->IsEmpty() ? TEXT("The linked memory is no longer available.") : TEXT(""))
                : bMemorySpeechOnly && Items->IsEmpty() ? TEXT("No remembered speech on this page.")
                : Rows->NumSlots() ? FString() : RecordQuery.IsEmpty()
                ? TEXT("No memories recorded.") : TEXT("No memories match this search."));
            if (Bool(Page, TEXT("scanLimited"))) AddLine(TEXT("More records may be available on older pages."));
            return;
        }
        if (Selected == EReading::Events)
        {
            Rows->ClearChildren();
            Scroll->ScrollToStart();
            bHistoricEvents = true;
            NewerEvents = String(Page, TEXT("newerCursor"));
            EventsCursor = String(Page, TEXT("nextCursor"));
            RenderEventRows(*Items, FilteredEvents() ? TEXT("No events match this search or filter.") : TEXT("No recorded events."));
            if (bJournal && !bOlder && !EventAt && !FilteredEvents()) Scroll->ScrollToEnd();
            return;
        }
        if (Selected == EReading::Journal)
        {
            Rows->ClearChildren();
            Scroll->ScrollToStart();
            if (!bOlder)
            {
                LoadedJournalRevision = JournalRevision;
                bJournalLoaded = true;
            }
            uint64 Before = 0;
            uint64 Mark = 0;
            Older.Reset();
            Watermark.Reset();
            if (OpenLegendWire::ReadRevision(*Page, TEXT("watermark"), Mark)
                && OpenLegendWire::ReadRevision(*Page, TEXT("before"), Before))
            {
                Older = Before;
                Watermark = Mark;
            }
            RenderRecords(*Items, false, TEXT("No story entries have been recorded yet."));
            return;
        }

        bNeedsInspection = false;
        InventoryPageRevision = Candidate;
        InventoryCursor = String(Page, TEXT("next"));
        Status = FText::GetEmpty();
        if (Items->IsEmpty())
        {
            Status = FText::FromString(!InventoryCursor.IsEmpty() || Object(Object(Page, TEXT("inspection")), TEXT("next"))
                ? TEXT("No matching items on this page. More contents remain to search.")
                : !InventoryQuery.IsEmpty() || !InventoryFilter.IsEmpty() ? TEXT("No items match the search or filter.")
                : InventoryContainer.IsEmpty() ? TEXT("You are carrying nothing.") : TEXT("This container is empty."));
        }
        if (!bOlder && SameInventoryContent(Page, PresentedInventory)) return;
        ++RecipientRead;
        PresentedInventory = Page;
        InventoryPageId = Candidate;
        RenderInventory(Page, *Items, bOlder);
    }

    bool MatchesInventoryWindow(const FObject& Page) const
    {
        if (!SameWireText(InventoryContainer, String(Object(Page, TEXT("container")), TEXT("id")))) return false;
        const auto Inspection = Object(Page, TEXT("inspection"));
        if (!WorldRoot.IsEmpty()) return SameWireText(WorldRoot, String(Inspection, TEXT("rootId")));
        const auto& Path = Array(Page, TEXT("breadcrumbs"));
        return !Inspection && !Path.IsEmpty() && SameWireText(Key.Actor, String(Record(Path[0]), TEXT("id")));
    }

    bool InventoryIsOpen() const
    {
        return bMounted && Selected == EReading::Inventory && !Key.Scope.IsEmpty();
    }

    bool CurrentInventoryPage(uint64 Page) const
    {
        return InventoryIsOpen() && !ActiveRead && Page == InventoryPageId && Revision == InventoryPageRevision;
    }

    FString InventoryLocationLabel() const
    {
        const auto& Breadcrumbs = Array(PresentedInventory, TEXT("breadcrumbs"));
        TArray<FString> Names;
        Names.Reserve(Breadcrumbs.Num());
        for (const auto& Value : Breadcrumbs)
        {
            const auto Crumb = Record(Value);
            const auto Label = SameWireText(String(Crumb, TEXT("id")), Key.Actor)
                ? FString(TEXT("Your belongings")) : String(Crumb, TEXT("name"));
            if (!Label.IsEmpty()) Names.Add(Label);
        }
        return Names.IsEmpty() ? InventoryTitle : FString::Join(Names, TEXT(" › "));
    }

    bool CanReadRecipients(uint64 Page) const
    {
        return CurrentInventoryPage(Page) && Key.bCanUseInventory && CanSubmitCommand && CanSubmitCommand();
    }

    TSharedRef<SOpenLegendReading> InventoryWorkspace()
    {
        if (const auto Root = BagOwner.Pin()) return Root.ToSharedRef();
        return SharedThis(this);
    }

    TSharedPtr<SOpenLegendReading> QuickDestination()
    {
        if (bBagReader) return BagOwner.Pin();
        return QuickBag.Pin();
    }

    TSharedPtr<FInventoryMove> PrepareMove(const FObject& Item, uint64 Page, TWeakPtr<SWidget> Origin)
    {
        uint64 Available;
        if (!Item || !CurrentInventoryPage(Page) || DisplayedContainer.IsEmpty()
            || !OpenLegendWire::ReadRevision(*Item, TEXT("availableQuantity"), Available) || !Available) return nullptr;
        uint64 Total;
        if (!Bool(Item, TEXT("divisible"))
            && (!OpenLegendWire::ReadRevision(*Item, TEXT("quantity"), Total) || Available != Total)) return nullptr;
        auto Move = MakeShared<FInventoryMove>();
        Move->Record = Item;
        Move->Item = String(Item, TEXT("id"));
        Move->Source = DisplayedContainer;
        Move->SourceLabel = InventoryLocationLabel();
        Move->Actor = Key.Actor; // World storage breadcrumbs start at the inspected object.
        Move->Scope = Key.Scope;
        Move->Available = Available;
        Move->bWorldStorage = Object(PresentedInventory, TEXT("inspection")).IsValid();
        Move->Origin = Origin;
        Move->Current = [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Page, Custody = Key.Custody] {
            const auto View = Weak.Pin();
            return View && View->Key.Custody == Custody && View->CurrentInventoryPage(Page) && View->Key.bCanUseInventory
                && View->SubmitCommand && View->CanSubmitCommand && View->CanSubmitCommand();
        };
        return Move;
    }

    bool AcceptsMove(const FInventoryMove& Move) const
    {
        return Move.Current() && SameWireText(Move.Scope, Key.Scope) && SameWireText(Move.Actor, Key.Actor)
            && CurrentInventoryPage(InventoryPageId) && ContainerRevision && !DisplayedContainer.IsEmpty()
            && !SameWireText(Move.Source, DisplayedContainer) && !ContainsMovingBag(Move, PresentedInventory)
            && !(Move.bWorldStorage && Object(PresentedInventory, TEXT("inspection")));
    }

    // Drag, the named destination buttons and quick move all commit this
    // exact selection. Raising another bag cannot retarget a pending move.
    void ReceiveMove(const TSharedPtr<FInventoryMove>& Move, bool bQuick)
    {
        if (!Move || !AcceptsMove(*Move)) return;
        const auto Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this));
        const auto CanMove = [Weak, Move, Page = InventoryPageId] {
            const auto Receiver = Weak.Pin();
            return Receiver && Receiver->InventoryPageId == Page && Receiver->AcceptsMove(*Move);
        };
        const auto Send = [Weak, Move, CanMove, Target = DisplayedContainer, TargetRevision = *ContainerRevision](uint64 Number) -> FObject {
            if (const auto Receiver = Weak.Pin(); Receiver && CanMove())
            {
                if (const auto Command = ArrangeItem(Move->Record, Target, TargetRevision, Number, false, Move->bWorldStorage))
                {
                    Receiver->SubmitCommand(Command);
                    return Command;
                }
                Receiver->Status = FText::FromString(TEXT("This item changed. Open its details again."));
            }
            return nullptr;
        };
        if (bQuick || Move->Available == 1 || !Bool(Move->Record, TEXT("divisible")))
            Send(Move->Available);
        else InventoryWorkspace()->ShowTransfer(SharedThis(this), *Move, CanMove, Send);
    }

    FSimpleDelegate PinQuickMove(const TSharedPtr<FInventoryMove>& Move)
    {
        const auto Target = QuickDestination();
        const uint64 Page = Target && Move && Target->AcceptsMove(*Move) ? Target->InventoryPageId : 0;
        return FSimpleDelegate::CreateLambda([Source = TWeakPtr<SOpenLegendReading>(SharedThis(this)),
            Destination = TWeakPtr<SOpenLegendReading>(Target), Page, Move] {
            const auto Sender = Source.Pin();
            if (!Sender) return;
            const auto Receiver = Destination.Pin();
            if (!Move) Sender->Status = FText::FromString(TEXT("No items available to move."));
            else if (!Receiver)
                Sender->Status = FText::FromString(TEXT("Open a container before using quick move."));
            else if (!Page || Page != Receiver->InventoryPageId || !Receiver->AcceptsMove(*Move))
                Sender->Status = FText::FromString(TEXT("Cannot move there right now. Check the item and destination."));
            else Receiver->ReceiveMove(Move, true);
        });
    }

    FReply OnDragOver(const FGeometry&, const FDragDropEvent& Event) override
    {
        const auto Drag = Event.GetOperationAs<FInventoryDrag>();
        return Drag && AcceptsMove(*Drag->Move) ? FReply::Handled() : FReply::Unhandled();
    }

    FReply OnDrop(const FGeometry&, const FDragDropEvent& Event) override
    {
        const auto Drag = Event.GetOperationAs<FInventoryDrag>();
        if (!Drag) return FReply::Unhandled();
        if (AcceptsMove(*Drag->Move)) ReceiveMove(Drag->Move, false);
        else Status = FText::FromString(TEXT("Cannot move there right now. Check the item and destination."));
        return FReply::Handled();
    }

    void ChangeInventory(FString Container)
    {
        // A read for the previous collection must not hold up local navigation.
        if (!SameWireText(InventoryContainer, Container)) ActiveRead = 0;
        InventoryContainer = MoveTemp(Container);
        ResetInventorySearch();
        ReloadFirst();
    }

    void SearchInventory(const FText& Text, ETextCommit::Type Commit)
    {
        if (Commit != ETextCommit::OnEnter || Selected != EReading::Inventory || Key.Scope.IsEmpty()) return;
        const FString Query = Text.ToString().TrimStartAndEnd();
        if (Query.Equals(InventoryQuery, ESearchCase::CaseSensitive)) return;
        InventoryQuery = Query;
        RefreshInventory(true);
    }

    // A successful transfer can retire the previous inspection. Inspection
    // records a new observation, so only an explicit gesture may renew it.
    void AddInspectAgain()
    {
        const auto Current = [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Root = WorldRoot,
            Id = InventoryContainer, Scope = Key.Scope] {
            const auto View = Weak.Pin();
            return View && View->InventoryIsOpen() && SameWireText(View->Key.Scope, Scope)
                && SameWireText(View->WorldRoot, Root) && SameWireText(View->InventoryContainer, Id);
        };
        Rows->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
            .TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(SameWireText(WorldRoot, InventoryContainer)
                ? TEXT("Inspect again") : TEXT("Inspect outer container")))
            .IsEnabled_Lambda([this, Current] { return Current() && CanSubmitCommand && CanSubmitCommand(); })
            .OnClicked_Lambda([this, Current] {
                // A lapsed nested page cannot authorize selection of an inner
                // bag. Reacquire the exterior first and let the player choose.
                if (Current() && InspectStorage && CanSubmitCommand && CanSubmitCommand())
                    InspectStorage(WorldRoot, WorldRoot, [Current](bool) { return Current(); });
                return FReply::Handled();
            })];
    }

    void AddInventoryHome()
    {
        // Switching collections is navigation. Even a refused page must let the player return.
        const auto CanReturn = [this, Scope = Key.Scope, Container = InventoryContainer] {
            return InventoryIsOpen() && SameWireText(Scope, Key.Scope) && SameWireText(Container, InventoryContainer);
        };
        InventoryPath->AddSlot().AutoWidth()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Your belongings")))
            .IsEnabled_Lambda(CanReturn)
            .OnClicked_Lambda([this, CanReturn] {
                if (CanReturn())
                {
                    if (const auto Owner = BagOwner.Pin())
                    {
                        Owner->ShowBelongings();
                    }
                    else ChangeInventory(FString());
                }
                return FReply::Handled();
            })];
    }

    TSharedRef<SWrapBox> MakeInventoryGrid()
    {
        // Seed the cold prepass before Slate has a width for the inventory.
        const auto Grid = SNew(SWrapBox).PreferredSize(BagOwner.IsValid() ? 288.f : 412.f)
            .UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
        Rows->AddSlot().AutoHeight()[Grid];
        return Grid;
    }

    void AddEmptyInventorySlots(const TSharedRef<SWrapBox>& Grid, int32 Filled) const
    {
        // Empty cells reserve visual space without item or drop identity.
        const int32 Cells = InventoryContainer.IsEmpty() ? 56 : 18;
        for (int32 Cell = Filled; Cell < Cells; ++Cell)
            Grid->AddSlot()[SNew(SBox).WidthOverride(48).HeightOverride(48).Visibility(EVisibility::HitTestInvisible)[
                SNew(SBorder).BorderImage(&FMenuStyle::Get().ItemSlot(false).Normal)]];
    }

    // Group and Drop carry fresh encrypted tokens on each read. Only after
    // matching the server's scoped group revision may we ignore those fields.
    static bool SameGroupRows(const TSharedPtr<FJsonValue>& A, const TSharedPtr<FJsonValue>& B, FStringView Field)
    {
        if (A == B) return true;
        if (!A || !B || A->Type != B->Type) return false;
        if (A->Type == EJson::Array)
        {
            const auto& Left = A->AsArray();
            const auto& Right = B->AsArray();
            if (Left.Num() != Right.Num()) return false;
            for (int32 I = 0; I < Left.Num(); ++I)
                if (!SameGroupRows(Left[I], Right[I], Field)) return false;
            return true;
        }
        if (A->Type != EJson::Object) return *A == *B;
        const auto& Left = A->AsObject()->Values;
        const auto& Right = B->AsObject()->Values;
        if (Left.Num() != Right.Num()) return false;
        for (const auto& [Name, Value] : Left)
        {
            const auto* Other = Right.Find(Name);
            if (!Other) return false;
            if ((Field == TEXT("group") && Name == TEXT("token"))
                || (Field == TEXT("command") && Name == TEXT("inventoryGroup"))) continue;
            if (Name == TEXT("group") || Name == TEXT("actions") || Name == TEXT("command"))
            {
                if (!SameGroupRows(Value, *Other, Name.ToView())) return false;
            }
            else if (*Value != **Other) return false;
        }
        return true;
    }

    static bool SameInventoryContent(const FObject& Page, const FObject& Displayed)
    {
        if (!SameReadFields(Page, Displayed, {TEXT("container"), TEXT("breadcrumbs"), TEXT("inspection"), TEXT("groupRevision")})) return false;
        if (String(Page, TEXT("groupRevision")).IsEmpty()) return SameReadFields(Page, Displayed, {TEXT("items")});
        return SameGroupRows(Page->TryGetField(TEXT("items")), Displayed->TryGetField(TEXT("items")), TEXT("items"));
    }

    void RenderInventory(const FObject& Page, const TArray<TSharedPtr<FJsonValue>>& Items, bool bNewPage)
    {
        const FString SelectedItem = InspectedInventoryItem;
        FString FocusedItem;
        if (bMounted && (Rows->HasFocusedDescendants() || Detail->HasFocusedDescendants()))
        {
            if (Detail->HasFocusedDescendants()) FocusedItem = SelectedItem;
            else for (const auto& Entry : InventoryTiles)
            {
                if (const auto Tile = Entry.Value.Pin(); Tile && Tile->HasKeyboardFocus())
                {
                    FocusedItem = Entry.Key;
                    break;
                }
            }
        }
        const int32 FocusedIndex = FocusedItem.IsEmpty() ? INDEX_NONE :
            InventoryTiles.IndexOfByPredicate([&](const auto& Entry) { return SameWireText(Entry.Key, FocusedItem); });
        InventoryTiles.Reset();
        Rows->ClearChildren();
        if (bNewPage) Scroll->ScrollToStart();
        const auto Source = Object(Page, TEXT("container"));
        const FString Container = String(Source, TEXT("id"));
        DisplayedContainer = Container;
        uint64 CurrentRevision;
        ContainerRevision.Reset();
        if (Source && OpenLegendWire::ReadRevision(*Source, TEXT("revision"), CurrentRevision)) ContainerRevision = CurrentRevision;
        InventoryTitle = InventoryContainer.IsEmpty() ? TEXT("Inventory") : String(Source, TEXT("name"));
        QuickMoveHint = FText::FromString(TEXT("Shift-click or Shift + Enter moves all available units to ") + InventoryLocationLabel() + TEXT("."));
        InventoryPath->ClearChildren();
        if (!InventoryContainer.IsEmpty())
        {
            AddInventoryHome();
            const auto& Breadcrumbs = Array(Page, TEXT("breadcrumbs"));
            if (Breadcrumbs.Num() > 2)
            {
                const auto Crumb = Record(Breadcrumbs[Breadcrumbs.Num() - 2]);
                const FString Id = String(Crumb, TEXT("id"));
                const FString Name = String(Crumb, TEXT("name"));
                if (!Id.IsEmpty() && !Name.IsEmpty()) InventoryPath->AddSlot().FillWidth(1)[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Name))
                    .IsEnabled_Lambda([this, Generation = InventoryPageId] { return CurrentInventoryPage(Generation); })
                    .OnClicked_Lambda([this, Id, Generation = InventoryPageId] {
                        if (CurrentInventoryPage(Generation))
                        {
                            if (bBagReader) OpenStorage(Id);
                            else ChangeInventory(Id);
                        }
                        return FReply::Handled();
                    })];
            }
            AddLine(String(Source, TEXT("propertyNotice")));
            AddLine(InventoryLoad(Source));
        }
        bool bKeptSelection = false;
        TSharedPtr<SInventoryTile> ReplacementFocus;
        const auto Grid = MakeInventoryGrid();
        for (const auto& Entry : Items)
        {
            const auto Item = Record(Entry);
            FString Name = String(Item, TEXT("name"));
            if (Name.IsEmpty()) continue;
            uint64 Quantity = 0;
            if (OpenLegendWire::ReadRevision(*Item, TEXT("quantity"), Quantity) && Quantity > 1)
                Name += FString::Printf(TEXT(" × %llu"), static_cast<unsigned long long>(Quantity));
            uint64 Available;
            const bool bHeld = OpenLegendWire::ReadRevision(*Item, TEXT("availableQuantity"), Available) && Available < Quantity;
            if (bHeld) Name += FString::Printf(TEXT(" (%llu available)"), static_cast<unsigned long long>(Available));
            if (Bool(Item, TEXT("equipped"))) Name += TEXT(" (equipped)");
            const auto Notice = String(Item, TEXT("propertyNotice"));
            if (!Notice.IsEmpty()) Name += TEXT("\n") + Notice;
            const FString Id = String(Item, TEXT("id"));
            const auto ItemDetail = SNew(SBox);
            TSharedPtr<SInventoryTile> Tile;
            Grid->AddSlot()[
                SNew(SBox).WidthOverride(48).HeightOverride(48)[
                    SAssignNew(Tile, SInventoryTile).ButtonStyle(&FMenuStyle::Get().ItemSlot(true)).ContentPadding(FMargin(4))
                    .ToolTip(MakeJadeToolTip(FText::FromString(Name)))
                    .AccessibleText(FText::FromString(Name))
                    .IsEnabled_Lambda([this, Generation = InventoryPageId] { return CurrentInventoryPage(Generation); })
                    .OnClicked_Lambda([this, Item, Container, ItemDetail, Generation = InventoryPageId] {
                        if (!CurrentInventoryPage(Generation)) return FReply::Handled();
                        ++InventoryChoice;
                        SelectInventoryItem(Item, Container, TWeakPtr<SBox>(ItemDetail), Generation);
                        // In a narrow inventory the details open below the grid. Reveal an
                        // explicit selection once; a live row refresh must keep the reading position.
                        if (OpenInventoryDetail.Pin() == ItemDetail && RecordColumns->GetCachedGeometry().GetLocalSize().X <= RecordSplitWidth)
                            BodyScroll->ScrollDescendantIntoView(DetailPane, false, EDescendantScrollDestination::TopOrLeft);
                        return FReply::Handled();
                    })[
                        SNew(SOverlay)
                        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[MakeItemArt(Item, Key.bItemArt, 40)]
                        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom)[
                            SNew(STextBlock).Font(FMenuStyle::Get().Action(9))
                                .ShadowOffset(FVector2D(0, 1)).ShadowColorAndOpacity(FLinearColor::Black)
                                .Text(Quantity > 1 ? FText::AsNumber(Quantity) : FText::GetEmpty())]
                        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top)[
                            SNew(STextBlock).Font(FMenuStyle::Get().Action(9)).Text(FText::FromString(TEXT("•")))
                                .ColorAndOpacity(FMenuStyle::Get().Gold)
                                .Visibility(bHeld ? EVisibility::HitTestInvisible : EVisibility::Collapsed)]
                        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top)[
                            SNew(SBox).WidthOverride(12).HeightOverride(12)[SNew(SImage).Image(FMenuStyle::Get().Icon(
                                Bool(Item, TEXT("equipped")) ? TEXT("ui-act") : Object(Item, TEXT("container"))
                                ? TEXT("category-containers") : TEXT("")))]]]]];
            const auto WeakReader = TWeakPtr<SOpenLegendReading>(SharedThis(this));
            const auto Origin = TWeakPtr<SWidget>(Tile);
            Tile->Begin = [WeakReader, Item, Origin, Page = InventoryPageId]() -> TSharedPtr<FInventoryMove> {
                const auto View = WeakReader.Pin();
                return View ? View->PrepareMove(Item, Page, Origin) : nullptr;
            };
            Tile->PrepareQuickMove = [WeakReader, Begin = Tile->Begin] {
                const auto View = WeakReader.Pin();
                return View ? View->PinQuickMove(Begin()) : FSimpleDelegate();
            };
            InventoryTiles.Emplace(Id, TWeakPtr<SInventoryTile>(Tile));
            if (!Id.IsEmpty() && SameWireText(Id, SelectedItem))
            {
                SelectInventoryItem(Item, Container, TWeakPtr<SBox>(ItemDetail), InventoryPageId);
                bKeptSelection = true;
            }
            if (!FocusedItem.IsEmpty() && SameWireText(Id, FocusedItem)) ReplacementFocus = Tile;
        }
        if (!bKeptSelection && bHasDetail) ClearDetail();
        AddEmptyInventorySlots(Grid, InventoryTiles.Num());
        if (const auto Inspect = Object(Object(Page, TEXT("inspection")), TEXT("next")))
        {
            Rows->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                .Text(FText::FromString(TEXT("Inspect more contents")))
                .IsEnabled_Lambda([this, Generation = InventoryPageId] {
                    return CurrentInventoryPage(Generation) && CanSubmitCommand && CanSubmitCommand(); })
                .OnClicked_Lambda([this, Inspect, Generation = InventoryPageId] {
                    if (CurrentInventoryPage(Generation) && SubmitCommand && CanSubmitCommand && CanSubmitCommand())
                        SubmitCommand(MakeShared<FJsonObject>(*Inspect));
                    return FReply::Handled();
                })];
        }
        if (!FocusedItem.IsEmpty())
        {
            auto& Slate = FSlateApplication::Get();
            if (!ReplacementFocus && !bNewPage && FocusedIndex != INDEX_NONE && !InventoryTiles.IsEmpty())
                ReplacementFocus = InventoryTiles[FMath::Min(FocusedIndex, InventoryTiles.Num() - 1)].Value.Pin();
            if (!ReplacementFocus || !Slate.SetKeyboardFocus(ReplacementFocus)) Slate.SetKeyboardFocus(InventorySearch);
        }
    }

    void SelectInventoryItem(const FObject& Item, const FString& Container,
        const TWeakPtr<SBox>& Spot, uint64 Page)
    {
        const auto SelectedSpot = Spot.Pin();
        if (!SelectedSpot) return;
        if (const auto Previous = OpenInventoryDetail.Pin())
        {
            if (Previous == SelectedSpot) { ClearDetail(); return; }
            Previous->SetContent(SNullWidget::NullWidget);
        }
        StyleInventorySelection(InspectedInventoryItem, false);
        bHasDetail = true;
        LayoutRecords();
        InspectedInventoryItem = String(Item, TEXT("id"));
        StyleInventorySelection(InspectedInventoryItem, true);
        OpenInventoryDetail = SelectedSpot;
        Detail->SetContent(SelectedSpot.ToSharedRef());
        const auto Details = SNew(SVerticalBox);
        Details->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 6)[
            MakeItemArt(Item, Key.bItemArt, 96, true)];
        Details->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[Heading(String(Item, TEXT("name")))];
        uint64 Total, Free;
        if (OpenLegendWire::ReadRevision(*Item, TEXT("quantity"), Total)
            && OpenLegendWire::ReadRevision(*Item, TEXT("availableQuantity"), Free) && Free < Total)
            Details->AddSlot().AutoHeight()[SText(FText::Format(FText::FromString(TEXT("{0} available of {1}.")),
                FText::AsNumber(Free), FText::AsNumber(Total)).ToString())];
        const FString Description = String(Item, TEXT("description"));
        if (!Description.IsEmpty())
            Details->AddSlot().AutoHeight()[SText(Description)];

        if (const FString Notice = String(Item, TEXT("propertyNotice")); !Notice.IsEmpty())
            Details->AddSlot().AutoHeight()[SText(Notice)];
        const FString Owner = String(Object(Item, TEXT("declaredOwner")), TEXT("name"));
        if (!Owner.IsEmpty()) Details->AddSlot().AutoHeight()[SText(TEXT("Owner: ") + Owner)];
        const FString Condition = String(Object(Item, TEXT("materialCondition")), TEXT("label"));
        if (!Condition.IsEmpty()) Details->AddSlot().AutoHeight()[SText(Condition)];
        const auto AddFacts = [&Details](const TArray<TSharedPtr<FJsonValue>>& Facts)
        {
            for (const auto& Value : Facts)
                if (const auto Fact = Record(Value)) Details->AddSlot().AutoHeight()[SText(String(Fact, TEXT("label")) + TEXT(": ")
                    + DisplayValue(Fact) + TEXT(" ") + String(Fact, TEXT("unit")))];
        };
        AddFacts(Array(Item, TEXT("characteristics")));
        // The numbers of a thing people can make, such as what a helm stops, come with its method.
        for (const auto& Value : Array(Session->GetView(), TEXT("recipes")))
        {
            const auto Recipe = Record(Value);
            const auto& Outputs = Array(Recipe, TEXT("outputs"));
            if (Outputs.IsEmpty() || Array(Recipe, TEXT("facts")).IsEmpty()
                || !SameWireText(String(Record(Outputs[0]), TEXT("definitionId")), String(Item, TEXT("definitionId")))) continue;
            AddFacts(Array(Recipe, TEXT("facts")));
            break;
        }
        const FString Method = String(Object(Item, TEXT("recipeRecord")), TEXT("message"));
        if (!Method.IsEmpty()) Details->AddSlot().AutoHeight()[SText(Method)];
        const FString Id = String(Item, TEXT("id"));
        if (Object(Item, TEXT("container")) && !Id.IsEmpty())
        {
            Details->AddSlot().AutoHeight()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Open")))
                .IsEnabled_Lambda([this, Page] { return CurrentInventoryPage(Page); })
                .OnClicked_Lambda([this, Id, Page] {
                    if (!CurrentInventoryPage(Page)) return FReply::Handled();
                    if (const auto Inspection = Object(PresentedInventory, TEXT("inspection")); Inspection && InspectStorage)
                    {
                        InspectStorage(String(Inspection, TEXT("rootId")), Id,
                            [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Page, Id,
                                Choice = InventoryChoice, Disclosure = Key.Disclosure](bool bInspectionSent) {
                                const auto Parent = Weak.Pin();
                                if (!Parent || !Parent->InventoryIsOpen() || Parent->InventoryChoice != Choice) return false;
                                // Rust can publish the new inspection before its
                                // receipt. It replaces the parent disclosure.
                                // The controller still verifies the child's exact
                                // root, placement and freshly authorized page.
                                if (bInspectionSent && !SameWireText(Parent->Key.Disclosure, Disclosure)) return true;
                                return SameWireText(Parent->InspectedInventoryItem, Id)
                                    && (bInspectionSent ? Parent->InventoryPageId == Page : Parent->CurrentInventoryPage(Page));
                            });
                    }
                    else OpenStorage(Id);
                    return FReply::Handled();
                })];
        }
        TArray<FString> PutAway;
        for (const auto& Conflict : Array(Item, TEXT("equipmentConflicts")))
        {
            FString Name = String(Record(Conflict), TEXT("name"));
            if (!Name.IsEmpty()) PutAway.Add(MoveTemp(Name));
        }
        if (!PutAway.IsEmpty())
            Details->AddSlot().AutoHeight()[SText(TEXT("Equipping this puts away: ") + FString::Join(PutAway, TEXT(", ")))];
        for (const auto& Entry : Array(Item, TEXT("actions")))
            AddInventoryAction(Details, Item, Record(Entry), Page);
        AddMove(Details, Item, Spot, Page);
        // Trading and stack merging require custody. An inspected world page
        // permits taking the item but does not make it part of our belongings.
        if (Object(PresentedInventory, TEXT("inspection")))
        {
            SelectedSpot->SetContent(Details);
            return;
        }
        AddRecipients(Details, Item, Container, Page);
        const auto Group = Object(Item, TEXT("group"));
        const auto Fact = Group ? Group : Item;
        uint64 Quantity, Available;
        if (!Bool(Item, TEXT("individual")) && !Object(Item, TEXT("container")) && Session.IsValid()
            && OpenLegendWire::ReadRevision(*Fact, Group ? TEXT("representativeQuantity") : TEXT("quantity"), Quantity)
            && OpenLegendWire::ReadRevision(*Fact, Group ? TEXT("representativeAvailableQuantity") : TEXT("availableQuantity"), Available)
            && Quantity && Quantity == Available)
        {
            const auto CanMerge = [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Page] {
                const auto Self = Weak.Pin();
                return Self && Self->CurrentInventoryPage(Page) && Self->Key.bCanUseInventory && Self->SubmitCommand
                    && Self->CanSubmitCommand && Self->CanSubmitCommand();
            };
            Details->AddSlot().AutoHeight()[MakeMatchingStacks(*Session.Get(), Item, Container, CanMerge,
                [this, CanMerge, Item, Quantity](FObject Target) {
                    uint64 TargetRevision;
                    if (CanMerge() && OpenLegendWire::ReadRevision(*Target, TEXT("revision"), TargetRevision))
                        if (const auto Command = ArrangeItem(Item, String(Target, TEXT("id")), TargetRevision, Quantity, true))
                            SubmitCommand(Command);
                })];
        }
        SelectedSpot->SetContent(Details);
    }

    void AddRecipients(const TSharedRef<SVerticalBox>& Details, const FObject& Item, const FString& Container, uint64 Generation)
    {
        uint64 Quantity, RevisionValue, Placement;
        const auto Group = Object(Item, TEXT("group"));
        if (!OpenTrade || !ContainerRevision || !OpenLegendWire::ReadRevision(
                Group ? *Group : *Item, Group ? TEXT("representativeAvailableQuantity") : TEXT("availableQuantity"), Quantity)
            || !Quantity || !OpenLegendWire::ReadRevision(*Item, TEXT("revision"), RevisionValue)
            || !OpenLegendWire::ReadRevision(*Item, TEXT("placementRevision"), Placement)) return;
        auto Source = MakeShared<FJsonObject>();
        Source->SetStringField(TEXT("itemId"), String(Item, TEXT("id")));
        Source->SetStringField(TEXT("containerId"), Container);
        Source->SetNumberField(TEXT("containerRevision"), *ContainerRevision);
        Source->SetNumberField(TEXT("revision"), RevisionValue);
        Source->SetNumberField(TEXT("placementRevision"), Placement);
        uint64 Contents;
        if (const auto BagContents = Object(Item, TEXT("container")); BagContents
            && OpenLegendWire::ReadRevision(*BagContents, TEXT("revision"), Contents))
            Source->SetNumberField(TEXT("contentsRevision"), Contents);
        const auto Output = SNew(SVerticalBox);
        const auto ClearRecipients = [this, Output] {
            ++RecipientRead;
            Output->ClearChildren();
        };
        const auto Search = SNew(SEditableTextBox).Style(&FMenuStyle::Get().Field)
            .HintText(FText::FromString(TEXT("Find a recipient")))
            .OnTextChanged_Lambda([ClearRecipients](const FText&) { ClearRecipients(); });
        const auto Amount = SNew(SInventoryAmount).Maximum(Quantity)
            .OnChanged(FSimpleDelegate::CreateLambda(ClearRecipients));
        const auto Read = [this, Source, Search, Amount, Generation, Output, ItemName = String(Item, TEXT("name"))] {
            const auto Chosen = Amount->GetAmount();
            if (!Chosen || !CanReadRecipients(Generation)) return FReply::Handled();
            auto Selection = MakeShared<FJsonObject>(*Source);
            Selection->SetNumberField(TEXT("quantity"), *Chosen);
            ReadRecipients(Selection, Search->GetText().ToString().TrimStartAndEnd(), {}, Generation, Output, ItemName);
            return FReply::Handled();
        };
        Details->AddSlot().AutoHeight()[SNew(SMenuDisclosure).InitiallyCollapsed(true)
            .HeaderContent()[SText(TEXT("Offer to someone"))]
            .BodyContent()[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[Search]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 8)[Amount]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
                    .TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Find recipients")))
                    .IsEnabled_Lambda([this, Amount, Generation] { return Amount->GetAmount().IsSet() && CanReadRecipients(Generation); }).OnClicked_Lambda(Read)]
                + SVerticalBox::Slot().AutoHeight()[Output]]];
    }

    void ReadRecipients(TSharedPtr<FJsonObject> Source, const FString& Query, const FString& Cursor, uint64 Generation,
        const TSharedRef<SVerticalBox>& Output, const FString& ItemName)
    {
        if (!CanReadRecipients(Generation) || !Session.IsValid()) return;
        auto Body = MakeShared<FJsonObject>();
        Body->SetObjectField(TEXT("source"), Source);
        if (!Query.IsEmpty()) Body->SetStringField(TEXT("query"), Query);
        if (!Cursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), Cursor);
        Output->ClearChildren();
        const uint64 RequestId = ++RecipientRead;
        const bool Sent = Session->Read(EOpenLegendRead::InventoryDestinations, Body,
            [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Target = TWeakPtr<SVerticalBox>(Output),
             Source, Query, RequestId, Generation, ItemName](int32 Code, FObject Result)
            {
                const auto Self = Weak.Pin();
                const auto List = Target.Pin();
                if (!Self || !List || !Self->CanReadRecipients(Generation) || Self->RecipientRead != RequestId) return;
                if (Code != 200 || !Bool(Result, TEXT("ok")))
                {
                    const FString Message = String(Result, TEXT("message"));
                    List->AddSlot().AutoHeight()[SText(Message.IsEmpty() ? TEXT("Recipients could not be found.") : Message)];
                    return;
                }
                const auto& People = Array(Result, TEXT("destinations"));
                if (People.IsEmpty()) List->AddSlot().AutoHeight()[SText(TEXT("No recipients on this page."))];
                for (const auto& Value : People)
                {
                    const auto Person = Record(Value);
                    const FString Id = String(Person, TEXT("id"));
                    if (Id.IsEmpty()) continue;
                    const auto CanChoose = [Weak, Generation, RequestId, bOffered = String(Person, TEXT("fit")) != TEXT("blocked")] {
                        const auto Reader = Weak.Pin();
                        return bOffered && Reader && Reader->OpenTrade && Reader->RecipientRead == RequestId
                            && Reader->CanReadRecipients(Generation);
                    };
                    List->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                        .Text(FText::FromString(TEXT("Trade with ") + String(Person, TEXT("name"))))
                        .ToolTip(MakeJadeToolTip(FText::FromString(String(Person, TEXT("reason")))))
                        .IsEnabled_Lambda(CanChoose)
                        .OnClicked_Lambda([Weak, Id, Source, CanChoose, ItemName] {
                            if (const auto Reader = Weak.Pin(); Reader && CanChoose())
                            {
                                const auto Selection = MakeShared<FJsonObject>(*Source);
                                Selection->SetStringField(TEXT("name"), ItemName);
                                Reader->OpenTrade(Id, Selection);
                            }
                            return FReply::Handled();
                        })];
                }
                const FString Next = String(Result, TEXT("next"));
                if (!Next.IsEmpty()) List->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(TEXT("More recipients")))
                    .IsEnabled_Lambda([Weak, Generation, RequestId] {
                        const auto Reader = Weak.Pin();
                        return Reader && Reader->RecipientRead == RequestId && Reader->CanReadRecipients(Generation);
                    })
                    .OnClicked_Lambda([Weak, Target, Source, Query, Next, Generation, RequestId, ItemName] {
                        const auto Reader = Weak.Pin();
                        const auto Rows = Target.Pin();
                        if (Reader && Rows && Reader->RecipientRead == RequestId)
                            Reader->ReadRecipients(Source, Query, Next, Generation, Rows.ToSharedRef(), ItemName);
                        return FReply::Handled();
                    })];
            });
        if (!Sent) Output->AddSlot().AutoHeight()[SText(TEXT("Recipients could not be found."))];
    }

    // Only enumerate mounted readers when the player opens Move. The separate
    // carried-bag browser reads pages on demand, including bags not yet open.
    TSharedRef<SWidget> Destinations(const TSharedPtr<FInventoryMove>& Move, TFunction<bool()> CanChoose)
    {
        const auto Choices = SNew(SVerticalBox);
        const auto Workspace = InventoryWorkspace();
        bool bHasOpen = false;
        const auto Add = [&](const TSharedPtr<SOpenLegendReading>& Target) {
            if (!Target || !Target->AcceptsMove(*Move)) return;
            const auto Weak = TWeakPtr<SOpenLegendReading>(Target);
            const uint64 Page = Target->InventoryPageId;
            const auto Current = [Weak, Page] {
                const auto Receiver = Weak.Pin();
                return Receiver && Receiver->InventoryPageId == Page && Receiver->InventoryIsOpen();
            };
            const auto CanMove = [Weak, Current, CanChoose, Move] {
                return CanChoose() && Current() && Weak.Pin()->AcceptsMove(*Move);
            };
            const auto Label = FText::FromString(TEXT("Move to ") + Target->InventoryLocationLabel());
            Choices->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
                .IsEnabled_Lambda(CanMove)
                .OnClicked_Lambda([Weak, Move, CanMove] {
                    if (CanMove())
                    {
                        Move->Origin = FSlateApplication::Get().GetKeyboardFocusedWidget();
                        Weak.Pin()->ReceiveMove(Move, false);
                    }
                    return FReply::Handled();
                })[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).AutoWrapText(true)
                    .Text_Lambda([Label, Current] {
                        return Current() ? Label : FText::FromString(TEXT("Destination changed. Reopen Move."));
                    })]];
            bHasOpen = true;
        };
        Add(Workspace);
        for (const auto& Bag : Workspace->Bags) Add(Bag.ReaderView);
        const auto Picker = SNew(SOpenLegendCarriedMove).Session(Session.Get()).Move(Move)
            .CanSubmit(CanChoose).Submit(SubmitCommand);
        Choices->AddSlot().AutoHeight()[Picker];
        Picker->Start(bHasOpen);
        return Choices;
    }

    void AddMove(const TSharedRef<SVerticalBox>& Details, const FObject& Item, TWeakPtr<SBox> Spot, uint64 Page)
    {
        const auto Move = PrepareMove(Item, Page, {});
        if (!Move)
        {
            Details->AddSlot().AutoHeight()[SText(TEXT("No items available to move."))];
            return;
        }
        const auto Panel = SNew(SBox);
        const auto Open = MakeShared<bool>(false);
        const auto Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this));
        const auto CanChoose = [Weak, Spot, Move] {
            const auto Owner = Weak.Pin();
            return Owner && Spot.IsValid() && Owner->OpenInventoryDetail.Pin() == Spot.Pin() && Move->Current();
        };
        Details->AddSlot().AutoHeight()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([Open] {
                return FText::FromString(*Open ? TEXT("Close destinations") : TEXT("Move…"));
            })
            .IsEnabled_Lambda([Open, CanChoose] { return *Open || CanChoose(); })
            .OnClicked_Lambda([Weak, Move, CanChoose, Open, Place = TWeakPtr<SBox>(Panel)] {
                const auto Owner = Weak.Pin();
                const auto Widget = Place.Pin();
                if (!Owner || !Widget || !Owner->Session.IsValid()) return FReply::Handled();
                if (*Open)
                {
                    *Open = false;
                    Widget->SetContent(SNullWidget::NullWidget);
                }
                else if (CanChoose())
                {
                    *Open = true;
                    Widget->SetContent(Owner->Destinations(Move, [Open, CanChoose] { return *Open && CanChoose(); }));
                }
                return FReply::Handled();
            })];
        Details->AddSlot().AutoHeight()[Panel];
        Details->AddSlot().AutoHeight()[SNew(STextBlock).Font(FMenuStyle::Get().Body(9.75f))
            .ColorAndOpacity(FMenuStyle::Get().Muted).AutoWrapText(true)
            .Text_Lambda([Weak] {
                const auto View = Weak.Pin();
                const auto Target = View ? View->QuickDestination() : nullptr;
                return Target ? Target->QuickMoveHint : FText::GetEmpty();
            })];
    }

    static TSharedRef<STextBlock> SText(const FString& Text)
    {
        return SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Text)).AutoWrapText(true);
    }

    // Bound an edited quantity by the values disclosed with the exact command.
    // A split addresses the representative lot, while Drop can use the offered group token.
    static uint64 MaximumAmount(const FObject& Item, const FObject& Command)
    {
        uint64 Quantity = 0;
        uint64 Available = 0;
        const FString Type = String(Command, TEXT("type"));
        const auto Group = Object(Item, TEXT("group"));
        if (Type == TEXT("split-item"))
        {
            OpenLegendWire::ReadRevision(Group ? *Group : *Item,
                Group ? TEXT("representativeQuantity") : TEXT("quantity"), Quantity);
            OpenLegendWire::ReadRevision(Group ? *Group : *Item,
                Group ? TEXT("representativeAvailableQuantity") : TEXT("availableQuantity"), Available);
            return Quantity > 1 ? FMath::Min(Available, Quantity - 1) : 0;
        }
        if (Type == TEXT("drop"))
        {
            OpenLegendWire::ReadRevision(*Command, TEXT("quantity"), Quantity);
            OpenLegendWire::ReadRevision(*Item, TEXT("availableQuantity"), Available);
            return FMath::Min(Available, Quantity);
        }
        return 0;
    }

    void AddInventoryAction(const TSharedRef<SVerticalBox>& Details, const FObject& Item,
        const FObject& Action, uint64 Page)
    {
        const auto Command = Object(Action, TEXT("command"));
        const FString Label = String(Action, TEXT("label"));
        if (!Command || Label.IsEmpty()) return;
        const FString Reason = String(Action, TEXT("reason"));
        const bool bOffered = Bool(Action, TEXT("enabled"));
        const FString Type = String(Command, TEXT("type"));
        const bool bHasAmount = Type == TEXT("drop") || Type == TEXT("split-item");
        const uint64 Maximum = bHasAmount ? MaximumAmount(Item, Command) : 0;
        TSharedPtr<SInventoryAmount> Amount;
        if (Maximum > 1 && Bool(Item, TEXT("divisible")))
            SAssignNew(Amount, SInventoryAmount).Maximum(Maximum);
        const auto CanApply = [this, Page, bOffered, bHasAmount, Maximum, Amount] {
            return bOffered && (!bHasAmount || Maximum > 0) && (!Amount || Amount->GetAmount()) && CurrentInventoryPage(Page)
                && SubmitCommand && CanSubmitCommand && CanSubmitCommand();
        };
        const auto Row = SNew(SVerticalBox);
        if (Amount)
            Row->AddSlot().AutoHeight().Padding(0, 4, 0, 8)[Amount.ToSharedRef()];
        Row->AddSlot().AutoHeight().HAlign(HAlign_Left)[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Label)).IsEnabled_Lambda(CanApply)
            .OnClicked_Lambda([this, Command, Amount, CanApply, bHasAmount, Maximum] {
                if (CanApply())
                {
                    auto Chosen = MakeShared<FJsonObject>(*Command);
                    if (bHasAmount) Chosen->SetNumberField(TEXT("quantity"), Amount ? *Amount->GetAmount() : Maximum);
                    SubmitCommand(MoveTemp(Chosen));
                }
                return FReply::Handled();
            })];
        Details->AddSlot().AutoHeight()[Row];
        if (!bOffered && !Reason.IsEmpty()) Details->AddSlot().AutoHeight()[SText(Reason)];
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    TFunction<bool()> CanSubmitCommand;
    TFunction<void(TSharedPtr<FJsonObject>)> SubmitCommand;
    TSharedPtr<SHorizontalBox> InventoryPath;
    TSharedPtr<SEditableTextBox> InventorySearch;
    TSharedPtr<SBox> Detail;
    TWeakPtr<SBox> OpenInventoryDetail;
    ECharacterSection CharacterSection = ECharacterSection::Condition;
    TSharedPtr<STextBlock> CharacterTitle;
    TWeakPtr<SButton> CharacterConditionTab;
    TSharedPtr<SVerticalBox> CharacterRows, CharacterLeading, CharacterStats, CharacterInjuries, CharacterOutings, CharacterSupplement;
    TArray<FCharacterStatRow> CharacterStatRows;
    TWeakPtr<FJsonValue> LastCharacterAttributes, LastCharacterInjuries, LastCharacterScars;
    TSharedPtr<FJsonValue> LastCharacterOutings;
    TWireStringMap<TWeakPtr<SButton>> OutingButtons;
    TArray<TSharedPtr<FJsonValue>, TInlineAllocator<10>> CharacterFields;
    bool bHasDetail = false, bJournal = false, bShowCharacter = false, bUseCharacterSheet = false, bFigureStacked = false;
    bool bMounted = false;
    FString RecordQuery, EventCategory, RecordCursor, InventoryFilter, InventorySort;
    bool bMemoryThoughts = false;
    bool bMemorySpeechOnly = false;
    FString CurrentRecord;
    FDelegateHandle ViewChanged;
    TSharedPtr<SVerticalBox> Rows;
    TSharedPtr<SMenuReadRegion> ReadRegion;
    bool bHasPresentedRows = false;
    TSharedPtr<SEditableTextBox> RecordSearch;
    TSharedPtr<SScrollBox> Scroll;
    TSharedPtr<SScrollBox> BodyScroll;
    TSharedPtr<SSpinBox<int32>> EventDay;
    TSharedPtr<SEditableTextBox> EventClock;
    TOptional<double> EventAt;
    FString NewerEvents;
    TSharedPtr<SBox> FigurePanel;
    TSharedPtr<SWidget> Appearance;
    TWeakPtr<FJsonValue> LastPortrait, LastPorts, LastRelease;
    TWeakPtr<FJsonValue> LastEvents, LastStory, LastPractice;
    FObject Sources[2];
    FObject PresentedInventory, InitialInventory;
    FObject PlansPage, PlanBeingEdited, PrivateNoteTarget, PlanReminder;
    FObject GoalImpact;
    TSharedPtr<FJsonObject> ImpactCommand;
    FString ImpactObjective;
    uint64 GoalImpactRead = 0;
    TOptional<FJournalDraftOwner> JournalDraftOwner;
    bool bJournalReadDenied = false;
    TSharedPtr<SEditableTextBox> PlanEditor, PrivateNoteEditor;
    TWeakPtr<SMenuAnchor> PrivateNotePersonMenu;
    TSharedPtr<SBox> PlanTrade;
    TWeakPtr<FJsonValue> LastPlanOffers;
    FString PlanText, PlanAfter, GoalAfter, PrivateNoteText, PrivateNoteMinutes, PrivateNoteRepeats;
    bool bPlanTextEdited = false, bPrivateNoteTextEdited = false;
    bool bPlanNeedsCurrentRow = false, bNeedsPrivateNoteText = false;
    enum class ENoteReminder { Keep, Timed, Encounter };
    ENoteReminder PrivateNoteReminder = ENoteReminder::Keep;
    FString PrivateNoteSubject, PrivateNoteSubjectName;
    bool bRepeatNoteEncounter = false;
    FString PlanReviewMinutes, PlanReviewRepeats;
    FString PlanParent;
    TWireStringMap<FString> PlanDetailInputs;
    bool bClearPlanReview = false, bPlanParentEdited = false;
    FString PlanSearchText, PlanDayText, PlanQuery;
    FString JournalSource, JournalLinkScope, JournalLinkEpoch, ConversationSource;
    TSharedPtr<FJsonObject> JournalLink;
    TOptional<double> PlanFrom, PlanBefore;
    bool bIncludeHiddenPlans = false;
    bool bEditingPlan = false, bEditingPrivateNote = false;
    FString InspectedInventoryItem;
    TArray<TPair<FString, TWeakPtr<SInventoryTile>>> InventoryTiles;
    bool bShowAbilities = false;
    TOptional<int64> NextActivity;
    TOptional<uint64> ContainerRevision;
    uint64 EvidenceRead = 0, RecipientRead = 0;
    bool bRequestedEvents = false, bRenderedSkills = false;
    TSharedPtr<SWidget> Notes, Places;
    TSharedPtr<SBox> PlacesDock, MapSurface;
    TArray<FBagView> Bags;
    TSharedPtr<SOverlay> BagHost;
    TSharedPtr<SBox> TransferHost;
    TFunction<FObject()> InventoryPending;
    TWeakPtr<const FJsonObject> TransferRequest;
    FText TransferError;
    FString TransferSource;
    TWeakPtr<SOpenLegendReading> TransferOwner;
    TWeakPtr<SWidget> TransferOpener;
    TSharedPtr<SWrapBox> BagLinks;
    TWeakPtr<SInventoryBagWindow> ActiveBag;
    // A compact window hides the bag to show belongings. It is still the
    // player's chosen quick destination until another opens or it closes.
    TWeakPtr<SOpenLegendReading> QuickBag;
    TFunction<FVector2D()> BagBounds;
    TFunction<double()> BagInset, BagFooter;
    bool bBagReader = false;
    TSharedPtr<SResponsiveGridPanel> Columns, RecordColumns;
    TSharedPtr<SWidget> ListPane, DetailPane;
    TSharedPtr<SBox> CharacterSheet;
    TSharedPtr<SWidget> Reader;
    TWeakPtr<SOpenLegendReading> BagOwner;
    FText QuickMoveHint;
    FString InventoryTitle, DisplayedContainer, WorldRoot;
    EReading Selected = EReading::Closed;
    FReadKey Key;
    FText Status, ReadError, CurrentStory, EquipmentName;
    bool bNeedsInspection = false;
    FString InventoryStart, InventoryCursor, InventoryContainer, InventoryQuery, EventsCursor, LoadedJournalRevision;
    bool bHistoricEvents = false;
    bool bJournalLoaded = false;
    TOptional<uint64> Older, Watermark;
    uint64 Revision = 0;
    uint64 InventoryPageId = 0, InventoryPageRevision = 0, InventoryChoice = 0;
    uint64 ReadSequence = 0;
    uint64 ActiveRead = 0;
    double Started = 0.0;
    bool bRefresh = false;
};

// A visited Journal section keeps its own selection, search, cursor and
// scroll position. The shared Notes and Places widgets retain their edit guards.
class SOpenLegendReadingWorkspace final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendReadingWorkspace) {}
        SLATE_EVENT(FSimpleDelegate, Escape)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args, UOpenLegendSession& Session, TFunction<bool()> CanSubmit,
        TFunction<void(TSharedPtr<FJsonObject>)> Submit, TSharedRef<SWidget> Notes, TSharedRef<SWidget> Places)
    {
        Escape = Args._Escape;
        Owner = &Session;
        JournalCanSubmit = CanSubmit;
        JournalSubmit = Submit;
        ChildSlot[SNew(SOverlay)
            + SOverlay::Slot()[SAssignNew(Belongings, SOpenLegendReading).Session(&Session)
                .CanSubmitCommand(CanSubmit).SubmitCommand(Submit)]
            + SOverlay::Slot()[SAssignNew(Skills, SOpenLegendReading).Session(&Session)]
            + SOverlay::Slot()[SAssignNew(RecordLayout, SBox).Visibility(EVisibility::SelfHitTestInvisible)]];
        RecordReaders = SNew(SOverlay)
            + SOverlay::Slot()[SAssignNew(Auxiliary, SOpenLegendReading).Session(&Session).Notes(Notes).Places(Places)
                .CanSubmitCommand(CanSubmit).SubmitCommand(Submit)];
        LayoutJournal(false);
    }

    FReply OnPreviewKeyDown(const FGeometry&, const FKeyEvent& Event) override
    {
        if (Event.GetKey() != EKeys::Escape || FSlateApplication::Get().AnyMenusVisible()) return FReply::Unhandled();
        // Text editors consume Escape. Resolve the current reader's own layer
        // before they can swallow the shortcut that dismisses the workspace.
        if (!Event.IsRepeat())
        {
            if (Active == Belongings && Belongings->DismissInventoryLayer()) return FReply::Handled();
            Escape.ExecuteIfBound();
        }
        return FReply::Handled();
    }

    void Tick(const FGeometry& Geometry, double Now, float Delta) override
    {
        SCompoundWidget::Tick(Geometry, Now, Delta);
        const bool bNarrow = Geometry.GetLocalSize().X <= 720;
        if (bJournal && bNarrow != bCompact) LayoutJournal(bNarrow);
    }

    bool SetPage(EOpenLegendMenuPage Page)
    {
        TSharedPtr<SOpenLegendReading> Next;
        switch (Page)
        {
        case EOpenLegendMenuPage::Character:
        case EOpenLegendMenuPage::Inventory: Next = Belongings; break;
        case EOpenLegendMenuPage::Skills: Next = Skills; break;
        case EOpenLegendMenuPage::Journal: return OpenJournal(Section);
        case EOpenLegendMenuPage::Events:
            if (!QuickEvents) QuickEvents = AddReader();
            Next = QuickEvents;
            break;
        case EOpenLegendMenuPage::Notes:
        case EOpenLegendMenuPage::Map: Next = Auxiliary; break;
        default: break;
        }
        if (!SwitchTo(Next, [Next, Page] { return !Next || Next->SetPage(Page); })) return false;
        if (bJournal)
        {
            bJournal = false;
            LayoutJournal(bCompact);
        }
        return true;
    }

    TSharedPtr<SOpenLegendReading> Belongings;
    TFunction<bool()> CanEndTrade;
    TFunction<bool()> CanWriteJournal;
    TFunction<FObject()> RetainedJournalCommand;
    bool ShowingEvents() const
    {
        return Active && (Active == QuickEvents || (bJournal && Section == EReading::Events));
    }
    void FilterSpeech()
    {
        if (OpenJournal(EReading::Events) && Active) Active->ShowSpeech();
    }
    void OpenPlans(bool bReviewReminder)
    {
        if (OpenJournal(EReading::Plans) && bReviewReminder && Active) Active->ReviewJournalReminder();
    }
    void JournalWriteResult(const FObject& Command, bool bSaved)
    {
        const auto* Plans = Readers.Find(EReading::Plans);
        if (Plans && *Plans) (*Plans)->JournalWriteResult(Command, bSaved);
    }

private:
    TSharedPtr<SOpenLegendReading> AddReader(bool bPlans = false)
    {
        if (!Owner.IsValid()) return {};
        const auto SectionReader = SNew(SOpenLegendReading).Session(Owner.Get())
            .CanSubmitCommand(bPlans ? CanWriteJournal : JournalCanSubmit).SubmitCommand(JournalSubmit);
        SectionReader->CanEndTrade = CanEndTrade;
        if (bPlans) SectionReader->RetainedJournalCommand = RetainedJournalCommand;
        SectionReader->FindConversation = [this] { OpenJournal(EReading::Memories, {}, true); };
        SectionReader->AddJournalSource = [this](const FString& Source) {
            if (OpenJournal(EReading::Plans) && Active) Active->ChooseJournalSource(Source);
        };
        SectionReader->ReadJournalLink = [this](const TSharedPtr<FJsonObject>& Link) { OpenJournal(EReading::Memories, Link); };
        SectionReader->ReturnToPlans = [this] { OpenJournal(EReading::Plans); };
        RecordReaders->AddSlot()[SectionReader];
        return SectionReader;
    }

    bool SwitchTo(TSharedPtr<SOpenLegendReading> Next, TFunctionRef<bool()> Open)
    {
        if (Next == Active) return Open();
        if (Active && !Active->Suspend()) return false;
        if (!Open())
        {
            if (Active) Active->Resume();
            return false;
        }
        Active = MoveTemp(Next);
        return true;
    }

    bool OpenJournal(EReading Mode, TSharedPtr<FJsonObject> Link = {}, bool bPreferSpeech = false)
    {
        auto Next = Auxiliary;
        if (Mode != EReading::Notes && Mode != EReading::People && Mode != EReading::Places)
        {
            auto& SectionReader = Readers.FindOrAdd(Mode);
            if (!SectionReader) SectionReader = AddReader(Mode == EReading::Plans);
            Next = SectionReader;
        }
        if (Next && Mode == EReading::Memories) Next->ChooseJournalLink(MoveTemp(Link), bPreferSpeech);
        if (!SwitchTo(Next, [Next, Mode] { return Next && Next->Open(Mode, true); })) return false;
        Section = Mode;
        if (!bJournal)
        {
            bJournal = true;
            const double Width = GetCachedGeometry().GetLocalSize().X;
            LayoutJournal(Width > 0 && Width <= 720);
        }
        ScrollToSection();
        return true;
    }

    void ScrollToSection()
    {
        if (bCompact && Navigation)
            if (const auto* Tab = Tabs.Find(Section))
                Navigation->ScrollDescendantIntoView(*Tab, false, EDescendantScrollDestination::IntoView, 8);
    }

    TSharedRef<SWidget> SectionTab(const TCHAR* Name, const TCHAR* Icon, EReading Mode)
    {
        if (const auto* Known = Tabs.Find(Mode)) return Known->ToSharedRef();
        const auto& Style = FMenuStyle::Get();
        const auto Button = SNew(SMenuToggleButton).ButtonStyle(&Style.MenuRow).HAlign(HAlign_Left)
            .ContentPadding(FMargin(8, 4)).AccessibleText(FText::FromString(Name))
            .OnClicked_Lambda([this, Mode] { OpenJournal(Mode); return FReply::Handled(); })[
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[
                    SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image_Lambda([this, Mode, Icon] {
                        return FMenuStyle::Get().Icon(Icon, Section == Mode);
                    })]]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                    SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(Name))
                        .ColorAndOpacity_Lambda([this, Mode, &Style] {
                            return FSlateColor(Section == Mode ? Style.Gold : Style.Ink);
                        })]];
        Button->SetAppearPressed(TAttribute<bool>::CreateLambda([this, Mode] { return Section == Mode; }));
        const auto Tab = SNew(SBox).MinDesiredHeight(32)[Button];
        Tabs.Add(Mode, Tab);
        return Tab;
    }

    void LayoutJournal(bool Compact)
    {
        bCompact = Compact;
        RecordLayout->SetContent(SNullWidget::NullWidget);
        Navigation.Reset();
        if (!bJournal)
        {
            RecordLayout->SetContent(RecordReaders.ToSharedRef());
            return;
        }

        const auto& Style = FMenuStyle::Get();
        const auto Strip = SAssignNew(Navigation, SScrollBox).Orientation(bCompact ? Orient_Horizontal : Orient_Vertical)
            .ScrollBarVisibility(EVisibility::Collapsed).AllowOverscroll(EAllowOverscroll::No)
            .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(8);
        Strip->AddSlot().Padding(0, 0, 4, 4)[SectionTab(TEXT("Events"), TEXT("ui-events"), EReading::Events)];
        Strip->AddSlot().Padding(0, 0, 4, 4)[SectionTab(TEXT("Memories"), TEXT("ui-memories"), EReading::Memories)];
        Strip->AddSlot().Padding(0, 0, 4, 4)[SectionTab(TEXT("Character notes"), TEXT("ui-notes"), EReading::Notes)];
        Strip->AddSlot().Padding(0, 0, 4, 4)[SectionTab(TEXT("People"), TEXT("ui-people"), EReading::People)];
        Strip->AddSlot().Padding(0, 0, 4, 4)[SectionTab(TEXT("Plans"), TEXT("ui-commitments"), EReading::Plans)];
        Strip->AddSlot().Padding(0, 0, 4, 4)[SectionTab(TEXT("Places"), TEXT("ui-places"), EReading::Places)];
        Strip->AddSlot().Padding(0, 0, 4, 4)[SectionTab(TEXT("Story"), TEXT("ui-story"), EReading::Journal)];
        if (bCompact)
            RecordLayout->SetContent(SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[Strip]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 12)[SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&Style.Divider)]]
                + SVerticalBox::Slot().FillHeight(1)[RecordReaders.ToSharedRef()]);
        else
            RecordLayout->SetContent(SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 12, 0)[SNew(SBox).WidthOverride(228)[Strip]]
                + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 16, 0)[SNew(SBox).WidthOverride(1)[SNew(SImage).Image(&Style.Divider)]]
                + SHorizontalBox::Slot().FillWidth(1)[RecordReaders.ToSharedRef()]);
        ScrollToSection();
    }

    FSimpleDelegate Escape;
    TFunction<bool()> JournalCanSubmit;
    TFunction<void(TSharedPtr<FJsonObject>)> JournalSubmit;
    TWeakObjectPtr<UOpenLegendSession> Owner;
    TSharedPtr<SOpenLegendReading> Skills, Auxiliary, QuickEvents, Active;
    TMap<EReading, TSharedPtr<SOpenLegendReading>> Readers;
    TMap<EReading, TSharedPtr<SWidget>> Tabs;
    TSharedPtr<SOverlay> RecordReaders;
    TSharedPtr<SBox> RecordLayout;
    TSharedPtr<SScrollBox> Navigation;
    EReading Section = EReading::Events;
    bool bJournal = false, bCompact = false;
};
}

TSharedRef<SWidget> MakeOpenLegendReading(UOpenLegendSession& Session, TFunction<bool()> CanSubmitCommand,
    TFunction<void(TSharedPtr<FJsonObject>)> SubmitCommand, TSharedRef<SWidget> Notes, TSharedRef<SWidget> Places, FSimpleDelegate Escape)
{
    return SNew(SOpenLegendReadingWorkspace, Session, MoveTemp(CanSubmitCommand), MoveTemp(SubmitCommand), Notes, Places)
        .Escape(MoveTemp(Escape));
}

bool SetOpenLegendReadingPage(SWidget& Widget, EOpenLegendMenuPage Page)
{
    return static_cast<SOpenLegendReadingWorkspace&>(Widget).SetPage(Page);
}

TSharedRef<SWidget> MakeOpenLegendInventoryWindows(SWidget& Reading, TFunction<FVector2D()> WorkspaceSize,
    TFunction<double()> TopInset, TFunction<double()> BottomInset)
{
    return static_cast<SOpenLegendReadingWorkspace&>(Reading).Belongings->InstallInventoryWindows(MoveTemp(WorkspaceSize),
        MoveTemp(TopInset), MoveTemp(BottomInset));
}

bool OpenLegendInventoryWindowOwnsFocus(const SWidget& Reading)
{
    return static_cast<const SOpenLegendReadingWorkspace&>(Reading).Belongings->InventoryWindowOwnsFocus();
}

bool DismissOpenLegendInventoryLayer(SWidget& Reading)
{
    return static_cast<SOpenLegendReadingWorkspace&>(Reading).Belongings->DismissInventoryLayer();
}

bool OpenOpenLegendStorage(SWidget& Widget, const FString& Contact, FObject Page)
{
    return static_cast<SOpenLegendReadingWorkspace&>(Widget).Belongings->OpenStorage(Contact, MoveTemp(Page));
}

void SetOpenLegendReaderStorage(SWidget& Widget, FOpenLegendInspectStorage Inspect)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).Belongings->InspectStorage = MoveTemp(Inspect);
}

void SetOpenLegendReaderTrade(SWidget& Widget, TFunction<void(const FString&, FObject)> OpenTrade)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).Belongings->OpenTrade = MoveTemp(OpenTrade);
}

void SetOpenLegendReaderTradeEnding(SWidget& Widget, TFunction<bool()> CanEndTrade)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).CanEndTrade = MoveTemp(CanEndTrade);
}

void SetOpenLegendJournalWriting(SWidget& Widget, TFunction<bool()> CanWrite,
    TFunction<FObject()> RetainedCommand)
{
    auto& Workspace = static_cast<SOpenLegendReadingWorkspace&>(Widget);
    Workspace.CanWriteJournal = MoveTemp(CanWrite);
    Workspace.RetainedJournalCommand = MoveTemp(RetainedCommand);
}

void SetOpenLegendInventoryWriting(SWidget& Widget, TFunction<FObject()> Pending)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).Belongings->SetInventoryWriting(MoveTemp(Pending));
}

void ReportOpenLegendInventoryWrite(SWidget& Widget, const FObject& Command, bool bAccepted, const FString& Message)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).Belongings->InventoryWriteResult(Command, bAccepted, Message);
}

void ReportOpenLegendInventoryChanged(SWidget& Widget)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).Belongings->InventoryChanged();
}

void ReportOpenLegendJournalWrite(SWidget& Widget, const FObject& Command, bool bSaved)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).JournalWriteResult(Command, bSaved);
}

bool OpenLegendShowingEvents(const SWidget& Widget)
{
    return static_cast<const SOpenLegendReadingWorkspace&>(Widget).ShowingEvents();
}

void OpenLegendFilterSpeech(SWidget& Widget)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).FilterSpeech();
}

void OpenOpenLegendPlans(SWidget& Widget, bool bReviewReminder)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).OpenPlans(bReviewReminder);
}
