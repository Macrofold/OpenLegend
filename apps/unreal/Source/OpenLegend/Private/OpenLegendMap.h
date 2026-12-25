#pragma once

#include "OpenLegendJson.h"
#include "Styling/SlateBrush.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/SLeafWidget.h"

struct FStreamableHandle;
class UOpenLegendSession;

namespace OpenLegend
{
FString AreaLabel(const FObject& Key);
FString MapDisclosurePreview(const FObject& Response);
FString EventWithMapReports(const FObject& Event);
FString MapMarkerIcon(const FObject& Cartography, const FObject& Marker);
bool ReadMapPoint(const FObject& Record, FVector2D& Point);

// The minimap reads this page on entry. The main map can reuse that exact
// unfiltered page within the same disclosure and place revision.
struct FInitialKnownPlaces
{
    FString Scope, Epoch, Revision;
    FObject Page;

    bool Matches(const FObject& View) const;
};

struct FMapPin
{
    FVector2D Point;
    bool bMarker;
    FString Label, Icon;
    FVector2D LabelSize = FVector2D::ZeroVector;

    FMapPin(FVector2D InPoint, bool bInMarker, FString InLabel = {}, FString InIcon = {})
        : Point(InPoint), bMarker(bInMarker), Label(MoveTemp(InLabel)), Icon(MoveTemp(InIcon)) {}

};

class SOpenLegendMap final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendMap) : _Minimap(false) {}
        SLATE_ARGUMENT(bool, Minimap)
        SLATE_ARGUMENT(TFunction<void(FVector2D, int32)>, Select)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);
    void SetView(const FObject& View, UOpenLegendSession* Owner = nullptr);
    FString InspectPlot() const;
    FObject SelectedPlotKey() const;
    void FocusReport(const FObject& Report);
    void PickPlot(FVector2D Point);
    void StepPlot(int32 Step);
    bool HasPlots() const { return !Plots.IsEmpty(); }
    FObject PlotWalk() const;
    void ResetView();
    void SetPins(TArray<FMapPin> Next);
    void AppendMinimapPlaces(TArray<FMapPin> NewPlaces);
    void SetMinimapMarkers(TArray<FMapPin> Markers);
    void SetMinimapNight(bool bNight);
    void SetDraft(TOptional<FVector2D> Point);
    void Focus(FVector2D Point);
    void ZoomBy(double Factor);
    bool HasBounds() const { return bValidBounds; }
    bool Contains(FVector2D Point) const;
    TOptional<FVector2D> CentrePoint() const;

private:
    FVector2D ComputeDesiredSize(float LayoutScaleMultiplier) const override;
    int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Culling,
        FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;
    bool SupportsKeyboardFocus() const override { return true; }
    FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
    FReply OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event) override;
    FReply OnMouseButtonUp(const FGeometry& Geometry, const FPointerEvent& Event) override;
    FReply OnMouseMove(const FGeometry& Geometry, const FPointerEvent& Event) override;
    FReply OnMouseWheel(const FGeometry& Geometry, const FPointerEvent& Event) override;
    void OnMouseCaptureLost(const FCaptureLostEvent& Event) override;

    // Returns whether the map's coordinate bounds changed.
    bool UpdateArt(const FObject& Art, const FObject& Release);
    bool UpdateTerrainPicture(const FObject& View, bool bBoundsChanged);
    FBox2d PictureUV(FVector2D First, FVector2D Last) const;
    void FinishTextureLoad();
    void FinishPortraitLoad();
    FVector2D PictureSize(FVector2D Viewport) const;
    FVector2D MinimapWindow() const;
    FVector2D Normalized(FVector2D Point) const;
    void PanTo(FVector2D Point, bool bForceRefresh = false);

    void ReadPlots(const FString& Cursor = {});
    void RefreshPlots(bool bForce = false);
    void UpdateSelection();
    TWeakObjectPtr<UOpenLegendSession> PlotSession;
    FString PlotScope, PlotEpoch, PlotRevision, PlotLevel;
    FObject SelectedReport, SelectedPlot;
    TArray<FObject> Plots, IncomingPlots;
    TOptional<FVector2D> SelectedPoint;
    FVector2D PlotMin = FVector2D::ZeroVector, PlotMax = FVector2D::ZeroVector;
    uint64 PlotRequest = 0;
    bool bReadingPlots = false, bRefreshPlots = false;
    double PlotTime = 0.;
    TFunction<void(FVector2D, int32)> Select;
    FObject LastArt, LastRelease, LastPortrait;
    FString MapFile, MapTexture, PortraitPath;
    TSharedPtr<FStreamableHandle> TextureHandle, PortraitHandle;
    FSlateBrush Portrait;
    FSlateBrush Picture;
    FObject LastTerrainMap;
    TStrongObjectPtr<UObject> TerrainPicture;
    FVector2D TerrainUVOrigin = FVector2D::ZeroVector, TerrainUVScale = FVector2D::ZeroVector;
    TArray<FMapPin> Pins, MinimapMarkers;
    TOptional<FVector2D> Player, Draft, DragStart;
    FVector2D Min = FVector2D::ZeroVector, Max = FVector2D::ZeroVector, Center = FVector2D(0.5, 0.5), StartCenter;
    double Zoom = 1.0, Heading = 0.0;
    bool bValidBounds = false, bDragged = false, bMini = false, bMinimapNight = false;
};
}
