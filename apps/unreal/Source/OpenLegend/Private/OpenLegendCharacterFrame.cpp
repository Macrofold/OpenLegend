#include "OpenLegendCharacterFrame.h"
#include "OpenLegendArt.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SMenuAnchor.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Net/OpenLegendSession.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/Texture2D.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SComboBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

// Gildmoss uses coral for critical readings. Only the world's projection declares one critical.
const FLinearColor ConditionDanger = FLinearColor::FromSRGBColor(FColor(240, 138, 118));
FLinearColor MeterColor(const FString& Role, bool bCritical);

struct FFrameCatalog
{
    TArray<FObject> Choices;
    FObject Current, Colors;
    FSimpleMulticastDelegate Changed;

    FFrameCatalog()
    {
        FString Json;
        TSharedPtr<FJsonObject> Catalog;
        if (!FFileHelper::LoadFileToString(Json, *(FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss/CharacterFrames.json")))
            || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Catalog) || !Catalog) return;
        Colors = Object(Catalog, TEXT("colors"));
        FString Preferred;
        GConfig->GetString(TEXT("OpenLegend.Interface"), TEXT("CharacterFrame"), Preferred, GGameUserSettingsIni);
        for (const auto& Entry : Array(Catalog, TEXT("styles")))
        {
            const auto Frame = Record(Entry);
            Choices.Add(Frame);
            const auto Id = String(Frame, TEXT("id"));
            if (Id == Preferred || (!Current && Id == String(Catalog, TEXT("default")))) Current = Frame;
        }
    }

    static FFrameCatalog& Get() { static FFrameCatalog Catalog; return Catalog; }

    void Select(const FObject& Choice)
    {
        if (!Choice || Choice == Current) return;
        Current = Choice;
        GConfig->SetString(TEXT("OpenLegend.Interface"), TEXT("CharacterFrame"),
            *String(Choice, TEXT("id")), GGameUserSettingsIni);
        GConfig->Flush(false, GGameUserSettingsIni);
        Changed.Broadcast();
    }
};

FVector2D Pair(const FObject& Parent, const TCHAR* Key, int32 Offset = 0)
{
    const auto& Values = Array(Parent, Key);
    return Values.IsValidIndex(Offset + 1)
        ? FVector2D(Values[Offset]->AsNumber(), Values[Offset + 1]->AsNumber()) : FVector2D::ZeroVector;
}

struct FArtImage
{
    FString Path;
    TSharedPtr<FStreamableHandle> Handle;
    FSlateBrush Brush;
};

// Only the chosen plate and permitted portrait are requested. Each handle
// keeps its loaded texture alive while this widget presents it.
class SCharacterPlate final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SCharacterPlate) : _Width(280.f) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(float, Width)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        Width = Args._Width;
        Face.Brush = FSlateRoundedBoxBrush(FLinearColor::White);
        Plate.Brush.DrawAs = ESlateBrushDrawType::Image;
        FrameChanged = FFrameCatalog::Get().Changed.AddSP(SharedThis(this), &SCharacterPlate::Refresh);
        ViewChanged = Args._Session->OnViewChanged.AddSP(SharedThis(this), &SCharacterPlate::Refresh);
        Refresh();
    }

    ~SCharacterPlate()
    {
        FFrameCatalog::Get().Changed.Remove(FrameChanged);
        if (auto* Owner = Session.Get()) Owner->OnViewChanged.Remove(ViewChanged);
    }

    FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(Width, FrameSize.X > 0 ? Width * DrawHeight / FrameSize.X : 0);
    }

private:
    void Load(FArtImage& Image, const FString& Path)
    {
        if (Image.Path == Path) return;
        Image.Path = Path;
        Image.Brush.SetResourceObject(nullptr);
        Invalidate(EInvalidateWidgetReason::Paint);
        if (Image.Handle) Image.Handle->CancelHandle();
        Image.Handle.Reset();
        if (!Path.IsEmpty())
            Image.Handle = UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(Path),
                FStreamableDelegate::CreateSP(SharedThis(this), &SCharacterPlate::TexturesReady));
    }

    void TexturesReady()
    {
        for (auto* Image : { &Face, &Plate })
            if (Image->Handle) Image->Brush.SetResourceObject(Cast<UTexture2D>(Image->Handle->GetLoadedAsset()));
        Invalidate(EInvalidateWidgetReason::Paint);
    }

    void Refresh()
    {
        const auto* Owner = Session.Get();
        const auto View = Owner ? Owner->GetView() : nullptr;
        const auto Player = Object(View, TEXT("player"));
        const auto Frame = FFrameCatalog::Get().Current;
        if (!Player || !Frame)
        {
            if (!FrameSize.X) return;
            Rows.Reset();
            Status.Reset();
            LastFrame.Reset();
            LastPortrait.Reset();
            LastRelease.Reset();
            LastAttributes.Reset();
            LastEffects.Reset();
            Load(Face, {});
            Load(Plate, {});
            FrameSize = FVector2D::ZeroVector;
            Invalidate(EInvalidateWidgetReason::Layout);
            return;
        }
        const auto Portrait = Object(Player, TEXT("portrait"));
        const auto Release = Object(View, TEXT("presentationRelease"));
        const bool bStyleChanged = LastFrame != Frame;
        if (bStyleChanged || LastPortrait != Portrait || LastRelease != Release || !FrameSize.X)
        {
            LastFrame = Frame;
            LastPortrait = Portrait;
            LastRelease = Release;
            Load(Face, InstalledIllustrationPath(String(Portrait, TEXT("path")), Release));
            Load(Plate, String(Frame, TEXT("texture")));
            FrameSize = Pair(Frame, TEXT("size"));
        }
        const auto AttributesField = Player->TryGetField(TEXT("attributes"));
        const auto EffectsField = Player->TryGetField(TEXT("statusEffects"));
        if (!bStyleChanged && LastAttributes == AttributesField && LastEffects == EffectsField) return;
        LastAttributes = AttributesField;
        LastEffects = EffectsField;
        const auto& Needs = Array(Frame, TEXT("rows"));
        const auto& Attributes = Array(Player, TEXT("attributes"));
        Rows.Reset();
        // The selected frame reserves art positions one through three in the
        // same order as the world's projection. Art never chooses an attribute.
        for (int32 Index = 0; Index < FMath::Min(Needs.Num(), Attributes.Num()); ++Index)
            Rows.Emplace(Record(Needs[Index]), Record(Attributes[Index]));
        TArray<FString> Labels;
        for (const auto& Effect : Array(Player, TEXT("statusEffects")))
        {
            auto Label = String(Record(Effect), TEXT("label"));
            if (!Label.IsEmpty()) Labels.Add(MoveTemp(Label));
        }
        Status = FString::Join(Labels, TEXT("  ·  "));
        const auto PreviousHeight = DrawHeight;
        DrawHeight = Status.IsEmpty() ? Pair(Frame, TEXT("statuses")).Y : FrameSize.Y;
        Invalidate(bStyleChanged || PreviousHeight != DrawHeight ? EInvalidateWidgetReason::Layout : EInvalidateWidgetReason::Paint);
    }

    int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&, FSlateWindowElementList& Out,
        int32 Layer, const FWidgetStyle&, bool) const override
    {
        if (!FrameSize.X || !LastFrame) return Layer;
        const auto Frame = LastFrame;
        const double Scale = FMath::Min(Geometry.GetLocalSize().X / FrameSize.X,
            Geometry.GetLocalSize().Y / FMath::Max(1., DrawHeight));
        const auto& Theme = FMenuStyle::Get();
        const auto* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
        const auto Area = [&](FVector2D At, FVector2D Size) {
            return Geometry.ToPaintGeometry(Size * Scale, FSlateLayoutTransform(At * Scale));
        };
        const auto Box = [&](int32 Depth, FVector2D At, FVector2D Size, const FSlateBrush* Brush, FLinearColor Tint) {
            FSlateDrawElement::MakeBox(Out, Layer + Depth, Area(At, Size), Brush, ESlateDrawEffect::None, Tint);
        };
        const auto Text = [&](int32 Depth, FVector2D At, const FString& Label, float Size, bool bCritical = false) {
            FSlateDrawElement::MakeText(Out, Layer + Depth,
                Geometry.ToPaintGeometry(FVector2D(300, 30), FSlateLayoutTransform(Scale, At * Scale)),
                Label, Theme.Body(Size), ESlateDrawEffect::None, OpenLegendConditionInk(bCritical));
        };
        Out.PushClip(FSlateClippingZone(Area(FVector2D::ZeroVector, FVector2D(FrameSize.X, DrawHeight))));
        Box(0, Pair(Frame, TEXT("needs")), Pair(Frame, TEXT("needs"), 2), White, FLinearColor(0.018, 0.03, 0.022));
        const auto Portrait = Object(Frame, TEXT("portrait"));
        const auto Radius = Pair(Portrait, TEXT("drawRadius"));
        const auto TopLeft = Pair(Portrait, TEXT("centre")) - Radius;
        const auto* Brush = Face.Brush.GetResourceObject() ? &Face.Brush : Theme.Icon(TEXT("ui-character"));
        if (const auto Window = Object(Portrait, TEXT("windowClip")); Window && Radius.Y > 0
            && Brush && Brush->DrawAs != ESlateBrushDrawType::NoDrawType)
        {
            const double MinY = NumberOr(Window, TEXT("minY"), TopLeft.Y);
            const double MaxY = NumberOr(Window, TEXT("maxY"), TopLeft.Y + 2 * Radius.Y);
            const double MaxX = NumberOr(Window, TEXT("maxX"), TopLeft.X + 2 * Radius.X);
            Out.PushClip(FSlateClippingZone(Area({0, MinY}, {MaxX, MaxY - MinY})));
            // This window joins the left half of an ellipse to a square right half.
            // Stretch the square after rounding so the art's two radii stay independent.
            FSlateBrush Masked = *Brush;
            Masked.DrawAs = ESlateBrushDrawType::RoundedBox;
            Masked.OutlineSettings = FSlateBrushOutlineSettings(FVector4(Radius.Y, 0, 0, Radius.Y));
            const auto Shape = Geometry.ToPaintGeometry(FVector2f(2 * Radius.Y, 2 * Radius.Y),
                FSlateLayoutTransform(Scale, TopLeft * Scale), FSlateRenderTransform(FScale2D(Radius.X / Radius.Y, 1)),
                FVector2f::ZeroVector);
            FSlateDrawElement::MakeBox(Out, Layer + 1, Shape, &Masked, ESlateDrawEffect::None, FLinearColor::White);
            Out.PopClip();
        }
        else if (Brush) Box(1, TopLeft, Radius * 2., Brush, FLinearColor::White);
        if (Plate.Brush.GetResourceObject()) Box(2, FVector2D::ZeroVector, FrameSize, &Plate.Brush, FLinearColor::White);
        for (const auto& Row : Rows)
        {
            const auto& Layout = Row.Key;
            const auto& Attribute = Row.Value;
            const auto Look = Object(Attribute, TEXT("presentation"));
            FString Icon = String(Look, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
            if (const auto* Symbol = Theme.Icon(*Icon))
                Box(3, Pair(Layout, TEXT("icon")), Pair(Layout, TEXT("icon"), 2), Symbol, FLinearColor::White);
            const auto Track = Pair(Layout, TEXT("track"));
            const auto Extent = Pair(Layout, TEXT("track"), 2);
            double Value, Min, Max;
            if (Number(Attribute, TEXT("value"), Value) && Number(Attribute, TEXT("min"), Min)
                && Number(Attribute, TEXT("max"), Max) && Max > Min)
            {
                const bool bCritical = Bool(Attribute, TEXT("critical"));
                const auto ColorRole = String(Look, TEXT("color"));
                Box(3, Track, FVector2D(Extent.X * FMath::Clamp((Value - Min) / (Max - Min), 0., 1.), Extent.Y),
                    White, MeterColor(ColorRole, bCritical));
                const auto ValueBox = Object(Layout, TEXT("value"));
                Text(4, FVector2D(NumberOr(ValueBox, TEXT("x"), Track.X), NumberOr(ValueBox, TEXT("y"), Track.Y) - 3),
                    FText::AsNumber(FMath::RoundToInt(Value)).ToString(), 10, bCritical);
            }
            else Text(4, Track, String(Attribute, TEXT("name")), 10);
        }
        if (!Status.IsEmpty())
        {
            const auto At = Pair(Frame, TEXT("statuses"));
            const auto Extent = Pair(Frame, TEXT("statuses"), 2);
            Box(0, At, Extent, White, FLinearColor(0.018, 0.03, 0.022));
            Out.PushClip(FSlateClippingZone(Area(At, Extent)));
            Text(4, At + FVector2D(6, 4), Status, 14);
            Out.PopClip();
        }
        Out.PopClip();
        return Layer + 4;
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    FDelegateHandle FrameChanged, ViewChanged;
    FArtImage Plate, Face;
    FObject LastFrame, LastPortrait, LastRelease;
    TSharedPtr<FJsonValue> LastAttributes, LastEffects;
    TArray<TPair<FObject, FObject>> Rows;
    FString Status;
    FVector2D FrameSize = FVector2D::ZeroVector;
    double DrawHeight = 0;
    float Width = 0;
};

class SStatusTime final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SStatusTime) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(FObject, Timing)
    SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        Session=A._Session;
        Expires=NumberOr(A._Timing,TEXT("expiresAt"),0);
        Duration=NumberOr(A._Timing,TEXT("durationSeconds"),0);
        SetVisibility(EVisibility::HitTestInvisible);
        Session->OnViewChanged.AddSP(SharedThis(this), &SStatusTime::Redraw);
    }
private:
    FVector2D ComputeDesiredSize(float) const override { return FVector2D(32); }
    void Redraw() { Invalidate(EInvalidateWidgetReason::Paint); }
    int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Out,
        int32 Layer, const FWidgetStyle&, bool) const override
    {
        const auto Clock=Object(Session.IsValid()?Session->GetView():nullptr,TEXT("clock"));
        const double Remaining=Expires-NumberOr(Clock,TEXT("seconds"),Expires);
        if (Duration<=0 || Remaining<=0) return Layer;
        const double Fraction=FMath::Clamp(Remaining/Duration,0.,1.);
        const int32 Count=FMath::Max(1,FMath::CeilToInt(32*Fraction));
        TArray<FVector2f> Arc;
        for(int32 I=0;I<=Count;++I){
            const double Angle=-PI/2.-2.*PI*Fraction*I/Count;
            Arc.Emplace(16+14*FMath::Cos(Angle),16+14*FMath::Sin(Angle));
        }
        FSlateDrawElement::MakeLines(Out,Layer,G.ToPaintGeometry(),MoveTemp(Arc),ESlateDrawEffect::None,FMenuStyle::Get().Gold,true,1.5f);
        return Layer;
    }
    TWeakObjectPtr<UOpenLegendSession> Session;
    double Expires=0,Duration=0;
};

class SConditionHud final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SConditionHud) {} SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_EVENT(FSimpleDelegate, OpenCharacter) SLATE_EVENT(FSimpleDelegate, TogglePerspective) SLATE_ATTRIBUTE(bool, Locked) SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        Session=A._Session;Open=A._OpenCharacter; Toggle=A._TogglePerspective; Locked=A._Locked;
        ChildSlot[SAssignNew(Content,SBox)];
        A._Session->OnViewChanged.AddSP(SharedThis(this),&SConditionHud::Refresh);
        FFrameCatalog::Get().Changed.AddSP(SharedThis(this),&SConditionHud::Refresh);
        Refresh();
    }
private:
    void Refresh()
    {
        const auto View=Session.IsValid()?Session->GetView():nullptr;
        const auto Player=Object(View,TEXT("player"));
        if(!Player)
        {
            if(bReady){Content->SetContent(SNullWidget::NullWidget);bReady=false;LastPortrait.Reset();LastRelease.Reset();}
            return;
        }
        const auto Frame=FFrameCatalog::Get().Current;
        const bool Compact=!Frame || Array(Player,TEXT("attributes")).Num()>Array(Frame,TEXT("rows")).Num();
        const auto& S=FMenuStyle::Get();
        if(!bReady || bCompact!=Compact || LastHudFrame!=Frame)
        {
            bReady=true;bCompact=Compact;LastHudFrame=Frame;LastAttributes.Reset();LastEffects.Reset();LastScars.Reset();LastPortrait.Reset();LastRelease.Reset();
            const auto Click=FOnClicked::CreateLambda([Go=Open]{Go.ExecuteIfBound();return FReply::Handled();});
            if(!Compact)
            {
                const auto FrameSize=Pair(Frame,TEXT("size"));
                const auto Lock=Object(Frame,TEXT("lockButton"));
                const auto Needs=Pair(Frame,TEXT("needs")), NeedsSize=Pair(Frame,TEXT("needs"),2);
                const auto Port=Object(Frame,TEXT("portrait"));
                const double Header=FMath::Min(Pair(Frame,TEXT("statuses")).Y,FMath::CeilToDouble(FMath::Max(
                    Needs.Y+NeedsSize.Y+4,Pair(Port,TEXT("centre")).Y+Pair(Port,TEXT("drawRadius")).Y+2)));
                FVector2D At=Pair(Lock,TEXT("centre"));
                const double Rim=NumberOr(Lock,TEXT("rimRadius"),16), Radius=NumberOr(Lock,TEXT("faceRadius"),13);
                if(!Lock || At.Y+Rim>Header) At={Needs.X+NeedsSize.X+Rim+8, Needs.Y+NeedsSize.Y/2};
                auto Plate=SNew(SOverlay);
                Plate->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Top)[SNew(SButton).ButtonStyle(FCoreStyle::Get(),"NoBorder").ContentPadding(0)
                    .ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Open Character")))).OnClicked(Click)
                    [SNew(SCharacterPlate).Session(Session.Get()).Width(FrameSize.X)]];
                Plate->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(At.X-Radius,At.Y-Radius,0,0)[LockButton(Radius*2)];
                Content->SetContent(Plate);
            }
            else
                Content->SetContent(SNew(SHorizontalBox)
                    +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[SNew(SBox).WidthOverride(284)[SNew(SJadePane).Padding(12)[
                    SNew(SVerticalBox)+SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                        +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[SNew(SButton).ButtonStyle(FCoreStyle::Get(),"NoBorder")
                            .ContentPadding(0).OnClicked(Click).ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Character (C)"))))
                            [SAssignNew(Portrait,SBox).WidthOverride(64).HeightOverride(64)]]
                        +SHorizontalBox::Slot().FillWidth(1).Padding(12,0,0,0)[SAssignNew(Meters,SVerticalBox)]]
                    +SVerticalBox::Slot().AutoHeight().Padding(0,4,0,0)[SAssignNew(Effects,SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(2,2))]]]]
                    +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(16,0,0,0)[LockButton(34)]);
        }
        if(!Compact)return;
        const auto PortraitData=Object(Player,TEXT("portrait")),Release=Object(View,TEXT("presentationRelease"));
        if(LastPortrait!=PortraitData || LastRelease!=Release)
        {LastPortrait=PortraitData;LastRelease=Release;Portrait->SetContent(MakePlayerPortrait(PortraitData,Release,64));}
        const auto Attributes=Player->TryGetField(TEXT("attributes"));
        if(LastAttributes!=Attributes)
        {
            LastAttributes=Attributes;Meters->ClearChildren();
            for(const auto& Entry:Array(Player,TEXT("attributes")))
            {
                const auto Data=Record(Entry);const auto Look=Object(Data,TEXT("presentation"));
                const auto Name=String(Data,TEXT("name"));const auto Symbol=String(Look,TEXT("icon")).Replace(TEXT("."),TEXT("-"));
                double V,Min,Max;const bool Known=SameWireText(String(Data,TEXT("status")),TEXT("known")) &&
                    SameWireText(String(Data,TEXT("display")),TEXT("meter")) && Number(Data,TEXT("value"),V)
                    && Number(Data,TEXT("min"),Min) && Number(Data,TEXT("max"),Max) && Max>Min;
                const auto Value=Known?FText::AsNumber(FMath::RoundToInt(V)).ToString():String(Data,TEXT("value"));
                auto Row=SNew(SHorizontalBox);
                const bool bCritical = Bool(Data, TEXT("critical"));
                const auto Unit = String(Data, TEXT("unit"));
                const auto DisplayValue = Unit.IsEmpty() || Value.IsEmpty() ? Value : Value + TEXT(" ") + Unit;
                Row->SetToolTip(MakeOpenLegendConditionTip(Data, DisplayValue));
                Meters->AddSlot().AutoHeight().Padding(0,1)[Row];
                Row->AddSlot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(16).HeightOverride(14)[SNew(SImage).Image(S.Icon(*Symbol))]];
                if(Known)
                    Row->AddSlot().FillWidth(1).VAlign(VAlign_Center).Padding(5,0)[
                        MakeOpenLegendConditionMeter((V-Min)/(Max-Min), String(Look,TEXT("color")), bCritical)];
                else Row->AddSlot().FillWidth(1)[SNew(STextBlock).Font(S.Body(10)).Text(FText::FromString(Name))];
                Row->AddSlot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(23)[SNew(STextBlock).Font(S.Body(10))
                    .ColorAndOpacity(OpenLegendConditionInk(bCritical)).Justification(ETextJustify::Right).Text(FText::FromString(DisplayValue.IsEmpty()?TEXT("Unknown"):DisplayValue))]];
            }
        }
        const auto States=Player->TryGetField(TEXT("statusEffects")), Scars=Player->TryGetField(TEXT("scars"));
        if(States!=LastEffects || Scars!=LastScars)
        {
            LastEffects=States;LastScars=Scars;Effects->ClearChildren();
            for(bool Timed : {false,true})
            {
                for(const auto& Entry:Array(Player,TEXT("statusEffects")))
                {
                    const auto E=Record(Entry);
                    if(Object(E,TEXT("timing")).IsValid()==Timed) AddEffect(E);
                }
                if(!Timed) for(const auto& Entry:Array(Player,TEXT("scars")))
                    Effects->AddSlot()[MakeOpenLegendInjuryIcon(Record(Entry), Open)];
            }
        }
    }
    void AddEffect(const FObject& Effect)
    {
        const auto Name=String(Effect,TEXT("label"));
        if(Name.IsEmpty())return;
        const auto Explanation=String(Effect,TEXT("explanation"));
        auto Icon=String(Effect,TEXT("icon")).Replace(TEXT("."),TEXT("-"));
        if(Icon.IsEmpty())Icon=TEXT("ui-condition");
        const auto Timing=Object(Effect,TEXT("timing"));
        const auto Tip=TAttribute<FText>::CreateLambda([Owner=Session,Timing,Name,Explanation]{
            FString Words=Explanation.IsEmpty()?Name:Name+TEXT(". ")+Explanation;
            if(const auto Clock=Object(Owner.IsValid()?Owner->GetView():nullptr,TEXT("clock")); Clock && Timing)
            {
                const double Rate=NumberOr(Clock,TEXT("baseRatio"),1)*NumberOr(Clock,TEXT("speed"),1);
                const double Left=FMath::Max(0.,NumberOr(Timing,TEXT("expiresAt"),0)-NumberOr(Clock,TEXT("seconds"),0));
                if(Rate>0) Words+=FString::Printf(TEXT(". %s%d seconds at the current speed"),Bool(Clock,TEXT("paused"))?TEXT("Paused; "):TEXT(""),FMath::CeilToInt(Left/Rate));
            }
            return FText::FromString(Words);
        });
        const auto& Style=FMenuStyle::Get();
        auto Layers=SNew(SOverlay);
        Layers->AddSlot()[SNew(SButton).ButtonStyle(&Style.Tile).ContentPadding(4)
            .AccessibleText(Tip).ToolTip(MakeJadeToolTip(Tip)).OnClicked_Lambda([Go=Open]{Go.ExecuteIfBound();return FReply::Handled();})[
                SNew(SImage).Image(Style.Icon(*Icon))]];
        if(Timing) Layers->AddSlot()[SNew(SStatusTime).Session(Session.Get()).Timing(Timing)];
        Effects->AddSlot()[SNew(SBox).WidthOverride(32).HeightOverride(32)[Layers]];
    }
    TSharedRef<SWidget> LockButton(float Size)
    {
        const auto& S=FMenuStyle::Get();
        const auto Hint=TAttribute<FText>::CreateLambda([Value=Locked]{return FText::FromString(
            Value.Get()?TEXT("Unlock camera angle"):TEXT("Lock camera angle"));});
        return SNew(SBox).WidthOverride(Size).HeightOverride(Size)[SNew(SButton).ButtonStyle(&S.Tile)
            .AccessibleText(Hint).ToolTip(MakeJadeToolTip(Hint)).ContentPadding(3)
            .OnClicked_Lambda([Go=Toggle]{Go.ExecuteIfBound();return FReply::Handled();})
            [SNew(SImage).Image_Lambda([Value=Locked]{return FMenuStyle::Get().Icon(TEXT("ui-lock-perspective"),Value.Get());})]];
    }
    FSimpleDelegate Toggle;
    TAttribute<bool> Locked;
    FObject LastHudFrame;
    TWeakObjectPtr<UOpenLegendSession> Session;
    FSimpleDelegate Open;
    TSharedPtr<SBox> Content,Portrait;
    TSharedPtr<SVerticalBox> Meters;
    TSharedPtr<SWrapBox> Effects;
    FObject LastPortrait,LastRelease;
    TSharedPtr<FJsonValue> LastAttributes,LastEffects,LastScars;
    bool bReady=false,bCompact=false;
};

TSharedRef<SWidget> FrameName(const FObject& Frame)
{
    return SNew(STextBlock).Font(FMenuStyle::Get().Body(14)).ColorAndOpacity(FMenuStyle::Get().Ink)
        .Text(FText::FromString(String(Frame, TEXT("name"))));
}
}

namespace
{
FLinearColor MeterColor(const FString& Role, bool bCritical)
{
    if (bCritical) return ConditionDanger;
    const auto Color = String(FFrameCatalog::Get().Colors, *Role);
    return Color.IsEmpty() ? FMenuStyle::Get().Gold : FLinearColor::FromSRGBColor(FColor::FromHex(Color));
}
}

TSharedRef<SWidget> MakeOpenLegendInjuryIcon(const OpenLegend::FObject& Injury, FSimpleDelegate OpenCharacter)
{
    const FString Name = String(Injury, TEXT("name"));
    if (Name.IsEmpty()) return SNullWidget::NullWidget;
    TArray<FString> Details{ Name };
    const FString Description = String(Injury, TEXT("description"));
    if (!Description.IsEmpty()) Details.Add(Description);
    double Remaining;
    if (Number(Injury, TEXT("treatmentsRemaining"), Remaining))
        Details.Add(FString::Printf(TEXT("Treatments remaining: %s"), *FText::AsNumber(Remaining).ToString()));
    const FText Words = FText::FromString(FString::Join(Details, TEXT("\n")));
    FString Icon = String(Injury, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
    if (Icon.IsEmpty()) Icon = TEXT("ui-condition");
    const auto& Style = FMenuStyle::Get();
    const auto Anchor = SNew(SMenuAnchor).OnGetMenuContent_Lambda([Words, &Style]
    {
        return SNew(SJadePane).Padding(12)[SNew(STextBlock).TextStyle(&Style.Label)
            .ColorAndOpacity(Style.Ink).WrapTextAt(275).Text(Words)];
    });
    Anchor->SetContent(SNew(SButton).ButtonStyle(&Style.Tile).ContentPadding(4)
        .ToolTip(MakeJadeToolTip(Words)).AccessibleText(Words)
        .OnClicked_Lambda([OpenCharacter, Weak = TWeakPtr<SMenuAnchor>(Anchor)]
        {
            if (OpenCharacter.IsBound()) OpenCharacter.Execute();
            else if (auto Menu = Weak.Pin()) Menu->SetIsOpen(Menu->ShouldOpenDueToClick());
            return FReply::Handled();
        })[SNew(SImage).Image(Style.Icon(*Icon))]);
    return SNew(SBox).WidthOverride(32).HeightOverride(32)[Anchor];
}

TSharedRef<IToolTip> MakeOpenLegendConditionTip(const OpenLegend::FObject& Attribute, const FString& DisplayValue)
{
    using namespace OpenLegend;
    const auto& Style = FMenuStyle::Get();
    auto Rows = SNew(SVerticalBox);
    Rows->AddSlot().AutoHeight()[SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Font(Style.Body(13)).Text(FText::FromString(String(Attribute, TEXT("name"))))]
        + SHorizontalBox::Slot().AutoWidth().Padding(8, 0)[SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(DisplayValue))]];
    const auto Detail = [&](const FString& Text, FLinearColor Ink)
    {
        if (!Text.IsEmpty()) Rows->AddSlot().AutoHeight().Padding(0, 4, 0, 0)[SNew(STextBlock)
            .TextStyle(&Style.Label).ColorAndOpacity(Ink).AutoWrapText(true).Text(FText::FromString(Text))];
    };
    double Min, Max;
    if (Number(Attribute, TEXT("min"), Min) && Number(Attribute, TEXT("max"), Max))
    {
        const auto Unit = String(Attribute, TEXT("unit"));
        const auto Suffix = Unit.IsEmpty() ? FString() : TEXT(" ") + Unit;
        Detail(FString::Printf(TEXT("Range: %s%s to %s%s"), *FText::AsNumber(Min).ToString(), *Suffix,
            *FText::AsNumber(Max).ToString(), *Suffix), Style.Muted);
    }
    Detail(String(Attribute, TEXT("condition")), OpenLegendConditionInk(Bool(Attribute, TEXT("critical"))));
    Detail(String(Attribute, TEXT("meaning")), Style.Muted);
    return WrapJadeToolTip(SNew(SBox).WidthOverride(268)[Rows]);
}

FLinearColor OpenLegendConditionInk(bool bCritical)
{
    return bCritical ? ConditionDanger : OpenLegend::FMenuStyle::Get().Ink;
}

TSharedRef<SWidget> MakeOpenLegendConditionMeter(double Fraction, const FString& ColorRole, bool bCritical)
{
    const auto Bar = MakeOpenLegendConditionBar();
    UpdateOpenLegendConditionBar(*Bar, Fraction, ColorRole, bCritical);
    return SNew(SBox).HeightOverride(6)[Bar];
}

TSharedRef<SProgressBar> MakeOpenLegendConditionBar()
{
    static const FSlateRoundedBoxBrush Fill(FLinearColor::White, 3.f);
    return SNew(SProgressBar).Percent(0.f).BarFillStyle(EProgressBarFillStyle::Scale)
        .FillImage(&Fill).BorderPadding(FVector2D::ZeroVector);
}

void UpdateOpenLegendConditionBar(SProgressBar& Bar, double Fraction, const FString& ColorRole, bool bCritical)
{
    static const auto Base = FLinearColor::FromSRGBColor(FColor(12, 16, 13));
    static const FSlateRoundedBoxBrush Track(Base, 3.f);
    static const FSlateRoundedBoxBrush WarningTrack(Base, 3.f, ConditionDanger, 1.f);
    Bar.SetPercent(TOptional<float>(FMath::Clamp(float(Fraction), 0.f, 1.f)));
    Bar.SetBackgroundImage(bCritical ? &WarningTrack : &Track);
    Bar.SetFillColorAndOpacity(MeterColor(ColorRole, bCritical));
}

TSharedRef<SWidget> MakeOpenLegendCharacterHud(UOpenLegendSession& Session, FSimpleDelegate OpenCharacter,
    FSimpleDelegate TogglePerspective, TAttribute<bool> Locked)
{
    return SNew(SConditionHud).Session(&Session).OpenCharacter(OpenCharacter).TogglePerspective(TogglePerspective).Locked(Locked);
}

TSharedRef<SWidget> MakeOpenLegendCharacterFrameSelector()
{
    using namespace OpenLegend;
    auto& Catalog = FFrameCatalog::Get();
    return SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
            [SNew(STextBlock).Text(FText::FromString(TEXT("Character frame"))).TextStyle(&FMenuStyle::Get().Label)]
        + SHorizontalBox::Slot().AutoWidth()[SNew(SComboBox<FObject>).ComboBoxStyle(&FMenuStyle::Get().Combo)
            .ItemStyle(&FMenuStyle::Get().ChoiceRow).ScrollBarStyle(&FMenuStyle::Get().ScrollBar).OptionsSource(&Catalog.Choices)
            .InitiallySelectedItem(Catalog.Current).OnGenerateWidget_Lambda([](FObject Choice) { return FrameName(Choice); })
            .OnSelectionChanged_Lambda([](FObject Choice, ESelectInfo::Type) { FFrameCatalog::Get().Select(Choice); })
            [SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([] {
                return FText::FromString(String(FFrameCatalog::Get().Current, TEXT("name")));
            })]];
}
