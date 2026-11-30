#include "OpenLegendReading.h"
#include "OpenLegendNotes.h"
#include "OpenLegendPlaces.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendMenuPage.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendSettings.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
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
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSpinBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

enum class EReading { Closed, Character, Skills, Inventory, Events, Journal, Memories, Commitments, Notes, People, Places, Map, ObjectHistory, Activity };
enum class ECharacterSection { Condition, Attributes, Mind };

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
            && Disclosure.Equals(Other.Disclosure, ESearchCase::CaseSensitive) && Details == Other.Details
            && SameWireText(Action, Other.Action) && SameWireText(Support, Other.Support) && Stock == Other.Stock
            && bCanUseInventory == Other.bCanUseInventory && bItemArt == Other.bItemArt && bPaused == Other.bPaused;
    }
};

// Drag, Move and matching-stack choices all go through the same revision-checked inventory command.
TSharedPtr<FJsonObject> ArrangeItem(const FObject& Item, const FString& TargetId, uint64 TargetRevision,
    uint64 Quantity, bool bMerge, TOptional<uint64> CheckedContents = {})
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
    if (const auto Bag = Object(Item, TEXT("container")))
    {
        uint64 Contents;
        if (CheckedContents) Contents = *CheckedContents;
        else if (!OpenLegendWire::ReadRevision(*Bag, TEXT("revision"), Contents)) return nullptr;
        Command->SetNumberField(TEXT("expectedContentsRevision"), Contents);
    }
    const auto Group = Object(Item, TEXT("group"));
    if (!bMerge && Group) Command->SetStringField(TEXT("inventoryGroup"), String(Group, TEXT("token")));
    return Command;
}

struct FCarriedMove
{
    FObject Record;
    FString Item, Source, Actor;
    uint64 Available = 0;
    bool bBag = false;
};

// One explicitly opened, scoped destination read. Rust supplies each exact
// container revision and still validates capacity, access and ancestry at commit.
class SOpenLegendCarriedMove final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendCarriedMove) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(FCarriedMove, Move)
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

    void Start()
    {
        // A bag's item revision is separate from its contents revision.
        // Read the exact current bag only when someone requests a move.
        if (Move.bBag) Read(Move.Item, FString(), true);
        else Read(Move.Actor);
    }

private:
    void Read(const FString& Container, const FString& Cursor = {}, bool bSource = false)
    {
        auto* Owner = Session.Get();
        if (!Owner || bLoading || bSubmitted || !CanSubmit()) return;
        Rows->ClearChildren();
        Status = FText::FromString(TEXT("Opening inventory…"));
        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("containerId"), Container);
        Body->SetStringField(TEXT("filter"), TEXT("containers"));
        if (!Cursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), Cursor);
        bLoading = Owner->Send(TEXT("/api/inventory"), Body,
            [Weak = TWeakPtr<SOpenLegendCarriedMove>(SharedThis(this)), Container, bSource](int32 Code, FObject Result)
        {
            if (const auto Self = Weak.Pin()) Self->Finish(Code, Result, Container, bSource);
        });
        if (!bLoading) Status = FText::FromString(TEXT("Could not open this container."));
    }

    void Finish(int32 Code, const FObject& Result, const FString& Container, bool bSource)
    {
        bLoading = false;
        if (!CanSubmit())
        {
            Status = FText::FromString(TEXT("Choose where to move this item again."));
            return;
        }
        const auto Target = Object(Result, TEXT("container"));
        const auto& Path = Array(Result, TEXT("breadcrumbs"));
        uint64 Revision = 0;
        if (Code != 200 || !Bool(Result, TEXT("ok")) || !Target
            || !String(Target, TEXT("id")).Equals(Container, ESearchCase::CaseSensitive)
            || Path.IsEmpty() || !String(Record(Path[0]), TEXT("id")).Equals(Move.Actor, ESearchCase::CaseSensitive)
            || !OpenLegendWire::ReadRevision(*Target, TEXT("revision"), Revision))
        {
            const FString Message = String(Result, TEXT("message"));
            Status = FText::FromString(Message.IsEmpty() ? TEXT("Could not open this container.") : Message);
            return;
        }
        if (bSource)
        {
            ContentsRevision = Revision;
            Read(Move.Actor);
            return;
        }
        if (Path.ContainsByPredicate([this](const auto& Entry) {
            return String(Record(Entry), TEXT("id")).Equals(Move.Item, ESearchCase::CaseSensitive);
        }))
        {
            Status = FText::FromString(TEXT("Choose a different container."));
            return;
        }
        Status = FText::FromString(Container.Equals(Move.Actor, ESearchCase::CaseSensitive)
            ? TEXT("Your belongings") : String(Target, TEXT("name")));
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
            if (!Id.IsEmpty() && !Id.Equals(Move.Item, ESearchCase::CaseSensitive)
                && !Name.IsEmpty() && Object(Bag, TEXT("container")))
                Button(TEXT("Open ") + Name, [this, Id] { Read(Id); });
        }
        const FString Next = String(Result, TEXT("next"));
        if (!Next.IsEmpty()) Button(TEXT("More bags"), [this, Container, Next] { Read(Container, Next); });
        if (Container.Equals(Move.Source, ESearchCase::CaseSensitive)) return;

        TSharedPtr<SSpinBox<int64>> Amount;
        if (Move.Available > 1)
        {
            Rows->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Amount to move")))];
            Rows->AddSlot().AutoHeight()[
                SAssignNew(Amount, SSpinBox<int64>).Style(&FMenuStyle::Get().NumberField).Font(FMenuStyle::Get().Body(12)).Value(1).MinValue(1)
                .MaxValue(static_cast<int64>(Move.Available)).Delta(1)
                .MinFractionalDigits(0).MaxFractionalDigits(0)];
        }
        Button(TEXT("Move here"), [this, Container, Revision, Amount] {
            const int64 Quantity = Amount ? Amount->GetValue() : 1;
            if (Quantity < 1 || static_cast<uint64>(Quantity) > Move.Available) return;
            auto Command = ArrangeItem(Move.Record, Container, Revision, Quantity, false, ContentsRevision);
            if (!Command) { Status = FText::FromString(TEXT("This item changed. Open its details again.")); return; }
            // The existing command owner retains this operation for receipt recovery.
            bSubmitted = true;
            Submit(MoveTemp(Command));
        });
    }

    bool Ready() const { return !bLoading && !bSubmitted && CanSubmit(); }

    void Button(const FString& Label, TFunction<void()> Action)
    {
        Rows->AddSlot().AutoHeight()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Label))
            .IsEnabled_Lambda([this] { return Ready(); })
            .OnClicked_Lambda([this, Action = MoveTemp(Action)] {
                if (Ready()) Action();
                return FReply::Handled();
            })];
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    FCarriedMove Move;
    TFunction<bool()> CanSubmit;
    TFunction<void(TSharedPtr<FJsonObject>)> Submit;
    TSharedPtr<SVerticalBox> Rows;
    TOptional<uint64> ContentsRevision;
    FText Status;
    bool bLoading = false;
    bool bSubmitted = false;
};

class SOpenLegendReading : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendReading) {}
        SLATE_ARGUMENT(TSharedPtr<SWidget>, Notes)
        SLATE_ARGUMENT(TSharedPtr<SWidget>, Places)
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(TFunction<bool()>, CanSubmitCommand)
        SLATE_ARGUMENT(TFunction<void(TSharedPtr<FJsonObject>)>, SubmitCommand)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        Notes = Args._Notes;
        Places = Args._Places;
        CanSubmitCommand = Args._CanSubmitCommand;
        SubmitCommand = Args._SubmitCommand;
        const auto& Style = FMenuStyle::Get();
        TArray<FMenuChoice> Sorts{{TEXT(""), TEXT("Default order")}, {TEXT("name-asc"), TEXT("Name A–Z")},
            {TEXT("name-desc"), TEXT("Name Z–A")}, {TEXT("quantity-desc"), TEXT("Quantity high–low")}};
        TArray<FMenuChoice> Filters{{TEXT(""), TEXT("All items")}, {TEXT("equipped"), TEXT("Equipped")},
            {TEXT("containers"), TEXT("Containers")}};
        CharacterSheet = SNew(SResponsiveGridPanel, 12).ColumnGutter(6).RowGutter(4)
            + SResponsiveGridPanel::Slot(0).ColumnSpan(0, 12).ColumnSpan(540, 6)[SAssignNew(CharacterRows, SVerticalBox)]
            + SResponsiveGridPanel::Slot(0).ColumnSpan(0, 12).ColumnSpan(540, 6)[SAssignNew(FigurePanel, SBox)];
        const auto Tabs = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 3));
        if (Notes || Places)
        {
            auto AddTab = [&](const TCHAR* Name, const TCHAR* Icon, EReading Page) {
                Tabs->AddSlot().FillLineWhenSizeLessThan(250)[JournalTab(Name, Icon, Page)];
            };
            AddTab(TEXT("Events"), TEXT("ui-events"), EReading::Events);
            AddTab(TEXT("Memories"), TEXT("ui-memories"), EReading::Memories);
            AddTab(TEXT("Notes"), TEXT("ui-notes"), EReading::Notes);
            AddTab(TEXT("People"), TEXT("ui-people"), EReading::People);
            AddTab(TEXT("Commitments"), TEXT("ui-commitments"), EReading::Commitments);
            AddTab(TEXT("Places"), TEXT("ui-places"), EReading::Places);
            AddTab(TEXT("Story"), TEXT("ui-story"), EReading::Journal);
        }
        JournalNav = Tabs;
        Reader = SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[Notes ? Notes.ToSharedRef() : SNullWidget::NullWidget]
                + SVerticalBox::Slot().AutoHeight()[Places ? Places.ToSharedRef() : SNullWidget::NullWidget]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)[
                    SNew(SHorizontalBox).Visibility_Lambda([this] {
                        return Selected == EReading::Events || Selected == EReading::Memories
                            ? EVisibility::Visible : EVisibility::Collapsed;
                    })
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[SNew(STextBlock)
                        .Font(Style.Title(16)).ColorAndOpacity(Style.Ink)
                        .Text_Lambda([this] { return FText::FromString(Selected == EReading::Memories ? TEXT("Memories") : TEXT("Events")); })]
                    + SHorizontalBox::Slot().FillWidth(1)[SAssignNew(RecordSearch, SEditableTextBox).Style(&Style.Field)
                        .HintText_Lambda([this] { return FText::FromString(Selected == EReading::Memories
                            ? TEXT("Search memories") : TEXT("Search perceived events")); })
                        .OnTextCommitted_Lambda([this](const FText& Words, ETextCommit::Type Kind) {
                            if (Kind != ETextCommit::OnEnter) return;
                            RecordQuery = Words.ToString().TrimStartAndEnd();
                            ReloadFirst();
                        })]
                    + SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[SNew(SMenuChoice).Name(TEXT("Event category")).Options(EventCategories())
                        .Visibility_Lambda([this] { return Selected == EReading::Events ? EVisibility::Visible : EVisibility::Collapsed; })
                        .Current([this] { return EventCategory; }).Change([this](FString Value) {
                            if (Value != EventCategory) { EventCategory = MoveTemp(Value); ReloadFirst(); }
                        })]
                    + SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&Style.Button)
                        .Visibility_Lambda([this] { return Selected == EReading::Memories ? EVisibility::Visible : EVisibility::Collapsed; })
                        .Text_Lambda([this] { return FText::FromString(bMemoryThoughts ? TEXT("Include thoughts: on") : TEXT("Include thoughts: off")); })
                        .OnClicked_Lambda([this] { bMemoryThoughts = !bMemoryThoughts; ReloadFirst(); return FReply::Handled(); })]]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[SNew(SMenuDisclosure).InitiallyCollapsed(true)
                    .Visibility_Lambda([this] { return bJournal && Selected == EReading::Events ? EVisibility::Visible : EVisibility::Collapsed; })
                    .HeaderContent()[SText(TEXT("Jump to time"))]
                    .BodyContent()[SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 2))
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
                        .OnClicked_Lambda([this] { Request(false, 0, true); return FReply::Handled(); })]]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).TextStyle(&Style.Label).Text_Lambda([this] { return ReadError.IsEmpty() ? Status : ReadError; })
                    .Visibility_Lambda([this] { return Selected == EReading::Inventory || (ReadError.IsEmpty() && Status.IsEmpty())
                        ? EVisibility::Collapsed : EVisibility::Visible; })
                    .AutoWrapText(true)]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SJadePane).Filigree(true).Padding(FMargin(32, 16))
                    .Visibility_Lambda([this] { return Selected == EReading::Journal && !CurrentStory.IsEmpty()
                        ? EVisibility::Visible : EVisibility::Collapsed; })[
                        SNew(STextBlock).Font(Style.Narration(16)).ColorAndOpacity(Style.Ink)
                            .Text_Lambda([this] { return CurrentStory; }).AutoWrapText(true)]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SVerticalBox).Visibility_Lambda([this] {
                        return Selected == EReading::Inventory && !Key.Scope.IsEmpty()
                            ? EVisibility::Visible : EVisibility::Collapsed;
                    })
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[SNew(STextBlock).Font(Style.Title(16)).ColorAndOpacity(Style.Ink).Text_Lambda([this]
                        { return FText::FromString(InventoryTitle.IsEmpty() ? TEXT("Inventory") : InventoryTitle); })]
                    + SVerticalBox::Slot().AutoHeight()[SAssignNew(InventoryPath, SHorizontalBox)]
                    + SVerticalBox::Slot().AutoHeight()[
                        SAssignNew(InventorySearch, SEditableTextBox).Style(&FMenuStyle::Get().Field)
                        .HintText(FText::FromString(TEXT("Search inventory")))
                        .OnTextCommitted(this, &SOpenLegendReading::SearchInventory)]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 5)[SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(5, 3))
                        + SWrapBox::Slot()[SNew(SMenuChoice).Name(TEXT("Inventory filter"))
                            .Options(Filters).Current([this] { return InventoryFilter; }).Change([this](FString Value) {
                                if (Value != InventoryFilter) { InventoryFilter = MoveTemp(Value); RefreshInventory(); }
                            })]
                        + SWrapBox::Slot()[SNew(SMenuChoice).Name(TEXT("Inventory order"))
                            .Options(Sorts).Current([this] { return InventorySort; }).Change([this](FString Value) {
                                if (Value != InventorySort) { InventorySort = MoveTemp(Value); RefreshInventory(); }
                            })]]]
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
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this] {
                            if (Selected == EReading::Events) return FText::FromString(TEXT("Recent"));
                            if (Selected == EReading::Journal)
                                return FText::FromString(bJournalLoaded
                                    && !LoadedJournalRevision.Equals(Key.Revision, ESearchCase::CaseSensitive)
                                    ? TEXT("Read latest entries") : TEXT("Refresh"));
                            return FText::FromString(TEXT("Refresh"));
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
        ListPane = SNew(SBox).MaxDesiredHeight_Lambda([this] {
            return FOptionalSize(Selected == EReading::Inventory ? 360.f : 640.f);
        })[SAssignNew(ReadRegion, SMenuReadRegion).WaitingSince_Lambda([this] { return ActiveRead && !bHasPresentedRows ? Started : 0.; })[
            SAssignNew(Scroll, SScrollBox).ScrollBarStyle(&Style.ScrollBar) + SScrollBox::Slot()[SAssignNew(Rows, SVerticalBox)]]];
        DetailPane = SNew(SBox).MaxDesiredHeight(640)[SNew(SOverlay)
            + SOverlay::Slot()[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar) + SScrollBox::Slot()[SAssignNew(Detail, SBox)]]
            + SOverlay::Slot().VAlign(VAlign_Top)[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                .Visibility_Lambda([this] { return bHasDetail ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                .Text(FText::FromString(TEXT("Choose an event to read what happened and what you remember."))) ]];
        LayoutRecords();
        BagHost = SNew(SBox);
        ChildSlot[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
            + SScrollBox::Slot()[SAssignNew(Columns, SResponsiveGridPanel, 12).ColumnGutter(6).RowGutter(4)]];
        LayoutColumns();
        SetVisibility(EVisibility::Collapsed);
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
    bool IsPaged() const { return Selected == EReading::Events || LoadsOnOpen(); }
    bool LoadsOnOpen() const
    {
        return Selected == EReading::Journal || Selected == EReading::Inventory
            || Selected == EReading::Memories || Selected == EReading::Commitments || Selected == EReading::ObjectHistory || Selected == EReading::Activity;
    }

public:
    TFunction<void(const FString&)> OpenTrade;

    bool OpenStorage(const FString& Id)
    {
        if (!bMounted || !Session.IsValid() || Id.IsEmpty() || Selected != EReading::Inventory) return false;
        if (BagOwner.IsValid()) { ChangeInventory(Id); return true; }
        if (!Bag)
        {
            Bag = SNew(SOpenLegendReading).Session(Session.Get())
                .CanSubmitCommand(CanSubmitCommand).SubmitCommand(SubmitCommand);
            Bag->BagOwner = SharedThis(this);
            Bag->OpenTrade = OpenTrade;
            Bag->ViewChangedNow();
            LayoutColumns();
            BagHost->SetContent(SNew(SJadePane).Padding(FMargin(8))[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)[SNew(SButton)
                    .ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Close container")))
                    .OnClicked_Lambda([this] { CloseBag(); return FReply::Handled(); })]
                + SVerticalBox::Slot().AutoHeight()[Bag.ToSharedRef()]]);
        }
        if (Bag->Selected != EReading::Inventory)
        {
            Bag->InventoryContainer = Id;
            Bag->ChangeTo(EReading::Inventory);
        }
        else Bag->ChangeInventory(Id);
        return true;
    }

    void CloseBag()
    {
        if (!Bag) return;
        BagHost->SetContent(SNullWidget::NullWidget);
        Bag.Reset();
        LayoutColumns();
    }

    bool SetPage(EOpenLegendMenuPage Page)
    {
        EReading Mode = EReading::Closed;
        switch (Page)
        {
        case EOpenLegendMenuPage::Journal: Mode = bJournal ? Selected : LastJournal; break;
        case EOpenLegendMenuPage::Inventory:
        case EOpenLegendMenuPage::Character: Mode = EReading::Character; break;
        case EOpenLegendMenuPage::Skills: Mode = EReading::Skills; break;
        case EOpenLegendMenuPage::Events: Mode = EReading::Events; break;
        case EOpenLegendMenuPage::Notes: if (Notes) Mode = EReading::Notes; break;
        case EOpenLegendMenuPage::Map: if (Places) Mode = EReading::Map; break;
        default: return Suspend();
        }
        const bool bNewJournal = Page == EOpenLegendMenuPage::Journal;
        const bool bWasJournal = bJournal;
        const bool bChangingEventsHost = bNewJournal != bWasJournal && Selected == EReading::Events && Mode == EReading::Events;
        bJournal = bNewJournal;
        if (ChangeTo(Mode, bShowCharacter))
        {
            if (bNewJournal != bWasJournal) LayoutColumns();
            if (bChangingEventsHost)
            {
                ActiveRead = 0;
                Invalidate();
                ViewChangedNow();
            }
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
        SetVisibility(EVisibility::Collapsed);
        if (Bag) Bag->Suspend();
        ReadRegion->ShowImmediately();
        return true;
    }

    void Resume() { ChangeTo(Selected, bShowCharacter); }

private:
    void LayoutRecords()
    {
        const bool bSplit = bHasDetail || (bJournal && Selected == EReading::Events);
        if (RecordColumns->GetChildren()->Num() == (bSplit ? 2 : 1)) return;
        RecordColumns->ClearChildren();
        RecordColumns->AddSlot(0).ColumnSpan(0, 12).ColumnSpan(560, bSplit ? 7 : 12).VAlign(VAlign_Top)[ListPane.ToSharedRef()];
        if (bSplit)
            RecordColumns->AddSlot(0).ColumnSpan(0, 12).ColumnSpan(560, 5).VAlign(VAlign_Top)[DetailPane.ToSharedRef()];
    }

    virtual void Tick(const FGeometry& Geometry, const double Now, const float Delta) override
    {
        SCompoundWidget::Tick(Geometry, Now, Delta);
        if (!bMounted || !bShowCharacter || !Session.IsValid()) return;
        const UWorld* World = Session->GetWorld();
        const UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
        if (!Viewport) return;
        FVector2D Size;
        Viewport->GetViewportSize(Size);
        Size /= OpenLegendHudScale(Size);
        const bool bUseSheet = Size.X < 720 || Size.Y <= 600;
        if (bUseSheet != bUseCharacterSheet)
        {
            bUseCharacterSheet = bUseSheet;
            LayoutColumns();
        }
    }

    // Keep the same reader, dirty editors and focusable controls when changing
    // destinations. Only their columns change between compact and wide layouts.
    void LayoutColumns()
    {
        Columns->ClearChildren();
        int32 Remaining = 12;
        auto Column = [&](const TSharedRef<SWidget>& Widget, int32 WideSpan) {
            // A compact Character view keeps condition and figure together, then
            // places inventory below them. Other readers keep their own columns.
            const int32 Span = bShowCharacter && bUseCharacterSheet ? 12 : WideSpan;
            Columns->AddSlot(0).ColumnSpan(0, 12).ColumnSpan(720, Span).VAlign(VAlign_Top)[Widget];
            Remaining -= WideSpan;
        };
        if (bJournal) Column(JournalNav.ToSharedRef(), 2);
        if (bShowCharacter) Column(CharacterSheet.ToSharedRef(), Bag ? 6 : 7);
        const int32 BagSpan = Bag ? Remaining / 2 : 0;
        Column(Reader.ToSharedRef(), Remaining - BagSpan);
        if (Bag) Column(BagHost.ToSharedRef(), BagSpan);
        LayoutRecords();
    }

    TSharedRef<SWidget> JournalTab(const TCHAR* Name, const TCHAR* Icon, EReading Mode)
    {
        const auto& Style = FMenuStyle::Get();
        return SNew(SBorder).Padding(0).BorderImage_Lambda([this, Mode, &Style] {
            return Selected == Mode ? &Style.SelectedTile.Normal : FStyleDefaults::GetNoBrush();
        })[SNew(SButton).ButtonStyle(&Style.Quiet).HAlign(HAlign_Left).ContentPadding(FMargin(8, 6))
            .ToolTip(MakeJadeToolTip(FText::FromString(Name))).AccessibleText(FText::FromString(Name))
            .ForegroundColor_Lambda([this, Mode] { return Selected == Mode
                ? FSlateColor(FMenuStyle::Get().Gold) : FSlateColor::UseStyle(); })
            .OnClicked(this, &SOpenLegendReading::Select, Mode)[
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                    SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image_Lambda([this, Mode, Icon] { return FMenuStyle::Get().Icon(Icon, Selected == Mode); })]]
                + SHorizontalBox::Slot().AutoWidth().Padding(5, 0)[SText(Name)]]];
    }

    FReply Select(EReading Mode)
    {
        if (ChangeTo(Mode) && bJournal) LastJournal = Mode;
        return FReply::Handled();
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
        SetVisibility(EVisibility::SelfHitTestInvisible);
        if (bSamePane)
        {
            if (Bag) Bag->Resume();
            ViewChangedNow();
            return true;
        }
        if (bShowCharacter != bCharacter)
        {
            bShowCharacter = bCharacter;
            LayoutColumns();
        }
        if (Mode != EReading::Inventory) CloseBag();
        if (Selected != Mode) { Sources[0].Reset(); Sources[1].Reset(); }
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
        InspectedInventoryItem.Reset();
        Detail->SetContent(SNullWidget::NullWidget);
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
        InventoryPageId = InventoryPageRevision = 0;
        PresentedInventory.Reset();
        InventoryTiles.Reset();
        ContainerRevision.Reset();
        DisplayedContainer.Reset();
        InventoryCursor.Reset();
        InventoryTitle.Reset();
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
        Scroll->ScrollToStart();
    }

    void ResetInventorySearch()
    {
        InventoryQuery.Reset();
        InventorySearch->SetText(FText::GetEmpty());
    }

    void ViewChangedNow()
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto Player = Object(View, TEXT("player"));
        const auto Hints = Object(Player, TEXT("inventoryReadRevision"));
        const FString Disclosure = String(Hints, TEXT("disclosure"));
        const double ContentsRevision = NumberOr(Player, TEXT("inventoryRevision"), -1.0);
        FReadKey Next;
        Next.Scope = String(Object(View, TEXT("access")), TEXT("scope"));
        Next.Timeline = String(View, TEXT("saveTimeline"));
        Next.Actor = String(Player, TEXT("id"));
        if (Selected == EReading::Journal || Selected == EReading::Events || Selected == EReading::Memories || Selected == EReading::Commitments || Selected == EReading::Activity)
        {
            Next.Epoch = String(View, TEXT("historyEpoch"));
            // The history epoch includes the private disclosure revision.
            if (Selected == EReading::Journal) Next.Revision = String(View, TEXT("historyRevision"));
        }
        else if (Selected == EReading::Inventory || Selected == EReading::ObjectHistory)
        {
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
                if (InventoryContainer.IsEmpty())
                {
                    // Use the player's own contents revision. Nearby actors changing their stock
                    // must not interrupt this read. The compact stock also reports holds and item edits.
                    Next.Details[0] = ContentsRevision;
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
        if (!(Next == Key))
        {
            if (!Next.SameOwner(Key) || Next.Epoch != Key.Epoch) { Sources[0].Reset(); Sources[1].Reset(); }
            if (!Next.SameOwner(Key))
            {
                CloseBag();
                ResetCharacter();
                ActiveRead = 0;
                InventoryContainer.Reset();
                RecordQuery.Reset(); RecordSearch->SetText(FText::GetEmpty()); EventCategory.Reset(); EventAt.Reset(); InventoryFilter.Reset(); InventorySort.Reset();
                ResetInventorySearch();
            }
            const bool bJournalAppend = Selected == EReading::Journal && Next.SameOwner(Key)
                && Next.Epoch.Equals(Key.Epoch, ESearchCase::CaseSensitive);
            const bool bRefreshBelongings = Selected == EReading::Inventory && InventoryContainer.IsEmpty()
                && Next.SameOwner(Key) && SameWireText(Next.Disclosure, Key.Disclosure) && Next.bItemArt == Key.bItemArt;
            Key = MoveTemp(Next);
            // An ordinary append must not move the reader or start another database read.
            // A changed history epoch withdraws every retained private page immediately.
            if (!bJournalAppend)
            {
                if (bRefreshBelongings) RefreshInventory();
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
            if (bRefresh && !ActiveRead) Request(false);
        }
    }

    void RenderEvents(const FObject& View)
    {
        const auto Events = View->TryGetField(TEXT("events"));
        if (Events && LastEvents.Pin() == Events) return;
        Rows->ClearChildren();
        LastEvents = Events;
        RenderEventRows(Array(View, TEXT("events")), TEXT("No recent events."));
        bHasPresentedRows = Rows->NumSlots() > 0;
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
            Rows->AddSlot().AutoHeight().Padding(0, 1)[SNew(SBorder).Padding(0).BorderImage_Lambda([this, Id] {
                return !Id.IsEmpty() && SameWireText(Id, CurrentRecord) ? &FMenuStyle::Get().SelectedTile.Normal : FStyleDefaults::GetNoBrush();
            })[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Quiet).ContentPadding(FMargin(8, 6))
                .ToolTip(MakeJadeToolTip(FText::FromString(Message)))
                .OnClicked_Lambda([this, RecordValue, bEvents] { ShowRecord(RecordValue, bEvents); return FReply::Handled(); })[
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)[SNew(STextBlock)
                        .Font(FMenuStyle::Get().Body(10)).ColorAndOpacity(FMenuStyle::Get().Muted).Text(FText::FromString(TimeOfDay))]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)[
                        SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image(FMenuStyle::Get().Icon(*Icon))]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                        SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                        .ColorAndOpacity_Lambda([this, Id] { return !Id.IsEmpty() && SameWireText(Id, CurrentRecord)
                            ? FSlateColor(FMenuStyle::Get().Gold) : FSlateColor::UseForeground(); })
                        .OverflowPolicy(ETextOverflowPolicy::Ellipsis).Text(FText::FromString(Message))]]]];
        }
        if (Latest) ShowRecord(Chosen ? Chosen : Latest, bEvents);
        else CurrentRecord.Reset();
        Status = Latest ? FText::GetEmpty() : FText::FromString(Empty);
    }

    static FString RecordText(const FObject& Entry, bool bEvent)
    {
        const FString Words = bEvent ? String(Object(Entry, TEXT("speechPresentation")), TEXT("personalText")) : FString();
        return Words.IsEmpty() ? String(Entry, TEXT("text")) : Words;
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
        const bool bSent = Owner->Send(TEXT("/api/world-events/sources"), RequestData,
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
        Body->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[SNew(STextBlock).TextStyle(&Style.Label)
            .LineHeightPercentage(1.4f).AutoWrapText(true).Text(FText::FromString(RecordText(Entry, bEvent)))];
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
        for (const auto& Value : Array(Player, TEXT("practice")))
        {
            const auto Skill = Record(Value);
            const auto& Style = FMenuStyle::Get();
            const auto SkillBody = SNew(SVerticalBox);
            Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[SNew(SBorder).BorderImage(&Style.Hud).Padding(12)[SkillBody]];
            SkillBody->AddSlot().AutoHeight()[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1)[Heading(String(Skill, TEXT("name")))]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6, 0, 0, 0)[
                    SNew(STextBlock).Font(Style.Body(12)).ColorAndOpacity(Style.Gold).Text(FText::FromString(String(Skill, TEXT("rankLabel"))))]];
            for (const TCHAR* Field : {TEXT("progressText"), TEXT("authoredStartingText"), TEXT("scope"), TEXT("effect")})
            {
                if (FCString::Strcmp(Field, TEXT("authoredStartingText")) == 0 && !Bool(Skill, TEXT("starting"))) continue;
                const auto Text = String(Skill, Field);
                if (!Text.IsEmpty())
                    SkillBody->AddSlot().AutoHeight().Padding(0, 2)[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                        .ColorAndOpacity(FCString::Strcmp(Field, TEXT("progressText")) == 0 ? Style.Ink : Style.Muted)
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
            SkillBody->AddSlot().AutoHeight()[SNew(SMenuDisclosure).InitiallyCollapsed(true)
                .HeaderContent()[SText(String(Skill, TEXT("evidenceHeading")) + FString::Printf(TEXT(" (%d)"), Items.Num()))]
                .BodyContent()[Evidence]];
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
                SNew(SBox).WidthOverride(48).HeightOverride(48)[SNew(SButton)
                .ButtonStyle(&FMenuStyle::Get().Tile).ContentPadding(FMargin(4))
                .ToolTip(MakeJadeToolTip(FText::FromString(Name))).AccessibleText(FText::FromString(Name))
                .OnClicked_Lambda([this, Name] { EquipmentName = FText::FromString(Name); return FReply::Handled(); })
                [MakeItemArt(Item ? Item : Port, bHasArt, Item ? 40 : 20, false, Fallback)]]];
        }
        Equipment->AddSlot().AutoHeight()[SNew(SOverlay)
            + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top)[MakePlayerFigure(Object(Player, TEXT("portrait")), bHasArt, 227)]
            + SOverlay::Slot()[Ports]];
        Equipment->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
            .AutoWrapText(true).Text_Lambda([this] { return EquipmentName; })];
        Appearance = Equipment;
        return Appearance.ToSharedRef();
    }

    void ResetCharacterLayout()
    {
        CharacterFields.Reset();
        LastCharacterAttributes.Reset();
        LastCharacterInjuries.Reset();
        LastCharacterScars.Reset();
        CharacterStatRows.Reset();
        CharacterTitle.Reset();
        CharacterRows->ClearChildren();
        CharacterLeading.Reset();
        CharacterStats.Reset();
        CharacterInjuries.Reset();
        CharacterSupplement.Reset();
    }

    void ResetCharacter()
    {
        ResetCharacterLayout();
        ResetAppearance();
    }

    void BuildCharacterLayout()
    {
        CharacterRows->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[SAssignNew(CharacterTitle, STextBlock)
            .Font(FMenuStyle::Get().Title(22)).ColorAndOpacity(FMenuStyle::Get().Ink).AutoWrapText(true)];
        auto Tabs = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(2, 2));
        CharacterRows->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[Tabs];
        for (const auto Section : {ECharacterSection::Condition, ECharacterSection::Attributes, ECharacterSection::Mind})
        {
            const TCHAR* Label = Section == ECharacterSection::Condition ? TEXT("Condition")
                : Section == ECharacterSection::Attributes ? TEXT("Attributes") : TEXT("Mind");
            const TCHAR* Icon = Section == ECharacterSection::Condition ? TEXT("ui-condition")
                : Section == ECharacterSection::Attributes ? TEXT("ui-attributes") : TEXT("ui-mind");
            Tabs->AddSlot()[
                SNew(SButton).ButtonStyle(Section == CharacterSection ? &FMenuStyle::Get().SelectedTile : &FMenuStyle::Get().Tile)
                .ContentPadding(FMargin(4, 3)).ToolTip(MakeJadeToolTip(FText::FromString(Label))).AccessibleText(FText::FromString(Label))
                .ForegroundColor(Section == CharacterSection ? FSlateColor(FMenuStyle::Get().Gold) : FSlateColor::UseStyle())
                .OnClicked_Lambda([this, Section]
                {
                    if (CharacterSection != Section && Session.IsValid())
                    {
                        CharacterSection = Section;
                        ResetCharacterLayout();
                        RenderCharacter(Session->GetView());
                    }
                    return FReply::Handled();
                })[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(14).HeightOverride(14)[
                        SNew(SImage).Image(FMenuStyle::Get().Icon(Icon, CharacterSection == Section))]]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(3,0)[
                        SNew(STextBlock).Font(FMenuStyle::Get().Body(10)).Text(FText::FromString(Label))]]];
        }
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterLeading, SVerticalBox)];
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterStats, SVerticalBox)];
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterInjuries, SVerticalBox)];
        CharacterRows->AddSlot().AutoHeight()[SAssignNew(CharacterSupplement, SVerticalBox)];
    }

    struct FCharacterStatRow
    {
        TSharedPtr<SHorizontalBox> Row;
        TSharedPtr<SImage> Icon;
        TSharedPtr<SWidget> IconBox, MeterBox;
        TSharedPtr<SProgressBar> Meter;
        TSharedPtr<STextBlock> Name, Value, Meaning;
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
                Stat.Name = SText(FString());
                Stat.Value = SText(FString());
                Stat.Value->SetJustification(ETextJustify::Right);
                CharacterStats->AddSlot().AutoHeight().Padding(0, 3)[SAssignNew(Stat.Row, SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)[
                        SAssignNew(Stat.IconBox, SBox).WidthOverride(18).HeightOverride(18)[SAssignNew(Stat.Icon, SImage)]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Stat.Name.ToSharedRef()]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(4, 0, 6, 0)[
                        SAssignNew(Stat.MeterBox, SBox).HeightOverride(6)[Stat.Meter.ToSharedRef()]]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                        SNew(SBox).MinDesiredWidth(38)[Stat.Value.ToSharedRef()]]];
                if (bAttributeDetails)
                {
                    Stat.Meaning = SText(FString());
                    CharacterStats->AddSlot().AutoHeight().Padding(0, 2)[Stat.Meaning.ToSharedRef()];
                }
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
            if (bNew || !SameWireText(Icon, String(Object(Prior, TEXT("presentation")), TEXT("icon"))))
            {
                const auto* Brush = FMenuStyle::Get().Icon(*Icon.Replace(TEXT("."), TEXT("-")));
                Stat.Icon->SetImage(Brush);
                Stat.IconBox->SetVisibility(Brush->DrawAs != ESlateBrushDrawType::NoDrawType
                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
            }
            if (Stat.Meaning && (bNew || !SameWireText(Meaning, String(Prior, TEXT("meaning")))))
            {
                Stat.Meaning->SetText(FText::FromString(Meaning));
                Stat.Meaning->SetVisibility(Meaning.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
            }
            double Value, Min, Max;
            const bool bMeter = !bAttributeDetails && String(Attribute, TEXT("display")) == TEXT("meter")
                && Number(Attribute, TEXT("value"), Value) && Number(Attribute, TEXT("min"), Min)
                && Number(Attribute, TEXT("max"), Max) && Max > Min;
            Stat.MeterBox->SetVisibility(bMeter ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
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

    void AddCharacterAction(const TSharedRef<SVerticalBox>& Panel, const FObject& Option, bool bOffered)
    {
        const auto Command = Object(Option, TEXT("command"));
        const FString Label = String(Option, TEXT("label"));
        if (Label.IsEmpty() || (bOffered && !Command)) return;
        const FString Reason = String(Option, TEXT("reason"));
        const FString Description = String(Option, TEXT("description"));
        Panel->AddSlot().AutoHeight().Padding(0, 2)[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                .Text(FText::FromString(Label))
                .ToolTip(MakeJadeToolTip(FText::FromString(Reason.IsEmpty() ? Description : Reason)))
                .IsEnabled_Lambda([this, bOffered] { return bOffered && SubmitCommand && CanSubmitCommand && CanSubmitCommand(); })
                .OnClicked_Lambda([this, Command, bOffered] {
                    if (bOffered && Command && SubmitCommand && CanSubmitCommand && CanSubmitCommand())
                        SubmitCommand(MakeShared<FJsonObject>(*Command));
                    return FReply::Handled();
                })];
        if (!bOffered && !Reason.IsEmpty()) Panel->AddSlot().AutoHeight().Padding(0, 2)[SText(Reason)];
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
        if (CharacterSection == ECharacterSection::Condition) UpdateCharacterInjuries(Player);

        TArray<TSharedPtr<FJsonValue>, TInlineAllocator<10>> Fields;
        if (CharacterSection == ECharacterSection::Mind) Fields.Add(Player->TryGetField(TEXT("traits")));
        else if (CharacterSection == ECharacterSection::Attributes)
            for (const TCHAR* Field : {TEXT("alive"), TEXT("departureNotice")}) Fields.Add(Player->TryGetField(Field));
        else
        {
            for (const TCHAR* Field : {TEXT("alive"), TEXT("statusEffects"), TEXT("action"), TEXT("activity"),
                    TEXT("hasWork"), TEXT("outings"), TEXT("actionAttempts")})
                Fields.Add(Player->TryGetField(Field));
            if (const auto Persistence = Object(View, TEXT("persistence")))
                Fields.Add(Persistence->TryGetField(TEXT("message")));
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
        for (const auto& Entry : Array(Player, TEXT("statusEffects")))
        {
            const auto Effect = Record(Entry);
            TextLine(String(Effect, TEXT("label")));
            TextLine(String(Effect, TEXT("explanation")));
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
        for (const auto& Entry : Array(Player, TEXT("outings")))
        {
            const auto Outing = Record(Entry);
            Contents->AddSlot().AutoHeight()[SText(String(Outing, TEXT("description")))];
            for (const auto& Value : Array(Outing, TEXT("choices")))
                AddCharacterAction(Contents, Record(Value), true);
        }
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
        CharacterSupplement->AddSlot().AutoHeight()[SNew(SMenuDisclosure).InitiallyCollapsed(!bShowAbilities)
            .OnAreaExpansionChanged_Lambda([this](bool bOpen) { bShowAbilities = bOpen; })
            .HeaderContent()[SText(TEXT("Actions and abilities"))].BodyContent()[Contents]];
        TextLine(String(Object(View, TEXT("persistence")), TEXT("message")));
    }

    bool FilteredEvents() const { return !RecordQuery.IsEmpty() || !EventCategory.IsEmpty(); }

    void ReloadFirst()
    {
        Invalidate();
        if (Key.Scope.IsEmpty()) return;
        if (ActiveRead) bRefresh = true;
        else Request(false);
    }

    void RefreshInventory()
    {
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
        bRefresh = false;
        ReadError = FText::GetEmpty();
        const uint64 Read = ++ReadSequence;
        ActiveRead = Read;
        Started = FPlatformTime::Seconds();
        const uint64 Candidate = ++Revision;
        if (Selected == EReading::Inventory)
        {
            ++RecipientRead;
            if (!Rows->NumSlots()) AddEmptyInventorySlots(MakeInventoryGrid(), 0);
        }
        auto Completion = [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Read, Candidate,
            JournalRevision = Key.Revision, bOlder](int32 Code, FObject Result)
        {
            if (auto Reader = Weak.Pin()) Reader->Finish(Read, Candidate, Code, Result, JournalRevision, bOlder);
        };

        bool bSent;
        if (Selected == EReading::Events)
        {
            FString Route = TEXT("/api/world-events");
            TArray<FString> Parameters;
            if (bNewer) Parameters.Add(TEXT("cursor=") + OpenLegendWire::UrlEncode(NewerEvents));
            else if (!bOlder && EventAt) Parameters.Add(TEXT("at=") + FString::SanitizeFloat(*EventAt));
            if (bOlder && !EventsCursor.IsEmpty()) Parameters.Add(TEXT("cursor=") + OpenLegendWire::UrlEncode(EventsCursor));
            if (!RecordQuery.IsEmpty()) Parameters.Add(TEXT("q=") + OpenLegendWire::UrlEncode(RecordQuery));
            if (!EventCategory.IsEmpty()) Parameters.Add(TEXT("category=") + OpenLegendWire::UrlEncode(EventCategory));
            if (Parameters.Num()) Route += TEXT("?") + FString::Join(Parameters, TEXT("&"));
            bSent = Owner->Read(Route, MoveTemp(Completion));
        }
        else if (Selected == EReading::Journal)
        {
            FString Route = TEXT("/api/history");
            if (bOlder && Older.IsSet() && Watermark.IsSet())
            {
                Route += FString::Printf(TEXT("?before=%llu&watermark=%llu"),
                    static_cast<unsigned long long>(Older.GetValue()),
                    static_cast<unsigned long long>(Watermark.GetValue()));
            }
            bSent = Owner->Read(Route, MoveTemp(Completion));
        }
        else if (Selected == EReading::Activity)
        {
            auto Body = MakeShared<FJsonObject>();
            Body->SetStringField(TEXT("actorId"), String(Object(Owner->GetView(), TEXT("player")), TEXT("id")));
            Body->SetNumberField(TEXT("after"), bOlder ? NextActivity.Get(-1) : -1);
            Body->SetNumberField(TEXT("methodAfter"), Method);
            bSent = Owner->Send(TEXT("/api/activity-history"), Body, MoveTemp(Completion));
        }
        else if (Selected == EReading::Memories || Selected == EReading::Commitments || Selected == EReading::ObjectHistory)
        {
            const bool bMemory = Selected == EReading::Memories;
            auto Body = MakeShared<FJsonObject>();
            if (bMemory)
            {
                Body->SetStringField(TEXT("actorId"), String(Object(Owner->GetView(), TEXT("player")), TEXT("id")));
                if (!RecordQuery.IsEmpty()) Body->SetStringField(TEXT("query"), RecordQuery);
                Body->SetBoolField(TEXT("thoughts"), bMemoryThoughts);
            }
            if (bOlder && !RecordCursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), RecordCursor);
            bSent = Owner->Send(bMemory ? TEXT("/api/memories") : Selected == EReading::ObjectHistory ? TEXT("/api/inventory/history") : TEXT("/api/commitments"), Body, MoveTemp(Completion));
        }
        else
        {
            auto Body = MakeShared<FJsonObject>();
            if (!InventoryContainer.IsEmpty()) Body->SetStringField(TEXT("containerId"), InventoryContainer);
            if (!InventoryQuery.IsEmpty()) Body->SetStringField(TEXT("query"), InventoryQuery);
            if (!InventoryFilter.IsEmpty()) Body->SetStringField(TEXT("filter"), InventoryFilter);
            if (!InventorySort.IsEmpty()) Body->SetStringField(TEXT("sort"), InventorySort);
            if (bOlder && !InventoryCursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), InventoryCursor);
            bSent = Owner->Send(TEXT("/api/inventory"), Body, MoveTemp(Completion));
        }
        if (!bSent)
        {
            ActiveRead = 0;
            ReadError = FText::FromString(TEXT("Could not open this page. Try refreshing."));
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
        if (Selected == EReading::Activity)
        {
            const auto History = Object(Page, TEXT("page"));
            if (Code != 200 || !Bool(Page, TEXT("ok")) || !History)
            {
                ReadError = FText::FromString(TEXT("Action history could not be opened. Refresh to try again."));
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
            : (Selected == EReading::Memories || Selected == EReading::ObjectHistory) ? TEXT("entries") : Selected == EReading::Commitments ? TEXT("past") : TEXT("items");
        if (Code != 200 || !Page || !Page->TryGetArrayField(ItemField, Items)
            || (Selected == EReading::Inventory && !Bool(Page, TEXT("ok"))))
        {
            // A failed page turn leaves the previous same-owner story or event page readable.
            // Inventory commands from a failed refresh stay disabled until a fresh page arrives.
            if (Selected == EReading::Inventory && (!InventoryContainer.IsEmpty() || (Code > 0 && Code < 500 && Code != 429)))
            {
                Invalidate();
                if (!InventoryContainer.IsEmpty()) AddInventoryHome();
            }
            const FString Message = String(Page, TEXT("message"));
            ReadError = FText::FromString(Message.IsEmpty()
                ? TEXT("Could not open this page. Try refreshing.") : Message);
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
        if (Selected == EReading::Memories || Selected == EReading::Commitments)
        {
            if (!bOlder) { Rows->ClearChildren(); Scroll->ScrollToStart(); }
            RecordCursor = String(Page, TEXT("next"));
            if (Selected == EReading::Memories)
            {
                for (const auto& Item : *Items)
                {
                    const auto Memory = Record(Item);
                    AddLine(GameTime(Memory, TEXT("time")));
                    AddLine(String(Memory, TEXT("text")));
                }
                Status = FText::FromString(Rows->NumSlots() ? FString() : RecordQuery.IsEmpty()
                    ? TEXT("No memories recorded.") : TEXT("No memories match this search."));
                if (Bool(Page, TEXT("scanLimited"))) AddLine(TEXT("More records may be available on older pages."));
            }
            else
            {
                const auto AddPromise = [this](const FObject& Promise)
                {
                    Rows->AddSlot().AutoHeight().Padding(0, 6, 0, 0)[Heading(String(Promise, TEXT("words")))];
                    AddLine(GameTime(Promise, TEXT("madeAt")));
                    const FString To = String(Promise, TEXT("recipient"));
                    if (!To.IsEmpty()) AddLine(TEXT("To ") + To);
                    AddLine(String(Promise, TEXT("terms")));
                    AddLine(String(Promise, TEXT("status")));
                    const FString Due = GameTime(Promise, TEXT("dueAt"));
                    if (!Due.IsEmpty()) AddLine(TEXT("Due ") + Due);
                    AddLine(String(Promise, TEXT("evidence")));
                    AddLine(GameTime(Promise, TEXT("keptAt")));
                };
                if (!bOlder)
                    for (const auto& Item : Array(Page, TEXT("open"))) AddPromise(Record(Item));
                for (const auto& Item : *Items) AddPromise(Record(Item));
                Status = FText::FromString(Rows->NumSlots() ? TEXT("") : TEXT("You have not made a promise yet."));
            }
            return;
        }
        if (Selected == EReading::Events)
        {
            Rows->ClearChildren();
            Scroll->ScrollToStart();
            bHistoricEvents = true;
            NewerEvents = String(Page, TEXT("newerCursor"));
            EventsCursor = String(Page, TEXT("nextCursor"));
            RenderEventRows(*Items, TEXT("No recorded events."));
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
        PresentedInventory = Page;
        InventoryPageId = Candidate;
        RenderInventory(Page, *Items, bOlder);
    }

    bool InventoryIsOpen() const
    {
        return bMounted && Selected == EReading::Inventory && !Key.Scope.IsEmpty();
    }

    bool CurrentInventoryPage(uint64 Page) const
    {
        return InventoryIsOpen() && !ActiveRead && Page == InventoryPageId && Revision == InventoryPageRevision;
    }

    bool AcceptsDrop(const TSharedPtr<FInventoryDrag>& Drag) const
    {
        return Drag && Drag->Current() && SameWireText(Drag->Scope, Key.Scope) && CurrentInventoryPage(InventoryPageId)
            && ContainerRevision && !DisplayedContainer.IsEmpty() && !SameWireText(Drag->Source, DisplayedContainer)
            && !SameWireText(String(Drag->Item, TEXT("id")), DisplayedContainer);
    }

    FReply OnDragOver(const FGeometry&, const FDragDropEvent& Event) override
    {
        return AcceptsDrop(Event.GetOperationAs<FInventoryDrag>()) ? FReply::Handled() : FReply::Unhandled();
    }

    FReply OnDrop(const FGeometry&, const FDragDropEvent& Event) override
    {
        const auto Drag = Event.GetOperationAs<FInventoryDrag>();
        if (!AcceptsDrop(Drag)) return FReply::Unhandled();
        const auto Item = Drag->Item;
        const auto Target = DisplayedContainer;
        const uint64 TargetRevision = *ContainerRevision;
        uint64 Available;
        if (!OpenLegendWire::ReadRevision(*Item, TEXT("availableQuantity"), Available) || !Available) return FReply::Handled();
        auto CanMove = [this, Drag, Page = InventoryPageId] {
            return CurrentInventoryPage(Page) && AcceptsDrop(Drag) && SubmitCommand && CanSubmitCommand && CanSubmitCommand();
        };
        const bool Whole = Bool(Item, TEXT("individual")) || Object(Item, TEXT("container")).IsValid();
        const auto Send = [this, Item, Target, TargetRevision, CanMove](int64 Number) {
            if (CanMove())
            {
                if (const auto Command = ArrangeItem(Item, Target, TargetRevision, Number, false)) SubmitCommand(Command);
                else Status = FText::FromString(TEXT("Open this item’s Move menu to check its current contents."));
            }
        };
        if (Whole || Available == 1) { Send(Available); return FReply::Handled(); }
        ClearDetail();
        bHasDetail = true;
        LayoutRecords();
        const auto Amount = SNew(SSpinBox<int64>).Style(&FMenuStyle::Get().NumberField).Font(FMenuStyle::Get().Body(12)).MinValue(1).MaxValue(static_cast<int64>(Available))
            .Value(1).Delta(1).MinFractionalDigits(0).MaxFractionalDigits(0);
        Detail->SetContent(SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[Heading(String(Item, TEXT("name")))]
            + SVerticalBox::Slot().AutoHeight()[SText(TEXT("Amount to move to ") + InventoryTitle)]
            + SVerticalBox::Slot().AutoHeight()[Amount]
            + SVerticalBox::Slot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Primary).TextStyle(&FMenuStyle::Get().Label)
                .Text(FText::FromString(TEXT("Move"))).IsEnabled_Lambda(CanMove)
                .OnClicked_Lambda([this, Amount, Send] { Send(Amount->GetValue()); ClearDetail(); return FReply::Handled(); })]
            + SVerticalBox::Slot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Cancel")))
                .OnClicked_Lambda([this] { ClearDetail(); return FReply::Handled(); })]);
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
        RefreshInventory();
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
                        Owner->CloseBag();
                        FSlateApplication::Get().SetKeyboardFocus(Owner->InventorySearch, EFocusCause::SetDirectly);
                    }
                    else ChangeInventory(FString());
                }
                return FReply::Handled();
            })];
    }

    TSharedRef<SWrapBox> MakeInventoryGrid()
    {
        const auto Grid = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
        Rows->AddSlot().AutoHeight()[Grid];
        return Grid;
    }

    void AddEmptyInventorySlots(const TSharedRef<SWrapBox>& Grid, int32 Filled) const
    {
        // Empty cells reserve visual space without item or drop identity.
        const int32 Cells = bShowCharacter ? 36 : InventoryContainer.IsEmpty() ? 56 : 18;
        for (int32 Cell = Filled; Cell < Cells; ++Cell)
            Grid->AddSlot()[SNew(SBox).WidthOverride(48).HeightOverride(48).Visibility(EVisibility::HitTestInvisible)[
                SNew(SBorder).BorderImage(&FMenuStyle::Get().EmptySlot)]];
    }

    static bool SameInventoryContent(const FObject& Page, const FObject& Displayed)
    {
        if (!Displayed) return false;
        // These fields own the rendered row and action payload. The next cursor
        // is refreshed separately and does not require new widgets.
        for (const TCHAR* Field : {TEXT("items"), TEXT("container"), TEXT("breadcrumbs"), TEXT("inspection")})
        {
            const auto After = Page->TryGetField(Field);
            const auto Before = Displayed->TryGetField(Field);
            if (After != Before && (!After || !Before || *After != *Before)) return false;
        }
        return true;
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
        const auto& InventoryBreadcrumbs = Array(Page, TEXT("breadcrumbs"));
        const FString Actor = InventoryBreadcrumbs.IsEmpty()
            ? FString() : String(Record(InventoryBreadcrumbs[0]), TEXT("id"));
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
                        if (CurrentInventoryPage(Generation)) ChangeInventory(Id);
                        return FReply::Handled();
                    })];
            }
            double Load, Capacity;
            if (Number(Source, TEXT("load"), Load) && Number(Source, TEXT("capacity"), Capacity))
                AddLine(FString::Printf(TEXT("Load %s / %s"), *FText::AsNumber(Load).ToString(), *FText::AsNumber(Capacity).ToString()));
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
            if (Bool(Item, TEXT("equipped"))) Name += TEXT(" (equipped)");
            const FString Id = String(Item, TEXT("id"));
            const auto ItemDetail = SNew(SBox);
            TSharedPtr<SInventoryTile> Tile;
            Grid->AddSlot()[
                SNew(SBox).WidthOverride(48).HeightOverride(48)[
                    SAssignNew(Tile, SInventoryTile).ButtonStyle(&FMenuStyle::Get().Tile).ContentPadding(FMargin(2))
                    .ToolTip(MakeJadeToolTip(FText::FromString(Name)))
                    .AccessibleText(FText::FromString(Name))
                    .IsEnabled_Lambda([this, Generation = InventoryPageId] { return CurrentInventoryPage(Generation); })
                    .OnClicked_Lambda([this, Item, Container, Actor, ItemDetail, Generation = InventoryPageId] {
                        if (CurrentInventoryPage(Generation))
                            SelectInventoryItem(Item, Container, Actor, TWeakPtr<SBox>(ItemDetail), Generation);
                        return FReply::Handled();
                    })[
                        SNew(SOverlay)
                        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[MakeItemArt(Item, Key.bItemArt, 40)]
                        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom)[
                            SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                                .Text(Quantity > 1 ? FText::AsNumber(Quantity) : FText::GetEmpty())]
                        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top)[
                            SNew(SBox).WidthOverride(12).HeightOverride(12)[SNew(SImage).Image(FMenuStyle::Get().Icon(
                                Bool(Item, TEXT("equipped")) ? TEXT("ui-check") : Object(Item, TEXT("container"))
                                ? TEXT("category-containers") : TEXT("")))]]]]];
            Tile->Begin = [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Item, Container, PageId = InventoryPageId]() -> TSharedPtr<FInventoryDrag>
            {
                const auto Self = Weak.Pin();
                const auto Current = [Weak, PageId] {
                    const auto Holder = Weak.Pin();
                    return Holder && Holder->CurrentInventoryPage(PageId) && Holder->CanSubmitCommand && Holder->CanSubmitCommand();
                };
                if (!Self || !Current() || !Self->Key.bCanUseInventory || NumberOr(Item, TEXT("availableQuantity"), 0) < 1) return nullptr;
                return FInventoryDrag::Start(Item, Container, Self->Key.Scope, Current);
            };
            InventoryTiles.Emplace(Id, TWeakPtr<SInventoryTile>(Tile));
            if (!Id.IsEmpty() && SameWireText(Id, SelectedItem))
            {
                SelectInventoryItem(Item, Container, Actor, TWeakPtr<SBox>(ItemDetail), InventoryPageId);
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
            if (!ReplacementFocus || !Slate.SetKeyboardFocus(ReplacementFocus)) Slate.SetKeyboardFocus(InventorySearch);
        }
    }

    void SelectInventoryItem(const FObject& Item, const FString& Container, const FString& Actor,
        const TWeakPtr<SBox>& Spot, uint64 Page)
    {
        const auto SelectedSpot = Spot.Pin();
        if (!SelectedSpot) return;
        if (const auto Previous = OpenInventoryDetail.Pin())
        {
            if (Previous == SelectedSpot) { ClearDetail(); return; }
            Previous->SetContent(SNullWidget::NullWidget);
        }
        bHasDetail = true;
        LayoutRecords();
        InspectedInventoryItem = String(Item, TEXT("id"));
        OpenInventoryDetail = SelectedSpot;
        Detail->SetContent(SelectedSpot.ToSharedRef());
        const auto Details = SNew(SVerticalBox);
        Details->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 6)[
            MakeItemArt(Item, Key.bItemArt, 96, true)];
        Details->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[Heading(String(Item, TEXT("name")))];
        const FString Description = String(Item, TEXT("description"));
        if (!Description.IsEmpty())
            Details->AddSlot().AutoHeight()[SText(Description)];

        const FString Owner = String(Object(Item, TEXT("declaredOwner")), TEXT("name"));
        if (!Owner.IsEmpty()) Details->AddSlot().AutoHeight()[SText(TEXT("Owner: ") + Owner)];
        const FString Condition = String(Object(Item, TEXT("materialCondition")), TEXT("label"));
        if (!Condition.IsEmpty()) Details->AddSlot().AutoHeight()[SText(Condition)];
        for (const auto& Value : Array(Item, TEXT("characteristics")))
        {
            const auto Fact = Record(Value);
            if (Fact) Details->AddSlot().AutoHeight()[SText(String(Fact, TEXT("label")) + TEXT(": ")
                + DisplayValue(Fact) + TEXT(" ") + String(Fact, TEXT("unit")))];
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
                    if (CurrentInventoryPage(Page)) OpenStorage(Id);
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
        AddCarriedMove(Details, Item, Container, Actor, Spot, Page);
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
        if (!OpenTrade || !ContainerRevision || !OpenLegendWire::ReadRevision(*Item, TEXT("availableQuantity"), Quantity)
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
        const auto Search = SNew(SEditableTextBox).Style(&FMenuStyle::Get().Field)
            .HintText(FText::FromString(TEXT("Find a recipient")));
        const auto Amount = SNew(SSpinBox<int64>).Style(&FMenuStyle::Get().NumberField).Font(FMenuStyle::Get().Body(12)).MinValue(1).MaxValue(static_cast<int64>(Quantity))
            .Value(1).Delta(1).MinFractionalDigits(0).MaxFractionalDigits(0);
        const auto Read = [this, Source, Search, Amount, Generation, Output] {
            if (!CurrentInventoryPage(Generation)) return FReply::Handled();
            auto Selection = MakeShared<FJsonObject>(*Source);
            Selection->SetNumberField(TEXT("quantity"), Amount->GetValue());
            ReadRecipients(Selection, Search->GetText().ToString().TrimStartAndEnd(), {}, Generation, Output);
            return FReply::Handled();
        };
        Details->AddSlot().AutoHeight()[SNew(SMenuDisclosure).InitiallyCollapsed(true)
            .HeaderContent()[SText(TEXT("Offer to someone"))]
            .BodyContent()[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[Search]
                + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 2, 5, 2)[SText(TEXT("Quantity"))]
                    + SHorizontalBox::Slot().AutoWidth()[Amount]
                    + SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                        .Text(FText::FromString(TEXT("Find recipients"))).OnClicked_Lambda(Read)]]
                + SVerticalBox::Slot().AutoHeight()[Output]]];
    }

    void ReadRecipients(TSharedPtr<FJsonObject> Source, const FString& Query, const FString& Cursor, uint64 Generation,
        const TSharedRef<SVerticalBox>& Output)
    {
        if (!CurrentInventoryPage(Generation) || !Session.IsValid()) return;
        auto Body = MakeShared<FJsonObject>();
        Body->SetObjectField(TEXT("source"), Source);
        if (!Query.IsEmpty()) Body->SetStringField(TEXT("query"), Query);
        if (!Cursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), Cursor);
        Output->ClearChildren();
        const uint64 RequestId = ++RecipientRead;
        const bool Sent = Session->Send(TEXT("/api/inventory/destinations"), Body,
            [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Target = TWeakPtr<SVerticalBox>(Output),
             Source, Query, RequestId, Generation](int32 Code, FObject Result)
            {
                const auto Self = Weak.Pin();
                const auto List = Target.Pin();
                if (!Self || !List || !Self->CurrentInventoryPage(Generation) || Self->RecipientRead != RequestId) return;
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
                    const bool bOffered = String(Person, TEXT("fit")) != TEXT("blocked");
                    List->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                        .Text(FText::FromString(TEXT("Trade with ") + String(Person, TEXT("name"))))
                        .ToolTip(MakeJadeToolTip(FText::FromString(String(Person, TEXT("reason")))))
                        .IsEnabled_Lambda([Weak, Generation, bOffered] {
                            if (const auto Reader = Weak.Pin()) return bOffered && Reader->CurrentInventoryPage(Generation)
                                && Reader->CanSubmitCommand && Reader->CanSubmitCommand();
                            return false;
                        })
                        .OnClicked_Lambda([Weak, Id, Generation] {
                            if (const auto Reader = Weak.Pin(); Reader && Reader->OpenTrade && Reader->CurrentInventoryPage(Generation))
                                Reader->OpenTrade(Id);
                            return FReply::Handled();
                        })];
                }
                const FString Next = String(Result, TEXT("next"));
                if (!Next.IsEmpty()) List->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(TEXT("More recipients")))
                    .OnClicked_Lambda([Weak, Target, Source, Query, Next, Generation] {
                        const auto Reader = Weak.Pin();
                        const auto Rows = Target.Pin();
                        if (Reader && Rows) Reader->ReadRecipients(Source, Query, Next, Generation, Rows.ToSharedRef());
                        return FReply::Handled();
                    })];
            });
        if (!Sent) Output->AddSlot().AutoHeight()[SText(TEXT("Recipients could not be found."))];
    }

    void AddCarriedMove(const TSharedRef<SVerticalBox>& Details, const FObject& Item,
        const FString& Container, const FString& Actor, TWeakPtr<SBox> Spot, uint64 Page)
    {
        FCarriedMove Move;
        Move.Actor = Actor;
        Move.Source = Container;
        Move.Item = String(Item, TEXT("id"));
        const auto Group = Object(Item, TEXT("group"));
        Move.Record = Item;
        Move.bBag = Object(Item, TEXT("container")).IsValid();
        if (Move.Item.IsEmpty() || Container.IsEmpty() || Actor.IsEmpty() || (Group && String(Group, TEXT("token")).IsEmpty())
            || !OpenLegendWire::ReadRevision(*Item, TEXT("availableQuantity"), Move.Available)
            || Move.Available == 0)
            return;
        const auto Panel = SNew(SBox);
        const auto Open = MakeShared<bool>(false);
        const auto Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this));
        const auto CanMove = [Weak, Spot, Page] {
            const auto Owner = Weak.Pin();
            const auto Detail = Spot.Pin();
            return Owner && Detail && Owner->OpenInventoryDetail.Pin() == Detail
                && Owner->CurrentInventoryPage(Page) && Owner->Key.bCanUseInventory
                && Owner->SubmitCommand && Owner->CanSubmitCommand && Owner->CanSubmitCommand();
        };
        Details->AddSlot().AutoHeight()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([Open] {
                return FText::FromString(*Open ? TEXT("Close destinations") : TEXT("Move…"));
            })
            .IsEnabled_Lambda([Open, CanMove] { return *Open || CanMove(); })
            .OnClicked_Lambda([Weak, Move, CanMove, Open, Place = TWeakPtr<SBox>(Panel)] {
                const auto Owner = Weak.Pin();
                const auto Widget = Place.Pin();
                auto* Session = Owner ? Owner->Session.Get() : nullptr;
                if (!Widget || !Session) return FReply::Handled();
                if (*Open)
                {
                    *Open = false;
                    Widget->SetContent(SNullWidget::NullWidget);
                }
                else if (CanMove())
                {
                    *Open = true;
                    const auto Picker = SNew(SOpenLegendCarriedMove).Session(Session).Move(Move).CanSubmit(CanMove)
                        .Submit(Owner->SubmitCommand);
                    Widget->SetContent(Picker);
                    Picker->Start();
                }
                return FReply::Handled();
            })];
        Details->AddSlot().AutoHeight()[Panel];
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
        TSharedPtr<SSpinBox<int64>> Amount;
        if (Maximum > 1)
            SAssignNew(Amount, SSpinBox<int64>).Style(&FMenuStyle::Get().NumberField).Font(FMenuStyle::Get().Body(12)).Value(1).MinValue(1).MaxValue(static_cast<int64>(Maximum))
                .Delta(1).MinFractionalDigits(0).MaxFractionalDigits(0);
        const auto CanApply = [this, Page, bOffered, bHasAmount, Maximum] {
            return bOffered && (!bHasAmount || Maximum > 0) && CurrentInventoryPage(Page)
                && SubmitCommand && CanSubmitCommand && CanSubmitCommand();
        };
        const auto Row = SNew(SHorizontalBox);
        if (Amount)
        {
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)[
                SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Amount")))];
            Row->AddSlot().FillWidth(1).Padding(0, 0, 4, 0)[Amount.ToSharedRef()];
        }
        Row->AddSlot().AutoWidth()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Label)).IsEnabled_Lambda(CanApply)
            .OnClicked_Lambda([this, Command, Amount, CanApply, bHasAmount] {
                if (CanApply())
                {
                    auto Chosen = MakeShared<FJsonObject>(*Command);
                    if (bHasAmount) Chosen->SetNumberField(TEXT("quantity"), Amount ? Amount->GetValue() : 1);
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
    TSharedPtr<SVerticalBox> CharacterRows, CharacterLeading, CharacterStats, CharacterInjuries, CharacterSupplement;
    TArray<FCharacterStatRow> CharacterStatRows;
    TWeakPtr<FJsonValue> LastCharacterAttributes, LastCharacterInjuries, LastCharacterScars;
    TArray<TSharedPtr<FJsonValue>, TInlineAllocator<10>> CharacterFields;
    bool bHasDetail = false, bJournal = false, bShowCharacter = false, bUseCharacterSheet = false;
    bool bMounted = false;
    FString RecordQuery, EventCategory, RecordCursor, InventoryFilter, InventorySort;
    bool bMemoryThoughts = false;
    FString CurrentRecord;
    FDelegateHandle ViewChanged;
    TSharedPtr<SVerticalBox> Rows;
    TSharedPtr<SMenuReadRegion> ReadRegion;
    bool bHasPresentedRows = false;
    TSharedPtr<SEditableTextBox> RecordSearch;
    TSharedPtr<SScrollBox> Scroll;
    TSharedPtr<SSpinBox<int32>> EventDay;
    TSharedPtr<SEditableTextBox> EventClock;
    TOptional<double> EventAt;
    FString NewerEvents;
    TSharedPtr<SBox> FigurePanel;
    TSharedPtr<SWidget> Appearance;
    TWeakPtr<FJsonValue> LastPortrait, LastPorts, LastRelease;
    TWeakPtr<FJsonValue> LastEvents, LastStory, LastPractice;
    FObject Sources[2];
    FObject PresentedInventory;
    FString InspectedInventoryItem;
    TArray<TPair<FString, TWeakPtr<SInventoryTile>>> InventoryTiles;
    bool bShowAbilities = false;
    TOptional<int64> NextActivity;
    TOptional<uint64> ContainerRevision;
    uint64 EvidenceRead = 0, RecipientRead = 0;
    bool bRequestedEvents = false, bRenderedSkills = false;
    TSharedPtr<SWidget> Notes, Places;
    TSharedPtr<SOpenLegendReading> Bag;
    TSharedPtr<SBox> BagHost;
    TSharedPtr<SResponsiveGridPanel> Columns, RecordColumns;
    TSharedPtr<SWidget> ListPane, DetailPane;
    TSharedPtr<SWidget> CharacterSheet, JournalNav, Reader;
    TWeakPtr<SOpenLegendReading> BagOwner;
    FString InventoryTitle, DisplayedContainer;
    EReading LastJournal = EReading::Events;
    EReading Selected = EReading::Closed;
    FReadKey Key;
    FText Status, ReadError, CurrentStory, EquipmentName;
    FString InventoryCursor, InventoryContainer, InventoryQuery, EventsCursor, LoadedJournalRevision;
    bool bHistoricEvents = false;
    bool bJournalLoaded = false;
    TOptional<uint64> Older, Watermark;
    uint64 Revision = 0;
    uint64 InventoryPageId = 0, InventoryPageRevision = 0;
    uint64 ReadSequence = 0;
    uint64 ActiveRead = 0;
    double Started = 0.0;
    bool bRefresh = false;
};

// A workspace stays mounted while its reading surface is hidden. Records and
// belongings have different query lifetimes and must never evict each other.
class SOpenLegendReadingWorkspace final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendReadingWorkspace) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&, UOpenLegendSession& Session, TFunction<bool()> CanSubmit,
        TFunction<void(TSharedPtr<FJsonObject>)> Submit, TSharedRef<SWidget> Notes, TSharedRef<SWidget> Places)
    {
        ChildSlot[SNew(SOverlay)
            + SOverlay::Slot()[SAssignNew(Belongings, SOpenLegendReading).Session(&Session)
                .CanSubmitCommand(CanSubmit).SubmitCommand(Submit)]
            + SOverlay::Slot()[SAssignNew(Records, SOpenLegendReading).Session(&Session).Notes(Notes).Places(Places)
                .CanSubmitCommand(CanSubmit).SubmitCommand(Submit)]];
    }

    bool SetPage(EOpenLegendMenuPage Page)
    {
        TSharedPtr<SOpenLegendReading> Next;
        switch (Page)
        {
        case EOpenLegendMenuPage::Character:
        case EOpenLegendMenuPage::Inventory: Next = Belongings; break;
        case EOpenLegendMenuPage::Skills:
        case EOpenLegendMenuPage::Journal:
        case EOpenLegendMenuPage::Events:
        case EOpenLegendMenuPage::Notes:
        case EOpenLegendMenuPage::Map: Next = Records; break;
        default: break;
        }
        if (Next == Active) return !Next || Next->SetPage(Page);
        if (Active && !Active->Suspend()) return false;
        if (Next && !Next->SetPage(Page))
        {
            if (Active) Active->Resume();
            return false;
        }
        Active = MoveTemp(Next);
        return true;
    }

    TSharedPtr<SOpenLegendReading> Belongings;

private:
    TSharedPtr<SOpenLegendReading> Records, Active;
};
}

TSharedRef<SWidget> MakeOpenLegendReading(UOpenLegendSession& Session, TFunction<bool()> CanSubmitCommand,
    TFunction<void(TSharedPtr<FJsonObject>)> SubmitCommand, TSharedRef<SWidget> Notes, TSharedRef<SWidget> Places)
{
    return SNew(SOpenLegendReadingWorkspace, Session, MoveTemp(CanSubmitCommand), MoveTemp(SubmitCommand), Notes, Places);
}

bool SetOpenLegendReadingPage(SWidget& Widget, EOpenLegendMenuPage Page)
{
    return static_cast<SOpenLegendReadingWorkspace&>(Widget).SetPage(Page);
}

bool OpenOpenLegendStorage(SWidget& Widget, const FString& Contact)
{
    return static_cast<SOpenLegendReadingWorkspace&>(Widget).Belongings->OpenStorage(Contact);
}

void SetOpenLegendReaderTrade(SWidget& Widget, TFunction<void(const FString&)> OpenTrade)
{
    static_cast<SOpenLegendReadingWorkspace&>(Widget).Belongings->OpenTrade = MoveTemp(OpenTrade);
}
