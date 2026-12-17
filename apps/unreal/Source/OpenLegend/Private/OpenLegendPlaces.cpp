#include "OpenLegendPlaces.h"
#include "OpenLegendMenuStyle.h"

#include "Net/OpenLegendSession.h"
#include "Net/OpenLegendWire.h"
#include "OpenLegendJson.h"
#include "OpenLegendMap.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "Misc/Guid.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SComboBox.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SMultiLineEditableTextBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SOverlay.h"
#include "OpenLegendGlass.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

struct FPlaceKey
{
    FString World, Save, Scope, Actor, Epoch, Places, PrivateOwner;

    bool IsUsable() const
    {
        return !World.IsEmpty() && !Save.IsEmpty() && !Scope.IsEmpty() && !Actor.IsEmpty() && !Epoch.IsEmpty();
    }
    bool SameOwner(const FPlaceKey& Other) const
    {
        return World.Equals(Other.World, ESearchCase::CaseSensitive)
            && Save.Equals(Other.Save, ESearchCase::CaseSensitive)
            && Scope.Equals(Other.Scope, ESearchCase::CaseSensitive)
            && Actor.Equals(Other.Actor, ESearchCase::CaseSensitive);
    }
    bool SamePrivateRead(const FPlaceKey& Other) const
    {
        return SameOwner(Other) && Epoch.Equals(Other.Epoch, ESearchCase::CaseSensitive);
    }
    bool SamePrivateOwner(const FPlaceKey& Other) const
    {
        return !PrivateOwner.IsEmpty() && SameWireText(PrivateOwner, Other.PrivateOwner)
            && SameWireText(World, Other.World) && SameWireText(Save, Other.Save)
            && SameWireText(Actor, Other.Actor) && SameWireText(Epoch, Other.Epoch);
    }
    bool operator==(const FPlaceKey& Other) const
    {
        return SamePrivateRead(Other)
            && Places.Equals(Other.Places, ESearchCase::CaseSensitive);
    }
};

FPlaceKey ReadKey(const FObject& View)
{
    return {
        String(View, TEXT("worldId")), String(View, TEXT("saveTimeline")),
        String(Object(View, TEXT("access")), TEXT("scope")),
        String(Object(View, TEXT("player")), TEXT("id")), String(View, TEXT("historyEpoch")),
        String(Object(View, TEXT("cartography")), TEXT("placesRevision")),
        String(Object(View, TEXT("access")), TEXT("privateDraftScope"))
    };
}

struct FPlaceReference
{
    FString Id, Source, Revision;

    explicit FPlaceReference(const FObject& Row)
        : Id(String(Row, TEXT("id"))), Source(String(Row, TEXT("sourceId"))),
          Revision(String(Row, TEXT("revision"))) {}

    bool IsUsable() const { return !Id.IsEmpty() && !Source.IsEmpty() && !Revision.IsEmpty(); }
    bool operator==(const FPlaceReference& Other) const
    {
        return Id.Equals(Other.Id, ESearchCase::CaseSensitive)
            && Source.Equals(Other.Source, ESearchCase::CaseSensitive)
            && Revision.Equals(Other.Revision, ESearchCase::CaseSensitive);
    }
    TSharedPtr<FJsonObject> Body() const
    {
        auto Result = MakeShared<FJsonObject>();
        Result->SetStringField(TEXT("id"), Id);
        Result->SetStringField(TEXT("sourceId"), Source);
        Result->SetStringField(TEXT("revision"), Revision);
        return Result;
    }
};

enum class EMarkerWrite { Place, Remove, Note };

struct FMarkerDraft
{
    FString Id, Icon, Label, Note;
    FVector2D Point;
    uint64 Revision = 0;
    TOptional<uint64> NoteRevision;
    bool bNew = false;
};

struct FPlaceNoteCheck
{
    FPlaceReference Place;
    FString PageStart, Query, Generation, Text, BaseText;
    uint64 Before = 0;
};

class SOpenLegendPlaces final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendPlaces) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(TSharedPtr<FInitialKnownPlaces>, InitialPlaces)
        SLATE_ARGUMENT(TFunction<void()>, OnOpen)
        SLATE_ARGUMENT(TFunction<bool()>, CanSubmitCommand)
        SLATE_ARGUMENT(TFunction<void(TSharedPtr<FJsonObject>)>, SubmitCommand)
        SLATE_ARGUMENT(TFunction<void(const FObject&)>, WalkTo)
        SLATE_ARGUMENT(TFunction<void(const FObject&)>, Compare)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        InitialPlaces = Args._InitialPlaces;
        OnOpen = Args._OnOpen;
        CanSubmit = Args._CanSubmitCommand;
        Submit = Args._SubmitCommand;
        WalkTo = Args._WalkTo;
        Compare = Args._Compare;
        const auto Button = [](const TCHAR* Label, TFunction<void()> Action, const TCHAR* Description = nullptr)
        {
            return SNew(SMenuToggleButton).ButtonStyle(&FMenuStyle::Get().MenuRow).TextStyle(&FMenuStyle::Get().ControlLabel)
                .ContentPadding(FMargin(8, 6)).Text(FText::FromString(Label))
                .AccessibleText(FText::FromString(Description ? Description : Label))
                .OnClicked_Lambda([Action = MoveTemp(Action)] { Action(); return FReply::Handled(); });
        };
        const auto MapButton = [](const TCHAR* Icon, const TCHAR* Label, FOnClicked Click, TAttribute<bool> Enabled = true)
        {
            const FText Name = FText::FromString(Label);
            return SNew(SBox).WidthOverride(32).HeightOverride(32)[SNew(SButton)
                .ButtonStyle(&FMenuStyle::Get().Tile).ContentPadding(6).HAlign(HAlign_Center).VAlign(VAlign_Center)
                .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0)).AccessibleText(Name).ToolTip(MakeJadeToolTip(Name)).IsEnabled(Enabled).OnClicked(Click)
                [SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(FMenuStyle::Get().Icon(Icon))]]];
        };
        const auto CanAddMarker = TAttribute<bool>::CreateLambda([this] {
            return CanNavigate() && CanWriteMarkers() && Map->CentrePoint().IsSet();
        });
        const auto AddMarker = FOnClicked::CreateLambda([this] { return EditMarker({}); });
        const auto& Style = FMenuStyle::Get();
        const FText SearchName = FText::FromString(TEXT("Search places"));
        const FText MapToolsName = FText::FromString(TEXT("Map tools"));
        const auto North = [this]() -> TOptional<double> {
            const auto Art = Object(Cartography, TEXT("art"));
            double Degrees;
            if (Number(Art, TEXT("northDegrees"), Degrees)) return Degrees;
            return {};
        };
        const auto Results = SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[
                    SNew(SBox).MinDesiredHeight(32)[SNew(SOverlay)
                        + SOverlay::Slot()[
                            SAssignNew(Search, SEditableTextBox).Style(&Style.Field).Padding(FMargin(36, 4, 8, 4))
                            .HintText(SearchName).AccessibleText(SearchName)
                            .ClearKeyboardFocusOnCommit(false)
                            .OnTextCommitted_Lambda([this](const FText&, ETextCommit::Type Reason)
                            {
                                if (Reason == ETextCommit::OnEnter) SearchPlaces();
                            })]
                        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(4, 0)[
                            SNew(SBox).WidthOverride(28).HeightOverride(28)[
                                SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(0)
                                .HAlign(HAlign_Center).VAlign(VAlign_Center).AccessibleText(SearchName)
                                .ToolTip(MakeJadeToolTip(SearchName)).IsEnabled(this, &SOpenLegendPlaces::CanNavigate)
                                .OnClicked(this, &SOpenLegendPlaces::SearchPlaces)[
                                    SNew(SBox).WidthOverride(16).HeightOverride(16)[
                                        SNew(SImage).Image(Style.Icon(TEXT("ui-search")))]]]]]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).Visibility(this, &SOpenLegendPlaces::ResultVisibility).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this] { return Status; }).AutoWrapText(true)]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SBox).MaxDesiredHeight(340).Visibility(this, &SOpenLegendPlaces::ResultVisibility)[
                        SAssignNew(ReadRegion, SMenuReadRegion).WaitingSince_Lambda([this] { return ActiveRead && !bHasPage ? Started : 0.; })[
                            SAssignNew(Scroll, SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                            .ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                            .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
                            + SScrollBox::Slot()[SAssignNew(Rows, SVerticalBox)]]]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4))
                    .Visibility(this, &SOpenLegendPlaces::ResultVisibility)
                    + SWrapBox::Slot()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("More places")))
                        .IsEnabled_Lambda([this] { return CanNavigate() && !Cursor.IsEmpty() && !Inspection; })
                        .OnClicked(this, &SOpenLegendPlaces::Navigate, true)]]
                + SVerticalBox::Slot().AutoHeight().Padding(0,6)[
                    SNew(SVerticalBox).Visibility_Lambda([this]{
                        return Map && Map->HasPlots() && !Inspection && !MarkerDraft ? EVisibility::Visible : EVisibility::Collapsed;
                    })
                    + SVerticalBox::Slot().AutoHeight()[
                        SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
                        .Text_Lambda([this]{ return FText::FromString(Map ? Map->InspectPlot() : FString()); })]
                    + SVerticalBox::Slot().AutoHeight()[
                        SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4))
                        + SWrapBox::Slot()[Button(TEXT("Previous area"),[this]{if(CanNavigate())Map->StepPlot(-1);})]
                        + SWrapBox::Slot()[Button(TEXT("Next area"),[this]{if(CanNavigate())Map->StepPlot(1);})]
                        + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Primary).TextStyle(&Style.Label)
                            .Text(FText::FromString(TEXT("Walk here")))
                            .IsEnabled_Lambda([this]{ return CanUsePlot(); })
                            .OnClicked_Lambda([this]{ return UsePlot(WalkTo); })]
                        + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
                            .Text(FText::FromString(TEXT("Compare routes")))
                            .IsEnabled_Lambda([this]{ return CanUsePlot(); })
                            .OnClicked_Lambda([this]{ return UsePlot(Compare); })]]];
        ChildSlot[
            SNew(SOverlay).Visibility(this, &SOpenLegendPlaces::PanelVisibility)
            + SOverlay::Slot()[
                SAssignNew(Map, SOpenLegendMap).Visibility(this, &SOpenLegendPlaces::MapVisibility)
                    .AccessibleText(FText::FromString(TEXT("Map. Use arrow keys to pan. Use the list to find places and markers.")))
                    .Select([this](FVector2D Point, int32 Pin) { SelectMap(Point, Pin); })]
            + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 8, 0, 0)[
                SNew(STextBlock).Font(Style.Eyebrow(9)).ColorAndOpacity(Style.Gold)
                    .ShadowOffset(FVector2D(0, 1)).ShadowColorAndOpacity(FLinearColor::Black)
                    .Text(FText::FromString(TEXT("N"))).AccessibleText(FText::FromString(TEXT("North")))
                    .Visibility_Lambda([this, North] {
                        return MapVisibility() == EVisibility::Visible && North().IsSet()
                            ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                    })
                    .RenderTransformPivot(FVector2D(.5, .5))
                    .RenderTransform_Lambda([North]() -> TOptional<FSlateRenderTransform> {
                        const auto Degrees = North();
                        if (!Degrees.IsSet()) return {};
                        return FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(static_cast<float>(Degrees.GetValue()))));
                    })]
            + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(16)[
                SNew(SVerticalBox).Visibility(this, &SOpenLegendPlaces::MapVisibility)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[
                    SNew(SJadePane).Padding(6)
                    .Visibility_Lambda([this] { return bTools ? EVisibility::Visible : EVisibility::Collapsed; })[
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()[Button(TEXT("Find me"), [this] {
                            FVector2D Point;
                            if (ReadMapPoint(Object(Object(View(), TEXT("player")), TEXT("position")), Point)) Map->Focus(Point);
                        })]
                        + SVerticalBox::Slot().AutoHeight()[Button(TEXT("Places and markers"), [this] { bShowList = !bShowList; })]
                        + SVerticalBox::Slot().AutoHeight()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
                            .Text(FText::FromString(TEXT("Add marker"))).IsEnabled(CanAddMarker).OnClicked(AddMarker)]]]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[
                    SNew(SBox).MinDesiredHeight(32)[SNew(SMenuToggleButton).ButtonStyle(&Style.Tile).ContentPadding(FMargin(8, 4))
                        .HAlign(HAlign_Center).VAlign(VAlign_Center).AccessibleText(MapToolsName)
                        .OnClicked_Lambda([this] { bTools = !bTools; return FReply::Handled(); })[
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 5, 0)[
                                SNew(SBox).WidthOverride(10).HeightOverride(10)[SNew(SImage).Image(Style.Icon(TEXT("ui-submenu")))
                                    .RenderTransformPivot(FVector2D(.5, .5))
                                    .RenderTransform_Lambda([this]() -> TOptional<FSlateRenderTransform> {
                                        return FSlateRenderTransform(FQuat2D(bTools ? UE_HALF_PI : 0.f));
                                    })]]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                                SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(MapToolsName)]]]]]
            + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(12)[
                SNew(SVerticalBox).Visibility(this, &SOpenLegendPlaces::MapVisibility)
                + SVerticalBox::Slot().AutoHeight()[MapButton(TEXT("ui-map-marker"), TEXT("Add marker"), AddMarker, CanAddMarker)]
                + SVerticalBox::Slot().AutoHeight().Padding(0,4)[MapButton(TEXT("ui-zoom-in"), TEXT("Zoom map in"),
                    FOnClicked::CreateLambda([this] { Map->ZoomBy(1.4); return FReply::Handled(); }))]
                + SVerticalBox::Slot().AutoHeight()[MapButton(TEXT("ui-zoom-out"), TEXT("Zoom map out"),
                    FOnClicked::CreateLambda([this] { Map->ZoomBy(1. / 1.4); return FReply::Handled(); }))]]
            + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(16)[
                SNew(SBox).WidthOverride_Lambda([this] {
                    return FOptionalSize(bShowMap ? 232. : FMath::Max(232., GetCachedGeometry().GetLocalSize().X - 32.));
                })
                .MaxDesiredHeight_Lambda([this] {
                    // Leave the 16-unit inset above and below the card. The
                    // editor scrolls within its pane, including at enlarged UI scale.
                    const double Height = GetCachedGeometry().GetLocalSize().Y;
                    return Height > 32. ? FOptionalSize(Height - 32.) : FOptionalSize();
                })[SNew(SJadePane).Padding(12)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                    .ScrollBarThickness(FVector2D(3)).ScrollBarPadding(FMargin(0))
                    .ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                    .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
                    + SScrollBox::Slot()[Results]]]]];
        if (auto* Owner = Session.Get())
        {
            ViewChanged = Owner->OnViewChanged.AddSP(SharedThis(this), &SOpenLegendPlaces::OnViewChanged);
        }
    }

    ~SOpenLegendPlaces() override
    {
        StopRecovery();
        if (auto* Owner = Session.Get()) Owner->OnViewChanged.Remove(ViewChanged);
    }

    bool SetOpen(bool bWantOpen, bool bMap)
    {
        if (bOpen && bWantOpen && bMap != bShowMap && !CanLeave()) return false;
        if (bWantOpen) bShowMap = bMap;
        if (bWantOpen == bOpen) return true;
        if (bWantOpen) Open();
        else if (CanLeave()) Suspend();
        else if (bNoteDirty || MarkerDraft)
            Status = FText::FromString(TEXT("Save or discard your changes before leaving the map."));
        return bWantOpen == bOpen;
    }

    void FocusReport(const FObject& Report)
    {
        if (!bOpen || !bShowMap || !Map || !CanLeave()) return;
        Inspection.Reset();
        Map->FocusReport(Report);
    }

    bool DismissMarkerDraft()
    {
        if (!bOpen || !MarkerDraft) return false;
        // Keep the draft available to the save completion or its readback.
        if (!CanRead()) return true;
        MarkerReadback.Reset();
        StopRecovery();
        ClearMarker();
        RenderPlaces();
        Status = FText::GetEmpty();
        auto& Slate = FSlateApplication::Get();
        if (ResultVisibility() == EVisibility::Visible) Slate.SetKeyboardFocus(Search, EFocusCause::SetDirectly);
        else if (MapVisibility() == EVisibility::Visible) Slate.SetKeyboardFocus(Map, EFocusCause::SetDirectly);
        return true;
    }

    FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override
    {
        if (Event.GetKey() == EKeys::Escape && DismissMarkerDraft()) return FReply::Handled();
        return SCompoundWidget::OnKeyDown(Geometry, Event);
    }

private:
    bool bShowMap = true, bTools = false, bShowList = false;
    bool bHasPage = false;
    EVisibility ResultVisibility() const
    {
        return !bShowMap || bShowList || MarkerDraft || Inspection || PendingNote || MarkerReadback
            ? EVisibility::Visible : EVisibility::Collapsed;
    }
    EVisibility PanelVisibility() const
    {
        if (!bOpen) return EVisibility::Collapsed;
        return bAwaitingView ? EVisibility::Hidden : EVisibility::Visible;
    }
    EVisibility MapVisibility() const { return bShowMap && Map && Map->HasBounds() ? EVisibility::Visible : EVisibility::Collapsed; }
    bool CanRead() const { return bOpen && Key.IsUsable() && !bAwaitingView && View() && !ActiveRead; }
    bool CanNavigate() const { return CanRead() && !bNoteDirty && !MarkerDraft; }
    bool CanLeave() const { return !bNoteDirty && !MarkerDraft && (!ActiveRead || bReadingPlaces); }

    FObject View() const { return Session.IsValid() ? Session->GetView() : nullptr; }

    FReply Open()
    {
        if (bOpen || ActiveRead) return FReply::Handled();
        const auto Current = View();
        const FPlaceKey Next = ReadKey(Current);
        if (!Next.IsUsable()) return FReply::Handled();
        if (!(Next == Key))
        {
            if (!Next.SamePrivateRead(Key)) Close();
            else ClearPage();
            Key = Next;
        }
        bOpen = true;
        RecoveryChecks = 0;
        ScheduleRecovery();
        Map->SetView(Current, Session.Get());
        if (OnOpen) OnOpen();
        if (bHasPage)
        {
            RefreshMarkerRows();
            return FReply::Handled();
        }
        if (Query.IsEmpty() && InitialPlaces && InitialPlaces->Matches(Current))
            UsePlacePage(InitialPlaces->Page, Array(InitialPlaces->Page, TEXT("entries")), {});
        else
        {
            RenderPlaces();
            Navigate(false);
        }
        return FReply::Handled();
    }

    void Suspend()
    {
        StopRecovery();
        ClearDirectionPreview();
        bOpen = false;
        ActiveRead = 0;
        bReadingPlaces = false;
        ReadRegion->ShowImmediately();
    }

    FReply Close()
    {
        Suspend();
        bTools = bShowList = false;
        PendingNote.Reset();
        RestoredNote.Reset();
        bRefreshPlaces = false;
        ClearMarker();
        MarkerReadback.Reset();
        Cartography.Reset();
        ClearPage();
        Map->ResetView();
        Query.Reset();
        Search->SetText(FText::GetEmpty());
        return FReply::Handled();
    }

    void ClearPage()
    {
        ++PageGeneration;
        bHasPage = false;
        Cursor.Reset();
        PageStart.Reset();
        PlacesGeneration.Reset();
        Places.Reset();
        Inspection.Reset();
        ClearEditor();
        Status = FText::GetEmpty();
        ReadRegion->ShowImmediately();
        Rows->ClearChildren();
        Scroll->ScrollToStart();
        UpdatePins();
    }

    void OnViewChanged()
    {
        const auto Current = View();
        if (!Current && Session.IsValid() && Session->IsViewTemporarilyUnavailable())
        {
            // Transport loss cancels callbacks but does not discard this owner's
            // unsent draft or uncertain write. Current access is checked on resume.
            ActiveRead = 0;
            bReadingPlaces = false;
            bAwaitingView = true;
            ClearDirectionPreview();
            StopRecovery();
            return;
        }
        const bool bResume = bAwaitingView;
        bAwaitingView = false;
        const auto Next = ReadKey(Current);
        const bool bScopeRenewed = !SameWireText(Next.Scope, Key.Scope) && Next.SamePrivateOwner(Key);
        if (bScopeRenewed)
        {
            // A fresh read scope may resume this private owner's observation,
            // but old-scope completions remain fenced by their read sequence.
            ActiveRead = 0;
            bReadingPlaces = false;
            ClearDirectionPreview();
            Key.Scope = Next.Scope;
        }
        if (!bOpen)
        {
            if (!Next.SamePrivateRead(Key))
            {
                Close();
                Key = Next;
            }
            else if (!(Next == Key))
            {
                ClearPage();
                Key = Next;
            }
            return;
        }
        if (!Next.SameOwner(Key))
        {
            // Scope replacement cancels the previous session callback.
            ActiveRead = 0;
            Close();
        }
        else
        {
            Map->SetView(Current, Session.Get());
            if (Next != Key && Next.SamePrivateRead(Key) && bNoteDirty && !PendingNote
                && NoteRevision && NoteEditor)
            {
                const FPlaceReference Selected(Object(Inspection, TEXT("place")));
                if (Selected.IsUsable())
                {
                    RecoveryChecks = 0;
                    PendingNote.Emplace(FPlaceNoteCheck{Selected, PageStart, Query, PlacesGeneration,
                        NoteEditor->GetText().ToString(), NoteBaseText, *NoteRevision});
                }
            }
            if (!Next.SamePrivateRead(Key))
            {
                PendingNote.Reset();
                MarkerReadback.Reset();
                ClearMarker();
            }
            if (Next != Key)
            {
                const bool bChangedPrivateRead = !Next.SamePrivateRead(Key);
                Key = Next;
                if (PendingNote) RecoveryChecks = 0;
                bRefreshPlaces = true;
                if (MarkerDraft)
                {
                    Places.Reset();
                    Cursor.Reset();
                    UpdatePins();
                }
                else if (bChangedPrivateRead || PendingNote)
                {
                    ClearPage();
                    RenderPlaces();
                }
            }
            RefreshMarkerRows();
        }
        Key = Next;
        if (bResume || bScopeRenewed)
        {
            if (PendingNote) ClearPage();
            RecoveryChecks = 0;
            bRefreshPlaces = true;
            ScheduleRecovery();
        }
        if (PendingNote && CanRecoverWrite() && !ActiveRead && !RecoveryTimer.IsValid()) CheckNote();
        else RefreshVisiblePlaces();
    }

    void RefreshVisiblePlaces()
    {
        if (!bRefreshPlaces || !CanNavigate() || PendingNote || MarkerReadback) return;
        bRefreshPlaces = false;
        const FPlaceReference Place(Object(Inspection, TEXT("place")));
        if (Place.IsUsable()) Inspect(Place);
        else Navigate(false);
    }

    FReply SearchPlaces()
    {
        if (CanNavigate())
        {
            bShowList = true;
            FString NewQuery = Search->GetText().ToString();
            if (!Query.Equals(NewQuery, ESearchCase::CaseSensitive))
            {
                ClearPage();
                Query = MoveTemp(NewQuery);
            }
            Navigate(false);
        }
        return FReply::Handled();
    }

    FReply Navigate(bool bMore)
    {
        if (!CanNavigate() || (bMore && (Cursor.IsEmpty() || Inspection))) return FReply::Handled();
        if (Inspection) RenderPlaces();
        auto Request = MakeShared<FJsonObject>();
        if (!Query.IsEmpty()) Request->SetStringField(TEXT("query"), Query);
        const FString RequestedCursor = bMore ? Cursor : FString();
        if (bMore) Request->SetStringField(TEXT("cursor"), RequestedCursor);
        Read(EOpenLegendRead::KnownPlaces, MoveTemp(Request), {}, RequestedCursor);
        return FReply::Handled();
    }

    FReply Inspect(FPlaceReference Reference)
    {
        if (CanNavigate())
        {
            bShowList = true;
            for (const auto& Place : Places)
            {
                FVector2D Point;
                if (FPlaceReference(Place) == Reference && ReadMapPoint(Object(Place, TEXT("position")), Point))
                {
                    Map->Focus(Point);
                    break;
                }
            }
            Read(EOpenLegendRead::KnownPlace, Reference.Body(), Reference);
        }
        return FReply::Handled();
    }

    /** One on-demand scoped read at a time. Only the current page or exact selection owns a response. */
    void Read(EOpenLegendRead Observation, TSharedPtr<FJsonObject> Body, TOptional<FPlaceReference> Selected,
        FString RequestedCursor = {})
    {
        auto* Owner = Session.Get();
        if (!Owner) return;
        const uint64 Read = ++ReadSequence;
        ActiveRead = Read;
        bReadingPlaces = true;
        Started = FPlatformTime::Seconds();
        Status = FText::GetEmpty();
        const uint64 Generation = PageGeneration;
        const auto Weak = TWeakPtr<SOpenLegendPlaces>(SharedThis(this));
        const bool bSent = Owner->Read(Observation, MoveTemp(Body),
            [Weak, Read, Generation,
                Selected = MoveTemp(Selected), RequestedCursor = MoveTemp(RequestedCursor)](int32 StatusCode, FObject Result)
            {
                if (auto Panel = Weak.Pin())
                    Panel->Finish(Read, Generation, StatusCode, Result, Selected, RequestedCursor);
            }, [Weak, Read] {
                const auto Self = Weak.Pin();
                return Self && Self->bOpen && Self->ActiveRead == Read;
            });
        if (!bSent)
        {
            ActiveRead = 0;
            bReadingPlaces = false;
            Status = FText::FromString(TEXT("Known places are unavailable."));
        }
    }

    void Finish(uint64 Read, uint64 Generation, int32 StatusCode, const FObject& Result,
        const TOptional<FPlaceReference>& Selected, const FString& RequestedCursor)
    {
        if (ActiveRead != Read) return;
        ActiveRead = 0;
        bReadingPlaces = false;
        ScheduleRecovery();
        if (!bOpen || Key != ReadKey(View())) return;
        if (bRefreshPlaces)
        {
            RefreshVisiblePlaces();
            return;
        }
        if (PageGeneration != Generation) return;
        if (StatusCode == 401 || StatusCode == 403)
        {
            Close();
            return;
        }
        const auto Place = Object(Result, TEXT("place"));
        const TArray<TSharedPtr<FJsonValue>>* Entries = nullptr;
        const bool bMatches = Result && (Selected ? FPlaceReference(Place) == *Selected
            : Result->TryGetArrayField(TEXT("entries"), Entries)
                && String(Result, TEXT("worldId")).Equals(Key.World, ESearchCase::CaseSensitive));
        if (StatusCode != 200 || !Bool(Result, TEXT("ok")) || !bMatches)
        {
            const FString Message = String(Result, TEXT("message"));
            Status = FText::FromString(Message.IsEmpty() ? TEXT("Known places are unavailable.") : Message);
            return;
        }
        if (Selected)
        {
            // A refreshed place needs a fresh disclosure preview, but the same
            // permitted place can keep the player's unsent words.
            const bool bKeepDirections = bDescribing && DirectionEditor
                && FPlaceReference(Object(Inspection, TEXT("place"))) == *Selected;
            const FText Directions = bKeepDirections ? DirectionEditor->GetText() : FText::GetEmpty();
            Inspection = Result;
            RenderInspection(Place);
            if (bKeepDirections && DirectionEditor)
            {
                bDescribing = true;
                DirectionEditor->SetText(Directions);
            }
            ReadRegion->Reveal(Started);
            return;
        }
        const bool bFirstRows = !Rows->NumSlots() && !Entries->IsEmpty();
        UsePlacePage(Result, *Entries, RequestedCursor);
        if (bFirstRows) ReadRegion->Reveal(Started);
    }

    void UsePlacePage(const FObject& Result, const TArray<TSharedPtr<FJsonValue>>& Entries, const FString& RequestedCursor)
    {
        bHasPage = true;
        Cursor = String(Result, TEXT("next"));
        PageStart = RequestedCursor;
        PlacesGeneration = String(Result, TEXT("generation"));
        Places.Reset();
        for (const auto& Entry : Entries)
        {
            const auto Row = Record(Entry);
            if (FPlaceReference(Row).IsUsable()) Places.Add(Row);
        }
        RenderPlaces();
        if (Places.IsEmpty()) Status = FText::FromString(Query.IsEmpty()
            ? TEXT("No known places on this page.") : TEXT("No matching places on this page."));
    }

    void AddLine(const FString& Text)
    {
        if (!Text.IsEmpty()) Rows->AddSlot().AutoHeight()[
            SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Text)).AutoWrapText(true)];
    }

    static TSharedRef<SWidget> PlaceLabel(const FString& Label, const TCHAR* Icon)
    {
        return SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(18).HeightOverride(18)[
                SNew(SImage).Image(FMenuStyle::Get().Icon(Icon))]]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(6, 0)[SNew(STextBlock)
                .TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Label)).AutoWrapText(true)];
    }

    void PlaceHeading(const FString& Title)
    {
        Rows->AddSlot().AutoHeight().Padding(0, 6, 0, 3)[SNew(STextBlock).Font(FMenuStyle::Get().Title(16))
            .ColorAndOpacity(FMenuStyle::Get().Gold).Text(FText::FromString(Title))];
    }

    void RenderPlaces()
    {
        Inspection.Reset();
        ClearEditor();
        Rows->ClearChildren();
        Scroll->ScrollToStart();
        if (Places.Num()) PlaceHeading(TEXT("Known places"));
        for (const auto& Place : Places)
        {
            const FString Label = String(Place, TEXT("label"));
            if (Label.IsEmpty()) continue;
            Rows->AddSlot().AutoHeight()[
                SNew(SMenuToggleButton).ButtonStyle(&FMenuStyle::Get().MenuRow).AccessibleText(FText::FromString(Label))
                .ContentPadding(FMargin(8, 6)).HAlign(HAlign_Fill).IsEnabled(this, &SOpenLegendPlaces::CanNavigate)
                .OnClicked(this, &SOpenLegendPlaces::Inspect, FPlaceReference(Place))[PlaceLabel(Label, TEXT("ui-places"))]];
            AddLine(String(Place, TEXT("locationLabel")));
        }
        Cartography = Object(View(), TEXT("cartography"));
        const auto& Markers = Array(Cartography, TEXT("markers"));
        if (!Markers.IsEmpty()) PlaceHeading(TEXT("Your map markers"));
        for (const auto& Entry : Markers)
        {
            const auto Marker = Record(Entry);
            const FString Label = String(Marker, TEXT("label"));
            const auto Note = Object(Marker, TEXT("note"));
            if (Label.IsEmpty() || (!Query.IsEmpty() && !Label.Contains(Query)
                && !String(Note, TEXT("text")).Contains(Query))) continue;
            Rows->AddSlot().AutoHeight()[
                SNew(SMenuToggleButton).ButtonStyle(&FMenuStyle::Get().MenuRow).AccessibleText(FText::FromString(Label))
                .ContentPadding(FMargin(8, 6)).HAlign(HAlign_Fill).IsEnabled(this, &SOpenLegendPlaces::CanNavigate)
                .OnClicked(this, &SOpenLegendPlaces::EditMarker, String(Marker, TEXT("id")))[PlaceLabel(Label, TEXT("ui-map-marker"))]];
        }
        UpdatePins();
    }

    void RefreshMarkerRows()
    {
        const auto Next = Object(View(), TEXT("cartography"));
        if (&Array(Next, TEXT("markers")) == &Array(Cartography, TEXT("markers"))) return;
        if (MarkerDraft || Inspection)
        {
            Cartography = Next;
            UpdatePins();
        }
        else
        {
            RenderPlaces();
        }
    }

    void UpdatePins()
    {
        TArray<FMapPin> Pins;
        PinRows.Reset();
        const auto Add = [&](const FObject& Row, const FObject& Location, bool bMarker)
        {
            FVector2D Point;
            if (!ReadMapPoint(Location, Point)) return;
            Pins.Emplace(Point, bMarker, String(Row, TEXT("label")), bMarker ? MapMarkerIcon(Cartography, Row) : TEXT("ui-places"));
            PinRows.Add(Row);
        };
        for (const auto& Place : Places) Add(Place, Object(Place, TEXT("position")), false);
        for (const auto& Value : Array(Cartography, TEXT("markers")))
        {
            const auto Marker = Record(Value);
            Add(Marker, Marker, true);
        }
        Map->SetPins(MoveTemp(Pins));
    }

    void SelectMap(FVector2D Point, int32 Pin)
    {
        if (!CanRead()) return;
        if (MarkerDraft && bPlacingMarker)
        {
            PlaceMarker(Point);
            return;
        }
        if (!CanNavigate()) return;
        if (!PinRows.IsValidIndex(Pin)) { Map->PickPlot(Point); return; }
        const FObject Row = PinRows[Pin];
        if (FPlaceReference Reference(Row); Reference.IsUsable()) Inspect(MoveTemp(Reference));
        else EditMarker(String(Row, TEXT("id")));
    }

    static FObject FindMarker(const FObject& Map, const FString& Id)
    {
        for (const auto& Value : Array(Map, TEXT("markers")))
        {
            const auto Marker = Record(Value);
            if (SameWireText(Id, String(Marker, TEXT("id")))) return Marker;
        }
        return nullptr;
    }

    bool CanWriteMarkers() const
    {
        const auto Current = View();
        const auto MapData = Object(Current, TEXT("cartography"));
        return MapData && Key.SamePrivateRead(ReadKey(Current)) &&
            Bool(Object(Current, TEXT("access")), TEXT("controlling")) && !MarkerReadback;
    }

    void ClearMarker()
    {
        MarkerDraft.Reset();
        bPlacingMarker = false;
        Map->SetDraft({});
    }

    FReply EditMarker(FString Id)
    {
        if (!CanNavigate()) return FReply::Handled();
        const auto Current = Object(View(), TEXT("cartography"));
        uint64 Revision = 0;
        if (!Current || !OpenLegendWire::ReadRevision(*Current, TEXT("revision"), Revision))
            return FReply::Handled();
        FMarkerDraft Draft;
        Draft.Revision = Revision;
        Draft.bNew = Id.IsEmpty();
        if (Draft.bNew)
        {
            const auto Centre = Map->CentrePoint();
            const auto& Icons = Array(Current, TEXT("markerIcons"));
            uint64 Maximum = 0;
            if (!CanWriteMarkers() || !Centre || Icons.IsEmpty()
                || !OpenLegendWire::ReadRevision(*Current, TEXT("maxMarkers"), Maximum))
                return FReply::Handled();
            if (static_cast<uint64>(Array(Current, TEXT("markers")).Num()) >= Maximum)
            {
                Status = FText::FromString(TEXT("Your map is full. Delete a marker before adding another."));
                return FReply::Handled();
            }
            Draft.Id = TEXT("map-") + FGuid::NewGuid().ToString(EGuidFormats::DigitsWithHyphensLower);
            Draft.Icon = String(Record(Icons[0]), TEXT("id"));
            Draft.Point = *Centre;
            bPlacingMarker = true;
        }
        else
        {
            const auto Existing = FindMarker(Current, Id);
            if (!ReadMapPoint(Existing, Draft.Point)) return FReply::Handled();
            Draft.Id = MoveTemp(Id);
            Draft.Icon = String(Existing, TEXT("icon"));
            Draft.Label = String(Existing, TEXT("label"));
            uint64 CurrentRevision = 0;
            uint64 NoteLimit = 0;
            const auto Note = Object(Existing, TEXT("note"));
            if (OpenLegendWire::ReadRevision(*Current, TEXT("noteCharacters"), NoteLimit))
            {
                if (Note && OpenLegendWire::ReadRevision(*Note, TEXT("revision"), CurrentRevision))
                    Draft.Note = String(Note, TEXT("text"));
                Draft.NoteRevision = CurrentRevision;
            }
            Map->Focus(Draft.Point);
        }
        MarkerDraft = MoveTemp(Draft);
        Map->SetDraft(MarkerDraft->Point);
        Status = bPlacingMarker ? FText::FromString(TEXT("Click the map to place your marker, or use the map centre."))
            : FText::GetEmpty();
        RenderMarker(Current);
        return FReply::Handled();
    }

    void PlaceMarker(FVector2D Point)
    {
        if (!MarkerDraft || !bPlacingMarker || !CanEditMarker() || !Map->Contains(Point)) return;
        MarkerDraft->Point = Point;
        Map->SetDraft(Point);
        bPlacingMarker = false;
        Status = FText::GetEmpty();
    }

    bool CanEditMarker() const { return !MarkerReadback && CanRead() && CanWriteMarkers(); }

    void RenderMarker(const FObject& Current)
    {
        Inspection.Reset();
        ClearEditor();
        Rows->ClearChildren();
        Scroll->ScrollToStart();
        if (!MarkerDraft) return;
        if (!CanWriteMarkers())
        {
            AddLine(MarkerDraft->Label);
            AddLine(MarkerDraft->Note);
        }
        else
        {
            MarkerIcons.Reset();
            TSharedPtr<FJsonValue> SelectedIcon;
            for (const auto& Value : Array(Current, TEXT("markerIcons")))
            {
                if (SameWireText(String(Record(Value), TEXT("id")), MarkerDraft->Icon)) SelectedIcon = Value;
                MarkerIcons.Add(Value);
            }
            Rows->AddSlot().AutoHeight()[
                SNew(SEditableTextBox).Style(&FMenuStyle::Get().Field).HintText(FText::FromString(TEXT("Marker name")))
                .Text(FText::FromString(MarkerDraft->Label))
                .OnKeyDownHandler(this, &SOpenLegendPlaces::OnKeyDown)
                .IsReadOnly_Lambda([this] { return !CanEditMarker(); })
                .OnTextChanged_Lambda([this](const FText& Text) { if (MarkerDraft) MarkerDraft->Label = Text.ToString(); })];
            Rows->AddSlot().AutoHeight()[
                SNew(SComboBox<TSharedPtr<FJsonValue>>).ComboBoxStyle(&FMenuStyle::Get().Combo)
            .ItemStyle(&FMenuStyle::Get().ChoiceRow).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)
                .OptionsSource(&MarkerIcons).InitiallySelectedItem(SelectedIcon)
                .IsEnabled_Lambda([this] { return CanEditMarker(); })
                .OnGenerateWidget_Lambda([](TSharedPtr<FJsonValue> Value) {
                    return SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(String(Record(Value), TEXT("label"))));
                })
                .OnSelectionChanged_Lambda([this](TSharedPtr<FJsonValue> Value, ESelectInfo::Type) {
                    if (MarkerDraft && Value) MarkerDraft->Icon = String(Record(Value), TEXT("id"));
                })
                [SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this] {
                    if (MarkerDraft)
                        for (const auto& Value : MarkerIcons)
                        {
                            const auto Option = Record(Value);
                            if (SameWireText(String(Option, TEXT("id")), MarkerDraft->Icon))
                                return FText::FromString(String(Option, TEXT("label")));
                        }
                    return FText::GetEmpty();
                })]];
            Rows->AddSlot().AutoHeight()[
                SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 3))
                + SWrapBox::Slot()[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Move marker")))
                    .IsEnabled_Lambda([this] { return CanEditMarker() && !bPlacingMarker; })
                    .OnClicked_Lambda([this] {
                        bPlacingMarker = true;
                        Status = FText::FromString(TEXT("Click the map to move your marker, or use the map centre."));
                        return FReply::Handled();
                    })]
                + SWrapBox::Slot()[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Use map centre")))
                    .IsEnabled_Lambda([this] { return CanEditMarker() && bPlacingMarker; })
                    .OnClicked_Lambda([this] {
                        if (const auto Point = Map->CentrePoint()) PlaceMarker(*Point);
                        return FReply::Handled();
                    })]];
            Rows->AddSlot().AutoHeight()[
                SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4))
                + SWrapBox::Slot()[
                    SNew(SMenuCrestButton).Text(FText::FromString(TEXT("Save marker")))
                    .IsEnabled_Lambda([this] {
                        return MarkerDraft && CanEditMarker() && !bPlacingMarker
                            && !MarkerDraft->Label.TrimStartAndEnd().IsEmpty() && !MarkerDraft->Icon.IsEmpty();
                    })
                    .OnClicked(this, &SOpenLegendPlaces::SaveMarker, EMarkerWrite::Place)]
                + SWrapBox::Slot()[
                    SNew(SMenuToggleButton).ButtonStyle(&FMenuStyle::Get().Quiet).TextStyle(&FMenuStyle::Get().ControlLabel)
                    .Text(FText::FromString(TEXT("Delete marker")))
                    .Visibility_Lambda([this] { return MarkerDraft && !MarkerDraft->bNew
                        ? EVisibility::Visible : EVisibility::Collapsed; })
                    .IsEnabled_Lambda([this] { return CanEditMarker(); })
                    .OnClicked(this, &SOpenLegendPlaces::SaveMarker, EMarkerWrite::Remove)]];
            if (MarkerDraft->NoteRevision)
            {
                AddLine(TEXT("Your note"));
                Rows->AddSlot().AutoHeight()[
                    SNew(SMultiLineEditableTextBox).Style(&FMenuStyle::Get().Field).Text(FText::FromString(MarkerDraft->Note))
                    .AutoWrapText(true)
                    .IsReadOnly_Lambda([this] { return !CanEditMarker(); })
                    .OnTextChanged_Lambda([this](const FText& Text) { if (MarkerDraft) MarkerDraft->Note = Text.ToString(); })];
                Rows->AddSlot().AutoHeight()[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Save note")))
                    .IsEnabled_Lambda([this] { return CanEditMarker(); })
                    .OnClicked(this, &SOpenLegendPlaces::SaveMarker, EMarkerWrite::Note)];
            }
        }
        Rows->AddSlot().AutoHeight()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Back to places")))
            .IsEnabled(this, &SOpenLegendPlaces::CanRead)
            .OnClicked_Lambda([this] {
                DismissMarkerDraft();
                return FReply::Handled();
            })];
    }

    FReply SaveMarker(EMarkerWrite Write)
    {
        auto* Owner = Session.Get();
        if (!Owner || !MarkerDraft || !CanEditMarker()) return FReply::Handled();
        const auto Current = Object(View(), TEXT("cartography"));
        uint64 Revision = 0;
        FString Generation;
        FString Epoch;
        if (!Current || !OpenLegendWire::ReadRevision(*Current, TEXT("revision"), Revision)
            || !Key.Epoch.Split(TEXT(":"), &Generation, &Epoch) || Generation.IsEmpty())
            return FReply::Handled();
        if (Revision != MarkerDraft->Revision)
        {
            Status = FText::FromString(TEXT("The map changed. Reopen this marker before saving."));
            return FReply::Handled();
        }

        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("worldId"), Key.World);
        Body->SetStringField(TEXT("generation"), Generation);
        const TCHAR* Route = TEXT("/api/map/marker");
        if (Write == EMarkerWrite::Note)
        {
            if (!MarkerDraft->NoteRevision) return FReply::Handled();
            Route = TEXT("/api/knowledge");
            auto Subject = MakeShared<FJsonObject>();
            Subject->SetStringField(TEXT("kind"), TEXT("map-marker"));
            Subject->SetStringField(TEXT("markerId"), MarkerDraft->Id);
            Body->SetObjectField(TEXT("subjectId"), MoveTemp(Subject));
            Body->SetStringField(TEXT("actorId"), Key.Actor);
            Body->SetNumberField(TEXT("expectedRevision"), *MarkerDraft->NoteRevision);
            Body->SetStringField(TEXT("text"), MarkerDraft->Note);
        }
        else
        {
            Body->SetStringField(TEXT("id"), MarkerDraft->Id);
            Body->SetNumberField(TEXT("expectedRevision"), MarkerDraft->Revision);
            if (Write == EMarkerWrite::Remove) Body->SetBoolField(TEXT("remove"), true);
            else
            {
                if (bPlacingMarker || !Map->Contains(MarkerDraft->Point)) return FReply::Handled();
                Body->SetStringField(TEXT("label"), MarkerDraft->Label.TrimStartAndEnd());
                Body->SetStringField(TEXT("icon"), MarkerDraft->Icon);
                Body->SetNumberField(TEXT("x"), MarkerDraft->Point.X);
                Body->SetNumberField(TEXT("z"), MarkerDraft->Point.Y);
            }
        }
        const uint64 Save = ++ReadSequence;
        ActiveRead = Save;
        MarkerReadback = Write;
        RecoveryChecks = 0;
        Started = FPlatformTime::Seconds();
        Status = FText::GetEmpty();
        if (!Owner->Send(Route, MoveTemp(Body),
            [Weak = TWeakPtr<SOpenLegendPlaces>(SharedThis(this)), Save, Before = Key, Write](int32 Code, FObject Result)
            {
                if (const auto Panel = Weak.Pin()) Panel->FinishMarker(Save, Before, Write, Code, Result);
            }))
        {
            ActiveRead = 0;
            MarkerReadback.Reset();
            Status = FText::FromString(TEXT("The change wasn't sent. Try again."));
        }
        return FReply::Handled();
    }

    void FinishMarker(uint64 Id, const FPlaceKey& Before, EMarkerWrite Write, int32 Code, const FObject& Result)
    {
        if (ActiveRead != Id) return;
        ActiveRead = 0;
        if (!bOpen || !MarkerDraft || !Before.SamePrivateRead(ReadKey(View()))) return;
        if (Code == 401 || Code == 403)
        {
            Close();
            return;
        }
        bool bAccepted = false;
        const bool bSettled = Code > 0 && Code < 500 && Result && Result->TryGetBoolField(TEXT("ok"), bAccepted);
        if (bSettled && bAccepted && Code >= 200 && Code < 300)
        {
            MarkerReadback.Reset();
            StopRecovery();
            ClearMarker();
            RenderPlaces();
            Status = FText::FromString(Write == EMarkerWrite::Remove ? TEXT("Marker deleted.")
                : Write == EMarkerWrite::Note ? TEXT("Note saved.") : TEXT("Marker saved."));
            return;
        }
        if (!bSettled || bAccepted || (Write == EMarkerWrite::Note && Code != 200))
        {
            CheckMarker();
            return;
        }
        const auto Reason = String(Result, TEXT("message"));
        MarkerReadback.Reset();
        StopRecovery();
        Status = FText::FromString(Reason.IsEmpty() ? TEXT("Could not save the change.") : Reason);
    }

    void CheckMarker()
    {
        auto* Owner = Session.Get();
        if (!Owner || !MarkerReadback || !CanRead() || !CanRecoverWrite()) return;
        ++RecoveryChecks;
        const uint64 Check = ++ReadSequence;
        ActiveRead = Check;
        Started = FPlatformTime::Seconds();
        Status = FText::FromString(TEXT("Save unconfirmed. Checking the current map."));
        if (!Owner->ReadGet(EOpenLegendRead::State, {},
            [Weak = TWeakPtr<SOpenLegendPlaces>(SharedThis(this)), Check, Before = Key](int32 Code, FObject Result)
            {
                if (const auto Panel = Weak.Pin()) Panel->FinishMarkerCheck(Check, Before, Code, Result);
            })) FinishMarkerCheck(Check, Key, 0, nullptr);
    }

    void FinishMarkerCheck(uint64 Id, const FPlaceKey& Before, int32 Code, const FObject& Result)
    {
        if (ActiveRead != Id) return;
        ActiveRead = 0;
        if (!bOpen || !MarkerDraft || !MarkerReadback || !Before.SamePrivateRead(ReadKey(View()))) return;
        if (Code == 401 || Code == 403)
        {
            Close();
            return;
        }
        const auto MapData = Object(Result, TEXT("cartography"));
        if (Code != 200 || !MapData || !Before.SamePrivateRead(ReadKey(Result)))
        {
            if (CanRecoverWrite()) ScheduleRecovery();
            else
            {
                MarkerReadback.Reset();
                Status = FText::FromString(TEXT("The save is still unconfirmed. Your edit is still here."));
            }
            return;
        }
        const auto& Draft = *MarkerDraft;
        const auto Write = *MarkerReadback;
        const auto Marker = FindMarker(MapData, Draft.Id);
        const auto Note = Object(Marker, TEXT("note"));
        FVector2D Point;
        const bool bMatches = Write == EMarkerWrite::Remove ? !Marker
            : Write == EMarkerWrite::Note ? Marker && SameWireText(String(Note, TEXT("text")), Draft.Note)
            : ReadMapPoint(Marker, Point) && Point == Draft.Point
                && SameWireText(String(Marker, TEXT("icon")), Draft.Icon)
                && SameWireText(String(Marker, TEXT("label")), Draft.Label.TrimStartAndEnd());
        MarkerReadback.Reset();
        StopRecovery();
        if (bMatches)
        {
            ClearMarker();
            RenderPlaces();
        }
        Status = FText::FromString(bMatches
            ? TEXT("The current map matches your change. Its save is still unconfirmed.")
            : TEXT("The current map differs from your change. Your edit is still here."));
    }

    void RenderInspection(const FObject& Place)
    {
        ClearEditor();
        Rows->ClearChildren();
        Scroll->ScrollToStart();
        AddLine(String(Place, TEXT("label")));
        AddLine(String(Place, TEXT("description")));
        AddLine(String(Place, TEXT("locationLabel")));
        if (const auto Reporter = String(Place, TEXT("reportedBy")); !Reporter.IsEmpty())
            AddLine(FText::Format(FText::FromString(TEXT("Reported by {0}")), FText::FromString(Reporter)).ToString());
        AddLine(String(Inspection, TEXT("moveDescription")));
        const auto Movement = Object(Inspection, TEXT("move"));
        const FString Label = String(Movement, TEXT("label"));
        AddLine(String(Movement, TEXT("reason")));
        if (!Label.IsEmpty() && Object(Movement, TEXT("command")))
        {
            const auto Add = [this](const FString& Name, TFunction<void(const FObject&)> Select) {
                Rows->AddSlot().AutoHeight()[
                    SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                    .Text(FText::FromString(Name)).IsEnabled_Lambda([this] { return CanMove(); })
                    .OnClicked_Lambda([this, Select] {
                        if (CanMove() && Key == ReadKey(View()))
                        {
                            const auto Command = Object(Object(Inspection, TEXT("move")), TEXT("command"));
                            if (Object(Command, TEXT("knownPlace"))) Select(Command);
                        }
                        return FReply::Handled();
                    })];
            };
            Add(Label, WalkTo);
            Add(TEXT("Compare routes"), Compare);
        }
        if (const FPlaceReference Reference(Place); Reference.IsUsable() && !Bool(Place, TEXT("corrected")))
        {
            Rows->AddSlot().AutoHeight()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Quiet).TextStyle(&FMenuStyle::Get().Label)
                .Text(FText::FromString(TEXT("Describe this place")))
                .Visibility_Lambda([this] { return bDescribing ? EVisibility::Collapsed : EVisibility::Visible; })
                .IsEnabled_Lambda([this] { return CanDescribe(); })
                .OnClicked_Lambda([this]
                {
                    if (!CanDescribe()) return FReply::Handled();
                    bDescribing = true;
                    return DirectionEditor ? FReply::Handled().SetUserFocus(DirectionEditor.ToSharedRef())
                        : FReply::Handled();
                })];
            Rows->AddSlot().AutoHeight().Padding(0, 4)[SNew(SVerticalBox)
                .Visibility_Lambda([this] { return bDescribing ? EVisibility::Visible : EVisibility::Collapsed; })
                + SVerticalBox::Slot().AutoHeight()[
                    SAssignNew(DirectionEditor, SMultiLineEditableTextBox).Style(&FMenuStyle::Get().Field)
                    .OnTextChanged_Lambda([this](const FText&) { ClearDirectionPreview(); })
                    .HintText(FText::FromString(TEXT("Directions to this place")))
                    .AccessibleText(FText::FromString(TEXT("Directions to this place")))
                    .AutoWrapText(true)]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).Text_Lambda([this]{return FText::FromString(DirectionDisclosure.IsEmpty()
                        ? FString(TEXT("Use up to 160 characters. Anyone within earshot can hear you.")) : DirectionDisclosure);}).AutoWrapText(true)]
                + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Primary).TextStyle(&FMenuStyle::Get().Label)
                        .Text_Lambda([this]{return FText::FromString(DirectionProof.IsEmpty()?TEXT("Review directions"):TEXT("Say directions"));})
                        .IsEnabled_Lambda([this]
                        {
                            if (bCheckingDirections || !CanDescribe() || !DirectionEditor
                                || (!DirectionProof.IsEmpty() && !CanSubmit())) return false;
                            const auto Words = DirectionEditor->GetText().ToString().TrimStartAndEnd();
                            return !Words.IsEmpty() && Words.Len() <= 160;
                        })
                        .OnClicked_Lambda([this, Reference]
                        {
                            if (!CanDescribe() || !DirectionEditor || FPlaceReference(Object(Inspection, TEXT("place"))) != Reference)
                                return FReply::Handled();
                            const auto Text = DirectionEditor->GetText().ToString().TrimStartAndEnd();
                            if (Text.IsEmpty() || Text.Len() > 160) return FReply::Handled();
                            if (DirectionProof.IsEmpty())
                            {
                                if (!Session.IsValid()) return FReply::Handled();
                                auto Body = MakeShared<FJsonObject>();
                                Body->SetStringField(TEXT("text"), Text);
                                Body->SetStringField(TEXT("volume"), TEXT("normal"));
                                Body->SetBoolField(TEXT("reply"), false);
                                Body->SetObjectField(TEXT("knownPlace"), Reference.Body());
                                Body->SetArrayField(TEXT("directionsSpan"), {MakeShared<FJsonValueNumber>(0),MakeShared<FJsonValueNumber>(Text.Len())});
                                const uint64 Draft = ++DirectionDraft;
                                DirectionDisclosure = TEXT("Checking directions…");
                                bCheckingDirections = Session->Read(EOpenLegendRead::SpeechPreview, Body,
                                    [Weak=TWeakPtr<SOpenLegendPlaces>(SharedThis(this)),Draft,Reference](int32 Code,FObject Reply) {
                                        auto Self=Weak.Pin();
                                        if (!Self || Self->DirectionDraft!=Draft || !Self->bDescribing ||
                                            FPlaceReference(Object(Self->Inspection,TEXT("place")))!=Reference) return;
                                        Self->bCheckingDirections = false;
                                        Self->DirectionProof = Code == 200 ? String(Reply, TEXT("proof")) : FString();
                                        Self->DirectionDisclosure=Self->DirectionProof.IsEmpty()
                                            ? FString(TEXT("Could not check these directions.")) :
                                            MapDisclosurePreview(Reply)+TEXT(" You will also give the exact location.");
                                    });
                                if (!bCheckingDirections) DirectionDisclosure = TEXT("Could not check these directions.");
                                return FReply::Handled();
                            }
                            if (!CanSubmit()) return FReply::Handled();
                            auto Span = MakeShared<FJsonObject>();
                            Span->SetNumberField(TEXT("start"), 0);
                            Span->SetNumberField(TEXT("end"), Text.Len());
                            auto Command = MakeShared<FJsonObject>();
                            Command->SetStringField(TEXT("type"), TEXT("say"));
                            Command->SetStringField(TEXT("text"), Text);
                            Command->SetStringField(TEXT("volume"), TEXT("normal"));
                            Command->SetStringField(TEXT("mapProof"), DirectionProof);
                            Command->SetObjectField(TEXT("knownPlace"), Reference.Body());
                            Command->SetObjectField(TEXT("directionsSpan"), Span);
                            Submit(Command);
                            ClearDirectionPreview();
                            return FReply::Handled();
                        })]
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Quiet).TextStyle(&FMenuStyle::Get().Label)
                        .Text(FText::FromString(TEXT("Cancel")))
                        .OnClicked_Lambda([this] { bDescribing = false; ClearDirectionPreview(); return FReply::Handled(); })]]];
        }
        BuildNoteEditor(FPlaceReference(Place));
        Rows->AddSlot().AutoHeight()[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Back to places")))
            .IsEnabled(this, &SOpenLegendPlaces::CanNavigate)
            .OnClicked_Lambda([this]
            {
                if (CanNavigate()) RenderPlaces();
                return FReply::Handled();
            })];
    }

    bool CanDescribe() const
    {
        const auto Current = View();
        return CanRead() && Key == ReadKey(Current) && CanSubmit
            && Bool(Object(Current, TEXT("access")), TEXT("controlling"))
            && !Bool(Object(Current, TEXT("clock")), TEXT("paused"));
    }

    void ClearDirectionPreview()
    {
        ++DirectionDraft;
        bCheckingDirections = false;
        DirectionProof.Reset();
        DirectionDisclosure.Reset();
    }

    void ClearEditor()
    {
        bDescribing = false;
        ClearDirectionPreview();
        DirectionEditor.Reset();
        NoteEditor.Reset();
        NoteRevision.Reset();
        NoteBaseText.Reset();
        bNoteDirty = bStaleDraft = false;
    }

    bool CanEditNote() const
    {
        const auto Current = View();
        uint64 NoteCharacters = 0;
        const auto MapData = Object(Current, TEXT("cartography"));
        return !PlacesGeneration.IsEmpty() && NoteRevision.IsSet() && !PendingNote && !bStaleDraft
            && Bool(Object(Current, TEXT("access")), TEXT("controlling"))
            && MapData && OpenLegendWire::ReadRevision(*MapData, TEXT("noteCharacters"), NoteCharacters);
    }

    void BuildNoteEditor(const FPlaceReference& Selection)
    {
        // The list owns the private note; inspection separately establishes
        // that this exact source is usable. Never infer a new empty note.
        const auto* Base = Places.FindByPredicate([&Selection](const FObject& Row)
        {
            return FPlaceReference(Row) == Selection;
        });
        const auto Note = Base ? Object(*Base, TEXT("note")) : nullptr;
        uint64 Revision = 0;
        if (!Note || !Note->TryGetStringField(TEXT("text"), NoteBaseText)
            || !OpenLegendWire::ReadRevision(*Note, TEXT("revision"), Revision)) return;
        NoteRevision = Revision;
        const bool bResumeDraft = RestoredNote && SameWireText(RestoredNote->Place.Id, Selection.Id)
            && SameWireText(RestoredNote->Place.Source, Selection.Source);
        if (!CanEditNote())
        {
            AddLine(NoteBaseText);
            return;
        }
        AddLine(TEXT("Your note"));
        Rows->AddSlot().AutoHeight()[
            SAssignNew(NoteEditor, SMultiLineEditableTextBox).Style(&FMenuStyle::Get().Field)
            .Text(FText::FromString(NoteBaseText))
            .AutoWrapText(true)
            .IsReadOnly_Lambda([this] { return !CanRead() || (!CanEditNote() && !bStaleDraft); })
            .OnTextChanged_Lambda([this](const FText& Text) {
                bNoteDirty = !NoteBaseText.Equals(Text.ToString(), ESearchCase::CaseSensitive);
            })];
        if (bResumeDraft)
        {
            NoteEditor->SetText(FText::FromString(RestoredNote->Text));
            bNoteDirty = !SameWireText(NoteBaseText, RestoredNote->Text);
            bStaleDraft = bNoteDirty && !SameWireText(NoteBaseText, RestoredNote->BaseText);
            if (bStaleDraft) AddLine(TEXT("Current note: ") + NoteBaseText);
            RestoredNote.Reset();
        }
        Rows->AddSlot().AutoHeight()[
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Save note")))
                .IsEnabled_Lambda([this] { return bNoteDirty && CanRead() && CanEditNote() && !PendingNote; })
                .OnClicked(this, &SOpenLegendPlaces::SaveNote)]
            + SHorizontalBox::Slot().AutoWidth()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Quiet).TextStyle(&FMenuStyle::Get().Label)
                .Text(FText::FromString(TEXT("Keep my edit")))
                .Visibility_Lambda([this] { return bStaleDraft ? EVisibility::Visible : EVisibility::Collapsed; })
                .OnClicked_Lambda([this] { bStaleDraft = false; return FReply::Handled(); })]
            + SHorizontalBox::Slot().AutoWidth()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Discard changes")))
                .IsEnabled_Lambda([this] { return bNoteDirty && CanRead(); })
                .OnClicked_Lambda([this]
                {
                    if (CanRead() && NoteEditor)
                    {
                        PendingNote.Reset();
                        StopRecovery();
                        NoteEditor->SetText(FText::FromString(NoteBaseText));
                        bNoteDirty = bStaleDraft = false;
                        Status = FText::GetEmpty();
                        OnViewChanged();
                    }
                    return FReply::Handled();
                })]];
    }

    FReply SaveNote()
    {
        auto* Owner = Session.Get();
        const FPlaceReference Selection(Object(Inspection, TEXT("place")));
        if (!Owner || !Selection.IsUsable() || !NoteEditor || !bNoteDirty || PendingNote || !CanRead()
            || !CanEditNote() || Key != ReadKey(View())) return FReply::Handled();
        const auto Text = NoteEditor->GetText().ToString();
        auto Request = MakeShared<FJsonObject>();
        Request->SetStringField(TEXT("actorId"), Key.Actor);
        Request->SetStringField(TEXT("worldId"), Key.World);
        Request->SetStringField(TEXT("generation"), PlacesGeneration);
        auto Subject = MakeShared<FJsonObject>();
        Subject->SetStringField(TEXT("kind"), TEXT("place"));
        Subject->SetStringField(TEXT("placeId"), Selection.Id);
        Request->SetObjectField(TEXT("subjectId"), MoveTemp(Subject));
        Request->SetObjectField(TEXT("place"), Selection.Body());
        Request->SetNumberField(TEXT("expectedRevision"), *NoteRevision);
        Request->SetStringField(TEXT("text"), Text);
        PendingNote.Emplace(FPlaceNoteCheck{Selection, PageStart, Query, PlacesGeneration, Text, NoteBaseText, *NoteRevision});
        RecoveryChecks = 0;
        const uint64 Save = ++ReadSequence;
        ActiveRead = Save;
        Started = FPlatformTime::Seconds();
        Status = FText::GetEmpty();
        const bool bSent = Owner->Send(TEXT("/api/knowledge"), MoveTemp(Request),
            [Weak = TWeakPtr<SOpenLegendPlaces>(SharedThis(this)), Save, Before = Key](int32 Code, FObject Result)
            {
                if (const auto Panel = Weak.Pin())
                    Panel->FinishNoteSave(Save, Before, Code, Result);
            });
        if (!bSent)
        {
            ActiveRead = 0;
            PendingNote.Reset();
            Status = FText::FromString(TEXT("The note wasn't sent. Try saving again."));
        }
        return FReply::Handled();
    }

    void FinishNoteSave(uint64 Id, const FPlaceKey& Before, int32 Code, const FObject& Result)
    {
        if (ActiveRead != Id) return;
        ActiveRead = 0;
        if (!bOpen || !PendingNote || !Key.SamePrivateRead(Before) || Key != ReadKey(View())) return;
        if (Code == 401 || Code == 403)
        {
            Close();
            return;
        }
        if (Code == 200 && !Bool(Result, TEXT("ok")) && Result
            && Result->HasTypedField<EJson::Boolean>(TEXT("ok")) && NoteEditor && bNoteDirty && Before == Key)
        {
            PendingNote.Reset();
            Status = FText::FromString(String(Result, TEXT("message")));
            return;
        }
        CheckNote();
    }

    void CheckNote()
    {
        auto* Owner = Session.Get();
        if (!Owner || !PendingNote || !CanRead() || !CanRecoverWrite()) return;
        ++RecoveryChecks;
        auto Request = MakeShared<FJsonObject>();
        if (!PendingNote->Query.IsEmpty()) Request->SetStringField(TEXT("query"), PendingNote->Query);
        if (!PendingNote->PageStart.IsEmpty()) Request->SetStringField(TEXT("cursor"), PendingNote->PageStart);
        const uint64 Check = ++ReadSequence;
        ActiveRead = Check;
        Started = FPlatformTime::Seconds();
        Status = FText::GetEmpty();
        const bool bSent = Owner->Read(EOpenLegendRead::KnownPlaces, MoveTemp(Request),
            [Weak = TWeakPtr<SOpenLegendPlaces>(SharedThis(this)), Check, Before = Key](int32 Code, FObject Result)
            {
                if (const auto Panel = Weak.Pin()) Panel->FinishNoteCheck(Check, Before, Code, Result);
            });
        if (!bSent)
        {
            ActiveRead = 0;
            Status = FText::FromString(TEXT("The current note is unavailable."));
            ScheduleRecovery();
        }
    }

    void FinishNoteCheck(uint64 Id, const FPlaceKey& Before, int32 Code, const FObject& Result)
    {
        if (ActiveRead != Id) return;
        ActiveRead = 0;
        if (!bOpen || !PendingNote || !Key.SamePrivateRead(Before) || Key != ReadKey(View())) return;
        if (Before != Key)
        {
            Status = FText::GetEmpty();
            ScheduleRecovery();
            return;
        }
        if (Code == 401 || Code == 403)
        {
            Close();
            return;
        }
        if (Code == 200 && Bool(Result, TEXT("ok"))
            && String(Result, TEXT("worldId")).Equals(Key.World, ESearchCase::CaseSensitive))
        {
            const FString RequestedPage = PendingNote->PageStart;
            bRefreshPlaces = false;
            for (const auto& Value : Array(Result, TEXT("entries")))
            {
                const auto Place = Record(Value);
                const FPlaceReference Current(Place);
                if (!Current.IsUsable() || !SameWireText(Current.Id, PendingNote->Place.Id)
                    || !SameWireText(Current.Source, PendingNote->Place.Source)) continue;
                const auto Note = Object(Place, TEXT("note"));
                uint64 Revision = 0;
                FString Text;
                if (!Note || !Note->TryGetStringField(TEXT("text"), Text)
                    || !OpenLegendWire::ReadRevision(*Note, TEXT("revision"), Revision)) break;
                if (!SameWireText(Text, PendingNote->Text))
                {
                    RestoredNote = MoveTemp(PendingNote);
                    RestoredNote->Place = Current;
                }
                PendingNote.Reset();
                StopRecovery();
                UsePlacePage(Result, Array(Result, TEXT("entries")), RequestedPage);
                bNoteDirty = false;
                Inspect(Current);
                return;
            }
            // A permitted current page can no longer contain the original
            // source. It cannot prove failure; show that state without replay.
            RestoredNote = MoveTemp(PendingNote);
            PendingNote.Reset();
            StopRecovery();
            UsePlacePage(Result, Array(Result, TEXT("entries")), RequestedPage);
            Status = FText::FromString(TEXT("The original note is no longer on this page. Its save remains unconfirmed."));
            return;
        }
        Status = FText::FromString(TEXT("The current note is unavailable."));
        ScheduleRecovery();
    }

    void StopRecovery()
    {
        if (const auto Timer = RecoveryTimer.Pin()) UnRegisterActiveTimer(Timer.ToSharedRef());
        RecoveryTimer.Reset();
    }

    bool CanRecoverWrite() const { return RecoveryChecks < 2; }

    // Current-state observation only. No timer exists during ordinary map use,
    // and neither read can repeat the uncertain write.
    void ScheduleRecovery()
    {
        if (!bOpen || !CanRecoverWrite() || (!PendingNote && !MarkerReadback) || !Key.IsUsable()
            || Key != ReadKey(View()) || RecoveryTimer.IsValid()) return;
        RecoveryTimer = RegisterActiveTimer(1.5f, FWidgetActiveTimerDelegate::CreateLambda(
            [Weak = TWeakPtr<SOpenLegendPlaces>(SharedThis(this))](double, float)
            {
                if (const auto Self = Weak.Pin())
                {
                    Self->RecoveryTimer.Reset();
                    if (Self->CanRead())
                    {
                        if (Self->MarkerReadback) Self->CheckMarker();
                        else if (Self->PendingNote) Self->CheckNote();
                    }
                    else Self->ScheduleRecovery();
                }
                return EActiveTimerReturnType::Stop;
            }));
    }

    bool CanUsePlot() const
    {
        return Map && CanNavigate() && Map->SelectedPlotKey()
            && Bool(Object(View(), TEXT("access")), TEXT("controlling"))
            && !Bool(Object(View(), TEXT("clock")), TEXT("paused"));
    }
    FReply UsePlot(const TFunction<void(const FObject&)>& Select)
    {
        if (CanUsePlot())
            if (const auto Command = Map->PlotWalk()) Select(Command);
        return FReply::Handled();
    }

    bool CanMove() const
    {
        return CanNavigate() && !Bool(Object(View(), TEXT("clock")), TEXT("paused"))
            && Bool(Object(Inspection, TEXT("move")), TEXT("enabled"))
            && Bool(Object(View(), TEXT("access")), TEXT("controlling")) && WalkTo;
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    TSharedPtr<FInitialKnownPlaces> InitialPlaces;
    FDelegateHandle ViewChanged;
    TFunction<void()> OnOpen;
    TFunction<bool()> CanSubmit;
    TFunction<void(TSharedPtr<FJsonObject>)> Submit;
    TFunction<void(const FObject&)> WalkTo, Compare;
    TSharedPtr<SOpenLegendMap> Map;
    TSharedPtr<SEditableTextBox> Search;
    TSharedPtr<SMultiLineEditableTextBox> NoteEditor, DirectionEditor;
    TSharedPtr<SVerticalBox> Rows;
    TSharedPtr<SMenuReadRegion> ReadRegion;
    TSharedPtr<SScrollBox> Scroll;
    FText Status;
    FPlaceKey Key;
    FString Cursor, Query, PageStart, PlacesGeneration, NoteBaseText;
    TOptional<uint64> NoteRevision;
    TOptional<FPlaceNoteCheck> PendingNote, RestoredNote;
    bool bRefreshPlaces = false;
    TArray<FObject> Places;
    FObject Inspection, Cartography;
    TOptional<FMarkerDraft> MarkerDraft;
    TOptional<EMarkerWrite> MarkerReadback;
    TArray<TSharedPtr<FJsonValue>> MarkerIcons;
    TArray<FObject> PinRows;
    bool bPlacingMarker = false;
    uint64 PageGeneration = 0, ReadSequence = 0, ActiveRead = 0;
    double Started = 0;
    TWeakPtr<FActiveTimerHandle> RecoveryTimer;
    int32 RecoveryChecks = 0;
    bool bAwaitingView = false;
    FString DirectionProof, DirectionDisclosure;
    uint64 DirectionDraft = 0;
    bool bCheckingDirections = false;
    bool bOpen = false, bReadingPlaces = false, bNoteDirty = false, bStaleDraft = false, bDescribing = false;
};
}

TSharedRef<SWidget> MakeOpenLegendPlaces(
    UOpenLegendSession& Session,
    TSharedRef<FInitialKnownPlaces> InitialPlaces,
    TFunction<void()> OnOpen,
    TFunction<bool()> CanSubmitCommand,
    TFunction<void(TSharedPtr<FJsonObject>)> SubmitCommand,
    TFunction<void(const TSharedPtr<const FJsonObject>&)> WalkTo,
    TFunction<void(const TSharedPtr<const FJsonObject>&)> Compare)
{
    return SNew(SOpenLegendPlaces).Session(&Session).InitialPlaces(InitialPlaces)
        .OnOpen(MoveTemp(OnOpen)).CanSubmitCommand(MoveTemp(CanSubmitCommand)).SubmitCommand(MoveTemp(SubmitCommand)).WalkTo(MoveTemp(WalkTo)).Compare(MoveTemp(Compare));
}


void FocusOpenLegendReport(SWidget& Widget, const TSharedPtr<const FJsonObject>& Report)
{
    static_cast<SOpenLegendPlaces&>(Widget).FocusReport(Report);
}

bool SetOpenLegendPlacesOpen(SWidget& Widget, bool bOpen, bool bMap)
{
    return static_cast<SOpenLegendPlaces&>(Widget).SetOpen(bOpen, bMap);
}

bool DismissOpenLegendPlacesLayer(SWidget& Widget)
{
    return static_cast<SOpenLegendPlaces&>(Widget).DismissMarkerDraft();
}
