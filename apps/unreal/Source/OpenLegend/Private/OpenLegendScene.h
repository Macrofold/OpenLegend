#pragma once

#include "GameFramework/Actor.h"
#include "OpenLegendJson.h"
#include "OpenLegendHorizon.h"
#include "OpenLegendMutableCharacter.h"
#include "OpenLegendSettings.h"
#include "OpenLegendWorkBits.h"
#include "OpenLegendWorkSounds.h"
#include "TimerManager.h"
#include "OpenLegendScene.generated.h"

class UAnimationAsset;
class UAnimSequenceBase;
class UBillboardComponent;
class UBoxComponent;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UHierarchicalInstancedStaticMeshComponent;
class UInstancedStaticMeshComponent;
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
    // Changes with the geometry above and also when a trunk comes or goes. Trunks stop only
    // the camera, so nobody's steps need checking again.
    uint64 CameraBlockersRevision() const { return GeometryRevision + TrunksRevision; }
    FString SupportAt(const FHitResult& Hit) const;
    FString BlockerAt(const FHitResult& Hit) const;
    // A tree or loose rock with work to do. Tests upright cylinders, not meshes: a thin
    // trunk stays easy to point at, and leaves never take the pointer from a trunk.
    struct FSceneryHit { FString Id; FVector At; };
    TOptional<FSceneryHit> SceneryAt(const FVector& Start, const FVector& Direction, double MaxDistance) const;
    bool LiesAlongGround(const FString& Contact) const;
    // The tree whose drawn wood was hit. Empty for anything else.
    FString SceneryOf(const FHitResult& Hit) const;
    // As a label of its own, so with a capital letter.
    FString SceneryName(const FString& Id) const;
    // What this player's character is cutting or breaking now. Empty when it isn't.
    FString OwnWorkedScenery() const;
    void SetHoveredScenery(const FString& Id);
    // What to tell this player when a falling tree will land on them. Empty otherwise.
    FString FallWarning(const OpenLegend::FObject& View) const;
    // Follow the work and the falling trees in this view. Call after Apply with the same view.
    void ShowWork(const OpenLegend::FObject& View);
    // What this player's character hears of them, one line each. Empty when there is nothing.
    FString SoundCaptions() const;
    // Draw the latest checked construction geometry. Preview lines never enter collision or picking.
    void ShowConstructionPreview(const OpenLegend::FObject& Preview);
    // Low walls. See OpenLegendWallScene.cpp.
    struct FWallMark { FVector Foot; double Height; bool bFits; };
    // Outline a planned line, joined up with the walls that already stand.
    void ShowWallPreview(const TArray<FWallMark>& Marks);
    bool HasWall(const FIntPoint& Square) const { return Walls.Contains(Square); }
    // Where a section would stand in this square, on the floor nearest to a height.
    TOptional<FVector> WallGround(const FIntPoint& Square, double NearY, FString& OutSupport) const;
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
        // Public map ID, for the ones that people can change.
        FString Id;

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
        struct FWorkClip
        {
            FString Path;
            mutable TWeakObjectPtr<UAnimationAsset> Clip;
        };
        // By the name that the world's work movements use.
        OpenLegend::TWireStringMap<FWorkClip> WorkClips;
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
        TWeakObjectPtr<UStaticMeshComponent> HeldGuard, HeldStrike, WornAttachment, Tool;
        // Posed by its work instead of by its idle clip.
        bool bWorking = false;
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
        // Goes up over a low wall instead of standing in its stones.
        bool bClimbs = false;
        FString Paths;
        FVector Offset = FVector::ZeroVector;
        double ModelYaw = 0;
        // Only for a trunk lying on the ground: its slope, how far from its stump it begins and ends,
        // and its thickness, in metres.
        double Pitch = 0, LaidFrom = 0, LaidMetres = 0, LaidThick = 0;
        double ModelHeight = 0;
        double PictureHeight = 0;
        double Height = 0;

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
    // Models for scenery appearances, read once per map build and used again
    // for whatever later stands in the place of a felled tree.
    struct FSceneryArt
    {
        struct FTreeFamily
        {
            double CanopyMetres;
            TArray<FString> Understory, Canopy;
        };
        TMap<FString, FString> Paths;
        TMap<FString, FTreeFamily> TreeForms;

        void Load();
        static uint32 FootHash(const FVector& Foot);
        static double Bearing(const FSceneryPlacement& Placement);
        const FString& VisibleKey(const FSceneryPlacement& Placement) const;
    };
    FSceneryArt SceneryArt;
    // The ground a tree covers when it lands, in full widths. The crown covers the far half.
    struct FFallStrip
    {
        FVector Foot;
        double Heading, Length, Trunk, Crown;
        bool operator==(const FFallStrip&) const = default;
        static TOptional<FFallStrip> Read(const OpenLegend::FObject& Row);
        bool Covers(const FVector& At, double Margin) const;
        FVector Along() const { return FVector(FMath::Sin(Heading), 0., FMath::Cos(Heading)); }
    };
    // One changeable tree or rock. Its own instances stay in the forest's batches and are
    // only hidden, so felling a tree never rebuilds the forest.
    struct FWorkable
    {
        struct FDrawn
        {
            TWeakObjectPtr<UHierarchicalInstancedStaticMeshComponent> Batch;
            int32 Index;
            FTransform Whole;
        };
        struct FFall
        {
            double StartsAt, LandsAt;
            FVector Axis;
            FFallStrip Strip;
            FString Warns;
            // Which of its sounds have played.
            bool bCracked = false, bRushed = false, bLanded = false;
        };
        FSceneryPlacement Original;
        FString OriginalName;
        TArray<FDrawn, TInlineAllocator<2>> Drawn;
        // What is there now: its appearance, and its name. Without a name there is nothing to do.
        FString Key, Name;
        double Width, Height;
        bool bTree = false, bOriginalShown = true;
        // From the middle of its trunk to the bark at axe height, in metres.
        double Trunk = 0;
        TOptional<FFall> Fall;
        TSharedPtr<FJsonValue> Change;
        TArray<TWeakObjectPtr<UPrimitiveComponent>> Parts;
    };
    OpenLegend::TWireStringMap<FWorkable> Workables;
    // What each appearance is called and how thick its trunk is, by the height that it stays below.
    struct FWorkableSize { double Below; FString Name; double Trunk; };
    OpenLegend::TWireStringMap<TArray<FWorkableSize>> WorkableSizes;
    FWorkableSize WorkableSize(const FString& Key, double Height) const;
    TSharedPtr<FJsonValue> SceneryRows;
    TSet<FString> FallingTrees;
    double SceneryClock = 0;
    struct FWorkOutline
    {
        FString Hovered;
        // Where the tree this player is cutting would land, and where falling trees will.
        TArray<FFallStrip> Strips;
        bool operator==(const FWorkOutline&) const = default;
    };
    FWorkOutline WorkOutline;
    UPROPERTY()
    TObjectPtr<ULineBatchComponent> WorkOutlineLines;
    void UpdateWorkables(const OpenLegend::FObject& View, double Seconds);
    void ShowWorkable(const FString& Id, FWorkable& Workable, const OpenLegend::FObject& Change);
    void AddCutMarks(FWorkable& Workable, const FSceneryPlacement& Placement, int32 Quarters);
    UStaticMeshComponent* PlainPart(const FVector& Foot, double Width, double Height, FColor Color);
    void PoseFallingTree(FWorkable& Workable) const;
    void RefreshWorkOutline(FWorkOutline Next);
    double GroundAt(double X, double Z, double Otherwise) const;

    // Work in sight. See OpenLegendSceneWork.cpp.
    struct FStroke
    {
        FString Work, Scenery, Contact, Tool;
        const OpenLegend::FWorkKind* Kind = nullptr;
        // Strokes so far. The fraction is how far the present one has come.
        double Phase = 0;
    };
    struct FCaption { FString Text; double Left; };
    OpenLegend::FWorkLooks WorkLooks;
    OpenLegend::FWorkSounds WorkSounds;
    OpenLegend::FWorkBits WorkBits;
    UPROPERTY()
    TObjectPtr<UMaterialInterface> DustPaint;
    // By the worker's contact ID, which is empty for the player's own character.
    OpenLegend::TWireStringMap<FStroke> Strokes;
    TSharedPtr<FJsonValue> WorkRows, EventRows;
    OpenLegend::FObject OwnWork;
    TMap<FString, FVector> WorkFires;
    TSet<FString> KnownEvents;
    TArray<FCaption> Captions;
    TMap<FString, double> LastCaptioned;
    // When the cracks and landings in view sounded, so that their events don't sound again.
    TArray<double> SeenCracks, SeenLandings;
    double WorkPace = 0, WorkEyeYaw = 0;
    FVector WorkEye = FVector::ZeroVector;
    bool WorkNeedsTick() const { return !Strokes.IsEmpty() || !Captions.IsEmpty() || WorkSounds.IsBusy() || WorkBits.IsBusy(); }
    UPROPERTY(Transient)
    TMap<FString, TObjectPtr<UStaticMesh>> WorkModels;
    UStaticMesh* WorkModel(const FString& Key);
    void LoadWork();
    void StopWork();
    void ListenFrom();
    void TickWork(double Seconds);
    void TickStroke(const FString& Worker, FStroke& Stroke, double Seconds);
    void TickFalls();
    void LandTree(FWorkable::FFall& Fall);
    void HearEvents(const OpenLegend::FObject& View);
    TOptional<FVector> WorkPlace(const FStroke& Stroke, const FVector& Worker) const;
    void ShowBlow(const OpenLegend::FWorkBlow& Blow, const FVector& At, const FVector& Out, double Ground, double Seconds);
    void ShowBits(const OpenLegend::FWorkBlow& Blow, int32 Count, const FVector& At, const FVector& Out, double Spread,
        double Ground, double DustSeconds);
    void ShowNewCut(const FString& Id, const FWorkable& Workable);
    void Caption(const OpenLegend::FWorkBlow& Blow, const FVector& At, bool bOften);
    void PoseWork(FBodyArt& Art, const FStroke& Stroke, double Yaw);
    static void DropTool(FBodyArt& Art);
    void RestFromWork(FBodyArt* Art);
    void LayAlongGround(FContact& Contact, const FVector& Foot);
    UHierarchicalInstancedStaticMeshComponent* PlantBatch(const FString& Key, UStaticMesh& Model,
        const TArray<FTransform>& Transforms, bool bWood, bool bShadow);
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
    void ReadyConstructionPreview();
    struct FWallSection
    {
        FString Appearance;
        double Y, Height, Pace;
        bool operator==(const FWallSection&) const = default;
    };
    // By square metre: X is east, Y is south.
    TMap<FIntPoint, FWallSection> Walls;
    TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> WallParts;
    bool bWallsUseArt = false;
    void UpdateWalls();
    void DrawWalls();
    bool HasWallModel(const FString& Appearance) const;
    double WallPace(int32 X, int32 Z) const;
    double WallLift(const FVector& Foot) const;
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
    bool NeedsTick() const { return !MovingContacts.IsEmpty() || !FallingTrees.IsEmpty() || AnimateFire() || WorkNeedsTick(); }
    TArray<FSurface> Surfaces;
    OpenLegend::TWireStringMap<int32> SupportIds;
    TArray<double> TilePace;
    double MaxPaceFactor = 1.;
    int32 MapWidth = 0, MapHeight = 0;
    double OwnHeight = 0, OwnWidth = 0;
    OpenLegend::FObject Map;
    OpenLegend::FObject ArtRelease;
    OpenLegend::TWireStringMap<FInstalledModel> Models;
    // Models that depend on how much is left, by appearance: the least amount, then the model's key.
    OpenLegend::TWireStringMap<TArray<TPair<double, FString>>> AmountLooks;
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
    uint64 GeometryRevision = 0, TrunksRevision = 0;
    double ContactClockRate = 0;
    FString World, Timeline, Scope, HistoryEpoch;
    TOptional<double> DaylightPreviewHour;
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
    void PlaceBody(UStaticMeshComponent& Body, FBodyArt& Art, const FVector& Foot,
        double Height, double Yaw, TOptional<double> VisualYaw = {}, TOptional<FVector> VisualFoot = {});
    void PlaceBodyArt(FBodyArt& Art, const FVector& At, double Yaw);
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
