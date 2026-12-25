#include "OpenLegendPlayer.h"
#include "OpenLegendChoice.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendHouse.h"
#include "OpenLegendScene.h"
#include "Components/LineBatchComponent.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SWrapBox.h"

using namespace OpenLegend;

namespace
{
FString BuildOwner(const FObject& View)
{
    const auto Access = Object(View, TEXT("access"));
    const auto Draft = String(Access, TEXT("privateDraftScope"));
    if (Draft.IsEmpty()) return {};
    return String(View, TEXT("worldId")) + TEXT("|") + String(View, TEXT("saveTimeline"))
        + TEXT("|") + String(Object(View, TEXT("player")), TEXT("id")) + TEXT("|") + Draft;
}

FString BuildReadKey(const FObject& View)
{
    const auto Player = Object(View, TEXT("player"));
    const auto Spatial = Object(Object(View, TEXT("map")), TEXT("spatial"));
    FString Key = FString::Printf(TEXT("%.0f|%.0f|"), NumberOr(Player, TEXT("inventoryRevision"), -1.),
        NumberOr(Spatial, TEXT("revision"), -1.))
        + String(Spatial, TEXT("revision")) + TEXT("|")
        + String(Player, TEXT("constructionRevision")) + TEXT("|")
        + String(Object(Player, TEXT("action")), TEXT("id"));
    for (const auto& Value : Array(View, TEXT("entities")))
    {
        const auto Body = Record(Value);
        const auto Assembly = Object(Body, TEXT("assembly"));
        if (String(Assembly, TEXT("implementation")) == TEXT("grounded-panel-boundary"))
        {
            Key += TEXT("|") + String(Body, TEXT("id")) + FString::Printf(TEXT("|%.0f|"),
                NumberOr(Assembly, TEXT("revision"), -1.)) + String(Assembly, TEXT("materialRevision"));
        }
    }
    return Key;
}

bool BuildPaused(const FObject& View)
{
    return Bool(Object(View, TEXT("clock")), TEXT("paused"));
}

FObject FindRow(const TArray<TSharedPtr<FJsonValue>>& Rows, const TCHAR* Field, const FString& Id)
{
    for (const auto& Value : Rows)
    {
        const auto Row = Record(Value);
        if (Row && SameWireText(String(Row, Field), Id)) return Row;
    }
    return nullptr;
}

void AddLine(SVerticalBox& Rows, const FString& Text, bool bTitle = false)
{
    if (Text.IsEmpty()) return;
    const auto& Style = FMenuStyle::Get();
    Rows.AddSlot().AutoHeight().Padding(0, bTitle ? 8 : 2)[SNew(STextBlock)
        .Font(bTitle ? Style.Title(15) : Style.Body(10.5f))
        .ColorAndOpacity(Style.Ink).AutoWrapText(true).Text(FText::FromString(Text))];
}

TSharedRef<SWidget> BuildButton(const FString& Label, TFunction<bool()> Allowed,
    FSimpleDelegate Pressed, bool bPrimary = false)
{
    const auto& Style = FMenuStyle::Get();
    const auto Text = FText::FromString(Label);
    return SNew(SButton).ButtonStyle(bPrimary ? &Style.Primary : &Style.Quiet)
        .TextStyle(&Style.ControlLabel).Text(Text).AccessibleText(Text)
        .IsEnabled_Lambda([Allowed = MoveTemp(Allowed)] { return !Allowed || Allowed(); })
        .OnClicked_Lambda([Pressed] { Pressed.ExecuteIfBound(); return FReply::Handled(); });
}

struct FMaterialField
{
    FString Name, Label, Role, OtherRole, Selected;
    int32 Ordinal = INDEX_NONE;
    TArray<FMenuChoice> Options;

    FString Key() const { return Ordinal == INDEX_NONE ? Name : Name + FString::FromInt(Ordinal); }
};

FString TopologyLabel(const FObject& Row)
{
    return String(Row, TEXT("label"));
}

FString SpanKey(const FObject& Row)
{
    // The slots and parking section are opaque here; the exact tuple only
    // distinguishes selectable spans within this observed structure revision.
    return String(Row, TEXT("fromSlot")) + TEXT("|") + String(Row, TEXT("toSlot"))
        + TEXT("|") + String(Row, TEXT("thirdSlot")) + TEXT("|") + String(Row, TEXT("parkingSectionId"));
}

FString ListPosition(const FString& Label, int32 Index, int32 Count)
{
    return Count > 1 ? Label + TEXT(" ") + FText::AsNumber(Index + 1).ToString() : Label;
}
}

void AOpenLegendPlayer::ClearBoundaryBuildReview()
{
    ++BoundaryBuild.Review;
    BoundaryBuild.bReviewing = false;
    BoundaryBuild.Reviewed.Reset();
    BoundaryBuild.Status.Reset();
    if (BoundaryBuildOutline) BoundaryBuildOutline->Flush();
}

void AOpenLegendPlayer::ClearBoundaryBuildPresentation()
{
    ClearBoundaryBuildReview();
    ++BoundaryBuild.Read;
    BoundaryBuild.bReading = BoundaryBuild.bPickingSite = false;
    BoundaryBuild.bCatalogueCurrent = false;
    BoundaryBuild.Catalogue.Reset();
    BoundaryBuild.ReadKey.Reset();
    if (BoundaryBuildChoices) BoundaryBuildChoices->ClearChildren();
}

void AOpenLegendPlayer::UpdateBoundaryBuildView(const FObject& View)
{
    if (View && MenuPage == EOpenLegendMenuPage::Building && !BoundaryBuild.bReading
        && !SameWireText(BoundaryBuild.ReadKey, BuildReadKey(View)))
    {
        ReadBoundaryBuildChoices();
    }
}

void AOpenLegendPlayer::ReadBoundaryBuildChoices()
{
    if (!BoundaryBuildChoices) return;
    auto* Connection = Session();
    const auto View = Connection ? Connection->GetView() : nullptr;
    const auto BuildOwnerId = BuildOwner(View);
    if (!SameWireText(BuildOwnerId, BoundaryBuild.Owner))
    {
        ClearBoundaryBuildPresentation();
        BoundaryBuild.Root.Reset();
        BoundaryBuild.Operation.Reset();
        BoundaryBuild.Selections.Reset();
        BoundaryBuild.Site.Reset();
        BoundaryBuild.Orientation = 0;
        BoundaryBuild.bOpen = BoundaryBuild.bChooseMaterials = false;
        BoundaryBuild.Owner = BuildOwnerId;
    }
    BoundaryBuild.bPickingSite = false;
    ClearBoundaryBuildReview();
    if (!Connection || BuildOwnerId.IsEmpty()) return;
    const auto Read = ++BoundaryBuild.Read;
    BoundaryBuild.ReadKey = BuildReadKey(View);
    BoundaryBuild.bReading = true;
    BoundaryBuild.bCatalogueCurrent = false;
    RenderBoundaryBuild();
    const auto Arrived = [Weak = TWeakObjectPtr<AOpenLegendPlayer>(this), Read](int32 Code, FObject Result)
    {
        auto* Player = Weak.Get();
        if (!Player || !Player->BuildOwnsCurrentView() || Player->BoundaryBuild.Read != Read) return;
        auto& Draft = Player->BoundaryBuild;
        Draft.bReading = false;
        const auto Active = Player->Session()->GetView();
        if (!SameWireText(Draft.ReadKey, BuildReadKey(Active)))
        {
            Player->ReadBoundaryBuildChoices();
            return;
        }
        if (Code == 200 && Bool(Result, TEXT("ok")))
        {
            Draft.Catalogue = Result;
            Draft.bCatalogueCurrent = true;
        }
        else Draft.Status = TEXT("Building choices are unavailable.");
        Player->RenderBoundaryBuild();
    };
    if (!Connection->ReadGet(EOpenLegendRead::Boundaries, {}, Arrived,
        [Weak = TWeakObjectPtr(this), Read] {
            const auto* Player = Weak.Get();
            return Player && Player->BuildOwnsCurrentView() && Player->BoundaryBuild.Read == Read;
        })) Arrived(0, nullptr);
}

bool AOpenLegendPlayer::ReviewBoundaryBuildSite(const FVector& Position, const FString& Support)
{
    if (!BoundaryBuild.bPickingSite) return false;
    BoundaryBuild.bPickingSite = false;
    if (!Session() || !CanSubmitCommand() || !SameWireText(BoundaryBuild.Owner, BuildOwner(Session()->GetView()))
        || BuildPaused(Session()->GetView()))
    {
        return true;
    }
    auto Site = EncodePoint(Position);
    Site->SetStringField(TEXT("surfaceId"), Support);
    BoundaryBuild.Site = MoveTemp(Site);
    Outcome.Reset();
    ShowMenu(EOpenLegendMenuPage::Building);
    return true;
}

void AOpenLegendPlayer::ReviewBoundaryBuild(TSharedPtr<FJsonObject> Plan)
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    if (!View || !Plan || !BoundaryBuild.bCatalogueCurrent || BoundaryBuild.bReviewing
        || !CanSubmitCommand() || BuildPaused(View)) return;
    ClearBoundaryBuildReview();
    BoundaryBuild.bReviewing = true;
    const auto Review = BoundaryBuild.Review;
    RenderBoundaryBuild();
    const auto Arrived = [Weak = TWeakObjectPtr<AOpenLegendPlayer>(this), Review, Plan](int32 Code, FObject Result)
    {
        auto* Owner = Weak.Get();
        if (!Owner || !Owner->BuildOwnsCurrentView() || Review != Owner->BoundaryBuild.Review) return;
        auto& Draft = Owner->BoundaryBuild;
        Draft.bReviewing = false;
        const bool bAccepted = Code == 200 && Bool(Result, TEXT("ok"));
        if (bAccepted) Draft.Reviewed = Plan;
        Draft.Status = String(Result, TEXT("message"));
        if (Draft.Status.IsEmpty())
            Draft.Status = bAccepted ? TEXT("Ready to build.") : TEXT("This work is unavailable for review.");
        Owner->ShowBoundaryBuildOutline(Result, bAccepted);
        Owner->RenderBoundaryBuild();
    };
    if (!Session()->Read(EOpenLegendRead::BoundaryPreview, Plan, Arrived,
        [Weak = TWeakObjectPtr(this), Review] {
            const auto* Player = Weak.Get();
            return Player && Player->BuildOwnsCurrentView() && Player->BoundaryBuild.Review == Review;
        })) Arrived(0, nullptr);
}

void AOpenLegendPlayer::ShowBoundaryBuildOutline(const FObject& Result, bool bAccepted)
{
    const auto& Shapes = Array(Result, TEXT("shapes"));
    if (!Scene || Shapes.IsEmpty()) return;
    if (!BoundaryBuildOutline)
    {
        BoundaryBuildOutline = NewObject<ULineBatchComponent>(Scene);
        BoundaryBuildOutline->SetupAttachment(Scene->GetRootComponent());
        BoundaryBuildOutline->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        BoundaryBuildOutline->RegisterComponent();
        BoundaryBuildOutline->SetComponentTickEnabled(false);
    }
    const FLinearColor Color = bAccepted ? FMenuStyle::Get().Gold : FLinearColor(.9f, .42f, .34f);
    for (const auto& Value : Shapes)
    {
        const auto Shape = Record(Value);
        FVector Min, Max;
        if (Point(Object(Shape, TEXT("min")), Min) && Point(Object(Shape, TEXT("max")), Max))
            BoundaryBuildOutline->DrawBox(ToScene((Min + Max) / 2.), ToScene((Max - Min) / 2.).GetAbs(),
                Color, -1.f, SDPG_World, 1.6f);
    }
}

void AOpenLegendPlayer::RenderBoundaryBuild()
{
    if (!BoundaryBuildChoices) return;
    auto& Rows = *BoundaryBuildChoices;
    Rows.ClearChildren();
    auto& Draft = BoundaryBuild;
    const auto Catalogue = Draft.Catalogue;
    if (House) House->AddChoices(Rows, Catalogue);
    const auto Boundary = Object(Catalogue, TEXT("boundary"));
    const auto Weak = TWeakObjectPtr<AOpenLegendPlayer>(this);
    if (!Boundary)
    {
        if (!Draft.Status.IsEmpty())
        {
            AddLine(Rows, Draft.Status);
        }
        return;
    }
    const auto Name = String(Boundary, TEXT("name"));
    AddLine(Rows, Name, true);
    AddLine(Rows, String(Boundary, TEXT("description")));
    if (!Draft.bCatalogueCurrent && !Draft.bReading)
    {
        AddLine(Rows, Draft.Status);
        return;
    }
    if (!Bool(Boundary, TEXT("authorized")))
    {
        AddLine(Rows, TEXT("Building this structure is unavailable here."));
        return;
    }
    Rows.AddSlot().AutoHeight().HAlign(HAlign_Left)[BuildButton(
        Draft.bOpen ? TEXT("Close structure choices") : TEXT("Choose work on this structure"), {},
        FSimpleDelegate::CreateWeakLambda(this, [this] {
            BoundaryBuild.bOpen = !BoundaryBuild.bOpen;
            if (!BoundaryBuild.bOpen) ClearBoundaryBuildReview();
            RenderBoundaryBuild();
        }))];
    if (!Draft.bOpen) return;
    const auto CatalogueRead = Draft.Read;
    const auto Review = Draft.Review;
    const auto Enabled = [Weak, CatalogueRead, Review] {
        const auto* Player = Weak.Get();
        const auto View = Player && Player->Session() ? Player->Session()->GetView() : nullptr;
        return View && Player->BuildOwnsCurrentView() && Player->BoundaryBuild.Read == CatalogueRead
            && Player->BoundaryBuild.Review == Review && Player->BoundaryBuild.bCatalogueCurrent
            && Player->CanSubmitCommand() && !BuildPaused(View);
    };
    const auto SetChoice = [Weak, Enabled](TFunction<void(FBoundaryBuildDraft&, FString)> Change) {
        return [Weak, Enabled, Change = MoveTemp(Change)](FString Value) {
            if (auto* Player = Weak.Get(); Player && Enabled())
            {
                Change(Player->BoundaryBuild, MoveTemp(Value));
                Player->ClearBoundaryBuildReview();
                Player->RenderBoundaryBuild();
            }
        };
    };
    const auto FocusChoice = MoveTemp(Draft.FocusChoice);
    Draft.FocusChoice.Reset();
    TSharedPtr<SWidget> FocusAfterRender;
    const auto Pick = [&](const FString& Title, TArray<FMenuChoice> Options, const FString& Selected,
        TFunction<void(FString)> Change)
    {
        AddLine(Rows, Title);
        auto Widget = SNew(SMenuChoice).Options(MoveTemp(Options)).Name(Title)
            .Placeholder(FText::FromString(TEXT("Choose an option")))
            .Current([Selected] { return Selected; }).Change([Weak, Enabled, Title, Change = MoveTemp(Change)](FString Value) {
                if (auto* Player = Weak.Get(); Player && Enabled())
                {
                    Player->BoundaryBuild.FocusChoice = Title;
                    Change(MoveTemp(Value));
                }
            });
        Widget->SetEnabled(TAttribute<bool>::CreateLambda(Enabled));
        Rows.AddSlot().AutoHeight().Padding(0, 0, 0, 4)[Widget];
        if (SameWireText(Title, FocusChoice)) FocusAfterRender = Widget->FocusControl();
    };

    const auto& Roots = Array(Boundary, TEXT("roots"));
    const auto Root = FindRow(Roots, TEXT("id"), Draft.Root);
    TArray<FMenuChoice> Structures{{FString(), TEXT("New ") + Name}};
    for (const auto& Value : Roots)
    {
        const auto Row = Record(Value);
        if (Row) Structures.Add({String(Row, TEXT("id")), String(Row, TEXT("name")) + TEXT(" · ")
            + FText::AsNumber(Structures.Num()).ToString()});
    }
    Pick(TEXT("Structure"), MoveTemp(Structures), Draft.Root, SetChoice([](FBoundaryBuildDraft& State, FString Value) {
        State.Root = MoveTemp(Value); State.Operation.Reset(); State.Selections.Reset();
    }));
    if (!Root && !Draft.Root.IsEmpty())
    {
        AddLine(Rows, TEXT("That structure is no longer in view. Choose a structure you can see."));
        return;
    }

    TArray<FMenuChoice> Operations{{TEXT("post"), String(Boundary, TEXT("postLabel"))}};
    if (Root)
    {
        if (!Array(Root, TEXT("panelSpans")).IsEmpty())
            Operations.Add({TEXT("boundary-panel"), String(Boundary, TEXT("panelLabel"))});
        if (!Array(Root, TEXT("gateSpans")).IsEmpty())
            Operations.Add({TEXT("boundary-gate"), String(Boundary, TEXT("gateLabel"))});
        const auto& Parts = Array(Root, TEXT("editableParts"));
        for (const auto& Value : Array(Boundary, TEXT("editOperations")))
        {
            const auto Row = Record(Value);
            const auto Op = String(Row, TEXT("operation"));
            if (FindRow(Parts, TEXT("operation"), Op)) Operations.Add({Op, String(Row, TEXT("label"))});
        }
    }
    const FString Operation = Draft.Operation.IsEmpty() ? TEXT("post") : Draft.Operation;
    const auto* Chosen = Operations.FindByPredicate([&](const auto& Choice) {
        return SameWireText(Choice.Id, Operation);
    });
    const auto Label = Chosen ? Chosen->Label : FString();
    Pick(TEXT("Work"), MoveTemp(Operations), Operation, SetChoice([](FBoundaryBuildDraft& State, FString Value) {
        State.Operation = MoveTemp(Value); State.Selections.Reset();
    }));
    if (Label.IsEmpty())
    {
        AddLine(Rows, TEXT("That work is no longer available. Choose another job."));
        return;
    }

    const bool bPost = Operation == TEXT("post");
    const bool bPanel = Operation == TEXT("boundary-panel");
    const bool bGate = Operation == TEXT("boundary-gate");
    const bool bRepair = Operation == TEXT("repair-boundary");
    const auto Repair = Object(Boundary, TEXT("repair"));
    const auto Phase = FindRow(Array(Boundary, TEXT("editOperations")), TEXT("operation"), Operation);
    const auto Site = Root ? Object(Root, TEXT("site")) : Draft.Site ? Draft.Site : Object(Catalogue, TEXT("suggested"));
    const auto Definition = Object(Boundary, TEXT("definition"));
    auto Step = MakeShared<FJsonObject>();
    Step->SetStringField(TEXT("operation"), Operation);
    bool bReady = Definition && Site && !String(Site, TEXT("surfaceId")).IsEmpty();
    const auto ChoiceChanged = [&SetChoice](const FString& Key) {
        return SetChoice([Key](FBoundaryBuildDraft& State, FString Value) { State.Selections.Add(Key, MoveTemp(Value)); });
    };
    if (!Root)
    {
        AddLine(Rows, Draft.Site ? TEXT("Using the place you picked.")
            : Site ? TEXT("Using a suggested place nearby.") : TEXT("Choose a place on the ground."));
        auto Tools = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(5, 4));
        Tools->AddSlot()[BuildButton(TEXT("Choose a place"), Enabled, FSimpleDelegate::CreateWeakLambda(this, [this] {
            if (ShowMenu(EOpenLegendMenuPage::Closed))
            {
                BoundaryBuild.bPickingSite = bPickingBuildSite = true;
                Outcome = TEXT("Click a spot on the ground. Escape cancels.");
            }
        }))];
        Tools->AddSlot()[BuildButton(TEXT("Rotate a quarter turn"), Enabled, FSimpleDelegate::CreateWeakLambda(this, [this] {
            BoundaryBuild.Orientation = (BoundaryBuild.Orientation + 1) % 4;
            ClearBoundaryBuildReview();
            RenderBoundaryBuild();
        }))];
        if (Draft.Site) Tools->AddSlot()[BuildButton(TEXT("Use suggested place"), Enabled, FSimpleDelegate::CreateWeakLambda(this, [this] {
            BoundaryBuild.Site.Reset();
            ClearBoundaryBuildReview();
            RenderBoundaryBuild();
        }))];
        Rows.AddSlot().AutoHeight()[Tools];
    }

    const auto PickTarget = [&](const FString& Title, const TArray<TSharedPtr<FJsonValue>>& Available,
        TFunction<FString(const FObject&)> Identity, TFunction<FString(const FObject&)> Describe,
        const FString& RequiredOperation = FString()) -> FObject
    {
        const auto* Stored = Draft.Selections.Find(TEXT("target"));
        TArray<FMenuChoice> Options;
        FObject Selected;
        for (const auto& Value : Available)
        {
            const auto Row = Record(Value);
            if (!Row || (!RequiredOperation.IsEmpty() && String(Row, TEXT("operation")) != RequiredOperation)) continue;
            const auto Id = Identity(Row);
            if (Stored ? SameWireText(*Stored, Id) : Options.IsEmpty()) Selected = Row;
            Options.Add({Id, Describe(Row)});
        }
        if (!Options.IsEmpty())
            Pick(Title, MoveTemp(Options), Selected ? Identity(Selected) : FString(), ChoiceChanged(TEXT("target")));
        else
            AddLine(Rows, TEXT("There is no suitable part or position in view."));
        return Selected;
    };
    TArray<FMaterialField> Materials;
    const auto AddMaterial = [&](const TCHAR* Field, const FString& MaterialLabel, const TCHAR* MaterialRole,
        const TCHAR* Other = TEXT(""), int32 Ordinal = INDEX_NONE)
    {
        Materials.Add({Field, MaterialLabel, MaterialRole, Other, FString(), Ordinal, {}});
    };
    const auto AddUnits = [&](const TCHAR* Field, const FString& MaterialLabel, const TCHAR* MaterialRole, int32 Count)
    {
        for (int32 Index = 0; Index < Count; ++Index)
            AddMaterial(Field, ListPosition(MaterialLabel, Index, Count), MaterialRole, TEXT(""), Index);
    };
    if (bPost)
    {
        AddMaterial(TEXT("itemId"), TEXT("Material"), TEXT("post"), TEXT("gate-post"));
        AddMaterial(TEXT("toolId"), TEXT("Tool"), TEXT("tool"));
        const auto Slot = Root ? String(PickTarget(TEXT("Post position"), Array(Root, TEXT("postSlots")),
            [](const FObject& Row) { return String(Row, TEXT("slot")); }, TopologyLabel), TEXT("slot"))
            : String(Boundary, TEXT("startSlot"));
        bReady &= !Slot.IsEmpty();
        Step->SetStringField(TEXT("slot"), Slot);
    }
    else if (bPanel || bGate)
    {
        const auto Span = PickTarget(TEXT("Position"), Array(Root, bPanel ? TEXT("panelSpans") : TEXT("gateSpans")),
            SpanKey, TopologyLabel);
        bReady &= Span.IsValid();
        Step->SetStringField(TEXT("fromSlot"), String(Span, TEXT("fromSlot")));
        Step->SetStringField(TEXT("toSlot"), String(Span, TEXT("toSlot")));
        const auto BindingName = String(Boundary, TEXT("bindingName"));
        AddMaterial(TEXT("itemId"), TEXT("Material"), bGate ? TEXT("gate") : TEXT("panel"),
            bGate ? TEXT("") : TEXT("access-panel"));
        if (bGate)
        {
            Step->SetStringField(TEXT("thirdSlot"), String(Span, TEXT("thirdSlot")));
            Step->SetStringField(TEXT("parkingSectionId"), String(Span, TEXT("parkingSectionId")));
            AddUnits(TEXT("railIds"), String(Boundary, TEXT("railName")), TEXT("rail"), 2);
        }
        AddUnits(TEXT("bindingIds"), BindingName, TEXT("binding"), static_cast<int32>(NumberOr(
            Boundary, bGate ? TEXT("gateBindingQuantity") : TEXT("bindingQuantity"), 0)));
    }
    else
    {
        const auto Part = PickTarget(TEXT("Part"), Array(Root, TEXT("editableParts")),
            [](const FObject& Row) { return String(Row, TEXT("id")); },
            [](const FObject& Row) { return String(Row, TEXT("name")); }, Operation);
        bReady &= Part.IsValid();
        Step->SetStringField(TEXT("itemId"), String(Part, TEXT("id")));
        if (bRepair)
        {
            AddMaterial(TEXT("toolId"), TEXT("Tool"), TEXT("repair-tool"));
            AddUnits(TEXT("inputIds"), String(Repair, TEXT("inputName")), TEXT("repair-input"),
                static_cast<int32>(NumberOr(Repair, TEXT("quantity"), 0)));
        }
        else if (Part)
        {
            const bool bGround = Draft.Selections.FindRef(TEXT("destination")) == TEXT("ground");
            Pick(TEXT("Put recovered materials"), {{TEXT("carry"), TEXT("With your belongings")},
                {TEXT("ground"), TEXT("On the ground")}}, bGround ? TEXT("ground") : TEXT("carry"),
                ChoiceChanged(TEXT("destination")));
            if (!bGround)
                Step->SetStringField(TEXT("destinationId"), String(Object(Session()->GetView(), TEXT("player")), TEXT("id")));
            for (const auto& Value : Array(Part, TEXT("released")))
            {
                const auto Material = Record(Value);
                AddLine(Rows, FText::AsNumber(NumberOr(Material, TEXT("quantity"), 0)).ToString()
                    + TEXT(" × ") + String(Material, TEXT("name")));
            }
        }
    }

    // Honour explicit lots before assigning defaults. Every selected row
    // still draws from the same real available quantity, including two cords
    // taken from a single stack and tools kept for the phase.
    const auto& Stock = Array(Boundary, TEXT("materials"));
    TWireStringMap<int32> Used;
    TWireStringMap<double> Available;
    TWireStringMap<FObject> SelectedStock;
    for (auto& Field : Materials)
    {
        for (const auto& Value : Stock)
        {
            const auto Row = Record(Value);
            const auto RowRole = String(Row, TEXT("role"));
            if (!Bool(Row, TEXT("eligible")) || (RowRole != Field.Role && RowRole != Field.OtherRole)) continue;
            const auto Id = String(Row, TEXT("id"));
            const auto Free = NumberOr(Row, TEXT("availableAfterReplacing"), 0.);
            const auto FreeNow = NumberOr(Row, TEXT("availableQuantity"), 0.);
            if (Id.IsEmpty() || Free <= 0.) continue;
            auto Text = String(Row, TEXT("name")) + TEXT(" · ") + FText::AsNumber(FreeNow).ToString() + TEXT(" free");
            if (Free != FreeNow) Text += TEXT(", ") + FText::AsNumber(Free).ToString() + TEXT(" after replacing current work");
            Field.Options.Add({Id, MoveTemp(Text)});
            Available.Add(Id, Free);
            SelectedStock.Add(Id, Row);
        }
        if (const auto* Stored = Draft.Selections.Find(Field.Key()))
        {
            if (Field.Options.ContainsByPredicate([&](const auto& Option) { return SameWireText(Option.Id, *Stored); }))
            {
                Field.Selected = *Stored;
                ++Used.FindOrAdd(Field.Selected);
            }
        }
    }
    TWireStringMap<TArray<TSharedPtr<FJsonValue>>> UnitFields;
    for (auto& Field : Materials)
    {
        const auto Key = Field.Key();
        if (!Draft.Selections.Contains(Key))
        {
            if (const auto* Free = Field.Options.FindByPredicate([&](const auto& Option) {
                return Used.FindRef(Option.Id) < Available.FindRef(Option.Id);
            }))
            {
                Field.Selected = Free->Id;
                ++Used.FindOrAdd(Field.Selected);
            }
        }
        bReady &= !Field.Selected.IsEmpty();
        if (Field.Ordinal == INDEX_NONE) Step->SetStringField(Field.Name, Field.Selected);
        else UnitFields.FindOrAdd(Field.Name).Add(MakeShared<FJsonValueString>(Field.Selected));
    }
    for (const auto& Pair : Used) bReady &= Pair.Value <= Available.FindRef(Pair.Key);
    for (auto& Pair : UnitFields) Step->SetArrayField(Pair.Key, MoveTemp(Pair.Value));
    if (!Materials.IsEmpty())
    {
        FString Requirements;
        for (const auto& Pair : Used)
        {
            const auto Row = SelectedStock.FindRef(Pair.Key);
            if (!Requirements.IsEmpty()) Requirements += TEXT(", ");
            Requirements += FText::AsNumber(Pair.Value).ToString() + TEXT(" × ") + String(Row, TEXT("name"));
            const auto Concern = String(Row, TEXT("reason"));
            if (!Concern.IsEmpty()) AddLine(Rows, String(Row, TEXT("name")) + TEXT(". ") + Concern);
        }
        AddLine(Rows, Requirements);
        Rows.AddSlot().AutoHeight().HAlign(HAlign_Left)[BuildButton(
            Draft.bChooseMaterials ? TEXT("Hide material choices") : TEXT("Choose different materials"), Enabled,
            FSimpleDelegate::CreateWeakLambda(this, [this] {
                BoundaryBuild.bChooseMaterials = !BoundaryBuild.bChooseMaterials;
                RenderBoundaryBuild();
            }))];
        if (Draft.bChooseMaterials || !bReady)
            for (auto& Field : Materials)
                Pick(Field.Label, MoveTemp(Field.Options), Field.Selected, ChoiceChanged(Field.Key()));
    }

    const double Seconds = bPost ? NumberOr(Boundary, TEXT("postSeconds"), 0.) : bPanel
        ? NumberOr(Boundary, TEXT("panelSeconds"), 0.) : bGate
        ? NumberOr(Boundary, TEXT("gateSeconds"), 0.) : NumberOr(Phase, TEXT("seconds"), 0.);
    if (Seconds > 0.)
        AddLine(Rows, FText::AsNumber(Seconds).ToString() + TEXT(" game seconds of work, plus walking."));
    if (bRepair)
        AddLine(Rows, TEXT("Repairs up to ") + FText::AsNumber(NumberOr(Repair, TEXT("amount"), 0.)).ToString()
            + TEXT(" points of damage."));
    if (!bReady) AddLine(Rows, TEXT("Choose an available place and all the required materials."));
    if (Draft.bReading) AddLine(Rows, TEXT("Checking current choices…"));
    if (Draft.bReviewing) AddLine(Rows, TEXT("Checking this work…"));
    AddLine(Rows, Draft.Status);
    if (Session() && BuildPaused(Session()->GetView())) AddLine(Rows, TEXT("Resume the world to choose a place or start work."));

    auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(5, 4));
    if (bReady && !Draft.Reviewed)
    {
        auto Plan = MakeShared<FJsonObject>();
        Plan->SetStringField(TEXT("implementation"), TEXT("grounded-panel-boundary"));
        Plan->SetStringField(TEXT("familyId"), String(Definition, TEXT("id")));
        Plan->SetNumberField(TEXT("familyVersion"), NumberOr(Definition, TEXT("version"), 0.));
        Plan->SetStringField(TEXT("familyDigest"), String(Definition, TEXT("digest")));
        Plan->SetObjectField(TEXT("site"), MakeShared<FJsonObject>(*Site));
        Plan->SetNumberField(TEXT("orientation"), Root ? NumberOr(Root, TEXT("orientation"), 0.) : Draft.Orientation);
        if (Root)
        {
            Plan->SetStringField(TEXT("rootId"), String(Root, TEXT("id")));
            Plan->SetNumberField(TEXT("expectedRevision"), NumberOr(Root, TEXT("revision"), -1.));
        }
        TArray<TSharedPtr<FJsonValue>> Steps;
        Steps.Add(MakeShared<FJsonValueObject>(Step));
        Plan->SetArrayField(TEXT("steps"), MoveTemp(Steps));
        Buttons->AddSlot()[BuildButton(TEXT("Review work"), [Enabled, Weak] {
            return Enabled() && !Weak->BoundaryBuild.bReviewing;
        },
            FSimpleDelegate::CreateWeakLambda(this, [this, Plan] { ReviewBoundaryBuild(Plan); }), true)];
    }
    if (const auto Reviewed = Draft.Reviewed)
        Buttons->AddSlot()[BuildButton(Label, Enabled, FSimpleDelegate::CreateWeakLambda(this, [this, Reviewed] {
            if (BoundaryBuild.Reviewed != Reviewed || !CanSubmitCommand() || BuildPaused(Session()->GetView())) return;
            auto Command = MakeShared<FJsonObject>();
            Command->SetStringField(TEXT("type"), TEXT("construction"));
            Command->SetObjectField(TEXT("constructionPlan"), Reviewed);
            if (SubmitCommand(Command)) ShowMenu(EOpenLegendMenuPage::Closed);
        }), true)];
    Rows.AddSlot().AutoHeight().Padding(0, 4, 0, 16)[Buttons];
    if (FocusAfterRender && FSlateApplication::IsInitialized())
        FSlateApplication::Get().SetKeyboardFocus(FocusAfterRender, EFocusCause::SetDirectly);
}
