#include "OpenLegendPlayer.h"
#include "OpenLegendGlass.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendMenuStyle.h"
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
    };
    const FGameDestination GameDestinations[] = {
        {EMenu::Character, TEXT("Character"), TEXT("ui-character")},
        {EMenu::Inventory, TEXT("Inventory"), TEXT("ui-inventory")},
        {EMenu::Journal, TEXT("Journal"), TEXT("ui-journal")},
        {EMenu::Map, TEXT("Map"), TEXT("ui-map")},
        {EMenu::Notes, TEXT("Notes"), TEXT("ui-notes")},
        {EMenu::Events, TEXT("Events"), TEXT("ui-events")},
    };

    bool IsRecord(EMenu Page)
    {
        return Algo::FindBy(GameDestinations, Page, &FGameDestination::Page) != nullptr;
    }

    class SGameDestinationButton final : public SButton
    {
    public:
        // Use Slate's own pressed appearance for the currently open destination.
        using SButton::SetAppearPressed;
    };

    TSharedRef<SButton> GameButton(const TCHAR* Label, const TCHAR* Icon, FOnClicked Click,
        bool bIconOnly = false, TAttribute<bool> Selected = false)
    {
        const auto& Style = FMenuStyle::Get();
        const FText Name = FText::FromString(Label);
        const auto* Silver = Style.Icon(Icon);
        const auto* Gold = Style.Icon(Icon, true);
        const bool bHasArt = Silver->DrawAs != ESlateBrushDrawType::NoDrawType;
        auto Row = SNew(SHorizontalBox);
        if (bHasArt)
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center)[
                SNew(SImage).Image_Lambda([Silver, Gold, Selected] { return Selected.Get() ? Gold : Silver; })];
        if (!bIconOnly || !bHasArt)
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(bHasArt ? 6.f : 0.f, 0.f)[
                SNew(STextBlock).TextStyle(&Style.Label).Text(Name)];
        auto Result = SNew(SGameDestinationButton).ButtonStyle(bIconOnly || Selected.IsBound() ? &Style.Tile : &Style.Button).HAlign(bIconOnly ? HAlign_Center : HAlign_Left)
            .AccessibleText(Name).ToolTipText(Name).ContentPadding(bIconOnly ? FMargin(7) : FMargin(9, 5))
            .OnClicked(Click)[Row];
        Result->SetAppearPressed(Selected);
        return Result;
    }
}

bool AOpenLegendPlayer::ShowMenu(EOpenLegendMenuPage Page)
{
    if (!Session() || (Page != EMenu::Closed && !Session()->GetView())) return false;
    if (MenuPage == Page && Page != EMenu::Map && Page != EMenu::Notes) return true;
    // A map marker or note being edited owns the close decision.
    if (MenuPage != Page && MenuPage == EMenu::Map && !SetOpenLegendPlacesOpen(*PlacesPanel, false)) return false;
    if (MenuPage != Page && MenuPage == EMenu::Notes && !SetOpenLegendNotesOpen(*NotesPanel, false)) return false;
    if (Page == EMenu::Map && !SetOpenLegendPlacesOpen(*PlacesPanel, true)) return false;
    if (Page == EMenu::Notes && !SetOpenLegendNotesOpen(*NotesPanel, true)) return false;
    ReleaseInput();
    MenuPage = Page;
    SetOpenLegendReadingPage(*ReadingPanel, Page);
    if (Page == EMenu::Closed)
        FSlateApplication::Get().SetAllUserFocusToGameViewport();
    return true;
}

void AOpenLegendPlayer::UpdateDeathNotice(const FObject& View)
{
    const auto Player = Object(View, TEXT("player"));
    const auto Death = Object(Player, TEXT("death"));
    ReturnAfterDeath.Reset();
    if (!Death)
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
    if (Death == DeathShown.Pin()) return;
    DeathShown = Death;
    DeathMessage = FText::FromString(String(Death, TEXT("message")));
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
    ReadingPanel = Owner ? MakeOpenLegendReading(*Owner, CanSubmit, Submit) : SNullWidget::NullWidget;
    const auto SelectedContact = [Weak]
    {
        const auto* Player = Weak.Get();
        return Player && Player->Scene && Player->Steering.CanControl()
            ? Player->Scene->CurrentContact(Player->Target) : nullptr;
    };
    TradePanel = Owner ? MakeOpenLegendTrade(*Owner, {SelectedContact, CanSubmit, Submit, Inspect})
        : SNullWidget::NullWidget;
    NicknamePanel = Owner ? MakeOpenLegendNickname(*Owner, SelectedContact, Inspect)
        : SNullWidget::NullWidget;
    NotesPanel = Owner ? MakeOpenLegendNotes(*Owner, Inspect) : SNullWidget::NullWidget;
    PlacesPanel = Owner ? MakeOpenLegendPlaces(*Owner, Inspect, CanSubmit, Submit) : SNullWidget::NullWidget;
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
        const auto* Player = Weak.Get();
        return Player ? Player->SampleAttackAim() : TOptional<FOpenLegendAim>{};
    });
    FString SealPath;
    if (GConfig->GetString(TEXT("OpenLegend.Art"), TEXT("MenuSeal"), SealPath, GGameIni))
    {
        // The public application logo also identifies the game menu before sign-in.
        if (auto* Texture = LoadObject<UTexture2D>(nullptr, *SealPath))
            MenuSeal = FSlateImageBrush(Texture, FVector2f(40, 40));
    }
    const auto Interactions = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SBox).MaxDesiredHeight(190)[SNew(SScrollBox)
            + SScrollBox::Slot()[SAssignNew(Choices, SVerticalBox)]]]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SBox).Visibility_Lambda([this] { return Target.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible; })[
                NicknamePanel.ToSharedRef()]]
        + SVerticalBox::Slot().AutoHeight()[TradePanel.ToSharedRef()]
        + SVerticalBox::Slot().AutoHeight()[
            SAssignNew(Composer, SEditableTextBox).Style(&Style.Field)
            .Visibility_Lambda([this]
            { return !DraftTarget.IsEmpty() || bUnaddressedSpeechDraft ? EVisibility::Visible : EVisibility::Collapsed; })
            .OnTextChanged_Lambda([this](const FText&) { ++DraftRevision; })
            .ClearKeyboardFocusOnCommit(false)
            .OnTextCommitted_Lambda([this](const FText&, ETextCommit::Type Reason)
            {
                if (Reason != ETextCommit::OnEnter) return;
                Say();
                // Slate normally drops focus on Enter. Keep recovery in the keyboard path.
                if (Receipt && CheckResult) FSlateApplication::Get().SetKeyboardFocus(CheckResult);
            })]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SHorizontalBox)
            .Visibility_Lambda([this] { return !DraftTarget.IsEmpty() || bUnaddressedSpeechDraft || Receipt || !PendingJob.IsEmpty()
                ? EVisibility::Visible : EVisibility::Collapsed; })
            + SHorizontalBox::Slot().AutoWidth()[
                SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Speak")))
                .Visibility_Lambda([this] { return !DraftTarget.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed; })
                .OnClicked_Lambda([this] { Say(); return FReply::Handled(); })]
            + SHorizontalBox::Slot().AutoWidth()[
                SAssignNew(CheckResult, SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(FText::FromString(TEXT("Check result")))
                .Visibility_Lambda([this] { return Receipt ? EVisibility::Visible : EVisibility::Collapsed; })
                .OnClicked_Lambda([this] { ShowConversationReceipt(); return FReply::Handled(); })]
            + SHorizontalBox::Slot().AutoWidth()[
                SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Cancel reply")))
                .Visibility_Lambda([this] { return !PendingJob.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed; })
                .OnClicked_Lambda([this] { CancelConversation(); return FReply::Handled(); })]
        ]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SVerticalBox)
            .Visibility_Lambda([this] { return CanRetryConversation() ? EVisibility::Visible : EVisibility::Collapsed; })
            + SVerticalBox::Slot().AutoHeight()[
                SNew(STextBlock).AutoWrapText(true).Text_Lambda([this]
                {
                    return FText::FromString(ReplyWords.IsEmpty()
                        ? FailedReplyMessage : FailedReplyMessage + TEXT("\n") + ReplyWords);
                })]
            + SVerticalBox::Slot().AutoHeight()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(FText::FromString(TEXT("Retry reply")))
                .OnClicked_Lambda([this] { RetryConversation(); return FReply::Handled(); })]
        ];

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
        return FText::FromString(MenuPage == EMenu::Controls ? TEXT("Controls")
            : MenuPage == EMenu::InView ? TEXT("In view") : TEXT("Actions"));
    };
    const auto Heading = [&Style](const TCHAR* Label)
    {
        return SNew(STextBlock).Text(FText::FromString(Label)).Font(Style.Title(16)).ColorAndOpacity(Style.Ink);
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
        Tabs->AddSlot()[GameButton(Dest.Label, Dest.Icon, Go(Dest.Page), false, Which(Dest.Page))];

    const auto GameMenu = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Seal()]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 5)[
            SNew(STextBlock).Font(Style.Title(24)).ColorAndOpacity(Style.Gold).Text(FText::FromString(TEXT("OPEN LEGEND")))]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
            SNew(STextBlock).Font(Style.Title(16)).Text_Lambda([Name] { return FText::FromString(Name(TEXT("presentation"), TEXT("worldName"))); })]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4, 0, 14)[
            SNew(STextBlock).Font(Style.Body(12)).ColorAndOpacity(Style.Muted).Text_Lambda([Name]
            {
                const FString Actor = Name(TEXT("player"), TEXT("name"));
                return Actor.IsEmpty() ? FText::GetEmpty() : FText::FromString(TEXT("Playing as ") + Actor);
            })]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SButton).ButtonStyle(&Style.Primary).TextStyle(&Style.Label).HAlign(HAlign_Center)
            .ContentPadding(FMargin(12, 8)).Text(FText::FromString(TEXT("Back to the world"))).OnClicked(Go(EMenu::Closed))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 3)[Heading(TEXT("YOUR GAME"))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[
            SNew(SButton).ButtonStyle(&Style.Button).HAlign(HAlign_Left).IsEnabled(CanAct)
            .OnClicked_Lambda([this] { TogglePause(); return FReply::Handled(); })[
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                    SNew(SImage).Image_Lambda([Paused, Resume = Style.Icon(TEXT("ui-play")), Pause = Style.Icon(TEXT("ui-pause"))]
                    { return Paused() ? Resume : Pause; })]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6, 0)[
                    SNew(STextBlock).TextStyle(&Style.Label).Text_Lambda([Paused]
                    { return FText::FromString(Paused() ? TEXT("Resume") : TEXT("Pause")); })]]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[InViewButton]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[ActionsButton]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 6)[
            SNew(STextBlock).Font(Style.Body(11)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                .Text_Lambda([Name] { return FText::FromString(Name(TEXT("persistence"), TEXT("message"))); })]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[GameButton(TEXT("Settings & help"), TEXT("ui-settings"), Go(EMenu::Controls))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[GameButton(TEXT("Controls"), TEXT("ui-settings"), Go(EMenu::Controls))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
            .HAlign(HAlign_Left).IsEnabled(false).Text(FText::FromString(TEXT("Encyclopedia")))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[SNew(STextBlock).TextStyle(&Style.Label)
            .ColorAndOpacity(Style.Muted).Text(FText::FromString(TEXT("Not available yet.")))]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 12, 0, 2)[
            SNew(SBox).Visibility_Lambda([WorldView]
            { return Bool(Object(WorldView(), TEXT("access")), TEXT("controlling")) ? EVisibility::Collapsed : EVisibility::Visible; })[
                Button(TEXT("Take control"), FOnClicked::CreateWeakLambda(this, [this]
                { if (Session()) Session()->AcquireControl(true); return FReply::Handled(); }))]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 2)[
            GameButton(TEXT("Sign out"), TEXT("ui-log-out"), FOnClicked::CreateWeakLambda(this, [this]
            { FinishReceipt(); if (Session()) Session()->SignOut(); return FReply::Handled(); }))];

    const auto Controls = SNew(SVerticalBox)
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
            .OnClicked_Lambda([this] { bShowSight = !bShowSight; if (Scene) Scene->SetSightGuide(bShowSight); return FReply::Handled(); })];

    const auto Hotbar = SNew(SHorizontalBox);
    const auto AddHotkey = [&Hotbar](TSharedRef<SWidget> Widget)
    {
        Hotbar->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(2, 0)[Widget];
    };
    const auto GroupDivider = [&Hotbar, &Style]
    {
        Hotbar->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(5, 0)[
            SNew(SBox).WidthOverride(1).HeightOverride(26)[SNew(SImage).Image(&Style.Divider)]];
    };
    auto Act = GameButton(TEXT("Actions"), TEXT("ui-act"), Actions, true, Which(EMenu::Actions));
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
        if (Dest.Page == EMenu::Notes || Dest.Page == EMenu::Events) continue;
        AddHotkey(GameButton(Dest.Label, Dest.Icon, Go(Dest.Page), true, Which(Dest.Page)));
    }
    GroupDivider();
    AddHotkey(SNew(SButton).ButtonStyle(&Style.Tile).ContentPadding(2).AccessibleText(FText::FromString(TEXT("Game menu")))
        .ToolTipText(FText::FromString(TEXT("Game menu (Esc)"))).OnClicked_Lambda([this]
        { ShowMenu(MenuPage == EMenu::Game ? EMenu::Closed : EMenu::Game); return FReply::Handled(); })[
            MenuSeal.GetResourceObject() ? StaticCastSharedRef<SWidget>(Seal()) :
            StaticCastSharedRef<SWidget>(SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Game menu"))))]);


    const auto AtEntry = [this] { return !Session() || !Session()->GetView(); };
    Hud = SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
        + SOverlay::Slot()[
            SNew(SBorder).HAlign(HAlign_Center).VAlign(VAlign_Center)
            .Visibility_Lambda([AtEntry] { return AtEntry() ? EVisibility::Visible : EVisibility::Collapsed; })
            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("141C11"))))[
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
                    SNew(SImage).Image(&MenuSeal)
                    .Visibility(MenuSeal.GetResourceObject() ? EVisibility::HitTestInvisible : EVisibility::Collapsed)]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8)[
                    SNew(STextBlock).Font(Style.Title(26))
                    .ColorAndOpacity(FMenuStyle::Get().Gold).Text(FText::FromString(TEXT("Open Legend")))]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 12)[
                    SNew(STextBlock).Font(Style.Body(13)).WrapTextAt(360).ColorAndOpacity(FMenuStyle::Get().Ink)
                    .Text_UObject(this, &AOpenLegendPlayer::HudLine)]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).ContentPadding(FMargin(18, 6))
                    .Text(FText::FromString(TEXT("Sign in"))).Visibility_Lambda([this]
                    { return Session() && Session()->NeedsSignIn() ? EVisibility::Visible : EVisibility::Collapsed; })
                    .IsEnabled_Lambda([this]
                    { return Session() && Session()->CanSignIn(); }).OnClicked_Lambda([this]
                    { if (Session()) Session()->SignIn(); return FReply::Handled(); })]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).Text(FText::FromString(TEXT("Sign out")))
                    .Visibility_Lambda([this] { return Session() && !Session()->NeedsSignIn()
                        ? EVisibility::Visible : EVisibility::Collapsed; })
                    .OnClicked_Lambda([this] { if (Session()) Session()->SignOut(); return FReply::Handled(); })]]]
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(14)[
            SNew(SBox).Visibility_Lambda([this, AtEntry]
            { return !AtEntry() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })[
                Owner ? MakeOpenLegendCharacterHud(*Owner, FSimpleDelegate::CreateWeakLambda(this, [this] { ShowMenu(EMenu::Character); }))
                      : SNullWidget::NullWidget]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(12, 12, 12, 68)[
            SNew(SBox).WidthOverride(405)
            .Visibility_Lambda([this]
            { return MenuPage == EMenu::Closed && !DeathMessage.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SBorder).BorderImage(&Style.Panel).ForegroundColor(Style.Ink).Padding(16)[SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Title(17)).ColorAndOpacity(Style.Gold)
                        .AutoWrapText(true).Text_Lambda([this] { return DeathMessage; })]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 8)[SNew(STextBlock).TextStyle(&Style.Label)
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
                        .Text_Lambda([this] { return FText::FromString(String(ReturnAfterDeath, TEXT("reason"))); })]]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(14)[
            SNew(SBorder).BorderImage(&Style.Hud).Padding(8).ForegroundColor(Style.Ink)
            .Visibility_Lambda([this, AtEntry] { return !AtEntry() && (!Outcome.IsEmpty() || !LatestSpeech.IsEmpty() ||
                (Attack && Attack->ShowsControls())) ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SBox).MaxDesiredWidth(320)[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).WrapTextAt(290.f)
                    .Visibility_Lambda([this] { return Outcome.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                    .Text_Lambda([this] { return FText::FromString(Outcome); })]
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).WrapTextAt(290.f)
                    .Text_UObject(this, &AOpenLegendPlayer::HeardSpeech)
                    .Visibility_Lambda([this] { return LatestSpeech.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })]
                + SVerticalBox::Slot().AutoHeight()[SNew(SBox).Visibility_Lambda([this]
                    { return Attack && Attack->ShowsControls() ? EVisibility::Visible : EVisibility::Collapsed; })[AttackPanel]]]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Fill).Padding(12, 22, 83, 97)[
            SNew(SBox).WidthOverride(302).Visibility(VisibleWhen(EMenu::Game))[
                SNew(SJadePane).Padding(FMargin(14, 12))[
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                            SNew(STextBlock).Font(Style.Title(20)).ColorAndOpacity(Style.Ink).Text(FText::FromString(TEXT("Game")))]
                        + SHorizontalBox::Slot().AutoWidth()[GameButton(TEXT("Close"), TEXT("ui-close"), Go(EMenu::Closed), true)]]
                    + SVerticalBox::Slot().FillHeight(1)[SNew(SScrollBox)
                        + SScrollBox::Slot()[GameMenu]]]]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(16, 12, 16, 74)[
            SNew(SBox).WidthOverride_Lambda([this] { return FOptionalSize(IsRecord(MenuPage) ? 820.f : 405.f); })
            .Visibility_Lambda([this, AtEntry] { return !AtEntry() && MenuPage != EMenu::Closed && MenuPage != EMenu::Game ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SBorder).BorderImage(&Style.Panel).ForegroundColor(Style.Ink).Padding(14)[
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                            SNew(STextBlock).Font(Style.Title(18)).ColorAndOpacity(Style.Gold)
                            .Visibility_Lambda([this] { return MenuPage == EMenu::Game ? EVisibility::Collapsed : EVisibility::Visible; })
                            .Text_Lambda(PageTitle)]
                        + SHorizontalBox::Slot().AutoWidth()[GameButton(TEXT("Close"), TEXT("ui-close"), Go(EMenu::Closed), true)]]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 5, 0, 8)[
                        SNew(SBox).Visibility_Lambda([this] { return IsRecord(MenuPage) ? EVisibility::Visible : EVisibility::Collapsed; })[Tabs]]
                    + SVerticalBox::Slot().FillHeight(1)[SNew(SScrollBox)
                        + SScrollBox::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::Controls))[Controls]]
                        + SScrollBox::Slot()[ReadingPanel.ToSharedRef()]
                        + SScrollBox::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::Map))[PlacesPanel.ToSharedRef()]]
                        + SScrollBox::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::Notes))[NotesPanel.ToSharedRef()]]
                        + SScrollBox::Slot()[SNew(SBox).Visibility_Lambda([this]
                        { return MenuPage == EMenu::Actions || MenuPage == EMenu::InView ? EVisibility::Visible : EVisibility::Collapsed; })
                        [Interactions]]]]]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 18)[
            SNew(SBox).Padding(6)
            .Visibility_Lambda([AtEntry] { return AtEntry() ? EVisibility::Collapsed : EVisibility::Visible; })[Hotbar]];
    if (auto* Viewport = GetWorld()->GetGameViewport()) Viewport->AddViewportWidgetContent(Hud.ToSharedRef());
}
