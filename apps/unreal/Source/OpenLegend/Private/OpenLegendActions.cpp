#include "OpenLegendActions.h"
#include "OpenLegendPlayer.h"
#include "OpenLegendScene.h"
#include "OpenLegendReading.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendTrade.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "Algo/AllOf.h"
#include "Styling/SlateStyle.h"
#include "Brushes/SlateNoResource.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "Framework/Application/IMenu.h"
#include "Framework/Application/SlateApplication.h"
#include "Framework/MultiBox/MultiBoxBuilder.h"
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

const FSlateStyleSet& QuickMenuStyle()
{
    static const auto Skin=[]{
        auto Result=MakeUnique<FSlateStyleSet>(TEXT("OpenLegendContext"));
        Result->SetParentStyleName(FCoreStyle::Get().GetStyleSetName());
        const auto& Style=FMenuStyle::Get();
        Result->Set("Menu.Button",Style.Quiet);
        Result->Set("Menu.Label",Style.Label);
        Result->Set("Menu.Heading",FTextBlockStyle(Style.Label).SetFont(Style.Title(15)).SetColorAndOpacity(Style.Gold));
        Result->Set("Menu.Separator",new FSlateBrush(Style.Divider));
        Result->Set("Menu.Background",new FSlateNoResource());
        return Result;
    }();
    return *Skin;
}

void AddQuickUtility(FMenuBuilder& Menu,const TFunction<bool()>& Valid,const FString& Label,
    TFunction<void()> Action,TAttribute<EVisibility> Visibility={})
{
    Menu.AddMenuEntry(Words(Label),FText(),FSlateIcon(),FUIAction(FExecuteAction::CreateLambda([Action=MoveTemp(Action)]{Action();}),
        FCanExecuteAction::CreateLambda(Valid)),NAME_None,EUserInterfaceActionType::Button,NAME_None,{},Visibility);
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

class SActionList final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SActionList) : _OwnSearchField(true), _AwaitRows(false) {}
        SLATE_ARGUMENT(TArray<FObject>, Rows)
        SLATE_ARGUMENT(TFunction<bool()>, Current)
        SLATE_ARGUMENT(TFunction<void(FObject)>, Execute)
        SLATE_ARGUMENT(bool, OwnSearchField)
        SLATE_ARGUMENT(bool, AwaitRows)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Rows = Args._Rows; Current = Args._Current; Execute = Args._Execute;
        bOwnSearchField = Args._OwnSearchField;
        if (Args._AwaitRows) WaitingSince = FPlatformTime::Seconds();
        auto Content = SNew(SVerticalBox);
        if (bOwnSearchField) Content->AddSlot().AutoHeight()[
            SNew(SEditableTextBox).Style(&FMenuStyle::Get().Field)
                .HintText(Words(TEXT("Search known actions")))
                .AccessibleText(Words(TEXT("Search known actions")))
                .OnTextChanged_Lambda([this](const FText& Query){ SetFilter(Query.ToString().TrimStartAndEnd()); })];
        const auto List = SNew(SBox).MaxDesiredHeight(300)[SAssignNew(Scroll,SScrollBox).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)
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
                .WaitingSince_Lambda([this] { return WaitingSince; })[List]];
        else Content->AddSlot().AutoHeight()[List];
        ChildSlot[Content];
        if (bOwnSearchField && !WaitingSince) AddPage();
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
        More->SetVisibility(EVisibility::Collapsed);
        Results->ClearChildren();
        Scroll->ScrollToStart();
        if (bOwnSearchField || !Filter.IsEmpty()) AddPage();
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

    TSharedPtr<SButton> AddPage()
    {
        constexpr int32 PageSize = 24;
        const bool bFirstPage = NextRow == 0;
        TSharedPtr<SButton> FirstEnabled;
        int32 Count = 0;
        for (; Rows.IsValidIndex(NextRow); ++NextRow)
        {
            if (!SearchWords.IsEmpty() && !Algo::AllOf(SearchWords, [this](FStringView Word)
                { return FStringView(SearchText[NextRow]).Contains(Word, ESearchCase::IgnoreCase); })) continue;
            if (Count == PageSize) break;
            ++Count;
            const auto Row = Rows[NextRow];
            const bool bAllowed = Bool(Row,TEXT("enabled"));
            const auto Detail = Help(Row);
            const auto Reason = String(Row,TEXT("reason"));
            const auto Label = Words(String(Row,TEXT("label")));
            const auto Button = SNew(SButton).ButtonStyle(&FMenuStyle::Get().Tile)
                .TextStyle(&FMenuStyle::Get().Label).Text(Label).AccessibleText(Label)
                .IsEnabled_Lambda([this,bAllowed]{return bAllowed && Current();})
                .OnClicked_Lambda([this,Row,bAllowed]{ if (bAllowed && Current()) Execute(Row); return FReply::Handled(); });
            if (bAllowed && !FirstEnabled) FirstEnabled = Button;
            // The outer row retains its tooltip even when its action button is disabled.
            Results->AddSlot().AutoHeight().Padding(0,2)[SNew(SVerticalBox).ToolTip(MakeJadeToolTip(Words(Detail)))
                + SVerticalBox::Slot().AutoHeight()[Button]
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                    .AutoWrapText(true).ColorAndOpacity(FMenuStyle::Get().Muted).Text(Words(Reason))
                    .Visibility(bAllowed || Reason.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible)]];
        }
        if (bFirstPage && !Count) Results->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
            .AutoWrapText(true).Text(Words(!Error.IsEmpty() ? Error : !bOwnSearchField ? TEXT("No additional actions match.")
                : Filter.IsEmpty() ? TEXT("No known actions here.") : TEXT("No actions match.")))];
        bMore = Rows.IsValidIndex(NextRow);
        More->SetVisibility(bMore ? EVisibility::Visible : EVisibility::Collapsed);
        return FirstEnabled;
    }

    TArray<FObject> Rows;
    TFunction<bool()> Current;
    TFunction<void(FObject)> Execute;
    TSharedPtr<SScrollBox> Scroll;
    TSharedPtr<SVerticalBox> Results;
    TSharedPtr<SButton> More;
    TArray<FStringView> SearchWords;
    TArray<FString> SearchText;
    FString Filter, Error;
    TSharedPtr<SMenuReadRegion> ReadRegion;
    double WaitingSince = 0;
    int32 NextRow = 0;
    bool bMore = false;
    bool bOwnSearchField = true;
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
    TFunction<void(FObject)> Execute, bool bAwaitRows)
{
    Choices.RemoveAll([](const FObject& Row){return !Displays(Row);});
    return SNew(SActionList).Rows(MoveTemp(Choices)).Current(MoveTemp(Current)).Execute(MoveTemp(Execute)).AwaitRows(bAwaitRows);
}

void SetOpenLegendActionListResult(SWidget& Widget, TArray<FObject> Choices, FString Error)
{
    Choices.RemoveAll([](const FObject& Row){return !Displays(Row);});
    static_cast<SActionList&>(Widget).SetResult(MoveTemp(Choices), MoveTemp(Error));
}

bool AOpenLegendPlayer::PickContextAtCursor(const FVector2D& Cursor, FSelectionHit& Hit, bool& bSelf) const
{
    if (!Scene) return false;
    const auto WorldHit = TraceSelection(Cursor);
    FVector Start, Ray;
    bSelf = DeprojectScreenPositionToWorld(Cursor.X,Cursor.Y,Start,Ray)
        && Scene->HitsOwnBody(Start,WorldHit ? ToScene(WorldHit->Position) : Start+Ray*HitResultTraceDistance);
    if (!bSelf && (!WorldHit || (WorldHit->Contact.IsEmpty() && WorldHit->Surface.IsEmpty()))) return false;
    Hit = bSelf ? FSelectionHit{} : *WorldHit;
    return true;
}

void AOpenLegendPlayer::OpenContextAtCursor(const FVector2D& Cursor, const FVector2D& At)
{
    if (!Session() || !Steering.CanControl() || !Hud || !Scene) return;
    FSelectionHit Hit;
    bool bSelf = false;
    if (!PickContextAtCursor(Cursor, Hit, bSelf)) return;
    ClearSelection(true);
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
    FMenuBuilder Menu(true,nullptr,nullptr,false,&QuickMenuStyle(),false);
    const FString Selected = Target;
    int32 Remaining = 4;
    if (bSelfContext)
    {
        AddQuickUtility(Menu,Valid,TEXT("Speak"), [Weak] { if (Weak.IsValid()) Weak->OpenWorldComposer(false); },Visible(TEXT("Speak")));
        --Remaining;
    }
    AddQuickUtility(Menu,Valid,TEXT("Act"),[Weak,Selected]{if (Weak.IsValid()) Weak->OpenWorldComposer(true,Selected);},Visible(TEXT("Act")));
    if (const auto Subject = Scene ? Scene->CurrentContact(Selected) : nullptr)
    {
        const auto Storage = Object(Subject,TEXT("storage"));
        double Revision;
        if (Number(Storage,TEXT("revision"),Revision))
        {
            const FString Label = TEXT("Open ") + String(Subject,TEXT("name"));
            AddQuickUtility(Menu,Valid,Label,[Weak,Selected]{
                auto* Player = Weak.Get();
                if (Player && Player->ReadingPanel && Player->ShowMenu(EOpenLegendMenuPage::Character))
                    OpenOpenLegendStorage(*Player->ReadingPanel,Selected);
            },Visible(Label));
            --Remaining;
        }
        const auto TradeTitle = String(Object(Object(Subject,TEXT("trade")),TEXT("labels")),TEXT("title"));
        if (!TradeTitle.IsEmpty())
        {
            AddQuickUtility(Menu,Valid,TradeTitle,[Weak,Selected]{ if (auto* Player=Weak.Get()) Player->OpenTrade(Selected); },Visible(TradeTitle));
            --Remaining;
        }
        AddQuickUtility(Menu,Valid,TEXT("Look closer"),[Weak,Selected]{if (Weak.IsValid()) Weak->OpenOffers(Selected);},Visible(TEXT("Look closer")));
        --Remaining;
        bool Focus=false;
        if (Subject->TryGetBoolField(TEXT("attentionPreference"),Focus))
        {
            const FString Label = Focus ? TEXT("Stop focusing here") : TEXT("Focus here");
            Menu.AddMenuEntry(Words(Label),FText(),FSlateIcon(),
                FUIAction(FExecuteAction::CreateLambda([Weak,Selected,Focus,Generation] {
                    auto* P=Weak.Get(); if (!P || !P->OffersAreCurrent(Generation)) return;
                    auto Body=MakeShared<FJsonObject>();
                    if (Focus) Body->SetField(TEXT("targetId"),MakeShared<FJsonValueNull>());
                    else Body->SetStringField(TEXT("targetId"),Selected);
                    P->Session()->Send(TEXT("/api/attention"),Body,[Weak,Generation](int32,FObject Reply) {
                        if (auto* P=Weak.Get(); P && P->SelectionGeneration==Generation) P->ShowOutcome(String(Reply,TEXT("message")));
                    });
                }),FCanExecuteAction::CreateLambda([Weak,Valid] {
                    return Valid() && !Bool(Object(Weak->Session()->GetView(),TEXT("clock")),TEXT("paused"));
                })),NAME_None,EUserInterfaceActionType::Button,NAME_None,{},Visible(Label));
            --Remaining;
        }
    }
    Query->WaitingSince = FPlatformTime::Seconds();
    const auto Panel = SNew(SMenuReadRegion).WaitingSince_Lambda([Query] { return Query->WaitingSince; });
    TSharedPtr<SEditableTextBox> Search;
    auto Contents = SNew(SBox).MinDesiredWidth(210)[SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(4,4,4,6)[
            SAssignNew(Search,SEditableTextBox).Style(&FMenuStyle::Get().Field)
            .HintText(Words(TEXT("Search actions…")))
            .AccessibleText(Words(TEXT("Search actions")))
            .OnTextChanged_Lambda([Query](const FText& Text) { Query->Update(Text); })
            .OnKeyDownHandler(FOnKeyDown::CreateLambda([Weak](const FGeometry&, const FKeyEvent& Event) {
                auto* Player = Weak.Get();
                if (!Player || Event.GetKey() != EKeys::Escape) return FReply::Unhandled();
                if (auto Popup = Player->ContextPopup.Pin()) Popup->Dismiss();
                const auto* World = Player->GetWorld();
                const auto* Client = World ? World->GetGameViewport() : nullptr;
                const auto Viewport = Client ? Client->GetGameViewportWidget() : nullptr;
                return Viewport ? FReply::Handled().SetUserFocus(Viewport.ToSharedRef()) : FReply::Handled();
            }))]
        + SVerticalBox::Slot().AutoHeight()[Menu.MakeWidget()]
        + SVerticalBox::Slot().AutoHeight()[Panel]];
    ContextPopup = FSlateApplication::Get().PushMenu(Hud.ToSharedRef(),FWidgetPath(),
        SNew(SJadePane).Padding(6)[Contents], At, FPopupTransitionEffect(FPopupTransitionEffect::ContextMenu),true,FVector2D::ZeroVector,EPopupMethod::UseCurrentWindow);
    if (!ContextPopup.IsValid()) return;
    FSlateApplication::Get().SetKeyboardFocus(Search, EFocusCause::SetDirectly);
    ContextPopup.Pin()->GetOnMenuDismissed().AddWeakLambda(this,[this](TSharedRef<IMenu> Dismissed)
    {
        if (ContextPopup.Pin() != Dismissed) return;
        ContextPopup.Reset();
        ContextContent.Reset();
        // Slate clears focus after removing an in-window popup. Give the
        // active player back keyboard input unless the destination took it.
        if (auto* World=GetWorld()) World->GetTimerManager().SetTimerForNextTick(
            FTimerDelegate::CreateWeakLambda(this,[this]
        {
            auto& Slate=FSlateApplication::Get();
            if (bWasActive && !bComposerOpen &&
                !Slate.AnyMenusVisible() && !Slate.GetKeyboardFocusedWidget())
                Slate.SetAllUserFocusToGameViewport();
        }));
    });
    ContextContent = Panel;
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck)
    {
        PointerCheck->Pixel=Cursor; PointerCheck->Screen=At; PointerCheck->Hit=Hit; PointerCheck->bSelf=bSelf;
        PointerCheck->Timeline=SelectedTimeline; PointerCheck->Scope=SelectionScope;
        PointerCheck->bLoaded=false; PointerCheck->bDisplayed=false; ++PointerCheck->Menus;
        PointerCheck->bClickOnlyOpenedMenu = PointerCheck->Commands == PointerCheck->CommandsOnPress
            && OrbitAngles.Equals(FVector2D(LookYaw,LookPitch),.0001);
    }
#endif
    UE_LOG(LogOpenLegendPointer,Verbose,TEXT("Right click opened the %s context menu"), bSelfContext ? TEXT("player") : bGroundContext ? TEXT("ground") : TEXT("subject"));
    if (!Session()->Send(TEXT("/api/actions"),Context,[Weak,Generation,Remaining,Query](int32 Status,FObject Result)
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
    FMenuBuilder Menu(true,nullptr,nullptr,false,&QuickMenuStyle(),false);
    const auto Entry = [Weak,CanAct](FMenuBuilder& TargetMenu,const FObject& Row)
    {
        const FString Label = String(Row,TEXT("label")), Detail = Help(Row);
        TargetMenu.AddMenuEntry(Words(Label),Words(Detail),FSlateIcon(),
            FUIAction(FExecuteAction::CreateLambda([Weak,CanAct,Row]{if (CanAct()) Weak->RunWorldChoice(Row);}),
                FCanExecuteAction::CreateLambda([CanAct,Row]{return Bool(Row,TEXT("enabled")) && CanAct();})));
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
        Entry(Menu,*Talk);
        Shown.Add(String(*Talk,TEXT("id")));
        --Remaining;
    }
    const auto Primary = String(Catalogue,TEXT("defaultActionId"));
    auto AddImmediate = [&](const FObject& Row){
        const FString Id=String(Row,TEXT("id"));
        if (Remaining > 0 && Bool(Row,TEXT("enabled")) && !WasShown(Id))
        { Entry(Menu,Row); Shown.Add(Id); --Remaining; }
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
        if (!Bool(Row,TEXT("enabled")) || WasShown(String(Row,TEXT("id")))) continue;
        const FString Key = String(Row,TEXT("category"));
        if (!Groups.Contains(Key)) CategoryOrder.Add(Key);
        Groups.FindOrAdd(Key).Add(Row);
    }
    for (const auto& Key : CategoryOrder)
    {
        const auto& Group=Groups.FindChecked(Key);
        if (Group.Num()==1) Entry(Menu,Group[0]);
        else Menu.AddSubMenu(Words(Key),FText(),FNewMenuDelegate::CreateLambda([Group,Entry](FMenuBuilder& Sub)
        {Sub.SetStyle(&QuickMenuStyle(),TEXT("Menu")); for (const auto& Row : Group) Entry(Sub,Row);}));
    }
    auto Results = SNew(SActionList).Rows(All).Current(CanAct).OwnSearchField(false)
        .Execute([Weak](FObject Row) {
            if (auto* Player=Weak.Get())
            {
                if (auto Popup=Player->ContextPopup.Pin()) Popup->Dismiss();
                Player->RunWorldChoice(Row);
            }
        });
    Query->Results = Results;
    if (!Query->Filter.IsEmpty()) Results->SetFilter(Query->Filter);
    FMenuBuilder Footer(true,nullptr,nullptr,false,&QuickMenuStyle(),false);
    AddQuickUtility(Footer,Valid,TEXT("All actions"),[Weak,All,Valid,CanAct] {
        auto* Self=Weak.Get(); if (!Self || !Valid()) return;
        if (!Self->ShowMenu(EOpenLegendMenuPage::Actions)) return;
        Self->Choices->ClearChildren();
        Self->Choices->AddSlot().AutoHeight()[MakeOpenLegendActionList(All,CanAct,[Weak](FObject Row) {
            if (auto* Owner=Weak.Get()) Owner->RunWorldChoice(Row);
        })];
    });
    Panel->SetContent(SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SOverlay)
            + SOverlay::Slot()[SNew(SBox).MaxDesiredHeight(225)
                .Visibility_Lambda([Query] { return Query->Filter.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed; })[
                    SNew(SScrollBox).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)
                    + SScrollBox::Slot()[Menu.MakeWidget()]]]
            + SOverlay::Slot()[SNew(SBox)
                .Visibility_Lambda([Query] { return Query->Filter.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible; })[Results]]]
        + SVerticalBox::Slot().AutoHeight()[Footer.MakeWidget()]);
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


void AOpenLegendPlayer::OpenTrade(const FString& Contact)
{
    const auto Body = Scene ? Scene->CurrentContact(Contact) : nullptr;
    if (!Body || !Object(Body,TEXT("trade")) || !TradePanel || !Steering.CanControl()) return;
    OpenOffers(Contact);
    if (MenuPage == EOpenLegendMenuPage::Actions && SameWireText(Target,Contact))
        OpenOpenLegendTrade(*TradePanel);
}
