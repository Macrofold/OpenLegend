#include "OpenLegendCharacterFrame.h"
#include "OpenLegendArt.h"
#include "OpenLegendMenuStyle.h"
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
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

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
        for (const auto& Entry : Needs)
        {
            const auto Layout = Record(Entry);
            const FString Role = TEXT("meter.") + String(Layout, TEXT("need"));
            // The frame names its meter slots; only projected attributes can fill one.
            const auto* Match = Attributes.FindByPredicate([&Role](const auto& Field) {
                const auto Attribute = Record(Field);
                return SameWireText(String(Attribute, TEXT("display")), TEXT("meter"))
                    && SameWireText(String(Object(Attribute, TEXT("presentation")), TEXT("icon")), Role);
            });
            if (Match) Rows.Emplace(Layout, Record(*Match));
        }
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
        const auto Text = [&](int32 Depth, FVector2D At, const FString& Label, float Size) {
            FSlateDrawElement::MakeText(Out, Layer + Depth,
                Geometry.ToPaintGeometry(FVector2D(300, 30), FSlateLayoutTransform(Scale, At * Scale)),
                Label, Theme.Body(Size), ESlateDrawEffect::None, Theme.Ink);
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
                const auto ColorRole = String(Look, TEXT("color"));
                Box(3, Track, FVector2D(Extent.X * FMath::Clamp((Value - Min) / (Max - Min), 0., 1.), Extent.Y),
                    White, OpenLegendMeterColor(ColorRole));
                const auto ValueBox = Object(Layout, TEXT("value"));
                Text(4, FVector2D(NumberOr(ValueBox, TEXT("x"), Track.X), NumberOr(ValueBox, TEXT("y"), Track.Y) - 3),
                    FText::AsNumber(FMath::RoundToInt(Value)).ToString(), 10);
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

TSharedRef<SWidget> FrameName(const FObject& Frame)
{
    return SNew(STextBlock).Font(FMenuStyle::Get().Body(14)).ColorAndOpacity(FMenuStyle::Get().Ink)
        .Text(FText::FromString(String(Frame, TEXT("name"))));
}
}

FLinearColor OpenLegendMeterColor(const FString& Role)
{
    using namespace OpenLegend;
    const auto Color = String(FFrameCatalog::Get().Colors, *Role);
    return Color.IsEmpty() ? FMenuStyle::Get().Gold : FLinearColor::FromSRGBColor(FColor::FromHex(Color));
}

TSharedRef<SWidget> MakeOpenLegendCharacterHud(UOpenLegendSession& Session, FSimpleDelegate OpenCharacter)
{
    return SNew(SButton).ButtonStyle(FCoreStyle::Get(), "NoBorder").ContentPadding(0)
        .ToolTipText(FText::FromString(TEXT("Open Character")))
        .OnClicked_Lambda([OpenCharacter] { OpenCharacter.ExecuteIfBound(); return FReply::Handled(); })
        [SNew(SCharacterPlate).Session(&Session).Width(280)];
}

TSharedRef<SWidget> MakeOpenLegendCharacterFrame(UOpenLegendSession& Session, TSharedRef<SWidget> Content)
{
    using namespace OpenLegend;
    auto& Catalog = FFrameCatalog::Get();
    return SNew(SScrollBox)
        + SScrollBox::Slot().HAlign(HAlign_Center)[SNew(SCharacterPlate).Session(&Session).Width(390)]
        + SScrollBox::Slot().Padding(12, 6).HAlign(HAlign_Center)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
                [SNew(STextBlock).Text(FText::FromString(TEXT("Character frame"))).TextStyle(&FMenuStyle::Get().Label)]
            + SHorizontalBox::Slot().AutoWidth()[SNew(SComboBox<FObject>).OptionsSource(&Catalog.Choices)
                .InitiallySelectedItem(Catalog.Current).OnGenerateWidget_Lambda([](FObject Choice) { return FrameName(Choice); })
                .OnSelectionChanged_Lambda([](FObject Choice, ESelectInfo::Type) { FFrameCatalog::Get().Select(Choice); })
                [SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([] {
                    return FText::FromString(String(FFrameCatalog::Get().Current, TEXT("name")));
                })]]]
        + SScrollBox::Slot().Padding(12, 10)[Content];
}
