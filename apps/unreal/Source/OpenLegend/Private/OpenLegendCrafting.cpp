#include "OpenLegendCrafting.h"

#include "Net/OpenLegendSession.h"
#include "OpenLegendArt.h"
#include "OpenLegendActions.h"
#include "OpenLegendGlass.h"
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
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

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

bool HasSupplies(const FObject& Recipe)
{
    for (const auto& Entry : Array(Recipe, TEXT("ingredients")))
    {
        const auto Row = Record(Entry);
        if (NumberOr(Row, TEXT("available"), -1) < NumberOr(Row, TEXT("quantity"), 0)) return false;
    }
    for (const auto& Entry : Array(Recipe, TEXT("retainedTools")))
    {
        const auto Row = Record(Entry);
        const double Needed = NumberOr(Row, TEXT("quantity"), 0);
        if (!Array(Row, TEXT("choices")).ContainsByPredicate([Needed](const auto& Choice)
        { return NumberOr(Record(Choice), TEXT("available"), -1) >= Needed; })) return false;
    }
    return true;
}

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

class SCrafting final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SCrafting) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(TFunction<bool()>, CanSubmit)
        SLATE_ARGUMENT(TFunction<void(TSharedPtr<FJsonObject>)>, Submit)
        SLATE_EVENT(FSimpleDelegate, Close)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        CanSubmit = Args._CanSubmit;
        Submit = Args._Submit;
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

    void FocusSearch() { FSlateApplication::Get().SetKeyboardFocus(Search); }

private:
    void Changed() { UpdateView(false); }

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
        const bool Alive = Bool(Body, TEXT("alive"));
        const auto Presentation = Object(View, TEXT("presentation"));
        const auto Config = Object(Presentation, TEXT("crafting"));
        const auto Release = Object(View, TEXT("presentationRelease"));
        const bool bNewRecipes = Rows.Pin() != Rec;
        const bool bNewArt = ArtRelease.Pin() != Release;
        const bool bListChanged = bScopeChanged || !bRendered || bNewRecipes || bNewArt || CraftingConfig.Pin() != Config;
        const bool bOffersChanged = bOpening || bScopeChanged || bNewRecipes || bPaused != Paused
            || bControl != Control || Stock != InventoryRevision || bAlive != Alive;
        const bool bTimingChanged = Rate != Speed || bPaused != Paused;
        if (!bListChanged && !bOffersChanged && !bTimingChanged) return;
        CraftingConfig = Config;
        ArtRelease = Release;
        bPaused = Paused; Rate = Speed; bControl = Control; Rows = Rec; InventoryRevision = Stock; bAlive = Alive;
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
        TArray<FObject, TInlineAllocator<32>> VisibleMethods;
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
            if ((bHaveAll && !HasSupplies(Row)) || (!Source.IsEmpty() && String(Row, TEXT("origin")) != Source)) continue;
            if (!Query.IsEmpty() && !String(Row, TEXT("name")).Contains(Query)
                && !String(Row, TEXT("description")).Contains(Query)
                && !Array(Row, TEXT("outputs")).ContainsByPredicate([this](const auto& V)
                { return String(Record(V), TEXT("name")).Contains(Query); })) continue;
            ++Count; ++Counts.FindOrAdd(CatId);
            if (!Category.IsEmpty() && !SameWireText(Category, CatId)) continue;
            VisibleMethods.Add(Row);
        }
        if (!Method && !VisibleMethods.IsEmpty()) Method = VisibleMethods[0];
        for (const auto& Row : VisibleMethods)
        {
            const FString Id = String(Row, TEXT("id"));
            const auto& Outputs=Array(Row,TEXT("outputs"));
            const auto Output=Outputs.IsEmpty() ? nullptr : Record(Outputs[0]);
            const FText Title = FText::FromString(RecipeTitle(Row));
            const auto Button = SNew(SMenuToggleButton)
                .ButtonStyle(Row == Method ? &Style.SelectedTile : &Style.MenuRow).AccessibleText(Title)
                .ContentPadding(FMargin(8, 6))
                .HAlign(HAlign_Fill).VAlign(VAlign_Center)
                .OnClicked_Lambda([this, Id]{
                    if (!SameWireText(ChosenRecipe, Id)) { ChosenRecipe = Id; Render(); }
                    return FReply::Handled();
                })
                [SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)[
                        SNew(SBorder).BorderImage(&Style.Well).Padding(0)[
                            MakeItemArt(Output, bArt, 40, false, TEXT("ui-crafting"))]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                        SNew(SVerticalBox).Clipping(EWidgetClipping::ClipToBounds)
                        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Action(10.5f)).ColorAndOpacity(FSlateColor::UseForeground())
                            .OverflowPolicy(ETextOverflowPolicy::Ellipsis).Text(Title)]
                        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted)
                            .OverflowPolicy(ETextOverflowPolicy::Ellipsis).Text(FText::FromString(String(Row, TEXT("description"))))]]
                ];
            Button->SetAppearPressed(Row == Method);
            Recipes->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[SNew(SBox).MinDesiredHeight(56)[Button]];
            if (bRecipeFocused && Row == Method) ReplacementFocus = Button;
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
        if (VisibleMethods.IsEmpty())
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
        const auto& Outputs=Array(Method,TEXT("outputs"));
        const auto MainOutput=Outputs.IsEmpty() ? nullptr : Record(Outputs[0]);
        Details->AddSlot().AutoHeight().Padding(0,0,0,7)[SNew(SBorder)
            .BorderImage(&FMenuStyle::Get().Hud).Padding(8).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [MakeItemArt(MainOutput, bArt, 132, true, TEXT("ui-crafting"))]];
        Details->AddSlot().AutoHeight().Padding(0, 4, 0, 8)[
            SNew(STextBlock).Font(Style.Title(18)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                .Text(FText::FromString(RecipeTitle(Method)))];
        Details->AddSlot().AutoHeight()[Line(String(Method,TEXT("description")))];
        const FString Provenance=String(Method,TEXT("provenance"));
        Duration = Line({});
        Duration->SetFont(Style.Body(9));
        Details->AddSlot().AutoHeight().HAlign(HAlign_Left).Padding(0, 16, 0, 10)[
            SNew(SBorder).BorderImage(&Style.Hud).Padding(FMargin(8, 4))[Duration.ToSharedRef()]];
        UpdateDuration();
        const auto AddStock = [&](const FObject& Row, double Need)
        {
            const double Have = NumberOr(Row,TEXT("available"),0);
            Details->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[
                SNew(SBox).MinDesiredHeight(44)[SNew(SBorder).BorderImage(&Style.Hud).Padding(4)[
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[MakeItemArt(Row, bArt, 34)]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Line(String(Row, TEXT("name")))]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0)[
                        SNew(STextBlock).Font(Style.Action(10.5f))
                        .ColorAndOpacity(Have < Need ? FLinearColor(1.f, .45f, .36f) : Style.Ink)
                        .Text(FText::FromString(Amount(Have) + TEXT(" / ") + Amount(Need)))]]]];
        };
        Details->AddSlot().AutoHeight().Padding(0, 6, 0, 6)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Font(Style.Eyebrow(9.75f)).ColorAndOpacity(Style.Gold)
                .Text(FText::FromString(TEXT("INGREDIENTS")))]
            + SHorizontalBox::Slot().AutoWidth()[SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted)
                .Text(FText::FromString(TEXT("Have / need")))]];
        for (const auto& Entry : Array(Method, TEXT("ingredients")))
        {
            const auto Item = Record(Entry);
            AddStock(Item, NumberOr(Item,TEXT("quantity"),0));
        }
        if (!Array(Method,TEXT("retainedTools")).IsEmpty()) Details->AddSlot().AutoHeight()[Line(TEXT("Kept tools"),true)];
        for (const auto& Entry : Array(Method,TEXT("retainedTools")))
        {
            const auto Tool = Record(Entry);
            const FString Role = String(Tool,TEXT("role"));
            if (!Role.IsEmpty()) Details->AddSlot().AutoHeight()[Line(Role)];
            for (const auto& Item : Array(Tool,TEXT("choices"))) AddStock(Record(Item),NumberOr(Tool,TEXT("quantity"),1));
        }
        Details->AddSlot().AutoHeight().Padding(0, 12, 0, 8)[
            SNew(SBox).MinDesiredHeight(40)[SNew(SMenuToggleButton).ButtonStyle(&Style.Primary)
                .ContentPadding(FMargin(12, 4)).HAlign(HAlign_Center).VAlign(VAlign_Center)
                .AccessibleText(FText::FromString(TEXT("Craft")))
                .IsEnabled_Lambda([this] { return Offer && Bool(Offer, TEXT("enabled")) && bControl && CanSubmit(); })
                .OnClicked_Lambda([this]
                {
                    const auto Command = Object(Object(Offer, TEXT("intent")), TEXT("command"));
                    if (Command && Bool(Offer, TEXT("enabled")) && SameWireText(String(Command, TEXT("recipeId")), ActiveRecipe)
                        && bControl && CanSubmit()) Submit(MakeShared<FJsonObject>(*Command));
                    return FReply::Handled();
                })[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)[
                        SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(TEXT("ui-crafting")))
                            .ColorAndOpacity(FSlateColor::UseForeground())]]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                        SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(FText::FromString(TEXT("Craft")))]]]];
        Details->AddSlot().AutoHeight()[SAssignNew(OfferFeedback, SMenuReadRegion)
            .WaitingSince_Lambda([this] { return OfferStarted; })[
                SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                    .AutoWrapText(true).Text_Lambda([this]{ return FText::FromString(OfferMessage); })]];
        auto MethodDetails = SNew(SVerticalBox);
        MethodDetails->AddSlot().AutoHeight()[Line(String(Method, TEXT("name")), true)];
        for (const auto& Entry : Outputs)
        {
            const auto Output = Record(Entry);
            MethodDetails->AddSlot().AutoHeight()[Line(Amount(NumberOr(Output, TEXT("quantity"), 1))
                + TEXT(" × ") + String(Output, TEXT("name")))];
        }
        if (!Provenance.IsEmpty()) MethodDetails->AddSlot().AutoHeight()[Line(Provenance)];
        for (const auto& Entry : Array(Method,TEXT("facts")))
        {
            const auto Fact = Record(Entry);
            const auto Value = Fact ? Fact->TryGetField(TEXT("value")) : nullptr;
            FString Words;
            if (Value && Value->TryGetString(Words))
                MethodDetails->AddSlot().AutoHeight()[Line(String(Fact,TEXT("label")) + TEXT("  ") + Words + TEXT(" ") + String(Fact,TEXT("unit")))];
        }
        for (const auto& Entry : Array(Method,TEXT("limitations")))
            if (Entry && Entry->Type == EJson::String) MethodDetails->AddSlot().AutoHeight()[Line(Entry->AsString())];
        Details->AddSlot().AutoHeight().Padding(0,5)[SNew(SMenuDisclosure).InitiallyCollapsed(true)
            .HeaderContent()[Line(TEXT("Method details and options"))]
            .BodyContent()[SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[MethodDetails]
                + SVerticalBox::Slot().AutoHeight()[SAssignNew(MoreOptions,SBox)]]];
    }

    void UpdateDuration()
    {
        if (!Duration) return;
        const double Seconds = NumberOr(ShownMethod, TEXT("workSeconds"), 0);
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
    TFunction<void(TSharedPtr<FJsonObject>)> Submit;
    TSharedPtr<SRecipeSearch> Search;
    TSharedPtr<SCheckBox> Owned;
    TSharedPtr<STextBlock> Duration;
    TSharedPtr<SVerticalBox> Categories, Sources, Recipes, Details;
    TWeakPtr<FJsonValue> Rows;
    TWeakPtr<const FJsonObject> CraftingConfig, ArtRelease;
    FString CurrentScope, CurrentTimeline, CurrentEpoch, ChosenRecipe, Query, Category, Source, ActiveRecipe, OfferMessage;
    FObject ShownMethod, Offer;
    TSharedPtr<SBox> MoreOptions;
    TSharedPtr<SMenuReadRegion> OfferFeedback;
    TArray<FObject> OfferRows;
    bool bVisible=false, bRendered=false, bHaveAll=false, bPaused=false, bControl=false, bAlive=false;
    double Rate=0, InventoryRevision=-1, OfferStarted=0;
    uint64 Request=0, OptionsGeneration=0;
};
}

TSharedRef<SWidget> MakeOpenLegendCrafting(UOpenLegendSession& Session, TFunction<bool()> CanSubmit,
    TFunction<void(TSharedPtr<FJsonObject>)> Submit, FSimpleDelegate Close)
{
    return SNew(SCrafting).Session(&Session).CanSubmit(MoveTemp(CanSubmit)).Submit(MoveTemp(Submit)).Close(MoveTemp(Close));
}

void SetOpenLegendCraftingOpen(SWidget& Widget, bool bOpen)
{
    static_cast<SCrafting&>(Widget).Open(bOpen);
}

void FocusOpenLegendCraftingSearch(SWidget& Widget)
{
    static_cast<SCrafting&>(Widget).FocusSearch();
}
