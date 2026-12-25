#pragma once

#include "GameFramework/Actor.h"
#include "OpenLegendJson.h"
#include "OpenLegendHorizon.h"
#include "OpenLegendMutableCharacter.h"
#include "OpenLegendSettings.h"
#include "OpenLegendWeather.h"
#include "TimerManager.h"
#include "OpenLegendScene.generated.h"

class UAnimationAsset;
class UAnimSequenceBase;
class UBillboardComponent;
class UBoxComponent;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class ULineBatchComponent;
class UMeshComponent;
class UMaterialInterface;
class USkyAtmosphereComponent;
class UVolumetricCloudComponent;
class USkyLightComponent;
class UPointLightComponent;
class UPostProcessComponent;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;
class UStaticMesh;
struct FCollisionQueryParams;
enum class EOpenLegendOpeningFrame : uint8 { Preparing, Ready, Unavailable };
UCLASS()
class AOpenLegendScene final : public AActor
{
    GENERATED_BODY()

public:
    AOpenLegendScene();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    void Apply(const OpenLegend::FObject& View);
    void Clear();
    bool CanPreviewDaylight(const OpenLegend::FObject& View) const;
    TOptional<double> PreviewHour(const OpenLegend::FObject& View) const;
    // Zero toggles the lock. An hour step also locks the preview.
    bool ChangeDaylightPreview(const OpenLegend::FObject& View, int32 HourStep);
    // Poll only while opening the world. Checks this scene's installed draw components.
    EOpenLegendOpeningFrame OpeningFrameState() const;
    void DisplaySelf(const FVector& Foot, double Yaw);
    void SetSightGuide(bool bEnabled);
    void SetHearingGuide(bool bEnabled);
    void SetRevealPreferences(const FOpenLegendReveal& Preferences);
    void SetHeldReveal(bool bHeld);
    void SetHoveredContact(const FString& Contact);
    // Sweep the permitted supports, solids and optional bodies along a movement leg.
    // Foot and Support receive the legal prefix. A caller watching a blocked hold can
    // retain the returned public body weakly and recheck when its collision bounds change.
    // With bTimed the budget and output use metres at neutral pace.
    // Otherwise both measure physical distance, including ramp seams.
    bool ConstrainStep(FVector& Foot, FString& Support, const FVector2D& Direction,
        double Metres, double Diameter, double Height, double MaxSlope, bool bPreviewContacts = false,
        UPrimitiveComponent** OutBlockingBody = nullptr, double* OutTravelledMetres = nullptr,
        FVector2D* OutWallNormal = nullptr, bool bTimed = false) const;
    // Cost in neutral metres of a confirmed straight step on one support.
    // Missing footing precludes an inference about undisclosed obstructions.
    TOptional<double> StraightTravelCost(const FString& Support, const FVector& From, const FVector& To) const;
    struct FSteeringStep
    {
        double ConsumedGameSeconds = 0.;
        FVector2D LastDirection = FVector2D::ZeroVector;
        UPrimitiveComponent* BlockingBody = nullptr;
        bool bComplete = false, bSlid = false;
    };
    // Apply a straight supported sweep and, only at a fixed wall face, one swept
    // tangent. Both legs pay game seconds at each permitted footing boundary.
    FSteeringStep SteerStep(FVector& Foot, FString& Support, const FVector2D& Direction,
        double Seconds, double Pace, double Diameter, double Height, double MaxSlope) const;
    // Bounded correction to an already confirmed pose after a key takeover.
    FSteeringStep SlideCorrection(FVector& Foot, FString& Support, const FVector& Destination,
        double Metres, double Diameter, double Height, double MaxSlope) const;
    // Consume the available 3D travel distance along one named route leg. A partial
    // step stays on its starting support. Only reaching the waypoint selects its support.
    bool AdvanceWalkWaypoint(FVector& Foot, FString& Support, const FVector& Target, const FString& TargetSupport,
        double& RemainingMetres, double Diameter, double Height, double MaxSlope) const;
    FString ContactAt(const FHitResult& Hit) const;
    // Context menus may hit the player's body. Camera, movement and attack traces ignore it.
    bool HitsOwnBody(const FVector& Start, const FVector& End) const;
    FVector DisplayedAttackOrigin() const;
    bool HasFittedCombat() const { return !FittedContacts.IsEmpty(); }
    struct FCombatPick
    {
        FVector Position;
        FString Contact, PoseReference;
        double At, Distance;
    };
    // Collect current fitted hits at the displayed world time and exclude only
    // those bodies' coarse proxies from the subsequent cover trace.
    TOptional<FCombatPick> PickFittedCombat(const FVector& Start, const FVector& Direction,
        double Range, FCollisionQueryParams& Cover) const;
    OpenLegend::FObject CurrentContact(const FString& PublicId) const;
    // Current sight contacts only. A valid offscreen point can still supply
    // an arrow, but a hidden or unrendered body cannot anchor overhead text.
    bool SpeechHead(bool bSelf, const FString& ContactId, FVector& Head, bool& bRendered) const;
    bool HasBodyHealthBars() const { return OwnHealth.IsSet() || !ContactHealth.IsEmpty(); }
    // Paint only known injury or recent recovery at the bodies' rendered head positions.
    void VisitBodyHealthBars(TFunctionRef<void(const FVector&, float)> Paint) const;
    // Copies and sorts the currently visible choices. Reuse the result until
    // the revision changes when a member or its displayed label changes.
    TArray<TPair<FString, FString>> ContactChoices() const;
    uint64 ContactChoicesRevision() const { return ChoicesRevision; }
    uint64 CameraGeometryRevision() const { return GeometryRevision; }
    FString SupportAt(const FHitResult& Hit) const;
    FString BlockerAt(const FHitResult& Hit) const;
    // Draw the latest checked construction geometry. Preview lines never enter collision or picking.
    void ShowConstructionPreview(const OpenLegend::FObject& Preview);
#if !UE_BUILD_SHIPPING
    // Development-only visual inspection hooks for in-world Mutable wardrobe/build/lighting verification.
    void SetDevMutableOverride(const TOptional<OpenLegend::FMutableWardrobeState>& Override);
    void SetDevGaitOverride(TOptional<OpenLegend::EMotionGait> Override, float PausePhase = -1.f);
    void SetDevTimeOfDayOverride(TOptional<double> HourOverride, bool bForceHearthLight);
    void SetDevCrowdCount(int32 ExtraCount);
    bool AreAllMutableCharactersReady() const;
    int32 ActiveMutableCharacterCount() const;
    TOptional<OpenLegend::FMutableWardrobeState> CurrentOwnMutableState() const;
    FVector OwnSceneFoot() const { return OwnSceneLocation; }
    double OwnSceneHeadingYaw() const { return OwnSceneYaw; }
#endif

private:
    struct FSurface
    {
        FString Id;
        double MinX, MaxX, MinZ, MaxZ, Y, SlopeX, SlopeZ;
        bool bTerrain;
        double PaceFactor = 1.;
        TWeakObjectPtr<UPrimitiveComponent> Mesh;
        TArray<int32, TInlineAllocator<4>> SeamCandidates;
        double Thickness = 0.;
        TOptional<double> SolidBase;
        bool bRiverMesh = false;
        // Outward unit normal in world X/Z. Rectangles have no diagonal.
        FVector2D DiagonalNormal = FVector2D::ZeroVector;
        bool HasDiagonal() const { return DiagonalNormal.X != 0.; }
        double DiagonalGap(const FVector& Point) const;
        double GradeArea(double X, double Z, double Radius) const;
        bool ClearsTop(const FVector& From, const FVector& To, double Radius, double Height, double Tolerance) const;
        bool Contains(const FVector& Point) const;
        double HeightAt(const FVector& Point) const;
        double DistanceToEdge(const FVector& Point, const FVector2D& Direction) const;
    };

    struct FSceneryPlacement
    {
        FString Key;
        FVector Foot;
        double Width, Height, Seed;
        bool bShadow;

        // Keep wake tests and the seated height of the stone scans together.
        double StoneSink() const { return Height * (Height < .43 ? .28 : .16); }
        double SlopeSink(const FSurface& Floor) const
        {
            const double Gradient = FMath::Sqrt(FMath::Square(Floor.SlopeX) + FMath::Square(Floor.SlopeZ));
            return FMath::Min(Height * .22, .45 * Width * Gradient);
        }
    };

    struct FInstalledModel
    {
        FString Assets;
        double Yaw = 0;
        struct FGait
        {
            FString Path;
            double MinSpeed, StrideMetres, FastestCycleSeconds;
            mutable TWeakObjectPtr<UAnimationAsset> Clip;
        };
        TArray<FGait> Gaits;
        FString StrikePath;
        FString FitDigest;
        struct FAttachmentMount
        {
            TWeakObjectPtr<UStaticMesh> Mesh;
            FName Bone;
            FTransform Transform;
            FString Item;
        };
        TOptional<FAttachmentMount> GuardMount, StrikeMount, WornMount;
        struct FFittedClip
        {
            FString Asset;
            bool bLooping;
            mutable TWeakObjectPtr<UAnimationAsset> Loaded;
        };
        OpenLegend::TWireStringMap<FFittedClip> FittedClips;
    };

    struct FBodyArt
    {
        TArray<TWeakObjectPtr<UMeshComponent>> Parts;
        TWeakObjectPtr<UBillboardComponent> Illustration;
        TWeakObjectPtr<UStaticMeshComponent> PictureMask;
        TWeakObjectPtr<UStaticMeshComponent> FireVolume;
        TWeakObjectPtr<UStaticMeshComponent> HeldGuard, HeldStrike, WornAttachment;
        TWeakObjectPtr<UAnimationAsset> Idle, Run, Strike;
        const FInstalledModel::FGait* Gait = nullptr;
        TOptional<double> StrikePhase;
        TWeakObjectPtr<UAnimationAsset> FittedClip;
        const FInstalledModel* Model = nullptr;
        TUniquePtr<OpenLegend::FMutableCharacterRuntime> Mutable;
        FString MutableAppearanceKey;
        OpenLegend::EMotionGait MutableGait = OpenLegend::EMotionGait::Idle;
        TOptional<double> FittedPhase;
        FTimerHandle IdleTimer;
        bool bMoving = false;
        bool bGaitHeld = false;
        double RunPhase = 0;
        bool bLying = false;
        FString Paths;
        FVector Offset = FVector::ZeroVector;
        double ModelYaw = 0;
        double ModelHeight = 0;
        double PictureHeight = 0;
        double Height = 0;
        float Wet = 0.f, Snowy = 0.f; // How far the weather has settled on this figure, 0 to 1.

        bool UsesGaits() const { return Model && !Model->Gaits.IsEmpty(); }
        bool PlaysFreely() const { return !bGaitHeld && !(bMoving && UsesGaits()); }
        UAnimationAsset* TravelClip() const { return Gait ? Gait->Clip.Get() : Run.Get(); }
    };

    struct FContact
    {
        struct FPathPoint
        {
            double At = 0;
            FVector Foot = FVector::ZeroVector;
        };
        struct FWitnessedPath
        {
            TArray<FPathPoint> Points;
            double At = 0;
            double Rate = 0;
            double BaseRate = 0;
            double DelaySeconds = 0;

            bool HasTravel() const { return At < Points.Last().At; }
        };
        struct FSnapshotStep
        {
            FVector StartFoot;
            double StartYaw;
            double Duration;
            double ClipUntil;
            double Elapsed = 0;
        };

        TWeakObjectPtr<UStaticMeshComponent> Mesh;
        TWeakObjectPtr<UBoxComponent> WalkBlocker;
        TArray<TWeakObjectPtr<UPrimitiveComponent>> AssemblyPieces;
        FVector Foot = FVector::ZeroVector, ShownFoot = FVector::ZeroVector;
        double ShownYaw = 0, TurnStart = 0, TurnTarget = 0, TurnElapsed = 0;
        double Heading = 0, Width = 0, Height = 0;
        double SampleTime = 0;
        bool bArtOnlyTurn = false;
        bool bObservedMoving = false;
        bool bUsesProvedMotion = false;
        TOptional<double> FootMeasuredAt;
        FString SupportSurfaceId;
        TOptional<FWitnessedPath> WitnessedPath;
        TOptional<FSnapshotStep> SnapshotStep;
        OpenLegend::FObject Projection;
        struct FCombatShape
        {
            FVector Center, EndCenter;
            double Radius;
        };
        struct FCombatPose
        {
            struct FShapeKnot
            {
                double At = 0;
                TArray<FVector> Centers;
            };
            FString Reference;
            FString FitDigest;
            FString StrikeAttachment;
            double From = 0, Until = 0, At = 0;
            FVector FromRoot, UntilRoot;
            TArray<FCombatShape> Shapes;
            TArray<FShapeKnot> ShapeKnots;
            TWeakObjectPtr<UAnimationAsset> Animation;
            double FromPhase = 0, UntilPhase = 0;
            TOptional<double> FromHeading, UntilHeading;
            double Reach = 0;
            bool bLooping = false;
            bool bGuard = false;
        };
        TOptional<FCombatPose> CombatPose;
        TOptional<FCombatPose> PreviousCombatPose;
        FBodyArt Art;
    };

    struct FHealthBar
    {
        FString Meter;
        double Version = 0;
        double RecoveredUntil = 0;
        float Fraction = 0;
        bool bInjured = false;
        bool IsActive(double Now) const { return bInjured || RecoveredUntil > Now; }
    };

    static TOptional<FHealthBar> BodyHealth(const OpenLegend::FObject& Source, const FHealthBar* Previous);
    OpenLegend::TWireStringMap<FHealthBar> ContactHealth;
    TOptional<FHealthBar> OwnHealth;
    TSharedPtr<FJsonValue> OwnHealthAttributes;
    double OwnHealthLife = -1;

    struct FSight
    {
        FVector Foot;
        int32 Support = INDEX_NONE;
        double Radius = 0, Aperture = 0, Heading = 0, Eye = 0, ReferenceHeight = 0;
        bool operator==(const FSight&) const = default;
    };

    UPROPERTY()
    TObjectPtr<UStaticMesh> BodyShape;
    UPROPERTY()
    TObjectPtr<UStaticMesh> BoxShape;
    UPROPERTY()
    TObjectPtr<UStaticMeshComponent> OwnBody;
    UPROPERTY()
    TObjectPtr<ULineBatchComponent> SightOutline;
    UPROPERTY()
    TObjectPtr<UDirectionalLightComponent> Sun;
    UPROPERTY()
    TObjectPtr<UDirectionalLightComponent> Moon;
    UPROPERTY()
    TObjectPtr<USkyAtmosphereComponent> Sky;
    UPROPERTY()
    TObjectPtr<UVolumetricCloudComponent> Clouds;
    UPROPERTY()
    TObjectPtr<UExponentialHeightFogComponent> Horizon;
    UPROPERTY()
    TObjectPtr<USkyLightComponent> Ambient;
    UPROPERTY()
    TObjectPtr<UOpenLegendWeather> Weather;
    UPROPERTY()
    TObjectPtr<UDirectionalLightComponent> FlashLight;
    UPROPERTY()
    TObjectPtr<UPostProcessComponent> MistPass;
    UPROPERTY()
    TObjectPtr<UMaterialInstanceDynamic> MistPaint;
    UPROPERTY()
    TObjectPtr<UMaterialInterface> CoatPaint;
    UPROPERTY()
    TObjectPtr<UMaterialInterface> TerrainMaterial;
    UPROPERTY()
    TObjectPtr<UMaterialInterface> RiverMaterial;
    UPROPERTY()
    TObjectPtr<UMaterialInstanceDynamic> FirePaint;
    TWeakObjectPtr<UMaterialInstanceDynamic> RiverPaint;
    FString ChannelTerrain, RiverStone, RiverGrass, RiverFern, HillTree, RidgeFir, HillShrub;
    const FString LowGrass = TEXT("lowGrass"), BloomGrass = TEXT("bloomGrass");
    // The same visual patch masks near ground cover and opens the distant tree line.
    TOptional<FVector2D> FordCentre;
    TBitArray<> WadingCells;
    TOptional<FVector> LastWaterStep;
    float WaterDaylight = 1.f;
    // At rest store the held material time, in motion store the offset to game time.
    float RippleOffset = 0.f;
    OpenLegend::TWireStringMap<FColor> StructureColors;
    enum class EFinish : uint8 { Plain, Bedded, Sawn };
    OpenLegend::TWireStringMap<EFinish> SurfaceFinishes;
    TArray<FString> CanopyKeys, EmbeddedKeys;
    // Shared ordinals in the meadow and riverbank planting passes.
    enum ESward { SwardFine, SwardShortTurf, SwardOats, SwardGroundLeaf, SwardYellow, SwardPink };
    TArray<FString> Sward, Brush, StoneForms, FloorForms;
    bool bLandscapeHorizon = false;
    FVector2D ValleyCenters{-1., -1.};
    UPROPERTY()
    TMap<uint64, TObjectPtr<UMaterialInterface>> SolidPaints;
    using FWalkingPlanes = TArray<FPlane, TInlineAllocator<6>>;
    // Public convex movement solids in the same world-centimetre basis as the sweeps.
    TMap<TWeakObjectPtr<UPrimitiveComponent>, FWalkingPlanes> WalkingPlanes;
    TArray<TWeakObjectPtr<UPrimitiveComponent>> Geometry;
    TArray<TWeakObjectPtr<UPrimitiveComponent>> Scenery;
    // Scans that keep their own material, which knows no weather.
    TArray<TWeakObjectPtr<UMeshComponent>> SceneryRocks;
    UPROPERTY()
    TObjectPtr<UPostProcessComponent> RevealPass;
    UPROPERTY()
    TObjectPtr<UMaterialInstanceDynamic> RevealMaterial;
    UPROPERTY()
    TObjectPtr<UMaterialInterface> PictureMaskMaterial;
    UPROPERTY()
    TObjectPtr<UStaticMesh> MaskPlane;
    TArray<TWeakObjectPtr<UPrimitiveComponent>> ProtectedGround;
    FOpenLegendReveal Reveal;
    bool bHeldReveal = false, bRevealActive = false;
    FString HoveredContact;
    TOptional<FVector> RevealOrigin;
    void UpdateRevealMode();
    void ProtectGround(UPrimitiveComponent* Shape);
    void RefreshReveal(const FBodyArt& Art, UStaticMeshComponent* Body, const FVector* Foot, bool bHovered = false) const;
    void AttachPictureSurface(FBodyArt& Art, UBillboardComponent& Picture, double CanvasHeight, bool bReceiveLight, bool bLying);
    TMap<TWeakObjectPtr<UPrimitiveComponent>, int32> PickableSupports;
    TMap<TWeakObjectPtr<UPrimitiveComponent>, FString> PickableBlockers;
    TMap<TWeakObjectPtr<UPrimitiveComponent>, FString> PickableContacts;
    struct FSoundBarrier { FString Id; double Transmission; };
    TMap<TWeakObjectPtr<UPrimitiveComponent>, FSoundBarrier> SoundBarriers;
    struct FHearingGuide
    {
        FVector Foot, Radii;
        double EarHeight;
        int32 Support;
        bool operator==(const FHearingGuide&) const = default;
    };
    TOptional<FHearingGuide> Hearing;
    bool bHearingGuide = false;
    FTimerHandle HearingRedraw;
    UPROPERTY()
    TObjectPtr<ULineBatchComponent> HearingOutline;
    UPROPERTY()
    TObjectPtr<ULineBatchComponent> ConstructionPreview;
    void CaptureHearing(const OpenLegend::FObject& View, const OpenLegend::FObject& Player);
    void SetSoundBarrier(UPrimitiveComponent* Shape, const FString& Id, const OpenLegend::FObject& Source);
    void DrawHearingGuide();

    TMap<FString, FContact> Contacts;
    uint64 ChoicesRevision = 0;
    TSet<FString> FittedContacts;
    TSet<FString> MovingContacts;
    TMap<FString, FVector> VisibleFires;
    TMap<FString, TWeakObjectPtr<UPointLightComponent>> FireLights;
    float FireSeconds = 0.f;
    bool AnimateFire() const { return !FireLights.IsEmpty() && !bSceneryStill && !bPictureAnimationPaused; }
    FVector LastLightViewer = FVector::ZeroVector;
    bool bFireShadows = true;
    bool bSceneryStill = false;
    bool bPictureAnimationPaused = false;
    TArray<FSurface> Surfaces;
    OpenLegend::TWireStringMap<int32> SupportIds;
    TArray<double> TilePace;
    double MaxPaceFactor = 1.;
    int32 MapWidth = 0, MapHeight = 0;
    double OwnHeight = 0, OwnWidth = 0;
    OpenLegend::FObject Map;
    OpenLegend::FObject ArtRelease;
    OpenLegend::TWireStringMap<FInstalledModel> Models;
    // Each matching selection has one pair of public clips, shared by its wearers.
    UPROPERTY(Transient)
    TArray<TObjectPtr<UAnimationAsset>> LoadedClips;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMesh>> LoadedCombatMeshes;
    FBodyArt OwnArt;
    OpenLegend::FMutableCharacterAssets MutableAssets;
    FDelegateHandle GraphicsTierHandle;
    FVector LastOwnFoot = FVector::ZeroVector;
    FVector OwnSceneLocation = FVector::ZeroVector;
    double LastOwnMoveTime = 0.0;
    double OwnSceneYaw = 0.0;
    bool bHasLastOwnFoot = false;
#if !UE_BUILD_SHIPPING
    TOptional<OpenLegend::FMutableWardrobeState> DevOwnMutableOverride;
    TOptional<OpenLegend::EMotionGait> DevGaitOverride;
    float DevGaitPausePhase = -1.f;
    TOptional<double> DevHourOverride;
    bool bDevForceHearthLight = false;
    TWeakObjectPtr<UPointLightComponent> DevHearthLight;
    TWeakObjectPtr<UPointLightComponent> DevHearthFillLight;
    TArray<FBodyArt> DevCrowd;
    OpenLegend::FObject LastClockView;
    void RefreshDevHearthLight();
    void ClearDevCrowd();
#endif
    struct FOwnCombatAnimation
    {
        OpenLegend::FObject Source;
        const FInstalledModel* Model;
        TWeakObjectPtr<UAnimSequenceBase> Clip;
        double Phase, Rate, Remaining, LastTick;
        bool bLooping;
    };
    TOptional<FOwnCombatAnimation> OwnCombatAnimation;
    bool bUseArt = false;
    TSharedPtr<const FJsonValue> EntityRows;
    uint64 GeometryRevision = 0;
    double ContactClockRate = 0;
    FString World, Timeline, Scope, HistoryEpoch;
    TOptional<double> DaylightPreviewHour;
    // The sky as the hour alone would light it. Weather is laid over these values and changes
    // none of them on a fair day, so the clear look stays exactly this.
    struct FHourSky
    {
        bool bSun = false;
        float Day = 1.f, Afterglow = 0.f;
        float Sun = 0.f, SunScattering = 0.f, Moon = 0.f, Ambient = 0.f, FogDensity = 0.f;
        FLinearColor SunColor = FLinearColor::Black, AmbientColor = FLinearColor::Black;
        FLinearColor FogColor = FLinearColor::Black, FogGlow = FLinearColor::Black;
    };
    FHourSky HourSky;
    // What the sky shows now, so that lights and fog change only when a player could see it.
    FOpenLegendAir BlendedAir;
    float BlendedGlow = 0.f;
    float FlashSlice = 0.f;
    float FlashWarming = 1.f;
    float SinceSettled = 0.f;
    // Width of one repeat of the cloud layout.
    static constexpr float SkyKilometres = 164.f;
    FVector2D CloudPlace = FVector2D::ZeroVector;
    FVector CloudShape = FVector::ZeroVector;
    double ClearSightMetres = 28.; // Until the first view names the player's own.
    uint64 ShelterRevision = 0;
    OpenLegend::FObject WeatherClock;
    bool bHasGeometry = false;
    bool bSightGuide = false;
    TOptional<FSight> Sight;

    void BuildPublicScene(const OpenLegend::FObject& NewMap);
    bool LoadPublicGeometry(const OpenLegend::FObject& NewMap, TArray<FSceneryPlacement>& Dressing);
    void ClearGeometry();
    void ClearScenery();
    // Batch the licensed scene models at the positions disclosed by the public map.
    void RefreshScenery(TConstArrayView<FSceneryPlacement> Dressing);
    void AddSurroundingGround(TArray<FSceneryPlacement>& OutDistant,
        OpenLegend::FPlaceCliff Face);
    void ClearActors();
    void UpdateCombatPose(const FString& Id, FContact& Contact, const OpenLegend::FObject& Row);
    static const FContact::FCombatPose* DisplayedCombatPose(const FContact& Contact, double& At);
    void ApplyCombatAnimation(FContact& Contact);
    static void ApplyFittedAnimation(FBodyArt& Art, UAnimSequenceBase* Clip, bool bLooping, double Phase);
    static bool SeekBodyClip(FBodyArt& Art, UAnimationAsset* Clip, bool bNewClip, bool bLooping, double Phase);
    void UpdateDaylight(const OpenLegend::FObject& Clock);
    void BlendWeather(bool bForce);
    void MoveClouds();
    void ShowFlash(float Glow);
    void ShowMist(float Glow);
    void RefreshShelter();
    void SettleOnFigures();
    void UpdateWaterDaylight(float Daylight);
    // Upload one color per public tile on a map rebuild. All terrain supports share the material.
    void ApplyTerrainColors(const TArray<FColor>& Pixels, const TArray<FColor>& Layers,
        TArray<FSceneryPlacement>& Dressing, TConstArrayView<FBox2D> Built);
    // Place the verge once during river construction. Return the distance from
    // the ford where the worn path fades into the terrain paint, or zero if absent.
    double DressRiverMargins(TArray<FSceneryPlacement>& Dressing, TConstArrayView<FBox2D> Built,
        TConstArrayView<FColor> Layers, const TBitArray<>& Flowing, const TBitArray<>& NearPool,
        TFunctionRef<FVector2D(double, double)> Sample);
    void BuildRiver(UMaterialInstanceDynamic* Ground, TConstArrayView<FColor> Layers,
        TArray<FSceneryPlacement>& Dressing, TConstArrayView<FBox2D> Built);
    UMaterialInterface* StructureMaterial(const TCHAR* Role, const OpenLegend::FObject& Definition);
    EFinish SurfaceFinish(const OpenLegend::FObject& Definition) const;
    UMaterialInterface* SolidMaterial(FColor Color, EFinish Finish = EFinish::Plain);
    // Select only from trusted cooked assets after checking the exact release.
    // Loads each currently observed body model on first use. Picking retains
    // the server-sized primitive even when the visual mesh replaces its draw.
    bool UpdateArt(FBodyArt& Art, UStaticMeshComponent& Body, const OpenLegend::FObject& Row,
        double Height);
    void ClearArt(FBodyArt& Art);
    void ReadCombatMounts(const TCHAR* Section);
    void RefreshCombatMounts(FBodyArt& Art, bool bGuard, const FString& StrikeAttachment = {});
    void RefreshWornMount(FBodyArt& Art, const OpenLegend::FObject& Row);
    void RefreshCombatMount(const FBodyArt& Art, const FInstalledModel::FAttachmentMount* Mount,
        TWeakObjectPtr<UStaticMeshComponent>& Held, bool bFittedUnits = false);
    void UpdateOwnCombatAnimation(const OpenLegend::FObject& Player);
    void TickOwnCombatAnimation();
    void UpdatePictureAnimation(FBodyArt& Art);
    void RefreshMutableGraphicsTier();
    void AnimateBody(FBodyArt& Art, bool bMoving, bool bHoldGait = false, bool bForce = false);
    void AnimateBodyGait(FBodyArt& Art, OpenLegend::EMotionGait Gait, bool bHoldGait = false, bool bForce = false);
    void UpdateStrike(FBodyArt& Art, const OpenLegend::FObject& Source);
    void UpdateWalkBlocker(FContact& Contact, const OpenLegend::FObject& Row, const FVector& Foot,
        double Heading, double Width, double Height);
    void UpdateAssembly(FContact& Contact, const FString& Id, const OpenLegend::FObject& Assembly);
    void ClearAssembly(FContact& Contact);
    void PlaceMeasuredContact(FContact& Contact, const FString& Id, const FVector& Foot, double Heading,
        double Height, double Seconds, double Rate, double BaseRate, bool bContinuous, bool bObservedMoving,
        bool bKeepsPath, const TSharedPtr<FJsonValue>& WitnessedMotion);
    void PlaceSnapshotContact(FContact& Contact, const FString& Id, const FVector& Foot, double Heading,
        double Height, double Seconds, double Rate, bool bContinuous);
    static void TurnBodyArt(FContact& Contact, double Yaw);
    static bool UpdateWitnessedPath(FContact& Contact, const FVector& Foot, double Seconds, double Rate, double BaseRate,
        const TSharedPtr<FJsonValue>& WitnessedMotion);
    static bool EvaluateWitnessedPath(TArrayView<const FContact::FPathPoint> Points, double At,
        FVector& Foot, TOptional<double>* TravelYaw = nullptr);
    void RefreshFireLights(const FVector& Viewer);
    void SetFireShadows(bool bCast);
    static void PlaceBody(UStaticMeshComponent& Body, FBodyArt& Art, const FVector& Foot,
        double Height, double Yaw, TOptional<double> VisualYaw = {}, TOptional<FVector> VisualFoot = {});
    static void PlaceBodyArt(FBodyArt& Art, const FVector& At, double Yaw);
    void AddSurface(FSurface Surface, UPrimitiveComponent* Shape);
    void IndexSupportSeams(int32 AuthoredCount);
    // Follow connected public ground once per bearing. Reuse the crossed
    // planes for every shorter band or obstruction on the same ray.
    struct FGuideRay
    {
        FVector End;
        TArray<const FSurface*, TInlineAllocator<8>> Floors;
        FVector Project(FVector Point) const;
    };
    FGuideRay GuideRay(const FSurface& Start, const FVector& Foot, const FVector2D& Dir, double Range) const;
    void CaptureSight(const OpenLegend::FObject& View, const OpenLegend::FObject& Player);
    void RefreshSightGuide();
    bool IsWalkable(const FSurface& Surface, const FVector& Point) const;
    bool CanWalkOn(const FSurface& Surface, const FVector& Foot, double MaxSlope) const;
    bool TileWalkable(int32 X, int32 Z) const;
    // Stop at the first closed tile or map edge along the public ground.
    double TerrainTravelFraction(const FVector& From, const FVector& To, double* Budget = nullptr, double* Cost = nullptr) const;
    // Clip to permitted terrain, then sweep the same walking capsule for explicit routes and WASD.
    bool WalkLeg(const FSurface& Surface, FVector& Foot, const FVector& Next, double Diameter, double Height,
        bool bPreviewContacts, UPrimitiveComponent** OutBlockingBody, FVector2D* OutWallNormal) const;
    bool SweepLeg(const FSurface& Surface, FVector& Foot, const FVector& Next,
        double Diameter, double Height, bool bPreviewContacts, UPrimitiveComponent** OutBlockingBody, FVector2D* OutWallNormal) const;
    UStaticMeshComponent* Box(const FVector& Center, const FVector& Size, bool bMovement, bool bSight,
        UMaterialInterface* Material, bool bPublicLayout = true);
    UPrimitiveComponent* Prism(TConstArrayView<FVector> Top, TConstArrayView<FVector> Bottom, bool bMovement, bool bSight,
        UMaterialInterface* Material, bool bPublicLayout = true);
    static bool ReadPanel(const OpenLegend::FObject& Panel, FVector (&Top)[4], FVector (&Bottom)[4]);
    UStaticMeshComponent* Body();
};
