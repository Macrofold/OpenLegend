// What one person can make, listed under the workshop piece each thing needs.
// Recipe rows stay the same while a method is known. What is carried, worn and
// in reach arrives beside them, so every count here joins the two by item kind.
#include "OpenLegendCrafting.h"

#include "Net/OpenLegendSession.h"
#include "OpenLegendArt.h"
#include "OpenLegendActions.h"
#include "OpenLegendGlass.h"
#include "OpenLegendOwnWork.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "Widgets/Layout/SBorder.h"
#include "OpenLegendMenuStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBox.h"
#include "OpenLegendDisclosure.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SResponsiveGridPanel.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

// A count that falls short of what the work needs.
const FLinearColor ShortColor(1.f, .45f, .36f);

FString Amount(double Value)
{
    return FText::AsNumber(Value).ToString();
}

TSharedRef<STextBlock> Line(const FString& Value, bool bHeading = false)
{
    const auto& Style = FMenuStyle::Get();
    return SNew(STextBlock).Text(FText::FromString(Value)).AutoWrapText(true)
        .Font(bHeading ? Style.Title(15) : Style.Body(10.5f)).ColorAndOpacity(Style.Ink);
}

FString RecipeTitle(const FObject& Recipe)
{
    TArray<FString> OutputNames;
    for (const auto& Output : Array(Recipe, TEXT("outputs"))) OutputNames.Add(String(Record(Output), TEXT("name")));
    return OutputNames.IsEmpty() ? String(Recipe, TEXT("name")) : FString::Join(OutputNames, TEXT(", "));
}

// What the player carries, wears and stands beside in the current view.
struct FSupplies
{
    FSupplies() = default;
    explicit FSupplies(const FObject& View)
        : Loose(Object(View, TEXT("craftStock"))), Worn(Object(View, TEXT("wornStock")))
    {
        for (const auto& Kind : Array(View, TEXT("stationsInReach")))
            if (Kind && Kind->Type == EJson::String) Stations.Add(Kind->AsString());
    }

    // Making something never uses up what is worn or held. A kept tool can be either.
    double Material(const FObject& Item) const { return NumberOr(Loose, *String(Item, TEXT("definitionId")), 0); }
    double Tool(const FObject& Item) const
    {
        return Material(Item) + NumberOr(Worn, *String(Item, TEXT("definitionId")), 0);
    }
    int32 Station(const FString& Kind) const
    {
        return Stations.IndexOfByPredicate([&Kind](const FString& Here) { return SameWireText(Here, Kind); });
    }

    bool HasTools(const FObject& Recipe) const
    {
        for (const auto& Entry : Array(Recipe, TEXT("retainedTools")))
        {
            const auto Row = Record(Entry);
            const double Needed = NumberOr(Row, TEXT("quantity"), 0);
            if (!Array(Row, TEXT("choices")).ContainsByPredicate([&](const auto& Choice)
                { return Tool(Record(Choice)) >= Needed; })) return false;
        }
        return true;
    }

    // How many times the carried materials cover this recipe.
    int32 Batches(const FObject& Recipe) const
    {
        double Most = MaxBatch;
        for (const auto& Entry : Array(Recipe, TEXT("ingredients")))
        {
            const auto Row = Record(Entry);
            Most = FMath::Min(Most, FMath::FloorToDouble(Material(Row) / FMath::Max(1., NumberOr(Row, TEXT("quantity"), 1))));
        }
        return static_cast<int32>(Most);
    }

    bool Covers(const FObject& Recipe) const { return Batches(Recipe) > 0 && HasTools(Recipe); }

    // "Iron bar 1 / 2" for each material or tool that is short.
    FString Missing(const FObject& Recipe) const
    {
        TArray<FString> Short;
        for (const auto& Entry : Array(Recipe, TEXT("ingredients")))
        {
            const auto Row = Record(Entry);
            const double Have = Material(Row), Need = NumberOr(Row, TEXT("quantity"), 0);
            if (Have < Need) Short.Add(String(Row, TEXT("name")) + TEXT(" ") + Amount(Have) + TEXT(" / ") + Amount(Need));
        }
        if (!HasTools(Recipe))
            for (const auto& Entry : Array(Recipe, TEXT("retainedTools")))
                if (const auto& Choices = Array(Record(Entry), TEXT("choices")); !Choices.IsEmpty())
                    Short.Add(String(Record(Choices[0]), TEXT("name")));
        return FString::Join(Short, TEXT(", "));
    }

    static constexpr int32 MaxBatch = 99;
    FObject Loose, Worn;
    TArray<FString> Stations;
};

// A kept tool's row only names it. Its picture comes from the player's bag, or from a method
// that makes or uses it.
FObject Pictured(const FObject& View, const FObject& Tool)
{
    const FString Id = String(Tool, TEXT("definitionId"));
    for (const auto& Entry : Array(Object(View, TEXT("player")), TEXT("inventory")))
        if (const auto Item = Record(Entry); SameWireText(String(Item, TEXT("definitionId")), Id)) return Item;
    for (const auto& Recipe : Array(View, TEXT("recipes")))
        for (const TCHAR* Part : {TEXT("outputs"), TEXT("ingredients")})
            for (const auto& Entry : Array(Record(Recipe), Part))
                if (const auto Item = Record(Entry); SameWireText(String(Item, TEXT("definitionId")), Id)) return Item;
    return Tool;
}

FString StationKind(const FObject& Recipe) { return String(Object(Recipe, TEXT("station")), TEXT("kind")); }

FString StationName(const FObject& Recipe, bool bArticle)
{
    const FString Name = String(Object(Recipe, TEXT("station")), TEXT("name")).ToLower();
    if (!bArticle || Name.IsEmpty()) return Name;
    return (FString(TEXT("aeiou")).Contains(Name.Left(1)) ? TEXT("an ") : TEXT("a ")) + Name;
}

// One shape made in several metals shares an entry. Anything else has its own.
FString EntryKey(const FObject& Recipe)
{
    const FString Shape = String(Object(Recipe, TEXT("variant")), TEXT("shape"));
    return Shape.IsEmpty() ? String(Recipe, TEXT("id"))
        : StationKind(Recipe) + TEXT("\n") + String(Object(Recipe, TEXT("category")), TEXT("id")) + TEXT("\n") + Shape;
}

FObject MainOutput(const FObject& Recipe)
{
    const auto& Outputs = Array(Recipe, TEXT("outputs"));
    return Outputs.IsEmpty() ? nullptr : Record(Outputs[0]);
}

struct FEntry
{
    int32 Section = 0, Category = 0;
    TArray<FObject, TInlineAllocator<6>> Variants;

    // The chosen metal, else the best one the player has the materials for.
    FObject Pick(const FSupplies& Supplies, const FString& Chosen) const
    {
        FObject Best;
        for (const auto& Row : Variants)
        {
            if (!Chosen.IsEmpty() && SameWireText(String(Row, TEXT("id")), Chosen)) return Row;
            if (Supplies.Covers(Row)) Best = Row;
        }
        return Best ? Best : Variants[0];
    }
};

class SRecipeSearch final : public SEditableTextBox
{
public:
    FSimpleDelegate Close;
    FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override
    {
        // The inner editor handles its selection first. Close the workspace
        // when Escape reaches the box instead of leaving focus on its border.
        if (Event.GetKey() == EKeys::Escape)
        {
            Close.ExecuteIfBound();
            return FReply::Handled();
        }
        return SEditableTextBox::OnKeyDown(Geometry, Event);
    }
};

const FString CraftedEvent = TEXT("crafted");

class SCrafting final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SCrafting) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(TFunction<bool()>, CanSubmit)
        SLATE_ARGUMENT(TFunction<bool(TSharedPtr<FJsonObject>)>, Submit)
        SLATE_ARGUMENT(TFunction<void(const FString&, const FObject&)>, WalkToPiece)
        SLATE_EVENT(FSimpleDelegate, Close)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        CanSubmit = Args._CanSubmit;
        Submit = Args._Submit;
        WalkToPiece = Args._WalkToPiece;
        const auto& Style = FMenuStyle::Get();
        const auto Divider = [&Style] {
            return SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&Style.Divider)];
        };
        ChildSlot[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
            .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll) + SScrollBox::Slot().Padding(8, 12)[
            SNew(SResponsiveGridPanel, 24).ColumnGutter(12).RowGutter(12)
            + SResponsiveGridPanel::Slot(0).ColumnSpan(0, 24).ColumnSpan(560, 8).ColumnSpan(920, 5).VAlign(VAlign_Top)[
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(8, 0)[
                    SNew(SBox).MinDesiredHeight(32)[SAssignNew(Owned, SCheckBox).Style(&Style.Check)
                        .OnCheckStateChanged_Lambda([this](ECheckBoxState NewState)
                        { bHaveAll = NewState == ECheckBoxState::Checked; Render(); })[Line(TEXT("Have everything"))]]]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 4)[Divider()]
                + SVerticalBox::Slot().AutoHeight()[SAssignNew(Categories, SVerticalBox)]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 4)[SNew(SMenuDisclosure).InitiallyCollapsed(true)
                    .HeaderContent()[Line(TEXT("Method source"))]
                    .BodyContent()[SAssignNew(Sources, SVerticalBox)]]]
            + SResponsiveGridPanel::Slot(0).ColumnSpan(0, 24).ColumnSpan(560, 16).ColumnSpan(920, 10).VAlign(VAlign_Top)[
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[
                    SNew(SBox).MinDesiredHeight(32)[SNew(SOverlay)
                        + SOverlay::Slot()[
                            SAssignNew(Search, SRecipeSearch).Style(&Style.Field).Padding(FMargin(36, 4, 8, 4))
                            .AccessibleText(FText::FromString(TEXT("Search recipes")))
                            .HintText(FText::FromString(TEXT("Search recipes")))
                            .OnTextChanged_Lambda([this](const FText& Input)
                            {
                                auto Next = Input.ToString().TrimStartAndEnd();
                                if (SameWireText(Query, Next)) return;
                                Query = MoveTemp(Next);
                                Render();
                            })]
                        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(12, 0)[
                            SNew(SBox).WidthOverride(16).HeightOverride(16).Visibility(EVisibility::HitTestInvisible)[
                                SNew(SImage).Image(Style.Icon(TEXT("ui-search")))]]]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SBox).MaxDesiredHeight(460)[
                        SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                        .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
                        + SScrollBox::Slot()[SAssignNew(Recipes, SVerticalBox)]]]]
            + SResponsiveGridPanel::Slot(0).ColumnSpan(0, 24).ColumnSpan(920, 9).VAlign(VAlign_Top)[
                SAssignNew(Details, SVerticalBox)]]];
        Search->Close = Args._Close;
        SetVisibility(EVisibility::Collapsed);
        Session->OnViewChanged.AddSP(this, &SCrafting::Changed);
    }

    ~SCrafting()
    {
        if (Session.IsValid()) Session->OnViewChanged.RemoveAll(this);
    }

    void Open(bool bOpen)
    {
        if (bOpen == bVisible) return;
        bVisible = bOpen;
        SetVisibility(bOpen ? EVisibility::Visible : EVisibility::Collapsed);
        if (bVisible) UpdateView(true);
        else
        {
            ResetOffer();
            DisplayOptions();
        }
    }

    void Ordered(const FObject& Command)
    {
        if (Batch && (!Command || Batch->Asked != Command)) Batch.Reset();
    }

    void Answered(const FObject& Command, bool bAccepted)
    {
        if (!Batch || !Batch->Asked || Batch->Asked != Command) return;
        if (!bAccepted) return Batch.Reset();
        Batch->Asked.Reset();
        Batch->Work.Begin();
    }

    void FocusSearch() { FSlateApplication::Get().SetKeyboardFocus(Search); }

private:
    void Changed()
    {
        UpdateView(false);
        ContinueBatch();
    }

    void UpdateView(bool bOpening)
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const FString Scope = String(Object(View, TEXT("access")), TEXT("scope"));
        const FString Timeline = String(View, TEXT("saveTimeline"));
        const FString Epoch = String(View, TEXT("historyEpoch"));
        const bool bScopeChanged = !SameWireText(Scope, CurrentScope) || !SameWireText(Timeline, CurrentTimeline)
            || !SameWireText(Epoch, CurrentEpoch);
        if (bScopeChanged)
        {
            ResetOffer();
            Batch.Reset();
            ActiveRecipe.Reset();
            MoreOptions.Reset();
            OfferFeedback.Reset();
            Duration.Reset();
            CurrentScope = Scope;
            CurrentTimeline = Timeline;
            CurrentEpoch = Epoch;
            ChosenRecipe.Reset(); Category.Reset(); Source.Reset(); Query.Reset(); bHaveAll = false;
            Rows.Reset(); ShownMethod.Reset(); bRendered = false;
            Search->SetText(FText::GetEmpty());
            Owned->SetIsChecked(ECheckBoxState::Unchecked);
            Categories->ClearChildren(); Recipes->ClearChildren(); Details->ClearChildren(); Sources->ClearChildren();
        }
        if (!bVisible || !View) return;
        const auto Rec = View->TryGetField(TEXT("recipes"));
        const auto Clock = Object(View, TEXT("clock"));
        const bool Paused = Bool(Clock, TEXT("paused"));
        const double Speed = NumberOr(Clock, TEXT("baseRatio"), 0) * NumberOr(Clock, TEXT("speed"), 0);
        const bool Control = Bool(Object(View, TEXT("access")), TEXT("controlling"));
        const auto Body = Object(View, TEXT("player"));
        const double Stock = NumberOr(Body, TEXT("inventoryRevision"), -1);
        const FSupplies Now(View);
        const auto Reach = View->TryGetField(TEXT("stationsInReach"));
        const bool bSuppliesChanged = Supplies.Loose != Now.Loose || Supplies.Worn != Now.Worn || StationsRead.Pin() != Reach;
        const bool bWornChanged = Supplies.Worn != Now.Worn;
        Supplies = Now;
        StationsRead = Reach;
        FindPiece(View);
        const bool Alive = Bool(Body, TEXT("alive"));
        const auto Presentation = Object(View, TEXT("presentation"));
        const auto Config = Object(Presentation, TEXT("crafting"));
        const auto Release = Object(View, TEXT("presentationRelease"));
        const bool bNewRecipes = Rows.Pin() != Rec;
        const bool bNewArt = ArtRelease.Pin() != Release;
        const bool bListChanged = bScopeChanged || !bRendered || bNewRecipes || bNewArt || bSuppliesChanged
            || CraftingConfig.Pin() != Config;
        const bool bOffersChanged = bOpening || bScopeChanged || bNewRecipes || bSuppliesChanged || bPaused != Paused
            || bControl != Control || Stock != InventoryRevision || bAlive != Alive;
        const bool bTimingChanged = Rate != Speed || bPaused != Paused;
        if (!bListChanged && !bOffersChanged && !bTimingChanged) return;
        CraftingConfig = Config;
        ArtRelease = Release;
        bPaused = Paused; Rate = Speed; bControl = Control; Rows = Rec; InventoryRevision = Stock; bAlive = Alive;
        if (bWornChanged) ShownMethod.Reset();
        if (bListChanged) Render(bNewArt, bOffersChanged);
        else if (bOffersChanged) RefreshOffer();
        if (bTimingChanged) UpdateDuration();
    }

    TSharedRef<SButton> Choice(SVerticalBox& Box, const FString& Label, bool bSelected, TFunction<void()> Action,
        const TCHAR* Icon = nullptr, TOptional<int32> Count = {})
    {
        const auto& Style = FMenuStyle::Get();
        const FText Name = FText::FromString(Label);
        const FText AccessibleName = Count ? FText::Format(FText::FromString(TEXT("{0}, {1}")), Name, FText::AsNumber(*Count)) : Name;
        const auto Content = SNew(SHorizontalBox);
        if (Icon)
            Content->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[
                SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(Icon, bSelected))]];
        Content->AddSlot().FillWidth(1).VAlign(VAlign_Center)[SNew(STextBlock).TextStyle(&Style.ControlLabel)
            .Text(Name).AutoWrapText(true)];
        if (Count)
            Content->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)[
                SNew(STextBlock).Font(Style.Body(9)).ColorAndOpacity(Style.Muted).Text(FText::AsNumber(*Count))];
        const auto Button = SNew(SMenuToggleButton)
            .ButtonStyle(bSelected ? &Style.SelectedTile : &Style.MenuRow)
            .ContentPadding(FMargin(8, 4)).HAlign(HAlign_Fill).VAlign(VAlign_Center)
            .AccessibleText(AccessibleName).OnClicked_Lambda([Action = MoveTemp(Action)] { Action(); return FReply::Handled(); })[Content];
        Button->SetAppearPressed(bSelected);
        Box.AddSlot().AutoHeight().Padding(0, 0, 0, 4)[SNew(SBox).MinDesiredHeight(32)[Button]];
        return Button;
    }

    void Render(bool bNewArt = false, bool bRefreshOffer = false)
    {
        if (!bVisible || !Session.IsValid()) return;
        const auto View = Session->GetView();
        if (!View) return;
        bRendered = true;
        const bool bCategoryFocused = Categories->HasFocusedDescendants();
        const bool bSourceFocused = Sources->HasFocusedDescendants();
        const bool bRecipeFocused = Recipes->HasFocusedDescendants();
        TSharedPtr<SWidget> ReplacementFocus;
        Categories->ClearChildren(); Sources->ClearChildren(); Recipes->ClearChildren();
        FObject Method;
        TArray<FEntry> Entries;
        TWireStringMap<int32> EntryRows;
        TArray<FString> OtherStations;
        const auto& Style = FMenuStyle::Get();
        const bool bArt = IsInstalledArtRelease(Object(View, TEXT("presentationRelease")));
        TMap<FString, int32> Counts;
        TArray<FObject> CategoryRows;
        const auto Config = Object(Object(View, TEXT("presentation")), TEXT("crafting"));
        for (const auto& Entry : Array(Config, TEXT("categories"))) CategoryRows.Add(Record(Entry));
        TSet<FString> CategoryIds;
        for (const auto& Row : CategoryRows) CategoryIds.Add(String(Row,TEXT("id")));
        int32 Count = 0;
        for (const auto& Entry : Array(View, TEXT("recipes")))
        {
            const auto Row = Record(Entry);
            const auto Cat = Object(Row, TEXT("category"));
            const FString CatId = String(Cat, TEXT("id"));
            if (!CatId.IsEmpty() && !CategoryIds.Contains(CatId))
            {
                CategoryRows.Add(Cat); CategoryIds.Add(CatId);
            }
            if (!ChosenRecipe.IsEmpty() && SameWireText(String(Row, TEXT("id")), ChosenRecipe)) Method = Row;
            if ((bHaveAll && !Supplies.Covers(Row)) || (!Source.IsEmpty() && String(Row, TEXT("origin")) != Source)) continue;
            if (!Query.IsEmpty() && !String(Row, TEXT("name")).Contains(Query)
                && !String(Row, TEXT("description")).Contains(Query)
                && !Array(Row, TEXT("outputs")).ContainsByPredicate([this](const auto& V)
                { return String(Record(V), TEXT("name")).Contains(Query); })) continue;
            ++Count; ++Counts.FindOrAdd(CatId);
            if (!Category.IsEmpty() && !SameWireText(Category, CatId)) continue;
            const FString Key = EntryKey(Row);
            const auto* Index = EntryRows.Find(Key);
            if (!Index)
            {
                Index = &EntryRows.Add(Key, Entries.AddDefaulted());
                Entries[*Index].Section = Section(StationKind(Row), OtherStations);
                Entries[*Index].Category = CategoryRows.IndexOfByPredicate([&CatId](const FObject& Known)
                    { return SameWireText(String(Known, TEXT("id")), CatId); });
            }
            Entries[*Index].Variants.Add(Row);
        }
        for (auto& Entry : Entries)
            Entry.Variants.StableSort([](const FObject& A, const FObject& B)
            { return NumberOr(Object(A, TEXT("variant")), TEXT("order"), 0) < NumberOr(Object(B, TEXT("variant")), TEXT("order"), 0); });
        Entries.StableSort([](const FEntry& A, const FEntry& B)
        { return A.Section != B.Section ? A.Section < B.Section : A.Category < B.Category; });
        if (!Method && !Entries.IsEmpty()) Method = Entries[0].Pick(Supplies, ChosenRecipe);
        const FString MethodKey = Method ? EntryKey(Method) : FString();
        // One heading says nothing the list doesn't already show.
        const bool bSections = !Entries.IsEmpty()
            && (Entries[0].Section != ByHand || Entries.Last().Section != ByHand);
        int32 Shown = INDEX_NONE;
        for (const auto& Entry : Entries)
        {
            const auto Row = Entry.Pick(Supplies, ChosenRecipe);
            const FString Id = String(Row, TEXT("id"));
            if (bSections && Entry.Section != Shown)
            {
                Shown = Entry.Section;
                const FString Heading = Shown == ByHand ? FString(TEXT("By hand"))
                    : Shown < ByHand ? TEXT("At this ") + StationName(Row, false) : TEXT("Needs ") + StationName(Row, true);
                Recipes->AddSlot().AutoHeight().Padding(4, 8, 0, 6)[SNew(STextBlock).Font(Style.Eyebrow(9.75f))
                    .ColorAndOpacity(Style.Gold).Text(FText::FromString(Heading).ToUpper())];
            }
            const bool bSelected = SameWireText(EntryKey(Row), MethodKey);
            const FString ShapeName = Entry.Variants.Num() > 1 ? String(Object(Row, TEXT("variant")), TEXT("shapeName")) : FString();
            const FText Title = FText::FromString(ShapeName.IsEmpty() ? RecipeTitle(Row) : ShapeName);
            const FString Missing = Supplies.Missing(Row);
            FString Detail = Missing;
            if (Missing.IsEmpty())
            {
                TArray<FString> Metals;
                if (Entry.Variants.Num() > 1)
                    for (const auto& Variant : Entry.Variants)
                        Metals.Add(String(Object(Variant, TEXT("variant")), TEXT("materialName")));
                Detail = Metals.IsEmpty() ? String(Row, TEXT("description")) : FString::Join(Metals, TEXT(" · "));
            }
            const auto Button = SNew(SMenuToggleButton)
                .ButtonStyle(bSelected ? &Style.SelectedTile : &Style.MenuRow)
                .AccessibleText(Missing.IsEmpty() ? Title : FText::FromString(Title.ToString() + TEXT(", missing ") + Missing))
                .ContentPadding(FMargin(8, 6))
                .HAlign(HAlign_Fill).VAlign(VAlign_Center)
                .OnClicked_Lambda([this, Id]{
                    if (!SameWireText(ChosenRecipe, Id)) { ChosenRecipe = Id; Render(); }
                    return FReply::Handled();
                })
                [SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)[
                        SNew(SBorder).BorderImage(&Style.Well).Padding(0)[
                            MakeItemArt(MainOutput(Row), bArt, 40, false, TEXT("ui-crafting"))]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                        SNew(SVerticalBox).Clipping(EWidgetClipping::ClipToBounds)
                        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Action(10.5f)).ColorAndOpacity(FSlateColor::UseForeground())
                            .OverflowPolicy(ETextOverflowPolicy::Ellipsis).Text(Title)]
                        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Body(9.75f))
                            .ColorAndOpacity(Missing.IsEmpty() ? Style.Muted : ShortColor)
                            .OverflowPolicy(ETextOverflowPolicy::Ellipsis).Text(FText::FromString(Detail))]]
                ];
            Button->SetAppearPressed(bSelected);
            Recipes->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[SNew(SBox).MinDesiredHeight(56)[Button]];
            if (bRecipeFocused && bSelected) ReplacementFocus = Button;
        }
        const FString AllLabel = String(Config, TEXT("allLabel"));
        const auto All = Choice(*Categories, AllLabel.IsEmpty() ? FString(TEXT("All recipes")) : AllLabel,
            Category.IsEmpty(), [this] { if (!Category.IsEmpty()) { Category.Reset(); Render(); } },
            TEXT("category-all-recipes"), Count);
        if (bCategoryFocused) ReplacementFocus = All;
        for (const auto& Row : CategoryRows)
        {
            const FString Id = String(Row,TEXT("id"));
            const bool bSelected = SameWireText(Id, Category);
            const FString AuthoredIcon = String(Row, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
            const FString Icon = AuthoredIcon.IsEmpty() ? TEXT("category-") + Id : AuthoredIcon;
            const TCHAR* Glyph = Style.Icon(*Icon)->DrawAs == ESlateBrushDrawType::NoDrawType ? TEXT("ui-crafting") : *Icon;
            const auto Button = Choice(*Categories, String(Row, TEXT("label")), bSelected,
                [this, Id] { if (!SameWireText(Id, Category)) { Category = Id; Render(); } }, Glyph, Counts.FindRef(Id));
            if (bCategoryFocused && bSelected) ReplacementFocus = Button;
        }
        const TPair<FString,FString> Origins[] = {{TEXT(""),TEXT("All methods")}, {TEXT("authored"),TEXT("Authored methods")},
            {TEXT("player"),TEXT("Players")},{TEXT("npc"),TEXT("NPCs")}};
        for (const auto& Origin : Origins)
        {
            const bool bSelected = Source == Origin.Key;
            const auto Button = Choice(*Sources, Origin.Value, bSelected,
                [this, Id=Origin.Key]{ if (Source != Id) { Source = Id; Render(); } });
            if (bSourceFocused && bSelected) ReplacementFocus = Button;
        }
        if (Entries.IsEmpty())
            Recipes->AddSlot().AutoHeight()[Line(Array(View,TEXT("recipes")).IsEmpty() ?
                TEXT("No methods learned yet.") : TEXT("No recipes match."))];
        const FString MethodId = String(Method, TEXT("id"));
        const bool bRecipeChanged = !SameWireText(ActiveRecipe, MethodId);
        if (bRecipeChanged) ResetOffer();
        bRefreshOffer |= bRecipeChanged;
        ActiveRecipe = MethodId;
        if (bNewArt || ShownMethod != Method)
        {
            if (Details->HasFocusedDescendants()) ReplacementFocus = Search;
            ShownMethod = Method;
            if (bRecipeChanged) Quantity = 1;
            FindPiece(View);
            MoreOptions.Reset();
            OfferFeedback.Reset();
            Duration.Reset();
            Details->ClearChildren();
            if (Method) RenderDetails(Method, bArt);
            DisplayOptions();
        }
        if (bRefreshOffer) RefreshOffer();
        if (ReplacementFocus) FSlateApplication::Get().SetKeyboardFocus(ReplacementFocus);
        else if (bRecipeFocused || bSourceFocused) FocusSearch();
    }

    void RenderDetails(const FObject& Method, bool bArt)
    {
        const auto& Style = FMenuStyle::Get();
        const auto Output = MainOutput(Method);
        Details->AddSlot().AutoHeight().Padding(0,0,0,7)[SNew(SBorder)
            .BorderImage(&FMenuStyle::Get().Hud).Padding(8).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [MakeItemArt(Output, bArt, 132, true, TEXT("ui-crafting"))]];
        Details->AddSlot().AutoHeight().Padding(0, 4, 0, 8)[
            SNew(STextBlock).Font(Style.Title(18)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                .Text(FText::FromString(RecipeTitle(Method)))];
        AddMetals(Method);
        Details->AddSlot().AutoHeight()[Line(String(Method,TEXT("description")))];
        const bool bWearable = !Array(Output, TEXT("equipmentPorts")).IsEmpty();
        if (bWearable) AddFacts(Method, *Details, WornLike(Method));
        AddStation(Method);
        const FString Provenance=String(Method,TEXT("provenance"));
        Duration = Line({});
        Duration->SetFont(Style.Body(9));
        Details->AddSlot().AutoHeight().HAlign(HAlign_Left).Padding(0, 16, 0, 10)[
            SNew(SBorder).BorderImage(&Style.Hud).Padding(FMargin(8, 4))[Duration.ToSharedRef()]];
        UpdateDuration();
        const auto AddStock = [&](const FObject& Row, double Need, bool bTool, TAttribute<EVisibility> Shown = EVisibility::Visible)
        {
            const auto Have = [this, Row, bTool] { return bTool ? Supplies.Tool(Row) : Supplies.Material(Row); };
            Details->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[
                SNew(SBox).MinDesiredHeight(44).Visibility(Shown)[SNew(SBorder).BorderImage(&Style.Hud).Padding(4)[
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[
                        MakeItemArt(bTool ? Pictured(Session->GetView(), Row) : Row, bArt, 34)]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Line(String(Row, TEXT("name")))]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0)[
                        SNew(STextBlock).Font(Style.Action(10.5f))
                        .ColorAndOpacity_Lambda([Have, Need, Ink = Style.Ink] { return FSlateColor(Have() < Need ? ShortColor : Ink); })
                        .Text_Lambda([Have, Need] { return FText::FromString(Amount(Have()) + TEXT(" / ") + Amount(Need)); })]]]];
        };
        Details->AddSlot().AutoHeight().Padding(0, 6, 0, 6)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Font(Style.Eyebrow(9.75f)).ColorAndOpacity(Style.Gold)
                .Text(FText::FromString(TEXT("INGREDIENTS")))]
            + SHorizontalBox::Slot().AutoWidth()[SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted)
                .Text(FText::FromString(TEXT("Have / need")))]];
        for (const auto& Entry : Array(Method, TEXT("ingredients")))
        {
            const auto Item = Record(Entry);
            AddStock(Item, NumberOr(Item,TEXT("quantity"),0), false);
        }
        for (const auto& Entry : Array(Method,TEXT("retainedTools")))
        {
            const auto Tool = Record(Entry);
            const auto Choices = Array(Tool, TEXT("choices"));
            const double Need = NumberOr(Tool, TEXT("quantity"), 1);
            // One of these is enough, so a player who has one sees only what they have.
            const auto HasOne = [this, Choices, Need]
            {
                return Choices.ContainsByPredicate([&](const auto& Item) { return Supplies.Tool(Record(Item)) >= Need; });
            };
            FString Role = String(Tool, TEXT("role"));
            if (Role.IsEmpty()) Role = TEXT("tool");
            Details->AddSlot().AutoHeight().Padding(0, 6, 0, 6)[SNew(STextBlock).Font(Style.Eyebrow(9.75f)).ColorAndOpacity(Style.Gold)
                .AutoWrapText(true).Text_Lambda([Role = Role.Replace(TEXT("-"), TEXT(" ")).ToUpper(), HasOne, bChoice = Choices.Num() > 1]
                    { return FText::FromString(Role + (bChoice && !HasOne() ? TEXT(", ANY ONE OF THESE") : TEXT(", NOT USED UP"))); })];
            for (const auto& Item : Choices)
                AddStock(Record(Item), Need, true, TAttribute<EVisibility>::CreateLambda([this, Row = Record(Item), Need, HasOne]
                    { return Supplies.Tool(Row) >= Need || !HasOne() ? EVisibility::Visible : EVisibility::Collapsed; }));
        }
        AddQuantity();
        Details->AddSlot().AutoHeight().Padding(0, 8, 0, 8)[
            SNew(SBox).MinDesiredHeight(40)[SNew(SMenuToggleButton).ButtonStyle(&Style.Primary)
                .ContentPadding(FMargin(12, 4)).HAlign(HAlign_Center).VAlign(VAlign_Center)
                .AccessibleText(FText::FromString(TEXT("Craft")))
                .IsEnabled_Lambda([this] { return CanStartBatch(); })
                .OnClicked_Lambda([this]
                {
                    const auto Command = Object(Object(Offer, TEXT("intent")), TEXT("command"));
                    if (Command && CanStartBatch() && SameWireText(String(Command, TEXT("recipeId")), ActiveRecipe))
                        StartBatch(Command);
                    return FReply::Handled();
                })[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)[
                        SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(TEXT("ui-crafting")))
                            .ColorAndOpacity(FSlateColor::UseForeground())]]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                        SNew(STextBlock).TextStyle(&Style.ControlLabel).Text_Lambda([this] {
                            return FText::FromString(Quantity > 1 ? TEXT("Craft ") + Amount(Quantity) : FString(TEXT("Craft"))); })]]]];
        Details->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Visibility_Lambda([this] { return Batch && Batch->Total > 1 ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
            .Text_Lambda([this] { return Batch ? FText::FromString(FString::Printf(TEXT("Making %d of %d: %s"),
                Batch->Total - Batch->Left + 1, Batch->Total, *Batch->Name)) : FText::GetEmpty(); })];
        Details->AddSlot().AutoHeight()[SAssignNew(OfferFeedback, SMenuReadRegion)
            .WaitingSince_Lambda([this] { return OfferStarted; })[
                SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                    .AutoWrapText(true).Text_Lambda([this]{ return FText::FromString(OfferMessage); })]];
        auto MethodDetails = SNew(SVerticalBox);
        MethodDetails->AddSlot().AutoHeight()[Line(String(Method, TEXT("name")), true)];
        for (const auto& Entry : Array(Method, TEXT("outputs")))
        {
            const auto Made = Record(Entry);
            MethodDetails->AddSlot().AutoHeight()[Line(Amount(NumberOr(Made, TEXT("quantity"), 1))
                + TEXT(" × ") + String(Made, TEXT("name")))];
        }
        if (!Provenance.IsEmpty()) MethodDetails->AddSlot().AutoHeight()[Line(Provenance)];
        if (!bWearable) AddFacts(Method, *MethodDetails, nullptr);
        for (const auto& Entry : Array(Method,TEXT("limitations")))
            if (Entry && Entry->Type == EJson::String) MethodDetails->AddSlot().AutoHeight()[Line(Entry->AsString())];
        Details->AddSlot().AutoHeight().Padding(0,5)[SNew(SMenuDisclosure).InitiallyCollapsed(true)
            .HeaderContent()[Line(TEXT("Method details and options"))]
            .BodyContent()[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[MethodDetails]
                + SVerticalBox::Slot().AutoHeight()[SAssignNew(MoreOptions,SBox)]]];
    }

    // Pieces in reach come first, then work by hand, then what needs another piece.
    static constexpr int32 ByHand = 1000;
    int32 Section(const FString& Kind, TArray<FString>& Others) const
    {
        if (Kind.IsEmpty()) return ByHand;
        const int32 Here = Supplies.Station(Kind);
        if (Here != INDEX_NONE) return Here;
        int32 Index = Others.IndexOfByPredicate([&Kind](const FString& Known) { return SameWireText(Known, Kind); });
        if (Index == INDEX_NONE) Index = Others.Add(Kind);
        return ByHand + 1 + Index;
    }

    void AddMetals(const FObject& Method)
    {
        const FString Key = EntryKey(Method);
        TArray<FObject, TInlineAllocator<6>> Metals;
        for (const auto& Entry : Array(Session->GetView(), TEXT("recipes")))
            if (const auto Row = Record(Entry); Row && Object(Row, TEXT("variant")) && SameWireText(EntryKey(Row), Key)) Metals.Add(Row);
        if (Metals.Num() < 2) return;
        Metals.StableSort([](const FObject& A, const FObject& B)
        { return NumberOr(Object(A, TEXT("variant")), TEXT("order"), 0) < NumberOr(Object(B, TEXT("variant")), TEXT("order"), 0); });
        const auto& Style = FMenuStyle::Get();
        const auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));
        for (const auto& Row : Metals)
        {
            const bool bSelected = Row == Method;
            const FText Name = FText::FromString(String(Object(Row, TEXT("variant")), TEXT("materialName")));
            const auto Button = SNew(SMenuToggleButton).ButtonStyle(bSelected ? &Style.SelectedTile : &Style.MenuRow)
                .ContentPadding(FMargin(10, 4)).AccessibleText(Name)
                .OnClicked_Lambda([this, Id = String(Row, TEXT("id"))] {
                    if (!SameWireText(ChosenRecipe, Id)) { ChosenRecipe = Id; Render(); }
                    return FReply::Handled();
                })[SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(Name)];
            Button->SetAppearPressed(bSelected);
            Buttons->AddSlot()[Button];
        }
        Details->AddSlot().AutoHeight().Padding(0, 0, 0, 10)[Buttons];
    }

    // The method that made what the player has on in the same place now.
    FObject WornLike(const FObject& Method) const
    {
        const auto Made = MainOutput(Method);
        for (const auto& Entry : Array(Session->GetView(), TEXT("recipes")))
        {
            const auto Row = Record(Entry);
            const auto Other = MainOutput(Row);
            if (!Other || Row == Method || NumberOr(Supplies.Worn, *String(Other, TEXT("definitionId")), 0) < 1) continue;
            if (Array(Other, TEXT("equipmentPorts")).ContainsByPredicate([&Made](const auto& Port)
            {
                return Array(Made, TEXT("equipmentPorts")).ContainsByPredicate([&Port](const auto& Wanted)
                { return Port && Wanted && SameWireText(Port->AsString(), Wanted->AsString()); });
            })) return Row;
        }
        return nullptr;
    }

    void AddFacts(const FObject& Method, SVerticalBox& Box, const FObject& Now)
    {
        const auto& Style = FMenuStyle::Get();
        const auto Words = [](const FObject& Fact)
        {
            const FString Value = String(Fact, TEXT("value")), Unit = String(Fact, TEXT("unit"));
            return Value.IsEmpty() || Unit.IsEmpty() ? Value : Value + (Unit == TEXT("%") ? TEXT("") : TEXT(" ")) + Unit;
        };
        if (Now) Box.AddSlot().AutoHeight().Padding(0, 8, 0, 4)[SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted)
            .AutoWrapText(true).Text(FText::FromString(TEXT("Compared with your ") + String(MainOutput(Now), TEXT("name")).ToLower()))];
        for (const auto& Entry : Array(Method, TEXT("facts")))
        {
            const auto Fact = Record(Entry);
            const FString Label = String(Fact, TEXT("label")), Value = Words(Fact);
            if (Value.IsEmpty()) continue;
            FString Before;
            for (const auto& Known : Array(Now, TEXT("facts")))
                if (SameWireText(String(Record(Known), TEXT("label")), Label)) Before = Words(Record(Known));
            const auto Row = SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Line(Label)]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)[
                    SNew(STextBlock).Font(Style.Action(10.5f)).ColorAndOpacity(Style.Ink).Text(FText::FromString(Value))];
            if (Now) Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)[
                SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted)
                .Text(FText::FromString(Before.IsEmpty() ? FString(TEXT("now none")) : TEXT("now ") + Before))];
            Box.AddSlot().AutoHeight().Padding(0, 0, 0, 2)[Row];
        }
    }

    void AddStation(const FObject& Method)
    {
        const FString Kind = StationKind(Method);
        if (Kind.IsEmpty()) return;
        const auto& Style = FMenuStyle::Get();
        const FString Name = StationName(Method, true);
        Details->AddSlot().AutoHeight().Padding(0, 10, 0, 0)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(STextBlock).Font(Style.Body(10.5f)).AutoWrapText(true)
                .ColorAndOpacity_Lambda([this, Kind, Ink = Style.Ink]
                { return FSlateColor(Supplies.Station(Kind) == INDEX_NONE ? ShortColor : Ink); })
                .Text_Lambda([this, Kind, Name] { return FText::FromString(Supplies.Station(Kind) != INDEX_NONE
                    ? TEXT("You’re at ") + Name + TEXT(".")
                    : Piece ? TEXT("You need to stand at ") + Name + TEXT(".")
                    : TEXT("You need ") + Name + TEXT(". You can build one from the Build menu.")); })]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)[
                SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(FMargin(8, 4))
                .Visibility_Lambda([this, Kind] { return Piece && Supplies.Station(Kind) == INDEX_NONE
                    ? EVisibility::Visible : EVisibility::Collapsed; })
                .IsEnabled_Lambda([this] { return bControl && bAlive && !bPaused; })
                .OnClicked_Lambda([this, Kind]
                {
                    FVector At;
                    const FString Surface = String(Piece, TEXT("supportSurfaceId"));
                    if (Piece && !Surface.IsEmpty() && Point(Object(Piece, TEXT("position")), At))
                    {
                        auto Spot = EncodePoint(At);
                        Spot->SetStringField(TEXT("surfaceId"), Surface);
                        auto Destination = MakeShared<FJsonObject>();
                        Destination->SetObjectField(TEXT("position"), Spot);
                        WalkToPiece(Kind, Destination);
                    }
                    return FReply::Handled();
                })[SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(FText::FromString(TEXT("Walk there")))]]];
    }

    // The nearest visible piece that would serve the shown method.
    void FindPiece(const FObject& View)
    {
        Piece.Reset();
        const FString Kind = StationKind(ShownMethod);
        if (Kind.IsEmpty() || Supplies.Station(Kind) != INDEX_NONE) return;
        const FString Appearance = String(Object(ShownMethod, TEXT("station")), TEXT("appearance"));
        FVector From, At;
        if (Appearance.IsEmpty() || !Point(Object(Object(View, TEXT("player")), TEXT("position")), From)) return;
        double Nearest = TNumericLimits<double>::Max();
        for (const auto& Entry : Array(View, TEXT("entities")))
        {
            const auto Entity = Record(Entry);
            if (!SameWireText(String(Entity, TEXT("appearance")), Appearance) || !Point(Object(Entity, TEXT("position")), At)) continue;
            if (const double Distance = FVector::DistSquared(From, At); Distance < Nearest) { Nearest = Distance; Piece = Entity; }
        }
    }

    void AddQuantity()
    {
        const auto& Style = FMenuStyle::Get();
        const auto Step = [this, &Style](const TCHAR* Sign, const TCHAR* Name, int32 By)
        {
            return SNew(SBox).MinDesiredWidth(32).MinDesiredHeight(32)[SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet)
                .HAlign(HAlign_Center).VAlign(VAlign_Center).AccessibleText(FText::FromString(Name))
                .IsEnabled_Lambda([this, By] { return Quantity + By >= 1 && Quantity + By <= Supplies.Batches(ShownMethod); })
                .OnClicked_Lambda([this, By]
                {
                    Quantity = FMath::Clamp(Quantity + By, 1, FMath::Max(1, Supplies.Batches(ShownMethod)));
                    UpdateDuration();
                    return FReply::Handled();
                })[SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(FText::FromString(Sign))]];
        };
        Details->AddSlot().AutoHeight().Padding(0, 12, 0, 0)[SNew(SHorizontalBox)
            .Visibility_Lambda([this] { return Supplies.Batches(ShownMethod) > 1 ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })
            + SHorizontalBox::Slot().AutoWidth()[Step(TEXT("−"), TEXT("Make fewer"), -1)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(12, 0)[SNew(STextBlock).Font(Style.Action(12))
                .ColorAndOpacity(Style.Ink).Text_Lambda([this] { return FText::AsNumber(Quantity); })]
            + SHorizontalBox::Slot().AutoWidth()[Step(TEXT("+"), TEXT("Make more"), 1)]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(12, 0, 0, 0)[SNew(STextBlock).Font(Style.Body(9.75f))
                .ColorAndOpacity(Style.Muted).Text_Lambda([this] { return FText::Format(
                    FText::FromString(TEXT("You have enough for {0}")), FText::AsNumber(Supplies.Batches(ShownMethod))); })]];
    }

    // Making several asks for one at a time, and for the next once the last is finished.
    struct FBatch
    {
        FObject Command;
        // Set until the game answers.
        FObject Asked;
        FOwnWork Work;
        int32 Left = 1, Total = 1;
        FString Name;
    };

    // The second click of a double click would start again with a quantity of one. The game may
    // answer the first click before it.
    bool CanStartBatch() const
    {
        return Offer && Bool(Offer, TEXT("enabled")) && bControl && CanSubmit() && !(Batch && Batch->Asked)
            && FPlatformTime::Seconds() - BatchStarted > .5;
    }

    void StartBatch(const FObject& Command)
    {
        const int32 Count = FMath::Clamp(Quantity, 1, FMath::Max(1, Supplies.Batches(ShownMethod)));
        const auto& Outputs = Array(ShownMethod, TEXT("outputs"));
        Batch.Emplace(FBatch{MakeShared<FJsonObject>(*Command), {}, FOwnWork(Session->GetView(), CraftedEvent), Count, Count,
            String(Outputs.IsEmpty() ? ShownMethod : Record(Outputs[0]), TEXT("name"))});
        AskForNext();
        BatchStarted = FPlatformTime::Seconds();
        Quantity = 1;
        UpdateDuration();
    }

    void AskForNext()
    {
        const auto Command = MakeShared<FJsonObject>(*Batch->Command);
        Batch->Asked = Command;
        if (!Submit(Command)) Batch.Reset();
    }

    void ContinueBatch()
    {
        if (!Batch || Batch->Asked) return;
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        switch (Batch->Work.Read(View))
        {
        case FOwnWork::EState::Working: return;
        case FOwnWork::EState::Blocked:
        case FOwnWork::EState::Ended: return Batch.Reset();
        case FOwnWork::EState::Finished:
            if (!CanSubmit()) return;
            if (--Batch->Left <= 0 || !FOwnWork::IsFree(View)) return Batch.Reset();
            Batch->Work = FOwnWork(View, CraftedEvent);
            AskForNext();
        }
    }

    void UpdateDuration()
    {
        if (!Duration) return;
        const double Seconds = NumberOr(ShownMethod, TEXT("workSeconds"), 0) * Quantity;
        Duration->SetText(FText::FromString(Rate > 0
            ? FString::Printf(TEXT("About %s real seconds%s"), *Amount(Seconds / Rate), bPaused ? TEXT(" while running") : TEXT(""))
            : Amount(Seconds) + TEXT(" game seconds")));
    }

    void RefreshOffer()
    {
        const bool bKeepRows = bControl && bAlive;
        const bool bClearingRows = !bKeepRows && !OfferRows.IsEmpty();
        const bool bRestoreFocus = bClearingRows && MoreOptions && MoreOptions->HasFocusedDescendants();
        // A same-recipe refresh can retain the rows. Its new request generation
        // disables their commands until the server admits fresh offers.
        ResetOffer(bKeepRows);
        if (bClearingRows) DisplayOptions();
        if (bRestoreFocus) FocusSearch();
        if (!ActiveRecipe.IsEmpty() && bControl && bAlive) ReadOffer();
    }

    void ResetOffer(bool bKeepRows = false)
    {
        ++Request;
        OfferStarted = 0;
        Offer.Reset();
        OfferMessage.Reset();
        if (OfferFeedback) OfferFeedback->ShowImmediately();
        if (!bKeepRows) OfferRows.Reset();
    }

    void DisplayOptions()
    {
        if (!MoreOptions) return;
        if (OfferRows.IsEmpty()) { MoreOptions->SetContent(SNullWidget::NullWidget); return; }
        const uint64 Generation=OptionsGeneration;
        const auto Current=[this,Generation]{return Generation==Request && bVisible && bControl && CanSubmit();};
        MoreOptions->SetContent(MakeOpenLegendActionList(OfferRows,Current,[this,Current](FObject Row)
        {
            const auto Command=Object(Object(Row,TEXT("intent")),TEXT("command"));
            if (Current() && Command && Bool(Row,TEXT("enabled"))) Submit(MakeShared<FJsonObject>(*Command));
        }));
    }

    void ReadOffer()
    {
        const uint64 Id = Request;
        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("recipeId"), ActiveRecipe);
        OfferStarted = FPlatformTime::Seconds();
        const auto Weak = SharedThis(this).ToWeakPtr();
        if (!Session->Read(EOpenLegendRead::Actions, Body, [Weak, Id](int32 Status, FObject Result)
        {
            const auto Self = Weak.Pin();
            if (!Self || !Self->bVisible || Self->Request != Id) return;
            const double Started = Self->OfferStarted;
            Self->OfferStarted = 0;
            Self->OfferMessage = String(Result,TEXT("message"));
            if (Status == 401 || Status == 403)
            {
                Self->OfferRows.Reset();
                Self->DisplayOptions();
            }
            if (Status == 200 && Bool(Result,TEXT("ok")))
            {
                const bool bFirstOptions = Self->OfferRows.IsEmpty();
                Self->OfferRows.Reset();
                Self->OptionsGeneration = Id;
                for (const auto& Entry : Array(Object(Result,TEXT("catalogue")),TEXT("actions")))
                {
                    const auto Row = Record(Entry);
                    const auto Intent = Object(Row,TEXT("intent"));
                    const auto Command = Object(Intent,TEXT("command"));
                    if (String(Intent,TEXT("kind"))==TEXT("unavailable")) Self->OfferRows.Add(Row);
                    if (!Command || !SameWireText(String(Command,TEXT("recipeId")),Self->ActiveRecipe)) continue;
                    Self->OfferRows.Add(Row);
                    if (String(Command,TEXT("type")) == TEXT("craft"))
                    {
                        Self->Offer = Row;
                        Self->OfferMessage = String(Row,TEXT("reason"));
                    }
                }
                const bool bRestoreFocus = Self->MoreOptions && Self->MoreOptions->HasFocusedDescendants();
                Self->DisplayOptions();
                if (bRestoreFocus) Self->FocusSearch();
                if (Self->OfferFeedback && bFirstOptions) Self->OfferFeedback->Reveal(Started);
            }
            if (!Self->Offer && Self->OfferMessage.IsEmpty()) Self->OfferMessage = TEXT("Could not read this recipe’s current action.");
        }, [Weak, Id] {
            const auto Self = Weak.Pin();
            return Self && Self->bVisible && Self->Request == Id;
        }))
        {
            OfferStarted = 0;
            OfferMessage = TEXT("Could not read this recipe’s current action.");
        }
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    TFunction<bool()> CanSubmit;
    TFunction<bool(TSharedPtr<FJsonObject>)> Submit;
    TFunction<void(const FString&, const FObject&)> WalkToPiece;
    TSharedPtr<SRecipeSearch> Search;
    TSharedPtr<SCheckBox> Owned;
    TSharedPtr<STextBlock> Duration;
    TSharedPtr<SVerticalBox> Categories, Sources, Recipes, Details;
    TWeakPtr<FJsonValue> Rows, StationsRead;
    FSupplies Supplies;
    TOptional<FBatch> Batch;
    double BatchStarted = 0.;
    int32 Quantity = 1;
    TWeakPtr<const FJsonObject> CraftingConfig, ArtRelease;
    FString CurrentScope, CurrentTimeline, CurrentEpoch, ChosenRecipe, Query, Category, Source, ActiveRecipe, OfferMessage;
    FObject ShownMethod, Offer, Piece;
    TSharedPtr<SBox> MoreOptions;
    TSharedPtr<SMenuReadRegion> OfferFeedback;
    TArray<FObject> OfferRows;
    bool bVisible=false, bRendered=false, bHaveAll=false, bPaused=false, bControl=false, bAlive=false;
    double Rate=0, InventoryRevision=-1, OfferStarted=0;
    uint64 Request=0, OptionsGeneration=0;
};
}

TSharedRef<SWidget> MakeOpenLegendCrafting(UOpenLegendSession& Session, TFunction<bool()> CanSubmit,
    TFunction<bool(TSharedPtr<FJsonObject>)> Submit, TFunction<void(const FString&, const OpenLegend::FObject&)> WalkToPiece,
    FSimpleDelegate Close)
{
    return SNew(SCrafting).Session(&Session).CanSubmit(MoveTemp(CanSubmit)).Submit(MoveTemp(Submit))
        .WalkToPiece(MoveTemp(WalkToPiece)).Close(MoveTemp(Close));
}

void SetOpenLegendCraftingOpen(SWidget& Widget, bool bOpen)
{
    static_cast<SCrafting&>(Widget).Open(bOpen);
}

void ReportOpenLegendCraftingOrder(SWidget& Widget, const FObject& Command)
{
    static_cast<SCrafting&>(Widget).Ordered(Command);
}

void ReportOpenLegendCraftingAnswer(SWidget& Widget, const FObject& Command, bool bAccepted)
{
    static_cast<SCrafting&>(Widget).Answered(Command, bAccepted);
}

void FocusOpenLegendCraftingSearch(SWidget& Widget)
{
    static_cast<SCrafting&>(Widget).FocusSearch();
}
