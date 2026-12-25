// The controller holds one transient opening. Only inspection is a command.
// Walking and its one follow-up access read are never replayed after a restart.
#include "OpenLegendPlayer.h"
#include "OpenLegendReading.h"
#include "OpenLegendScene.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/Input/SButton.h"

using namespace OpenLegend;

namespace
{
    TSharedRef<FJsonObject> StorageSelection(const FString& Id, const FString& Contact, double Placement, double Geometry)
    {
        auto Selection = MakeShared<FJsonObject>();
        Selection->SetStringField(TEXT("containerId"), Id);
        Selection->SetStringField(TEXT("rootId"), Contact);
        Selection->SetNumberField(TEXT("placementRevision"), Placement);
        Selection->SetNumberField(TEXT("geometryRevision"), Geometry);
        return Selection;
    }

    FString InventoryDisclosure(const FObject& Player)
    {
        return String(Object(Player, TEXT("inventoryReadRevision")), TEXT("disclosure"));
    }

    constexpr const TCHAR* StorageChanged = TEXT("This container is no longer available. Open it again.");
    constexpr const TCHAR* ResumeStorage = TEXT("Press Play and open this container again.");
}

bool AOpenLegendPlayer::StorageWalking() const
{
    return Storage && Storage->Walk.Intent
        && (Storage->Phase == EStoragePhase::Walking || Storage->Phase == EStoragePhase::Access);
}

void AOpenLegendPlayer::EndStorage(const FString& Reason, bool bRestoreFocus)
{
    if (!Storage) return;
    const auto Opener = Storage->Opener.Pin();
    const auto Order = Storage->OutcomeOrder;
    Storage.Reset();
    if (!Reason.IsEmpty() || ShownOutcomeOrder == Order) ShowOutcome(Reason, Order);
    if (bRestoreFocus && Opener && !bComposerOpen && Opener->SupportsKeyboardFocus() && Opener->IsEnabled()
        && Opener->GetVisibility().IsVisible() && ShownOutcomeOrder == Order)
        FSlateApplication::Get().SetKeyboardFocus(Opener, EFocusCause::Navigation);
}

void AOpenLegendPlayer::OpenStorage(const FString& Contact, const FString& Container, TFunction<bool(bool)> ParentCurrent)
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    const auto Hint = Object(Scene ? Scene->CurrentContact(Contact) : nullptr, TEXT("storage"));
    if (!View || !Steering.CanControl() || Contact.IsEmpty()) return;
    const auto Input = Object(Object(View, TEXT("player")), TEXT("inputScope"));
    auto Attempt = MakeShared<FStorageOpen>();
    Attempt->Contact = Contact;
    Attempt->PreviousAction = String(Object(Object(View, TEXT("player")), TEXT("action")), TEXT("id"));
    Attempt->Id = Container.IsEmpty() ? String(Hint, TEXT("containerId")) : Container;
    Attempt->Scope = String(Object(View, TEXT("access")), TEXT("scope"));
    Attempt->Epoch = String(Input, TEXT("inputEpoch"));
    Attempt->Token = String(Input, TEXT("movementInputToken"));
    Attempt->Placement = NumberOr(Hint, TEXT("placementRevision"), -1.);
    Attempt->ParentCurrent = MoveTemp(ParentCurrent);
    Attempt->Opener = FSlateApplication::Get().GetKeyboardFocusedWidget();
    if (Attempt->Id.IsEmpty() || !SameWireText(String(Hint, TEXT("containerId")), Contact)
        || Attempt->Placement < 0. || (!Container.IsEmpty() && !Attempt->ParentCurrent))
    {
        ShowOutcome(StorageChanged);
        return;
    }
    EndStorage({}, false);
    Storage = Attempt;
    Attempt->OutcomeOrder = ++NextOutcomeOrder;
    ReadStorageAccess();
}

bool AOpenLegendPlayer::StorageCurrent(const TSharedPtr<FStorageOpen>& Attempt, EStoragePhase Phase)
{
    if (!Attempt || Storage != Attempt || Attempt->Phase != Phase) return false;
    if (Attempt->ParentCurrent && !Attempt->ParentCurrent(!Attempt->Inspect.IsEmpty()))
    {
        EndStorage({}, false);
        return false;
    }
    const auto View = Session() ? Session()->GetView() : nullptr;
    const auto PlayerView = Object(View, TEXT("player"));
    const auto Input = Object(PlayerView, TEXT("inputScope"));
    const FString Action = String(Object(PlayerView, TEXT("action")), TEXT("id"));
    const auto Walk = Object(Input, TEXT("walk"));
    const double Seen = NumberOr(Input, TEXT("movementIntent"), 0.);
    const bool bWaiting = Phase == EStoragePhase::Walking
        && (Seen < Attempt->Walk.Intent || Bool(Input, TEXT("movementPending")));
    const bool bExpectedWalk = (bWaiting || Attempt->Walk.Matches(Walk))
        && SameWireText(Action, String(Walk, TEXT("actionId")));
    // A new unrelated action supersedes this attempt. Speaking or reading
    // alone does not change the active action or dismiss the opening.
    if ((!Action.IsEmpty() && !bExpectedWalk && !SameWireText(Action, Attempt->PreviousAction))
        || (Attempt->Walk.Intent && Seen > Attempt->Walk.Intent))
    {
        EndStorage({}, false);
        return false;
    }
    const auto Hint = Object(Scene ? Scene->CurrentContact(Attempt->Contact) : nullptr, TEXT("storage"));
    const bool bPaused = Bool(Object(View, TEXT("clock")), TEXT("paused"));
    if (!View || !Steering.CanControl()
        || !SameWireText(Attempt->Scope, String(Object(View, TEXT("access")), TEXT("scope")))
        || !SameWireText(Attempt->Epoch, String(Input, TEXT("inputEpoch")))
        || !SameWireText(Attempt->Token, String(Input, TEXT("movementInputToken")))
        || !SameWireText(Attempt->Contact, String(Hint, TEXT("containerId")))
        || NumberOr(Hint, TEXT("placementRevision"), -1.) != Attempt->Placement
        || (bPaused && (Attempt->Walk.Intent || Phase == EStoragePhase::Offer)))
    {
        EndStorage(bPaused ? ResumeStorage : StorageChanged);
        return false;
    }
    // The inspection itself can publish after its receipt. Invalidate
    // pending and parked pages alike. Repeat only the authorized read, once.
    if (Phase == EStoragePhase::Page && !SameWireText(Attempt->PageDisclosure, InventoryDisclosure(PlayerView)))
    {
        if (Attempt->bRecheckedPage) EndStorage(StorageChanged);
        else
        {
            Attempt->bRecheckedPage = true;
            ReadStoragePage();
        }
        return false;
    }
    return true;
}

void AOpenLegendPlayer::UpdateStorage(const FObject& View)
{
    if (!Storage) return;
    if (!View) { Storage.Reset(); return; }
    if (!StorageCurrent(Storage, Storage->Phase) || Storage->Phase != EStoragePhase::Walking) return;
    const auto Input = Object(Object(View, TEXT("player")), TEXT("inputScope"));
    const double Seen = NumberOr(Input, TEXT("movementIntent"), 0.);
    if (Seen < Storage->Walk.Intent) return;
    if (!Storage->Walk.Matches(Input)) return EndStorage(StorageChanged);
    if (Bool(Input, TEXT("movementPending"))) return;
    if (const auto Installed = Object(Input, TEXT("walk")))
    {
        if (!Storage->Walk.Matches(Installed)) EndStorage(TEXT("Could not start this walk. Open the container again."));
        return;
    }
    // A walk can finish between two publications. The access owner decides
    // whether the native action actually arrived, exactly once for this attempt.
    ReadStorageAccess();
}

void AOpenLegendPlayer::ReadStorageAccess()
{
    Storage->Phase = EStoragePhase::Access;
    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("containerId"), Storage->Id);
    if (Storage->Walk.Intent) Body->SetObjectField(TEXT("afterWalk"), Storage->Walk.Encode());
    if (!Session()->Read(EOpenLegendRead::InventoryAccess, Body,
        [Weak = TWeakObjectPtr(this), Attempt = Storage](int32 Status, FObject Reply)
        {
            auto* Self = Weak.Get();
            if (!Self || !Self->StorageCurrent(Attempt, EStoragePhase::Access)) return;
            const auto Access = String(Reply, TEXT("status"));
            const auto Selected = Object(Reply, TEXT("container"));
            if (Status != 200 || !Bool(Reply, TEXT("ok")) || !SameWireText(Attempt->Scope, String(Reply, TEXT("scope"))))
                return Self->EndStorage(TEXT("Could not confirm access. Open the container again."));
            const double Geometry = NumberOr(Selected, TEXT("geometryRevision"), -1.);
            if (!SameWireText(Attempt->Id, String(Selected, TEXT("id")))
                || !SameWireText(Attempt->Contact, String(Selected, TEXT("rootId")))
                || Attempt->Placement != NumberOr(Selected, TEXT("placementRevision"), -1.)
                || Geometry < 0. || (Attempt->Geometry >= 0. && Attempt->Geometry != Geometry))
                return Self->EndStorage(StorageChanged);
            Attempt->Geometry = Geometry;
            if (Bool(Object(Self->Session()->GetView(), TEXT("clock")), TEXT("paused")))
            {
                if (Access == TEXT("ready") && NumberOr(Selected, TEXT("revision"), -1.) >= 0.) Self->ReadStoragePage();
                else Self->EndStorage(ResumeStorage);
                return;
            }
            if (Access == TEXT("out-of-reach"))
            {
                if (Attempt->Walk.Intent || Attempt->ParentCurrent || !Bool(Reply, TEXT("canApproach"))
                    || !SameWireText(Attempt->Id, Attempt->Contact))
                    return Self->EndStorage(TEXT("This container is out of reach."));
                if (Self->MenuPage == EOpenLegendMenuPage::Actions && !Self->ShowMenu(EOpenLegendMenuPage::Closed))
                    return Self->EndStorage(StorageChanged);
                Attempt->Phase = EStoragePhase::Offer;
                Self->ShowOutcome(TEXT("This container is out of reach."), Attempt->OutcomeOrder);
                if (!Self->bComposerOpen && Self->MenuPage == EOpenLegendMenuPage::Closed)
                    FSlateApplication::Get().SetKeyboardFocus(Self->StorageOffer, EFocusCause::Navigation);
                return;
            }
            if (Access != TEXT("ready")) return Self->EndStorage(StorageChanged);
            Attempt->Phase = EStoragePhase::Inspecting;
            Attempt->Inspect = Self->Session()->NewCommandId();
            auto Command = MakeShared<FJsonObject>();
            Command->SetStringField(TEXT("type"), TEXT("inspect-inventory"));
            Command->SetStringField(TEXT("containerId"), Attempt->Id);
            if (Attempt->Walk.Intent) Command->SetObjectField(TEXT("afterWalk"), Attempt->Walk.Encode());
            else Command->SetObjectField(TEXT("expectedStorage"), StorageSelection(
                Attempt->Id, Attempt->Contact, Attempt->Placement, Attempt->Geometry));
            if (Attempt->Inspect.IsEmpty() || !Self->SubmitCommand(Command, Attempt->Inspect))
                Self->EndStorage(TEXT("Could not inspect this container. Open it again."));
        })) EndStorage(TEXT("Could not check this container. Open it again."));
}

TSharedRef<FJsonObject> AOpenLegendPlayer::StorageDestination() const
{
    auto Destination = MakeShared<FJsonObject>();
    Destination->SetObjectField(TEXT("storageApproach"), StorageSelection(
        Storage->Id, Storage->Contact, Storage->Placement, Storage->Geometry));
    return Destination;
}

void AOpenLegendPlayer::WalkToStorage(const FString& Choice)
{
    if (!StorageCurrent(Storage, EStoragePhase::Offer)) return;
    auto Destination = StorageDestination();
    if (!Choice.IsEmpty()) Destination->SetStringField(TEXT("choice"), Choice);
    Storage->Phase = EStoragePhase::Walking;
    if (!WalkTo(Destination, true)) return EndStorage(TEXT("Could not start walking. Open the container again."));
    Storage->Walk = Steering.CurrentIntent();
    FSlateApplication::Get().SetAllUserFocusToGameViewport();
    Storage->OutcomeOrder = ++NextOutcomeOrder;
    ShowOutcome(TEXT("Finding a way to the container…"), Storage->OutcomeOrder);
}

void AOpenLegendPlayer::FinishStorageCommand(const FObject& Original, bool bAccepted)
{
    if (!Storage || !SameWireText(String(Original, TEXT("commandId")), Storage->Inspect)
        || !StorageCurrent(Storage, EStoragePhase::Inspecting)) return;
    if (!bAccepted) return EndStorage(TEXT("Could not confirm the inspection. Open the container again."));
    ReadStoragePage();
}

void AOpenLegendPlayer::ReadStoragePage()
{
    Storage->Phase = EStoragePhase::Page;
    Storage->Page.Reset();
    Storage->PageDisclosure = InventoryDisclosure(Object(Session()->GetView(), TEXT("player")));
    if (Storage->PageDisclosure.IsEmpty()) return EndStorage(StorageChanged);
    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("containerId"), Storage->Id);
    if (!Session()->Read(EOpenLegendRead::Inventory, Body,
        [Weak = TWeakObjectPtr(this), Attempt = Storage, bRechecked = Storage->bRecheckedPage](int32 Status, FObject Page)
        {
            auto* Self = Weak.Get();
            if (!Self || Attempt->bRecheckedPage != bRechecked || !Self->StorageCurrent(Attempt, EStoragePhase::Page)) return;
            const auto Inspection = Object(Page, TEXT("inspection"));
            if (Status != 200 || !Bool(Page, TEXT("ok")) || !Page->HasTypedField<EJson::Array>(TEXT("items"))
                || !SameWireText(Attempt->Id, String(Object(Page, TEXT("container")), TEXT("id")))
                || !SameWireText(Attempt->Contact, String(Inspection, TEXT("rootId")))
                || Attempt->Placement != NumberOr(Inspection, TEXT("placementRevision"), -1.)
                || Attempt->Geometry != NumberOr(Inspection, TEXT("geometryRevision"), -1.))
                return Self->EndStorage(StorageChanged);
            Attempt->Page = MoveTemp(Page);
            Self->PresentStoragePage();
        })) EndStorage(TEXT("Could not read this container. Open it again."));
}

void AOpenLegendPlayer::PresentStoragePage()
{
    // A late inspection must not close a draft or another active reader.
    if (bComposerOpen || (MenuPage != EOpenLegendMenuPage::Closed && MenuPage != EOpenLegendMenuPage::Inventory
        && MenuPage != EOpenLegendMenuPage::Actions)) return;
    if (!StorageCurrent(Storage, EStoragePhase::Page)) return;
    const auto Attempt = Storage;
    EndStorage({}, false);
    if (!ReadingPanel || !ShowMenu(EOpenLegendMenuPage::Inventory)
        || !OpenOpenLegendStorage(*ReadingPanel, Attempt->Id, MoveTemp(Attempt->Page)))
        ShowOutcome(TEXT("Could not display this container. Open it again."), Attempt->OutcomeOrder);
}
