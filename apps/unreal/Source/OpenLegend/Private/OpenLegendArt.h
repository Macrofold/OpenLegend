#pragma once

#include "OpenLegendJson.h"

class SWidget;

namespace OpenLegend
{
// Data-driven UE 5.8 Mutable character & modular wardrobe bindings read from
// [OpenLegend.Art] in DefaultGame.ini (authored by package.py from the selected
// art recipe; engine code never hardcodes bundled-world character or item IDs).
struct FMutableGroomSpec
{
    FString AssetPath;
    FString BindingPath;
    FString StrandsMaterialPath;
    FString CardsMaterialPath;
};

struct FMutableCharacterProfile
{
    float MuscleMass = 0.5f;
    float Fullness = 0.0f;
    float StatureMetres = 1.78f;
    bool bShowHair = true;
    FString DyeName;
    float WearAmount = 0.0f;
    FLinearColor MelaninTint = FLinearColor(0.86f, 0.78f, 0.71f, 1.0f);
    FLinearColor UndertoneTint = FLinearColor(1.03f, 0.97f, 0.92f, 1.0f);
    FLinearColor IrisTint = FLinearColor(0.72f, 0.86f, 0.94f, 1.0f);
    TMap<FString, FString> DefaultWardrobe;
};

struct FMutableEquipmentOption
{
    FString Slot;
    FString Option;
};

struct FMutableCharacterRegistry
{
    FString CharacterObjectPath;
    FString FallbackObjectPath;
    FString BodyDriverMeshPath;
    FString HeadDriverMeshPath;
    FString IdleAnimPath;
    FString WalkAnimPath;
    FString RunAnimPath;
    FString HeadIdleAnimPath;
    FString HeadWalkAnimPath;
    FString HeadRunAnimPath;
    FString HeadSyncAnimBPPath;
    FString PlateRbanAnimBPPath;
    FString PlateRbanPhysicsPath;
    FString BodyPhysicsPath;
    FString ClothCollisionPhysicsPath;
    FString WetStatusId;
    double ReferenceHeightCm = 203.19;
    double ModelYaw = -90.0;
    FMutableGroomSpec Eyebrows;
    FMutableGroomSpec Eyelashes;
    FMutableGroomSpec Hair;
    FMutableGroomSpec HairHatFlat;
    TMap<FString, FString> ChaosClothPairings;
    TMap<FString, FLinearColor> DyePresets;
    TWireStringMap<FMutableCharacterProfile> Profiles;
    TWireStringMap<FMutableEquipmentOption> EquipmentByDefinition;
    TWireStringMap<TArray<FString>> PortToWardrobeSlots;

    bool IsConfigured() const { return !CharacterObjectPath.IsEmpty() && !Profiles.IsEmpty(); }
};

const FMutableCharacterRegistry& MutableCharacterRegistry();

// Match the scoped view to the five identity fields in the installed art manifest.
bool IsInstalledArtRelease(const FObject& Release);

// Loads only the figure/portrait explicitly supplied by the current player projection.
TSharedRef<SWidget> MakePlayerFigure(const FObject& Portrait, bool bInstalledRelease, float Size);

TSharedRef<SWidget> MakePlayerPortrait(const FObject& Portrait, const FObject& Release, float Size);

FString InstalledIllustrationPath(const FString& Source, const FObject& Release);

// Request this visible inventory item's cooked texture on first display. The widget
// retains the stream handle while mounted and releases it when its page closes.
TSharedRef<SWidget> MakeItemArt(const FObject& Item, bool bInstalledRelease, float Size, bool bDetail = false);
// Recipe cards use their shared category icon if the item has no installed icon or illustration.
TSharedRef<SWidget> MakeItemArt(const FObject& Item, bool bInstalledRelease, float Size, bool bDetail, const TCHAR* FallbackIcon);
}
