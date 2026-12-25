// One optional, scoped comparison for a destination or the current trip.
// The only thing committed from a row is the server's opaque choice.
#include "OpenLegendPlayer.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/IMenu.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

namespace
{
    FString TravelDuration(double Seconds)
    {
        if (Seconds > 0. && Seconds < 1.) return TEXT("<1 s");
        const int64 Rounded = FMath::RoundToInt64(Seconds);
        return Rounded < 60 ? FString::Printf(TEXT("%lld s"), Rounded)
            : FString::Printf(TEXT("%lld min %lld s"), Rounded / 60, Rounded % 60);
    }

    FString Exposure(const FObject& Row)
    {
        const double Seconds = NumberOr(Row, TEXT("exposureSeconds"), 0.);
        const FString Label = String(Row, TEXT("exposureLabel"));
        if (Label.IsEmpty()) return {};
        if (Seconds > 0.) return TravelDuration(Seconds) + TEXT(" ") + Label;
        return Bool(Row, TEXT("avoid")) ? TEXT("Avoid ") + Label : FString();
    }

    FString RouteDetails(const FObject& Option)
    {
        const auto Label = String(Option, TEXT("exposureLabel"));
        FString Details = TravelDuration(NumberOr(Option, TEXT("seconds"), 0.))
            + FString::Printf(TEXT(" · %.1f m"), NumberOr(Option, TEXT("metres"), 0.));
        const auto Risk = Exposure(Option);
        if (!Risk.IsEmpty()) Details += TEXT(" · ") + Risk;
        for (const auto& Crossing : Array(Option, TEXT("crossings")))
        {
            if (!Crossing || Crossing->Type != EJson::Array) continue;
            const auto& Pair = Crossing->AsArray();
            if (Pair.Num() == 2 && !Label.IsEmpty())
                Details += TEXT("\n") + Label + TEXT(" · ") + TravelDuration(Pair[0]->AsNumber())
                    + TEXT(" – ") + TravelDuration(Pair[1]->AsNumber());
        }
        return Details;
    }

    struct FRouteRead
    {
        TWeakPtr<IMenu> Popup;
        TWeakPtr<SMenuReadRegion> Rows;
        FString Notice;
        double WaitingSince = 0.;
        bool bSubmitted = false, bValid = false;
        void Close() const { if (auto Menu = Popup.Pin()) Menu->Dismiss(); }
    };
}

FObject AOpenLegendPlayer::CurrentTrip() const
{
    return Steering.CanControl() && Session()
        ? Object(Object(Session()->GetView(), TEXT("player")), TEXT("walkRoute")) : nullptr;
}

FText AOpenLegendPlayer::TripSummary() const
{
    const auto Trip = CurrentTrip();
    if (!Trip) return {};
    const FString Hold = String(Trip, TEXT("hold"));
    FString Summary;
    const bool bRequired = Bool(Trip, TEXT("required"));
    if (Hold == TEXT("preparing")) Summary = TEXT("Finding a route…");
    else if (Hold == TEXT("passage")) Summary = TEXT("Waiting for room.");
    else if (bRequired) Summary = Array(Trip, TEXT("legs")).IsEmpty()
        ? TEXT("Choose a route to continue.") : TEXT("Choose a route for the next part of the trip.");
    double Remaining;
    if (Number(Trip, TEXT("seconds"), Remaining))
    {
        if (!Summary.IsEmpty()) Summary += TEXT(" ");
        Summary += bRequired ? TEXT("Quickest route ≈ ") : TEXT("≈ ");
        Summary += TravelDuration(Remaining);
        if (Bool(Trip, TEXT("uncertain"))) Summary += TEXT(" of walking");
    }
    const auto Risk = Exposure(Trip);
    if (!Risk.IsEmpty()) Summary += TEXT(" · ") + Risk;
    return FText::FromString(Summary);
}

void AOpenLegendPlayer::CompareRoutes(TSharedPtr<FJsonObject> Destination)
{
    auto* SessionOwner = Session();
    auto* Client = GetWorld() ? GetWorld()->GetGameViewport() : nullptr;
    if (!SessionOwner || !Client || !Hud || !Steering.CanControl()) return;
    const auto Trip = CurrentTrip();
    const bool bActiveTrip = !Destination;
    const auto ActionId = bActiveTrip ? String(Trip, TEXT("actionId")) : FString();
    if (bActiveTrip)
    {
        if (ActionId.IsEmpty() || !Bool(Trip, TEXT("canCompare"))) return;
        Destination = MakeShared<FJsonObject>();
        Destination->SetStringField(TEXT("actionId"), ActionId);
    }
    const auto Attempt = Object(Destination, TEXT("storageApproach")) ? Storage : nullptr;
    const double Revision = NumberOr(Trip, TEXT("revision"), 0.);
    const auto InitialView = SessionOwner->GetView();
    const auto InitialScope = Object(Object(InitialView, TEXT("player")), TEXT("inputScope"));
    const auto Intent = Steering.CurrentIntent();
    // A lost walk or Stop can expire without ever advancing Rust's counter.
    // Once local input ends, compare the installed trip. A new choice here
    // or a late admission there must still invalidate the open panel.
    const double Published = NumberOr(InitialScope, TEXT("movementIntent"), -1.);
    const bool bReady = Published >= 0. && !Bool(InitialScope, TEXT("movementPending"))
        && (Published == Intent.Intent || (Published < Intent.Intent && !Steering.HasLocalMovementInput()));
    const auto Weak = TWeakObjectPtr(this);
    const auto State = MakeShared<FRouteRead>();
    const auto History = String(InitialView, TEXT("historyEpoch"));
    const auto Current = [Weak, State, Intent, Published, bReady, Revision, ActionId, Attempt, History] {
        const auto* Self = Weak.Get();
        if (!bReady || !Self || !State->Popup.IsValid() || Self->ContextPopup.Pin() != State->Popup.Pin()
            || !Self->Session() || !Self->Steering.CanControl()) return false;
        const auto View = Self->Session()->GetView();
        const auto Scope = Object(Object(View, TEXT("player")), TEXT("inputScope"));
        if (!Scope || !SameWireText(History, String(View, TEXT("historyEpoch")))
            || Bool(Scope, TEXT("movementPending")) || Bool(Object(View, TEXT("clock")), TEXT("paused"))
            || !SameWireText(String(Scope, TEXT("inputEpoch")), Intent.Epoch)
            || NumberOr(Scope, TEXT("movementIntent"), -1.) != Published
            || Self->Steering.CurrentIntent().Intent != Intent.Intent) return false;
        if (Attempt && (Self->Storage != Attempt || Attempt->Phase != EStoragePhase::Offer)) return false;
        const auto Live = Self->CurrentTrip();
        return ActionId.IsEmpty() || (Bool(Live, TEXT("canCompare"))
            && SameWireText(ActionId, String(Live, TEXT("actionId")))
            && NumberOr(Live, TEXT("revision"), -1.) == Revision);
    };
    const auto& Style = FMenuStyle::Get();
    auto Rows = SNew(SMenuReadRegion).WaitingSince_Lambda([State] { return State->WaitingSince; })
        .Visibility_Lambda([Current] { return Current() ? EVisibility::Visible : EVisibility::Collapsed; });
    State->Rows = Rows;
    TSharedPtr<SButton> Close;
    auto Panel = SNew(SBox).WidthOverride(360)[SNew(SJadePane).Padding(14)[
        SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar).ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
        + SScrollBox::Slot()[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Title(14)).ColorAndOpacity(Style.Ink)
                .Text(FText::FromString(TEXT("Compare routes")))]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 6)[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                .Text(FText::FromString(Attempt ? TEXT("Walk to the container and open it on arrival. Times are estimates.")
                    : TEXT("Estimated walking times in the game. Checking routes doesn't stop travel.")))]
            + SVerticalBox::Slot().AutoHeight()[Rows]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 6)[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                .Text_Lambda([Current, State] {
                    return FText::FromString(Current() ? State->Notice
                        : TEXT("Travel has changed. Close this panel and check routes again."));
                })]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 4)[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
                .Text(FText::FromString(TEXT("Stop moving")))
                .Visibility_Lambda([Weak] { return Weak.IsValid() && Weak->CanStopLocomotion()
                    ? EVisibility::Visible : EVisibility::Collapsed; })
                .OnClicked_Lambda([Weak, State] {
                    State->Close();
                    if (Weak.IsValid()) Weak->StopLocomotion();
                    return FReply::Handled();
                })]
            + SVerticalBox::Slot().AutoHeight()[SAssignNew(Close, SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
                .Text(FText::FromString(TEXT("Close")))
                .OnClicked_Lambda([State] { State->Close(); return FReply::Handled(); })]
        ]]];
    if (auto Previous = ContextPopup.Pin()) Previous->Dismiss();
    ContextPopup = PushHostedGlassMenu(*Client, Hud.ToSharedRef(), Panel, FPopupTransitionEffect(FPopupTransitionEffect::ContextMenu));
    if (!ContextPopup.IsValid()) return;
    State->Popup = ContextPopup;
    BindContextDismissal(FSlateApplication::Get().GetKeyboardFocusedWidget());
    FSlateApplication::Get().SetKeyboardFocus(Close, EFocusCause::Navigation);
    const auto Select = [Weak, State, Current, Destination, bActiveTrip, Attempt](const FObject& Row) {
        auto* Self = Weak.Get();
        const FString Choice = String(Row, TEXT("choice"));
        if (!Self || !Current() || !State->bValid || State->bSubmitted || Choice.IsEmpty()) return;
        State->bSubmitted = true;
        const auto Exit = Object(Row, TEXT("exitTarget"));
        if (bActiveTrip && !Exit)
        {
            auto Request = MakeShared<FJsonObject>();
            Request->SetStringField(TEXT("choice"), Choice);
            State->WaitingSince = FPlatformTime::Seconds();
            // A selection is a one-shot action, never an automatically retried read.
            if (Self->Session()->Send(TEXT("/api/navigation/select"), Request, [State](int32 Code, FObject Reply) {
                State->WaitingSince = 0.;
                if (Code == 200 && Bool(Reply, TEXT("ok"))) return State->Close();
                State->Notice = Code == 0 ? TEXT("Could not confirm your route. Check your current trip.")
                    : TEXT("That route is no longer available. Check routes again.");
            })) return;
            State->WaitingSince = 0.;
            State->Notice = TEXT("Could not send your choice. Check routes again.");
            return;
        }
        State->Close();
        if (Attempt && !Exit) return Self->WalkToStorage(Choice);
        auto Walk = Exit ? MakeShared<FJsonObject>() : MakeShared<FJsonObject>(*Destination);
        if (Exit) Walk->SetObjectField(TEXT("position"), MakeShared<FJsonObject>(*Exit));
        Walk->SetStringField(TEXT("choice"), Choice);
        if (!Self->WalkTo(Walk)) return Self->ShowOutcome(TEXT("Could not start that walk."));
        FSelectionHit Hit;
        const auto PointTarget = Object(Walk, TEXT("position"));
        if (Point(PointTarget, Hit.Position))
        {
            Hit.Surface = String(PointTarget, TEXT("surfaceId"));
            Self->ShowWalkMarker(Hit);
        }
    };
    if (!Current()) return;
    State->WaitingSince = FPlatformTime::Seconds();
    if (!SessionOwner->Read(EOpenLegendRead::NavigationCompare, Destination,
        [State, Current, Select, Attempt, bActiveTrip](int32 Code, FObject Reply) {
            const auto Region = State->Rows.Pin();
            const double Started = State->WaitingSince;
            State->WaitingSince = 0.;
            if (!Region || !Current()) return;
            if (Code != 200 || !Bool(Reply, TEXT("ok")))
            {
                State->Notice = TEXT("Could not compare routes. Close this panel and try again.");
                return;
            }
            const auto& Skin = FMenuStyle::Get();
            const auto Options = SNew(SVerticalBox);
            const auto& Choices = Array(Reply, TEXT("options"));
            bool bCrossing = false, bAlternative = false;
            for (const auto& Item : Choices)
            {
                const auto Row = Record(Item);
                if (String(Row, TEXT("choice")).IsEmpty()) continue;
                const bool bExit = Bool(Row, TEXT("exitOnly"));
                if (bExit && !Object(Row, TEXT("exitTarget"))) continue;
                const bool bAvoid = Bool(Row, TEXT("avoid"));
                bCrossing |= NumberOr(Row, TEXT("exposureSeconds"), 0.) > 0.;
                bAlternative |= bAvoid && !bExit;
                const FString Name = bExit ? TEXT("Walk to the exit only")
                    : Attempt ? (bAvoid ? TEXT("Take the detour and open") : TEXT("Walk to and open"))
                    : bAvoid ? TEXT("Take the detour") : bActiveTrip ? TEXT("Take the quickest route") : TEXT("Walk this route");
                const FString Details = RouteDetails(Row);
                Options->AddSlot().AutoHeight().Padding(0, 5)[SNew(SMenuToggleButton).ButtonStyle(&Skin.Button)
                    .ContentPadding(FMargin(10, 7)).AccessibleText(FText::FromString(Name + TEXT(". ") + Details))
                    .IsEnabled_Lambda([Current, State] { return Current() && State->bValid && !State->bSubmitted; })
                    .OnClicked_Lambda([Select, Row] { Select(Row); return FReply::Handled(); })
                    [SNew(STextBlock).TextStyle(&Skin.Label).AutoWrapText(true).Text(FText::FromString(Name + TEXT("\n") + Details))]];
                State->bValid = true;
            }
            if (Bool(Reply, TEXT("incomplete"))) State->Notice = TEXT("Some routes are still unknown.");
            else if (!State->bValid) State->Notice = TEXT("No known route reaches this destination.");
            else if (bCrossing && !bAlternative) State->Notice = TEXT("No known detour avoids the crossing.");
            Region->SetContent(Options);
            Region->Reveal(Started);
        }, Current))
    {
        State->WaitingSince = 0.;
        State->Notice = TEXT("Could not check routes. Close this panel and try again.");
    }
}
