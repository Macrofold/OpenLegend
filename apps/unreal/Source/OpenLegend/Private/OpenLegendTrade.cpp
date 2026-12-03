#include "OpenLegendTrade.h"
#include "OpenLegendGlass.h"
#include "OpenLegendArt.h"
#include "Widgets/Layout/SBorder.h"
#include "OpenLegendMenuStyle.h"

#include "Net/OpenLegendSession.h"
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
    FString Revision;
    double InventoryRevision = -1;
    bool bCanUseInventory = false;

    bool SameOwner(const FTradeKey& Other) const
    {
        return SameWireText(Contact, Other.Contact) && SameWireText(Scope, Other.Scope)
            && SameWireText(TradeScope, Other.TradeScope) && SameWireText(Timeline, Other.Timeline)
            && SameWireText(History, Other.History);
    }

    bool operator==(const FTradeKey& Other) const
    {
        return SameOwner(Other) && SameWireText(Revision, Other.Revision)
            && InventoryRevision == Other.InventoryRevision && bCanUseInventory == Other.bCanUseInventory;
    }
};

struct FTerm
{
    FObject Item;
    FString Quantity;
    bool bGive = false;
    bool bCurrent = true;
};

TOptional<uint64> Quantity(const FString& Text, const FObject& Item)
{
    const double Maximum = NumberOr(Item, TEXT("quantity"), 0);
    uint64 Count = 0;
    if (!LexTryParseString(Count, *Text) || Count == 0 || Count > 9007199254740991ULL
        || !SameWireText(Text, FString::Printf(TEXT("%llu"), static_cast<unsigned long long>(Count)))
        || static_cast<double>(Count) > Maximum
        || (Bool(Item, TEXT("whole")) && static_cast<double>(Count) != Maximum))
        return {};
    return Count;
}

// Only these pins may be reused by an unsubmitted draft after the trade cut refreshes.
bool SameLot(const FObject& First, const FObject& Second)
{
    return SameWireText(String(First, TEXT("id")), String(Second, TEXT("id")))
        && NumberOr(First, TEXT("revision"), -1) == NumberOr(Second, TEXT("revision"), -2)
        && NumberOr(First, TEXT("placementRevision"), -1) == NumberOr(Second, TEXT("placementRevision"), -2)
        && NumberOr(First, TEXT("contentsRevision"), -1) == NumberOr(Second, TEXT("contentsRevision"), -1);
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
                    .OnClicked(this, &SOpenLegendTrade::Open)]
                + SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Right)[
                    SNew(SBox).MinDesiredHeight(28).Visibility_Lambda([this] { return PanelVisibility(); })[
                        SNew(SMenuToggleButton).ButtonStyle(&FMenuStyle::Get().Quiet).TextStyle(&FMenuStyle::Get().ControlLabel)
                            .Text(NSLOCTEXT("OpenLegend", "TradeBackToInspection", "Back to inspection"))
                            .OnClicked(this, &SOpenLegendTrade::ClosePanel)]]]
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

    bool IsOpenForSelection() const
    {
        const auto Selected = Object(Actions.SelectedContact(), TEXT("trade"));
        return !Key.Contact.IsEmpty() && SameWireText(Key.Contact, String(Selected, TEXT("personId")));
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
        Result.Revision = String(Summary, TEXT("revision"));
        Result.InventoryRevision = NumberOr(Player, TEXT("inventoryRevision"), -1.0);
        Result.bCanUseInventory = Bool(Player, TEXT("canUseInventory"));
        if (Bool(Access, TEXT("controlling")) && !Result.Scope.IsEmpty() && !Result.TradeScope.IsEmpty()
            && !Result.Timeline.IsEmpty() && !Result.Revision.IsEmpty())
            Result.Contact = String(Summary, TEXT("personId"));
        return Result;
    }

public:
    FReply Open()
    {
        const FTradeKey Now = Current();
        bSuspendedForSpeech = false;
        if (Now == Key && Data && DataKey == Key) return FReply::Handled();
        if (!Now.SameOwner(Key)) ClosePanel();
        else if (!Key.Contact.IsEmpty() && !(Now == Key))
        {
            ViewChanged();
            return FReply::Handled();
        }
        Key = Now;
        if (!Key.Contact.IsEmpty())
        {
            Actions.Opened();
            Read();
        }
        return FReply::Handled();
    }

private:
    FReply ClosePanel()
    {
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
        Terms.Reset();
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
        if (Key.Contact.IsEmpty()) return;
        const FTradeKey Now = Current();
        if (!Now.SameOwner(Key))
        {
            // The composer releases the inspection selection. Keep this draft
            // only while the same person and private trade scope remain visible.
            if (bSuspendedForSpeech && Current(Key.Contact).SameOwner(Key)) return;
            ClosePanel();
            return;
        }
        if (Now == Key) { UpdateSpeech(); return; }
        if (!SameWireText(Now.Revision, Key.Revision))
        {
            OtherLots.Reset();
            OtherCursor.Reset();
            bReadRemembered = false;
        }
        OtherReadId = 0;
        Key = Now;
        Read();
    }

    bool Ready() const
    {
        return HasCurrentData() && Key == Current();
    }

    bool HasCurrentData() const
    {
        return Data && DataKey == Key && !bLoading && Actions.CanSubmit();
    }

    void Read()
    {
        auto* Owner = Session.Get();
        if (!Owner || bLoading || Key.Contact.IsEmpty()) return;
        Status = FText::FromString(TEXT("Reading current offers…"));
        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("personId"), Key.Contact);
        const auto Requested = Key;
        const uint64 Id = ++ReadId;
        bLoading = Owner->Send(TEXT("/api/trade"), Body,
            [Weak = TWeakPtr<SOpenLegendTrade>(SharedThis(this)), Id, Requested](int32, FObject Result)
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
            const auto NewData = Object(Result, TEXT("trade"));
            if (!Bool(Result, TEXT("ok")) || !SameWireText(String(NewData, TEXT("scope")), Requested.TradeScope)
                || !SameWireText(String(NewData, TEXT("personId")), Requested.Contact))
            {
                Self->Fail(String(Result, TEXT("message")));
                return;
            }
            Self->Data = NewData;
            Self->DataKey = Requested;
            Self->Status = FText::GetEmpty();
            Self->RefreshDraft();
            Self->Render();
        });
        if (!bLoading) Fail({});
    }

    void Fail(const FString& Reason)
    {
        Status = FText::FromString(Reason.IsEmpty() ? TEXT("Offers are unavailable.") : Reason);
        DataKey = {};
        Rows->ClearChildren();
        Rows->AddSlot().AutoHeight()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Refresh"))).OnClicked_Lambda([this]
            {
                ViewChanged();
                Read();
                return FReply::Handled();
            })];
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
        TAttribute<bool> Enabled = true, bool bPrimary = false)
    {
        const auto& Style = FMenuStyle::Get();
        return SNew(SBox).MinDesiredHeight(30)[
            SNew(SMenuToggleButton).ButtonStyle(bPrimary ? &Style.Primary : &Style.Quiet).TextStyle(&Style.ControlLabel)
            .Text(FText::FromString(Text)).ContentPadding(FMargin(8, 4))
            .IsEnabled_Lambda([this, Enabled] { return Enabled.Get() && HasCurrentData(); })
            .OnClicked_Lambda([this, Click = MoveTemp(Click)] {
                if (Ready()) Click();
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

    void AddTerm(const FObject& Item, bool bGive, bool bFullQuantity)
    {
        const FString Id = String(Item, TEXT("id"));
        const auto Count = NumberOr(Item, TEXT("quantity"), 0);
        if (Id.IsEmpty() || Count < 1 || Count > 9007199254740991.0 || Count != FMath::FloorToDouble(Count)
            || Terms.Num() >= NumberOr(Data, TEXT("maximumLots"), 0) || IsSelected(Item, bGive))
            return;
        Terms.Add({Item, LexToString(static_cast<uint64>(Bool(Item, TEXT("whole")) || bFullQuantity ? Count : 1)), bGive});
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

    void RefreshDraft()
    {
        const auto Prior = CurrentPrior();
        bPriorCurrent = !PriorOffer || !!Prior;
        for (auto& Term : Terms)
        {
            const auto Find = [&Term](const TArray<TSharedPtr<FJsonValue>>& Lots) -> FObject {
                for (const auto& Entry : Lots)
                {
                    const auto Item = Record(Entry);
                    if (Item && SameLot(Item, Term.Item)) return Item;
                }
                return nullptr;
            };
            const TCHAR* Side = Term.bGive ? TEXT("give") : TEXT("receive");
            auto Item = Find(Array(Data, Term.bGive ? TEXT("ownLots") : TEXT("knownLots")));
            if (!Item && !Term.bGive) Item = Find(OtherLots);
            if (!Item && Prior) Item = Find(Array(Prior, Side));
            Term.bCurrent = !!Item;
            if (Item) Term.Item = MoveTemp(Item);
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
        if (!Owner->Send(TEXT("/api/trade/disclosures"), Body,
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
        const FText SearchLabel = FText::FromString(TEXT("Find items…"));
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
                            })]]]
            + SVerticalBox::Slot().AutoHeight()[
                SNew(SBox).MaxDesiredHeight(262)[SAssignNew(StockScroll, SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                    .ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                    .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(4)
                    + SScrollBox::Slot()[SAssignNew(Stock, SVerticalBox)]]];
        Rows->AddSlot().AutoHeight()[
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Top).Padding(0, 0, 10, 0)[Browse]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Top)[SAssignNew(Baskets, SVerticalBox)]];
        RenderStock();
        StockScroll->SetScrollOffset(BrowseOffset);
        RenderBaskets();
        Rows->AddSlot().AutoHeight().Padding(0, 10, 0, 6)[
            SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&Style.Divider)]];
        const auto SpeechHeading = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Heading(TEXT("Conversation"))];
        if (Actions.Negotiate && Bool(Actions.SelectedContact(), TEXT("canTalk")))
            SpeechHeading->AddSlot().AutoWidth()[Button(TEXT("Speak"), [this] {
                bSuspendedForSpeech = true;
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
                        if (Ready())
                        {
                            AddTerm(Item, bGive, false);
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
        else Line(Query.IsEmpty() && !bGive ? Label(TEXT("unknown")) : TEXT("No matching items."), Stock);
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

    void RenderBaskets()
    {
        const auto& Style = FMenuStyle::Get();
        Baskets->ClearChildren();
        const bool bGiftOnly = Bool(Data, TEXT("giftOnly"));
        const auto Give = SNew(SVerticalBox) + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[Heading(Label(TEXT("give")))];
        const auto Receive = SNew(SVerticalBox) + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[Heading(Label(TEXT("receive")))];
        for (int32 Index = 0; Index < Terms.Num(); ++Index)
        {
            const auto& Term = Terms[Index];
            const auto Basket = Term.bGive ? Give : Receive;
            const FText Count = FText::FromString(Term.Quantity);
            const FText QuantityName = FText::FromString(Label(Term.bGive ? TEXT("giveQuantity") : TEXT("receiveQuantity")));
            TSharedRef<SWidget> QuantityField = SNullWidget::NullWidget;
            if (Bool(Term.Item, TEXT("whole"))) QuantityField = SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(Count);
            else QuantityField = SNew(SEditableTextBox).Style(&Style.Field).Text(Count)
                .AccessibleText(QuantityName).HintText(QuantityName)
                .IsEnabled_Lambda([this] { return HasCurrentData(); })
                .OnTextChanged_Lambda([this, Index](const FText& Value) {
                    if (Terms.IsValidIndex(Index)) Terms[Index].Quantity = Value.ToString();
                });
            const FText Remove = FText::Format(FText::FromString(TEXT("Remove {0}")), FText::FromString(LotName(Term.Item)));
            Basket->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[
                SNew(SBorder).BorderImage(&Style.Well).Padding(FMargin(4, 2))[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 5, 0)[LotArt(Term.Item, Term.bGive, 25.f)]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                        SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(FText::FromString(LotName(Term.Item))).AutoWrapText(true)
                            .ColorAndOpacity(Term.bCurrent ? Style.Ink : Style.Muted)]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(5, 0)[
                        SNew(SBox).WidthOverride(52)[QuantityField]]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                        SNew(SBox).WidthOverride(26).HeightOverride(26)[
                            SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(4).AccessibleText(Remove)
                            .ToolTip(MakeJadeToolTip(Remove)).IsEnabled_Lambda([this] { return HasCurrentData(); })
                            .OnClicked_Lambda([this, Index] {
                                if (Ready() && Terms.IsValidIndex(Index))
                                {
                                    Terms.RemoveAt(Index);
                                    RenderBaskets();
                                }
                                return FReply::Handled();
                            })[Glyph(TEXT("ui-close"), 13.f)]]]]];
        }
        const bool bHasGive = Terms.ContainsByPredicate([](const FTerm& Term) { return Term.bGive; });
        const bool bHasReceive = Terms.ContainsByPredicate([](const FTerm& Term) { return !Term.bGive; });
        if (!bHasGive) Line(Label(TEXT("choose")), Give);
        if (!bHasReceive) Line(Label(TEXT("gift")), Receive);
        Baskets->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[SNew(SBorder).BorderImage(&Style.Well).Padding(7)[Give]];
        if (!bGiftOnly)
            Baskets->AddSlot().AutoHeight().Padding(0, 0, 0, 6)[SNew(SBorder).BorderImage(&Style.Well).Padding(7)[Receive]];
        const auto DraftControls = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
        if (PriorOffer)
            DraftControls->AddSlot()[Button(Label(TEXT("newOffer")), [this] {
                Terms.Reset(); PriorOffer.Reset(); bPriorCurrent = true; RenderBaskets();
            })];
        if (!Terms.IsEmpty())
            DraftControls->AddSlot()[Button(Label(PriorOffer ? TEXT("counter") : TEXT("offer")), [this] { SubmitTerms(); },
                TAttribute<bool>::CreateLambda([this, bHasGive] { return !WorldPaused() && bHasGive && bPriorCurrent
                    && (!Bool(Data, TEXT("giftOnly")) || (!PriorOffer && !Terms.ContainsByPredicate([](const FTerm& Term) { return !Term.bGive; })))
                    && Terms.Num() <= NumberOr(Data, TEXT("maximumLots"), 0)
                    && !Terms.ContainsByPredicate([](const FTerm& Term) { return !Term.bCurrent || !Quantity(Term.Quantity, Term.Item); }); }), true)];
        Baskets->AddSlot().AutoHeight()[DraftControls];
        if (!bPriorCurrent) Line(Label(TEXT("draftChanged")), Baskets);
        else if (Terms.ContainsByPredicate([](const FTerm& Term) { return !Term.bCurrent; })) Line(Label(TEXT("reviewItem")), Baskets);
        if (!Terms.IsEmpty())
            Baskets->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                .Text_Lambda([this] {
                    return WorldPaused() ? NSLOCTEXT("OpenLegend", "TradePaused", "Resume the world to act.")
                        : FText::FromString(Label(TEXT("noTransfer")));
                })];
        RenderOffers();
    }

    void RenderOffers()
    {
        const auto& Style = FMenuStyle::Get();
        for (const auto& Entry : Array(Data, TEXT("offers")))
        {
            const auto Offer = Record(Entry);
            const auto Card = SNew(SVerticalBox) + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[
                Heading(Label(Bool(Offer, TEXT("incoming")) ? TEXT("incoming") : TEXT("waiting")))];
            for (const auto* Side : {TEXT("give"), TEXT("receive")})
            {
                const auto& Items = Array(Offer, Side);
                if (Items.IsEmpty()) continue;
                Card->AddSlot().AutoHeight().Padding(0, 3, 0, 0)[Heading(Label(Side))];
                for (const auto& Value : Items)
                {
                    const auto Item = Record(Value);
                    Line(LotLabel(Item, FText::AsNumber(NumberOr(Item, TEXT("quantity"), 0))).ToString(), Card);
                }
            }
            const auto Choices = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
            for (const auto& Value : Array(Offer, TEXT("actions")))
            {
                const auto Action = Record(Value);
                const auto Command = Object(Action, TEXT("command"));
                if (Command)
                    Choices->AddSlot()[Button(String(Action, TEXT("label")), [this, Command] { Actions.Submit(MakeShared<FJsonObject>(*Command)); },
                        Bool(Action, TEXT("enabled")), SameWireText(String(Command, TEXT("handoverOperation")), TEXT("accept")))];
            }
            if (!Bool(Data, TEXT("giftOnly")))
                Choices->AddSlot()[Button(Label(TEXT("counter")), [this, Offer] {
                    Terms.Reset();
                    PriorOffer = Offer;
                    bPriorCurrent = true;
                    for (const auto& Lot : Array(Offer, TEXT("give"))) AddTerm(Record(Lot), true, true);
                    for (const auto& Lot : Array(Offer, TEXT("receive"))) AddTerm(Record(Lot), false, true);
                    RenderBaskets();
                })];
            Card->AddSlot().AutoHeight().Padding(0, 4, 0, 0)[Choices];
            Baskets->AddSlot().AutoHeight().Padding(0, 8, 0, 0)[SNew(SBorder).BorderImage(&Style.Well).Padding(7)[Card]];
        }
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

    void SubmitTerms()
    {
        if (WorldPaused()) return;
        TArray<TSharedPtr<FJsonValue>> Give, Receive;
        for (const auto& Term : Terms)
        {
            const auto Amount = Quantity(Term.Quantity, Term.Item);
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
        if (Give.IsEmpty() || !bPriorCurrent)
        {
            Status = FText::FromString(Label(TEXT("selectionHint")));
            return;
        }
        auto Command = MakeShared<FJsonObject>();
        Command->SetStringField(TEXT("type"), TEXT("handover"));
        Command->SetStringField(TEXT("handoverOperation"), PriorOffer ? TEXT("counter") : TEXT("offer"));
        Command->SetStringField(TEXT("targetId"), Key.Contact);
        Command->SetArrayField(TEXT("offeredItems"), MoveTemp(Give));
        Command->SetArrayField(TEXT("requestedItems"), MoveTemp(Receive));
        if (PriorOffer)
        {
            Command->SetStringField(TEXT("offerId"), String(PriorOffer, TEXT("id")));
            Command->SetNumberField(TEXT("expectedOfferRevision"), NumberOr(PriorOffer, TEXT("revision"), -1));
        }
        Actions.Submit(Command);
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    FOpenLegendTradeActions Actions;
    TSharedPtr<SVerticalBox> Rows, Stock, Baskets, HeardRows;
    TSharedPtr<SScrollBox> HeardScroll, StockScroll;
    TWeakPtr<FJsonValue> Conversation;
    TWireStringMap<FObject> OwnedArt;
    FTradeKey Key, DataKey;
    FObject Data, PriorOffer;
    TArray<FTerm> Terms;
    TArray<TSharedPtr<FJsonValue>> OtherLots;
    FString OtherCursor, Search;
    FText Status;
    static constexpr int32 LotsPerPage = 30;
    int32 VisibleLots = LotsPerPage;
    uint64 ReadId = 0, OtherSerial = 0, OtherReadId = 0;
    bool bLoading = false;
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

void OpenOpenLegendTrade(SWidget& Widget)
{
    static_cast<SOpenLegendTrade&>(Widget).Open();
}

bool IsOpenLegendTradeOpen(const SWidget& Widget)
{
    return static_cast<const SOpenLegendTrade&>(Widget).IsOpenForSelection();
}
