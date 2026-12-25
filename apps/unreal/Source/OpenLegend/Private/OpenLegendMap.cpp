#include "OpenLegendMap.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendArt.h"
#include "OpenLegendMenuStyle.h"
#include "Framework/Application/SlateApplication.h"
#include "Fonts/FontMeasure.h"
#include "Rendering/SlateRenderer.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Brushes/SlateImageBrush.h"
#include "Misc/Paths.h"

#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/Texture2D.h"
#include "Input/Events.h"
#include "Input/Reply.h"
#include "Misc/ConfigCacheIni.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateStyle.h"
#include "TextureResource.h"

namespace
{
constexpr double MapPinRadius = 12.;
constexpr double MapPinHitRadius = MapPinRadius + 2.;

FSlateRect MarkerBounds(FVector2D Center, double Radius)
{
    const FVector2D Half(Radius, Radius);
    return FSlateRect(Center - Half, Center + Half);
}

// Bucket by screen row to avoid testing names against distant pins on each
// paint. The exact rectangle check still determines what can be drawn.
class FMapLabelSpace
{
public:
    void Add(const FSlateRect& Rect)
    {
        for (int32 Band = Row(Rect.Top); Band <= Row(Rect.Bottom); ++Band)
            Bands.FindOrAdd(Band).Add(Rect);
    }

    bool Intersects(const FSlateRect& Rect) const
    {
        for (int32 Band = Row(Rect.Top); Band <= Row(Rect.Bottom); ++Band)
            if (const auto* Items = Bands.Find(Band); Items && Items->ContainsByPredicate([&](const FSlateRect& Other)
                { return FSlateRect::DoRectanglesIntersect(Rect, Other); })) return true;
        return false;
    }

private:
    static int32 Row(float Top) { return FMath::FloorToInt(Top / 32.f); }
    TMap<int32, TArray<FSlateRect, TInlineAllocator<8>>, TInlineSetAllocator<16>> Bands;
};

// Prepare one shared texture from the immutable public terrain grid. The
// widgets hold it while in use, and the cache adds no lifetime of its own.
UTexture2D* BuildTerrainPicture(const OpenLegend::FObject& PublicMap, int32 Width, int32 Depth)
{
    using namespace OpenLegend;
    static TWeakPtr<const FJsonObject> CachedMap;
    static TWeakObjectPtr<UTexture2D> CachedPicture;
    if (PublicMap == CachedMap.Pin() && CachedPicture.IsValid()) return CachedPicture.Get();

    const auto Definitions = Object(PublicMap, TEXT("terrain"));
    const auto& Rows = Array(PublicMap, TEXT("tiles"));
    if (!Definitions || Rows.Num() != Depth) return nullptr;

    const FLinearColor Paper = FLinearColor::FromSRGBColor(FColor(232, 213, 171));
    TMap<FString, FLinearColor> Palette;
    for (const auto& Entry : Definitions->Values)
    {
        const auto Definition = Record(Entry.Value);
        const auto Presentation = Object(Definition, TEXT("presentation"));
        const auto Color = String(Presentation, TEXT("color"));
        const auto Style = String(Presentation, TEXT("style"));
        const auto Ink = FLinearColor::FromSRGBColor(Color.Len() == 7 && Color[0] == TEXT('#')
            ? FColor::FromHex(Color) : FColor(151, 130, 92));
        FLinearColor Pigment;
        if (Style == TEXT("liquid"))
            Pigment = FMath::Lerp(Paper, Ink, .81f);
        else if (Object(Definition, TEXT("solid")))
            Pigment = FMath::Lerp(Paper, Ink * FLinearColor(.78f, .61f, .49f), .84f);
        else if (Style == TEXT("earth"))
            Pigment = FMath::Lerp(Paper, Ink * FLinearColor(.84f, .80f, .73f), .82f);
        else
        {
            const float Density = FMath::GetMappedRangeValueClamped(
                FVector2f(.06f, .21f), FVector2f(.82f, .46f), Ink.GetLuminance());
            Pigment = FMath::Lerp(Paper, Ink, Density);
        }
        Palette.Add(FString(Entry.Key.ToView()), Pigment);
    }

    // Leave a plain margin around known ground. At the widest minimap zoom it
    // can show half a window past the map edge and still centre on the player.
    const int32 Margin = FMath::Min(Width, Depth) / 2 + 1;
    const int32 Columns = Width + 2 * Margin, TextureRows = Depth + 2 * Margin;
    TArray<FColor> Pixels;
    Pixels.Init(FColor(186, 160, 116), Columns * TextureRows);
    for (int32 Z = 0; Z < Depth; ++Z)
    {
        if (!Rows[Z] || Rows[Z]->Type != EJson::Array) return nullptr;
        const auto& Row = Rows[Z]->AsArray();
        if (Row.Num() != Width) return nullptr;
        for (int32 X = 0; X < Width; ++X)
        {
            if (!Row[X] || Row[X]->Type != EJson::String) return nullptr;
            const auto* Pigment = Palette.Find(Row[X]->AsString());
            if (!Pigment) return nullptr;
            const FVector2D Sample(X, Z);
            const float Grain = 1.f + .07f * FMath::PerlinNoise2D(Sample * .17 + FVector2D(3.7, 8.4))
                + .045f * FMath::PerlinNoise2D(Sample * .58);
            auto Pixel = (*Pigment * Grain).ToFColor(true);
            Pixel.A = 255;
            Pixels[(Z + Margin) * Columns + X + Margin] = Pixel;
        }
    }

    auto* Texture = UTexture2D::CreateTransient(Columns, TextureRows, PF_B8G8R8A8);
    if (!Texture) return nullptr;
    Texture->AddressX = TA_Clamp;
    Texture->AddressY = TA_Clamp;
    Texture->Filter = TF_Bilinear;
    Texture->SRGB = true;
    auto& Mip = Texture->GetPlatformData()->Mips[0];
    FMemory::Memcpy(Mip.BulkData.Lock(LOCK_READ_WRITE), Pixels.GetData(), Pixels.Num() * sizeof(FColor));
    Mip.BulkData.Unlock();
    Texture->UpdateResource();
    CachedMap = PublicMap;
    CachedPicture = Texture;
    return Texture;
}
}

namespace OpenLegend
{
FString AreaLabel(const FObject& Key)
{
    return FString::Printf(TEXT("%s (%.0f, %.0f)"), *String(Key,TEXT("level")),
        NumberOr(Key,TEXT("x"),0)+1,NumberOr(Key,TEXT("z"),0)+1);
}

FString MapDisclosurePreview(const FObject& Response)
{
    TArray<FString> Areas;
    for (const auto& Value : Array(Response, TEXT("mentions")))
        Areas.AddUnique(AreaLabel(Object(Record(Value), TEXT("key"))));
    return Areas.IsEmpty() ? FString() :
        TEXT("Anyone who understands these words can learn the layout of ") + FString::Join(Areas,TEXT(", ")) + TEXT(".");
}

FString EventWithMapReports(const FObject& Event)
{
    const auto Presentation = Object(Event, TEXT("speechPresentation"));
    FString Text = String(Presentation, TEXT("personalText"));
    FString Speaker = String(Presentation, TEXT("speakerLabel"));
    if (Speaker.IsEmpty()) Speaker = TEXT("Someone");
    if (Text.IsEmpty()) Text = String(Event,TEXT("text"));
    for (const auto& Value : Array(Event,TEXT("mapReports")))
    {
        const auto Row=Record(Value);
        const auto Outcome=String(Row,TEXT("outcome"));
        FString Label=String(Row,TEXT("label"));
        if (Label.IsEmpty()) Label=AreaLabel(Object(Row,TEXT("key")));
        if (Outcome == TEXT("shared"))
            Text += TEXT("\nYou described the area around ") + Label + TEXT(".");
        else
        {
            Text += TEXT("\n") + Speaker;
            if (Outcome == TEXT("older"))
                Text += TEXT(" described an older layout near ") + Label + TEXT(".");
            else if (Outcome == TEXT("contradicted"))
                Text += TEXT(" described a different layout from what you saw near ") + Label + TEXT(".");
            else if (Outcome == TEXT("confirmed"))
                Text += TEXT(" confirmed the layout near ") + Label + TEXT(".");
            else if (Outcome == TEXT("repeated"))
                Text += TEXT(" repeated directions you already knew near ") + Label + TEXT(".");
            else if (Outcome == TEXT("replaced"))
                Text += TEXT(" gave you a newer map of ") + Label + TEXT(".");
            else Text += TEXT(" shared map information near ") + Label + TEXT(".");
        }
    }
    return Text;
}

bool FInitialKnownPlaces::Matches(const FObject& View) const
{
    return Page && !Scope.IsEmpty()
        && SameWireText(Scope, String(Object(View, TEXT("access")), TEXT("scope")))
        && SameWireText(Epoch, String(View, TEXT("historyEpoch")))
        && SameWireText(Revision, String(Object(View, TEXT("cartography")), TEXT("placesRevision")))
        && SameWireText(String(Page, TEXT("worldId")), String(View, TEXT("worldId")));
}

FString MapMarkerIcon(const FObject& Cartography, const FObject& Marker)
{
    const auto Id = String(Marker, TEXT("icon"));
    for (const auto& Value : Array(Cartography, TEXT("markerIcons")))
    {
        const auto Option = Record(Value);
        if (!SameWireText(Id, String(Option, TEXT("id")))) continue;
        const auto Icon = String(Option, TEXT("icon"));
        if (!Icon.IsEmpty()) return Icon.Replace(TEXT("."), TEXT("-"));
        break;
    }
    return TEXT("ui-map-marker");
}

bool ReadMapPoint(const FObject& Record, FVector2D& Point)
{
    return Number(Record, TEXT("x"), Point.X) && Number(Record, TEXT("z"), Point.Y);
}

void SOpenLegendMap::Construct(const FArguments& Args)
{
    Select = Args._Select;
    bMini = Args._Minimap;
    Zoom = bMini ? 2.0 : 1.0;
    const TCHAR* Section = TEXT("OpenLegend.Art");
    if (GConfig)
    {
        GConfig->GetString(Section, TEXT("MapFile"), MapFile, GGameIni);
        GConfig->GetString(Section, TEXT("MapTexture"), MapTexture, GGameIni);
    }
}

void SOpenLegendMap::SetView(const FObject& View, UOpenLegendSession* Owner)
{
    const auto Art = Object(Object(View, TEXT("cartography")), TEXT("art"));
    const auto Release = Object(View, TEXT("presentationRelease"));
    const bool bArtChanged = Art != LastArt || Release != LastRelease;
    const bool bBoundsChanged = bArtChanged && UpdateArt(Art, Release);
    const bool bTerrainChanged = UpdateTerrainPicture(View, bBoundsChanged);
    const auto Self = Object(View, TEXT("player"));
    const auto ArtPortrait = Object(Self, TEXT("portrait"));
    if (!bMini && (ArtPortrait != LastPortrait || bArtChanged))
    {
        LastPortrait = ArtPortrait;
        const auto Path = InstalledIllustrationPath(String(ArtPortrait, TEXT("path")), Release);
        if (PortraitPath != Path)
        {
            if (PortraitHandle) PortraitHandle->CancelHandle();
            PortraitHandle.Reset();
            Portrait.SetResourceObject(nullptr);
            PortraitPath = Path;
            if (!Path.IsEmpty()) PortraitHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
                FSoftObjectPath(Path), FStreamableDelegate::CreateSP(SharedThis(this), &SOpenLegendMap::FinishPortraitLoad));
        }
    }
    FVector2D Point;
    TOptional<FVector2D> Next;
    if (ReadMapPoint(Object(Self, TEXT("position")), Point)) Next = Point;
    const double NextHeading = NumberOr(Self, TEXT("heading"), 0.0);
    if (bArtChanged || bTerrainChanged || Next != Player || NextHeading != Heading)
    {
        Player = Next;
        Heading = NextHeading;
        Invalidate(EInvalidateWidgetReason::Paint);
    }
    PlotTime = NumberOr(Object(View, TEXT("clock")), TEXT("seconds"), PlotTime);
    const auto Scope = String(Object(View, TEXT("access")), TEXT("scope"));
    const auto Epoch = String(View, TEXT("historyEpoch"));
    const auto Revision = String(Object(View, TEXT("cartography")), TEXT("plotsRevision"));
    const bool bChanged = !SameWireText(Scope, PlotScope) || !SameWireText(Epoch, PlotEpoch)
        || Owner != PlotSession.Get() || (Revision.IsEmpty() && !PlotRevision.IsEmpty())
        || (bBoundsChanged && !bValidBounds);
    if (bChanged)
    {
        ++PlotRequest;
        Plots.Reset();
        IncomingPlots.Reset();
        SelectedPoint.Reset();
        SelectedPlot.Reset();
        SelectedReport.Reset();
        PlotLevel.Reset();
        bReadingPlots = bRefreshPlots = false;
        PlotScope = Scope;
        PlotEpoch = Epoch;
        PlotSession = Owner;
        Invalidate(EInvalidateWidgetReason::Paint);
    }
    // Marker and note updates can replace the art JSON without changing any plots.
    const bool bRefresh = bChanged || bBoundsChanged || bTerrainChanged || !SameWireText(Revision, PlotRevision);
    if (bRefresh) PlotRevision = Revision;
    if (bRefresh || bMini) RefreshPlots(bRefresh);
}

void SOpenLegendMap::RefreshPlots(bool bForce)
{
    if (!PlotSession.IsValid() || PlotRevision.IsEmpty() || !bValidBounds) return;
    // Near an edge the minimap clamps its centre, so the visible region
    // extends farther in the opposite direction than half a view from the player.
    const auto Span = Max - Min;
    const auto Half = bMini ? Span * MinimapWindow() * .5 : Span * (.5 / FMath::Max(1., Zoom));
    const auto At = bMini && Player
        ? (TerrainPicture.IsValid() ? *Player : FVector2D::Max(Min + Half, FVector2D::Min(Max - Half, *Player)))
        : Min + Center * Span;
    const auto Left = !bMini && Zoom <= 1. ? Min : FVector2D::Max(Min, At - Half);
    const auto Right = !bMini && Zoom <= 1. ? Max : FVector2D::Min(Max, At + Half);
    if (!bForce && Left.X >= PlotMin.X && Left.Y >= PlotMin.Y && Right.X <= PlotMax.X && Right.Y <= PlotMax.Y) return;
    if (bReadingPlots) { bRefreshPlots = true; return; }
    IncomingPlots.Reset();
    // Keep a quarter-view margin on each side to reuse pages while moving.
    PlotMin = FVector2D::Max(Min, Left - Half * .5);
    PlotMax = FVector2D::Min(Max, Right + Half * .5);
    ReadPlots();
}

void SOpenLegendMap::ReadPlots(const FString& Cursor)
{
    auto* Owner=PlotSession.Get();
    if (!Owner) return;
    auto Body = MakeShared<FJsonObject>();
    Body->SetArrayField(TEXT("bounds"),{MakeShared<FJsonValueNumber>(PlotMin.X),MakeShared<FJsonValueNumber>(PlotMin.Y),
        MakeShared<FJsonValueNumber>(PlotMax.X),MakeShared<FJsonValueNumber>(PlotMax.Y)});
    if (!PlotLevel.IsEmpty()) Body->SetStringField(TEXT("level"), PlotLevel);
    if (!Cursor.IsEmpty()) Body->SetStringField(TEXT("cursor"),Cursor);
    const auto Weak = TWeakPtr<SOpenLegendMap>(SharedThis(this));
    const uint64 Request = ++PlotRequest;
    // Reuse the session's bounded retry for a busy read slot. The map may
    // have closed or changed owners by the time the request is dispatched.
    const auto Current = [Weak, Request] {
        const auto Self = Weak.Pin();
        return Self && Self->PlotRequest == Request;
    };
    bReadingPlots = Owner->Read(EOpenLegendRead::NavigationPlots, Body,
        [Weak, Request, bPaged = !Cursor.IsEmpty()](int32 Code, FObject Page)
        {
            auto Self=Weak.Pin();
            if (!Self || Self->PlotRequest != Request) return;
            Self->bReadingPlots=false;
            if (!Self->bRefreshPlots && Code == 200 && Bool(Page, TEXT("ok")))
            {
                for (const auto& Value:Array(Page,TEXT("plots")))
                    if (const auto Plot=Record(Value)) Self->IncomingPlots.Add(Plot);
                const auto Next=String(Page,TEXT("cursor"));
                if (!Next.IsEmpty()) { Self->ReadPlots(Next); return; }
                Self->PlotTime=NumberOr(Page,TEXT("now"),0.);
                Self->Plots = MoveTemp(Self->IncomingPlots);
                Self->UpdateSelection();
            }
            if (bPaged && Code == 409) Self->bRefreshPlots = true;
            if (Self->bRefreshPlots)
            {
                Self->bRefreshPlots=false;
                Self->RefreshPlots(true);
            }
        }, Current);
}

static bool PlotBounds(const FObject& Plot,FVector2D& A,FVector2D& B)
{
    const auto& Bounds=Array(Plot,TEXT("bounds"));
    return Bounds.Num()==4 && Bounds[0]->TryGetNumber(A.X) && Bounds[1]->TryGetNumber(A.Y)
        && Bounds[2]->TryGetNumber(B.X) && Bounds[3]->TryGetNumber(B.Y);
}

static bool InPlot(const FObject& Plot,FVector2D Point,FVector2D Max)
{
    FVector2D A,B;
    return PlotBounds(Plot,A,B) && Point.X>=A.X && Point.Y>=A.Y &&
        (Point.X<B.X || (Point.X==Max.X && B.X==Max.X)) && (Point.Y<B.Y || (Point.Y==Max.Y && B.Y==Max.Y));
}

void SOpenLegendMap::PickPlot(FVector2D Point)
{
    SelectedReport.Reset();
    SelectedPoint = Point;
    UpdateSelection();
}

void SOpenLegendMap::UpdateSelection()
{
    // Resolve once per pick or page, never in Slate's text and button bindings.
    SelectedPlot.Reset();
    if (SelectedPoint)
        for (const auto& Plot : Plots)
            if (InPlot(Plot, *SelectedPoint, Max))
            {
                SelectedPlot = Plot;
                break;
            }
    Invalidate(EInvalidateWidgetReason::Paint);
}

FObject SOpenLegendMap::SelectedPlotKey() const
{
    return Object(SelectedPlot, TEXT("key"));
}

void SOpenLegendMap::FocusReport(const FObject& Report)
{
    const auto Key = Object(Report, TEXT("key"));
    if (!PlotSession.IsValid() || !Key || !bValidBounds || PlotRevision.IsEmpty()) return;
    // An event is history, never a travel capability. Ask for the current
    // account before selecting anything on the map.
    auto Body = MakeShared<FJsonObject>();
    Body->SetArrayField(TEXT("bounds"), {MakeShared<FJsonValueNumber>(Min.X), MakeShared<FJsonValueNumber>(Min.Y),
        MakeShared<FJsonValueNumber>(Max.X), MakeShared<FJsonValueNumber>(Max.Y)});
    Body->SetObjectField(TEXT("focus"), MakeShared<FJsonObject>(*Key));
    SelectedReport = Report;
    SelectedPoint.Reset();
    UpdateSelection();
    PlotSession->Read(EOpenLegendRead::NavigationPlots, Body,
        [Weak=TWeakPtr<SOpenLegendMap>(SharedThis(this)), Report](int32 Code, FObject Page)
        {
            auto Self = Weak.Pin();
            if (!Self || Self->SelectedReport != Report || Code != 200) return;
            const auto& Rows = Array(Page, TEXT("plots"));
            FVector2D A, B;
            if (Rows.Num() != 1 || !PlotBounds(Record(Rows[0]), A, B)) return;
            const auto Plot = Record(Rows[0]);
            if (String(Plot,TEXT("source")) == TEXT("public") && NumberOr(Report,TEXT("observed"),-1.) >= 0.) return;
            // A report can point to the same coordinates on a different level.
            // Never offer travel using a reference from the previous level.
            const auto Level = String(Object(Plot, TEXT("key")), TEXT("level"));
            const bool bNewLevel = !SameWireText(Level, Self->PlotLevel);
            Self->PlotLevel = Level;
            Self->PlotTime = NumberOr(Page, TEXT("now"), 0.);
            Self->SelectedPoint = (A + B) * .5;
            // Use the freshly issued reference even when an older page
            // already covered this plot on the same level.
            if (bNewLevel) Self->Plots.Reset();
            auto* Existing = Self->Plots.FindByPredicate([&](const FObject& Item) {
                return InPlot(Item, *Self->SelectedPoint, Self->Max);
            });
            if (Existing) *Existing = Plot;
            else Self->Plots.Add(Plot);
            Self->SelectedPlot = Plot;
            Self->Zoom = FMath::Max(2., Self->Zoom);
            Self->PanTo(Self->Normalized(*Self->SelectedPoint), bNewLevel);
        });
}

void SOpenLegendMap::StepPlot(int32 Step)
{
    if (Plots.IsEmpty()) return;
    const int32 Index = SelectedPlot ? Plots.IndexOfByKey(SelectedPlot) : INDEX_NONE;
    const auto& Plot=Plots[(Index==INDEX_NONE ? (Step<0?Plots.Num()-1:0) : (Index+Step+Plots.Num())%Plots.Num())];
    FVector2D A,B;
    if (PlotBounds(Plot,A,B))
    {
        PickPlot((A+B)*.5);
        Focus(*SelectedPoint);
    }
}

FString SOpenLegendMap::InspectPlot() const
{
    if (!SelectedPoint) return SelectedReport ? FString(TEXT("This area isn't available on your map.")) : FString();
    const auto& Plot = SelectedPlot;
    if (!Plot) return {};
    const auto Source=String(Plot,TEXT("source"));
    const auto Origin=Source==TEXT("public")?TEXT("Public map"):Source==TEXT("seen")?TEXT("Seen"):TEXT("Reported");
    FString Result=AreaLabel(Object(Plot,TEXT("key")))+TEXT(" · ")+Origin;
    double At;
    if (Number(Plot,TEXT("observed"),At))
        Result+=FString::Printf(TEXT(" · %.0f min ago"),FMath::Max(0.,(PlotTime-At)/60.));
    else if (Source!=TEXT("public")) Result+=TEXT(" · date unknown");
    if (SelectedReport && NumberOr(Plot,TEXT("observed"),-1.) != NumberOr(SelectedReport,TEXT("observed"),-1.))
        Result+=TEXT(" · your current map differs from this report");
    if (Bool(Plot,TEXT("visible"))) Result+=TEXT(" · in sight");
    if (const auto Footing = Object(Plot,TEXT("footing")))
    {
        const double Factor = NumberOr(Footing, TEXT("factor"), 1.);
        if (Factor != 1.) Result += FString::Printf(TEXT(" · %.0f%% speed at center"), 100. * Factor);
    }
    return Result;
}

FObject SOpenLegendMap::PlotWalk() const
{
    const auto Ref = String(SelectedPlot, TEXT("reference"));
    if (Ref.IsEmpty()) return {};
    auto Selection=MakeShared<FJsonObject>();
    Selection->SetStringField(TEXT("reference"),Ref);
    Selection->SetNumberField(TEXT("x"),SelectedPoint->X);
    Selection->SetNumberField(TEXT("z"),SelectedPoint->Y);
    auto Command=MakeShared<FJsonObject>();
    Command->SetStringField(TEXT("type"),TEXT("move"));
    Command->SetObjectField(TEXT("knownPlot"),Selection);
    return Command;
}

void SOpenLegendMap::ResetView()
{
    SetView(nullptr);
    Pins.Reset();
    MinimapMarkers.Reset();
    Draft.Reset();
    Center = FVector2D(0.5, 0.5);
    Zoom = bMini ? 2.0 : 1.0;
    DragStart.Reset();
}

bool SOpenLegendMap::UpdateArt(const FObject& Art, const FObject& Release)
{
    const auto OldMin = Min, OldMax = Max;
    const FString File = String(Art, TEXT("path"));
    const bool bNewFile = !SameWireText(File, String(LastArt, TEXT("path"))) || Release != LastRelease;
    const bool bHadBounds = bValidBounds;
    LastArt = Art;
    LastRelease = Release;
    const auto Bounds = Object(Art, TEXT("bounds"));
    bValidBounds = Number(Bounds, TEXT("minX"), Min.X) && Number(Bounds, TEXT("minZ"), Min.Y)
        && Number(Bounds, TEXT("maxX"), Max.X) && Number(Bounds, TEXT("maxZ"), Max.Y)
        && FMath::IsFinite(Max.X - Min.X) && FMath::IsFinite(Max.Y - Min.Y) && Max.X > Min.X && Max.Y > Min.Y;

    const bool bChanged = bValidBounds != bHadBounds || OldMin != Min || OldMax != Max;
    if (!bNewFile && bValidBounds == bHadBounds) return bChanged;
    Picture.SetResourceObject(nullptr);
    if (TextureHandle) TextureHandle->CancelHandle();
    TextureHandle.Reset();
    if (bValidBounds && !File.IsEmpty() && SameWireText(File, MapFile)
        && !MapTexture.IsEmpty() && IsInstalledArtRelease(Release))
    {
        TextureHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
            FSoftObjectPath(MapTexture), FStreamableDelegate::CreateSP(SharedThis(this), &SOpenLegendMap::FinishTextureLoad));
    }
    return bChanged;
}

bool SOpenLegendMap::UpdateTerrainPicture(const FObject& View, bool bBoundsChanged)
{
    auto Map = bValidBounds && !LastArt->HasField(TEXT("path")) ? Object(View, TEXT("map")) : nullptr;
    if (Map == LastTerrainMap && !bBoundsChanged) return false;
    const bool bHadPicture = TerrainPicture.IsValid();
    const auto Layout = Object(Map, TEXT("spatial"));
    if (String(Layout, TEXT("disclosure")) != TEXT("public") || NumberOr(Layout, TEXT("version"), 0) != 1)
        Map.Reset();
    LastTerrainMap = Map;

    double Width, Depth;
    // Require the public grid to cover the same area as the cartography. Its
    // one-metre tiles are centred at integer coordinates. See limits LA136.
    if (Number(Map, TEXT("width"), Width) && Number(Map, TEXT("height"), Depth)
        && Width >= 2 && Width <= 256 && Width == FMath::FloorToDouble(Width)
        && Depth >= 2 && Depth <= 256 && Depth == FMath::FloorToDouble(Depth)
        && Min == FVector2D::ZeroVector && Max == FVector2D(Width - 1, Depth - 1))
    {
        if (auto* Texture = BuildTerrainPicture(Map, static_cast<int32>(Width), static_cast<int32>(Depth)))
        {
            TerrainPicture.Reset(Texture);
            const double Margin = (Texture->GetSizeX() - Width) * .5;
            const FVector2D TextureSize(Texture->GetSizeX(), Texture->GetSizeY());
            TerrainUVOrigin = FVector2D(Margin + .5) / TextureSize;
            TerrainUVScale = (Max - Min) / TextureSize;
            return true;
        }
    }
    TerrainPicture.Reset();
    return bHadPicture;
}

FBox2d SOpenLegendMap::PictureUV(FVector2D First, FVector2D Last) const
{
    if (TerrainPicture.IsValid())
        return FBox2d(TerrainUVOrigin + First * TerrainUVScale, TerrainUVOrigin + Last * TerrainUVScale);
    return FBox2d(First, Last);
}

void SOpenLegendMap::FinishTextureLoad()
{
    if (TextureHandle)
    {
        Picture.SetResourceObject(Cast<UTexture2D>(TextureHandle->GetLoadedAsset()));
        Invalidate(EInvalidateWidgetReason::Paint);
    }
}

void SOpenLegendMap::FinishPortraitLoad()
{
    if (PortraitHandle)
    {
        Portrait.SetResourceObject(Cast<UTexture2D>(PortraitHandle->GetLoadedAsset()));
        Invalidate(EInvalidateWidgetReason::Paint);
    }
}

void SOpenLegendMap::SetPins(TArray<FMapPin> Next)
{
    if (!bMini)
    {
        const auto Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
        const auto Font = FMenuStyle::Get().Body(10);
        for (auto& Pin : Next) Pin.LabelSize = Measure->Measure(Pin.Label, Font);
    }
    Pins = MoveTemp(Next);
    Invalidate(EInvalidateWidgetReason::Paint);
}

void SOpenLegendMap::AppendMinimapPlaces(TArray<FMapPin> NewPlaces)
{
    if (NewPlaces.IsEmpty()) return;
    Pins.Append(MoveTemp(NewPlaces));
    Invalidate(EInvalidateWidgetReason::Paint);
}

void SOpenLegendMap::SetMinimapMarkers(TArray<FMapPin> Markers)
{
    MinimapMarkers = MoveTemp(Markers);
    Invalidate(EInvalidateWidgetReason::Paint);
}

void SOpenLegendMap::SetDraft(TOptional<FVector2D> Point)
{
    Draft = Point;
    Invalidate(EInvalidateWidgetReason::Paint);
}

bool SOpenLegendMap::Contains(FVector2D Point) const
{
    return bValidBounds && Point.X >= Min.X && Point.X <= Max.X && Point.Y >= Min.Y && Point.Y <= Max.Y;
}

TOptional<FVector2D> SOpenLegendMap::CentrePoint() const
{
    return bValidBounds ? TOptional<FVector2D>(FVector2D(FMath::Lerp(Min.X, Max.X, Center.X), FMath::Lerp(Min.Y, Max.Y, Center.Y))) : TOptional<FVector2D>();
}

FVector2D SOpenLegendMap::Normalized(FVector2D Point) const
{
    const auto Span = Max - Min;
    return FVector2D((Point.X - Min.X) / Span.X, (Point.Y - Min.Y) / Span.Y);
}

void SOpenLegendMap::PanTo(FVector2D Point, bool bForceRefresh)
{
    const FVector2D Size = GetCachedGeometry().GetLocalSize();
    if (!bValidBounds) return;
    const FVector2D Half = Zoom >= 1. && Size.X > 0 && Size.Y > 0
        ? Size / PictureSize(Size) * .5 : FVector2D::ZeroVector;
    Center.X = FMath::Clamp(Point.X, Half.X, 1. - Half.X);
    Center.Y = FMath::Clamp(Point.Y, Half.Y, 1. - Half.Y);
    if (!DragStart || bForceRefresh) RefreshPlots(bForceRefresh);
    Invalidate(EInvalidateWidgetReason::Paint);
}

void SOpenLegendMap::Focus(FVector2D Point)
{
    if (!Contains(Point)) return;
    PanTo(Normalized(Point));
}

void SOpenLegendMap::SetMinimapNight(bool bNight)
{
    if (bMinimapNight == bNight) return;
    bMinimapNight = bNight;
    Invalidate(EInvalidateWidgetReason::Paint);
}

void SOpenLegendMap::ZoomBy(double Factor)
{
    Zoom = bMini ? FMath::Clamp(Zoom + (Factor > 1 ? 1 : -1), 1., 3.) : FMath::Clamp(Zoom + (Factor > 1 ? .25 : -.25), .75, 4.);
    PanTo(Center);
}

FVector2D SOpenLegendMap::ComputeDesiredSize(float LayoutScaleMultiplier) const
{
    return bMini ? FVector2D(206, 206) : FVector2D(240, 185);
}

FVector2D SOpenLegendMap::PictureSize(FVector2D Viewport) const
{
    double Aspect = (Max.X - Min.X) / (Max.Y - Min.Y);
    if (const auto* Texture = Cast<UTexture2D>(Picture.GetResourceObject()); Texture && Texture->GetSizeY() > 0)
        Aspect = static_cast<double>(Texture->GetSizeX()) / Texture->GetSizeY();
    const double Height = FMath::Max(Viewport.Y, Viewport.X / Aspect) * Zoom;
    return FVector2D(Aspect * Height, Height);
}

FVector2D SOpenLegendMap::MinimapWindow() const
{
    // The minimap crops a square out of the zoomed picture.
    const FVector2D Unit(1., 1.);
    return Unit / PictureSize(Unit);
}

int32 SOpenLegendMap::OnPaint(const FPaintArgs& Args, const FGeometry& Geometry,
    const FSlateRect& Culling, FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style,
    bool bEnabled) const
{
    const auto Size = Geometry.GetLocalSize();
    const FSlateBrush* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
    const auto Box = [&](int32 Level, FVector2D Position, FVector2D Extent, const FSlateBrush* Brush, FLinearColor Color)
    {
        FSlateDrawElement::MakeBox(Elements, Level, Geometry.ToPaintGeometry(
            Extent, FSlateLayoutTransform(Position)), Brush, ESlateDrawEffect::None, Color * Brush->GetTint(Style));
    };
    const auto DrawPlots = [&](auto Pixel, int32 Level)
    {
        for (const auto& Plot:Plots)
        {
            FVector2D A,B;
            if (!PlotBounds(Plot,A,B)) continue;
            const auto P=Pixel(A), Q=Pixel(B);
            if (Q.X<0 || P.X>Size.X || Q.Y<0 || P.Y>Size.Y) continue;
            const bool bSelected = Plot == SelectedPlot;
            if (!bMini && (bSelected || String(Plot,TEXT("source"))!=TEXT("public")))
            {
                const FLinearColor Tint=bSelected?FLinearColor(.95f,.66f,.18f,.32f):
                    Bool(Plot,TEXT("visible"))?FLinearColor(.42f,.79f,.60f,.13f):FLinearColor(.63f,.51f,.28f,.11f);
                Box(Level,P,Q-P,White,Tint);
            }
            for (const auto& Piece:Array(Plot,TEXT("obstacles")))
            {
                const auto Shape=Record(Piece);
                FVector2D Left,Right;
                if (!ReadMapPoint(Object(Shape,TEXT("min")),Left)||!ReadMapPoint(Object(Shape,TEXT("max")),Right)) continue;
                const auto From = Pixel(Left);
                const auto Extent = FVector2D::Max(Pixel(Right) - From, FVector2D(1.5));
                // Test each shape, not its entire plot. A plot may be larger
                // than the minimap even when a nearby wall is fully visible.
                if (bMini)
                {
                    const auto Offset = From - Size * .5;
                    const auto Corner = FVector2D::Max(Offset.GetAbs(), (Offset + Extent).GetAbs());
                    if (Corner.SizeSquared() > FMath::Square((Size.GetMin() - 6) * .5)) continue;
                }
                Box(Level, From, Extent, White, FLinearColor(.18f,.10f,.055f,.82f));
            }
        }
    };
    const auto& Menu = FMenuStyle::Get();
    auto* MapPicture = TerrainPicture.IsValid() ? TerrainPicture.Get() : Picture.GetResourceObject();
    const FSlateRoundedBoxBrush Disc(FLinearColor::FromSRGBColor(FColor(10,15,9,220)), 12.f,
        FLinearColor::FromSRGBColor(FColor(208,186,133,179)), 1.f);
    if (bMini)
    {
        if (!bValidBounds || !Player || Size.GetMin() < 8) return Layer;
        const double Diameter = Size.GetMin();
        const FVector2D MapSize(Diameter - 6, Diameter - 6);
        const FVector2D Inset = (Size - MapSize) * 0.5;
        const auto Window = MinimapWindow();
        const double Aspect = Window.Y / Window.X;
        const auto Half = Window * 0.5;
        const auto At = Normalized(*Player);
        const auto Centered = TerrainPicture.IsValid() ? At : FVector2D(
            FMath::Clamp(At.X, Half.X, 1. - Half.X), FMath::Clamp(At.Y, Half.Y, 1. - Half.Y));
        const auto First = Centered - Half;
        const auto RimOrigin = (Size - FVector2D(Diameter)) * .5;
        static const FSlateRoundedBoxBrush Shadow(FLinearColor(0, 0, 0, .33f));
        static const FSlateRoundedBoxBrush PlainRim(Menu.Well.TintColor, Menu.Divider.TintColor, 1.f);
        static const FSlateStyleSet& RimArt = []() -> const FSlateStyleSet& {
            static FSlateStyleSet Art(TEXT("OpenLegend.Gildmoss.Minimap"));
            const auto Root = FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss");
            const auto AddRim = [&](FName Name, const TCHAR* File, float Size) {
                const auto Path = Root / File;
                if (FPaths::FileExists(Path)) Art.Set(Name, new FSlateImageBrush(Path, FVector2f(Size)));
            };
            AddRim(TEXT("Rim"), TEXT("hud-map-rim.png"), 206);
            AddRim(TEXT("CompactRim"), TEXT("hud-map-rim-compact.png"), 160);
            FSlateApplication::Get().GetRenderer()->LoadStyleResources(Art);
            return Art;
        }();
        Box(Layer, RimOrigin + FVector2D(-2, 2), FVector2D(Diameter + 4), &Shadow, FLinearColor::White);
        Box(Layer + 1, RimOrigin, FVector2D(Diameter),
            RimArt.GetOptionalBrush(Diameter < 183 ? TEXT("CompactRim") : TEXT("Rim"), nullptr, &PlainRim), FLinearColor::White);
        const auto Ground = MapPicture ? FLinearColor::White : FLinearColor(.22f, .22f, .14f);
        FSlateRoundedBoxBrush Map(Ground);
        Map.SetResourceObject(MapPicture);
        Map.SetUVRegion(PictureUV(First, First + Window));
        Box(Layer + 2, Inset, MapSize, &Map, bMinimapNight ? FLinearColor(.64f, .68f, .77f) : FLinearColor::White);
        const auto Pixel = [&](FVector2D World) { return Inset + (Normalized(World) - First) / Window * MapSize; };
        DrawPlots(Pixel,Layer+3);
        const auto DrawPin = [&](const FMapPin& Pin)
        {
            const auto Location = Pixel(Pin.Point);
            if ((Location - Size * .5).Size() + 8 > MapSize.X * .5) return;
            Box(Layer + 3, Location - FVector2D(8), FVector2D(16), &Disc, FLinearColor::White);
            const auto* Glyph = Menu.Icon(Pin.bMarker ? *Pin.Icon : TEXT("ui-places"));
            Box(Layer + 4, Location - FVector2D(6), FVector2D(12), Glyph, FLinearColor::White);
        };
        for (const auto& Pin : Pins) DrawPin(Pin);
        for (const auto& Pin : MinimapMarkers) DrawPin(Pin);
        if (Contains(*Player))
        {
            static const auto Arrow = []() -> TUniquePtr<FSlateVectorImageBrush> {
                const auto Path = FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss/hud/hud-player-marker.svg");
                return FPaths::FileExists(Path) ? MakeUnique<FSlateVectorImageBrush>(Path, FVector2f(22)) : nullptr;
            }();
            const auto Marker = Pixel(*Player);
            const double Angle = FMath::Atan2(FMath::Sin(Heading) / (Max.X - Min.X),
                -FMath::Cos(Heading) / ((Max.Y - Min.Y) * Aspect));
            if (Arrow)
            {
                FSlateDrawElement::MakeRotatedBox(Elements, Layer + 5, Geometry.ToPaintGeometry(FVector2D(22),
                    FSlateLayoutTransform(Marker - FVector2D(11))), Arrow.Get(), ESlateDrawEffect::None, Angle);
            }
            else
            {
                // Use the same projected direction as the upward-pointing artwork.
                const FVector2D Forward(FMath::Sin(Angle), -FMath::Cos(Angle));
                const FVector2D Side(-Forward.Y, Forward.X);
                const auto Base = Marker - Forward * 5.;
                const TArray<FVector2f> Points{FVector2f(Base - Side * 5.), FVector2f(Marker + Forward * 7.), FVector2f(Base + Side * 5.)};
                const auto Paint = Geometry.ToPaintGeometry();
                FSlateDrawElement::MakeLines(Elements, Layer + 5, Paint, Points, ESlateDrawEffect::None, Menu.Well.GetTint(Style), true, 5.f);
                FSlateDrawElement::MakeLines(Elements, Layer + 6, Paint, Points, ESlateDrawEffect::None, Menu.Ink, true, 2.5f);
                return Layer + 6;
            }
        }
        return Layer + 5;
    }
    static const FSlateRoundedBoxBrush MapGround(FLinearColor(0.035, 0.047, 0.046), 10.f);
    Box(Layer, FVector2D::ZeroVector, Size, &MapGround, FLinearColor::White);
    if (!bValidBounds || Size.X <= 0 || Size.Y <= 0) return Layer;
    const auto Extent = PictureSize(Size);
    const auto TopLeft = Size * 0.5 - Center * Extent;
    Elements.PushClip(FSlateClippingZone(Geometry));
    if (MapPicture)
    {
        // Draw the visible part in its own rounded viewport. The UVs preserve
        // the same world-to-screen transform used by pins, pan and zoom.
        const auto Start = FVector2D::Max(TopLeft, FVector2D::ZeroVector);
        const auto End = FVector2D::Min(TopLeft + Extent, Size);
        if (Start.X < End.X && Start.Y < End.Y)
        {
            FSlateRoundedBoxBrush Map(FLinearColor::White, 10.f);
            Map.SetResourceObject(MapPicture);
            Map.SetUVRegion(PictureUV((Start - TopLeft) / Extent, (End - TopLeft) / Extent));
            Box(Layer + 1, Start, End - Start, &Map, FLinearColor::White);
        }
    }
    else
    {
        Box(Layer + 1, TopLeft, Extent, White, FLinearColor(0.13, 0.17, 0.16));
        for (int32 Line = 1; Line < 8; ++Line)
        {
            const auto GridColor = FLinearColor(0.23, 0.28, 0.25);
            Box(Layer + 2, TopLeft + FVector2D(Extent.X * Line / 8, 0),
                FVector2D(1, Extent.Y), White, GridColor);
            Box(Layer + 2, TopLeft + FVector2D(0, Extent.Y * Line / 8),
                FVector2D(Extent.X, 1), White, GridColor);
        }
    }
    DrawPlots([&](FVector2D P){return TopLeft+Normalized(P)*Extent;},Layer+2);
    const auto Pin = [&](FVector2D Point, double Radius, FLinearColor Color, int32 Level)
    {
        if (!Contains(Point)) return;
        const auto Pixel = TopLeft + Normalized(Point) * Extent;
        if (Pixel.X + Radius < 0 || Pixel.Y + Radius < 0 || Pixel.X - Radius > Size.X || Pixel.Y - Radius > Size.Y)
            return;
        const FVector2D Half(Radius, Radius);
        Box(Level, Pixel - Half, Half * 2, White, FLinearColor(0.052, 0.065, 0.058));
        Box(Level + 1, Pixel - Half + FVector2D(1, 1), (Half - FVector2D(1, 1)) * 2, White, Color);
    };
    if (SelectedPoint) Pin(*SelectedPoint,4.,Menu.Gold,Layer+3);
    const FLinearColor MapInk = FLinearColor::FromSRGBColor(FColor(42,35,20));
    auto LabelFont = Menu.Body(10);
    LabelFont.OutlineSettings.OutlineSize = 1;
    LabelFont.OutlineSettings.OutlineColor = FLinearColor::FromSRGBColor(FColor(255,248,228,180));
    const FSlateRect MapArea(0, 0, Size.X, Size.Y);
    constexpr double LabelGap = 2.;
    FMapLabelSpace Occupied;
    const auto ReserveMarker = [&](const TOptional<FVector2D>& Point, double Radius)
    {
        if (!Point || !Contains(*Point)) return;
        const auto At = TopLeft + Normalized(*Point) * Extent;
        const auto Rect = MarkerBounds(At, Radius);
        if (FSlateRect::DoRectanglesIntersect(MapArea, Rect)) Occupied.Add(Rect);
    };
    ReserveMarker(Player, 24.);
    ReserveMarker(Draft, 7.);
    TArray<TPair<const FMapPin*, FVector2D>, TInlineAllocator<16>> VisiblePins;
    for (const auto& Entry : Pins)
    {
        if (!Contains(Entry.Point)) continue;
        const FVector2D Location = TopLeft + Normalized(Entry.Point) * Extent;
        const auto Rect = MarkerBounds(Location, MapPinRadius);
        if (!FSlateRect::DoRectanglesIntersect(MapArea, Rect)) continue;
        Box(Layer + 3, Location - FVector2D(MapPinRadius), FVector2D(MapPinRadius * 2), &Disc, FLinearColor::White);
        Box(Layer + 4, Location - FVector2D(8), FVector2D(16), Menu.Icon(*Entry.Icon), FLinearColor::White);
        VisiblePins.Emplace(&Entry, Location);
        Occupied.Add(Rect);
    }
    for (const auto& PinAt : VisiblePins)
    {
        const auto& Entry = *PinAt.Key;
        const auto& Location = PinAt.Value;
        if (Entry.Label.IsEmpty() || Entry.LabelSize.X + 4 > Size.X) continue;
        const double X = FMath::Clamp(Location.X - Entry.LabelSize.X * .5, 2., Size.X - Entry.LabelSize.X - 2);
        // Try either side of the pin before leaving its name to the places list or a closer view.
        for (const double Y : {Location.Y + MapPinRadius + LabelGap,
             Location.Y - Entry.LabelSize.Y - MapPinRadius - LabelGap})
        {
            const FSlateRect Label(X - 2, Y - 1, X + Entry.LabelSize.X + 2, Y + Entry.LabelSize.Y + 1);
            if (!FSlateRect::IsRectangleContained(MapArea, Label) || Occupied.Intersects(Label)) continue;
            Occupied.Add(Label);
            FSlateDrawElement::MakeText(Elements, Layer + 5, Geometry.ToPaintGeometry(Entry.LabelSize,
                FSlateLayoutTransform(FVector2D(X, Y))), Entry.Label, LabelFont, ESlateDrawEffect::None, MapInk);
            break;
        }
    }
    if (Draft) Pin(*Draft, 7, Menu.Gold, Layer + 6);
    if (Player && Contains(*Player))
    {
        const auto At = TopLeft + Normalized(*Player) * Extent;
        const FSlateRoundedBoxBrush Rim(FLinearColor(.022f,.032f,.021f), 24.f, Menu.Gold, 2.f);
        Box(Layer + 8, At - FVector2D(24), FVector2D(48), &Rim, FLinearColor::White);
        if (Portrait.GetResourceObject())
        {
            FSlateRoundedBoxBrush Art(FLinearColor::White, 20.f);
            Art.SetResourceObject(Portrait.GetResourceObject());
            Box(Layer + 9, At - FVector2D(20), FVector2D(40), &Art, FLinearColor::White);
        }
        else Box(Layer + 9, At - FVector2D(12), FVector2D(24), Menu.Icon(TEXT("ui-character")), FLinearColor::White);
    }
    Elements.PopClip();
    return Layer + 9;
}

FReply SOpenLegendMap::OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
    if (!bValidBounds) return FReply::Unhandled();
    const double Step = 0.05 / Zoom;
    const FKey Key = Event.GetKey();
    if (Key == EKeys::Equals || Key == EKeys::Add) ZoomBy(2);
    else if (Key == EKeys::Hyphen || Key == EKeys::Subtract) ZoomBy(.5);
    else if (Key == EKeys::Enter && !bMini)
    {
        if (const auto Point = CentrePoint())
        {
            if (Select) Select(*Point, INDEX_NONE);
            else PickPlot(*Point);
        }
    }
    else if (Key == EKeys::Left) PanTo(Center - FVector2D(Step, 0));
    else if (Key == EKeys::Right) PanTo(Center + FVector2D(Step, 0));
    else if (Key == EKeys::Up) PanTo(Center - FVector2D(0, Step));
    else if (Key == EKeys::Down) PanTo(Center + FVector2D(0, Step));
    else return FReply::Unhandled();
    return FReply::Handled();
}

FReply SOpenLegendMap::OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event)
{
    if (!bValidBounds || Event.GetEffectingButton() != EKeys::LeftMouseButton) return FReply::Unhandled();
    DragStart = Geometry.AbsoluteToLocal(Event.GetScreenSpacePosition());
    StartCenter = Center;
    bDragged = false;
    return FReply::Handled().SetUserFocus(SharedThis(this), EFocusCause::Mouse).CaptureMouse(SharedThis(this));
}

FReply SOpenLegendMap::OnMouseButtonUp(const FGeometry& Geometry, const FPointerEvent& Event)
{
    if (!DragStart || Event.GetEffectingButton() != EKeys::LeftMouseButton) return FReply::Unhandled();
    DragStart.Reset();
    const auto Size = Geometry.GetLocalSize();
    if (bValidBounds && !bDragged && Size.X > 0 && Size.Y > 0)
    {
        const auto Local = Geometry.AbsoluteToLocal(Event.GetScreenSpacePosition());
        const auto Extent = PictureSize(Size);
        const FSlateRect MapArea(0, 0, Size.X, Size.Y);
        if (MapArea.ContainsPoint(Local))
        {
            const auto TopLeft = Size * 0.5 - Center * Extent;
            const auto Normal = (Local - TopLeft) / Extent;
            const auto Point = Min + Normal * (Max - Min);
            int32 Hit = INDEX_NONE;
            double Distance = FMath::Square(MapPinHitRadius);
            // Equal-distance pins resolve to the one drawn on top.
            for (int32 Index = Pins.Num() - 1; Index >= 0; --Index)
            {
                if (!Contains(Pins[Index].Point)) continue;
                const auto At = TopLeft + Normalized(Pins[Index].Point) * Extent;
                const double Candidate = FVector2D::DistSquared(Local, At);
                if (Candidate < Distance && FSlateRect::DoRectanglesIntersect(MapArea, MarkerBounds(At, MapPinRadius)))
                {
                    Hit = Index;
                    Distance = Candidate;
                    if (Distance == 0.) break;
                }
            }
            if (Select && (Hit != INDEX_NONE || Contains(Point))) Select(Point, Hit);
            else if (!Select && Contains(Point)) PickPlot(Point);
        }
    }
    if (bDragged) RefreshPlots();
    return FReply::Handled().ReleaseMouseCapture();
}

FReply SOpenLegendMap::OnMouseMove(const FGeometry& Geometry, const FPointerEvent& Event)
{
    const auto Size = Geometry.GetLocalSize();
    if (!DragStart || !bValidBounds || Size.X <= 0 || Size.Y <= 0) return FReply::Unhandled();
    const auto Delta = Geometry.AbsoluteToLocal(Event.GetScreenSpacePosition()) - *DragStart;
    bDragged = bDragged || Delta.SizeSquared() >= 4 * 4;
    if (bDragged)
    {
        const auto Extent = PictureSize(Size);
        PanTo(StartCenter - FVector2D(Delta.X / Extent.X, Delta.Y / Extent.Y));
    }
    return FReply::Handled();
}

FReply SOpenLegendMap::OnMouseWheel(const FGeometry& Geometry, const FPointerEvent& Event)
{
    if (!bValidBounds) return FReply::Unhandled();
    ZoomBy(FMath::Pow(1.2, Event.GetWheelDelta()));
    return FReply::Handled();
}

void SOpenLegendMap::OnMouseCaptureLost(const FCaptureLostEvent& Event)
{
    DragStart.Reset();
    SLeafWidget::OnMouseCaptureLost(Event);
}
}
