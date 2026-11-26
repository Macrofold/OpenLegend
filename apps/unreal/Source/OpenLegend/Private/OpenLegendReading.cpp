#include "OpenLegendReading.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendMenuPage.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendArt.h"

#include "Net/OpenLegendSession.h"
#include "Net/OpenLegendWire.h"
#include "OpenLegendJson.h"
#include "Containers/StaticArray.h"
#include "HAL/PlatformTime.h"
#include "Widgets/Images/SThrobber.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSpinBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

using EReading = EOpenLegendMenuPage;

struct FReadKey
{
    FString Scope;
    FString Timeline;
    FString Epoch;
    FString Revision;
    FString Disclosure;
    TStaticArray<double, 3> Details{-1.0, -1.0, -1.0};
    bool bCanUseInventory = false;
    bool bItemArt = false;
    bool bPaused = false;

    bool SameOwner(const FReadKey& Other) const
    {
        return Scope.Equals(Other.Scope, ESearchCase::CaseSensitive)
            && Timeline.Equals(Other.Timeline, ESearchCase::CaseSensitive);
    }

    bool operator==(const FReadKey& Other) const
    {
        return SameOwner(Other) && Epoch.Equals(Other.Epoch, ESearchCase::CaseSensitive)
            && Revision.Equals(Other.Revision, ESearchCase::CaseSensitive)
            && Disclosure.Equals(Other.Disclosure, ESearchCase::CaseSensitive) && Details == Other.Details
            && bCanUseInventory == Other.bCanUseInventory && bItemArt == Other.bItemArt && bPaused == Other.bPaused;
    }
};

struct FCarriedMove
{
    FString Item, Source, Actor, Group;
    uint64 Revision = 0, Placement = 0, Available = 0;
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
                SNew(STextBlock).Text_Lambda([this] { return Status; }).AutoWrapText(true)]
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
            Rows->AddSlot().AutoHeight()[SNew(STextBlock).Text(FText::FromString(TEXT("Amount to move")))];
            Rows->AddSlot().AutoHeight()[
                SAssignNew(Amount, SSpinBox<int64>).Value(1).MinValue(1)
                .MaxValue(static_cast<int64>(Move.Available)).Delta(1)
                .MinFractionalDigits(0).MaxFractionalDigits(0)];
        }
        Button(TEXT("Move here"), [this, Container, Revision, Amount] {
            const int64 Quantity = Amount ? Amount->GetValue() : 1;
            if (Quantity < 1 || static_cast<uint64>(Quantity) > Move.Available) return;
            auto Command = MakeShared<FJsonObject>();
            Command->SetStringField(TEXT("type"), TEXT("transfer-item"));
            Command->SetStringField(TEXT("itemId"), Move.Item);
            Command->SetStringField(TEXT("targetId"), Container);
            Command->SetNumberField(TEXT("quantity"), Quantity);
            Command->SetNumberField(TEXT("expectedRevision"), Move.Revision);
            Command->SetNumberField(TEXT("placementRevision"), Move.Placement);
            Command->SetNumberField(TEXT("targetRevision"), Revision);
            if (ContentsRevision) Command->SetNumberField(TEXT("expectedContentsRevision"), *ContentsRevision);
            if (!Move.Group.IsEmpty()) Command->SetStringField(TEXT("inventoryGroup"), Move.Group);
            // The existing command owner retains this operation for receipt recovery.
            bSubmitted = true;
            Submit(MoveTemp(Command));
        });
    }

    bool Ready() const { return !bLoading && !bSubmitted && CanSubmit(); }

    void Button(const FString& Label, TFunction<void()> Action)
    {
        Rows->AddSlot().AutoHeight()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(FText::FromString(Label))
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
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(TFunction<bool()>, CanSubmitCommand)
        SLATE_ARGUMENT(TFunction<void(TSharedPtr<FJsonObject>)>, SubmitCommand)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        CanSubmitCommand = Args._CanSubmitCommand;
        SubmitCommand = Args._SubmitCommand;
        ChildSlot[
                SNew(SVerticalBox).Visibility_Lambda([this] { return ActiveVisibility(); })
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[
                    SNew(SHorizontalBox).Visibility_Lambda([this] { return bJournal ? EVisibility::Visible : EVisibility::Collapsed; })
                    + SHorizontalBox::Slot().AutoWidth()[JournalTab(TEXT("Events"), TEXT("ui-events"), EReading::Events)]
                    + SHorizontalBox::Slot().AutoWidth().Padding(6, 0)[JournalTab(TEXT("Story"), TEXT("ui-story"), EReading::Journal)]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).Text_Lambda([this] { return ReadError.IsEmpty() ? Status : ReadError; }).AutoWrapText(true)]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).Text_Lambda([this] { return CurrentStory; }).AutoWrapText(true)
                    .Visibility_Lambda([this] {
                        return Selected == EReading::Journal && !CurrentStory.IsEmpty()
                            ? EVisibility::Visible : EVisibility::Collapsed;
                    })]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SVerticalBox).Visibility_Lambda([this] {
                        return Selected == EReading::Inventory && !Key.Scope.IsEmpty()
                            ? EVisibility::Visible : EVisibility::Collapsed;
                    })
                    + SVerticalBox::Slot().AutoHeight()[SAssignNew(InventoryPath, SHorizontalBox)]
                    + SVerticalBox::Slot().AutoHeight()[
                        SAssignNew(InventorySearch, SEditableTextBox).Style(&FMenuStyle::Get().Field)
                        .HintText(FText::FromString(TEXT("Search inventory")))
                        .OnTextCommitted(this, &SOpenLegendReading::SearchInventory)]]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 6)[
                    SNew(SBox).Visibility_Lambda([this] {
                        return Selected == EReading::Character ? EVisibility::Visible : EVisibility::Collapsed;
                    })[MakeOpenLegendCharacterFrame(*Args._Session, SAssignNew(CharacterRows, SVerticalBox))]]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 4)[
                    SNew(SHorizontalBox).Visibility_Lambda([this] {
                        return Selected == EReading::Character ? EVisibility::Collapsed : EVisibility::Visible;
                    })
                    + SHorizontalBox::Slot().FillWidth(1)[
                        SNew(SBox).MaxDesiredHeight(390)[
                            SAssignNew(Scroll, SScrollBox) + SScrollBox::Slot()[SAssignNew(Rows, SVerticalBox)]]]
                    + SHorizontalBox::Slot().FillWidth(1).Padding(12, 0, 0, 0)[
                        SNew(SBox).MaxDesiredHeight(390)
                        .Visibility_Lambda([this] {
                            return bHasDetail ? EVisibility::Visible : EVisibility::Collapsed;
                        })[SNew(SScrollBox) + SScrollBox::Slot()[SAssignNew(Detail, SBox)]]]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SHorizontalBox).Visibility_Lambda([this] {
                        return IsPaged() ? EVisibility::Visible : EVisibility::Collapsed;
                    })
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text_Lambda([this] {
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
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
                        .Text_Lambda([this] {
                            return FText::FromString(Selected == EReading::Inventory ? TEXT("Next") : TEXT("Older"));
                        })
                        .IsEnabled_Lambda([this] {
                            return !ActiveRead && !Key.Scope.IsEmpty() && (Selected == EReading::Events
                                ? !bHistoricEvents || !EventsCursor.IsEmpty() : Older.IsSet() || !InventoryCursor.IsEmpty());
                        })
                        .OnClicked(this, &SOpenLegendReading::Navigate, true)]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6, 0)[
                        SNew(SThrobber).Visibility_Lambda([this] {
                            return ActiveRead && FPlatformTime::Seconds() - Started >= 0.5
                                ? EVisibility::HitTestInvisible : EVisibility::Hidden;
                        })]]
        ];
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
    bool LoadsOnOpen() const { return Selected == EReading::Journal || Selected == EReading::Inventory; }

    EVisibility ActiveVisibility() const
    {
        return Selected == EReading::Closed ? EVisibility::Collapsed : EVisibility::Visible;
    }

public:
    void SetPage(EReading Page)
    {
        const bool bJournalChanged = bJournal != (Page == EReading::Journal);
        bJournal = Page == EReading::Journal;
        if (bJournalChanged && Selected == EReading::Events && (bJournal || Page == EReading::Events))
        {
            Invalidate();
            ViewChangedNow();
        }
        if (bJournal)
        {
            if (bJournalChanged) Select(EReading::Events);
            return;
        }
        Select(Page == EReading::Events || Page == EReading::Character || Page == EReading::Inventory
            ? Page : EReading::Closed);
    }

private:
    TSharedRef<SWidget> JournalTab(const TCHAR* Name, const TCHAR* Icon, EReading Mode)
    {
        return SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
            .ForegroundColor_Lambda([this, Mode] { return Selected == Mode
                ? FSlateColor(FMenuStyle::Get().Gold) : FSlateColor::UseStyle(); })
            .OnClicked(this, &SOpenLegendReading::Select, Mode)[
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                    SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image(FMenuStyle::Get().Icon(Icon))]]
                + SHorizontalBox::Slot().AutoWidth().Padding(5, 0)[SText(Name)]];
    }

    FReply Select(EReading Mode)
    {
        if (Mode == Selected) return FReply::Handled();
        Selected = Mode;
        Invalidate();
        bRefresh = LoadsOnOpen();
        ViewChangedNow();
        return FReply::Handled();
    }

    FReply Navigate(bool bOlder)
    {
        if (!ActiveRead && IsPaged() && !Key.Scope.IsEmpty())
        {
            if (Selected == EReading::Events && !bOlder)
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
        OpenInventoryDetail.Reset();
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
        InventoryCursor.Reset();
        Older.Reset();
        Watermark.Reset();
        LastEvents.Reset();
        LastStory.Reset();
        EventsCursor.Reset();
        LoadedJournalRevision.Reset();
        bHistoricEvents = false;
        bJournalLoaded = false;
        CurrentStory = FText::GetEmpty();
        CurrentRecord.Reset();
        CharacterFields.Reset();
        CharacterRows->ClearChildren();
        ClearDetail();
        bRefresh = false;
        Status = ReadError = FText::GetEmpty();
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
        FReadKey Next;
        Next.Scope = String(Object(View, TEXT("access")), TEXT("scope"));
        Next.Timeline = String(View, TEXT("saveTimeline"));
        if (Selected == EReading::Journal || Selected == EReading::Events)
        {
            Next.Epoch = String(View, TEXT("historyEpoch"));
            if (Selected == EReading::Journal) Next.Revision = String(View, TEXT("historyRevision"));
        }
        else if (Selected == EReading::Inventory)
        {
            const auto Player = Object(View, TEXT("player"));
            const auto Hints = Object(Player, TEXT("inventoryReadRevision"));
            Next.Disclosure = String(Hints, TEXT("disclosure"));
            const auto& Details = Array(Hints, TEXT("details"));
            if (Details.Num() == Next.Details.Num())
                for (int32 Index = 0; Index < Details.Num(); ++Index)
                {
                    if (const auto& Value = Details[Index]) Value->TryGetNumber(Next.Details[Index]);
                }
            Next.bCanUseInventory = Bool(Player, TEXT("canUseInventory"));
            Next.bItemArt = IsInstalledArtRelease(Object(View, TEXT("presentationRelease")));
            Next.bPaused = Bool(Object(View, TEXT("clock")), TEXT("paused"));
        }
        if (!(Next == Key))
        {
            if (!Next.SameOwner(Key))
            {
                ActiveRead = 0;
                InventoryContainer.Reset();
                ResetInventorySearch();
            }
            const bool bJournalAppend = Selected == EReading::Journal && Next.SameOwner(Key)
                && Next.Epoch.Equals(Key.Epoch, ESearchCase::CaseSensitive);
            Key = MoveTemp(Next);
            // An ordinary append must not move the reader or start another database read.
            // A changed history epoch withdraws every retained private page immediately.
            if (!bJournalAppend)
            {
                Invalidate();
                bRefresh = LoadsOnOpen();
            }
        }
        if (Selected == EReading::Closed) return;
        if (Key.Scope.IsEmpty())
        {
            Status = FText::FromString(TEXT("Return to play to see your records."));
            return;
        }
        if (Selected == EReading::Events)
        {
            if (!bHistoricEvents && !ActiveRead) RenderEvents(View);
        }
        else if (Selected == EReading::Character) RenderCharacter(View);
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
    }

    void RenderEventRows(const TArray<TSharedPtr<FJsonValue>>& Items, const TCHAR* Empty)
    {
        if (bJournal) { RenderRecords(Items, true, Empty); return; }
        bool bAny = false;
        for (const auto& Value : Items)
        {
            const auto Event = Record(Value);
            if (!VisibleEvent(Event)) continue;
            const FString Message = RecordText(Event, true);
            if (Message.IsEmpty()) continue;
            AddLine(Message);
            bAny = true;
        }
        Status = bAny ? FText::GetEmpty() : FText::FromString(Empty);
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
            Rows->AddSlot().AutoHeight().Padding(0, 2)[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).ContentPadding(FMargin(6))
                .ToolTipText(FText::FromString(Message))
                .OnClicked_Lambda([this, RecordValue, bEvents] { ShowRecord(RecordValue, bEvents); return FReply::Handled(); })[
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)[
                        SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image(FMenuStyle::Get().Icon(*Icon))]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                        SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                        .ColorAndOpacity_Lambda([this, Id] { return !Id.IsEmpty() && SameWireText(Id, CurrentRecord)
                            ? FSlateColor(FMenuStyle::Get().Gold) : FSlateColor::UseForeground(); })
                        .OverflowPolicy(ETextOverflowPolicy::Ellipsis).Text(FText::FromString(Message))]]];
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

    void ShowRecord(const FObject& Entry, bool bEvent)
    {
        CurrentRecord = String(Entry, TEXT("id"));
        const auto Body = SNew(SVerticalBox);
        Body->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[Heading(bEvent ? TEXT("Event") : TEXT("Story entry"))];
        Body->AddSlot().AutoHeight()[SText(RecordText(Entry, bEvent))];
        if (!bEvent && String(Entry, TEXT("status")) == TEXT("pending"))
            Body->AddSlot().AutoHeight().Padding(0, 6)[SText(TEXT("Prose is being prepared. The recorded facts are shown here."))];
        if (!bEvent && String(Entry, TEXT("sourceStatus")) == TEXT("unavailable"))
            Body->AddSlot().AutoHeight().Padding(0, 6)[SText(TEXT("The original source is no longer available."))];
        bHasDetail = true;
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

    void RenderCharacter(const FObject& View)
    {
        const auto Player = Object(View, TEXT("player"));
        if (!Player) return;
        TArray<TSharedPtr<FJsonValue>, TInlineAllocator<9>> Fields;
        for (const TCHAR* Field : {TEXT("name"), TEXT("alive"), TEXT("departureNotice"), TEXT("attributes"),
                TEXT("statusEffects"), TEXT("action"), TEXT("activity"), TEXT("hasWork")})
            Fields.Add(Player->TryGetField(Field));
        if (const auto Persistence = Object(View, TEXT("persistence")))
            Fields.Add(Persistence->TryGetField(TEXT("message")));
        if (Fields == CharacterFields) return;
        CharacterFields = MoveTemp(Fields);
        CharacterRows->ClearChildren();
        CharacterRows->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[Heading(String(Player, TEXT("name")))];
        auto Tabs = SNew(SHorizontalBox);
        CharacterRows->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[Tabs];
        for (const bool Attributes : {false, true})
        {
            Tabs->AddSlot().AutoWidth().Padding(0, 0, 5, 0)[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
                .ForegroundColor(Attributes == bAttributeDetails ? FSlateColor(FMenuStyle::Get().Gold) : FSlateColor::UseStyle())
                .Text(FText::FromString(Attributes ? TEXT("Attributes") : TEXT("Condition")))
                .OnClicked_Lambda([this, Attributes]
                {
                    if (bAttributeDetails != Attributes && Session.IsValid())
                    {
                        bAttributeDetails = Attributes;
                        CharacterFields.Reset();
                        RenderCharacter(Session->GetView());
                    }
                    return FReply::Handled();
                })];
        }
        auto TextLine = [this](const FString& Text) {
            if (!Text.IsEmpty()) CharacterRows->AddSlot().AutoHeight().Padding(0, 2)[SText(Text)];
        };
        bool bAlive;
        if (Player->TryGetBoolField(TEXT("alive"), bAlive) && !bAlive) TextLine(TEXT("Cannot act"));
        TextLine(String(Player, TEXT("departureNotice")));
        for (const auto& Entry : Array(Player, TEXT("attributes")))
        {
            const auto Attribute = Record(Entry);
            const FString Label = String(Attribute, TEXT("name"));
            if (Label.IsEmpty()) continue;
            FString Value = DisplayValue(Attribute);
            const FString Unit = String(Attribute, TEXT("unit"));
            if (!Value.IsEmpty() && !Unit.IsEmpty()) Value += TEXT(" ") + Unit;
            if (Value.IsEmpty() && String(Attribute, TEXT("status")) == TEXT("unknown")) Value = TEXT("Unknown");
            auto Row = SNew(SHorizontalBox);
            const auto Visual = Object(Attribute, TEXT("presentation"));
            const FString Icon = String(Visual, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
            if (const auto* Brush = FMenuStyle::Get().Icon(*Icon); Brush && Brush->DrawAs != ESlateBrushDrawType::NoDrawType)
                Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)[
                    SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image(Brush)]];
            Row->AddSlot().FillWidth(1).VAlign(VAlign_Center)[SText(Label)];
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center)[SText(Value)];
            CharacterRows->AddSlot().AutoHeight().Padding(0, 4, 0, 1)[Row];
            double NumberValue, Min, Max;
            if (!bAttributeDetails && String(Attribute, TEXT("display")) == TEXT("meter")
                && Number(Attribute, TEXT("value"), NumberValue) && Number(Attribute, TEXT("min"), Min)
                && Number(Attribute, TEXT("max"), Max) && Max > Min)
            {
                CharacterRows->AddSlot().AutoHeight().Padding(0, 1, 0, 3)[
                    SNew(SBox).HeightOverride(5)[SNew(SProgressBar)
                        .Percent(static_cast<float>(FMath::Clamp((NumberValue - Min) / (Max - Min), 0.0, 1.0)))
                        .FillColorAndOpacity(OpenLegendMeterColor(String(Visual, TEXT("color"))))]];
            }
            TextLine(String(Attribute, bAttributeDetails ? TEXT("meaning") : TEXT("condition")));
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
        TextLine(String(Object(View, TEXT("persistence")), TEXT("message")));
    }

    void Request(bool bOlder)
    {
        auto* Owner = Session.Get();
        if (!Owner || !IsPaged()) return;
        bRefresh = false;
        ReadError = FText::GetEmpty();
        const uint64 Read = ++ReadSequence;
        ActiveRead = Read;
        Started = FPlatformTime::Seconds();
        const uint64 Candidate = ++Revision;
        auto Completion = [Weak = TWeakPtr<SOpenLegendReading>(SharedThis(this)), Read, Candidate,
            JournalRevision = Key.Revision, bOlder](int32 Code, FObject Result)
        {
            if (auto Reader = Weak.Pin()) Reader->Finish(Read, Candidate, Code, Result, JournalRevision, bOlder);
        };

        bool bSent;
        if (Selected == EReading::Events)
        {
            FString Route = TEXT("/api/world-events");
            if (bOlder && !EventsCursor.IsEmpty()) Route += TEXT("?cursor=") + OpenLegendWire::UrlEncode(EventsCursor);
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
        else
        {
            auto Body = MakeShared<FJsonObject>();
            if (!InventoryContainer.IsEmpty()) Body->SetStringField(TEXT("containerId"), InventoryContainer);
            if (!InventoryQuery.IsEmpty()) Body->SetStringField(TEXT("query"), InventoryQuery);
            if (bOlder && !InventoryCursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), InventoryCursor);
            bSent = Owner->Send(TEXT("/api/inventory"), Body, MoveTemp(Completion));
        }
        if (!bSent)
        {
            ActiveRead = 0;
            ReadError = FText::FromString(TEXT("Could not open this page. Try refreshing."));
        }
    }

    void Finish(uint64 Read, uint64 Candidate, int32 Code, const FObject& Page,
        const FString& JournalRevision, bool bOlder)
    {
        if (ActiveRead != Read) return;
        ActiveRead = 0;
        if (Candidate != Revision)
        {
            if (bRefresh && !Key.Scope.IsEmpty()) Request(false);
            return;
        }
        const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
        const TCHAR* ItemField = Selected == EReading::Events ? TEXT("events") : TEXT("items");
        if (Code != 200 || !Page || !Page->TryGetArrayField(ItemField, Items)
            || (Selected == EReading::Inventory && !Bool(Page, TEXT("ok"))))
        {
            // A failed page turn leaves the previous same-owner story or event page readable.
            // Inventory commands from a failed refresh stay disabled until a fresh page arrives.
            if (Selected == EReading::Inventory)
            {
                Invalidate();
                if (!InventoryContainer.IsEmpty()) AddInventoryHome();
            }
            const FString Message = String(Page, TEXT("message"));
            ReadError = FText::FromString(Message.IsEmpty()
                ? TEXT("Could not open this page. Try refreshing.") : Message);
            return;
        }

        Rows->ClearChildren();
        Scroll->ScrollToStart();
        if (Selected == EReading::Events)
        {
            bHistoricEvents = true;
            EventsCursor = String(Page, TEXT("nextCursor"));
            RenderEventRows(*Items, TEXT("No recorded events."));
            return;
        }
        if (Selected == EReading::Journal)
        {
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

        RenderInventory(Page, *Items);
    }

    bool CurrentInventoryPage(uint64 Page) const
    {
        return Selected == EReading::Inventory && !Key.Scope.IsEmpty() && !ActiveRead && Page == Revision;
    }

    void ChangeInventory(FString Container)
    {
        InventoryContainer = MoveTemp(Container);
        ResetInventorySearch();
        Invalidate();
        Request(false);
    }

    void SearchInventory(const FText& Text, ETextCommit::Type Commit)
    {
        if (Commit != ETextCommit::OnEnter || Selected != EReading::Inventory || Key.Scope.IsEmpty()) return;
        const FString Query = Text.ToString().TrimStartAndEnd();
        if (Query.Equals(InventoryQuery, ESearchCase::CaseSensitive)) return;
        InventoryQuery = Query;
        Invalidate();
        // A superseded answer cannot populate the new search. Keep only one read in flight.
        if (ActiveRead) bRefresh = true;
        else Request(false);
    }

    void AddInventoryHome()
    {
        InventoryPath->AddSlot().AutoWidth()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(FText::FromString(TEXT("Your belongings")))
            .IsEnabled_Lambda([this, Page = Revision] { return CurrentInventoryPage(Page); })
            .OnClicked_Lambda([this, Page = Revision] {
                if (CurrentInventoryPage(Page)) ChangeInventory(FString());
                return FReply::Handled();
            })];
    }

    void RenderInventory(const FObject& Page, const TArray<TSharedPtr<FJsonValue>>& Items)
    {
        InventoryCursor = String(Page, TEXT("next"));
        const FString Container = String(Object(Page, TEXT("container")), TEXT("id"));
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
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(FText::FromString(Name))
                    .IsEnabled_Lambda([this, Generation = Revision] { return CurrentInventoryPage(Generation); })
                    .OnClicked_Lambda([this, Id, Generation = Revision] {
                        if (CurrentInventoryPage(Generation)) ChangeInventory(Id);
                        return FReply::Handled();
                    })];
            }
            AddLine(String(Object(Page, TEXT("container")), TEXT("name")));
        }
        ClearDetail();
        const auto Grid = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6, 6));
        Rows->AddSlot().AutoHeight()[Grid];
        for (const auto& Entry : Items)
        {
            const auto Item = Record(Entry);
            FString Name = String(Item, TEXT("name"));
            if (Name.IsEmpty()) continue;
            uint64 Quantity = 0;
            if (OpenLegendWire::ReadRevision(*Item, TEXT("quantity"), Quantity) && Quantity > 1)
                Name += FString::Printf(TEXT(" × %llu"), static_cast<unsigned long long>(Quantity));
            if (Bool(Item, TEXT("equipped"))) Name += TEXT(" (equipped)");
            const auto ItemDetail = SNew(SBox);
            Grid->AddSlot()[
                SNew(SBox).WidthOverride(112)[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).ContentPadding(FMargin(5))
                    .AccessibleText(FText::FromString(Name))
                    .IsEnabled_Lambda([this, Generation = Revision] { return CurrentInventoryPage(Generation); })
                    .OnClicked_Lambda([this, Item, Container, Actor, ItemDetail, Generation = Revision] {
                        if (CurrentInventoryPage(Generation))
                            SelectInventoryItem(Item, Container, Actor, TWeakPtr<SBox>(ItemDetail), Generation);
                        return FReply::Handled();
                    })[
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[MakeItemArt(Item, Key.bItemArt, 48)]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[
                            SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Name)).WrapTextAt(96)
                            .Justification(ETextJustify::Center)]]]];
        }
        Status = FText::GetEmpty();
        if (Items.IsEmpty())
        {
            Status = FText::FromString(!InventoryQuery.IsEmpty() ? TEXT("Nothing matches this search.")
                : InventoryContainer.IsEmpty() ? TEXT("You are carrying nothing.") : TEXT("This container is empty."));
        }
    }

    void SelectInventoryItem(const FObject& Item, const FString& Container, const FString& Actor,
        const TWeakPtr<SBox>& Spot, uint64 Page)
    {
        const auto SelectedSpot = Spot.Pin();
        if (!SelectedSpot) return;
        const bool bSame = OpenInventoryDetail.Pin() == SelectedSpot;
        if (const auto Previous = OpenInventoryDetail.Pin()) Previous->SetContent(SNullWidget::NullWidget);
        ClearDetail();
        if (bSame) return;
        bHasDetail = true;
        OpenInventoryDetail = SelectedSpot;
        Detail->SetContent(SelectedSpot.ToSharedRef());
        const auto Details = SNew(SVerticalBox);
        Details->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 6)[
            MakeItemArt(Item, Key.bItemArt, 96, true)];
        Details->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[Heading(String(Item, TEXT("name")))];
        const FString Description = String(Item, TEXT("description"));
        if (!Description.IsEmpty())
            Details->AddSlot().AutoHeight()[SText(Description)];

        const FString Id = String(Item, TEXT("id"));
        if (Object(Item, TEXT("container")) && !Id.IsEmpty())
        {
            Details->AddSlot().AutoHeight()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(FText::FromString(TEXT("Open")))
                .IsEnabled_Lambda([this, Page] { return CurrentInventoryPage(Page); })
                .OnClicked_Lambda([this, Id, Page] {
                    if (CurrentInventoryPage(Page)) ChangeInventory(Id);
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
        SelectedSpot->SetContent(Details);
    }

    void AddCarriedMove(const TSharedRef<SVerticalBox>& Details, const FObject& Item,
        const FString& Container, const FString& Actor, TWeakPtr<SBox> Spot, uint64 Page)
    {
        FCarriedMove Move;
        Move.Actor = Actor;
        Move.Source = Container;
        Move.Item = String(Item, TEXT("id"));
        const auto Group = Object(Item, TEXT("group"));
        Move.Group = String(Group, TEXT("token"));
        Move.bBag = Object(Item, TEXT("container")).IsValid();
        if (Move.Item.IsEmpty() || Container.IsEmpty() || Actor.IsEmpty() || (Group && Move.Group.IsEmpty())
            || !OpenLegendWire::ReadRevision(*Item, TEXT("revision"), Move.Revision)
            || !OpenLegendWire::ReadRevision(*Item, TEXT("placementRevision"), Move.Placement)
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
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text_Lambda([Open] {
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
            SAssignNew(Amount, SSpinBox<int64>).Value(1).MinValue(1).MaxValue(static_cast<int64>(Maximum))
                .Delta(1).MinFractionalDigits(0).MaxFractionalDigits(0);
        const auto CanApply = [this, Page, bOffered, bHasAmount, Maximum] {
            return bOffered && (!bHasAmount || Maximum > 0) && CurrentInventoryPage(Page)
                && SubmitCommand && CanSubmitCommand && CanSubmitCommand();
        };
        const auto Row = SNew(SHorizontalBox);
        if (Amount)
        {
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)[
                SNew(STextBlock).Text(FText::FromString(TEXT("Amount")))];
            Row->AddSlot().FillWidth(1).Padding(0, 0, 4, 0)[Amount.ToSharedRef()];
        }
        Row->AddSlot().AutoWidth()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(FText::FromString(Label)).IsEnabled_Lambda(CanApply)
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
    bool bAttributeDetails = false;
    TSharedPtr<SVerticalBox> CharacterRows;
    TArray<TSharedPtr<FJsonValue>, TInlineAllocator<9>> CharacterFields;
    bool bHasDetail = false, bJournal = false;
    FString CurrentRecord;
    FDelegateHandle ViewChanged;
    TSharedPtr<SVerticalBox> Rows;
    TSharedPtr<SScrollBox> Scroll;
    TWeakPtr<FJsonValue> LastEvents, LastStory;
    EReading Selected = EReading::Closed;
    FReadKey Key;
    FText Status, ReadError, CurrentStory;
    FString InventoryCursor, InventoryContainer, InventoryQuery, EventsCursor, LoadedJournalRevision;
    bool bHistoricEvents = false;
    bool bJournalLoaded = false;
    TOptional<uint64> Older, Watermark;
    uint64 Revision = 0;
    uint64 ReadSequence = 0;
    uint64 ActiveRead = 0;
    double Started = 0.0;
    bool bRefresh = false;
};
}

TSharedRef<SWidget> MakeOpenLegendReading(UOpenLegendSession& Session, TFunction<bool()> CanSubmitCommand,
    TFunction<void(TSharedPtr<FJsonObject>)> SubmitCommand)
{
    return SNew(SOpenLegendReading).Session(&Session).CanSubmitCommand(MoveTemp(CanSubmitCommand))
        .SubmitCommand(MoveTemp(SubmitCommand));
}

void SetOpenLegendReadingPage(SWidget& Widget, EOpenLegendMenuPage Page)
{
    static_cast<SOpenLegendReading&>(Widget).SetPage(Page);
}
