#include "OpenLegendPlayer.h"
#include "OpenLegendGlass.h"
#include "OpenLegendArt.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendCrafting.h"
#include "OpenLegendWorldHud.h"
#include "OpenLegendSettings.h"
#include "OpenLegendCheckpoints.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendMap.h"
#include "OpenLegendNotes.h"
#include "OpenLegendPlaces.h"
#include "OpenLegendReading.h"
#include "OpenLegendScene.h"
#include "OpenLegendTrade.h"
#include "Algo/Find.h"
#include "Brushes/SlateImageBrush.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "Misc/ConfigCacheIni.h"
#include "Styling/CoreStyle.h"
#include "Types/NavigationMetaData.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SInputKeySelector.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

namespace
{
    using EMenu = EOpenLegendMenuPage;
    struct FGameDestination
    {
        EMenu Page;
        const TCHAR* Label;
        const TCHAR* Icon;
        const TCHAR* Shortcut;
    };
    const FGameDestination GameDestinations[] = {
        {EMenu::Character, TEXT("Character"), TEXT("ui-character"), TEXT("C")},
        {EMenu::Skills, TEXT("Skills"), TEXT("ui-skills"), nullptr},
        {EMenu::Journal, TEXT("Journal"), TEXT("ui-journal"), TEXT("J")},
        {EMenu::Map, TEXT("Map"), TEXT("ui-map"), TEXT("M")},
        {EMenu::Crafting, TEXT("Crafting"), TEXT("ui-crafting"), TEXT("K")},
    };

    bool IsRecord(EMenu Page)
    {
        return Page == EMenu::Inventory || Page == EMenu::Notes || Page == EMenu::Events
            || Algo::FindBy(GameDestinations, Page, &FGameDestination::Page) != nullptr;
    }

    TSharedRef<SWidget> WorkspaceTab(const FGameDestination& Destination, FOnClicked Open, TAttribute<bool> Selected)
    {
        const auto& Style = FMenuStyle::Get();
        const auto* Silver = Style.Icon(Destination.Icon);
        const auto* Gold = Style.Icon(Destination.Icon, true);
        const FText Label = FText::FromString(Destination.Label);
        auto Row = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                SNew(SImage).Image_Lambda([Selected, Silver, Gold] { return Selected.Get() ? Gold : Silver; })]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8,0,0,0)[
                SNew(STextBlock).Font(Style.Body(11)).ColorAndOpacity_Lambda([Selected, &Style]
                    { return Selected.Get() ? Style.Gold : Style.Ink; }).Text(Label)];
        if (Destination.Shortcut)
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8,0,0,0)[
                SNew(SBox).WidthOverride(20).HeightOverride(20)[
                    SNew(SBorder).BorderImage(&Style.Well).Padding(0).HAlign(HAlign_Center).VAlign(VAlign_Center)[
                        SNew(STextBlock).Font(Style.Body(9)).ColorAndOpacity(Style.Muted)
                            .Text(FText::FromString(Destination.Shortcut))]]];
        return SNew(SBox).HeightOverride(40)[SNew(SOverlay)
            + SOverlay::Slot()[SNew(SButton).ButtonStyle(&Style.Quiet).ContentPadding(FMargin(12,0))
                .VAlign(VAlign_Center).AccessibleText(Label).OnClicked(Open)[Row]]
            + SOverlay::Slot().VAlign(VAlign_Bottom).Padding(8,0)[
                SNew(SBox).HeightOverride(2).Visibility_Lambda([Selected]
                    { return Selected.Get() ? EVisibility::HitTestInvisible : EVisibility::Hidden; })[
                    SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(Style.Gold)]]];
    }

    TSharedRef<SButton> GameButton(const TCHAR* Label, const TCHAR* Icon, FOnClicked Click,
        bool bIconOnly = false, TAttribute<bool> Selected = false)
    {
        const auto& Style = FMenuStyle::Get();
        const FText Name = FText::FromString(Label);
        const auto* Silver = Style.Icon(Icon);
        const auto* Gold = Style.Icon(Icon, true);
        const bool bHasArt = (bIconOnly || Selected.IsBound()) && Silver->DrawAs != ESlateBrushDrawType::NoDrawType;
        auto Row = SNew(SHorizontalBox);
        if (bHasArt)
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center)[
                SNew(SImage).Image_Lambda([Silver, Gold, Selected] { return Selected.Get() ? Gold : Silver; })];
        if (!bIconOnly || !bHasArt)
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(bHasArt ? 6.f : 0.f, 0.f)[
                SNew(STextBlock).TextStyle(&Style.Label).Text(Name)];
        auto Result = SNew(SMenuToggleButton).ButtonStyle(bIconOnly || Selected.IsBound() ? &Style.Tile : &Style.Button).HAlign(HAlign_Center)
            .AccessibleText(Name).ToolTip(MakeJadeToolTip(Name)).ContentPadding(bIconOnly ? FMargin(7) : FMargin(9, 5))
            .OnClicked(Click)[Row];
        Result->SetAppearPressed(Selected);
        return Result;
    }
}

bool AOpenLegendPlayer::ShowMenu(EOpenLegendMenuPage Page)
{
    if (!Session() || (Page != EMenu::Closed && (!bHasPresentedWorld || !Session()->GetView()))) return false;
    if (MenuPage == Page && Page != EMenu::Map && Page != EMenu::Notes) return true;
    if ((MenuPage == EMenu::Checkpoints || MenuPage == EMenu::Restart)
        && !SetOpenLegendCheckpointsOpen(*CheckpointsPanel, false)) return false;
    if (!SetOpenLegendReadingPage(*ReadingPanel, Page)) return false;
    if ((Page == EMenu::Checkpoints || Page == EMenu::Restart)
        && !SetOpenLegendCheckpointsOpen(*CheckpointsPanel, true, Page == EMenu::Restart)) return false;
    if (Page != EMenu::Closed && bComposerOpen) CloseWorldComposer();
    SetOpenLegendCraftingOpen(*CraftingPanel, Page == EMenu::Crafting);
    ReleaseInput();
    const EMenu PreviousPage=MenuPage;
    MenuPage = Page;
    bPickingBuildSite = false;
    ++AllowanceRequest;
    if (Page == EMenu::Allowance) ReadAllowance();
    if (Page == EMenu::Building) ReadBuildChoices();
    else ++BuildRequest;
    if (SettingsPanel && (Page==EMenu::Settings || Page==EMenu::Controls))
        SetOpenLegendSettingsPage(*SettingsPanel,Page==EMenu::Controls);
    RestoreMenuFocus(PreviousPage,Page);
    if (Page == EMenu::Crafting) FocusOpenLegendCraftingSearch(*CraftingPanel);
    return true;
}

void AOpenLegendPlayer::ReadAllowance()
{
    const uint64 Request = ++AllowanceRequest;
    const auto View = Session()->GetView();
    const auto Id = String(Object(View, TEXT("player")), TEXT("id"));
    const auto Scope = String(Object(View, TEXT("access")), TEXT("scope"));
    AllowanceText = TEXT("Reading allowance…");
    TWeakObjectPtr<AOpenLegendPlayer> Weak(this);
    Session()->Read(TEXT("/api/ai/usage"), [Weak, Request, Id, Scope](int32 Code, FObject Result)
    {
        auto* P = Weak.Get();
        if (!P || !P->Session() || Request != P->AllowanceRequest || P->MenuPage != EMenu::Allowance) return;
        const auto Now = P->Session()->GetView();
        if (!Now || !Scope.Equals(String(Object(Now, TEXT("access")), TEXT("scope")), ESearchCase::CaseSensitive)
            || !Id.Equals(String(Object(Now, TEXT("player")), TEXT("id")), ESearchCase::CaseSensitive)) return;
        const auto Ai = Object(Now, TEXT("ai"));
        const auto Budget = Object(Result, TEXT("budget"));
        if (Code != 200 || !Budget) { P->AllowanceText = TEXT("Allowance could not be read."); return; }
        if (!Bool(Ai, TEXT("llmConfigured")) || NumberOr(Ai, TEXT("allowanceLimitUsd"), 0) <= 0)
        { P->AllowanceText = TEXT("AI is unavailable. Check the local server’s AI setup and allowance."); return; }
        const double Spent = NumberOr(Budget, TEXT("spentUsd"), 0), Reserved = NumberOr(Budget, TEXT("reservedUsd"), 0);
        P->AllowanceText = FString::Printf(TEXT("$%.2f remaining · %s"),
            FMath::Max(0., NumberOr(Ai, TEXT("allowanceLimitUsd"), 0) - Spent - Reserved), *String(Budget, TEXT("period")));
    });
}

void AOpenLegendPlayer::UpdateDeathNotice(const FObject& View)
{
    const auto Player = Object(View, TEXT("player"));
    const auto Death = Object(Player, TEXT("death"));
    const auto Notice = Death ? Death : Object(Player, TEXT("downed"));
    const auto Milestones = View ? View->TryGetField(TEXT("milestones")) : nullptr;
    if (MilestoneRows != Milestones)
    {
        MilestoneRows = Milestones;
        TArray<FString> Lines;
        for (const auto& Entry : Array(View, TEXT("milestones")))
        {
            const auto Row = Record(Entry);
            Lines.Add(String(Row, TEXT("label")) + (Bool(Row, TEXT("done")) ? TEXT(" · Reached") : TEXT(" · Possible beginning")));
        }
        Opportunities = FText::FromString(FString::Join(Lines, TEXT("\n")));
    }
    ReturnAfterDeath.Reset();
    if (!Notice)
    {
        DeathShown.Reset();
        DeathMessage = FText::GetEmpty();
        DeathPossessions = FText::GetEmpty();
        return;
    }
    for (const auto& Value : Array(Player, TEXT("controls")))
    {
        const auto Option = Record(Value);
        if (String(Object(Option, TEXT("command")), TEXT("type")) == TEXT("respawn"))
        {
            ReturnAfterDeath = Option;
            break;
        }
    }
    if (Notice == DeathShown.Pin()) return;
    DeathShown = Notice;
    DeathMessage = FText::FromString(String(Notice, TEXT("message")));
    if (!Death)
    {
        DeathPossessions = FText::GetEmpty();
        return;
    }
    const auto Possessions = [&Death](const TCHAR* Label, const TCHAR* Field)
    {
        TArray<FString> Items;
        for (const auto& Entry : Array(Death, Field))
        {
            const auto Item = Record(Entry);
            Items.Add(FText::AsNumber(NumberOr(Item, TEXT("quantity"), 0)).ToString() + TEXT(" ") + String(Item, TEXT("name")));
        }
        return String(Death, Label) + TEXT(": ") + (Items.IsEmpty() ? FString(TEXT("—")) : FString::Join(Items, TEXT(", ")));
    };
    DeathPossessions = FText::FromString(Possessions(TEXT("retainedLabel"), TEXT("retained"))
        + TEXT("\n") + Possessions(TEXT("lostLabel"), TEXT("left")));
}

void AOpenLegendPlayer::BuildHud()
{
    RefreshSystemGlassMotion();
    const auto& Style = FMenuStyle::Get();
    const auto Button = [&Style](const TCHAR* Name, FOnClicked Click)
    {
        return SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(Name)).OnClicked(Click);
    };
    const auto Weak = TWeakObjectPtr(this);
    const auto CanSubmit = [Weak]
    {
        const auto* Player = Weak.Get();
        return Player && Player->CanSubmitCommand();
    };
    const auto Submit = [Weak](TSharedPtr<FJsonObject> Command)
    {
        if (auto* Player = Weak.Get()) Player->SubmitCommand(MoveTemp(Command));
    };
    const auto Inspect = [Weak]
    {
        if (auto* Player = Weak.Get())
            Player->ReleaseInput();
    };
    auto* Owner = Session();
    const auto SelectedContact = [Weak]
    {
        const auto* Player = Weak.Get();
        return Player && Player->Scene && Player->Steering.CanControl()
            ? Player->Scene->CurrentContact(Player->Target) : nullptr;
    };
    TradePanel = Owner ? MakeOpenLegendTrade(*Owner, {SelectedContact, CanSubmit, Submit, Inspect, [Weak, SelectedContact]
        {
            if (auto* P = Weak.Get(); P && Bool(SelectedContact(), TEXT("canTalk")))
                P->OpenWorldComposer(false, P->Target);
        }})
        : SNullWidget::NullWidget;
    NicknamePanel = Owner ? MakeOpenLegendNickname(*Owner, SelectedContact, Inspect)
        : SNullWidget::NullWidget;
    NotesPanel = Owner ? MakeOpenLegendNotes(*Owner, Inspect) : SNullWidget::NullWidget;
    const auto InitialPlaces = MakeShared<FInitialKnownPlaces>();
    PlacesPanel = Owner ? MakeOpenLegendPlaces(*Owner, InitialPlaces, Inspect, CanSubmit, Submit) : SNullWidget::NullWidget;
    ReadingPanel = Owner ? MakeOpenLegendReading(*Owner, CanSubmit, Submit, NotesPanel.ToSharedRef(), PlacesPanel.ToSharedRef())
        : SNullWidget::NullWidget;
    CraftingPanel = Owner ? MakeOpenLegendCrafting(*Owner, CanSubmit, Submit,
        FSimpleDelegate::CreateWeakLambda(this, [this] { ShowMenu(EMenu::Closed); })) : SNullWidget::NullWidget;
    CheckpointsPanel = Owner ? MakeOpenLegendCheckpoints(*Owner) : SNullWidget::NullWidget;
    if (Owner)
        SetOpenLegendReaderTrade(*ReadingPanel, [Weak](const FString& Id) { if (auto* P = Weak.Get()) P->OpenTrade(Id); });
    Attack = MakeShared<FOpenLegendAttack>(
        [Weak](TSharedPtr<FJsonObject> Command, const FString& Id)
        {
            auto* Player = Weak.Get();
            return Player && Player->SubmitCommand(MoveTemp(Command), Id);
        },
        CanSubmit,
        [Weak]
        {
            if (auto* Player = Weak.Get())
            {
                Player->CancelPick();
                Player->bAttackPointerHeld = false;
                Player->ReleaseSteering();
                Player->EndOrbit();
            }
        });
    AttackRenewed = [WeakAttack = TWeakPtr<FOpenLegendAttack>(Attack)](const FObject& Sent, const FObject& Result)
    {
        if (const auto Owner = WeakAttack.Pin()) Owner->AcceptRenewal(Sent, Result);
    };
    const auto AttackPanel = MakeOpenLegendAttackPanel(Attack.ToSharedRef(), [Weak]
    {
        auto* Player = Weak.Get();
        return Player ? Player->SampleAttackAim(true) : TOptional<FOpenLegendAim>{};
    }, AttackReviewPanel, AttackReviewCancel);
    FString SealPath;
    if (GConfig->GetString(TEXT("OpenLegend.Art"), TEXT("MenuSeal"), SealPath, GGameIni))
    {
        // The public application logo also identifies the game menu before sign-in.
        if (auto* Texture = LoadObject<UTexture2D>(nullptr, *SealPath))
            MenuSeal = FSlateImageBrush(Texture, FVector2f(40, 40));
    }
    const auto Interactions = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[
            SNew(STextBlock).TextStyle(&Style.Label).ColorAndOpacity(Style.Muted).AutoWrapText(true)
            .Visibility_Lambda([this] { return MenuPage == EMenu::InView ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
            .Text(NSLOCTEXT("OpenLegend", "InViewIntroduction", "Within your character’s sight. Select a name to look closer."))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 20)[
            SNew(SVerticalBox)
            .Visibility_Lambda([this] { return MenuPage == EMenu::InView && ListedContacts.IsEmpty()
                ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 8)[
                SNew(SImage).Image(Style.Icon(TEXT("ui-inview")))]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
                SNew(STextBlock).Font(Style.Body(14)).ColorAndOpacity(Style.Ink)
                .Text(NSLOCTEXT("OpenLegend", "InViewEmptyTitle", "Nothing else in view"))]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4, 0, 0)[
                SNew(STextBlock).TextStyle(&Style.Label).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                .Justification(ETextJustify::Center)
                .Text(NSLOCTEXT("OpenLegend", "InViewEmptyDetail", "Only currently visible objects appear here."))]]
        + SVerticalBox::Slot().AutoHeight()[
            // Keep Trade and Rename under the pointer while a contact's actions arrive.
            SNew(SBox).Visibility_Lambda([this] { return MenuPage == EMenu::InView && ListedContacts.IsEmpty()
                ? EVisibility::Collapsed : EVisibility::Visible; })
            .MaxDesiredHeight_Lambda([this] { return MenuPage == EMenu::InView ? FOptionalSize() : FOptionalSize(190.f); })
            .HeightOverride_Lambda([this]
            { return MenuPage == EMenu::Actions && !Target.IsEmpty() ? FOptionalSize(190.f) : FOptionalSize(); })[
                SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar).ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                + SScrollBox::Slot()[SAssignNew(Choices, SVerticalBox)]]]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SBox).Visibility_Lambda([this] { return Target.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible; })[
                NicknamePanel.ToSharedRef()]]
        + SVerticalBox::Slot().AutoHeight()[TradePanel.ToSharedRef()];

    const auto Go = [this](EMenu Page)
    {
        return FOnClicked::CreateWeakLambda(this, [this, Page]
        {
            ShowMenu(Page);
            return FReply::Handled();
        });
    };
    const auto VisibleWhen = [this](EMenu Page)
    {
        return TAttribute<EVisibility>::CreateLambda([this, Page]
        { return MenuPage == Page ? EVisibility::Visible : EVisibility::Collapsed; });
    };
    const auto WorldView = [Weak]() -> FObject
    {
        const auto* Player = Weak.Get();
        const auto* Connection = Player ? Player->Session() : nullptr;
        return Connection ? Connection->GetView() : nullptr;
    };
    const auto Name = [WorldView](const TCHAR* OwnerName, const TCHAR* Field)
    {
        return String(Object(WorldView(), OwnerName), Field);
    };
    const auto Which = [this](EMenu Page)
    {
        return TAttribute<bool>::CreateLambda([this, Page] { return MenuPage == Page; });
    };
    const auto PageTitle = [this]
    {
        if (auto* Dest = Algo::FindBy(GameDestinations, MenuPage, &FGameDestination::Page))
            return FText::FromString(Dest->Label);
        if (MenuPage == EMenu::Actions && !TargetName.IsEmpty()) return FText::FromString(TargetName);
        if (MenuPage == EMenu::Events || MenuPage == EMenu::Notes) return FText::FromString(TEXT("Journal"));
        if (MenuPage == EMenu::Inventory) return FText::FromString(TEXT("Character"));
        if (MenuPage == EMenu::Checkpoints) return FText::FromString(TEXT("Checkpoints"));
        if (MenuPage == EMenu::Restart) return FText::FromString(TEXT("Restart scenario"));
        if (MenuPage == EMenu::Settings) return FText::FromString(TEXT("Settings & help"));
        if (MenuPage == EMenu::Allowance) return FText::FromString(TEXT("Intelligence & allowance"));
        if (MenuPage == EMenu::Building) return FText::FromString(TEXT("Building"));
        return FText::FromString(MenuPage == EMenu::Controls ? TEXT("Controls")
            : MenuPage == EMenu::InView ? TEXT("In view") : TEXT("Actions"));
    };
    const auto Heading = [&Style](const TCHAR* Label)
    {
        return SNew(STextBlock).Text(FText::FromString(Label)).Font(Style.Body(10)).ColorAndOpacity(Style.Muted);
    };
    const auto Paused = [WorldView] { return Bool(Object(WorldView(), TEXT("clock")), TEXT("paused")); };
    const auto InView = FOnClicked::CreateWeakLambda(this, [this] { BrowseContacts(); return FReply::Handled(); });
    const auto Actions = FOnClicked::CreateWeakLambda(this, [this] { BrowseActions(); return FReply::Handled(); });
    const auto CanAct = TAttribute<bool>::CreateLambda([this] { return Steering.CanControl(); });
    const auto InViewButton = GameButton(TEXT("In view"), TEXT("ui-inview"), InView);
    InViewButton->SetEnabled(CanAct);
    const auto ActionsButton = GameButton(TEXT("All actions"), TEXT("ui-act"), Actions);
    ActionsButton->SetEnabled(CanAct);
    const auto Seal = [this]()
    {
        return SNew(SImage).Image(&MenuSeal)
            .Visibility(MenuSeal.GetResourceObject() ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
    };
    const auto Tabs = SNew(SWrapBox).UseAllottedSize(true).HAlign(HAlign_Center).InnerSlotPadding(FVector2D(4, 4));
    for (const auto& Dest : GameDestinations)
    {
        const auto Selected = TAttribute<bool>::CreateLambda([this, Page = Dest.Page]
        {
            if (MenuPage == EMenu::Events || MenuPage == EMenu::Notes) return Page == EMenu::Journal;
            if (MenuPage == EMenu::Inventory) return Page == EMenu::Character;
            return Page == MenuPage;
        });
        Tabs->AddSlot()[WorkspaceTab(Dest, Go(Dest.Page), Selected)];
    }

    auto Wordmark = Style.Title(18);
    Wordmark.LetterSpacing = 160;
    const auto PauseLabel = TAttribute<FText>::CreateLambda([Paused]
        { return FText::FromString(Paused() ? TEXT("Resume") : TEXT("Pause")); });
    const auto GameMenu = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0,9,0,1)[Seal()]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 5)[
            SNew(STextBlock).Font(Wordmark).ColorAndOpacity(Style.Ink).Text(FText::FromString(TEXT("OPEN LEGEND")))]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
            SNew(STextBlock).Font(Style.Body(11)).ColorAndOpacity(Style.Ink).Text_Lambda([Name] { return FText::FromString(Name(TEXT("presentation"), TEXT("worldName"))); })]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 18, 0, 23)[
            SNew(STextBlock).Font(Style.Body(10)).ColorAndOpacity(Style.Muted).Text_Lambda([Name]
            {
                const FString Actor = Name(TEXT("player"), TEXT("name"));
                return Actor.IsEmpty() ? FText::GetEmpty() : FText::FromString(TEXT("Playing as ") + Actor);
            })]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SButton).ButtonStyle(&Style.Primary).TextStyle(&Style.Label).HAlign(HAlign_Center)
            .ContentPadding(FMargin(12, 6)).Text(FText::FromString(TEXT("Back to the world"))).OnClicked(Go(EMenu::Closed))]
        + SVerticalBox::Slot().AutoHeight().Padding(18, 30, 8, 10)[Heading(TEXT("YOUR GAME"))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[
            SNew(SHorizontalBox) + SHorizontalBox::Slot().AutoWidth()[
                SNew(SButton).ButtonStyle(&Style.Tile).IsEnabled(CanAct)
                .Visibility_Lambda([WorldView] { return Bool(Object(WorldView(), TEXT("access")), TEXT("canPauseWorld"))
                    ? EVisibility::Visible : EVisibility::Collapsed; })
                .AccessibleText(PauseLabel).ToolTip(MakeJadeToolTip(PauseLabel))
                .OnClicked_Lambda([this] { TogglePause(); return FReply::Handled(); })[
                    SNew(SImage).Image_Lambda([Paused, Resume = Style.Icon(TEXT("ui-play")), Pause = Style.Icon(TEXT("ui-pause"))]
                    { return Paused() ? Resume : Pause; })]]]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[InViewButton]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[ActionsButton]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 12)[
            SNew(STextBlock).Font(Style.Body(11)).ColorAndOpacity(Style.Muted).WrapTextAt(270.f)
                .Text_Lambda([Name] { return FText::FromString(Name(TEXT("persistence"), TEXT("message"))); })]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[
            SNew(SBox).Visibility_Lambda([WorldView] { return Bool(Object(WorldView(), TEXT("access")), TEXT("canManageSaves"))
                ? EVisibility::Visible : EVisibility::Collapsed; })[GameButton(TEXT("Checkpoints"), TEXT("ui-checkpoints"), Go(EMenu::Checkpoints))]]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[
            SNew(SBox).Visibility_Lambda([WorldView] { return Bool(Object(WorldView(), TEXT("checkpoint")), TEXT("canRestart"))
                ? EVisibility::Visible : EVisibility::Collapsed; })[
                GameButton(TEXT("Restart scenario"), TEXT("ui-checkpoints"), Go(EMenu::Restart))]]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[GameButton(TEXT("Intelligence & allowance"), TEXT("ui-help"), Go(EMenu::Allowance))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 12)[SNew(STextBlock).WrapTextAt(270.f).TextStyle(&Style.Label)
            .Text_Lambda([WorldView] { return IsInstalledArtRelease(Object(WorldView(), TEXT("presentationRelease")))
                ? FText::FromString(TEXT("The artwork installed with this game is selected.")) : FText::GetEmpty(); })]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[GameButton(TEXT("Settings & help"), TEXT("ui-settings"), Go(EMenu::Settings))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[GameButton(TEXT("Controls"), TEXT("ui-settings"), Go(EMenu::Controls))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
            .HAlign(HAlign_Left).IsEnabled(false).Text(FText::FromString(TEXT("Encyclopedia")))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[SNew(STextBlock).TextStyle(&Style.Label)
            .ColorAndOpacity(Style.Muted).Text(FText::FromString(TEXT("Not available yet.")))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 12, 0, 2)[Heading(TEXT("WORLD OPPORTUNITIES"))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 4)[SNew(STextBlock).WrapTextAt(270.f).TextStyle(&Style.Label)
            .Text_Lambda([this] { return Opportunities; })]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 12, 0, 2)[
            SNew(SBox).Visibility_Lambda([WorldView]
            { return Bool(Object(WorldView(), TEXT("access")), TEXT("controlling")) ? EVisibility::Collapsed : EVisibility::Visible; })[
                Button(TEXT("Take control"), FOnClicked::CreateWeakLambda(this, [this]
                { if (Session()) Session()->AcquireControl(true); return FReply::Handled(); }))]]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 3)[
            GameButton(TEXT("Sign out"), TEXT("ui-log-out"), FOnClicked::CreateWeakLambda(this, [this]
            { FinishReceipt(); if (Session()) Session()->SignOut(); return FReply::Handled(); }))];

    const auto CameraControls = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[BuildCameraTools()]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[Heading(TEXT("Camera"))]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()[Button(TEXT("Follow"), FOnClicked::CreateWeakLambda(this, [this]
            { SelectCamera(ECamera::Follow); return FReply::Handled(); }))]
            + SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[Button(TEXT("Elevated"), FOnClicked::CreateWeakLambda(this, [this]
            { SelectCamera(ECamera::Elevated); return FReply::Handled(); }))]
            + SHorizontalBox::Slot().AutoWidth()[Button(TEXT("Shoulder"), FOnClicked::CreateWeakLambda(this, [this]
            { SelectCamera(ECamera::Shoulder); return FReply::Handled(); }))]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8)[
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[
                SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Switch camera")))]
            + SHorizontalBox::Slot().AutoWidth()[
                SAssignNew(CameraBinding, SInputKeySelector).ButtonStyle(&Style.Button)
                .SelectedKey(FInputChord(CameraCycleKey)).AllowModifierKeys(false)
                .OnIsSelectingKeyChanged_Lambda([this] { if (CameraBinding->GetIsSelectingKey()) ReleaseInput(); })
                .OnKeySelected(SInputKeySelector::FOnKeySelected::CreateUObject(this, &AOpenLegendPlayer::SetCameraBinding))]]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
            .Text_Lambda([this] { return FText::FromString(bShowSight ? TEXT("Hide sight guide") : TEXT("Show sight guide")); })
            .OnClicked_Lambda([this] { bShowSight = !bShowSight; if (Scene) Scene->SetSightGuide(bShowSight); return FReply::Handled(); })]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
            .Text_Lambda([this] { return FText::FromString(bShowHearing ? TEXT("Hide hearing guide") : TEXT("Show hearing guide")); })
            .ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Show the approximate ranges for clear words, partial speech and faint sound."))))
            .OnClicked_Lambda([this] { bShowHearing = !bShowHearing; if (Scene) Scene->SetHearingGuide(bShowHearing); return FReply::Handled(); })];

    SettingsPanel = Owner ? MakeOpenLegendSettings(*Owner,CameraControls,[Weak](const FOpenLegendReveal& Preferences)
    {
        if (auto* Player=Weak.Get(); Player && Player->Scene) Player->Scene->SetRevealPreferences(Preferences);
    }) : SNullWidget::NullWidget;
    const auto WorkspaceSize = [Weak]
    {
        FVector2D Size(1280,800);
        if (auto* Player=Weak.Get())
            if (auto* Viewport=Player->GetWorld()->GetGameViewport()) Viewport->GetViewportSize(Size);
        return Size / OpenLegendHudScale(Size);
    };
    const auto NarrowHotbar = [WorkspaceSize]
    {
        const FVector2D Size = WorkspaceSize();
        return Size.X < 720 || Size.Y <= 600;
    };
    const auto Hotbar = SNew(SWrapBox).HAlign(HAlign_Center).InnerSlotPadding(FVector2D(0, 4))
        .PreferredSize_Lambda([WorkspaceSize] { return FMath::Max(1.f, float(WorkspaceSize().X - 16)); });
    const auto AddHotkey = [&Hotbar](TSharedRef<SWidget> Widget)
    {
        Hotbar->AddSlot().VAlign(VAlign_Center).Padding(2, 0)[Widget];
    };
    const auto GroupDivider = [&Hotbar, &Style, NarrowHotbar]
    {
        Hotbar->AddSlot().VAlign(VAlign_Center).Padding(5, 0)[
            SNew(SBox).WidthOverride(1).HeightOverride(26)
                .Visibility_Lambda([NarrowHotbar] { return NarrowHotbar() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                [SNew(SImage).Image(&Style.Divider)]];
    };
    QuickSlots = Owner ? MakeOpenLegendQuickSlots(*Owner, [Weak](const FString& Item, const FString& Name)
    {
        if (auto* P = Weak.Get(); P && P->ShowMenu(EMenu::Actions))
        {
            P->ClearSelection(true);
            P->TargetName = Name;
            auto Context = MakeShared<FJsonObject>();
            Context->SetStringField(TEXT("itemId"), Item);
            P->RequestOffers(Context);
        }
    }) : SNullWidget::NullWidget;
    // On a short or narrow display the ten slots take their own line, above
    // the action and menu buttons. Each button keeps its normal focus/drag owner.
    AddHotkey(SNew(SBox).HAlign(HAlign_Center).WidthOverride_Lambda([WorkspaceSize]
    {
        const FVector2D Size = WorkspaceSize();
        return Size.X < 720 || Size.Y <= 600 ? FOptionalSize(FMath::Max(1., Size.X - 20.)) : FOptionalSize();
    })[QuickSlots.ToSharedRef()]);
    GroupDivider();
    const auto Composing = [this](EComposerMode Mode)
    {
        return TAttribute<bool>::CreateLambda([this, Mode] { return bComposerOpen && ComposerMode == Mode; });
    };
    AddHotkey(GameButton(TEXT("Speak"), TEXT("ui-speech"), FOnClicked::CreateWeakLambda(this, [this]
        { OpenWorldComposer(false); return FReply::Handled(); }), true, Composing(EComposerMode::Speak)));
    auto Act = GameButton(TEXT("Act"), TEXT("ui-act"), FOnClicked::CreateWeakLambda(this, [this]
        { OpenWorldComposer(true); return FReply::Handled(); }), true, Composing(EComposerMode::Act));
    Act->SetEnabled(CanAct);
    AddHotkey(Act);
    auto Combat = GameButton(TEXT("Combat mode"), TEXT("ui-attack-mode"), FOnClicked::CreateWeakLambda(this, [this]
    {
        if (ShowMenu(EMenu::Closed)) Attack->Toggle();
        return FReply::Handled();
    }), true, TAttribute<bool>::CreateLambda([this] { return Attack && Attack->IsAttackMode(); }));
    Combat->SetEnabled(TAttribute<bool>::CreateLambda([this] { return Attack && Attack->CanToggle(); }));
    AddHotkey(Combat);
    GroupDivider();
    for (const auto& Dest : GameDestinations)
    {
        if (Dest.Page == EMenu::Skills || Dest.Page == EMenu::Map) continue;
        AddHotkey(GameButton(Dest.Label, Dest.Icon, Go(Dest.Page), true, Which(Dest.Page)));
    }
    AddHotkey(GameButton(TEXT("Building"), TEXT("ui-build"), Go(EMenu::Building), true, Which(EMenu::Building)));
    GroupDivider();
    AddHotkey(SNew(SButton).ButtonStyle(&Style.Tile).ContentPadding(2).AccessibleText(FText::FromString(TEXT("Game menu")))
        .ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Game menu (Esc)")))).OnClicked_Lambda([this]
        { ShowMenu(MenuPage == EMenu::Game ? EMenu::Closed : EMenu::Game); return FReply::Handled(); })[
            MenuSeal.GetResourceObject() ? StaticCastSharedRef<SWidget>(Seal()) :
            StaticCastSharedRef<SWidget>(SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Game menu"))))]);


    const auto HotbarClearance = [NarrowHotbar, Bar = TWeakPtr<SWidget>(Hotbar)]
    {
        // Include the bar's padding and lower inset, plus space before the
        // next overlay. The fallback protects the first layout before prepass.
        const auto Slots = Bar.Pin();
        return 36. + FMath::Max(NarrowHotbar() ? 104. : 52., Slots ? Slots->GetDesiredSize().Y : 0.);
    };
    const auto IsDockedTask = [this]
    {
        return MenuPage == EMenu::Settings || MenuPage == EMenu::Controls
            || MenuPage == EMenu::Checkpoints || MenuPage == EMenu::Restart || MenuPage == EMenu::InView;
    };
    const auto TaskMargins = [this, IsDockedTask, NarrowHotbar, HotbarClearance](FVector2D Size)
    {
        const double Bar = HotbarClearance();
        if (IsRecord(MenuPage)) return FMargin(16, 16, 16, Bar);
        if (!IsDockedTask()) return FMargin(16, 0, 16, Bar);
        // Match the right-side task panel below the map. Short windows use the
        // full-width scrolling sheet above the hotbar, as in the browser.
        if (NarrowHotbar())
            return FMargin(8, FMath::Clamp(Size.Y - Bar - 316., 8., 156.), 8, Bar);
        if (MenuPage == EMenu::InView)
        {
            const double Top = FMath::Min(250., Size.Y - Bar - 260.);
            return FMargin(FMath::Max(0., Size.X - 336. - 92.), Top, 92, FMath::Max(Bar, Size.Y - Top - 316.));
        }
        return FMargin(FMath::Max(0., Size.X - 504. - 92.), 250, 92, 168);
    };
    const auto AtEntry = [this] { return !bHasPresentedWorld || !Session() || !Session()->GetView(); };
    const auto InWorld = [AtEntry] { return AtEntry() ? EVisibility::Collapsed : EVisibility::SelfHitTestInvisible; };
    const auto OfferSignIn = [this] { return Session() && Session()->CanSignIn(); };
    const auto SignInCopy = [OfferSignIn] { return OfferSignIn() ? EVisibility::Visible : EVisibility::Collapsed; };
    const auto OpenPage = [this](EMenu Page) { return FSimpleDelegate::CreateWeakLambda(this, [this, Page] { ShowMenu(Page); }); };
    const auto TaskNavigation = MakeShared<FNavigationMetaData>();
    TaskNavigation->SetNavigationWrap(EUINavigation::Next);
    TaskNavigation->SetNavigationWrap(EUINavigation::Previous);
    for (auto Navigation : {EUINavigation::Left, EUINavigation::Right, EUINavigation::Up, EUINavigation::Down})
        TaskNavigation->SetNavigationStop(Navigation);
    const auto Content = SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
        + SOverlay::Slot()[SNew(SBox).Visibility_Lambda(InWorld)[
            Scene ? MakeOpenLegendBodyHealthHud(*this, *Scene) : SNullWidget::NullWidget]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(24)[
            SNew(SBox).Visibility_Lambda(InWorld)[Owner ? MakeOpenLegendMapCorner(*Owner, OpenPage(EMenu::Map), InitialPlaces) : SNullWidget::NullWidget]]
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(24)[
            SNew(SBox).Visibility_Lambda(InWorld)[Owner ? MakeOpenLegendEventQuickView(*Owner, OpenPage(EMenu::Events),Hotbar) : SNullWidget::NullWidget]]
        + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)[
            SNew(SBox).Visibility_Lambda([this, AtEntry] { return !AtEntry() && !bComposerOpen && DeathMessage.IsEmpty()
                && MenuPage == EMenu::Closed ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })[
                Owner ? MakeOpenLegendWorldNotices(*Owner, OpenPage(EMenu::Journal), WorkspaceSize, Hotbar,
                    TAttribute<bool>::CreateLambda([this]{ return !ContextPopup.IsValid(); }))
                    : SNullWidget::NullWidget]]
        + SOverlay::Slot()[BuildWorldHover()]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(TAttribute<FMargin>::CreateLambda(
            [HotbarClearance] { return FMargin(0, 0, 0, FMath::Max(92., HotbarClearance())); }))[
            BuildWorldComposer([WorkspaceSize, HotbarClearance] {
                FVector2D Space = WorkspaceSize();
                Space.Y -= FMath::Max(92., HotbarClearance());
                return Space;
            })]
        + SOverlay::Slot()[
            SNew(SBorder).HAlign(HAlign_Center).VAlign(VAlign_Center)
            .Visibility_Lambda([AtEntry] { return AtEntry() ? EVisibility::Visible : EVisibility::Collapsed; })
            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0C110B"))))[
                SNew(SBox).WidthOverride_Lambda([WorkspaceSize]
                { return FOptionalSize(FMath::Clamp(WorkspaceSize().X - 32., 0., 440.)); })[
                    SNew(SJadePane).Padding_Lambda([WorkspaceSize] { return FMargin(WorkspaceSize().X <= 480 ? 24 : 32); })[
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[
                            SNew(STextBlock).Font(Style.Body(12)).ColorAndOpacity(Style.Gold)
                            .Text(FText::FromString(TEXT("WELCOME")))]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 24)[
                            SNew(STextBlock).Font(Style.Title(28)).ColorAndOpacity(Style.Gold)
                            .Text(FText::FromString(TEXT("Open Legend")))]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[
                            SNew(STextBlock).Font(Style.Title(20)).ColorAndOpacity(Style.Ink)
                            .Text(FText::FromString(TEXT("Enter your world"))).Visibility_Lambda(SignInCopy)]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[
                            SNew(STextBlock).Font(Style.Body(14)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                            .Text(FText::FromString(TEXT("Sign in with an account that has access to this world.")))
                            .Visibility_Lambda(SignInCopy)]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[
                            SNew(STextBlock).Font(Style.Body(14)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                            .Visibility_Lambda([this, OfferSignIn] { return OfferSignIn() && Session()->GetStatus().IsEmpty()
                                ? EVisibility::Collapsed : EVisibility::Visible; })
                            .Text_UObject(this, &AOpenLegendPlayer::HudLine)]
                        + SVerticalBox::Slot().AutoHeight()[
                            SNew(SBox).HeightOverride(40).Visibility_Lambda(SignInCopy)[
                                SNew(SButton).ButtonStyle(&Style.Primary).HAlign(HAlign_Center).VAlign(VAlign_Center)
                                .AccessibleText(FText::FromString(TEXT("Sign in"))).OnClicked_Lambda([this]
                                { if (Session()) Session()->SignIn(); return FReply::Handled(); })[
                                    SNew(STextBlock).Font(Style.Body(14)).ColorAndOpacity(FSlateColor::UseForeground())
                                    .Text(FText::FromString(TEXT("Sign in")))]]]
                        + SVerticalBox::Slot().AutoHeight()[
                            SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
                            .Text(FText::FromString(TEXT("Sign out")))
                            .Visibility_Lambda([this] { return Session() && !Session()->NeedsSignIn()
                                ? EVisibility::Visible : EVisibility::Collapsed; })
                            .OnClicked_Lambda([this] { if (Session()) Session()->SignOut(); return FReply::Handled(); })]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 24, 0, 0)[
                            SNew(SVerticalBox).Visibility_Lambda(SignInCopy)
                            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 16)[
                                SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&Style.Divider)]]
                            + SVerticalBox::Slot().AutoHeight()[
                                SNew(STextBlock).Font(Style.Body(13)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                                .Text(FText::FromString(TEXT("Have an invitation? Open your invitation link before signing in.")))]]]]]]
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(TAttribute<FMargin>::CreateLambda([WorkspaceSize]{
            const auto Size=WorkspaceSize();
            return FMargin(Size.X < 720 || Size.Y <= 600 ? 8 : 24);
        }))[
            SNew(SBox).Visibility_Lambda([this, AtEntry]
            { return !AtEntry() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })[
                Owner ? MakeOpenLegendCharacterHud(*Owner, FSimpleDelegate::CreateWeakLambda(this, [this] { ShowMenu(EMenu::Character); }),
                    FSimpleDelegate::CreateWeakLambda(this, [this]{ ToggleCameraAngleLock(); }),
                    TAttribute<bool>::CreateLambda([Weak]{ return Weak.IsValid() && Weak->bRotationLocked; }))
                      : SNullWidget::NullWidget]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(TAttribute<FMargin>::CreateLambda(
            [HotbarClearance] { return FMargin(12, 12, 12, HotbarClearance()); }))[
            SNew(SBox).WidthOverride_Lambda([WorkspaceSize] { return FOptionalSize(FMath::Min(512., WorkspaceSize().X - 24.)); })
            .MaxDesiredHeight_Lambda([WorkspaceSize] { return FOptionalSize(WorkspaceSize().Y * .5); })
            .Visibility_Lambda([this, AtEntry]
            { return !AtEntry() && MenuPage == EMenu::Closed && !DeathMessage.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SJadePane).Padding(16)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                + SScrollBox::Slot()[SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Title(17)).ColorAndOpacity(Style.Gold)
                        .AutoWrapText(true).Text_Lambda([this] { return DeathMessage; })]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 8)[SNew(STextBlock).TextStyle(&Style.Label)
                        .Visibility_Lambda([this] { return DeathPossessions.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                        .AutoWrapText(true).Text_Lambda([this] { return DeathPossessions; })]
                    + SVerticalBox::Slot().AutoHeight()[
                        SNew(SButton).ButtonStyle(&Style.Primary).TextStyle(&Style.Label).HAlign(HAlign_Center)
                        .Visibility_Lambda([this] { return ReturnAfterDeath ? EVisibility::Visible : EVisibility::Collapsed; })
                        .Text_Lambda([this] { return FText::FromString(String(ReturnAfterDeath, TEXT("label"))); })
                        .IsEnabled_Lambda([this] { return Bool(ReturnAfterDeath, TEXT("enabled")) && CanSubmitCommand(); })
                        .OnClicked_Lambda([this]
                        {
                            const auto Command = Object(ReturnAfterDeath, TEXT("command"));
                            if (Command && Bool(ReturnAfterDeath, TEXT("enabled"))) SubmitCommand(MakeShared<FJsonObject>(*Command));
                            return FReply::Handled();
                        })]
                    + SVerticalBox::Slot().AutoHeight()[
                        SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Check result")))
                        .Visibility_Lambda([this] { return Receipt && !bSending ? EVisibility::Visible : EVisibility::Collapsed; })
                        .OnClicked_Lambda([this] { ShowConversationReceipt(); return FReply::Handled(); })]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[
                        SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                        .Visibility_Lambda([this] { return ReturnAfterDeath && !Bool(ReturnAfterDeath, TEXT("enabled"))
                            ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                        .Text_Lambda([this] { return FText::FromString(String(ReturnAfterDeath, TEXT("reason"))); })]]]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(14)[
            SNew(SBorder).BorderImage(&Style.Hud).Padding(8).ForegroundColor(Style.Ink)
            .Visibility_Lambda([this, AtEntry] { return !AtEntry() && (HasVisibleOutcome() || ShowsPendingNotice() || !LatestSpeech.IsEmpty())
                ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })[
                SNew(SBox).MaxDesiredWidth(320)[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).WrapTextAt(290.f)
                    .Visibility_Lambda([this] { return !HasVisibleOutcome() && !ShowsPendingNotice()
                        ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                    .Text_Lambda([this] { return FText::FromString(HasVisibleOutcome() ? Outcome : TEXT("Waiting for the game…")); })]
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).WrapTextAt(290.f)
                    .Text_UObject(this, &AOpenLegendPlayer::HeardSpeech)
                    .Visibility_Lambda([this] { return LatestSpeech.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })]]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(TAttribute<FMargin>::CreateLambda(
            [NarrowHotbar, HotbarClearance] { return FMargin(16, 12, NarrowHotbar() ? 16 : 64, HotbarClearance()); }))[
            SNew(SBox).WidthOverride_Lambda([WorkspaceSize, NarrowHotbar] {
                return FOptionalSize(FMath::Clamp(WorkspaceSize().X - (NarrowHotbar() ? 32. : 80.), 1., 360.)); })
            .MaxDesiredHeight_Lambda([WorkspaceSize] { return FOptionalSize(WorkspaceSize().Y * .55); })
            .Visibility_Lambda([this, AtEntry] { return !AtEntry() && MenuPage == EMenu::Closed && !bComposerOpen
                && DeathMessage.IsEmpty() && Attack && Attack->ShowsControls() ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SJadePane).Padding(12)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                    + SScrollBox::Slot()[AttackPanel]]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Fill).Padding(TAttribute<FMargin>::CreateLambda(
            [HotbarClearance] { return FMargin(12, 24, 92, FMath::Max(108., HotbarClearance())); }))[
            SNew(SBox).WidthOverride(336).Visibility(VisibleWhen(EMenu::Game))[
                SNew(SJadePane).Padding(FMargin(14, 12))[
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                            SNew(STextBlock).Font(Style.Title(20)).ColorAndOpacity(Style.Ink).Text(FText::FromString(TEXT("Game")))]
                        + SHorizontalBox::Slot().AutoWidth()[GameButton(TEXT("Close"), TEXT("ui-close"), Go(EMenu::Closed), true)]]
                    + SVerticalBox::Slot().FillHeight(1)[SNew(SScrollBox)
                        + SScrollBox::Slot()[GameMenu]]]]]
        + SOverlay::Slot().Padding(TAttribute<FMargin>::CreateLambda(
            [TaskMargins,WorkspaceSize] { return TaskMargins(WorkspaceSize()); }))[
            SNew(SBox).Visibility(EVisibility::SelfHitTestInvisible).HAlign(HAlign_Center).VAlign(VAlign_Center)[
            SNew(SBox).WidthOverride_Lambda([this,WorkspaceSize,IsDockedTask,TaskMargins] {
                const auto Size = WorkspaceSize();
                if (IsDockedTask()) return FOptionalSize(Size.X - TaskMargins(Size).GetTotalSpaceAlong<Orient_Horizontal>());
                const double Preferred = IsRecord(MenuPage) ? 1152. : 510.;
                return FOptionalSize(FMath::Min(Preferred,Size.X-48)); })
            .HeightOverride_Lambda([this,WorkspaceSize,IsDockedTask,TaskMargins] {
                const auto Size = WorkspaceSize();
                if (IsDockedTask()) return FOptionalSize(Size.Y - TaskMargins(Size).GetTotalSpaceAlong<Orient_Vertical>());
                return IsRecord(MenuPage)
                    ? FOptionalSize(FMath::Min(848., Size.Y - FMath::Max(160., TaskMargins(Size).GetTotalSpaceAlong<Orient_Vertical>()))) : FOptionalSize(); })
            .MaxDesiredHeight_Lambda([WorkspaceSize,TaskMargins] {
                const auto Size = WorkspaceSize();
                return FOptionalSize(FMath::Max(1., Size.Y - TaskMargins(Size).GetTotalSpaceAlong<Orient_Vertical>())); })
            .Visibility_Lambda([this, AtEntry] { return !AtEntry() && MenuPage != EMenu::Closed && MenuPage != EMenu::Game ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SJadePane).Padding(FMargin(16)).AddMetaData(TaskNavigation)[
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0,0,0,8)[
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SOverlay)
                            + SOverlay::Slot()[SNew(STextBlock).Font(Style.Title(18)).ColorAndOpacity(Style.Gold)
                                .Visibility_Lambda([this] { return IsRecord(MenuPage) ? EVisibility::Collapsed : EVisibility::Visible; })
                                .Text_Lambda(PageTitle)]
                            + SOverlay::Slot()[SNew(SBox).Visibility_Lambda([this] { return IsRecord(MenuPage) ? EVisibility::Visible : EVisibility::Collapsed; })[Tabs]]]
                        + SHorizontalBox::Slot().AutoWidth()[GameButton(TEXT("Close"), TEXT("ui-close"), Go(EMenu::Closed), true)]]
                    + SVerticalBox::Slot().FillHeight(1)[SNew(SOverlay)
                        + SOverlay::Slot()[SNew(SBox).Visibility_Lambda([this]
                            { return IsRecord(MenuPage) && MenuPage != EMenu::Crafting ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })[ReadingPanel.ToSharedRef()]]
                        + SOverlay::Slot()[SNew(SVerticalBox).Visibility(VisibleWhen(EMenu::Crafting))
                            + SVerticalBox::Slot().FillHeight(1)[CraftingPanel.ToSharedRef()]
                            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                                .Text_Lambda([this]{return FText::FromString(Outcome);})]
                            + SVerticalBox::Slot().AutoHeight()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
                                .Visibility_Lambda([this]{return Receipt ? EVisibility::Visible : EVisibility::Collapsed;})
                                .IsEnabled_Lambda([this]{return !bSending;}).Text(FText::FromString(TEXT("Check original result")))
                                .OnClicked_Lambda([this]{ShowConversationReceipt();return FReply::Handled();})]]
                        + SOverlay::Slot()[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar).Visibility_Lambda([this]
                            { return IsRecord(MenuPage) ? EVisibility::Collapsed : EVisibility::Visible; })
                        + SScrollBox::Slot()[SNew(SBox).Visibility_Lambda([this] { return MenuPage == EMenu::Controls || MenuPage == EMenu::Settings
                            ? EVisibility::Visible : EVisibility::Collapsed; })[SettingsPanel.ToSharedRef()]]
                        + SScrollBox::Slot()[SNew(SBox).Visibility_Lambda([this] {
                            return MenuPage == EMenu::Checkpoints || MenuPage == EMenu::Restart
                                ? EVisibility::Visible : EVisibility::Collapsed;
                        })[CheckpointsPanel.ToSharedRef()]]
                        + SScrollBox::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::Building))[BuildConstructionPanel()]]
                        + SScrollBox::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::Allowance))[SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight()[Heading(TEXT("YOUR ALLOWANCE"))]
                            + SVerticalBox::Slot().AutoHeight().Padding(0, 8)[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                                .Text_Lambda([this] { return FText::FromString(AllowanceText); })]
                            + SVerticalBox::Slot().AutoHeight()[Button(TEXT("Reload allowance"), FOnClicked::CreateWeakLambda(this, [this]
                                { ReadAllowance(); return FReply::Handled(); }))]]]
                        + SScrollBox::Slot()[SNew(SBox).Visibility_Lambda([this]
                        { return MenuPage == EMenu::Actions || MenuPage == EMenu::InView ? EVisibility::Visible : EVisibility::Collapsed; })
                        [Interactions]]]]]]]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 18)[
            SNew(SBox).Padding(6)
            .Visibility_Lambda([AtEntry] { return AtEntry() ? EVisibility::Collapsed : EVisibility::Visible; })[Hotbar]];
    if (auto* Viewport = GetWorld()->GetGameViewport())
    {
        Hud = SNew(SDPIScaler).Visibility(EVisibility::SelfHitTestInvisible).DPIScale_Lambda([Weak]
        {
            FVector2D Size(1920, 1080);
            if (auto* P = Weak.Get())
                if (auto* V = P->GetWorld()->GetGameViewport()) V->GetViewportSize(Size);
            return OpenLegendHudScale(Size);
        })[Content];
        Viewport->AddViewportWidgetContent(Hud.ToSharedRef());
    }
}
