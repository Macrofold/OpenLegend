#include "OpenLegendActions.h"
#include "OpenLegendPlayer.h"
#include "OpenLegendScene.h"
#include "OpenLegendReading.h"
#include "OpenLegendInventoryAmount.h"
#include "Net/OpenLegendWire.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendTrade.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "OpenLegendArt.h"
#include "OpenLegendSettings.h"
#include "Algo/AllOf.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "Framework/Application/IMenu.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SMenuAnchor.h"
#include "HAL/PlatformTime.h"
#include "String/ParseTokens.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SViewport.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

DEFINE_LOG_CATEGORY(LogOpenLegendPointer);

namespace
{
FText Words(const FString& Text) { return FText::FromString(Text); }

class SContextSubmenu final : public SMenuAnchor
{
public:
    void SetBuilder(FOnGetContent Builder) { OnGetMenuContent = MoveTemp(Builder); }
    void SetFirstChoice(TWeakPtr<SWidget> Choice) { FirstChoice = MoveTemp(Choice); }
    void SetTrigger(TSharedRef<SButton> Trigger, bool bOnHover = true)
    {
        bOpenOnHover = bOnHover;
        GroupButton = Trigger;
        SetContent(Trigger);
    }

    void OpenWithFocus()
    {
        SetIsOpen(true, false);
        if (IsOpen())
            if (const auto Choice = FirstChoice.Pin()) FSlateApplication::Get().SetKeyboardFocus(Choice, EFocusCause::Navigation);
    }

    void CloseToTrigger()
    {
        SetIsOpen(false);
        if (const auto Trigger = GroupButton.Pin()) FSlateApplication::Get().SetKeyboardFocus(Trigger, EFocusCause::Navigation);
    }

    void OnMouseEnter(const FGeometry& Geometry, const FPointerEvent& Event) override
    {
        SMenuAnchor::OnMouseEnter(Geometry, Event);
        if (bOpenOnHover && ShouldOpenDueToClick()) SetIsOpen(true, false);
    }

    FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override
    {
        if (Event.GetKey() == EKeys::Right)
        {
            OpenWithFocus();
            return FReply::Handled();
        }
        if ((Event.GetKey() == EKeys::Left || Event.GetKey() == EKeys::Escape) && IsOpen())
        {
            CloseToTrigger();
            return FReply::Handled();
        }
        return SMenuAnchor::OnKeyDown(Geometry, Event);
    }

private:
    TWeakPtr<SButton> GroupButton;
    TWeakPtr<SWidget> FirstChoice;
    bool bOpenOnHover = true;
};

TSharedRef<SWidget> MenuGlyph(const TCHAR* Icon, float Size = 16.f)
{
    return SNew(SBox).WidthOverride(Size).HeightOverride(Size).Visibility(EVisibility::HitTestInvisible)[
        SNew(SImage).Image(FMenuStyle::Get().Icon(Icon))];
}

TSharedRef<SHorizontalBox> MenuRowContent(const FText& Label, const FText& Reason, const TCHAR* Icon)
{
    const auto& Style = FMenuStyle::Get();
    return SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[MenuGlyph(Icon)]
        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(Label).AutoWrapText(true)]
            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Body(9)).Text(Reason).AutoWrapText(true)
                .ColorAndOpacity(FLinearColor(1.f, .54f, .42f))
                .Visibility(Reason.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible)]];
}

void AddQuickUtility(SVerticalBox& Menu, const TFunction<bool()>& Valid, const FString& Label, const TCHAR* Icon,
    TFunction<void()> Action, TAttribute<EVisibility> Visibility = EVisibility::Visible)
{
    const FText Name = Words(Label);
    Menu.AddSlot().AutoHeight()[
        SNew(SBox).MinDesiredHeight(32).Visibility(Visibility)[
            SNew(SMenuToggleButton).ButtonStyle(&FMenuStyle::Get().MenuRow).ContentPadding(FMargin(8, 4))
                .HAlign(HAlign_Fill).VAlign(VAlign_Center).AccessibleText(Name)
                .IsEnabled_Lambda([Valid] { return Valid(); }).OnClicked_Lambda([Valid, Action = MoveTemp(Action)] {
                    if (Valid())
                    {
                        FSlateApplication::Get().DismissAllMenus();
                        Action();
                    }
                    return FReply::Handled();
                })[MenuRowContent(Name, FText::GetEmpty(), Icon)]]];
}

void AddMenuDivider(SVerticalBox& Menu, TAttribute<EVisibility> Visibility = EVisibility::HitTestInvisible)
{
    Menu.AddSlot().AutoHeight().Padding(0, 4)[
        SNew(SBox).HeightOverride(1).Visibility(Visibility)[SNew(SImage).Image(&FMenuStyle::Get().Divider)]];
}

FString ActionIcon(const FObject& Row)
{
    const auto Intent = Object(Row, TEXT("intent"));
    FString Icon = String(Row, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
    if (Icon.IsEmpty())
    {
        const FString Command = String(Object(Intent, TEXT("command")), TEXT("type"));
        Icon = Command.IsEmpty() ? TEXT("ui-lock") : TEXT("action-") + Command;
        if (String(Intent, TEXT("kind")) == TEXT("compose")) Icon = TEXT("ui-speech");
    }
    return FMenuStyle::Get().Icon(*Icon)->DrawAs == ESlateBrushDrawType::NoDrawType ? FString(TEXT("ui-act")) : Icon;
}

FString Help(const FObject& Row)
{
    TArray<FString> Parts;
    for (const TCHAR* Key : {TEXT("description"),TEXT("reason")})
        if (const auto Value = String(Row,Key); !Value.IsEmpty()) Parts.AddUnique(Value);
    for (const auto& Entry : Array(Row,TEXT("facts")))
    {
        const TArray<TSharedPtr<FJsonValue>>* Pair = nullptr;
        FString Label,Value;
        if (Entry && Entry->TryGetArray(Pair) && Pair->Num() == 2 && (*Pair)[0]->TryGetString(Label)
            && (*Pair)[1]->TryGetString(Value)) Parts.Add(Label + TEXT(" — ") + Value);
    }
    return FString::Join(Parts,TEXT("\n"));
}

bool Displays(const FObject& Row)
{
    const FString Kind = String(Object(Row,TEXT("intent")),TEXT("kind"));
    const auto Command = Object(Object(Row,TEXT("intent")),TEXT("command"));
    return !String(Row,TEXT("label")).IsEmpty() && (Kind == TEXT("unavailable") || (Kind == TEXT("compose") && String(Object(Row,TEXT("intent")),TEXT("mode")) == TEXT("chat"))
        || (Kind == TEXT("command") && Command));
}

// The normal button deliberately leaves quantity absent (whole stack at pickup).
// A confirmed amount, even today's maximum, must remain exact through approach.
FObject ExactPickup(const FObject& Row, uint64 Quantity)
{
    const auto Choice = MakeShared<FJsonObject>(*Row);
    const auto Intent = MakeShared<FJsonObject>(*Object(Row, TEXT("intent")));
    const auto Command = MakeShared<FJsonObject>(*Object(Intent, TEXT("command")));
    Command->SetNumberField(TEXT("quantity"), Quantity);
    Intent->SetObjectField(TEXT("command"), Command);
    Choice->SetObjectField(TEXT("intent"), Intent);
    return Choice;
}

class SPickupAmountMenu final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SPickupAmountMenu) {}
        SLATE_ARGUMENT(TWeakPtr<SContextSubmenu>, Anchor)
        SLATE_ARGUMENT(FObject, Row)
        SLATE_ARGUMENT(uint64, Maximum)
        SLATE_ARGUMENT(TFunction<bool()>, Current)
        SLATE_ARGUMENT(TFunction<void(FObject)>, Execute)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Anchor = Args._Anchor;
        const auto& Style = FMenuStyle::Get();
        const auto Amount = SNew(SInventoryAmount).Maximum(Args._Maximum).Initial(Args._Maximum);
        if (const auto Menu = Anchor.Pin()) Menu->SetFirstChoice(Amount->EntryWidget());
        const auto CanSend = [Weak = Anchor, Amount, Current = Args._Current] {
            const auto Menu = Weak.Pin();
            return Menu && Menu->IsOpen() && Amount->GetAmount().IsSet() && Current();
        };
        ChildSlot[SNew(SBox).WidthOverride(300)[SNew(SJadePane).Padding(12)[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.ControlLabel)
                .AutoWrapText(true).Text(Words(Help(Args._Row)))]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 6)[SNew(STextBlock).TextStyle(&Style.Label)
                .Text(Words(TEXT("Exact quantity")))]
            + SVerticalBox::Slot().AutoHeight()[Amount]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.Label)
                    .Text(Words(TEXT("Cancel"))).OnClicked_Lambda([this] { return Close(); })]
                + SHorizontalBox::Slot().FillWidth(1).Padding(8, 0, 0, 0)[SNew(SButton)
                    .ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(Words(String(Args._Row, TEXT("category"))))
                    .IsEnabled_Lambda(CanSend)
                    .OnClicked_Lambda([this, CanSend, Amount, Row = Args._Row, Execute = Args._Execute] {
                        if (!CanSend()) return FReply::Handled();
                        const auto Choice = ExactPickup(Row, *Amount->GetAmount());
                        Close();
                        Execute(Choice);
                        return FReply::Handled();
                    })]]]]];
    }

    FReply OnPreviewKeyDown(const FGeometry&, const FKeyEvent& Event) override
    {
        // The quantity field otherwise consumes Escape just to clear focus.
        if (Event.GetKey() != EKeys::Escape) return FReply::Unhandled();
        return Event.IsRepeat() ? FReply::Handled() : Close();
    }

private:
    FReply Close()
    {
        if (const auto Menu = Anchor.Pin()) Menu->CloseToTrigger();
        return FReply::Handled();
    }

    TWeakPtr<SContextSubmenu> Anchor;
};

// Shortcuts, search results and category menus share one activation path. Build
// the editor only on request, even when a pile has many divisible stacks.
TSharedRef<SButton> AddActionRow(SVerticalBox& List, const FObject& Row, const TFunction<bool()>& Current,
    const TFunction<void(FObject)>& Execute, float BottomPadding = 0)
{
    const auto& Style = FMenuStyle::Get();
    const bool bAllowed = Bool(Row, TEXT("enabled"));
    const auto Detail = Help(Row);
    const auto Command = Object(Object(Row, TEXT("intent")), TEXT("command"));
    const bool bPickup = String(Command, TEXT("type")) == TEXT("pickup");
    const bool bClaim = bPickup && Command->HasField(TEXT("expectedClaimRevision"));
    uint64 Limit = 0;
    const bool bDivisible = bPickup && OpenLegendWire::ReadRevision(*Row, TEXT("pickupLimit"), Limit) && Limit > 1;
    const FText Reason = bClaim ? Words(Detail) : bAllowed ? FText::GetEmpty() : Words(String(Row, TEXT("reason")));
    const FText Title = Words(String(Row, TEXT("label")));
    const FText Label = bDivisible ? FText::Format(Words(TEXT("{0} · whole stack")), Title) : Title;
    const FText Accessible = Reason.IsEmpty() ? Label : FText::Format(Words(TEXT("{0}. {1}")), Label, Reason);
    const auto Button = SNew(SMenuToggleButton).ButtonStyle(&Style.MenuRow)
        .ContentPadding(FMargin(8, 4)).HAlign(HAlign_Fill).VAlign(VAlign_Center).AccessibleText(Accessible)
        .IsEnabled_Lambda([Current, bAllowed] { return bAllowed && Current(); })
        .OnClicked_Lambda([Current, Execute, Row, bAllowed] {
            if (bAllowed && Current()) Execute(Row);
            return FReply::Handled();
        })[MenuRowContent(Label, Reason, *ActionIcon(Row))];
    const auto Main = SNew(SBox).MinDesiredHeight(32)
        .ToolTip(Detail.IsEmpty() ? TSharedPtr<IToolTip>() : TSharedPtr<IToolTip>(MakeJadeToolTip(Words(Detail))))[Button];
    TSharedRef<SWidget> Content = Main;
    if (bAllowed && bDivisible)
    {
        const auto Anchor = SNew(SContextSubmenu).Method(EPopupMethod::UseCurrentWindow)
            .Placement(MenuPlacement_BelowAnchor).ShowMenuBackground(false).IsCollapsedByParent(true);
        const TWeakPtr<SContextSubmenu> Weak = Anchor;
        Anchor->SetBuilder(FOnGetContent::CreateLambda([Weak, Row, Limit, Current, Execute] {
            return SNew(SPickupAmountMenu).Anchor(Weak).Row(Row).Maximum(Limit).Current(Current).Execute(Execute);
        }));
        const auto Trigger = SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.Label)
            .Text(Words(TEXT("Amount…"))).AccessibleText(FText::Format(Words(TEXT("Amount… {0}, up to {1}")),
                Words(String(Row, TEXT("description"))), FText::AsNumber(Limit)))
            .IsEnabled_Lambda([Current] { return Current(); }).OnClicked_Lambda([Weak, Current] {
                if (const auto Menu = Weak.Pin(); Menu && Current() && Menu->ShouldOpenDueToClick()) Menu->OpenWithFocus();
                return FReply::Handled();
            });
        Anchor->SetTrigger(Trigger, false);
        Content = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[Main]
            + SHorizontalBox::Slot().AutoWidth().Padding(4, 0, 0, 0)[Anchor];
    }
    List.AddSlot().AutoHeight().Padding(0, 0, 0, BottomPadding)[Content];
    return Button;
}

class SActionList final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SActionList) : _OwnSearchField(true), _AwaitRows(false), _ShowAllRows(false) {}
        SLATE_ARGUMENT(TArray<FObject>, Rows)
        SLATE_ARGUMENT(TFunction<bool()>, Current)
        SLATE_ARGUMENT(TFunction<void(FObject)>, Execute)
        SLATE_ARGUMENT(bool, OwnSearchField)
        SLATE_ARGUMENT(bool, AwaitRows)
        SLATE_ARGUMENT(bool, ShowAllRows)
        SLATE_EVENT(FSimpleDelegate, CloseSubmenu)
        SLATE_ARGUMENT(FText, InitialQuery)
        SLATE_ARGUMENT(TFunction<bool()>, ReadCurrent)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Rows = Args._Rows; Current = Args._Current; Execute = Args._Execute;
        bOwnSearchField = Args._OwnSearchField;
        bShowAllRows = Args._ShowAllRows;
        CloseSubmenu = Args._CloseSubmenu;
        if (Args._AwaitRows) WaitingSince = FPlatformTime::Seconds();
        auto Content = SNew(SVerticalBox);
        if (bOwnSearchField) Content->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[
            SNew(SBox).MinDesiredHeight(32)[SNew(SOverlay)
                + SOverlay::Slot()[SAssignNew(SearchField, SEditableTextBox).Style(&FMenuStyle::Get().Field).Padding(FMargin(36, 4, 8, 4))
                    .Text(Args._InitialQuery).HintText(Words(TEXT("Search known actions"))).AccessibleText(Words(TEXT("Search known actions")))
                    .OnTextChanged_Lambda([this](const FText& Query) { SetFilter(Query.ToString().TrimStartAndEnd()); })]
                + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(12, 0)[MenuGlyph(TEXT("ui-search"))]]];
        const auto List = SNew(SBox).MaxDesiredHeight(bShowAllRows ? 384 : 300)[
            SAssignNew(Scroll, SScrollBox).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)
                .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(4)
                .OnUserScrolled_Lambda([this](float Offset)
                { if (bMore && Offset > 0 && Offset >= Scroll->GetScrollOffsetOfEnd()-1) AddPage(); })
                + SScrollBox::Slot()[SAssignNew(Results,SVerticalBox)]
                + SScrollBox::Slot()[SAssignNew(More,SButton).ButtonStyle(&FMenuStyle::Get().Button)
                    .TextStyle(&FMenuStyle::Get().Label).Text(Words(TEXT("Show more choices")))
                    .Visibility(EVisibility::Collapsed).OnClicked_Lambda([this]
                    {
                        if (const auto First = AddPage(); First && Current())
                            return FReply::Handled().SetUserFocus(First.ToSharedRef(), EFocusCause::Navigation);
                        return FReply::Handled();
                    })]];
        if (Args._AwaitRows)
            Content->AddSlot().AutoHeight()[SAssignNew(ReadRegion, SMenuReadRegion)
                .WaitingSince_Lambda([this, ReadCurrent = Args._ReadCurrent]
                { return WaitingSince && (!ReadCurrent || ReadCurrent()) ? WaitingSince : 0.0; })[List]];
        else Content->AddSlot().AutoHeight()[List];
        ChildSlot[Content];
        const auto InitialFilter = Args._InitialQuery.ToString().TrimStartAndEnd();
        if (!InitialFilter.IsEmpty()) SetFilter(InitialFilter);
        else if ((bOwnSearchField || bShowAllRows) && !WaitingSince) AddPage();
    }

    void SetFilter(const FString& Query)
    {
        if (Filter == Query) return;
        Filter = Query;
        SearchWords.Reset();
        constexpr TCHAR Whitespace[] = {TEXT(' '),TEXT('\t'),TEXT('\r'),TEXT('\n')};
        UE::String::ParseTokensMultiple(FStringView(Filter), Whitespace,
            [this](FStringView Word) { SearchWords.Add(Word); }, UE::String::EParseTokensOptions::SkipEmpty);
        RebuildRows();
    }

    FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override
    {
        if ((Event.GetKey() == EKeys::Left || Event.GetKey() == EKeys::Escape) && CloseSubmenu.IsBound())
        {
            CloseSubmenu.Execute();
            return FReply::Handled();
        }
        return SCompoundWidget::OnKeyDown(Geometry, Event);
    }

    TWeakPtr<SButton> FirstFocusable() const { return FirstRow; }

    FText Query() const { return SearchField ? SearchField->GetText() : FText::GetEmpty(); }

    void FocusSearch() const
    {
        if (SearchField) FSlateApplication::Get().SetKeyboardFocus(SearchField, EFocusCause::Navigation);
    }

    void RunFirstSearchMatch()
    {
        if (SearchWords.IsEmpty() || !Current()) return;
        for (int32 Index = 0; Index < SearchText.Num(); ++Index)
        {
            if (Bool(Rows[Index], TEXT("enabled")) && Matches(Index))
            {
                Execute(Rows[Index]);
                return;
            }
        }
    }

    void SetResult(TArray<FObject> Choices, FString Failure)
    {
        Rows = MoveTemp(Choices);
        Error = MoveTemp(Failure);
        SearchText.Reset();
        const double Started = WaitingSince;
        WaitingSince = 0;
        RebuildRows();
        if (ReadRegion && Error.IsEmpty()) ReadRegion->Reveal(Started);
    }

private:
    void RebuildRows()
    {
        if (WaitingSince) return;
        if (!SearchWords.IsEmpty() && SearchText.IsEmpty()) PrepareSearch();
        NextRow = 0;
        bMore = false;
        FirstRow.Reset();
        More->SetVisibility(EVisibility::Collapsed);
        Results->ClearChildren();
        Scroll->ScrollToStart();
        if (bOwnSearchField || bShowAllRows || !Filter.IsEmpty()) AddPage();
    }

    // Prepare text only for the first actual query. Opening the quick menu
    // without typing never builds copies of every row's searchable wording.
    void PrepareSearch()
    {
        SearchText.Reserve(Rows.Num());
        for (const auto& Row : Rows)
        {
            FString Text = String(Row,TEXT("label")) + TEXT("\n") + String(Row,TEXT("category")) + TEXT("\n") + Help(Row);
            for (const auto& Keyword : Array(Row,TEXT("keywords")))
                if (Keyword && Keyword->Type == EJson::String) Text += TEXT("\n") + Keyword->AsString();
            SearchText.Add(MoveTemp(Text));
        }
    }

    bool Matches(int32 Index) const
    {
        return SearchWords.IsEmpty() || Algo::AllOf(SearchWords, [this, Index](FStringView Word) {
            return FStringView(SearchText[Index]).Contains(Word, ESearchCase::IgnoreCase);
        });
    }

    TSharedPtr<SButton> AddPage()
    {
        constexpr int32 PageSize = 24;
        const bool bFirstPage = NextRow == 0;
        TSharedPtr<SButton> FirstEnabled;
        int32 Count = 0;
        for (; Rows.IsValidIndex(NextRow); ++NextRow)
        {
            if (!Matches(NextRow)) continue;
            if (Count == PageSize) break;
            ++Count;
            const auto Row = Rows[NextRow];
            const auto Button = AddActionRow(*Results, Row, Current, Execute, 2);
            if (!FirstEnabled && Bool(Row, TEXT("enabled"))) FirstEnabled = Button;
        }
        if (bFirstPage && !Count) Results->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
            .AutoWrapText(true).Text(Words(!Error.IsEmpty() ? Error : !bOwnSearchField ? TEXT("No additional actions match.")
                : Filter.IsEmpty() ? TEXT("No known actions here.") : TEXT("No actions match.")))];
        if (bFirstPage) FirstRow = FirstEnabled;
        bMore = Rows.IsValidIndex(NextRow);
        More->SetVisibility(bMore ? EVisibility::Visible : EVisibility::Collapsed);
        return FirstEnabled;
    }

    TArray<FObject> Rows;
    TFunction<bool()> Current;
    TFunction<void(FObject)> Execute;
    FSimpleDelegate CloseSubmenu;
    TSharedPtr<SEditableTextBox> SearchField;
    TSharedPtr<SScrollBox> Scroll;
    TSharedPtr<SVerticalBox> Results;
    TSharedPtr<SButton> More;
    TWeakPtr<SButton> FirstRow;
    TArray<FStringView> SearchWords;
    TArray<FString> SearchText;
    FString Filter, Error;
    TSharedPtr<SMenuReadRegion> ReadRegion;
    double WaitingSince = 0;
    int32 NextRow = 0;
    bool bMore = false;
    bool bOwnSearchField = true;
    bool bShowAllRows = false;
};
}

struct FOpenLegendQuickActionSearch
{
    FString Filter;
    TWeakPtr<SActionList> Results;
    double WaitingSince = 0;

    void Update(const FText& Text)
    {
        Filter = Text.ToString().TrimStartAndEnd();
        if (auto List = Results.Pin()) List->SetFilter(Filter);
    }
};

TSharedRef<SWidget> MakeOpenLegendActionList(TArray<FObject> Choices, TFunction<bool()> Current,
    TFunction<void(FObject)> Execute, bool bAwaitRows, const FText& InitialQuery, TFunction<bool()> ReadCurrent)
{
    Choices.RemoveAll([](const FObject& Row){return !Displays(Row);});
    return SNew(SActionList).Rows(MoveTemp(Choices)).Current(MoveTemp(Current)).Execute(MoveTemp(Execute))
        .AwaitRows(bAwaitRows).InitialQuery(InitialQuery).ReadCurrent(MoveTemp(ReadCurrent));
}

void SetOpenLegendActionListResult(SWidget& Widget, TArray<FObject> Choices, FString Error)
{
    Choices.RemoveAll([](const FObject& Row){return !Displays(Row);});
    static_cast<SActionList&>(Widget).SetResult(MoveTemp(Choices), MoveTemp(Error));
}

FText OpenLegendActionListQuery(const SWidget& Widget)
{
    return static_cast<const SActionList&>(Widget).Query();
}

void FocusOpenLegendActionSearch(SWidget& Widget)
{
    static_cast<SActionList&>(Widget).FocusSearch();
}

bool AOpenLegendPlayer::PickContextAtCursor(const FVector2D& Cursor, FSelectionHit& Hit, bool& bSelf) const
{
    if (!Scene) return false;
    FVector Start, Ray;
    const bool bHasRay = DeprojectScreenPositionToWorld(Cursor.X,Cursor.Y,Start,Ray);
    auto WorldHit = bHasRay ? TraceFittedSelection(Cursor, Start, Ray) : TraceSelection(Cursor);
    bSelf = bHasRay
        && Scene->HitsOwnBody(Start,WorldHit ? ToScene(WorldHit->Position) : Start+Ray*HitResultTraceDistance);
    if (!bSelf && (!WorldHit || (WorldHit->Contact.IsEmpty() && WorldHit->Surface.IsEmpty()
        && WorldHit->Scenery.IsEmpty()))) return false;
    Hit = bSelf ? FSelectionHit{} : MoveTemp(*WorldHit);
    return true;
}

void AOpenLegendPlayer::OpenContextAtCursor(const FVector2D& Cursor, const FVector2D& At)
{
    if (bPickingBuildSite)
    {
        CancelBuildPlacement();
        return;
    }
    if (!Session() || !Steering.CanControl() || !Hud || !Scene) return;
    FSelectionHit Hit;
    bool bSelf = false;
    if (PickContextAtCursor(Cursor, Hit, bSelf)) OpenContextForHit(Hit, bSelf, Cursor, At, false);
}

void AOpenLegendPlayer::BindContextDismissal(TWeakPtr<SWidget> Restore)
{
    ContextPopup.Pin()->GetOnMenuDismissed().AddWeakLambda(this,[this, Restore](TSharedRef<IMenu> Dismissed)
    {
        if (ContextPopup.Pin() != Dismissed) return;
        ContextPopup.Reset();
        ContextContent.Reset();
        // Slate clears focus after removing an in-window popup. Give the
        // active player back keyboard input unless the destination took it.
        if (auto* World=GetWorld()) World->GetTimerManager().SetTimerForNextTick(
            FTimerDelegate::CreateWeakLambda(this,[this, Restore]
        {
            auto& Slate=FSlateApplication::Get();
            if (bWasActive && !bComposerOpen &&
                !Slate.AnyMenusVisible() && !Slate.GetKeyboardFocusedWidget())
            {
                const auto Opener = Restore.Pin();
                if (!Opener || !Opener->IsEnabled() || !Opener->GetVisibility().IsVisible()
                    || !Slate.SetKeyboardFocus(Opener, EFocusCause::Navigation))
                    Slate.SetAllUserFocusToGameViewport();
            }
        }));
    });
}

void AOpenLegendPlayer::OpenContextForHit(const FSelectionHit& Hit, bool bSelf,
    const FVector2D& Cursor, const FVector2D& At, bool bFromList)
{
    ClearSelection(true);
    bChoosingContact = bFromList;
    bSelfContext = bSelf;
    auto Context = MakeShared<FJsonObject>();
    if (bSelf)
    {
        Context->SetStringField(TEXT("targetId"),String(Object(Session()->GetView(),TEXT("player")),TEXT("id")));
    }
    else if (!Hit.Contact.IsEmpty())
    {
        Target = Hit.Contact;
        const auto Body = Scene->CurrentContact(Target);
        TargetName = String(Body,TEXT("name"));
        TargetRevision = String(Body,TEXT("contextActionRevision"));
        Context->SetStringField(TEXT("targetId"), Target);
    }
    else if (!Hit.Scenery.IsEmpty())
    {
        // It belongs to the map, so its choices last as long as the ground's do.
        bGroundContext = true;
        Context->SetStringField(TEXT("targetId"), Hit.Scenery);
    }
    else
    {
        bGroundContext = true;
        auto Point = EncodePoint(Hit.Position); Point->SetStringField(TEXT("surfaceId"), Hit.Surface);
        Context->SetObjectField(TEXT("position"), Point);
    }
    CatalogueKey = ReadCatalogueKey(Session()->GetView());
    if (!Target.IsEmpty()) CatalogueContacts.Add(Target,TargetRevision);
    const auto Weak = TWeakObjectPtr(this);
    const uint64 Generation = SelectionGeneration;
    const auto Valid = [Weak,Generation]{ auto* Self=Weak.Get(); return Self && Self->OffersAreCurrent(Generation); };
    const auto Query = MakeShared<FOpenLegendQuickActionSearch>();
    const auto Visible = [Query](const FString& Label) {
        return TAttribute<EVisibility>::CreateLambda([Query,Label]{
            return Query->Filter.IsEmpty() || Label.Contains(Query->Filter) ? EVisibility::Visible : EVisibility::Collapsed;
        });
    };
    const auto& Style = FMenuStyle::Get();
    const auto Utilities = SNew(SVerticalBox);
    const FString Selected = Target;
    const auto View = Session()->GetView();
    const auto Here = bSelf ? Object(View, TEXT("player")) : Scene->CurrentContact(Selected);
    const FString Name = Hit.Scenery.IsEmpty() ? String(Here, TEXT("name")) : Scene->SceneryName(Hit.Scenery);
    const FString State = String(Here, TEXT("status"));
    const auto Release = Object(View, TEXT("presentationRelease"));
    const auto Portrait = Object(Here, TEXT("portrait"));
    const auto SubjectArt = InstalledIllustrationPath(String(Portrait, TEXT("path")), Release).IsEmpty()
        ? MakeItemArt(Here, IsInstalledArtRelease(Release), 40, false, TEXT("ui-inview"))
        : MakePlayerPortrait(Portrait, Release, 48);
    int32 Remaining = 4;
    if (bGroundContext && Steering.CanControl() && Hit.Scenery.IsEmpty() && !Hit.Surface.IsEmpty())
    {
        auto Destination = MakeShared<FJsonObject>(*Context);
        AddQuickUtility(*Utilities, Valid, TEXT("Compare routes"), TEXT("ui-search"),
            [Weak, Destination] { if (auto* Player = Weak.Get()) Player->CompareRoutes(Destination); },
            Visible(TEXT("Compare routes")));
        --Remaining;
    }
    if (bSelfContext)
    {
        AddQuickUtility(*Utilities, Valid, TEXT("Speak"), TEXT("ui-speech"),
            [Weak] { if (Weak.IsValid()) Weak->OpenWorldComposer(false); }, Visible(TEXT("Speak")));
        --Remaining;
    }
    AddQuickUtility(*Utilities, Valid, TEXT("Act"), TEXT("ui-act"),
        [Weak, Selected] { if (Weak.IsValid()) Weak->OpenWorldComposer(true, Selected); }, Visible(TEXT("Act")));
    if (!Selected.IsEmpty() && Here)
    {
        const auto Hint = Object(Here, TEXT("storage"));
        if (!String(Hint, TEXT("containerId")).IsEmpty() && NumberOr(Hint, TEXT("placementRevision"), -1.) >= 0.)
        {
            const FString Label = TEXT("Open ") + Name;
            AddQuickUtility(*Utilities, Valid, Label, TEXT("ui-inventory"), [Weak, Selected] {
                if (auto* Player = Weak.Get()) Player->OpenStorage(Selected);
            }, Visible(Label));
            --Remaining;
        }
        const auto TradeTitle = String(Object(Object(Here, TEXT("trade")), TEXT("labels")), TEXT("title"));
        if (!TradeTitle.IsEmpty())
        {
            AddQuickUtility(*Utilities, Valid, TradeTitle, TEXT("ui-inventory"),
                [Weak, Selected] { if (auto* Player = Weak.Get()) Player->OpenTrade(Selected); }, Visible(TradeTitle));
            --Remaining;
        }
        AddQuickUtility(*Utilities, Valid, TEXT("Look closer"), TEXT("ui-look-closer"),
            [Weak, Selected] { if (Weak.IsValid()) Weak->OpenOffers(Selected); }, Visible(TEXT("Look closer")));
        --Remaining;
        bool Focus = false;
        if (Here->TryGetBoolField(TEXT("attentionPreference"), Focus))
        {
            const FString Label = Focus ? TEXT("Stop focusing here") : TEXT("Focus here");
            const auto CanFocus = [Weak, Valid] {
                return Valid() && !Bool(Object(Weak->Session()->GetView(), TEXT("clock")), TEXT("paused"));
            };
            AddQuickUtility(*Utilities, CanFocus, Label, TEXT("ui-look-closer"), [Weak, Selected, Focus, Generation] {
                auto* Player = Weak.Get();
                if (!Player || !Player->OffersAreCurrent(Generation)) return;
                auto Body = MakeShared<FJsonObject>();
                if (Focus) Body->SetField(TEXT("targetId"), MakeShared<FJsonValueNull>());
                else Body->SetStringField(TEXT("targetId"), Selected);
                Player->Session()->Send(TEXT("/api/attention"), Body, [Weak, Generation](int32, FObject Reply) {
                    if (auto* Owner = Weak.Get(); Owner && Owner->SelectionGeneration == Generation)
                        Owner->ShowOutcome(String(Reply, TEXT("message")));
                });
            }, Visible(Label));
            --Remaining;
        }
    }
    Query->WaitingSince = FPlatformTime::Seconds();
    const auto Panel = SNew(SMenuReadRegion).WaitingSince_Lambda([Query] { return Query->WaitingSince; });
    TSharedPtr<SEditableTextBox> Search;
    const auto Close = [Weak] {
        if (auto* Player = Weak.Get())
            if (auto Popup = Player->ContextPopup.Pin()) Popup->Dismiss();
    };
    const auto SearchName = Words(TEXT("Search actions"));
    const auto CloseName = Words(TEXT("Close actions"));
    const auto Contents = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)[
                SNew(SBox).WidthOverride(60).HeightOverride(48)[SNew(SBorder).BorderImage(&Style.Well)
                    .Padding(0).HAlign(HAlign_Center).VAlign(VAlign_Center)[SubjectArt]]]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Title(13.5f)).ColorAndOpacity(Style.Ink)
                    .AutoWrapText(true).Text(Words(Name.IsEmpty() ? TEXT("Actions") : Name))]
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted)
                    .AutoWrapText(true).Text(Words(State))
                    .Visibility(State.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible)]]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[
                SNew(SBox).WidthOverride(28).HeightOverride(28)[SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet)
                    .ContentPadding(0).HAlign(HAlign_Center).VAlign(VAlign_Center).AccessibleText(CloseName)
                    .ToolTip(MakeJadeToolTip(CloseName)).OnClicked_Lambda([Close] { Close(); return FReply::Handled(); })[
                        MenuGlyph(TEXT("ui-close"))]]]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[
            SNew(SBox).MinDesiredHeight(32)[SNew(SOverlay)
                + SOverlay::Slot()[
                    SAssignNew(Search, SEditableTextBox).Style(&Style.Field).Padding(FMargin(36, 4, 8, 4))
                    .HintText(SearchName).AccessibleText(SearchName)
                    .OnTextChanged_Lambda([Query](const FText& Text) { Query->Update(Text); })
                    .ClearKeyboardFocusOnCommit(false)
                    .OnTextCommitted_Lambda([Query](const FText&, ETextCommit::Type Reason) {
                        if (Reason == ETextCommit::OnEnter)
                            if (const auto List = Query->Results.Pin()) List->RunFirstSearchMatch();
                    })
                    .OnKeyDownHandler(FOnKeyDown::CreateLambda([Close, Weak](const FGeometry&, const FKeyEvent& Event) {
                        if (Event.GetKey() != EKeys::Escape) return FReply::Unhandled();
                        Close();
                        const auto* Player = Weak.Get();
                        const auto* World = Player ? Player->GetWorld() : nullptr;
                        const auto* Viewport = World ? World->GetGameViewport() : nullptr;
                        const auto GameWidget = Viewport ? Viewport->GetGameViewportWidget() : nullptr;
                        return GameWidget ? FReply::Handled().SetUserFocus(GameWidget.ToSharedRef()) : FReply::Handled();
                    }))]
                + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(12, 0)[MenuGlyph(TEXT("ui-search"))]]]
        + SVerticalBox::Slot().AutoHeight()[Utilities]
        + SVerticalBox::Slot().AutoHeight()[Panel];
    auto& Slate = FSlateApplication::Get();
    auto* Client = GetWorld() ? GetWorld()->GetGameViewport() : nullptr;
    if (!Client) return;
    ContextPopup = PushHostedGlassMenu(*Client, Hud.ToSharedRef(),
        SNew(SBox).WidthOverride(336)[SNew(SJadePane).Padding(12)[
            SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
            .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(4)
            + SScrollBox::Slot()[Contents]]], FPopupTransitionEffect(FPopupTransitionEffect::ContextMenu), At);
    if (!ContextPopup.IsValid()) return;
    Slate.SetKeyboardFocus(Search, EFocusCause::SetDirectly);
    BindContextDismissal();
    ContextContent = Panel;
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck && !bFromList)
    {
        PointerCheck->Pixel=Cursor; PointerCheck->Screen=At; PointerCheck->Hit=Hit; PointerCheck->bSelf=bSelf;
        PointerCheck->Timeline=SelectedTimeline; PointerCheck->Scope=SelectionScope;
        PointerCheck->bLoaded=false; PointerCheck->bDisplayed=false; ++PointerCheck->Menus;
        PointerCheck->bClickOnlyOpenedMenu = PointerCheck->Commands == PointerCheck->CommandsOnPress
            && OrbitAngles.Equals(FVector2D(LookYaw,LookPitch),.0001);
    }
#endif
    UE_LOG(LogOpenLegendPointer,Verbose,TEXT("Right click opened the %s context menu"), bSelfContext ? TEXT("player") : bGroundContext ? TEXT("ground") : TEXT("subject"));
    if (!Session()->Read(EOpenLegendRead::Actions,Context,[Weak,Generation,Remaining,Query](int32 Status,FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Self || !Self->ContextPopup.IsValid() || Self->SelectionGeneration != Generation) return;
        if (!Self->OffersAreCurrent(Generation)) { Query->WaitingSince = 0; return; }
        if (Status != 200 || !Bool(Result,TEXT("ok")))
        {
            Query->WaitingSince = 0;
            const FString Reason=String(Result,TEXT("message"));
            if (auto Panel = Self->ContextContent.Pin()) Panel->SetContent(SNew(STextBlock)
                .TextStyle(&FMenuStyle::Get().Label).AutoWrapText(true)
                .Text(Words(Reason.IsEmpty() ? TEXT("Could not check additional actions.") : Reason)));
            return;
        }
        Weak->ShowQuickActions(Object(Result,TEXT("catalogue")),Generation,Remaining,Query);
    }))
    {
        Query->WaitingSince = 0;
        Panel->SetContent(SNew(STextBlock).Text(Words(TEXT("Could not check actions."))));
    }
}

void AOpenLegendPlayer::ShowQuickActions(const FObject& Catalogue, uint64 Generation, int32 Remaining,
    const TSharedRef<FOpenLegendQuickActionSearch>& Query)
{
    auto Panel = ContextContent.Pin();
    if (!Panel) return;
    const double Started = Query->WaitingSince;
    Query->WaitingSince = 0;
    const auto Weak = TWeakObjectPtr(this);
    const auto Valid = [Weak,Generation]{ auto* Self=Weak.Get(); return Self && Self->OffersAreCurrent(Generation); };
    const auto CanAct = [Weak,Valid] { return Valid() && Weak->CanSubmitCommand(); };
    const auto& Style = FMenuStyle::Get();
    const auto Menu = SNew(SVerticalBox);
    const auto Execute = [Weak, CanAct](FObject Row) {
        if (!CanAct() || !Bool(Row, TEXT("enabled"))) return;
        FSlateApplication::Get().DismissAllMenus();
        if (auto* Player = Weak.Get()) Player->RunWorldChoice(Row);
    };
    TArray<FObject> All;
    for (const auto& Value : Array(Catalogue,TEXT("actions"))) if (const auto Row=Record(Value); Displays(Row)) All.Add(Row);
    const auto Talk = All.FindByPredicate([](const FObject& Row){return Bool(Row,TEXT("enabled")) &&
        String(Object(Row,TEXT("intent")),TEXT("kind")) == TEXT("compose") && String(Object(Row,TEXT("intent")),TEXT("mode")) == TEXT("chat");});
    TArray<FString,TInlineAllocator<4>> Shown;
    const auto WasShown = [&Shown](const FString& Id) {
        return Shown.ContainsByPredicate([&Id](const FString& Other) { return SameWireText(Id, Other); });
    };
    if (Talk && Remaining > 0)
    {
        AddActionRow(*Menu, *Talk, CanAct, Execute);
        Shown.Add(String(*Talk,TEXT("id")));
        --Remaining;
    }
    const auto Primary = String(Catalogue,TEXT("defaultActionId"));
    auto AddImmediate = [&](const FObject& Row){
        const FString Id=String(Row,TEXT("id"));
        if (Remaining > 0 && Bool(Row,TEXT("enabled")) && !WasShown(Id))
        { AddActionRow(*Menu, Row, CanAct, Execute); Shown.Add(Id); --Remaining; }
    };
    if (Remaining > 0 && !Primary.IsEmpty())
        if (const auto* Row=All.FindByPredicate([&Primary](const FObject& Row) {
            return SameWireText(String(Row,TEXT("id")),Primary);
        })) AddImmediate(*Row);
    for (const auto& Row : All)
    {
        if (Remaining <= 0) break;
        AddImmediate(Row);
    }
    TMap<FString,TArray<FObject>> Groups;
    TArray<FString> CategoryOrder;
    for (const auto& Row : All)
    {
        if (WasShown(String(Row, TEXT("id")))) continue;
        const FString Key = String(Row,TEXT("category"));
        if (!Groups.Contains(Key)) CategoryOrder.Add(Key);
        Groups.FindOrAdd(Key).Add(Row);
    }
    if (!Groups.IsEmpty())
    {
        if (!Shown.IsEmpty()) AddMenuDivider(*Menu);
        Menu->AddSlot().AutoHeight().Padding(4, 4)[SNew(STextBlock).Font(Style.Body(9.75f))
            .ColorAndOpacity(Style.Muted).Text(Words(TEXT("All actions")))];
    }
    for (const auto& Key : CategoryOrder)
    {
        const auto& Group = Groups.FindChecked(Key);
        if (Group.Num() == 1)
        {
            AddActionRow(*Menu, Group[0], CanAct, Execute);
            continue;
        }
        const FText Title = Words(Key);
        const FText Count = FText::AsNumber(Group.Num());
        const FText Accessible = FText::Format(FText::FromString(TEXT("{0}, {1} choices")), Title, Count);
        const auto Label = MenuRowContent(Title, FText::GetEmpty(), TEXT("ui-more"));
        Label->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0)[
            SNew(STextBlock).Font(Style.Body(9)).ColorAndOpacity(Style.Muted).Text(Count)];
        Label->AddSlot().AutoWidth().VAlign(VAlign_Center)[MenuGlyph(TEXT("ui-submenu"), 12)];
        const auto Anchor = SNew(SContextSubmenu).Placement(MenuPlacement_MenuRight)
            .Method(EPopupMethod::UseCurrentWindow).ShowMenuBackground(false).IsCollapsedByParent(true);
        const TWeakPtr<SContextSubmenu> WeakAnchor = Anchor;
        Anchor->SetBuilder(FOnGetContent::CreateLambda([WeakAnchor, Group, Accessible, CanAct, Execute] {
            const auto& Skin = FMenuStyle::Get();
            const auto List = SNew(SActionList).Rows(Group).Current(CanAct).Execute(Execute)
                .OwnSearchField(false).ShowAllRows(true)
                .CloseSubmenu(FSimpleDelegate::CreateLambda([WeakAnchor] {
                    if (const auto Submenu = WeakAnchor.Pin()) Submenu->CloseToTrigger();
                }));
            if (const auto Submenu = WeakAnchor.Pin()) Submenu->SetFirstChoice(List->FirstFocusable());
            return SNew(SBox).WidthOverride(300)[SNew(SJadePane).Padding(8)[
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(4, 4, 4, 8)[
                    SNew(STextBlock).Font(Skin.Action(10.5f)).ColorAndOpacity(Skin.Ink).Text(Accessible)]
                + SVerticalBox::Slot().AutoHeight()[List]]];
        }));
        const auto Trigger = SNew(SMenuToggleButton).ButtonStyle(&Style.MenuRow).ContentPadding(FMargin(8, 4))
            .HAlign(HAlign_Fill).VAlign(VAlign_Center).AccessibleText(Accessible)
            .OnClicked_Lambda([WeakAnchor] {
                if (const auto Submenu = WeakAnchor.Pin()) Submenu->OpenWithFocus();
                return FReply::Handled();
            })[Label];
        Anchor->SetTrigger(Trigger);
        Menu->AddSlot().AutoHeight()[SNew(SBox).MinDesiredHeight(32)[Anchor]];
    }
    const auto Results = SNew(SActionList).Rows(All).Current(CanAct).OwnSearchField(false).Execute(Execute);
    Query->Results = Results;
    if (!Query->Filter.IsEmpty()) Results->SetFilter(Query->Filter);
    const auto Footer = SNew(SVerticalBox);
    AddMenuDivider(*Footer);
    AddQuickUtility(*Footer, Valid, TEXT("Browse all actions"), TEXT("ui-search"), [Weak, All, Valid, CanAct, Query] {
        auto* Self = Weak.Get();
        if (!Self || !Valid()) return;
        if (!Self->Target.IsEmpty())
        {
            const FString Contact = Self->Target;
            Self->OpenOffers(Contact, true, FText::FromString(Query->Filter), All);
            return;
        }
        if (!Self->ShowMenu(EOpenLegendMenuPage::Actions)) return;
        Self->Choices->ClearChildren();
        Self->Choices->AddSlot().AutoHeight()[MakeOpenLegendActionList(All, CanAct, [Weak](FObject Row) {
            if (auto* Owner = Weak.Get()) Owner->RunWorldChoice(Row);
        })];
    });
    Panel->SetContent(SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SOverlay)
            + SOverlay::Slot()[SNew(SBox).MaxDesiredHeight(225)
                .Visibility_Lambda([Query] { return Query->Filter.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed; })[
                    SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                    .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(4)
                    + SScrollBox::Slot()[Menu]]]
            + SOverlay::Slot()[SNew(SBox)
                .Visibility_Lambda([Query] { return Query->Filter.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible; })[Results]]]
        + SVerticalBox::Slot().AutoHeight()[Footer]);
    Panel->Reveal(Started);
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck) PointerCheck->bLoaded=true;
#endif
}

void AOpenLegendPlayer::RunWorldChoice(const FObject& Row,const FObject& Primary)
{
    if (!CanSubmitCommand() || !Bool(Row,TEXT("enabled"))) return;
    const auto Intent = Object(Row,TEXT("intent"));
    const FString Kind = String(Intent,TEXT("kind"));
    const auto Command = Object(Intent,Kind==TEXT("compose") ? TEXT("preference") : TEXT("command"));
    if (Command)
    {
        auto Exact = MakeShared<FJsonObject>(*Command);
        if (Primary) Exact->SetObjectField(TEXT("primaryAction"), MakeShared<FJsonObject>(*Primary));
        if (!SubmitCommand(MoveTemp(Exact))) return;
    }
    if (Kind==TEXT("compose") && String(Intent,TEXT("mode"))==TEXT("chat")) OpenComposer(String(Intent,TEXT("npcId")));
}


void AOpenLegendPlayer::OpenTrade(const FString& Contact, FObject InventorySource)
{
    const auto Body = Scene ? Scene->CurrentContact(Contact) : nullptr;
    if (!Body || !Object(Body,TEXT("trade")) || !TradePanel || !Steering.CanControl()) return;
    OpenOffers(Contact);
    if (MenuPage == EOpenLegendMenuPage::Actions && SameWireText(Target,Contact))
        OpenOpenLegendTrade(*TradePanel, MoveTemp(InventorySource));
}
