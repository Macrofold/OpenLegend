#include "OpenLegendTrade.h"
#include "OpenLegendGlass.h"
#include "OpenLegendArt.h"
#include "Widgets/Layout/SBorder.h"
#include "OpenLegendMenuStyle.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"

#include "Net/OpenLegendSession.h"
#include "Net/OpenLegendWire.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

struct FTradeKey
{
    FString Contact;
    FString Scope;
    FString TradeScope;
    FString Timeline;
    FString History;
    FString Generation;
    FString PrivateOwner;
    FString Disclosure;
    FString Revision;
    double InventoryRevision = -1;
    double OwnStockRevision = -1;
    bool bCanUseInventory = false;

    bool SameOwner(const FTradeKey& Other) const
    {
        return SamePrivateView(Other) && SameWireText(Contact, Other.Contact) && SameWireText(TradeScope, Other.TradeScope);
    }

    bool SamePrivateView(const FTradeKey& Other) const
    {
        return SameWireText(Scope, Other.Scope) && SameWireText(Timeline, Other.Timeline) && SameWireText(Generation, Other.Generation);
    }

    bool SameDraftViewer(const FTradeKey& Other) const
    {
        return !PrivateOwner.IsEmpty() && SameWireText(PrivateOwner, Other.PrivateOwner);
    }

    bool SameDraftOwner(const FTradeKey& Other) const
    {
        return SameDraftViewer(Other) && SameWireText(Contact, Other.Contact) && SameWireText(TradeScope, Other.TradeScope);
    }

    bool operator==(const FTradeKey& Other) const
    {
        return SameOwner(Other) && SameWireText(Revision, Other.Revision)
            && SameWireText(History, Other.History)
            && SameWireText(Disclosure, Other.Disclosure)
            && InventoryRevision == Other.InventoryRevision && OwnStockRevision == Other.OwnStockRevision
            && bCanUseInventory == Other.bCanUseInventory;
    }
};

struct FTerm
{
    FObject Item;
    FString Quantity;
    bool bGive = false;
    bool bCurrent = true;
    FString ReviewedHistory;
    FObject ComparedOffer;
    // A fresh exact read invalidated this selection. Only removing the row releases it.
    bool bUnavailable = false;
    FString UnavailableReason;
};

struct FRemovedTerm
{
    FString Id, Label;
};

TOptional<uint64> Quantity(const FString& Text, const FObject& Item, bool bTransfer = false)
{
    const double Full = NumberOr(Item, TEXT("quantity"), 0);
    const double Maximum = bTransfer ? NumberOr(Item, TEXT("transferQuantity"), Full) : Full;
    uint64 Count = 0;
    if (!LexTryParseString(Count, *Text) || Count == 0 || Count > 9007199254740991ULL
        || !SameWireText(Text, FString::Printf(TEXT("%llu"), static_cast<unsigned long long>(Count)))
        || static_cast<double>(Count) > Maximum
        || (Bool(Item, TEXT("whole")) && static_cast<double>(Count) != Full))
        return {};
    return Count;
}

// Only these pins may be reused by an unsubmitted draft after the trade cut refreshes.
bool SameLot(const FObject& First, const FObject& Second, const TCHAR* SecondId = TEXT("id"))
{
    return SameWireText(String(First, TEXT("id")), String(Second, SecondId))
        && NumberOr(First, TEXT("revision"), -1) == NumberOr(Second, TEXT("revision"), -2)
        && NumberOr(First, TEXT("placementRevision"), -1) == NumberOr(Second, TEXT("placementRevision"), -2)
        && NumberOr(First, TEXT("contentsRevision"), -1) == NumberOr(Second, TEXT("contentsRevision"), -1);
}

FString TermKey(const FTerm& Term)
{
    return (Term.bGive ? TEXT("give/") : TEXT("receive/")) + String(Term.Item, TEXT("id"));
}

bool SameTerm(const FTerm& First, const FTerm& Second)
{
    const auto A = Object(First.Item, TEXT("unitValue"));
    const auto B = Object(Second.Item, TEXT("unitValue"));
    return SameLot(First.Item, Second.Item)
        && SameWireText(First.Quantity, Second.Quantity)
        && (!First.bGive || First.bCurrent == Second.bCurrent)
        && SameWireText(String(First.Item, TEXT("label")), String(Second.Item, TEXT("label")))
        && SameWireText(String(First.Item, TEXT("description")), String(Second.Item, TEXT("description")))
        && SameWireText(String(A, TEXT("unit")), String(B, TEXT("unit")))
        && NumberOr(A, TEXT("amount"), -1) == NumberOr(B, TEXT("amount"), -1);
}

// A review can lose display permission without losing the player's selection.
FObject LotPins(const FObject& Item)
{
    if (!Item) return {};
    const auto Pins = MakeShared<FJsonObject>();
    Pins->SetStringField(TEXT("id"), String(Item, TEXT("id")));
    for (const auto* Field : {TEXT("revision"), TEXT("placementRevision"), TEXT("contentsRevision")})
    {
        double Pin;
        if (Number(Item, Field, Pin)) Pins->SetNumberField(Field, Pin);
    }
    return Pins;
}

void HideUnprovenRequests(TArray<FTerm>& Terms, const FString& History)
{
    for (auto& Term : Terms)
    {
        if (Term.bGive || SameWireText(Term.ReviewedHistory, History)) continue;
        if (Term.bCurrent || !Term.ReviewedHistory.IsEmpty()) Term.Item = LotPins(Term.Item);
        Term.ReviewedHistory.Reset();
        Term.ComparedOffer.Reset();
        Term.bCurrent = false;
    }
}

FObject OfferPin(const FObject& Offer)
{
    if (!Offer) return {};
    const auto Pin = MakeShared<FJsonObject>();
    Pin->SetStringField(TEXT("id"), String(Offer, TEXT("id")));
    Pin->SetNumberField(TEXT("revision"), NumberOr(Offer, TEXT("revision"), -1.));
    return Pin;
}

enum class EValueDifference { None, GiveHigher, ReceiveHigher };

EValueDifference HigherEstimate(const TArray<FTerm>& Terms)
{
    FString Unit;
    double Give = 0., Receive = 0.;
    bool bGive = false, bReceive = false;
    for (const auto& Term : Terms)
    {
        const auto Estimate = Object(Term.Item, TEXT("unitValue"));
        const FString LineUnit = String(Estimate, TEXT("unit"));
        const auto Count = Quantity(Term.Quantity, Term.Item);
        double Value;
        if (!Term.bCurrent || LineUnit.IsEmpty() || (!Unit.IsEmpty() && !SameWireText(Unit, LineUnit)) ||
            !Count || !Number(Estimate, TEXT("amount"), Value) || Value < 0.)
            return EValueDifference::None;
        Unit = LineUnit;
        if (Term.bGive) { bGive = true; Give += Value * static_cast<double>(*Count); }
        else { bReceive = true; Receive += Value * static_cast<double>(*Count); }
    }
    if (!bGive || !bReceive || !FMath::IsFinite(Give) || !FMath::IsFinite(Receive)) return EValueDifference::None;
    if (Receive < 0.7 * Give) return EValueDifference::GiveHigher;
    if (Give < 0.7 * Receive) return EValueDifference::ReceiveHigher;
    return EValueDifference::None;
}

class SOpenLegendTrade final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendTrade) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args, FOpenLegendTradeActions InActions)
    {
        Session = Args._Session;
        Actions = MoveTemp(InActions);
        ChildSlot[
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth()[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this] { return FText::FromString(Title()); })
                    .Visibility_Lambda([this]
                    {
                        return Title().IsEmpty() || PanelVisibility() == EVisibility::Visible
                            ? EVisibility::Collapsed : EVisibility::Visible;
                    })
                    .OnClicked_Lambda([this] { return Open(); })]
                + SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Right)[
                    SNew(SBox).MinDesiredHeight(28).Visibility_Lambda([this] { return PanelVisibility(); })[
                        SNew(SMenuToggleButton).ButtonStyle(&FMenuStyle::Get().Quiet).TextStyle(&FMenuStyle::Get().ControlLabel)
                            .Text(NSLOCTEXT("OpenLegend", "TradeBackToInspection", "Back to inspection"))
                            .OnClicked(this, &SOpenLegendTrade::BackToInspection)]]]
            + SVerticalBox::Slot().AutoHeight()[
                SNew(SVerticalBox).Visibility_Lambda([this] { return PanelVisibility(); })
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this] { return Status; }).AutoWrapText(true)
                        .Visibility_Lambda([this] { return Status.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SBox).MaxDesiredHeight(465)[
                        SNew(SScrollBox).ScrollBarStyle(&FMenuStyle::Get().ScrollBar).ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                        .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(5)
                        + SScrollBox::Slot()[SAssignNew(Rows, SVerticalBox)]]]]];
        Args._Session->OnViewChanged.AddSP(this, &SOpenLegendTrade::ViewChanged);
    }

    ~SOpenLegendTrade()
    {
        if (Session.IsValid()) Session->OnViewChanged.RemoveAll(this);
    }

    void SetContact(const FString& Contact)
    {
        if (!Key.Contact.IsEmpty() && !bSuspendedForSpeech && !SameWireText(Key.Contact, Contact)) ClosePanel();
    }

    bool IsOpenForSelection() const
    {
        const auto Selected = Object(Actions.SelectedContact(), TEXT("trade"));
        return !Key.Contact.IsEmpty() && SameWireText(Key.Contact, String(Selected, TEXT("personId")));
    }

    void WriteResult(const FObject& Command, bool bAccepted, const FString& Message)
    {
        const bool bLocalOffer = OfferedWrites.RemoveSingle(Command) > 0;
        const bool bLocalDraft = SubmittedTerms == Command;
        if (!bLocalOffer && !bLocalDraft) return;
        if (!bAccepted && bLocalDraft) SubmittedTerms.Reset();
        // Live trade reads already see the settled transfers and exact terms,
        // independently of when that accepted transition is saved.
        if (!Message.IsEmpty()) Status = FText::FromString(Message);
        bReadAfterWrite = true;
        Read();
    }

private:
    EVisibility PanelVisibility() const
    {
        return IsOpenForSelection() ? EVisibility::Visible : EVisibility::Collapsed;
    }

    FString Title() const
    {
        return String(Object(Object(Actions.SelectedContact(), TEXT("trade")), TEXT("labels")), TEXT("title"));
    }

    FTradeKey Current(const FString& ResumeContact = {}) const
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto Access = Object(View, TEXT("access"));
        const auto Player = Object(View, TEXT("player"));
        const FString SelectedId = ResumeContact.IsEmpty() ? String(Actions.SelectedContact(), TEXT("id")) : ResumeContact;
        FObject Summary;
        if (!SelectedId.IsEmpty())
            for (const auto& Value : Array(View, TEXT("entities")))
            {
                const auto Contact = Record(Value);
                if (!SameWireText(SelectedId, String(Contact, TEXT("id")))) continue;
                Summary = Object(Contact, TEXT("trade"));
                break;
            }
        FTradeKey Result;
        Result.Scope = String(Access, TEXT("scope"));
        Result.TradeScope = String(Summary, TEXT("scope"));
        Result.Timeline = String(View, TEXT("saveTimeline"));
        Result.History = String(View, TEXT("historyEpoch"));
        Result.Generation = OpenLegendWire::HistoryGeneration(Result.History);
        Result.PrivateOwner = Session.IsValid() ? Session->GetPrivateDraftOwner() : FString();
        const auto InventoryRead = Object(Player, TEXT("inventoryReadRevision"));
        Result.Disclosure = String(InventoryRead, TEXT("disclosure"));
        // The player's own material detail can change without a membership
        // change. An inspected world container does not affect this stock read.
        const auto& Details = Array(InventoryRead, TEXT("details"));
        if (Details.IsValidIndex(1) && Details[1]) Details[1]->TryGetNumber(Result.OwnStockRevision);
        Result.Revision = String(Summary, TEXT("revision"));
        Result.InventoryRevision = NumberOr(Player, TEXT("inventoryRevision"), -1.0);
        Result.bCanUseInventory = Bool(Player, TEXT("canUseInventory"));
        if (Bool(Access, TEXT("controlling")) && !Result.Scope.IsEmpty() && !Result.TradeScope.IsEmpty()
            && !Result.Timeline.IsEmpty() && !Result.Revision.IsEmpty())
            Result.Contact = String(Summary, TEXT("personId"));
        return Result;
    }

public:
    FReply Open(FObject InitialSource = {})
    {
        const FTradeKey Now = Current();
        bSuspendedForSpeech = false;
        if (!Now.SameOwner(Key)) ClosePanel();
        if (Key.Contact.IsEmpty())
        {
            Key = Now;
            if (Key.Contact.IsEmpty()) return FReply::Handled();
            if (SuspendedDraft && SuspendedDraft->Owner.SameDraftOwner(Key))
            {
                Terms = MoveTemp(SuspendedDraft->Terms);
                PriorOffer = MoveTemp(SuspendedDraft->PriorOffer);
                SubmittedTerms = MoveTemp(SuspendedDraft->SubmittedTerms);
                InventorySource = MoveTemp(SuspendedDraft->InventorySource);
                bInventorySelectionPending = SuspendedDraft->bInventorySelectionPending;
                ChosenOffer = String(PriorOffer, TEXT("id"));
                bEditing = true;
                SuspendedDraft.Reset();
                HideUnprovenRequests(Terms, Key.History);
            }
        }
        if (InitialSource)
        {
            InventorySource = MoveTemp(InitialSource);
            bInventorySelectionPending = true;
        }
        if (!(Now == Key))
        {
            ViewChanged();
            return FReply::Handled();
        }
        if (Data && DataKey == Key)
        {
            if (!bInventorySelectionPending) return FReply::Handled();
            if (SelectedInventoryLot())
            {
                ReviewInventorySelection(false);
                Render();
                return FReply::Handled();
            }
        }
        Actions.Opened();
        Read();
        return FReply::Handled();
    }

private:
    FReply BrowseOwnInventory()
    {
        // A refused page switch must leave the current draft visible.
        if (!bBrowseRequested && !Key.Contact.IsEmpty() && Actions.BrowseInventory
            && Current().SameOwner(Key) && Actions.BrowseInventory())
            return ClosePanel();
        return FReply::Handled();
    }

    FReply BackToInspection()
    {
        ClosePanel();
        Actions.BackToInspection();
        return FReply::Handled();
    }

    FReply ClosePanel(bool bPreserveDraft = true)
    {
        const auto Now = Current();
        const bool bTemporary = Session.IsValid() && Session->IsViewTemporarilyUnavailable();
        if (bPreserveDraft && bEditing && !Key.Contact.IsEmpty() && Now.SameDraftViewer(Key))
        {
            if (!bTemporary) HideUnprovenRequests(Terms, Now.History);
            SuspendedDraft = FSuspendedTradeDraft{Key, MoveTemp(Terms), MoveTemp(PriorOffer), MoveTemp(SubmittedTerms),
                MoveTemp(InventorySource), bInventorySelectionPending};
        }
        else if (SuspendedDraft && (!bPreserveDraft || !Now.SameDraftViewer(SuspendedDraft->Owner))) SuspendedDraft.Reset();
        Key = {};
        ++ReadId;
        bLoading = false;
        Discard();
        Status = FText::GetEmpty();
        Rows->ClearChildren();
        return FReply::Handled();
    }

    void Discard()
    {
        Data.Reset();
        DataKey = {};
        ReviewedOwnItemIds.Reset();
        Terms.Reset();
        DisplayTerms.Reset();
        DisplayRead.Reset();
        ChangedTerms.Reset();
        bHaveDisplayTerms = false;
        bEditing = false;
        bReviewCurrent = false;
        RemovedTerms.Reset();
        bWithheldRemoval = false;
        bOfferChanged = false;
        LastOfferId.Reset();
        ChosenOffer.Reset();
        SubmittedTerms.Reset();
        InventorySource.Reset();
        OfferedWrites.Reset();
        bReadAfterWrite = false;
        bInventorySelectionPending = false;
        Stock.Reset();
        Baskets.Reset();
        StockScroll.Reset();
        OwnedArt.Reset();
        Search.Reset();
        bBrowseRequested = false;
        bSuspendedForSpeech = false;
        VisibleLots = LotsPerPage;
        bPriorCurrent = true;
        bInstalledArt = false;
        OtherLots.Reset();
        OtherCursor.Reset();
        PriorOffer.Reset();
        OtherReadId = 0;
        bReadRemembered = false;
        Conversation.Reset();
        HeardRows.Reset();
        HeardScroll.Reset();
    }

    void ViewChanged()
    {
        if (Key.Contact.IsEmpty() && !SuspendedDraft) return;
        const FTradeKey Now = Current();
        if (SuspendedDraft)
        {
            if (!Now.SameDraftViewer(SuspendedDraft->Owner)) SuspendedDraft.Reset();
            else if (!Now.History.IsEmpty()) HideUnprovenRequests(SuspendedDraft->Terms, Now.History);
        }
        if (Key.Contact.IsEmpty()) return;
        if (!Now.SameOwner(Key))
        {
            // The composer releases the inspection selection. Keep this draft
            // only while the same person and private trade scope remain visible.
            if (bSuspendedForSpeech)
            {
                const auto Hidden = Current(Key.Contact);
                if (Hidden.SameOwner(Key))
                {
                    if (!SameWireText(Hidden.History, Key.History))
                    {
                        SuppressPrivateRead(Hidden.History);
                        Key = Hidden;
                    }
                    return;
                }
            }
            ClosePanel();
            return;
        }
        if (Now == Key) { UpdateSpeech(); return; }
        const bool bHistoryChanged = !SameWireText(Now.History, Key.History);
        if (bHistoryChanged) SuppressPrivateRead(Now.History);
        if (bHistoryChanged || !SameWireText(Now.Disclosure, Key.Disclosure))
        {
            DisplayTerms.Reset();
            ChangedTerms.Reset();
            bHaveDisplayTerms = false;
            RemovedTerms.Reset();
            bWithheldRemoval = false;
        }
        if (bHistoryChanged || !SameWireText(Now.Revision, Key.Revision))
        {
            OtherLots.Reset();
            OtherCursor.Reset();
            bReadRemembered = false;
        }
        OtherReadId = 0;
        Key = Now;
        Read();
    }

    void SuppressPrivateRead(const FString& History)
    {
        HideUnprovenRequests(Terms, History);
        // Even an in-flight refresh must stop showing the old private read.
        ++ReadId;
        bLoading = false;
        Data.Reset();
        DataKey = {};
        ReviewedOwnItemIds.Reset();
        Rows->ClearChildren();
        FSlateApplication::Get().CloseToolTip();
        Stock.Reset();
        Baskets.Reset();
        HeardRows.Reset();
        QuantityFields.Reset();
        DisplayTerms.Reset();
        RemovedTerms.Reset();
        OtherLots.Reset();
        OtherCursor.Reset();
        OtherReadId = 0;
        bReadRemembered = false;
    }

    bool Ready(bool bEnding = false) const
    {
        return HasCurrentData(bEnding) && Key == Current();
    }

    bool HasCurrentData(bool bEnding = false) const
    {
        return Data && DataKey == Key && !bLoading
            && (bEnding ? Actions.CanEnd && Actions.CanEnd() : Actions.CanSubmit());
    }

    void Read()
    {
        auto* Owner = Session.Get();
        if (!Owner || bLoading || bSuspendedForSpeech || Key.Contact.IsEmpty()) return;
        bReadAfterWrite = false;
        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("personId"), Key.Contact);
        const auto OwnItem = String(InventorySource, TEXT("itemId"));
        if (!OwnItem.IsEmpty()) Body->SetStringField(TEXT("ownItemId"), OwnItem);
        TArray<FString> RequestedOwnItems;
        TArray<TSharedPtr<FJsonValue>> OwnItems;
        for (const auto& Term : Terms)
        {
            if (!Term.bGive) continue;
            const auto Item = String(Term.Item, TEXT("id"));
            RequestedOwnItems.Add(Item);
            OwnItems.Add(MakeShared<FJsonValueString>(Item));
        }
        if (!OwnItems.IsEmpty()) Body->SetArrayField(TEXT("ownDraftItemIds"), MoveTemp(OwnItems));
        const auto Requested = Key;
        const uint64 Id = ++ReadId;
        const auto Weak = TWeakPtr<SOpenLegendTrade>(SharedThis(this));
        bLoading = Owner->Read(EOpenLegendRead::Trade, Body,
            [Weak, Id, Requested, OwnItem, RequestedOwnItems = MoveTemp(RequestedOwnItems)](int32 Code, FObject Result)
        {
            const auto Self = Weak.Pin();
            if (!Self || Self->ReadId != Id) return;
            Self->bLoading = false;
            if (!Requested.SameOwner(Self->Current()))
            {
                Self->ClosePanel();
                return;
            }
            if (!(Requested == Self->Key) || !(Requested == Self->Current()))
            {
                Self->ViewChanged();
                Self->Read();
                return;
            }
            if (!SameWireText(OwnItem, String(Self->InventorySource, TEXT("itemId"))))
            {
                Self->Read();
                return;
            }
            if (Code == 401 || Code == 403)
            {
                Self->ClosePanel(false);
                return;
            }
            if (Self->bReadAfterWrite)
            {
                Self->Read();
                return;
            }
            const auto NewData = Object(Result, TEXT("trade"));
            const TArray<TSharedPtr<FJsonValue>>* ReviewedLots = nullptr;
            if (!Bool(Result, TEXT("ok")) || !NewData
                || !SameWireText(String(NewData, TEXT("scope")), Requested.TradeScope)
                || !SameWireText(String(NewData, TEXT("personId")), Requested.Contact)
                || !NewData->TryGetArrayField(TEXT("reviewedOwnLots"), ReviewedLots))
            {
                Self->Fail(String(Result, TEXT("message")));
                return;
            }
            Self->Data = NewData;
            Self->DataKey = Requested;
            Self->ReviewedOwnItemIds = RequestedOwnItems;
            Self->Status = FText::GetEmpty();
            Self->ResolveSubmittedDraft();
            Self->RefreshDraft();
            Self->ReviewInventorySelection(false);
            Self->Render();
            Self->ReadUncheckedOwnLots();
        }, [Weak, Id] {
            const auto Self = Weak.Pin();
            return Self && Self->ReadId == Id && !Self->Key.Contact.IsEmpty() && !Self->bSuspendedForSpeech;
        });
        if (!bLoading) Fail({});
    }

    void Fail(const FString& Reason)
    {
        Status = FText::FromString(Reason.IsEmpty() ? TEXT("Offers are unavailable.") : Reason);
        DataKey = {};

    }

    FString Label(const TCHAR* Name) const
    {
        return String(Object(Data, TEXT("labels")), Name);
    }

    void Line(const FString& Text, TSharedPtr<SVerticalBox> Section = {})
    {
        if (!Text.IsEmpty())
            (Section ? Section : Rows)->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Text)).AutoWrapText(true)];
    }

    TSharedRef<SWidget> Glyph(const TCHAR* Id, float Size) const
    {
        return SNew(SBox).WidthOverride(Size).HeightOverride(Size).Visibility(EVisibility::HitTestInvisible)
            [SNew(SImage).Image(FMenuStyle::Get().Icon(Id))];
    }

    TSharedRef<SWidget> Button(const FString& Text, TFunction<void()> Click,
        TAttribute<bool> Enabled = true, bool bPrimary = false, bool bEnding = false)
    {
        const auto& Style = FMenuStyle::Get();
        return SNew(SBox).MinDesiredHeight(30)[
            SNew(SMenuToggleButton).ButtonStyle(bPrimary ? &Style.Primary : &Style.Quiet).TextStyle(&Style.ControlLabel)
            .Text(FText::FromString(Text)).ContentPadding(FMargin(8, 4))
            .IsEnabled_Lambda([this, Enabled, bEnding] { return Enabled.Get() && HasCurrentData(bEnding); })
            .OnClicked_Lambda([this, Click = MoveTemp(Click), bEnding] {
                if (Ready(bEnding)) Click();
                return FReply::Handled();
            })];
    }

    FString LotName(const FObject& Item) const
    {
        const FString LabelText = String(Item, TEXT("label"));
        return LabelText.IsEmpty() ? String(Item, TEXT("name")) : LabelText;
    }

    FText LotLabel(const FObject& Item, FText Count) const
    {
        return FText::Format(FText::FromString(TEXT("{0} × {1}")), Count, FText::FromString(LotName(Item)));
    }

    TSharedRef<SWidget> LotArt(const FObject& Item, bool bGive, float Size) const
    {
        const auto Owned = bGive ? OwnedArt.FindRef(String(Item, TEXT("id"))) : nullptr;
        const bool bCurrentArt = Owned && NumberOr(Owned, TEXT("revision"), -1) == NumberOr(Item, TEXT("revision"), -2)
            && NumberOr(Owned, TEXT("placementRevision"), -1) == NumberOr(Item, TEXT("placementRevision"), -2);
        return MakeItemArt(bCurrentArt ? Owned : Item, bInstalledArt, Size);
    }

    bool IsSelected(const FObject& Item, bool bGive) const
    {
        const FString Id = String(Item, TEXT("id"));
        return Terms.ContainsByPredicate([&](const FTerm& Term) {
            return Term.bGive == bGive && SameWireText(Id, String(Term.Item, TEXT("id")));
        });
    }

    bool AddTerm(const FObject& Item, bool bGive, const FString& SelectedQuantity = {})
    {
        const FString Id = String(Item, TEXT("id"));
        const auto Selected = bGive ? CurrentOwnLot(Id) : Item;
        const auto Count = NumberOr(Selected, TEXT("quantity"), 0);
        if (Id.IsEmpty() || Count < 1 || Count > 9007199254740991.0 || Count != FMath::FloorToDouble(Count)) return false;
        const auto Compare = bGive ? nullptr : LotPins(CompactRequest(CurrentPrior(), Id));
        if (auto* Existing = Terms.FindByPredicate([&](const FTerm& Term) {
            return Term.bGive == bGive && SameWireText(Id, String(Term.Item, TEXT("id")));
        }))
        {
            if (Existing->bUnavailable) return false;
            Existing->Item = Selected;
            Existing->bCurrent = true;
            if (!SelectedQuantity.IsEmpty()) Existing->Quantity = SelectedQuantity;
            if (!bGive)
            {
                Existing->ReviewedHistory = Key.History;
                Existing->ComparedOffer = Compare;
            }
            return true;
        }
        if (Terms.Num() >= NumberOr(Data, TEXT("maximumLots"), 0)) return false;
        Terms.Add({Selected, SelectedQuantity.IsEmpty()
            ? LexToString(static_cast<uint64>(Bool(Selected, TEXT("whole")) ? Count : 1)) : SelectedQuantity,
            bGive, true, bGive ? FString() : Key.History, Compare});
        return true;
    }

    FObject CurrentOffer() const
    {
        FObject First, Incoming;
        for (const auto& Entry : Array(Data, TEXT("offers")))
        {
            const auto Offer = Record(Entry);
            if (!Offer) continue;
            if (SameWireText(String(Offer, TEXT("id")), ChosenOffer)) return Offer;
            if (!First) First = Offer;
            if (!Incoming && Bool(Offer, TEXT("incoming"))) Incoming = Offer;
        }
        return Incoming ? Incoming : First;
    }

    static TArray<FTerm> ReadTerms(const FObject& Offer)
    {
        TArray<FTerm> Result;
        for (const auto* Side : {TEXT("give"), TEXT("receive")})
            for (const auto& Value : Array(Offer, Side))
            {
                const auto Item = Record(Value);
                Result.Add({Item, LexToString(static_cast<uint64>(NumberOr(Item, TEXT("quantity"), 0))),
                    SameWireText(Side, TEXT("give"))});
            }
        return Result;
    }

    void Edit(const FObject& Offer)
    {
        bEditing = true;
        PriorOffer = OfferPin(Offer);
        ChosenOffer = String(Offer, TEXT("id"));
        Terms = ReadTerms(Offer);
        for (auto& Term : Terms)
            if (!Term.bGive) Term.ReviewedHistory = Key.History;
        RefreshDraft();
        ReadUncheckedOwnLots();
    }

    FObject SelectedInventoryLot() const
    {
        if (!InventorySource) return {};
        const auto Lot = CurrentOwnLot(String(InventorySource, TEXT("itemId")));
        return SameLot(Lot, InventorySource, TEXT("itemId")) ? Lot : nullptr;
    }

    void ReviewInventorySelection(bool bUse)
    {
        if (!bInventorySelectionPending || bReviewCurrent) return;
        const auto Lot = SelectedInventoryLot();
        uint64 Count;
        if (Lot && OpenLegendWire::ReadRevision(*InventorySource, TEXT("quantity"), Count))
        {
            const FString Amount = LexToString(Count);
            if (Quantity(Amount, Lot, true))
            {
                const auto Offer = CurrentOffer();
                // Opening Trade seeds an empty workspace. Applying the selection
                // to a proposal is a separate edit that keeps the other terms.
                if (!bUse && (bEditing || Offer)) return;
                if (!bEditing) Edit(Offer);
                if (AddTerm(Lot, true, Amount))
                {
                    bInventorySelectionPending = false;
                    Status = FText::GetEmpty();
                }
                else Status = NSLOCTEXT("OpenLegend", "TradeInventoryOfferFull", "Remove an item from your offer before adding another.");
                return;
            }
        }
        const auto Offer = CurrentOffer();
        if (!bUse && (bEditing || Offer))
        {
            // An inventory choice has not yet been added to this existing proposal.
            Status = NSLOCTEXT("OpenLegend", "TradeUnaddedPortionUnavailable",
                "The item or amount you chose in Inventory is no longer available to add.");
            InventorySource.Reset();
            bInventorySelectionPending = false;
            return;
        }
        if (!bEditing) Edit(Offer);
        const FString Id = String(InventorySource, TEXT("itemId"));
        const int32 Existing = Terms.IndexOfByPredicate([&](const FTerm& Term) {
            return Term.bGive && SameWireText(String(Term.Item, TEXT("id")), Id);
        });
        if (Existing == INDEX_NONE && Terms.Num() >= NumberOr(Data, TEXT("maximumLots"), 0))
        {
            Status = NSLOCTEXT("OpenLegend", "TradeInventoryOfferFull", "Remove an item from your offer before adding another.");
            return;
        }
        const auto Pins = MakeShared<FJsonObject>(*InventorySource);
        Pins->SetStringField(TEXT("id"), Id);
        FTerm Missing{Pins, LexToString(static_cast<uint64>(NumberOr(Pins, TEXT("quantity"), 0))), true};
        Missing.bCurrent = false;
        Missing.bUnavailable = true;
        if (Existing == INDEX_NONE) Terms.Add(MoveTemp(Missing));
        else Terms[Existing] = MoveTemp(Missing);
        bInventorySelectionPending = false;
        Status = FText::GetEmpty();
    }

    void ResolveSubmittedDraft()
    {
        if (!SubmittedTerms || !bEditing) return;
        const FString PriorId = String(SubmittedTerms, TEXT("offerId"));
        for (const auto& Entry : Array(Data, TEXT("offers")))
        {
            const auto Offer = Record(Entry);
            if (!Offer || Bool(Offer, TEXT("incoming"))) continue;
            if (!PriorId.IsEmpty() && (!SameWireText(PriorId, String(Offer, TEXT("id"))) ||
                NumberOr(Offer, TEXT("revision"), -1) != NumberOr(SubmittedTerms, TEXT("expectedOfferRevision"), -1) + 1))
                continue;
            const auto Offered = ReadTerms(Offer);
            const auto SameSide = [this, &Offered](const TCHAR* Field, bool bGive)
            {
                const auto& Lines = Array(SubmittedTerms, Field);
                int32 Index = 0;
                for (const auto& Term : Offered)
                {
                    if (Term.bGive != bGive) continue;
                    if (!Lines.IsValidIndex(Index)) return false;
                    const auto Pin = Record(Lines[Index++]);
                    const auto Amount = Quantity(Term.Quantity, Term.Item);
                    if (!Amount || NumberOr(Pin, TEXT("quantity"), -1) != static_cast<double>(*Amount)
                        || !SameWireText(String(Pin, TEXT("itemId")), String(Term.Item, TEXT("id")))
                        || NumberOr(Pin, TEXT("expectedRevision"), -1) != NumberOr(Term.Item, TEXT("revision"), -2)
                        || NumberOr(Pin, TEXT("placementRevision"), -1) != NumberOr(Term.Item, TEXT("placementRevision"), -2)
                        || NumberOr(Pin, TEXT("expectedContentsRevision"), -1) != NumberOr(Term.Item, TEXT("contentsRevision"), -1))
                        return false;
                }
                return Index == Lines.Num();
            };
            if (!SameSide(TEXT("offeredItems"), true) || !SameSide(TEXT("requestedItems"), false)) continue;
            ChosenOffer = String(Offer, TEXT("id"));
            const bool bSameDraft = SameDraft(Offered);
            SubmittedTerms.Reset();
            if (bSameDraft) LeaveEdit();
            break;
        }
    }

    bool SameDraft(const TArray<FTerm>& Offered) const
    {
        if (Offered.Num() != Terms.Num()) return false;
        for (const auto& Item : Offered)
        {
            if (!Terms.ContainsByPredicate([&Item](const FTerm& Term) {
                return Item.bGive == Term.bGive && SameLot(Item.Item, Term.Item)
                    && Quantity(Item.Quantity, Item.Item) == Quantity(Term.Quantity, Term.Item);
            })) return false;
        }
        return true;
    }

    void LeaveEdit()
    {
        bEditing = false;
        bReviewCurrent = false;
        PriorOffer.Reset();
        SubmittedTerms.Reset();
        if (!bInventorySelectionPending) InventorySource.Reset();
        Terms.Reset();
        bPriorCurrent = true;
    }

    FObject CurrentPrior() const
    {
        if (PriorOffer)
            for (const auto& Entry : Array(Data, TEXT("offers")))
            {
                const auto Offer = Record(Entry);
                if (SameWireText(String(Offer, TEXT("id")), String(PriorOffer, TEXT("id")))
                    && NumberOr(Offer, TEXT("revision"), -1) == NumberOr(PriorOffer, TEXT("revision"), -2)) return Offer;
            }
        return nullptr;
    }

    static FObject FindLot(const TArray<TSharedPtr<FJsonValue>>& Lots, const FString& Id)
    {
        for (const auto& Entry : Lots)
        {
            const auto Item = Record(Entry);
            if (Item && SameWireText(String(Item, TEXT("id")), Id)) return Item;
        }
        return {};
    }

    FObject CompactRequest(const FObject& Prior, const FString& Id) const
    {
        if (Bool(Prior, TEXT("incoming")))
            if (const auto Item = FindLot(Array(Prior, TEXT("receive")), Id)) return Item;
        return FindLot(Array(Data, TEXT("knownLots")), Id);
    }

    bool OwnLotWasReviewed(const FString& Id) const
    {
        return ReviewedOwnItemIds.ContainsByPredicate([&Id](const FString& Reviewed) { return SameWireText(Id, Reviewed); });
    }

    FObject CurrentOwnLot(const FString& Id) const
    {
        // A requested lot missing from a current controlled read cannot be
        // restored by the shortlist or the previous offer's saved terms.
        return FindLot(Array(Data, OwnLotWasReviewed(Id) ? TEXT("reviewedOwnLots") : TEXT("ownLots")), Id);
    }

    void ReadUncheckedOwnLots()
    {
        // An edit can add a line after a read started. RefreshDraft flags exact
        // misses as unavailable, so only unchecked off-list lines need another read.
        if (Terms.ContainsByPredicate([](const FTerm& Term) { return Term.bGive && !Term.bUnavailable && !Term.bCurrent; }))
            Read();
    }

    void RefreshDraft()
    {
        const auto Prior = CurrentPrior();
        bPriorCurrent = PriorOffer ? !!Prior : !bEditing || !CurrentOffer();
        for (auto& Term : Terms)
        {
            if (Term.bUnavailable) continue;
            const auto Id = String(Term.Item, TEXT("id"));
            if (Term.bGive)
            {
                const auto Item = CurrentOwnLot(Id);
                const bool bLostPortion = Item && Quantity(Term.Quantity, Term.Item, true)
                    && !Quantity(Term.Quantity, Item, true);
                if ((Item && !SameLot(Item, Term.Item)) || bLostPortion || (!Item && OwnLotWasReviewed(Id)))
                {
                    Term.bUnavailable = true;
                    Term.bCurrent = false;
                    Term.UnavailableReason = bLostPortion ? TEXT("The available quantity changed. Remove this item to continue.")
                        : TEXT("This item is no longer available from your belongings. Remove it to continue.");
                    continue;
                }
                Term.bCurrent = !!Item;
                if (Term.bCurrent) Term.Item = Item;
                continue;
            }
            const auto Remembered = FindLot(OtherLots, Id);
            auto Item = Remembered ? Remembered : CompactRequest(Prior, Id);
            if (Item && !SameLot(Item, Term.Item))
            {
                if (Remembered || !SameLot(Item, Term.ComparedOffer))
                {
                    Term.Item = LotPins(Term.Item);
                    Term.bUnavailable = true;
                    Term.bCurrent = false;
                    Term.UnavailableReason = TEXT("The disclosed item changed. Remove it to continue.");
                    Term.ReviewedHistory.Reset();
                    Term.ComparedOffer.Reset();
                    continue;
                }
                Item.Reset();
            }
            // A shortened page is not evidence that an authorized disclosure ended.
            Term.bCurrent = !!Item || SameWireText(Term.ReviewedHistory, Key.History);
            if (Item)
            {
                Term.Item = MoveTemp(Item);
                Term.ReviewedHistory = Key.History;
            }
        }
    }

    void ReadRemembered()
    {
        auto* Owner = Session.Get();
        if (!Owner || OtherReadId) return;
        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("personId"), Key.Contact);
        if (!OtherCursor.IsEmpty()) Body->SetStringField(TEXT("cursor"), OtherCursor);
        const FTradeKey Requested = Key;
        const uint64 Id = ++OtherSerial;
        OtherReadId = Id;
        if (!Owner->Read(EOpenLegendRead::TradeDisclosures, Body,
            [Weak = TWeakPtr<SOpenLegendTrade>(SharedThis(this)), Id, Requested](int32, FObject Result)
        {
            const auto Self = Weak.Pin();
            if (!Self || Id != Self->OtherReadId) return;
            Self->OtherReadId = 0;
            if (!(Requested == Self->Current()) || !(Requested == Self->Key)) return;
            if (!Bool(Result, TEXT("ok")))
            {
                Self->Status = FText::FromString(String(Result, TEXT("message")));
                return;
            }
            Self->Status = FText::GetEmpty();
            Self->bReadRemembered = true;
            Self->OtherLots.Append(Array(Result, TEXT("items")));
            Self->OtherCursor = String(Result, TEXT("next"));
            Self->RefreshDraft();
            Self->RenderStock();
            Self->RenderBaskets();
        }))
            OtherReadId = 0;
    }

    TSharedRef<SWidget> Heading(const FString& Text) const
    {
        const auto& Style = FMenuStyle::Get();
        return SNew(STextBlock).Font(Style.Eyebrow(10)).ColorAndOpacity(Style.Gold)
            .Text(FText::FromString(Text)).AutoWrapText(true);
    }

    TSharedRef<SWidget> BrowseTab(const FString& Text, bool bRequested)
    {
        const auto& Style = FMenuStyle::Get();
        const auto Tab = SNew(SMenuToggleButton).ButtonStyle(&Style.MenuRow).TextStyle(&Style.ControlLabel)
            .Text(FText::FromString(Text)).ContentPadding(FMargin(8, 4))
            .OnClicked_Lambda([this, bRequested] {
                if (bBrowseRequested == bRequested) return FReply::Handled();
                bBrowseRequested = bRequested;
                VisibleLots = LotsPerPage;
                StockScroll->ScrollToStart();
                RenderStock();
                return FReply::Handled();
            });
        Tab->SetAppearPressed(TAttribute<bool>::CreateLambda([this, bRequested] { return bBrowseRequested == bRequested; }));
        return SNew(SBox).MinDesiredHeight(30)[Tab];
    }

    void Render()
    {
        const auto& Style = FMenuStyle::Get();
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto Release = Object(View, TEXT("presentationRelease"));
        bInstalledArt = IsInstalledArtRelease(Release);
        OwnedArt.Reset();
        for (const auto& Entry : Array(Object(View, TEXT("player")), TEXT("inventory")))
        {
            const auto Item = Record(Entry);
            if (Item) OwnedArt.Add(String(Item, TEXT("id")), Item);
        }
        const float ReadingOffset = HeardScroll ? HeardScroll->GetScrollOffset() : 0.f;
        const bool bAtEnd = !HeardScroll || ReadingOffset >= HeardScroll->GetScrollOffsetOfEnd() - 1.f;
        const float BrowseOffset = StockScroll ? StockScroll->GetScrollOffset() : 0.f;
        const FString Focused = FocusedQuantity();
        Rows->ClearChildren();
        const auto Portrait = Object(Actions.SelectedContact(), TEXT("portrait"));
        const bool bHasPortrait = !InstalledIllustrationPath(String(Portrait, TEXT("path")), Release).IsEmpty();
        Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 10)[
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[
                bHasPortrait ? MakePlayerPortrait(Portrait, Release, 38) : Glyph(TEXT("ui-character"), 25.f)]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                SNew(STextBlock).Font(Style.Title(18)).ColorAndOpacity(Style.Ink)
                    .Text(FText::FromString(String(Data, TEXT("personName")))).AutoWrapText(true)]];
        const bool bGiftOnly = Bool(Data, TEXT("giftOnly"));
        if (bGiftOnly) bBrowseRequested = false;
        const auto Tabs = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()[BrowseTab(TEXT("Your possessions"), false)];
        if (!bGiftOnly) Tabs->AddSlot().AutoWidth().Padding(4, 0, 0, 0)[BrowseTab(Label(TEXT("receive")), true)];
        const auto SearchLabel = TAttribute<FText>::CreateLambda([this] {
            return bBrowseRequested ? NSLOCTEXT("OpenLegend", "TradeFindItems", "Find items…")
                : NSLOCTEXT("OpenLegend", "TradeFilterSuggestions", "Filter suggestions…");
        });
        const FText BrowseLabel = NSLOCTEXT("OpenLegend", "TradeBrowseInventory", "Browse inventory");
        const auto Browse = SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[Tabs]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[
                SNew(SBox).MinDesiredHeight(30)[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)[Glyph(TEXT("ui-search"), 15.f)]
                    + SHorizontalBox::Slot().FillWidth(1)[
                        SNew(SEditableTextBox).Style(&Style.Field).Text(FText::FromString(Search)).HintText(SearchLabel).AccessibleText(SearchLabel)
                            .OnTextChanged_Lambda([this](const FText& Value) {
                                Search = Value.ToString();
                                VisibleLots = LotsPerPage;
                                StockScroll->ScrollToStart();
                                RenderStock();
                            })]
                    + SHorizontalBox::Slot().AutoWidth().Padding(8, 0, 0, 0).VAlign(VAlign_Center)[
                        SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.ControlLabel)
                            .Text(BrowseLabel).AccessibleText(BrowseLabel)
                            .Visibility_Lambda([this] {
                                return !bBrowseRequested && Actions.BrowseInventory ? EVisibility::Visible : EVisibility::Collapsed;
                            })
                            .OnClicked(this, &SOpenLegendTrade::BrowseOwnInventory)]]]
            + SVerticalBox::Slot().AutoHeight()[
                SNew(SBox).MaxDesiredHeight(262)[SAssignNew(StockScroll, SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                    .ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                    .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(4)
                    + SScrollBox::Slot()[SAssignNew(Stock, SVerticalBox)]]];
        Rows->AddSlot().AutoHeight()[SAssignNew(Baskets, SVerticalBox)];
        Rows->AddSlot().AutoHeight().Padding(0, 8, 0, 0)[Browse];
        RenderStock();
        StockScroll->SetScrollOffset(BrowseOffset);
        RenderBaskets(Focused);
        Rows->AddSlot().AutoHeight().Padding(0, 10, 0, 6)[
            SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&Style.Divider)]];
        const auto SpeechHeading = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Heading(TEXT("Conversation"))];
        if (Actions.Negotiate && Bool(Actions.SelectedContact(), TEXT("canTalk")))
            SpeechHeading->AddSlot().AutoWidth()[Button(TEXT("Speak"), [this] {
                bSuspendedForSpeech = true;
                if (bLoading)
                {
                    // The composer hides this panel, so its old read can no
                    // longer settle. Reopen against the current offer instead.
                    ++ReadId;
                    bLoading = false;
                    DataKey = {};
                }
                Actions.Negotiate();
            })];
        Rows->AddSlot().AutoHeight()[SpeechHeading];
        Rows->AddSlot().AutoHeight().Padding(0, 5)[SNew(SBox).MaxDesiredHeight(100)[
            SAssignNew(HeardScroll, SScrollBox).ScrollBarStyle(&Style.ScrollBar).ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
            + SScrollBox::Slot()[SAssignNew(HeardRows, SVerticalBox)]]];
        Conversation.Reset();
        UpdateSpeech();
        if (bAtEnd) HeardScroll->ScrollToEnd();
        else HeardScroll->SetScrollOffset(ReadingOffset);
    }

    void RenderStock()
    {
        const auto& Style = FMenuStyle::Get();
        Stock->ClearChildren();
        const bool bGive = !bBrowseRequested;
        const FString Query = Search.TrimStartAndEnd();
        int32 Matches = 0;
        const auto Grid = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
        const auto AddLots = [&](const TArray<TSharedPtr<FJsonValue>>& Items) {
            for (const auto& Entry : Items)
            {
                const auto Item = Record(Entry);
                const FString Name = LotName(Item);
                if (Name.IsEmpty() || (!Query.IsEmpty() && !Name.Contains(Query, ESearchCase::IgnoreCase))) continue;
                if (++Matches > VisibleLots) continue;
                const double Quantity = NumberOr(Item, TEXT("quantity"), 0);
                const FText Count = FText::AsNumber(Quantity);
                const FText Caption = LotLabel(Item, Count);
                const FString Description = String(Item, TEXT("description"));
                const FText Help = Description.IsEmpty() ? Caption : FText::Format(
                    FText::FromString(TEXT("{0}\n{1}")), Caption, FText::FromString(Description));
                const auto Tile = SNew(SMenuToggleButton).ButtonStyle(&Style.ItemSlot()).ContentPadding(FMargin(4))
                    .HAlign(HAlign_Fill).VAlign(VAlign_Fill).AccessibleText(Caption).ToolTip(MakeJadeToolTip(Help))
                    .IsEnabled_Lambda([this] { return HasCurrentData(); })
                    .OnClicked_Lambda([this, Item, bGive] {
                        if (Ready() && !bReviewCurrent)
                        {
                            if (!bEditing) Edit(CurrentOffer());
                            AddTerm(Item, bGive);
                            RenderBaskets();
                        }
                        return FReply::Handled();
                    })[SNew(SOverlay)
                        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[LotArt(Item, bGive, 40.f)]
                        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom)[
                            SNew(STextBlock).Font(Style.Action(9)).ShadowOffset(FVector2D(0, 1))
                                .ShadowColorAndOpacity(FLinearColor::Black).Text(Quantity > 1 ? Count : FText::GetEmpty())]];
                Tile->SetAppearPressed(TAttribute<bool>::CreateLambda([this, Item, bGive] { return IsSelected(Item, bGive); }));
                Grid->AddSlot()[SNew(SBox).WidthOverride(48).HeightOverride(48)[Tile]];
            }
        };
        AddLots(Array(Data, bGive ? TEXT("ownLots") : TEXT("knownLots")));
        if (!bGive) AddLots(OtherLots);
        if (Matches > 0) Stock->AddSlot().AutoHeight()[Grid];
        else if (bGive) Line((Query.IsEmpty() ? NSLOCTEXT("OpenLegend", "TradeNoSuggestions", "No suggested items.")
            : NSLOCTEXT("OpenLegend", "TradeNoMatchingSuggestions", "No matching suggestions.")).ToString(), Stock);
        else Line(Query.IsEmpty() ? Label(TEXT("unknown")) : TEXT("No matching items."), Stock);
        if (Matches > VisibleLots)
            Stock->AddSlot().AutoHeight().HAlign(HAlign_Left)[Button(TEXT("Show more"), [this] {
                VisibleLots += LotsPerPage;
                RenderStock();
            })];
        if (!bGive && (!bReadRemembered || !OtherCursor.IsEmpty()))
            Stock->AddSlot().AutoHeight().HAlign(HAlign_Left).Padding(0, 3, 0, 0)[
                Button(OtherCursor.IsEmpty() ? TEXT("Last disclosed items") : TEXT("Load more"), [this] { ReadRemembered(); },
                    TAttribute<bool>::CreateLambda([this] { return OtherReadId == 0; }))];
        if (!bGive && !OtherLots.IsEmpty()) Line(Label(TEXT("remembered")), Stock);
    }

    EActiveTimerReturnType FadeChanges(double, float)
    {
        Invalidate(EInvalidateWidgetReason::Paint);
        return FPlatformTime::Seconds() - LastChangeAt < HighlightSeconds && IsOpenForSelection()
            ? EActiveTimerReturnType::Continue : EActiveTimerReturnType::Stop;
    }

    void TrackVisibleTerms(const TArray<FTerm>& Shown, const FObject& Offer, bool bEditable)
    {
        ValueDifference = HigherEstimate(Shown);
        const auto Identity = bEditable ? PriorOffer : Offer;
        const auto OfferId = String(Identity, TEXT("id"));
        const auto Revision = NumberOr(Identity, TEXT("revision"), -1.);
        const bool bSameTerms = bHaveDisplayTerms && bDisplayEditable == bEditable
            && SameWireText(DisplayOfferId, OfferId) && (!bEditable || DisplayRevision == Revision);
        const bool bReread = DisplayRead.Pin() != Data;
        const bool bRevised = !bEditable && DisplayRevision != Revision;
        const auto LabelStillShown = [this](const FRemovedTerm& Term) {
            for (const auto* Field : {TEXT("ownLots"), TEXT("knownLots")})
                for (const auto& Value : Array(Data, Field))
                {
                    const auto Item = Record(Value);
                    if (SameWireText(String(Item, TEXT("id")), Term.Id) && SameWireText(LotName(Item), Term.Label))
                        return true;
                }
            return false;
        };
        TWireStringMap<FTerm> Next;
        const double Now = FPlatformTime::Seconds();
        bool bChanged = false;
        for (const auto& Term : Shown)
        {
            FString Id = TermKey(Term);
            const auto* Previous = DisplayTerms.Find(Id);
            if (bHaveDisplayTerms && (!Previous || !SameTerm(*Previous, Term)))
            {
                ChangedTerms.Add(Id, Now);
                bChanged = true;
            }
            Next.Add(MoveTemp(Id), Term);
        }
        TArray<FRemovedTerm> Removed;
        bool bWithheld = false;
        for (const auto& Before : DisplayTerms)
        {
            if (Next.Contains(Before.Key)) continue;
            ChangedTerms.Remove(Before.Key);
            bChanged = true;
            if (bSameTerms)
            {
                FRemovedTerm Term{String(Before.Value.Item, TEXT("id")), LotName(Before.Value.Item)};
                // Name the previous terms of a revised offer. An unchanged
                // revision only retains labels that the fresh read still permits.
                if (!Term.Label.IsEmpty() && (!bReread || bRevised || LabelStillShown(Term)))
                    Removed.Add(MoveTemp(Term));
                else bWithheld = true;
            }
        }
        if (!bSameTerms || bChanged || bRevised)
        {
            RemovedTerms = MoveTemp(Removed);
            bWithheldRemoval = bWithheld;
        }
        else if (bReread)
        {
            bWithheldRemoval = RemovedTerms.RemoveAll([&](const auto& Term) { return !LabelStillShown(Term); }) != 0
                || bWithheldRemoval;
        }
        DisplayOfferId = OfferId;
        DisplayRevision = Revision;
        bDisplayEditable = bEditable;
        DisplayRead = Data;
        DisplayTerms = MoveTemp(Next);
        bHaveDisplayTerms = true;
        if (!bChanged) return;
        LastChangeAt = Now;
        if (!HighlightTimer.IsValid())
            HighlightTimer = RegisterActiveTimer(0.f, FWidgetActiveTimerDelegate::CreateSP(
                SharedThis(this), &SOpenLegendTrade::FadeChanges));
    }

    FSlateColor ChangeColor(const FString& Id) const
    {
        const auto* At = ChangedTerms.Find(Id);
        const double Ago = At ? FPlatformTime::Seconds() - *At : HighlightSeconds;
        FLinearColor Color = FMenuStyle::Get().Gold;
        Color.A = IsGlassMotionReduced() ? (Ago < HighlightSeconds ? 1.f : 0.f)
            : 1.f - static_cast<float>(FMath::Clamp((Ago - 0.8) / (HighlightSeconds - 0.8), 0., 1.));
        return Color;
    }

    TSharedRef<SWidget> TermRow(const FTerm& Term, int32 Index, bool bEditable)
    {
        const auto& Style = FMenuStyle::Get();
        const auto Outline = MakeShared<FSlateRoundedBoxBrush>(FLinearColor::Transparent, 5.f, FLinearColor::Transparent, 2.f);
        const bool bHidden = bEditable && !Term.bGive && !SameWireText(Term.ReviewedHistory, Key.History);
        const FText HiddenLabel = NSLOCTEXT("OpenLegend", "TradeRequestedItemNeedsReview", "Choose this requested item again or remove it.");
        const auto NameText = LotName(Term.Item);
        const FText Name = bHidden ? (Term.bUnavailable
            ? NSLOCTEXT("OpenLegend", "TradeHiddenUnavailable", "Unavailable requested item") : HiddenLabel)
            : NameText.IsEmpty() && Term.bUnavailable
                ? NSLOCTEXT("OpenLegend", "TradeUnavailableItem", "Unavailable item") : FText::FromString(NameText);
        const FText Count = bHidden ? FText::GetEmpty() : FText::FromString(Term.Quantity);
        const FText QuantityName = FText::Format(NSLOCTEXT("OpenLegend", "TradeLotQuantity", "{0} quantity"),
            Name);
        TSharedRef<SWidget> QuantityField = SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(Count)
            .ColorAndOpacity(Term.bUnavailable ? Style.Muted : Style.Ink);
        if (bEditable && !Term.bUnavailable && !bHidden && !Bool(Term.Item, TEXT("whole")))
        {
            const auto Field = SNew(SEditableTextBox).Style(&Style.Field).Text(Count)
                .AccessibleText(QuantityName).HintText(QuantityName)
                // The quantity is already in the draft. Enter stays here, while Tab can reach the explicit offer controls.
                .ClearKeyboardFocusOnCommit(false)
                .IsEnabled_Lambda([this] { return HasCurrentData(); })
                .OnTextChanged_Lambda([this, Index](const FText& Value) {
                    if (!Terms.IsValidIndex(Index)) return;
                    Terms[Index].Quantity = Value.ToString();
                    TrackVisibleTerms(Terms, nullptr, true);
                });
            QuantityFields.Add(TermKey(Term), Field);
            QuantityField = Field;
        }
        const auto Contents = SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)[
                    SNew(SBox).IsEnabled(!Term.bUnavailable)[bHidden ? Glyph(TEXT("ui-search"), 23.f) : LotArt(Term.Item, Term.bGive, 23.f)]]
                + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                    SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(Name)
                        .AutoWrapText(true).ColorAndOpacity(Term.bCurrent ? Style.Ink : Style.Muted)]];
        const auto Controls = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[QuantityField];
        if (bEditable)
        {
            const FText Remove = bHidden ? NSLOCTEXT("OpenLegend", "TradeRemoveRequestedItem", "Remove requested item")
                : FText::Format(NSLOCTEXT("OpenLegend", "TradeRemoveItem", "Remove {0}"), Name);
            Controls->AddSlot().AutoWidth().VAlign(VAlign_Center)[
                SNew(SBox).WidthOverride(23).HeightOverride(23)[
                    SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(4).AccessibleText(Remove)
                    .ToolTip(MakeJadeToolTip(Remove)).IsEnabled_Lambda([this] { return HasCurrentData(); })
                    .OnClicked_Lambda([this, Index] {
                        if (Ready() && Terms.IsValidIndex(Index))
                        {
                            Terms.RemoveAt(Index);
                            RenderBaskets();
                        }
                        return FReply::Handled();
                    })[Glyph(TEXT("ui-close"), 11.f)]]];
        }
        Contents->AddSlot().AutoHeight().Padding(0, 2)[Controls];
        if (bEditable && Term.bUnavailable)
            Line(Term.UnavailableReason.IsEmpty() ? NSLOCTEXT("OpenLegend", "TradeRemoveUnavailableTerm",
                "This selection is no longer available. Remove it to continue.").ToString() : Term.UnavailableReason, Contents);
        double Transferable;
        if (bEditable && Term.bGive && Term.bCurrent)
        {
            if (Number(Term.Item, TEXT("transferQuantity"), Transferable))
                Line(FText::AsNumber(Transferable).ToString() + TEXT(" available to transfer."), Contents);
            else if (!Quantity(Term.Quantity, Term.Item))
                Line(FText::Format(NSLOCTEXT("OpenLegend", "TradeOwnQuantityAvailable", "{0} available."),
                    FText::AsNumber(NumberOr(Term.Item, TEXT("quantity"), 0))).ToString(), Contents);
        }
        const FString Description = bHidden ? FString() : String(Term.Item, TEXT("description"));
        return SNew(SBorder).BorderImage(&Style.Well).Padding(FMargin(3))
            .ToolTip(MakeJadeToolTip(bHidden ? HiddenLabel : Description.IsEmpty()
                ? LotLabel(Term.Item, Count) : FText::Format(FText::FromString(TEXT("{0}\\n{1}")),
                    LotLabel(Term.Item, Count), FText::FromString(Description))))[
                SNew(SOverlay)
                + SOverlay::Slot().Padding(2)[Contents]
                + SOverlay::Slot()[SNew(SImage)
                    .Image_Lambda([this, Id = TermKey(Term), Outline]() -> const FSlateBrush* {
                        // Slate paints the brush outline independently from the image tint.
                        Outline->OutlineSettings.Color = ChangeColor(Id);
                        return &Outline.Get();
                    })
                    .Visibility(EVisibility::HitTestInvisible)]
                + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(2)[
                    SNew(STextBlock).Font(Style.Body(9)).Text(NSLOCTEXT("OpenLegend", "TradeTermChanged", "Changed"))
                    .ColorAndOpacity_Lambda([this, Id = TermKey(Term)] { return ChangeColor(Id); })
                    .Visibility_Lambda([this, Id = TermKey(Term)] { return ChangedTerms.Contains(Id)
                        ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })]];
    }

    FString FocusedQuantity() const
    {
        for (const auto& Entry : QuantityFields)
            if (const auto Field = Entry.Value.Pin(); Field && Field->HasKeyboardFocus()) return Entry.Key;
        return {};
    }

    void RenderBaskets(const FString& RestoreQuantity = {})
    {
        const auto& Style = FMenuStyle::Get();
        const FString Focused = RestoreQuantity.IsEmpty() ? FocusedQuantity() : RestoreQuantity;
        QuantityFields.Reset();
        Baskets->ClearChildren();
        const auto Offer = CurrentOffer();
        const bool bEditable = bEditing && !bReviewCurrent;
        if (Offer && !bEditable)
        {
            const FString Id = String(Offer, TEXT("id"));
            const double Revision = NumberOr(Offer, TEXT("revision"), -1.);
            if (!SameWireText(Id, LastOfferId)) bOfferChanged = false;
            else if (Revision != LastOfferRevision) bOfferChanged = true;
            LastOfferId = Id;
            LastOfferRevision = Revision;
        }
        const TArray<FTerm> Shown = bEditable ? Terms : ReadTerms(Offer);
        TrackVisibleTerms(Shown, Offer, bEditable);
        const auto Give = SNew(SVerticalBox);
        const auto Receive = SNew(SVerticalBox);
        Give->AddSlot().AutoHeight()[Heading(Label(TEXT("give")))];
        Receive->AddSlot().AutoHeight()[Heading(Label(TEXT("receive")))];
        const bool bIncoming = Bool(Offer, TEXT("incoming"));
        if (!bEditable && Offer)
        {
            Line(bIncoming ? TEXT("Review and agree") : TEXT("You agreed"), Give);
            Line(bIncoming ? String(Data, TEXT("personName")) + TEXT(" agreed") : TEXT("Awaiting agreement"), Receive);
        }
        else if (bEditable && PriorOffer && bPriorCurrent)
            Line(TEXT("Your edits replace the current offer when you agree."), Baskets);

        if (!bEditing && Array(Data, TEXT("offers")).Num() > 1)
        {
            const auto Proposals = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
            int32 Index = 0;
            for (const auto& Entry : Array(Data, TEXT("offers")))
            {
                const auto Choice = Record(Entry);
                const FString Id = String(Choice, TEXT("id"));
                const FString Caption = FString::Printf(TEXT("%s %d"), Bool(Choice, TEXT("incoming"))
                    ? TEXT("Received offer") : TEXT("Your offer"), ++Index);
                Proposals->AddSlot()[Button(Caption, [this, Id] { ChosenOffer = Id; RenderBaskets(); }, Choice != Offer)];
            }
            Baskets->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[Proposals];
        }
        for (int32 Index = 0; Index < Shown.Num(); ++Index)
        {
            const auto& Term = Shown[Index];
            (Term.bGive ? Give : Receive)->AddSlot().AutoHeight().Padding(0, 3)[TermRow(Term, Index, bEditable)];
        }
        for (const bool bGive : {true, false})
            if (!Shown.ContainsByPredicate([bGive](const FTerm& Term) { return Term.bGive == bGive; }))
                Line(TEXT("No items"), bGive ? Give : Receive);
        const auto Columns = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Top).Padding(0, 0, 4, 0)[
                SNew(SBorder).BorderImage(&Style.Well).Padding(6)[Give]]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Top).Padding(4, 0, 0, 0)[
                SNew(SBorder).BorderImage(&Style.Well).Padding(6)[Receive]];
        Baskets->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[Columns];
        const bool bGiving = Shown.ContainsByPredicate([](const FTerm& Term) { return Term.bGive; });
        const bool bReceiving = Shown.ContainsByPredicate([](const FTerm& Term) { return !Term.bGive; });
        if (bGiving && !bReceiving) Line(TEXT("You’re offering a gift. You receive no items."), Baskets);
        else if (!bEditable && !bGiving && bReceiving) Line(TEXT("This is a gift for you."), Baskets);
        if (!bEditable && Offer)
        {
            if (bOfferChanged) Line(Label(TEXT("changed")), Baskets);
            double Until;
            if (Number(Offer, TEXT("expiresAt"), Until))
                Baskets->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label)
                    .Text_Lambda([this, Until] {
                        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
                        const double Now = NumberOr(Object(View, TEXT("clock")), TEXT("seconds"), Until);
                        return FText::Format(NSLOCTEXT("OpenLegend", "TradeExpires", "Ends in {0} game minutes"),
                            FText::AsNumber(FMath::CeilToDouble(FMath::Max(0., Until - Now) / 60.)));
                    })];
        }
        if (!RemovedTerms.IsEmpty() || bWithheldRemoval)
            Baskets->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                .Visibility_Lambda([this] {
                    return RemovedTerms.IsEmpty() && !bWithheldRemoval ? EVisibility::Collapsed : EVisibility::HitTestInvisible;
                })
                .Text_Lambda([this] {
                    FString Names;
                    for (const auto& Term : RemovedTerms)
                    {
                        if (!Names.IsEmpty()) Names += TEXT(", ");
                        Names += Term.Label;
                    }
                    const auto Withheld = bWithheldRemoval ? (Names.IsEmpty() ? TEXT("An item was removed from these terms.")
                        : TEXT("Another removed item is unavailable.")) : TEXT("");
                    return FText::FromString((Names.IsEmpty() ? FString() : TEXT("These terms no longer include ") + Names + TEXT(". ")) + Withheld);
                })];
        Baskets->AddSlot().AutoHeight()[
            SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true).ColorAndOpacity(Style.Gold)
                .Text_Lambda([this] {
                    return ValueDifference == EValueDifference::GiveHigher
                        ? NSLOCTEXT("OpenLegend", "TradeGiveEstimateHigher", "The estimated values differ by more than 30%. Your side is estimated higher.")
                        : NSLOCTEXT("OpenLegend", "TradeReceiveEstimateHigher", "The estimated values differ by more than 30%. Their side is estimated higher.");
                })
                .Visibility_Lambda([this] {
                    return ValueDifference != EValueDifference::None ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                })];
        const auto Controls = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
        if (bEditable)
        {
            Controls->AddSlot()[Button(TEXT("Agree"), [this] { SubmitTerms(false); },
                TAttribute<bool>::CreateLambda([this] { return CanSubmitDraft(false); }), true)];
            Controls->AddSlot()[Button(TEXT("Show items"), [this] { SubmitTerms(true); },
                TAttribute<bool>::CreateLambda([this] { return CanSubmitDraft(true); }))];
            if (!bPriorCurrent && Offer)
                Controls->AddSlot()[Button(TEXT("Review current offer"), [this] {
                    bReviewCurrent = true;
                    RenderBaskets();
                })];
            Controls->AddSlot()[Button(TEXT("Cancel edits"), [this] { LeaveEdit(); RenderBaskets(); RenderStock(); })];
            if (!bPriorCurrent) Line(Label(TEXT("draftChanged")), Baskets);
            else if (Terms.ContainsByPredicate([](const FTerm& Term) { return !Term.bGive && !Term.bCurrent && !Term.bUnavailable; }))
                Line(Label(TEXT("reviewItem")), Baskets);
        }
        else if (bReviewCurrent)
        {
            if (Offer)
                Controls->AddSlot()[Button(TEXT("Keep edits"), [this, Offer] {
                    PriorOffer = OfferPin(Offer);
                    ChosenOffer = String(Offer, TEXT("id"));
                    bReviewCurrent = false;
                    RefreshDraft();
                    RenderBaskets();
                })];
            Controls->AddSlot()[Button(TEXT("Discard edits"), [this] { LeaveEdit(); RenderBaskets(); RenderStock(); })];
        }
        else if (Offer)
        {
            for (const auto& Value : Array(Offer, TEXT("actions")))
            {
                const auto Action = Record(Value);
                const auto Command = Object(Action, TEXT("command"));
                if (!Command) continue;
                const auto Operation = String(Command, TEXT("handoverOperation"));
                const bool bAgree = Operation == TEXT("accept");
                const bool bEnding = Operation == TEXT("withdraw") || Operation == TEXT("decline");
                Controls->AddSlot()[Button(bAgree ? TEXT("Agree") : String(Action, TEXT("label")),
                    [this, Command] {
                        auto Request = MakeShared<FJsonObject>(*Command);
                        if (Actions.Submit(Request)) OfferedWrites.Add(MoveTemp(Request));
                    },
                    TAttribute<bool>::CreateLambda([this, Action, Command, bAgree] {
                        return Bool(Action, TEXT("enabled")) && (!bAgree || !WorldPaused())
                            && !OfferedWrites.ContainsByPredicate([&](const FObject& Pending) {
                                return SameWireText(String(Pending, TEXT("offerId")), String(Command, TEXT("offerId")))
                                    && NumberOr(Pending, TEXT("expectedOfferRevision"), -1)
                                        == NumberOr(Command, TEXT("expectedOfferRevision"), -1);
                            });
                    }), bAgree, bEnding)];
                Line(String(Action, TEXT("reason")), Baskets);
            }
            if (!Bool(Data, TEXT("giftOnly")))
                Controls->AddSlot()[Button(TEXT("Edit offer"), [this, Offer] { Edit(Offer); RenderBaskets(); RenderStock(); })];
        }
        else
            Controls->AddSlot()[Button(TEXT("Start trade"), [this] { Edit(nullptr); RenderBaskets(); RenderStock(); })];
        Baskets->AddSlot().AutoHeight()[Controls];
        if (bInventorySelectionPending && !bReviewCurrent)
            if (const auto Lot = SelectedInventoryLot())
            {
                uint64 Count;
                if (OpenLegendWire::ReadRevision(*InventorySource, TEXT("quantity"), Count))
                    Baskets->AddSlot().AutoHeight().HAlign(HAlign_Left)[Button(FText::Format(
                        NSLOCTEXT("OpenLegend", "TradeUseInventorySelection", "Use {0} × {1} in your offer"),
                        FText::AsNumber(Count), FText::FromString(LotName(Lot))).ToString(), [this] {
                            ReviewInventorySelection(true);
                            RenderBaskets();
                            RenderStock();
                        })];
            }
        if (bEditable)
            Baskets->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                .Text_Lambda([this] {
                    if (WorldPaused()) return NSLOCTEXT("OpenLegend", "TradePaused", "Resume the world to act.");
                    if (Terms.ContainsByPredicate([](const FTerm& Term) {
                        return Term.bGive && Term.bCurrent && Quantity(Term.Quantity, Term.Item) && !Quantity(Term.Quantity, Term.Item, true);
                    })) return NSLOCTEXT("OpenLegend", "TradeHeldStock", "Reduce the offered quantity to what’s available for transfer, or show the items.");
                    return FText::FromString(Label(TEXT("noTransfer")));
                })];
        if (!Focused.IsEmpty())
            if (const auto Field = QuantityFields.FindRef(Focused).Pin())
                FSlateApplication::Get().SetKeyboardFocus(Field, EFocusCause::SetDirectly);
    }

    bool CanSubmitDraft(bool bShow) const
    {
        if (!bEditing || bReviewCurrent || WorldPaused() || (!bShow && !bPriorCurrent)) return false;
        if (!bShow && Bool(Data, TEXT("giftOnly")) &&
            (PriorOffer || Terms.ContainsByPredicate([](const FTerm& Term) { return !Term.bGive; })))
            return false;
        return Terms.Num() <= NumberOr(Data, TEXT("maximumLots"), 0)
            && Terms.ContainsByPredicate([](const FTerm& Term) { return Term.bGive; })
            && !Terms.ContainsByPredicate([bShow](const FTerm& Term) {
                return (!bShow || Term.bGive) && (Term.bUnavailable || !Term.bCurrent
                    || !Quantity(Term.Quantity, Term.Item, !bShow && Term.bGive));
            });
    }

    void UpdateSpeech()
    {
        const auto View=Session.IsValid() ? Session->GetView() : nullptr;
        if (!View || !HeardRows || Key.Contact.IsEmpty()) return;
        const auto Lines=View->TryGetField(TEXT("conversation"));
        if (Lines==Conversation.Pin()) return;
        const bool AtEnd=HeardScroll->GetScrollOffset() >= HeardScroll->GetScrollOffsetOfEnd()-1.f;
        Conversation=Lines;
        HeardRows->ClearChildren();
        const auto Self=String(Object(View,TEXT("player")),TEXT("id"));
        for (const auto& Value : Array(View,TEXT("conversation")))
        {
            const auto LineData=Record(Value);
            const auto Speaker=String(LineData,TEXT("speakerId"));
            if (!SameWireText(Speaker,Key.Contact) && !SameWireText(Speaker,Self)) continue;
            const auto Name=String(LineData,TEXT("speaker")), Words=String(LineData,TEXT("text"));
            if (!Words.IsEmpty()) Line(Name.IsEmpty() ? Words : Name+TEXT(" — ")+Words,HeardRows);
        }
        if (AtEnd) HeardScroll->ScrollToEnd();
    }

    bool WorldPaused() const
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        return Bool(Object(View, TEXT("clock")), TEXT("paused"));
    }

    void SubmitTerms(bool bShow)
    {
        if (!CanSubmitDraft(bShow) || !Ready()) return;
        TArray<TSharedPtr<FJsonValue>> Give, Receive;
        for (const auto& Term : Terms)
        {
            if (bShow && !Term.bGive) continue;
            const auto Amount = Quantity(Term.Quantity, Term.Item, !bShow && Term.bGive);
            const double Revision = NumberOr(Term.Item, TEXT("revision"), -1);
            const double Placement = NumberOr(Term.Item, TEXT("placementRevision"), -1);
            if (!Amount || Revision < 0 || Placement < 0)
            {
                Status = FText::FromString(TEXT("Choose an available whole-number quantity."));
                return;
            }
            auto Lot = MakeShared<FJsonObject>();
            Lot->SetStringField(TEXT("itemId"), String(Term.Item, TEXT("id")));
            Lot->SetNumberField(TEXT("quantity"), static_cast<double>(Amount.GetValue()));
            Lot->SetNumberField(TEXT("expectedRevision"), Revision);
            Lot->SetNumberField(TEXT("placementRevision"), Placement);
            double Contents;
            if (Number(Term.Item, TEXT("contentsRevision"), Contents))
                Lot->SetNumberField(TEXT("expectedContentsRevision"), Contents);
            (Term.bGive ? Give : Receive).Add(MakeShared<FJsonValueObject>(Lot));
        }
        if (Give.IsEmpty())
        {
            Status = FText::FromString(Label(TEXT("selectionHint")));
            return;
        }
        auto Command = MakeShared<FJsonObject>();
        Command->SetStringField(TEXT("type"), TEXT("handover"));
        Command->SetStringField(TEXT("handoverOperation"), bShow ? TEXT("show") : PriorOffer ? TEXT("counter") : TEXT("offer"));
        Command->SetStringField(TEXT("targetId"), Key.Contact);
        Command->SetArrayField(TEXT("offeredItems"), MoveTemp(Give));
        if (!bShow) Command->SetArrayField(TEXT("requestedItems"), MoveTemp(Receive));
        if (!bShow && PriorOffer)
        {
            Command->SetStringField(TEXT("offerId"), String(PriorOffer, TEXT("id")));
            Command->SetNumberField(TEXT("expectedOfferRevision"), NumberOr(PriorOffer, TEXT("revision"), -1));
        }
        if (Actions.Submit(Command) && !bShow) SubmittedTerms = Command;
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    FOpenLegendTradeActions Actions;
    TSharedPtr<SVerticalBox> Rows, Stock, Baskets, HeardRows;
    TSharedPtr<SScrollBox> HeardScroll, StockScroll;
    TWeakPtr<FJsonValue> Conversation;
    TWireStringMap<FObject> OwnedArt;
    FTradeKey Key, DataKey;
    struct FSuspendedTradeDraft
    {
        FTradeKey Owner;
        TArray<FTerm> Terms;
        FObject PriorOffer, SubmittedTerms, InventorySource;
        bool bInventorySelectionPending = false;
    };
    TOptional<FSuspendedTradeDraft> SuspendedDraft;
    FObject Data, PriorOffer, SubmittedTerms, InventorySource;
    TArray<FObject> OfferedWrites;
    FString ChosenOffer, LastOfferId;
    TWireStringMap<FTerm> DisplayTerms;
    TWeakPtr<const FJsonObject> DisplayRead;
    FString DisplayOfferId;
    double DisplayRevision = -1.;
    TArray<FRemovedTerm> RemovedTerms;
    TWireStringMap<double> ChangedTerms;
    TWireStringMap<TWeakPtr<SEditableTextBox>> QuantityFields;
    TWeakPtr<FActiveTimerHandle> HighlightTimer;
    static constexpr double HighlightSeconds = 2.5;
    double LastChangeAt = 0.;
    bool bHaveDisplayTerms = false;
    bool bEditing = false;
    bool bInventorySelectionPending = false;
    bool bReviewCurrent = false;
    bool bDisplayEditable = false, bWithheldRemoval = false;
    bool bOfferChanged = false;
    double LastOfferRevision = -1.;
    EValueDifference ValueDifference = EValueDifference::None;
    TArray<FTerm> Terms;
    TArray<FString> ReviewedOwnItemIds;
    TArray<TSharedPtr<FJsonValue>> OtherLots;
    FString OtherCursor, Search;
    FText Status;
    static constexpr int32 LotsPerPage = 30;
    int32 VisibleLots = LotsPerPage;
    uint64 ReadId = 0, OtherSerial = 0, OtherReadId = 0;
    bool bLoading = false, bReadAfterWrite = false;
    bool bReadRemembered = false;
    bool bBrowseRequested = false;
    bool bSuspendedForSpeech = false;
    bool bPriorCurrent = true;
    bool bInstalledArt = false;
};
}

TSharedRef<SWidget> MakeOpenLegendTrade(UOpenLegendSession& Session, FOpenLegendTradeActions Actions)
{
    return SNew(SOpenLegendTrade, MoveTemp(Actions)).Session(&Session);
}

void OpenOpenLegendTrade(SWidget& Widget, FObject InventorySource)
{
    static_cast<SOpenLegendTrade&>(Widget).Open(MoveTemp(InventorySource));
}

bool IsOpenLegendTradeOpen(const SWidget& Widget)
{
    return static_cast<const SOpenLegendTrade&>(Widget).IsOpenForSelection();
}

void SetOpenLegendTradeContact(SWidget& Widget, const FString& Contact)
{
    static_cast<SOpenLegendTrade&>(Widget).SetContact(Contact);
}

void ReportOpenLegendTradeWrite(SWidget& Widget, const FObject& Command, bool bAccepted, const FString& Message)
{
    static_cast<SOpenLegendTrade&>(Widget).WriteResult(Command, bAccepted, Message);
}
