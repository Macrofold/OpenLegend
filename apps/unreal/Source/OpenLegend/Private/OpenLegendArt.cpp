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
namespace
{
FMutableGroomSpec ParseGroomSpec(const TCHAR* Section, const TCHAR* Key)
{
    FMutableGroomSpec Spec;
    FString Raw;
    if (!GConfig || !GConfig->GetString(Section, Key, Raw, GGameIni) || Raw.IsEmpty()) return Spec;
    TArray<FString> Parts;
    Raw.ParseIntoArray(Parts, TEXT("|"), false);
    if (Parts.IsValidIndex(0)) Spec.AssetPath = Parts[0];
    if (Parts.IsValidIndex(1)) Spec.BindingPath = Parts[1];
    if (Parts.IsValidIndex(2)) Spec.StrandsMaterialPath = Parts[2];
    if (Parts.IsValidIndex(3)) Spec.CardsMaterialPath = Parts[3];
    return Spec;
}

bool ParseColorRgba(const FString& Csv, FLinearColor& OutColor)
{
    TArray<FString> Comps;
    Csv.ParseIntoArray(Comps, TEXT(","), true);
    if (Comps.Num() < 3) return false;
    OutColor = FLinearColor(
        FCString::Atof(*Comps[0]),
        FCString::Atof(*Comps[1]),
        FCString::Atof(*Comps[2]),
        Comps.IsValidIndex(3) ? FCString::Atof(*Comps[3]) : 1.0f);
    return true;
}
}

const FMutableCharacterRegistry& MutableCharacterRegistry()
{
    static const FMutableCharacterRegistry Registry = []
    {
        FMutableCharacterRegistry Out;
        if (!GConfig) return Out;
        const TCHAR* Section = TEXT("OpenLegend.Art");
        GConfig->GetString(Section, TEXT("MutableCharacterObject"), Out.CharacterObjectPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableFallbackObject"), Out.FallbackObjectPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableBodyDriverMesh"), Out.BodyDriverMeshPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableHeadDriverMesh"), Out.HeadDriverMeshPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableIdleAnim"), Out.IdleAnimPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableWalkAnim"), Out.WalkAnimPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableRunAnim"), Out.RunAnimPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableHeadIdleAnim"), Out.HeadIdleAnimPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableHeadWalkAnim"), Out.HeadWalkAnimPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableHeadRunAnim"), Out.HeadRunAnimPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableHeadSyncAnimBP"), Out.HeadSyncAnimBPPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutablePlateRbanAnimBP"), Out.PlateRbanAnimBPPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutablePlateRbanPhysics"), Out.PlateRbanPhysicsPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableBodyPhysics"), Out.BodyPhysicsPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableClothCollisionPhysics"), Out.ClothCollisionPhysicsPath, GGameIni);
        GConfig->GetString(Section, TEXT("MutableWetStatusId"), Out.WetStatusId, GGameIni);
        double RefHeight = 203.19;
        if (GConfig->GetDouble(Section, TEXT("MutableReferenceHeightCm"), RefHeight, GGameIni) && RefHeight > 50.0)
            Out.ReferenceHeightCm = RefHeight;
        double Yaw = -90.0;
        if (GConfig->GetDouble(Section, TEXT("MutableModelYaw"), Yaw, GGameIni) && FMath::IsFinite(Yaw))
            Out.ModelYaw = Yaw;

        Out.Eyebrows = ParseGroomSpec(Section, TEXT("MutableGroomEyebrows"));
        Out.Eyelashes = ParseGroomSpec(Section, TEXT("MutableGroomEyelashes"));
        Out.Hair = ParseGroomSpec(Section, TEXT("MutableGroomHair"));
        Out.HairHatFlat = ParseGroomSpec(Section, TEXT("MutableGroomHairHatFlat"));

        TArray<FString> Entries;
        GConfig->GetArray(Section, TEXT("MutableChaosCloth"), Entries, GGameIni);
        for (const FString& Entry : Entries)
        {
            FString Key, AssetPath;
            if (Entry.Split(TEXT("|"), &Key, &AssetPath) && !Key.IsEmpty() && !AssetPath.IsEmpty())
                Out.ChaosClothPairings.Add(Key, AssetPath);
        }

        Entries.Reset();
        GConfig->GetArray(Section, TEXT("MutableDye"), Entries, GGameIni);
        for (const FString& Entry : Entries)
        {
            FString Name, Rgba;
            FLinearColor Color;
            if (Entry.Split(TEXT("|"), &Name, &Rgba) && ParseColorRgba(Rgba, Color))
                Out.DyePresets.Add(Name, Color);
        }

        // Format: appearance|muscle|fullness|statureM|showHair|dyeName|wear|slot:option,slot:option[|melaninRgba|undertoneRgba|irisRgba]
        Entries.Reset();
        GConfig->GetArray(Section, TEXT("MutableProfile"), Entries, GGameIni);
        for (const FString& Entry : Entries)
        {
            TArray<FString> Parts;
            Entry.ParseIntoArray(Parts, TEXT("|"), false);
            if (Parts.Num() < 8 || Parts[0].IsEmpty()) continue;
            FMutableCharacterProfile Profile;
            Profile.MuscleMass = FMath::Clamp(FCString::Atof(*Parts[1]), 0.0f, 1.0f);
            Profile.Fullness = FMath::Clamp(FCString::Atof(*Parts[2]), 0.0f, 1.0f);
            Profile.StatureMetres = FMath::Clamp(FCString::Atof(*Parts[3]), 1.4f, 2.2f);
            Profile.bShowHair = Parts[4] == TEXT("1") || Parts[4].Equals(TEXT("true"), ESearchCase::IgnoreCase);
            Profile.DyeName = Parts[5];
            Profile.WearAmount = FMath::Clamp(FCString::Atof(*Parts[6]), 0.0f, 1.0f);
            if (!Parts[7].IsEmpty())
            {
                TArray<FString> Pairs;
                Parts[7].ParseIntoArray(Pairs, TEXT(","), true);
                for (const FString& Pair : Pairs)
                {
                    FString Slot, Option;
                    if (Pair.Split(TEXT(":"), &Slot, &Option) && !Slot.IsEmpty() && !Option.IsEmpty())
                        Profile.DefaultWardrobe.Add(Slot, Option);
                }
            }
            if (Parts.IsValidIndex(8) && !Parts[8].IsEmpty()) ParseColorRgba(Parts[8], Profile.MelaninTint);
            if (Parts.IsValidIndex(9) && !Parts[9].IsEmpty()) ParseColorRgba(Parts[9], Profile.UndertoneTint);
            if (Parts.IsValidIndex(10) && !Parts[10].IsEmpty()) ParseColorRgba(Parts[10], Profile.IrisTint);
            Out.Profiles.Add(Parts[0], MoveTemp(Profile));
        }

        // Format: itemDefinitionId|WardrobeSlot|OptionName
        Entries.Reset();
        GConfig->GetArray(Section, TEXT("MutableEquipment"), Entries, GGameIni);
        for (const FString& Entry : Entries)
        {
            TArray<FString> Parts;
            Entry.ParseIntoArray(Parts, TEXT("|"), false);
            if (Parts.Num() == 3 && !Parts[0].IsEmpty() && !Parts[1].IsEmpty() && !Parts[2].IsEmpty())
                Out.EquipmentByDefinition.Add(Parts[0], FMutableEquipmentOption{Parts[1], Parts[2]});
        }

        // Format: equipmentPortId|WardrobeSlot1,WardrobeSlot2
        Entries.Reset();
        GConfig->GetArray(Section, TEXT("MutablePortSlots"), Entries, GGameIni);
        for (const FString& Entry : Entries)
        {
            FString PortId, SlotsCsv;
            if (Entry.Split(TEXT("|"), &PortId, &SlotsCsv) && !PortId.IsEmpty() && !SlotsCsv.IsEmpty())
            {
                TArray<FString> Slots;
                SlotsCsv.ParseIntoArray(Slots, TEXT(","), true);
                if (!Slots.IsEmpty()) Out.PortToWardrobeSlots.Add(PortId, MoveTemp(Slots));
            }
        }
        return Out;
    }();
    return Registry;
}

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
    // Materials without released art have a picture of the pile they make on the ground.
    if (!Path) Path = IllustrationTexture(TEXT("item:") + String(Item, TEXT("definitionId")));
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
