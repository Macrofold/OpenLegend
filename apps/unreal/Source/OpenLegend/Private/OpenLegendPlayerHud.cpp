#include "OpenLegendPlayer.h"
#include "OpenLegendGlass.h"
#include "OpenLegendHouse.h"
#include "OpenLegendArt.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendCrafting.h"
#include "OpenLegendWorldHud.h"
#include "OpenLegendHotbarStyle.h"
#include "Brushes/SlateColorBrush.h"
#include "OpenLegendSettings.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScaleBox.h"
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
#include "HAL/PlatformTime.h"
#include "Layout/WidgetPath.h"
#include "Misc/ConfigCacheIni.h"
#include "Styling/CoreStyle.h"
#include "Types/NavigationMetaData.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SInputKeySelector.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#include "Widgets/Views/SListView.h"
#include "Brushes/SlateNoResource.h"

using namespace OpenLegend;

namespace
{
    using EMenu = EOpenLegendMenuPage;

    class SVisibleContactButton final : public SMenuToggleButton
    {
    public:
        TFunction<void(FVector2D)> OpenMenu;

        FReply OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event) override
        {
            if (Event.GetEffectingButton() == EKeys::RightMouseButton) return FReply::Handled();
            return SMenuToggleButton::OnMouseButtonDown(Geometry, Event);
        }

        FReply OnMouseButtonUp(const FGeometry& Geometry, const FPointerEvent& Event) override
        {
            if (Event.GetEffectingButton() != EKeys::RightMouseButton || !OpenMenu)
                return SMenuToggleButton::OnMouseButtonUp(Geometry, Event);
            OpenMenu(Event.GetScreenSpacePosition());
            return FReply::Handled();
        }
    };

    const FTableRowStyle& ContactRowStyle()
    {
        static const FTableRowStyle Row = []{
            FTableRowStyle Style = FCoreStyle::Get().GetWidgetStyle<FTableRowStyle>("TableView.Row");
            const FSlateNoResource Clear;
            return Style.SetEvenRowBackgroundBrush(Clear).SetEvenRowBackgroundHoveredBrush(Clear)
                .SetOddRowBackgroundBrush(Clear).SetOddRowBackgroundHoveredBrush(Clear)
                .SetActiveBrush(Clear).SetActiveHoveredBrush(Clear)
                .SetInactiveBrush(Clear).SetInactiveHoveredBrush(Clear).SetSelectorFocusedBrush(Clear);
        }();
        return Row;
    }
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

    EMenu RecordTabFor(EMenu Page)
    {
        if (Page == EMenu::Inventory) return EMenu::Character;
        if (Page == EMenu::Notes || Page == EMenu::Events) return EMenu::Journal;
        return Page;
    }

    bool IsRecord(EMenu Page)
    {
        return Algo::FindBy(GameDestinations, RecordTabFor(Page), &FGameDestination::Page) != nullptr;
    }

    TSharedRef<SWidget> WorkspaceTab(const FGameDestination& Destination, FOnClicked Open, TAttribute<bool> Selected)
    {
        const auto& Style = FMenuStyle::Get();
        const auto* Silver = Style.Icon(Destination.Icon);
        const auto* Gold = Style.Icon(Destination.Icon, true);
        const FText Label = FText::FromString(Destination.Label);
        auto Row = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                SNew(SBox).WidthOverride(16).HeightOverride(16)[
                    SNew(SImage).Image_Lambda([Selected, Silver, Gold] { return Selected.Get() ? Gold : Silver; })]]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8,0,0,0)[
                SNew(STextBlock).Font(Style.Action(11.25f)).ColorAndOpacity_Lambda([Selected, &Style]
                    { return Selected.Get() ? Style.Gold : Style.Ink; }).Text(Label)];
        if (Destination.Shortcut)
            Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8,0,0,0)[
                SNew(SBox).WidthOverride(20).HeightOverride(20)[
                    SNew(SBorder).BorderImage(&Style.Well).Padding(0).HAlign(HAlign_Center).VAlign(VAlign_Center)[
                        SNew(STextBlock).Font(Style.Body(9)).ColorAndOpacity(Style.Muted)
                            .Text(FText::FromString(Destination.Shortcut))]]];
        return SNew(SBox).HeightOverride(40)[SNew(SOverlay)
            + SOverlay::Slot()[SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(FMargin(12,0))
                .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
                .VAlign(VAlign_Center).AccessibleText(Label).OnClicked(Open)[Row]]
            + SOverlay::Slot().VAlign(VAlign_Bottom).Padding(8,0)[
                SNew(SBox).HeightOverride(2).Visibility_Lambda([Selected]
                    { return Selected.Get() ? EVisibility::HitTestInvisible : EVisibility::Hidden; })[
                    SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(Style.Gold)]]];
    }

    TSharedRef<SButton> GameAction(const TCHAR* Label, FOnClicked Click = {})
    {
        const auto Name = FText::FromString(Label);
        return SNew(SMenuCrestButton).Text(Name).AccessibleText(Name).OnClicked(Click);
    }

    TSharedRef<SWidget> CloseButton(FOnClicked Click, TSharedPtr<SWidget>* FocusButton = nullptr)
    {
        const auto& Style = FMenuStyle::Get();
        const auto Name = FText::FromString(TEXT("Close"));
        const FSlateBrush* Icon = Style.Icon(TEXT("ui-close"));
        const auto Content = Icon->DrawAs == ESlateBrushDrawType::NoDrawType
            ? StaticCastSharedRef<SWidget>(SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(FText::FromString(TEXT("×"))))
            : StaticCastSharedRef<SWidget>(SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Icon)]);
        auto Button = SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).HAlign(HAlign_Center).VAlign(VAlign_Center)
                .ContentPadding(0).AccessibleText(Name).ToolTip(MakeJadeToolTip(Name)).OnClicked(Click)[Content];
        if (FocusButton) *FocusButton = Button;
        return SNew(SBox).WidthOverride(28).HeightOverride(28)[Button];
    }


}

bool AOpenLegendPlayer::ShowMenu(EOpenLegendMenuPage Page)
{
    if (!Session() || (Page != EMenu::Closed && (!bHasPresentedWorld || !Session()->GetView()))) return false;
    if (MenuPage == Page && Page != EMenu::Map && Page != EMenu::Notes) return true;
    if (Page == EMenu::Restart && !Session()->CanRestartScenario()) return false;
    if (!SetOpenLegendReadingPage(*ReadingPanel, Page)) return false;
    if (Page == EMenu::Restart) RestartReviewOwner = Session()->GetPrivateDraftOwner();
    else if (MenuPage == EMenu::Restart) RestartReviewOwner.Reset();
    if (Page != EMenu::Closed && bComposerOpen) CloseWorldComposer();
    SetOpenLegendCraftingOpen(*CraftingPanel, Page == EMenu::Crafting);
    const bool bReviewBuild = Page == EMenu::Building && bPickingBuildSite && BuildDraft && BuildDraft->Site;
    ReleaseInput();
    const EMenu PreviousPage=MenuPage;
    MenuPage = Page;
    if (bReviewBuild)
    {
        bPickingBuildSite = false;
        Outcome.Reset();
    }
    else ResetBuildDraft();
    if (PreviousPage == EMenu::Building) ClearBoundaryBuildPresentation();
    if (Page == EMenu::Allowance) ReadAllowance();
    else if (PreviousPage == EMenu::Allowance)
    {
        ++AllowanceRequest;
        AllowanceStarted = 0.;
        AllowanceFraction.Reset();
        AllowanceText.Reset();
    }
    if (bReviewBuild) ShowBuildReview();
    else if (Page == EMenu::Building) ReadBuildChoices();
    else ++BuildRequest;
    if (SettingsPanel && (Page==EMenu::Settings || Page==EMenu::Controls))
        SetOpenLegendSettingsPage(*SettingsPanel,Page==EMenu::Controls);
    RestoreMenuFocus(PreviousPage,Page);
    if (Page == EMenu::Closed) RestoreSpeechDraft();
    if (WorkspaceTabScroll)
        if (const auto* Tab = WorkspaceTabs.Find(RecordTabFor(Page)))
            WorkspaceTabScroll->ScrollDescendantIntoView(*Tab, false, EDescendantScrollDestination::IntoView, 8);
    return true;
}

void AOpenLegendPlayer::RestoreMenuFocus(EOpenLegendMenuPage Previous, EOpenLegendMenuPage Current)
{
    auto& Slate = FSlateApplication::Get();
    if (Previous == EMenu::Closed && Current != Previous) MenuOpener = Slate.GetKeyboardFocusedWidget();
    if (Current != EMenu::Controls) bExtraCamera = false;
    if (Current == EMenu::Closed)
    {
        const auto Opener = MenuOpener.Pin();
        MenuOpener.Reset();
        if (!Opener || !Opener->SupportsKeyboardFocus() || !Slate.SetKeyboardFocus(Opener))
            Slate.SetAllUserFocusToGameViewport();
        return;
    }
    if (Current == EMenu::Game)
    {
        if (GameReturnButton) Slate.SetKeyboardFocus(GameReturnButton, EFocusCause::Navigation);
        return;
    }
    if (!TaskPane || !TaskClose) return;
    if (Current == EMenu::Crafting) FocusOpenLegendCraftingSearch(*CraftingPanel);

    // A page switch can leave the old child in Slate's focus path even after it is hidden.
    const auto Focused = Slate.GetKeyboardFocusedWidget();
    FWidgetPath Path;
    if (Focused && Focused->IsEnabled() && TaskPane->HasFocusedDescendants()
        && Slate.GeneratePathToWidgetUnchecked(Focused.ToSharedRef(), Path) && Path.ContainsWidget(TaskPane.Get())) return;
    Slate.SetKeyboardFocus(TaskClose, EFocusCause::Navigation);
}

void AOpenLegendPlayer::UpdateAllowanceScope(const FObject& View)
{
    const auto Access = Object(View, TEXT("access"));
    const auto Ai = Object(View, TEXT("ai"));
    const FAllowanceScope Now{String(View, TEXT("worldId")), String(View, TEXT("saveTimeline")),
        String(Object(View, TEXT("player")), TEXT("id")), String(Access, TEXT("scope")),
        NumberOr(Access, TEXT("controlGeneration"), -1.), NumberOr(Ai, TEXT("allowanceLimitUsd"), 0.),
        Bool(Ai, TEXT("llmConfigured"))};
    if (Now == AllowanceScope) return;
    AllowanceScope = Now;
    ++AllowanceRequest;
    AllowanceStarted = 0.;
    AllowanceText.Reset();
    AllowanceError.Reset();
    AllowanceFraction.Reset();
    if (View && MenuPage == EMenu::Allowance) ReadAllowance();
}

void AOpenLegendPlayer::ReadAllowance()
{
    auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    if (!View || AllowanceStarted || AllowanceFraction.IsSet()) return;
    const auto Unavailable = NSLOCTEXT("OpenLegend", "AllowanceUnavailable",
        "Allowance is unavailable.").ToString();
    const double Limit = AllowanceScope.Limit;
    if (!AllowanceScope.bConfigured || Limit <= 0.)
    {
        AllowanceFraction.Reset();
        AllowanceText.Reset();
        AllowanceError = NSLOCTEXT("OpenLegend", "AllowanceDisabled",
            "AI is unavailable. Check the local server’s AI setup and allowance.").ToString();
        return;
    }

    const uint64 Request = ++AllowanceRequest;
    AllowanceStarted = FPlatformTime::Seconds();
    AllowanceError.Reset();
    const TWeakObjectPtr<AOpenLegendPlayer> Weak(this);
    if (!SessionOwner->ReadGet(EOpenLegendRead::Allowance, {}, [Weak, Request, Limit, Unavailable](int32 Code, FObject Result) {
        auto* Player = Weak.Get();
        if (!Player || Request != Player->AllowanceRequest) return;
        Player->AllowanceStarted = 0.;
        const auto Budget = Object(Result, TEXT("budget"));
        if (Code != 200 || !Budget)
        {
            if (Code == 401 || Code == 403)
            {
                Player->AllowanceFraction.Reset();
                Player->AllowanceText.Reset();
            }
            Player->AllowanceError = Unavailable;
            return;
        }
        double Spent, Reserved;
        if (!Number(Budget, TEXT("spentUsd"), Spent) || !Number(Budget, TEXT("reservedUsd"), Reserved))
        {
            Player->AllowanceError = Unavailable;
            return;
        }
        const double Remaining = FMath::Clamp(Limit - Spent - Reserved, 0., Limit);
        Player->AllowanceFraction = float(Remaining / Limit);
        Player->AllowanceText = FString::Printf(TEXT("$%.2f remaining · %s"), Remaining, *String(Budget, TEXT("period")));
    }, [Weak, Request] {
        const auto* Player = Weak.Get();
        return Player && Player->MenuPage == EMenu::Allowance && Request == Player->AllowanceRequest;
    }))
    {
        AllowanceStarted = 0.;
        AllowanceError = Unavailable;
    }
}

void AOpenLegendPlayer::UpdateDeathNotice(const FObject& View)
{
    const auto PlayerView = Object(View, TEXT("player"));
    const auto Death = Object(PlayerView, TEXT("death"));
    const auto Notice = Death ? Death : Object(PlayerView, TEXT("downed"));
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
    for (const auto& Value : Array(PlayerView, TEXT("controls")))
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
    auto* SessionOwner = Session();
    const auto SelectedContact = [Weak]
    {
        const auto* Player = Weak.Get();
        return Player && Player->Scene && Player->Steering.CanControl()
            ? Player->Scene->CurrentContact(Player->Target) : nullptr;
    };
    const auto TradeSubmit = [Weak](TSharedPtr<FJsonObject> Command)
    {
        if (auto* Player = Weak.Get()) return Player->SubmitCommand(MoveTemp(Command));
        return false;
    };
    TradePanel = SessionOwner ? MakeOpenLegendTrade(*SessionOwner, {SelectedContact, CanSubmit, TradeSubmit, Inspect, [Weak, SelectedContact]
        {
            if (auto* P = Weak.Get(); P && Bool(SelectedContact(), TEXT("canTalk")))
                P->OpenWorldComposer(false, P->Target);
        }, CanSubmit, [Weak]
        {
            auto* P = Weak.Get();
            if (!P || !P->ShowMenu(EMenu::Inventory)) return false;
            if (const auto* Tab = P->WorkspaceTabs.Find(RecordTabFor(EMenu::Inventory)))
                FSlateApplication::Get().SetKeyboardFocus(*Tab, EFocusCause::Navigation);
            return true;
        }, [Weak]
        {
            auto* P = Weak.Get();
            auto* Session = P ? P->Session() : nullptr;
            if (Session && P->Steering.CanControl() && !P->CatalogueIsCurrent(Session->GetView()))
            {
                const FString Contact = P->Target;
                P->OpenOffers(Contact, true);
            }
        }})
        : SNullWidget::NullWidget;
    NicknamePanel = SessionOwner ? MakeOpenLegendNickname(*SessionOwner, SelectedContact, Inspect)
        : SNullWidget::NullWidget;
    NotesPanel = SessionOwner ? MakeOpenLegendNotes(*SessionOwner, Inspect) : SNullWidget::NullWidget;
    const auto InitialPlaces = MakeShared<FInitialKnownPlaces>();
    PlacesPanel = SessionOwner ? MakeOpenLegendPlaces(*SessionOwner, InitialPlaces, Inspect,
        [Weak] { return Weak.IsValid() && Weak->CanSubmitWords(); }, Submit,
        [Weak](const FObject& Destination) { if (auto* Player = Weak.Get()) Player->WalkTo(Destination); },
        [Weak](const FObject& Destination) {
            if (auto* Player = Weak.Get())
            {
                auto Goal = MakeShared<FJsonObject>();
                for (const TCHAR* Field : {TEXT("knownPlace"), TEXT("knownPlot")})
                    if (const auto Value = Object(Destination, Field))
                        Goal->SetObjectField(Field, MakeShared<FJsonObject>(*Value));
                Player->CompareRoutes(Goal);
            }
        }) : SNullWidget::NullWidget;
    ReadingPanel = SessionOwner ? MakeOpenLegendReading(*SessionOwner, CanSubmit, Submit, NotesPanel.ToSharedRef(), PlacesPanel.ToSharedRef(),
        FSimpleDelegate::CreateWeakLambda(this, [this] { Escape(); }))
        : SNullWidget::NullWidget;
    CraftingPanel = SessionOwner ? MakeOpenLegendCrafting(*SessionOwner, CanSubmit, Submit,
        FSimpleDelegate::CreateWeakLambda(this, [this] { ShowMenu(EMenu::Closed); })) : SNullWidget::NullWidget;
    if (SessionOwner)
    {
        SetOpenLegendReaderStorage(*ReadingPanel, [Weak](const FString& Contact, const FString& Id, TFunction<bool(bool)> Current) {
            if (auto* P = Weak.Get()) P->OpenStorage(Contact, Id, MoveTemp(Current));
        });
        SetOpenLegendReaderTrade(*ReadingPanel, [Weak](const FString& Id, FObject Source) {
            if (auto* P = Weak.Get()) P->OpenTrade(Id, MoveTemp(Source));
        });
        SetOpenLegendReaderTradeEnding(*ReadingPanel, CanSubmit);
        SetOpenLegendInventoryWriting(*ReadingPanel, [Weak]() -> FObject {
            const auto* Player = Weak.Get();
            return Player ? Player->PendingInventoryWrite() : nullptr;
        });
        SetOpenLegendJournalWriting(*ReadingPanel, CanSubmit, [Weak]() -> FObject {
            const auto* Player = Weak.Get();
            return Player ? Player->RetainedJournalCommand() : nullptr;
        });
    }
    Attack = MakeShared<FOpenLegendAttack>(
        [Weak](TSharedPtr<FJsonObject> Command, const FString& Id)
        {
            auto* Player = Weak.Get();
            return Player && Player->SubmitCommand(MoveTemp(Command), Id);
        },
        CanSubmit,
        [Weak] {
            auto* Player = Weak.Get();
            return Player && Player->Session() ? Player->Session()->NewCommandId() : FString();
        },
        [Weak]
        {
            if (auto* Player = Weak.Get())
            {
                Player->CancelPick();
                Player->bAttackPointerHeld = false;
                Player->ReleaseSteering();
                Player->EndOrbit();
                Player->Outcome.Reset();
            }
        });
    AttackRenewed = [WeakAttack = TWeakPtr<FOpenLegendAttack>(Attack)](const FObject& Sent, const FObject& Result)
    {
        if (const auto Owner = WeakAttack.Pin()) Owner->AcceptRenewal(Sent, Result);
    };
    House = MakeShared<FOpenLegendHouse>(FOpenLegendHouseHost{
        [Weak]() -> UOpenLegendSession* { return Weak.IsValid() ? Weak->Session() : nullptr; },
        [Weak]() -> AOpenLegendScene* { return Weak.IsValid() ? Weak->Scene.Get() : nullptr; },
        CanSubmit,
        [Weak](TSharedPtr<FJsonObject> Command) { return Weak.IsValid() && Weak->SubmitCommand(MoveTemp(Command)); },
        [Weak]
        {
            auto* Player = Weak.Get();
            if (!Player) return;
            if (const auto Command = Object(Player->StopChoice(), TEXT("command")))
                Player->SubmitCommand(MakeShared<FJsonObject>(*Command));
            else Player->StopLocomotion();
        },
        [Weak]
        {
            if (auto* Player = Weak.Get()) Player->ShowMenu(EMenu::Closed);
            FSlateApplication::Get().SetAllUserFocusToGameViewport();
        }});
    const auto HousePanel = House->Panel();
    const auto AttackPanel = MakeOpenLegendAttackPanel(Attack.ToSharedRef(), [Weak](EOpenLegendAimInput Input)
    {
        auto* Player = Weak.Get();
        return Player ? Player->SampleAttackAim(Input, true) : TOptional<FOpenLegendAim>{};
    });
    AttackReviewPanel = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[MakeOpenLegendAttackReview(Attack.ToSharedRef(), AttackReviewCancel)]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[
            SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Visibility_Lambda([this] {
                return Attack && Attack->ShowsReviewSubmission() ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
            })
            .Text(NSLOCTEXT("OpenLegend", "ConfirmAttackPending", "Waiting for the game…"))];
    FString SealPath;
    if (GConfig->GetString(TEXT("OpenLegend.Art"), TEXT("MenuSeal"), SealPath, GGameIni))
    {
        // The public application logo also identifies the game menu before sign-in.
        if (auto* Texture = LoadObject<UTexture2D>(nullptr, *SealPath))
            MenuSeal = FSlateImageBrush(Texture, FVector2f(40, 40));
    }
    const auto Contacts = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[
            SNew(STextBlock).TextStyle(&Style.Label).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                .Text(NSLOCTEXT("OpenLegend", "InViewIntroduction",
                    "Within your character’s sight. Select a name to look closer, or right-click for actions."))]
        + SVerticalBox::Slot().FillHeight(1)[
            SAssignNew(VisibleContacts, SListView<FVisibleContactRow>).ListItemsSource(&ListedContacts)
                .SelectionMode(ESelectionMode::Single).ScrollBarStyle(&Style.ScrollBar)
                .Visibility_Lambda([this] { return ListedContacts.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible; })
                .OnKeyDownHandler_Lambda([this](const FGeometry&, const FKeyEvent& Event) {
                    if (Event.GetKey() != EKeys::Enter || !Steering.CanControl()) return FReply::Unhandled();
                    const auto Selected = VisibleContacts->GetSelectedItems();
                    if (!Selected.IsEmpty()) OpenOffers(Selected[0]->Id, true);
                    return FReply::Handled();
                })
                .OnGenerateRow_Lambda([this](FVisibleContactRow Contact, const TSharedRef<STableViewBase>& Table) -> TSharedRef<ITableRow> {
                    const auto& Skin = FMenuStyle::Get();
                    const auto Name = TAttribute<FText>::CreateLambda([Contact] { return Contact->Name; });
                    const auto Row = SNew(SVisibleContactButton).ButtonStyle(&Skin.MenuRow).ContentPadding(FMargin(8, 4))
                        .HAlign(HAlign_Fill).VAlign(VAlign_Center).AccessibleText(Name)
                        .OnClicked_Lambda([this, Contact] {
                            if (bChoosingContact && Steering.CanControl()) OpenOffers(Contact->Id);
                            return FReply::Handled();
                        })[
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[
                                SNew(SBox).WidthOverride(24).HeightOverride(24)[
                                    SNew(SImage).Image_Lambda([Contact] { return Contact->Icon; })]]
                            + SHorizontalBox::Slot().FillWidth(1)[SNew(SVerticalBox)
                                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Skin.ControlLabel)
                                    .Text(Name).AutoWrapText(true)]
                                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Skin.Body(9))
                                    .ColorAndOpacity(Skin.Muted).AutoWrapText(true).Text_Lambda([Contact] { return Contact->Status; })
                                    .Visibility_Lambda([Contact] { return Contact->Status.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })]]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)[
                                SNew(STextBlock).Font(Skin.Body(9)).ColorAndOpacity(Skin.Muted)
                                    .Text_Lambda([Contact] { return Contact->Count; })
                                    .Visibility_Lambda([Contact] { return Contact->Count.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })]];
                    Row->SetAppearPressed(TAttribute<bool>::CreateLambda([this, Contact] {
                        return VisibleContacts && VisibleContacts->HasKeyboardFocus() && VisibleContacts->IsItemSelected(Contact);
                    }));
                    Row->OpenMenu = [this, Contact](FVector2D At) {
                        if (MenuPage != EMenu::InView || !Session() || !Steering.CanControl() || !Scene || !Scene->CurrentContact(Contact->Id))
                            return;
                        FSelectionHit Hit{};
                        Hit.Contact = Contact->Id;
                        OpenContextForHit(Hit, false, {}, At, true);
                    };
                    return SNew(STableRow<FVisibleContactRow>, Table).Style(&ContactRowStyle()).Padding(FMargin(0, 0, 0, 4))[
                        SNew(SBox).MinDesiredHeight(34)[Row]];
                })]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 20)[
            SNew(SVerticalBox)
            .Visibility_Lambda([this] { return ListedContacts.IsEmpty() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 8)[
                SNew(SBox).WidthOverride(24).HeightOverride(24)[SNew(SImage).Image(Style.Icon(TEXT("ui-inview")))]]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
                SNew(STextBlock).Font(Style.Title(12)).ColorAndOpacity(Style.Ink)
                .Text(NSLOCTEXT("OpenLegend", "InViewEmptyTitle", "Nothing else in view"))]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4, 0, 0)[
                SNew(STextBlock).TextStyle(&Style.Label).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                .Justification(ETextJustify::Center)
                .Text(NSLOCTEXT("OpenLegend", "InViewEmptyDetail", "Only currently visible objects appear here."))]];
    const auto Interactions = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[
            // Keep Trade and Rename under the pointer while a contact's actions arrive.
            SNew(SBox).MaxDesiredHeight(240).HeightOverride_Lambda([this]
                { return Target.IsEmpty() ? FOptionalSize() : FOptionalSize(240.f); })
                .Visibility_Lambda([this] { return IsTradeOpen() ? EVisibility::Collapsed : EVisibility::Visible; })[
                SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar).ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                    .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
                    + SScrollBox::Slot()[SAssignNew(Choices, SVerticalBox)]]]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SBox).Visibility_Lambda([this] {
                return Target.IsEmpty() || IsTradeOpen() ? EVisibility::Collapsed : EVisibility::Visible;
            })[NicknamePanel.ToSharedRef()]]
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
        if (MenuPage == EMenu::Actions && IsTradeOpen())
        {
            const auto Subject = Scene ? Scene->CurrentContact(Target) : nullptr;
            const FString TradeTitle = String(Object(Object(Subject, TEXT("trade")), TEXT("labels")), TEXT("title"));
            if (!TradeTitle.IsEmpty()) return FText::FromString(TradeTitle);
        }
        if (auto* Dest = Algo::FindBy(GameDestinations, MenuPage, &FGameDestination::Page))
            return FText::FromString(Dest->Label);
        if (MenuPage == EMenu::Actions && !TargetName.IsEmpty()) return FText::FromString(TargetName);
        if (MenuPage == EMenu::Events || MenuPage == EMenu::Notes) return FText::FromString(TEXT("Journal"));
        if (MenuPage == EMenu::Inventory) return FText::FromString(TEXT("Character"));
        if (MenuPage == EMenu::Restart) return FText::FromString(TEXT("Restart scenario"));
        if (MenuPage == EMenu::Settings) return FText::FromString(TEXT("Settings & help"));
        if (MenuPage == EMenu::Allowance) return FText::FromString(TEXT("Intelligence & allowance"));
        if (MenuPage == EMenu::Building) return FText::FromString(TEXT("Build"));
        return FText::FromString(MenuPage == EMenu::Controls ? TEXT("Controls")
            : MenuPage == EMenu::InView ? TEXT("In view") : TEXT("Actions"));
    };
    const auto Heading = [&Style](const TCHAR* Label)
    {
        return SNew(STextBlock).Text(FText::FromString(Label)).Font(Style.Body(10)).ColorAndOpacity(Style.Muted);
    };
    const auto Paused = [WorldView] { return Bool(Object(WorldView(), TEXT("clock")), TEXT("paused")); };
    const auto ReviewReminder = [this] {
        const auto View = Session() ? Session()->GetView() : nullptr;
        return MenuPage != EMenu::Journal && !!Object(Object(View, TEXT("player")), TEXT("journalReminder"));
    };
    const auto ShowStopChoice = [this] {
        return Bool(StopChoice(), TEXT("enabled"));
    };
    const auto InView = FOnClicked::CreateWeakLambda(this, [this] { BrowseContacts(); return FReply::Handled(); });
    const auto Actions = FOnClicked::CreateWeakLambda(this, [this] { BrowseActions(); return FReply::Handled(); });
    const auto CanAct = TAttribute<bool>::CreateLambda([this] { return Steering.CanControl(); });
    const auto InViewButton = GameAction(TEXT("In view"), InView);
    InViewButton->SetEnabled(CanAct);
    const auto ActionsButton = GameAction(TEXT("All actions"), Actions);
    ActionsButton->SetEnabled(CanAct);
    const auto Seal = [this]()
    {
        return SNew(SImage).Image(&MenuSeal)
            .Visibility(MenuSeal.GetResourceObject() ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
    };
    auto Tabs = SNew(SHorizontalBox);
    WorkspaceTabs.Reset();
    for (const auto& Dest : GameDestinations)
    {
        const auto Selected = TAttribute<bool>::CreateLambda([this, Page = Dest.Page]
            { return RecordTabFor(MenuPage) == Page; });
        auto Tab = WorkspaceTab(Dest, Go(Dest.Page), Selected);
        WorkspaceTabs.Add(Dest.Page, Tab);
        Tabs->AddSlot().AutoWidth().Padding(2, 0)[Tab];
    }
    // The workspace keeps one navigation row, even before Slate knows its
    // allotted width. At narrow sizes, keyboard focus scrolls that same row.
    const auto WorkspaceNavigation = SNew(SBox).HeightOverride(40).HAlign(HAlign_Center)[
        SAssignNew(WorkspaceTabScroll, SScrollBox).Orientation(Orient_Horizontal)
            .ScrollBarVisibility(EVisibility::Collapsed).AllowOverscroll(EAllowOverscroll::No)
            .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(8)
            + SScrollBox::Slot()[Tabs]];

    const auto GameLabel = [&Style](const TCHAR* Label)
    {
        return SNew(STextBlock).Font(Style.Eyebrow(9)).ColorAndOpacity(Style.Muted).Text(FText::FromString(Label));
    };
    const auto Encyclopedia = GameAction(TEXT("Encyclopedia"));
    Encyclopedia->SetEnabled(false);
    auto Wordmark = Style.Title(18);
    // Slate truncates tracking in points before scaling. Four logical pixels
    // at the normal scale match the browser's 3.84 px for this wordmark.
    Wordmark.LetterSpacing = 223;
    const auto PauseLabel = TAttribute<FText>::CreateLambda([Paused]
        { return FText::FromString(Paused() ? TEXT("Resume") : TEXT("Pause")); });
    const auto GameMenu = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0,14,0,8)[
            SNew(SBox).WidthOverride(40).HeightOverride(40)
                .Visibility(MenuSeal.GetResourceObject() ? EVisibility::HitTestInvisible : EVisibility::Collapsed)[
                    SNew(SOverlay)
                    + SOverlay::Slot()[SNew(SImage).Image(&Style.BrandRing)]
                    + SOverlay::Slot().Padding(4)[Seal()]]]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0,0,0,11)[
            SNew(STextBlock).Font(Wordmark).ColorAndOpacity(Style.Ink).Text(FText::FromString(TEXT("OPEN LEGEND")))]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
            SNew(STextBlock).Font(Style.Action(10.5f)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                .Text_Lambda([Name] { return FText::FromString(Name(TEXT("presentation"), TEXT("worldName"))); })]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 23, 0, 28)[
            SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                .Text_Lambda([Name]
                {
                    const FString Actor = Name(TEXT("player"), TEXT("name"));
                    return Actor.IsEmpty() ? FText::GetEmpty() : FText::FromString(TEXT("Playing as ") + Actor);
                })]
        + SVerticalBox::Slot().AutoHeight()[
            SNew(SBox).MinDesiredHeight(32)[
                SAssignNew(GameReturnButton, SMenuToggleButton).ButtonStyle(&Style.Primary).TextStyle(&Style.ControlLabel)
                    .HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(12, 4))
                    .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
                    .Text(FText::FromString(TEXT("Back to the world"))).OnClicked(Go(EMenu::Closed))]]
        + SVerticalBox::Slot().AutoHeight().Padding(16, 35, 8, 15)[GameLabel(TEXT("YOUR GAME"))]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(8, 0, 8, 6)[
            SNew(SBox).WidthOverride(32).HeightOverride(32)
                .Visibility_Lambda([WorldView] { return Bool(Object(WorldView(), TEXT("access")), TEXT("canPauseWorld"))
                    ? EVisibility::Visible : EVisibility::Collapsed; })[
                    SNew(SButton).ButtonStyle(&Style.Quiet).HAlign(HAlign_Center).VAlign(VAlign_Center)
                        .ContentPadding(0).IsEnabled(CanAct).AccessibleText(PauseLabel).ToolTip(MakeJadeToolTip(PauseLabel))
                        .OnClicked_Lambda([this] { TogglePause(); return FReply::Handled(); })[
                            SNew(SBox).WidthOverride(18).HeightOverride(18)[
                                SNew(SImage).Image_Lambda([Paused, Resume = Style.Icon(TEXT("ui-play")), Pause = Style.Icon(TEXT("ui-pause"))]
                                    { return Paused() ? Resume : Pause; })]]]]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[InViewButton]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[ActionsButton]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 16)[
            SNew(STextBlock).Font(Style.Body(10.5f)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                .Text_Lambda([Name] { return FText::FromString(Name(TEXT("persistence"), TEXT("message"))); })]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[
            SNew(SBox).Visibility_Lambda([this] { return Session() && Session()->CanRestartScenario()
                ? EVisibility::Visible : EVisibility::Collapsed; })[GameAction(TEXT("Restart scenario"), Go(EMenu::Restart))]]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 16)[
            SNew(STextBlock).AutoWrapText(true).Font(Style.Body(10.5f)).ColorAndOpacity(Style.Ink)
                .Visibility_Lambda([WorldView] { return IsInstalledArtRelease(Object(WorldView(), TEXT("presentationRelease")))
                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                .Text(FText::FromString(TEXT("The artwork installed with this game is selected.")))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[GameAction(TEXT("Settings & help"), Go(EMenu::Settings))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[GameAction(TEXT("Controls"), Go(EMenu::Controls))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[Encyclopedia]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[SNew(STextBlock).Font(Style.Body(9.75f))
            .ColorAndOpacity(Style.Muted).Text(FText::FromString(TEXT("Not available yet.")))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[GameAction(TEXT("Intelligence & allowance"), Go(EMenu::Allowance))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 16, 8, 4)[GameLabel(TEXT("WORLD OPPORTUNITIES"))]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[
            SNew(STextBlock).AutoWrapText(true).Font(Style.Body(10.5f)).ColorAndOpacity(Style.Ink)
                .Text_Lambda([this] { return Opportunities; })]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 16, 8, 4)[
            SNew(SBox).Visibility_Lambda([WorldView]
            { return Bool(Object(WorldView(), TEXT("access")), TEXT("controlling")) ? EVisibility::Collapsed : EVisibility::Visible; })[
                GameAction(TEXT("Take control"), FOnClicked::CreateWeakLambda(this, [this]
                { if (Session()) Session()->AcquireControl(true); return FReply::Handled(); }))]]
        + SVerticalBox::Slot().AutoHeight().Padding(8, 4)[
            GameAction(TEXT("Sign out"), FOnClicked::CreateWeakLambda(this, [this]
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

    SettingsPanel = SessionOwner ? MakeOpenLegendSettings(*SessionOwner, Voices, CameraControls, [Weak](const FOpenLegendReveal& Preferences)
    {
        if (auto* Player = Weak.Get(); Player && Player->Scene) Player->Scene->SetRevealPreferences(Preferences);
    }, FSimpleDelegate::CreateWeakLambda(this, [this] { BrowseActions(); })) : SNullWidget::NullWidget;
    const auto WorkspaceSize = [Weak]
    {
        FVector2D Size(1280,800);
        if (auto* Player=Weak.Get())
            if (const auto* Viewport = Player->GetWorld()->GetGameViewport()) Size = OpenLegendHudViewportSize(*Viewport);
        return Size / OpenLegendHudScale(Size);
    };
    const auto NarrowHotbar = [WorkspaceSize]
    {
        const FVector2D Size = WorkspaceSize();
        return Size.X < 720 || Size.Y <= 600;
    };
    const auto Hotbar = SNew(SWrapBox).HAlign(HAlign_Center).InnerSlotPadding(FVector2D(0, 4))
        .PreferredSize_Lambda([WorkspaceSize] { return FMath::Max(1.f, float(WorkspaceSize().X - 16)); });
    const auto CompactHud = [WorkspaceSize] { return WorkspaceSize().X < 1200; };
    const auto HotbarInset = [NarrowHotbar, CompactHud] { return NarrowHotbar() ? 8.f : CompactHud() ? 16.f : 24.f; };
    const auto AddHotkey = [&Hotbar](TSharedRef<SWidget> Widget)
    {
        Hotbar->AddSlot().VAlign(VAlign_Center).Padding(2, 0)[Widget];
    };
    const auto GroupDivider = [&Hotbar, &Style, NarrowHotbar]
    {
        static const FSlateColorBrush Gold(Style.Gold.CopyWithNewOpacity(.65f));
        Hotbar->AddSlot().VAlign(VAlign_Center).Padding(10, 0)[
            SNew(SBox).WidthOverride(1).HeightOverride(40)
                .Visibility_Lambda([NarrowHotbar] { return NarrowHotbar() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                [SNew(SImage).Image(&Gold)]];
    };
    const auto HotTile = [&Style, CompactHud](const FText& Name, const FText& Tooltip, const TCHAR* Icon,
        FOnClicked Click, TAttribute<bool> Selected, TAttribute<bool> Enabled, bool bIntent)
    {
        const auto* Silver = Style.Icon(Icon);
        const auto* Gold = Style.Icon(Icon, true);
        const auto SymbolSize = bIntent ? 24.f : 20.f;
        const auto Button = SNew(SMenuToggleButton).ButtonStyle(&HotbarTile()).ContentPadding(2)
            .HAlign(HAlign_Center).VAlign(VAlign_Center)
            .AccessibleText(Name).ToolTip(MakeJadeToolTip(Tooltip)).IsEnabled(Enabled).OnClicked(Click)[
                SNew(SBox).WidthOverride(SymbolSize).HeightOverride(SymbolSize)[SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
                    [SNew(SImage).Image_Lambda([Selected, Silver, Gold] { return Selected.Get() ? Gold : Silver; })]]];
        Button->SetAppearPressed(Selected);
        return SNew(SBox).WidthOverride_Lambda([CompactHud, bIntent] {
                return FOptionalSize(CompactHud() ? (bIntent ? 40.f : 32.f) : (bIntent ? 52.f : 40.f));
            }).HeightOverride_Lambda([CompactHud, bIntent] {
                return FOptionalSize(CompactHud() ? (bIntent ? 44.f : 36.f) : (bIntent ? 52.f : 40.f));
            })[Button];
    };
    QuickSlots = SessionOwner ? MakeOpenLegendQuickSlots(*SessionOwner, [Weak](const FString& Item, const FString& Name)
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
    AddHotkey(HotTile(FText::FromString(TEXT("Speak")), FText::FromString(TEXT("Speak (Shift+S)")),
        TEXT("ui-speech"), FOnClicked::CreateWeakLambda(this, [this] {
            OpenWorldComposer(false); return FReply::Handled();
        }), Composing(EComposerMode::Speak), true, true));
    AddHotkey(HotTile(FText::FromString(TEXT("Act")), FText::FromString(TEXT("Act (Shift+A)")),
        TEXT("ui-act"), FOnClicked::CreateWeakLambda(this, [this] {
            OpenWorldComposer(true); return FReply::Handled();
        }), Composing(EComposerMode::Act), CanAct, true));
    AddHotkey(HotTile(FText::FromString(TEXT("Combat mode")), FText::FromString(TEXT("Combat mode (Shift+T)")),
        TEXT("ui-attack-mode"), FOnClicked::CreateWeakLambda(this, [this] {
            if (ShowMenu(EMenu::Closed)) Attack->Toggle();
            return FReply::Handled();
        }), TAttribute<bool>::CreateLambda([this] { return Attack && Attack->IsAttackMode(); }),
        TAttribute<bool>::CreateLambda([this] { return Attack && Attack->CanToggle(); }), true));
    GroupDivider();
    for (const auto& Dest : GameDestinations)
    {
        if (Dest.Page == EMenu::Skills || Dest.Page == EMenu::Map) continue;
        const auto DestinationLabel = FText::FromString(Dest.Label);
        const auto Tip = Dest.Shortcut
            ? FText::FromString(FString::Printf(TEXT("%s (%s)"), Dest.Label, Dest.Shortcut)) : DestinationLabel;
        AddHotkey(HotTile(DestinationLabel, Tip, Dest.Icon, Go(Dest.Page), Which(Dest.Page), true, false));
    }
    AddHotkey(HotTile(FText::FromString(TEXT("Building")), FText::FromString(TEXT("Building (B)")),
        TEXT("ui-build"), Go(EMenu::Building), Which(EMenu::Building), true, false));
    const auto GameName = FText::FromString(TEXT("Game menu"));
    auto GameTile = SNew(SMenuToggleButton).ButtonStyle(&HotbarTile()).ContentPadding(3).AccessibleText(GameName)
        .ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Game menu (Esc)")))).OnClicked_Lambda([this] {
            ShowMenu(MenuPage == EMenu::Game ? EMenu::Closed : EMenu::Game); return FReply::Handled();
        })[MenuSeal.GetResourceObject() ? StaticCastSharedRef<SWidget>(SNew(SOverlay)
            + SOverlay::Slot()[SNew(SImage).Image(&Style.LauncherRing)]
            + SOverlay::Slot().Padding(2)[Seal()]) :
            StaticCastSharedRef<SWidget>(SNew(SImage).Image(Style.Icon(TEXT("structure-campfire"))))];
    GameTile->SetAppearPressed(Which(EMenu::Game));
    AddHotkey(SNew(SBox).WidthOverride_Lambda([CompactHud] { return FOptionalSize(CompactHud() ? 32.f : 40.f); })
        .HeightOverride_Lambda([CompactHud] { return FOptionalSize(CompactHud() ? 36.f : 40.f); })[GameTile]);

    const auto HotbarClearance = [NarrowHotbar, HotbarInset, Bar = TWeakPtr<SWidget>(Hotbar)]
    {
        // Before the first prepass, reserve the expected one or two rows.
        const auto Slots = Bar.Pin();
        return HotbarInset() + 12. + FMath::Max(NarrowHotbar() ? 92. : 52., Slots ? Slots->GetDesiredSize().Y : 0.);
    };
    const auto IsDockedTask = [this]
    {
        return MenuPage == EMenu::Settings || MenuPage == EMenu::Controls
            || MenuPage == EMenu::Restart || MenuPage == EMenu::InView
            || MenuPage == EMenu::Building;
    };
    const auto IsSettings = [this] { return MenuPage == EMenu::Controls || MenuPage == EMenu::Settings; };
    const auto AtEntry = [this] { return !bHasPresentedWorld || !Session() || !Session()->GetView(); };
    const auto HouseShown = [this, AtEntry]
    {
        return !AtEntry() && MenuPage == EMenu::Closed && !bComposerOpen && !bPickingBuildSite && DeathMessage.IsEmpty()
            && House && House->IsOpen() && (!Attack || !Attack->ShowsControls());
    };
    const auto InWorld = [AtEntry] { return AtEntry() ? EVisibility::Collapsed : EVisibility::SelfHitTestInvisible; };
    const auto NoticesVisible = [this, AtEntry] {
        return !AtEntry() && !bComposerOpen && DeathMessage.IsEmpty() && MenuPage == EMenu::Closed;
    };
    const auto OfferSignIn = [this] { return Session() && Session()->CanSignIn(); };
    const auto SignInCopy = [OfferSignIn] { return OfferSignIn() ? EVisibility::Visible : EVisibility::Collapsed; };
    const auto OpenPage = [this](EMenu Page) { return FSimpleDelegate::CreateWeakLambda(this, [this, Page] { ShowMenu(Page); }); };
    const auto TaskNavigation = MakeShared<FNavigationMetaData>();
    TaskNavigation->SetNavigationWrap(EUINavigation::Next);
    TaskNavigation->SetNavigationWrap(EUINavigation::Previous);
    for (auto Navigation : {EUINavigation::Left, EUINavigation::Right, EUINavigation::Up, EUINavigation::Down})
        TaskNavigation->SetNavigationStop(Navigation);
    const auto Tight = TAttribute<bool>::CreateLambda([WorkspaceSize] { return WorkspaceSize().X < 560; });
    const auto Narrow = TAttribute<bool>::CreateLambda(NarrowHotbar);
    const auto PlainWidth = TAttribute<float>::CreateLambda([WorkspaceSize, Tight, Narrow] {
        if (Tight.Get()) return float(FMath::Max(1., WorkspaceSize().X - 68));
        return Narrow.Get() ? 210.f : 284.f;
    });
    const auto HudInsets = TAttribute<FMargin>::CreateLambda([NarrowHotbar] { return FMargin(NarrowHotbar() ? 8 : 24); });
    const auto Introduction = SNew(SBox).Visibility(EVisibility::SelfHitTestInvisible);
    const auto CharacterHud = SessionOwner ? MakeOpenLegendCharacterHud(*SessionOwner, OpenPage(EMenu::Character),
        FSimpleDelegate::CreateWeakLambda(this, [this] { ToggleCameraAngleLock(); }),
        TAttribute<bool>::CreateLambda([Weak] { return Weak.IsValid() && Weak->bRotationLocked; }),
        Narrow, PlainWidth) : SNullWidget::NullWidget;
    const auto MapCorner = SessionOwner ? MakeOpenLegendMapCorner(*SessionOwner, Scene, OpenPage(EMenu::Map), InitialPlaces, Narrow, Tight)
        : SNullWidget::NullWidget;
    const auto Overview = SessionOwner ? MakeOpenLegendHudOverview(CharacterHud, MapCorner, Introduction,
        Tight, HudInsets, [HotbarClearance] { return HotbarClearance() + 60; }) : SNullWidget::NullWidget;
    const auto TaskMargins = [this, IsDockedTask, NarrowHotbar, HotbarClearance, Condition = TWeakPtr<SWidget>(CharacterHud)](FVector2D Size)
    {
        const double Bar = HotbarClearance();
        if (IsRecord(MenuPage))
        {
            if (NarrowHotbar())
            {
                const auto ConditionPlate = Condition.Pin();
                const bool bFittedFrame = ConditionPlate && !OpenLegendFittedCharacterHudSize(*ConditionPlate).IsZero();
                const double ConditionBottom = (bFittedFrame ? 0. : 8.) + (ConditionPlate ? ConditionPlate->GetDesiredSize().Y : 0.);
                const double BelowHud = FMath::Max(52., ConditionBottom + 8.) + 48.;
                // Keep the top HUD visible while it leaves 320 units to read.
                // Shorter viewports give that reading space to the active task.
                const double Top = FMath::Max(8., FMath::Min(BelowHud, Size.Y - Bar - 320.));
                return FMargin(12, Top, 12, Bar);
            }
            // The approved desktop workspace is centered 12 units high and
            // reserves at least 160 units total for the world and hotbar.
            const double Height = FMath::Min(848., Size.Y - 160.);
            const double Top = (Size.Y - Height) * .5 - 12.;
            return FMargin(24, Top, 24, FMath::Max(Bar, Size.Y - Height - Top));
        }
        if (!IsDockedTask()) return FMargin(16, 0, 16, Bar);
        // Match the right-side task panel below the map. Short windows use the
        // full-width scrolling sheet above the hotbar, as in the browser.
        if (NarrowHotbar())
            return FMargin(8, FMath::Clamp(Size.Y - Bar - 316., 8., 156.), 8, Bar);
        if (MenuPage == EMenu::Building)
            return FMargin(92, 174, FMath::Max(0., Size.X - 428.), FMath::Max(Bar, Size.Y - 692.));
        if (MenuPage == EMenu::Restart)
            return FMargin(FMath::Max(0., Size.X - 504. - 92.), 252, 92, FMath::Max(Bar, Size.Y - 656.));
        if (MenuPage == EMenu::InView)
        {
            const double Top = FMath::Min(250., Size.Y - Bar - 260.);
            return FMargin(FMath::Max(0., Size.X - 336. - 92.), Top, 92, FMath::Max(Bar, Size.Y - Top - 404.));
        }
        return FMargin(FMath::Max(0., Size.X - 504. - 92.), 250, 92, 168);
    };
    const auto WorldNotices = SessionOwner ? MakeOpenLegendWorldNotices(*SessionOwner, OpenPage(EMenu::Journal), WorkspaceSize, HotbarClearance,
        TAttribute<bool>::CreateLambda([this, NoticesVisible]{ return NoticesVisible() && !ContextPopup.IsValid(); }),
        Introduction, [Condition = TWeakPtr<SWidget>(CharacterHud)] {
            const auto ConditionPlate = Condition.Pin();
            return ConditionPlate ? OpenLegendFittedCharacterHudSize(*ConditionPlate) : FVector2D::ZeroVector;
        })
        : SNullWidget::NullWidget;
    const auto QuickView = SessionOwner ? MakeOpenLegendEventQuickView(*SessionOwner, OpenPage(EMenu::Events),
        FSimpleDelegate::CreateWeakLambda(this, [this] { Voices.Dismiss(); }), Hotbar, WorkspaceSize, HotbarClearance)
        : SNullWidget::NullWidget;
    const auto ComposerPanel = BuildWorldComposer([WorkspaceSize, HotbarClearance] {
        FVector2D Space = WorkspaceSize();
        Space.Y -= FMath::Max(92., HotbarClearance());
        return Space;
    });
    const auto SpeechControls = SNew(SVerticalBox)
        .Visibility_Lambda([this, AtEntry] {
            return !AtEntry() && (Voices.HasPlayback() || Voices.HasMisses() || Voices.Suspended())
                ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
        })
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[
            SNew(SMenuCrestButton)
                .Visibility_Lambda([this] { return Voices.HasPlayback() || Voices.Suspended() ? EVisibility::Visible : EVisibility::Collapsed; })
                .Text_Lambda([this] { return FText::FromString(Voices.Suspended() ? TEXT("Show speech") : TEXT("Stop playback")); })
                .OnClicked_Lambda([this] {
                    if (Voices.Suspended()) Voices.Suspend(false);
                    else Voices.Stop();
                    return FReply::Handled();
                })]
        + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
            .Visibility_Lambda([this] { return Voices.HasMisses() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })
            + SHorizontalBox::Slot().AutoWidth()[SNew(SMenuCrestButton).Text_Lambda([this] { return Voices.MissNotice(); })
                .ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Read speech in Journal events"))))
                .OnClicked_Lambda([this] {
                    if (ShowMenu(EMenu::Journal) && ReadingPanel) OpenLegendFilterSpeech(*ReadingPanel);
                    return FReply::Handled();
                })]
            + SHorizontalBox::Slot().AutoWidth()[SNew(SMenuCrestButton).Text(FText::FromString(TEXT("Dismiss")))
                .OnClicked_Lambda([this] { Voices.Dismiss(); return FReply::Handled(); })]];
    const auto Occupied = [this, CharacterHud, MapCorner, QuickView, ComposerPanel, SpeechControls, AttackPanel, HousePanel, HouseShown, HotbarClearance, WorldNotices, NoticesVisible](
        const FGeometry& Area, TArray<FSlateRect>& Blocks)
    {
        const auto Size = Area.GetLocalSize();
        const auto Block = [&](const TSharedPtr<SWidget>& Panel)
        {
            if (!Panel || !Panel->GetVisibility().IsVisible()) return;
            const auto& Frame = Panel->GetCachedGeometry();
            const auto From = Area.AbsoluteToLocal(Frame.LocalToAbsolute(FVector2D::ZeroVector));
            const auto To = Area.AbsoluteToLocal(Frame.LocalToAbsolute(Frame.GetLocalSize()));
            if (To.X > From.X && To.Y > From.Y) Blocks.Emplace(From.X, From.Y, To.X, To.Y);
        };
        Blocks.Emplace(0, Size.Y - HotbarClearance(), Size.X, Size.Y);
        Block(CharacterHud);
        Block(MapCorner);
        Block(SpeechControls);
        Block(QuickView);
        if (bComposerOpen) Block(ComposerPanel);
        if (NoticesVisible()) VisitOpenLegendNotices(*WorldNotices, Block);
        if (MenuPage == EMenu::Game) Blocks.Emplace(Size.X - 428, 24, Size.X, Size.Y);
        else if (MenuPage != EMenu::Closed) Block(TaskPane);
        if (ContextPopup.IsValid()) Block(ContextContent.Pin());
        if (Attack && Attack->BlocksSteering()) Block(AttackReviewPanel);
        else if (Attack && Attack->ShowsControls() && MenuPage == EMenu::Closed) Block(AttackPanel);
        else if (HouseShown()) Block(HousePanel);
        Block(ActionNotices);
    };
    const auto Content = SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
        + SOverlay::Slot()[SNew(SBox).Visibility_Lambda(InWorld)[
            Scene ? MakeOpenLegendBodyHealthHud(*this, *Scene) : SNullWidget::NullWidget]]
        + SOverlay::Slot()[SNew(SBox).Visibility_Lambda(InWorld)[
            Scene ? OpenLegendSpeech::MakeSpeechHud(*this, *Scene, Voices, Occupied) : SNullWidget::NullWidget]]
        + SOverlay::Slot()[SNew(SBox).Visibility_Lambda(InWorld)[Overview]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(8)[SpeechControls]
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom)[
            SNew(SBox).Visibility_Lambda(InWorld)[QuickView]]
        + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)[
            SNew(SBox).Visibility_Lambda([NoticesVisible] { return NoticesVisible() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })[
                WorldNotices]]
        + SOverlay::Slot()[BuildWorldHover()]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(TAttribute<FMargin>::CreateLambda(
            [HotbarClearance] { return FMargin(0, 0, 0, FMath::Max(92., HotbarClearance())); }))[
            ComposerPanel]
        + SOverlay::Slot()[
            SNew(SBorder).HAlign(HAlign_Center).VAlign(VAlign_Center)
            .Visibility_Lambda([AtEntry] { return AtEntry() ? EVisibility::Visible : EVisibility::Collapsed; })
            .BorderImage(&Style.EntryBackdrop).Padding(0)[
                SNew(SBox).WidthOverride_Lambda([WorkspaceSize]
                { return FOptionalSize(FMath::Clamp(WorkspaceSize().X - 32., 1., 440.)); })[
                    SNew(SJadePane).Padding_Lambda([WorkspaceSize] { return FMargin(WorkspaceSize().X <= 480 || WorkspaceSize().Y <= 480 ? 26 : 34); })[
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[
                            SNew(SBox).MinDesiredHeight(16)[
                                SNew(STextBlock).Font(Style.Eyebrow(9)).ColorAndOpacity(Style.Gold)
                                    .Text(FText::FromString(TEXT("WELCOME")))]]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 24)[
                            SNew(SBox).MinDesiredHeight(32)[
                                SNew(STextBlock).Font(Style.Title(21)).ColorAndOpacity(Style.Ink)
                                    .Text(FText::FromString(TEXT("Open Legend")))]]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[
                            SNew(SBox).MinDesiredHeight(24).Visibility_Lambda(SignInCopy)[
                                SNew(STextBlock).Font(Style.Title(15)).ColorAndOpacity(Style.Ink)
                                    .Text(FText::FromString(TEXT("Enter your world")))]]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 24)[
                            SNew(SBox).MinDesiredHeight(20).Visibility_Lambda(SignInCopy)[
                                SNew(STextBlock).Font(Style.Body(10.5f)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                                    .Text(FText::FromString(TEXT("Sign in with an account that has access to this world.")))]]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[
                            SNew(STextBlock).Font(Style.Body(10.5f)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                            .Visibility_Lambda([this, OfferSignIn] { return OfferSignIn() && Session()->GetStatus().IsEmpty()
                                ? EVisibility::Collapsed : EVisibility::Visible; })
                            .Text_UObject(this, &AOpenLegendPlayer::HudLine)]
                        + SVerticalBox::Slot().AutoHeight()[
                            SNew(SBox).MinDesiredHeight(32).Visibility_Lambda(SignInCopy)[
                                SNew(SMenuToggleButton).ButtonStyle(&Style.Primary).HAlign(HAlign_Center).VAlign(VAlign_Center)
                                .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
                                .ContentPadding(FMargin(12, 4))
                                .AccessibleText(FText::FromString(TEXT("Sign in"))).OnClicked_Lambda([this]
                                { if (Session()) Session()->SignIn(); return FReply::Handled(); })[
                                    SNew(STextBlock).TextStyle(&Style.ControlLabel)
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
                                SNew(STextBlock).Font(Style.Body(10)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                                .LineHeightPercentage(1.15f)
                                .Text(FText::FromString(TEXT("Have an invitation? Open your invitation link before signing in.")))]]]]]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(TAttribute<FMargin>::CreateLambda(
            [HotbarClearance] { return FMargin(12, 12, 12, HotbarClearance()); }))[
            SNew(SBox).WidthOverride_Lambda([WorkspaceSize] { return FOptionalSize(FMath::Min(512., WorkspaceSize().X - 24.)); })
            .MaxDesiredHeight_Lambda([WorkspaceSize] { return FOptionalSize(WorkspaceSize().Y * .5); })
            .Visibility_Lambda([this, AtEntry]
            { return !AtEntry() && MenuPage == EMenu::Closed && !DeathMessage.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SJadePane).Padding(16)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                    .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(8)
                + SScrollBox::Slot()[SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Title(15)).ColorAndOpacity(Style.Ink)
                        .AutoWrapText(true).Text_Lambda([this] { return DeathMessage; })]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 8)[SNew(STextBlock).Font(Style.Body(10.5f)).ColorAndOpacity(Style.Ink)
                        .Visibility_Lambda([this] { return DeathPossessions.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                        .AutoWrapText(true).Text_Lambda([this] { return DeathPossessions; })]
                    + SVerticalBox::Slot().AutoHeight()[
                        SNew(SMenuToggleButton).ButtonStyle(&Style.Primary).TextStyle(&Style.ControlLabel).HAlign(HAlign_Center)
                        .VAlign(VAlign_Center).ContentPadding(FMargin(12, 4))
                        .Visibility_Lambda([this] { return ReturnAfterDeath ? EVisibility::Visible : EVisibility::Collapsed; })
                        .Text_Lambda([this] { return FText::FromString(String(ReturnAfterDeath, TEXT("label"))); })
                        .IsEnabled_Lambda([this] { return Bool(ReturnAfterDeath, TEXT("enabled")) && CanSubmitCommand(); })
                        .OnClicked_Lambda([this]
                        {
                            const auto Command = Object(ReturnAfterDeath, TEXT("command"));
                            if (Command && Bool(ReturnAfterDeath, TEXT("enabled"))) SubmitCommand(MakeShared<FJsonObject>(*Command));
                            return FReply::Handled();
                        })]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[
                        SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                        .Visibility_Lambda([this] { return ReturnAfterDeath && !Bool(ReturnAfterDeath, TEXT("enabled"))
                            ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                        .Text_Lambda([this] { return FText::FromString(String(ReturnAfterDeath, TEXT("reason"))); })]]]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(14)[
            SAssignNew(ActionNotices, SBorder).BorderImage(&Style.Hud).Padding(8).ForegroundColor(Style.Ink)
            .Visibility_Lambda([this, AtEntry, ReviewReminder, ShowStopChoice] {
                if (AtEntry()) return EVisibility::Collapsed;
                if ((Storage && Storage->Phase == EStoragePhase::Offer) || ReviewReminder() || ShowStopChoice() || CanStopLocomotion() || CurrentTrip()) return EVisibility::Visible;
                return HasVisibleOutcome() || ShowsPendingNotice()
                    ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
            })[SNew(SBox).MaxDesiredWidth(320)[SNew(SVerticalBox)
                // Anchor the offer above transient notices. If a notice expires
                // under the pointer, the same click must not walk into the world.
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)[
                    SNew(SHorizontalBox)
                    .Visibility_Lambda([this] { return Storage && Storage->Phase == EStoragePhase::Offer
                        ? EVisibility::Visible : EVisibility::Collapsed; })
                    + SHorizontalBox::Slot().AutoWidth()[
                        SAssignNew(StorageOffer, SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
                        .Text(FText::FromString(TEXT("Walk to and open")))
                        .IsEnabled_Lambda([this] { return Steering.CanControl(); })
                        .OnClicked_Lambda([this] { WalkToStorage(); return FReply::Handled(); })]
                    + SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[
                        SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Routes")))
                        .AccessibleText(FText::FromString(TEXT("Compare routes to this container")))
                        .OnClicked_Lambda([this] {
                            if (StorageCurrent(Storage, EStoragePhase::Offer)) CompareRoutes(StorageDestination());
                            return FReply::Handled();
                        })]
                    + SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[
                        SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Dismiss")))
                        .OnClicked_Lambda([this] { EndStorage(); return FReply::Handled(); })]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).TextStyle(&Style.Label).WrapTextAt(290.f)
                    .Visibility_Lambda([this] { return CurrentTrip() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                    .Text_Lambda([this] { return TripSummary(); })]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[
                    SNew(SMenuCrestButton)
                    .Visibility_Lambda([this] {
                        return Bool(CurrentTrip(), TEXT("canCompare")) ? EVisibility::Visible : EVisibility::Collapsed;
                    })
                    .Text_Lambda([this] { return FText::FromString(Bool(CurrentTrip(), TEXT("required"))
                        ? TEXT("Choose a route") : TEXT("Compare routes")); })
                    .OnClicked_Lambda([this] { CompareRoutes(); return FReply::Handled(); })]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[
                    SNew(SMenuCrestButton).Text_Lambda([this] {
                        return StorageWalking() ? NSLOCTEXT("OpenLegend", "StopStorageWalk", "Stop walking")
                            : NSLOCTEXT("OpenLegend", "StopLocomotion", "Stop moving");
                    })
                    .Visibility_Lambda([this] { return CanStopLocomotion() ? EVisibility::Visible : EVisibility::Collapsed; })
                    .OnClicked_Lambda([this] { StopLocomotion(); return FReply::Handled(); })]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[
                    SNew(SMenuCrestButton).Text_Lambda([this] { return FText::FromString(String(StopChoice(), TEXT("label"))); })
                    .Visibility_Lambda([ShowStopChoice] { return ShowStopChoice() ? EVisibility::Visible : EVisibility::Collapsed; })
                    .IsEnabled_Lambda([this] { return CanSubmitCommand(); })
                    .OnClicked_Lambda([this] {
                        const auto Choice = StopChoice();
                        if (const auto Command = Object(Choice, TEXT("command")); Command && Bool(Choice, TEXT("enabled")))
                            SubmitCommand(MakeShared<FJsonObject>(*Command));
                        return FReply::Handled();
                    })]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[
                    SNew(SMenuCrestButton).Text_Lambda([this] {
                        const auto View = Session() ? Session()->GetView() : nullptr;
                        const auto Reminder = Object(Object(View, TEXT("player")), TEXT("journalReminder"));
                        return Bool(Reminder, TEXT("otherDue"))
                            ? NSLOCTEXT("OpenLegend", "JournalReminders", "Journal reminders")
                            : NSLOCTEXT("OpenLegend", "JournalReminder", "Journal reminder");
                    })
                    .Visibility_Lambda([ReviewReminder] { return ReviewReminder() ? EVisibility::Visible : EVisibility::Collapsed; })
                    .OnClicked_Lambda([this] {
                        ShowMenu(EMenu::Journal);
                        if (MenuPage == EMenu::Journal && ReadingPanel) OpenOpenLegendPlans(*ReadingPanel, true);
                        return FReply::Handled();
                    })]
                + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).WrapTextAt(290.f)
                    .Visibility_Lambda([this] { return !HasVisibleOutcome() && !ShowsPendingNotice()
                        ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                    .Text_Lambda([this] { return FText::FromString(HasVisibleOutcome() ? Outcome : TEXT("Waiting for the game to confirm your request…")); })]
                ]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(TAttribute<FMargin>::CreateLambda(
            [NarrowHotbar, HotbarClearance] { return FMargin(16, 12, NarrowHotbar() ? 16 : 64, HotbarClearance()); }))[
            SNew(SBox).WidthOverride_Lambda([WorkspaceSize, NarrowHotbar] {
                return FOptionalSize(FMath::Clamp(WorkspaceSize().X - (NarrowHotbar() ? 32. : 80.), 1., 360.)); })
            .MaxDesiredHeight_Lambda([WorkspaceSize] { return FOptionalSize(WorkspaceSize().Y * .55); })
            .Visibility_Lambda([this, AtEntry] { return !AtEntry() && MenuPage == EMenu::Closed && !bComposerOpen
                && !bPickingBuildSite && DeathMessage.IsEmpty() && Attack && Attack->ShowsControls() ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SJadePane).Padding(12)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                    + SScrollBox::Slot()[AttackPanel]]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(TAttribute<FMargin>::CreateLambda(
            [NarrowHotbar, HotbarClearance] { return FMargin(16, 12, NarrowHotbar() ? 16 : 64, HotbarClearance()); }))[
            SNew(SBox).WidthOverride_Lambda([WorkspaceSize, NarrowHotbar] {
                return FOptionalSize(FMath::Clamp(WorkspaceSize().X - (NarrowHotbar() ? 32. : 80.), 1., 340.)); })
            .MaxDesiredHeight_Lambda([WorkspaceSize] { return FOptionalSize(WorkspaceSize().Y * .55); })
            .Visibility_Lambda([HouseShown] { return HouseShown() ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SJadePane).Padding(14)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                    + SScrollBox::Slot()[HousePanel]]]]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Fill).Padding(TAttribute<FMargin>::CreateLambda(
            [HotbarClearance] { return FMargin(12, 24, 92, FMath::Max(108., HotbarClearance())); }))[
            SNew(SBox).WidthOverride_Lambda([WorkspaceSize] {
                return FOptionalSize(FMath::Min(336., FMath::Max(1., WorkspaceSize().X - 112.))); })
                .Visibility_Lambda([this, AtEntry]
                { return MenuPage == EMenu::Game && !AtEntry() ? EVisibility::Visible : EVisibility::Collapsed; })[
                SNew(SJadePane).Padding(FMargin(18, 20, 15, 12)).AddMetaData(TaskNavigation)[
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                            SNew(STextBlock).Font(Style.Title(20)).ColorAndOpacity(Style.Ink).Text(FText::FromString(TEXT("Game")))]
                        + SHorizontalBox::Slot().AutoWidth()[CloseButton(Go(EMenu::Closed))]]
                    + SVerticalBox::Slot().FillHeight(1)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                        .ScrollBarThickness(FVector2D(3, 3)).ScrollBarPadding(FMargin(0))
                        .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(8)
                        + SScrollBox::Slot()[GameMenu]]]]]
        + SOverlay::Slot().Padding(TAttribute<FMargin>::CreateLambda(
            [TaskMargins,WorkspaceSize] { return TaskMargins(WorkspaceSize()); }))[
            SNew(SBox).Visibility(EVisibility::SelfHitTestInvisible).HAlign(HAlign_Center).VAlign(VAlign_Center)[
            SNew(SBox).WidthOverride_Lambda([this,WorkspaceSize,IsDockedTask,TaskMargins] {
                const auto Size = WorkspaceSize();
                if (IsDockedTask()) return FOptionalSize(Size.X - TaskMargins(Size).GetTotalSpaceAlong<Orient_Horizontal>());
                if (IsRecord(MenuPage))
                    return FOptionalSize(FMath::Max(1., FMath::Min(1152., Size.X - TaskMargins(Size).GetTotalSpaceAlong<Orient_Horizontal>())));
                return FOptionalSize(FMath::Clamp(Size.X - 48., 1., MenuPage == EMenu::Actions ? 680. : 510.)); })
            .HeightOverride_Lambda([this,WorkspaceSize,IsDockedTask,TaskMargins] {
                const auto Size = WorkspaceSize();
                if (IsDockedTask() || IsRecord(MenuPage))
                    return FOptionalSize(FMath::Max(1., Size.Y - TaskMargins(Size).GetTotalSpaceAlong<Orient_Vertical>()));
                return FOptionalSize(); })
            .MaxDesiredHeight_Lambda([WorkspaceSize,TaskMargins] {
                const auto Size = WorkspaceSize();
                return FOptionalSize(FMath::Max(1., Size.Y - TaskMargins(Size).GetTotalSpaceAlong<Orient_Vertical>())); })
            .Visibility_Lambda([this, AtEntry] { return !AtEntry() && MenuPage != EMenu::Closed && MenuPage != EMenu::Game ? EVisibility::Visible : EVisibility::Collapsed; })[
                SAssignNew(TaskPane, SJadePane).Padding(FMargin(16)).AddMetaData(TaskNavigation)[
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0,0,0,8)[
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SOverlay)
                            + SOverlay::Slot()[SNew(STextBlock).Font(Style.Title(21)).ColorAndOpacity(Style.Ink)
                                .Visibility_Lambda([this] { return IsRecord(MenuPage) ? EVisibility::Collapsed : EVisibility::Visible; })
                                .Text_Lambda(PageTitle)]
                            + SOverlay::Slot()[SNew(SBox).Visibility_Lambda([this] { return IsRecord(MenuPage) ? EVisibility::Visible : EVisibility::Collapsed; })[WorkspaceNavigation]]]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[CloseButton(Go(EMenu::Closed), &TaskClose)]]
                    + SVerticalBox::Slot().FillHeight(1).Padding(TAttribute<FMargin>::CreateLambda([this] {
                        if (MenuPage == EMenu::Map) return FMargin(10, 14, 10, 23);
                        return IsRecord(MenuPage) ? FMargin(8, 12, 8, 0) : FMargin(0);
                    }))[SNew(SOverlay)
                        + SOverlay::Slot()[SNew(SVerticalBox).Visibility_Lambda([this]
                            { return IsRecord(MenuPage) && MenuPage != EMenu::Crafting ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })
                            + SVerticalBox::Slot().FillHeight(1)[ReadingPanel.ToSharedRef()]]
                        + SOverlay::Slot()[SNew(SVerticalBox).Visibility(VisibleWhen(EMenu::Crafting))
                            + SVerticalBox::Slot().FillHeight(1)[CraftingPanel.ToSharedRef()]
                            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                                .Text_Lambda([this]{return FText::FromString(Outcome);})]]
                        + SOverlay::Slot()[SNew(SBox).Visibility_Lambda([IsSettings] {
                            return IsSettings() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
                        })[SettingsPanel.ToSharedRef()]]
                        + SOverlay::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::InView))[Contacts]]
                        + SOverlay::Slot()[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar).Visibility_Lambda([this, IsSettings]
                            { return IsRecord(MenuPage) || IsSettings() || MenuPage == EMenu::InView ? EVisibility::Collapsed : EVisibility::Visible; })
                        + SScrollBox::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::Restart))[BuildRestartPanel()]]
                        + SScrollBox::Slot()[SNew(SVerticalBox).Visibility(VisibleWhen(EMenu::Building))
                            + SVerticalBox::Slot().AutoHeight()[BuildConstructionPanel()]]
                        + SScrollBox::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::Allowance))[SNew(SVerticalBox)
                            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[SNew(STextBlock)
                                .Font(Style.Title(15)).ColorAndOpacity(Style.Ink)
                                .Text(NSLOCTEXT("OpenLegend", "AllowanceHeading", "Usage remaining"))]
                            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[SNew(SMenuReadRegion)
                                .WaitingSince_Lambda([this] { return !AllowanceFraction.IsSet() ? AllowanceStarted : 0.; })[
                                    SNew(SVerticalBox)
                                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[SNew(STextBlock)
                                        .TextStyle(&Style.Label).AutoWrapText(true).Text_Lambda([this] { return FText::FromString(AllowanceText); })]
                                    + SVerticalBox::Slot().AutoHeight()[SNew(SBox).HeightOverride(6)
                                        .Visibility_Lambda([this] { return AllowanceFraction.IsSet() ? EVisibility::Visible : EVisibility::Collapsed; })[
                                            SNew(SProgressBar).Style(&Style.Progress).Percent_Lambda([this] { return AllowanceFraction; })]]]]
                            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[SNew(STextBlock)
                                .TextStyle(&Style.Label).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                                .Visibility_Lambda([this] { return AllowanceError.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                                .Text_Lambda([this] { return FText::FromString(AllowanceError); })]]]
                        + SScrollBox::Slot()[SNew(SBox).Visibility(VisibleWhen(EMenu::Actions))[Interactions]]]]]]]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom)
            .Padding(TAttribute<FMargin>::CreateLambda([HotbarInset] { return FMargin(0, 0, 0, HotbarInset()); }))[
            SNew(SBox)
            .Visibility_Lambda([AtEntry] { return AtEntry() ? EVisibility::Collapsed : EVisibility::Visible; })[Hotbar]]
        // Bags leave the hotbar clear. The transfer dialog blocks it while an amount is being edited.
        + SOverlay::Slot()[SessionOwner ? MakeOpenLegendInventoryWindows(*ReadingPanel, WorkspaceSize,
            [TaskMargins, WorkspaceSize] { return TaskMargins(WorkspaceSize()).Top; }, HotbarClearance) : SNullWidget::NullWidget]
        + SOverlay::Slot()[
            // Actions and world input share the review. Keep its opener alive underneath it.
            SNew(SBorder).HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(16)
            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(FLinearColor(0, 0, 0, .48f))
            .OnMouseButtonDown_Lambda([](const FGeometry&, const FPointerEvent&) { return FReply::Handled(); })
            .Visibility_Lambda([this, AtEntry] {
                return !AtEntry() && DeathMessage.IsEmpty() && Attack && Attack->BlocksSteering()
                    ? EVisibility::Visible : EVisibility::Collapsed;
            })[
                SNew(SBox).AddMetaData(TaskNavigation)
                .WidthOverride_Lambda([WorkspaceSize] { return FOptionalSize(FMath::Clamp(WorkspaceSize().X - 32., 1., 400.)); })
                .MaxDesiredHeight_Lambda([WorkspaceSize] { return FOptionalSize(FMath::Max(1., WorkspaceSize().Y - 32.)); })[
                    SNew(SJadePane).Padding(16)[
                        SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                        .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
                        + SScrollBox::Slot()[AttackReviewPanel.ToSharedRef()]]]]];
    if (auto* Viewport = GetWorld()->GetGameViewport())
    {
        Hud = SNew(SDPIScaler).Visibility(EVisibility::SelfHitTestInvisible).DPIScale_Lambda([Weak]
        {
            if (const auto* P = Weak.Get())
                if (const auto* V = P->GetWorld()->GetGameViewport()) return OpenLegendViewportUiScale(*V);
            return OpenLegendHudScale(FVector2D(1920, 1080));
        })[Content];
        Viewport->AddViewportWidgetContent(Hud.ToSharedRef());
    }
}
