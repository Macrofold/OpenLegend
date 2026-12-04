#pragma once

#include "GameFramework/Actor.h"
#include "OpenLegendJson.h"
#include "OpenLegendMutableCharacter.h"
#include "OpenLegendSettings.h"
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
    // Poll only while opening the world. Checks this scene's installed draw components.
    EOpenLegendOpeningFrame OpeningFrameState() const;
    void DisplaySelf(const FVector& Foot, double Yaw);
    void SetSightGuide(bool bEnabled);
    void SetHearingGuide(bool bEnabled);
    void SetRevealPreferences(const FOpenLegendReveal& Preferences);
    void SetHeldReveal(bool bHeld);
    void SetHoveredContact(const FString& Contact);
    bool ConstrainStep(FVector& Foot, FString& Support, const FVector2D& Direction,
        double Metres, double Diameter, double Height, double MaxSlope, bool bPreviewContacts = false) const;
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
    bool HasBodyHealthBars() const { return OwnHealth.IsSet() || !ContactHealth.IsEmpty(); }
    // Paint only known injury or recent recovery at the bodies' rendered head positions.
    void VisitBodyHealthBars(TFunctionRef<void(const FVector&, float)> Paint) const;
    // Build the selection choices only when the player opens the nearby view.
    TArray<TPair<FString, FString>> ContactChoices() const;
    uint64 CameraGeometryRevision() const { return GeometryRevision; }
    FString SupportAt(const FHitResult& Hit) const;
    FString BlockerAt(const FHitResult& Hit) const;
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
        TWeakObjectPtr<UPrimitiveComponent> Mesh;
        TArray<int32, TInlineAllocator<4>> SeamCandidates;
        bool Contains(const FVector& Point) const;
        double HeightAt(const FVector& Point) const;
        double DistanceToEdge(const FVector& Point, const FVector2D& Direction) const;
    };

    struct FInstalledModel
    {
        FString Assets;
        double Yaw = 0;
        FString FitDigest;
        struct FAttachmentMount
        {
            TWeakObjectPtr<UStaticMesh> Mesh;
            FName Bone;
            FTransform Transform;
            FString Item;
        };
        TOptional<FAttachmentMount> GuardMount, StrikeMount;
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
        TWeakObjectPtr<UStaticMeshComponent> HeldGuard, HeldStrike;
        TWeakObjectPtr<UAnimationAsset> Idle, Run;
        TWeakObjectPtr<UAnimationAsset> FittedClip;
        const FInstalledModel* Model = nullptr;
        TUniquePtr<OpenLegend::FMutableCharacterRuntime> Mutable;
        FString MutableAppearanceKey;
        OpenLegend::EMotionGait Gait = OpenLegend::EMotionGait::Idle;
        TOptional<double> FittedPhase;
        FTimerHandle IdleTimer;
        bool bMoving = false;
        bool bGaitHeld = false;
        bool bLying = false;
        FString Paths;
        FVector Offset = FVector::ZeroVector;
        double ModelYaw = 0;
        double ModelHeight = 0;
        double PictureHeight = 0;
        double Height = 0;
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
    TObjectPtr<USkyAtmosphereComponent> Sky;
    UPROPERTY()
    TObjectPtr<UExponentialHeightFogComponent> Horizon;
    UPROPERTY()
    TObjectPtr<USkyLightComponent> Ambient;
    UPROPERTY()
    TObjectPtr<UMaterialInterface> TerrainMaterial;
    TWeakObjectPtr<UMaterialInstanceDynamic> WaterPaint;
    float WaterDaylight = 1.f;
    OpenLegend::TWireStringMap<FColor> StructureColors;
    UPROPERTY()
    TMap<FColor, TObjectPtr<UMaterialInterface>> SolidPaints;
    TArray<TWeakObjectPtr<UPrimitiveComponent>> Geometry;
    TArray<TWeakObjectPtr<UPrimitiveComponent>> Scenery;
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
    void AttachPictureSurface(FBodyArt& Art, UBillboardComponent& Picture, double CanvasHeight, bool bReceiveLight);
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
    void CaptureHearing(const OpenLegend::FObject& View, const OpenLegend::FObject& Player);
    void SetSoundBarrier(UPrimitiveComponent* Shape, const FString& Id, const OpenLegend::FObject& Source);
    void DrawHearingGuide();

    TMap<FString, FContact> Contacts;
    TSet<FString> FittedContacts;
    TSet<FString> MovingContacts;
    TMap<FString, FVector> VisibleFires;
    TMap<FString, TWeakObjectPtr<UPointLightComponent>> FireLights;
    FVector LastLightViewer = FVector::ZeroVector;
    bool bFireShadows = true;
    bool bSceneryStill = false;
    bool bPictureAnimationPaused = false;
    TArray<FSurface> Surfaces;
    OpenLegend::TWireStringMap<int32> SupportIds;
    TArray<uint8> WalkableTiles;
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
    bool bHasGeometry = false;
    bool bSightGuide = false;
    TOptional<FSight> Sight;

    void BuildPublicScene(const OpenLegend::FObject& NewMap);
    bool LoadPublicGeometry(const OpenLegend::FObject& NewMap);
    void ClearGeometry();
    void ClearScenery();
    // Batch the licensed scene models at the positions disclosed by the public map.
    void RefreshScenery();
    void AddSurroundingGround();
    void ClearActors();
    void UpdateCombatPose(const FString& Id, FContact& Contact, const OpenLegend::FObject& Row);
    static const FContact::FCombatPose* DisplayedCombatPose(const FContact& Contact, double& At);
    void ApplyCombatAnimation(FContact& Contact);
    static void ApplyFittedAnimation(FBodyArt& Art, UAnimSequenceBase* Clip, bool bLooping, double Phase);
    void UpdateDaylight(const OpenLegend::FObject& Clock);
    void UpdateWaterDaylight(float Daylight);
    // Upload one color per public tile on a map rebuild. All terrain supports share the material.
    void ApplyTerrainColors(const TArray<FColor>& Pixels, const TArray<FColor>& Water);
    UMaterialInterface* StructureMaterial(const TCHAR* MaterialRole, const OpenLegend::FObject& Definition);
    UMaterialInterface* SolidMaterial(FColor Color);
    // Select only from trusted cooked assets after checking the exact release.
    // Loads each currently observed body model on first use. Picking retains
    // the server-sized primitive even when the visual mesh replaces its draw.
    bool UpdateArt(FBodyArt& Art, UStaticMeshComponent& Body, const OpenLegend::FObject& Row,
        double Height);
    void ClearArt(FBodyArt& Art);
    void ReadCombatMounts(const TCHAR* Section);
    void RefreshCombatMounts(FBodyArt& Art, bool bGuard, const FString& StrikeAttachment = {});
    void RefreshCombatMount(const FBodyArt& Art, const FInstalledModel::FAttachmentMount* Mount,
        TWeakObjectPtr<UStaticMeshComponent>& Held);
    void UpdateOwnCombatAnimation(const OpenLegend::FObject& Player);
    void TickOwnCombatAnimation();
    void UpdatePictureAnimation(FBodyArt& Art);
    void RefreshMutableGraphicsTier();
    void AnimateBody(FBodyArt& Art, bool bMoving, bool bHoldGait = false, bool bForce = false);
    void AnimateBodyGait(FBodyArt& Art, OpenLegend::EMotionGait Gait, bool bHoldGait = false, bool bForce = false);
    void UpdateWalkBlocker(FContact& Contact, const OpenLegend::FObject& Row, const FVector& Foot,
        double Heading, double Width, double Height);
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
    void CaptureSight(const OpenLegend::FObject& View, const OpenLegend::FObject& Player);
    void RefreshSightGuide();
    bool IsWalkable(const FSurface& Surface, const FVector& Point) const;
    bool TileWalkable(int32 X, int32 Z) const;
    // Stop at the first closed tile or map edge along the public ground.
    double TerrainTravelFraction(const FVector& From, const FVector& To) const;
    bool SweepLeg(const FSurface& Surface, FVector& Foot, const FVector& Next,
        double Diameter, double Height, bool bPreviewContacts) const;
    UStaticMeshComponent* Box(const FVector& Center, const FVector& Size, bool bMovement, bool bSight,
        UMaterialInterface* Material);
    UPrimitiveComponent* Prism(const FVector (&Top)[4], const FVector (&Bottom)[4], bool bMovement, bool bSight,
        UMaterialInterface* Material);
    UStaticMeshComponent* Body();
};
