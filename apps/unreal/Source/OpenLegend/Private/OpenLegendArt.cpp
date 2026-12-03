#include "OpenLegendArt.h"
#include "OpenLegendMenuStyle.h"

#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/Texture2D.h"
#include "Misc/ConfigCacheIni.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace OpenLegend
{
bool IsInstalledArtRelease(const FObject& Release)
{
    if (!Release || !GConfig) return false;
    static const TArray<FString> Identity = []
    {
        TArray<FString> Values;
        for (const TCHAR* Field : {TEXT("OwnerKind"), TEXT("OwnerId"), TEXT("AssetId"),
                 TEXT("RevisionId"), TEXT("ManifestSha256")})
        {
            FString Value;
            if (!GConfig->GetString(TEXT("OpenLegend.Art"), Field, Value, GGameIni) || Value.IsEmpty()) break;
            Values.Add(MoveTemp(Value));
        }
        return Values;
    }();
    const auto Owner = Object(Release, TEXT("owner"));
    return Identity.Num() == 5 && SameWireText(Identity[0], String(Owner, TEXT("kind")))
        && SameWireText(Identity[1], String(Owner, TEXT("id")))
        && SameWireText(Identity[2], String(Release, TEXT("assetId")))
        && SameWireText(Identity[3], String(Release, TEXT("revisionId")))
        && SameWireText(Identity[4], String(Release, TEXT("manifestSha256")));
}

namespace
{
const FString* IllustrationTexture(const FString& Source)
{
    if (Source.IsEmpty()) return nullptr;
    static const auto Files = []
    {
        TWireStringMap<FString> Table;
        TArray<FString> Entries;
        GConfig->GetArray(TEXT("OpenLegend.Art"), TEXT("ReaderArt"), Entries, GGameIni);
        Table.Reserve(Entries.Num());
        for (const auto& Entry : Entries)
        {
            FString Key, Path;
            if (Entry.Split(TEXT("|"), &Key, &Path)) Table.FindOrAdd(MoveTemp(Key), MoveTemp(Path));
        }
        return Table;
    }();
    return Files.Find(Source);
}

class SItemArt final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SItemArt) {} SLATE_END_ARGS()
    void Construct(const FArguments&, const FString& Path, const FString& Icon, float Size, float Height = 0, FString IfMissing = {})
    {
        Fallback = MoveTemp(IfMissing);
        ChildSlot[SNew(SBox).WidthOverride(Size).HeightOverride(Height > 0 ? Height : Size)[
            SNew(SScaleBox).Stretch(EStretch::ScaleToFit)[SAssignNew(Image, SImage).Image(FMenuStyle::Get().Icon(*Icon))]]];
        Handle = UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(Path),
            FStreamableDelegate::CreateSP(this, &SItemArt::Ready));
    }
private:
    void Ready()
    {
        if (auto* Texture = Handle ? Cast<UTexture2D>(Handle->GetLoadedAsset()) : nullptr)
        {
            Brush.ImageSize = FVector2f(Texture->GetSizeX(), Texture->GetSizeY());
            Brush.SetResourceObject(Texture);
            Image->SetImage(&Brush);
        }
        else if (!Fallback.IsEmpty())
        {
            const FString Next = MoveTemp(Fallback);
            Fallback.Reset();
            Handle = UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(Next),
                FStreamableDelegate::CreateSP(this, &SItemArt::Ready));
        }
    }
    FString Fallback;
    TSharedPtr<FStreamableHandle> Handle;
    TSharedPtr<SImage> Image;
    FSlateBrush Brush;
};
}

FString InstalledIllustrationPath(const FString& Source, const FObject& Release)
{
    if (IsInstalledArtRelease(Release))
        if (const auto* Path = IllustrationTexture(Source)) return *Path;
    return {};
}

TSharedRef<SWidget> MakePlayerPortrait(const FObject& Portrait, const FObject& Release, float Size)
{
    const auto Path = InstalledIllustrationPath(String(Portrait, TEXT("path")), Release);
    if (Path.IsEmpty()) return SNullWidget::NullWidget;
    return SNew(SItemArt, Path, FString(TEXT("ui-character")), Size);
}

TSharedRef<SWidget> MakePlayerFigure(const FObject& Portrait, bool bInstalledRelease, float Size)
{
    if (bInstalledRelease)
    {
        const auto* Head = IllustrationTexture(String(Portrait, TEXT("path")));
        if (const auto* Figure = IllustrationTexture(String(Portrait, TEXT("figurePath"))))
            return SNew(SItemArt, *Figure, FString(), Size, Size * (560.f / 227.f), Head ? *Head : FString());
        if (Head) return SNew(SItemArt, *Head, FString(), Size);
    }
    return SNullWidget::NullWidget;
}

TSharedRef<SWidget> MakeItemArt(const FObject& Item, bool bInstalledRelease, float Size, bool bDetail)
{
    return MakeItemArt(Item, bInstalledRelease, Size, bDetail, nullptr);
}

TSharedRef<SWidget> MakeItemArt(const FObject& Item, bool bInstalledRelease, float Size, bool bDetail, const TCHAR* FallbackIcon)
{
    FString Icon = String(Item, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
    const auto& Style = FMenuStyle::Get();
    const auto* Brush = Style.Icon(*Icon);
    if (FallbackIcon && Brush->DrawAs == ESlateBrushDrawType::NoDrawType)
    {
        Icon = FallbackIcon;
        Brush = Style.Icon(*Icon);
    }
    const auto Art = Object(Item, TEXT("art"));
    const FString* Path = bInstalledRelease && bDetail ? IllustrationTexture(String(Art, TEXT("detailPath"))) : nullptr;
    if (bInstalledRelease && !Path) Path = IllustrationTexture(String(Art, TEXT("path")));
    if (Path) return SNew(SItemArt, *Path, Icon, Size);
    bool bReleasedSymbol = false;
    if (bInstalledRelease)
    {
        // The game can reference a released menu symbol as item art. Resolve
        // it through the cooked catalogue, just like an authored menu icon.
        FString Source = String(Art, TEXT("path"));
        if (Source.RemoveFromStart(TEXT("apps/client/src/design-system/gildmoss/icons/svg/silver/"), ESearchCase::CaseSensitive)
            && Source.RemoveFromEnd(TEXT(".svg"), ESearchCase::CaseSensitive))
        {
            const auto* Symbol = Style.Icon(*Source);
            if (Symbol->DrawAs != ESlateBrushDrawType::NoDrawType)
            {
                Brush = Symbol;
                bReleasedSymbol = true;
            }
        }
    }
    if (Brush->DrawAs != ESlateBrushDrawType::NoDrawType)
    {
        // A released SVG in a slot uses its authored icon dimensions inside
        // the same square reserved for an illustration.
        const bool bCompactIcon = !bDetail && (bReleasedSymbol || FallbackIcon);
        return SNew(SBox).WidthOverride(Size).HeightOverride(Size)
            .HAlign(bCompactIcon ? HAlign_Center : HAlign_Fill).VAlign(bCompactIcon ? VAlign_Center : VAlign_Fill)[SNew(SImage).Image(Brush)];
    }
    FString Label = String(Item, TEXT("name"));
    if (Label.IsEmpty()) Label = String(Item, TEXT("label"));
    return SNew(SBox).WidthOverride(Size).HeightOverride(Size).HAlign(HAlign_Center).VAlign(VAlign_Center)[
        SNew(STextBlock).Font(Style.Title(FMath::Min(24.f, Size * .55f))).ColorAndOpacity(Style.Ink)
        .Text(FText::FromString(Label.Left(1).ToUpper()))];
}
}
