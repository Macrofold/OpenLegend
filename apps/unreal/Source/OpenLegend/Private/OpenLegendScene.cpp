#include "OpenLegendScene.h"
#include "OpenLegendOutcrop.h"
#include "OpenLegendGlass.h"
#include "OpenLegendArt.h"

#include "Algo/AllOf.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/AnimationAsset.h"
#include "Components/BillboardComponent.h"
#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LineBatchComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureCube.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"
#include "OpenLegendCoordinates.h"
#include "ProceduralMeshComponent.h"
#include "TextureResource.h"
#include "UObject/ConstructorHelpers.h"

#include <cmath>
#include <limits>

using namespace OpenLegend;

namespace
{
    constexpr ECollisionChannel Movement = ECC_GameTraceChannel1;
    constexpr ECollisionChannel Camera = ECC_Camera;
    constexpr ECollisionChannel PublicSight = ECC_GameTraceChannel2;
    // This is a numerical tolerance for coincident public planes in the preview.
    constexpr double SeamEpsilon = 0.00001;
    // Match the server's public capsule clearance without predicting hidden geometry.
    constexpr double WalkSkinCm = 1.0;
    constexpr double SupportContactTolerance = 0.015;
    // Each crossed seam adds an exit and an entry to Rust's 2048-point walking path.
    constexpr int32 MaxWalkingLegs = 2048 / 2;

    // An authored separating plane still proves outward or tangent clearance
    // when Chaos reports a noisy normal at the start of a shallow contact.
    bool ClearsWalkingFace(TConstArrayView<FPlane> Planes, const FVector& Center,
        const FVector& Delta, double Radius, double Axis)
    {
        const double Tolerance = SeamEpsilon * Delta.Size();
        for (const auto& Plane : Planes)
        {
            const double Advance = FVector::DotProduct(Plane, Delta);
            const double Reach = Radius + Axis * FMath::Abs(Plane.Z);
            if (Advance >= -Tolerance && Plane.PlaneDot(Center) + FMath::Min(0., Advance) - Reach > -WalkSkinCm / 2.)
                return true;
        }
        return false;
    }

    // Prove contact on the interior of one vertical face. The actual sweep
    // still chooses the first component and how far the capsule can travel.
    FVector VerticalWalkingFace(TConstArrayView<FPlane> Planes, const FVector& Center,
        const FVector& Delta, double Radius, double Axis)
    {
        constexpr double PlaneEpsilon = SeamEpsilon * 100.;
        const double MinimumInward = SeamEpsilon * Delta.Size2D();
        for (int32 Face = 0; Face < Planes.Num(); ++Face)
        {
            const FPlane& Plane = Planes[Face];
            const double Inward = -FVector::DotProduct(Plane, Delta);
            const double Gap = Plane.PlaneDot(Center) - Radius;
            if (FMath::Abs(Plane.Z) > UE_DOUBLE_SMALL_NUMBER || Inward <= MinimumInward
                || Gap <= -WalkSkinCm / 2. || Gap > Inward)
                continue;

            const FVector At = Center + Delta * (FMath::Max(0., Gap) / Inward);
            const FVector Witness = At - FVector(Plane) * Plane.PlaneDot(At);
            double Low = -Axis, High = Axis;
            bool bInsideFace = true;
            for (int32 I = 0; I < Planes.Num() && Low <= High; ++I)
            {
                if (I == Face) continue;
                const FPlane& Side = Planes[I];
                const double Clearance = -Side.PlaneDot(Witness) - PlaneEpsilon;
                if (Side.Z > SeamEpsilon) High = FMath::Min(High, Clearance / Side.Z);
                else if (Side.Z < -SeamEpsilon) Low = FMath::Max(Low, Clearance / Side.Z);
                else if (Clearance < 0.)
                {
                    bInsideFace = false;
                    break;
                }
            }
            if (bInsideFace && Low <= High) return Plane;
        }
        return FVector::ZeroVector;
    }

    int32 TerrainCell(double Coordinate)
    {
        // Match Rust's round() at the boundary, including the double just below 0.5.
        // Adding 0.5 first can round that value up before the integer conversion.
        return static_cast<int32>(std::round(Coordinate));
    }

    FString ContactChoiceLabel(const FObject& Row)
    {
        FString Name = String(Row, TEXT("name"));
        return Name.IsEmpty() ? String(Row, TEXT("description")) : MoveTemp(Name);
    }

    void SetSize(UStaticMeshComponent& Mesh, double Diameter, double Height)
    {
        const FVector Size = Mesh.GetStaticMesh()->GetBoundingBox().GetSize();
        Mesh.SetRelativeScale3D(FVector(100 * Diameter / Size.X,
            100 * Diameter / Size.Y, 100 * Height / Size.Z));
    }

    FQuat RestingArtRotation(double ModelYaw)
    {
        // Roll around the body's forward axis after applying the import correction.
        return FQuat(FVector::ForwardVector, UE_HALF_PI) * FRotator(0, ModelYaw, 0).Quaternion();
    }

    void SetPublicCollision(UPrimitiveComponent& Part, bool bMovement, bool bSight)
    {
        Part.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Part.SetCollisionResponseToAllChannels(ECR_Ignore);
        Part.SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        Part.SetCollisionResponseToChannel(Camera, ECR_Block);
        if (bMovement) Part.SetCollisionResponseToChannel(Movement, ECR_Block);
        if (bSight) Part.SetCollisionResponseToChannel(PublicSight, ECR_Block);
    }

    bool SameNumber(const FObject& A, const FObject& B, const TCHAR* Key)
    {
        double First, Second;
        return Number(A, Key, First) && Number(B, Key, Second) && First == Second;
    }

    bool SamePublicMap(const FObject& A, const FObject& B)
    {
        const auto ALayout = Object(A, TEXT("spatial"));
        const auto BLayout = Object(B, TEXT("spatial"));
        return String(ALayout, TEXT("disclosure")) == TEXT("public")
            && String(BLayout, TEXT("disclosure")) == TEXT("public")
            && SameNumber(ALayout, BLayout, TEXT("version"))
            && SameNumber(ALayout, BLayout, TEXT("revision"))
            && SameNumber(A, B, TEXT("width")) && SameNumber(A, B, TEXT("height"))
            && SameNumber(A, B, TEXT("seed"));
    }

    void SetPictureFrame(UBillboardComponent& Picture, UStaticMeshComponent* Mask, int32 Frame)
    {
        const int32 Width = int32(Picture.UL);
        const int32 Offset = Frame * Width;
        if (Picture.U == Offset) return;
        Picture.SetUV(Offset, Width, 0, int32(Picture.VL));
        if (auto* Paint = Mask ? Cast<UMaterialInstanceDynamic>(Mask->GetMaterial(0)) : nullptr)
        {
            const float SheetWidth = Picture.Sprite->GetSizeX();
            Paint->SetVectorParameterValue(TEXT("Frame"), FLinearColor(Width / SheetWidth, Offset / SheetWidth, 0, 0));
        }
    }
}

AOpenLegendScene::AOpenLegendScene()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Scene")));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
    BodyShape = Sphere.Object;
    BoxShape = Cube.Object;
    Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
    Sun->SetupAttachment(GetRootComponent());
    Sun->SetMobility(EComponentMobility::Movable);
    Sun->SetAtmosphereSunLight(true);
    Sun->SetLightSourceAngle(.54f);
    Sun->bCastCloudShadows = true;
    Sun->CloudShadowStrength = .51f;
    // Let local canopy shadows stand out under broad passing clouds.
    Sun->CloudShadowOnSurfaceStrength = .30f;
    Sun->CloudShadowOnAtmosphereStrength = .57f;
    // Concentrate texels in the inhabited part of the valley. A short
    // screen-space trace catches gaps beneath roots, rubble and low grass.
    Sun->SetDynamicShadowDistanceMovableLight(15600.f);
    Sun->SetDynamicShadowCascades(5);
    Sun->SetCascadeDistributionExponent(2.6f);
    Sun->SetCascadeTransitionFraction(.16f);
    Sun->SetShadowBias(.31f);
    Sun->SetShadowSlopeBias(.43f);
    Sun->ContactShadowLengthInWS = true;
    Sun->ContactShadowLength = 13.f;
    Sun->ContactShadowCastingIntensity = .76f;
    Sun->SetVisibility(false);
    // The opposite end of the same orbit supplies a soft rim after twilight.
    // Avoid a second set of shadow cascades and keep the sky's primary disk solar.
    Moon = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Moonlight"));
    Moon->SetupAttachment(GetRootComponent());
    Moon->SetMobility(EComponentMobility::Movable);
    Moon->SetAtmosphereSunLight(false);
    Moon->SetCastShadows(false);
    Moon->SetLightColor(FLinearColor(.48f, .63f, .94f));
    Moon->SetVisibility(false);
    Sky = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Sky"));
    Sky->SetupAttachment(GetRootComponent());
    // Leave blue overhead and a paler horizon behind the limestone. The same
    // atmosphere directional light illuminates the stock cloud volume.
    Sky->SetMieScatteringScale(.0021f);
    Sky->SetSkyLuminanceFactor(FLinearColor(.58f, .87f, 1.34f));
    Sky->SetVisibility(false);
    Clouds = CreateDefaultSubobject<UVolumetricCloudComponent>(TEXT("Clouds"));
    Clouds->SetupAttachment(GetRootComponent());
    Clouds->SetMobility(EComponentMobility::Movable);
    Clouds->SetLayerBottomAltitude(1.48f);
    Clouds->SetLayerHeight(2.3f);
    Clouds->SetTracingStartMaxDistance(170.f);
    Clouds->SetTracingMaxDistance(48.f);
    Clouds->SetViewSampleCountScale(1.2f);
    Clouds->SetShadowViewSampleCountScale(.94f);
    Clouds->SetVisibility(false);
    // The sky atmosphere has no visible surface below the horizon. Keep the distant
    // backdrop readable as in the original world view without lighting nearby objects.
    Horizon = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("DistantHorizon"));
    Horizon->SetupAttachment(GetRootComponent());
    Horizon->SetStartDistance(1100.f);
    Horizon->SetVolumetricFog(true);
    Horizon->SetVolumetricFogStartDistance(350.f);
    Horizon->SetVolumetricFogNearFadeInDistance(850.f);
    Horizon->SetVolumetricFogDistance(9400.f);
    Horizon->SetVolumetricFogScatteringDistribution(.47f);
    Horizon->SetVolumetricFogAlbedo(FColor(224,232,239));
    Horizon->SetDirectionalInscatteringStartDistance(2400.f);
    Horizon->SetDirectionalInscatteringExponent(7.f);
    Horizon->SetVisibility(false);
    Ambient = CreateDefaultSubobject<USkyLightComponent>(TEXT("Ambient"));
    Ambient->SetupAttachment(GetRootComponent());
    Ambient->SetMobility(EComponentMobility::Movable);
    // A neutral source lights shaded geometry without recapturing the scene on clock changes.
    static ConstructorHelpers::FObjectFinder<UTextureCube> Neutral(
        TEXT("/Engine/EngineResources/GrayTextureCube.GrayTextureCube"));
    Ambient->SourceType = SLS_SpecifiedCubemap;
    Ambient->Cubemap = Neutral.Object;
    if (GConfig)
    {
        const TCHAR* Section = TEXT("OpenLegend.Art");
        TArray<FString> Bindings;
        GConfig->GetArray(Section, TEXT("Model"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            FString Appearance, Assets;
            if (Binding.Split(TEXT("|"), &Appearance, &Assets))
                Models.FindOrAdd(Appearance).Assets = MoveTemp(Assets);
        }
        ReadCombatMounts(Section);
        Bindings.Reset();
        GConfig->GetArray(Section, TEXT("ModelYaw"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            FString Appearance, Degrees;
            if (!Binding.Split(TEXT("|"), &Appearance, &Degrees)) continue;
            const double Yaw = FCString::Atod(*Degrees);
            if (auto* Model = Models.Find(Appearance); Model && FMath::IsFinite(Yaw)) Model->Yaw = Yaw;
        }
        Bindings.Reset();
        GConfig->GetArray(Section, TEXT("Gait"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            TArray<FString> Fields;
            Binding.ParseIntoArray(Fields, TEXT("|"), false);
            if (Fields.Num() != 5) continue;
            if (auto* Model = Models.Find(Fields[0]))
                Model->Gaits.Add(FInstalledModel::FGait{Fields[1], FCString::Atod(*Fields[2]),
                    FCString::Atod(*Fields[3]), FCString::Atod(*Fields[4]), {}});
        }
        Bindings.Reset();
        GConfig->GetArray(Section, TEXT("Strike"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            FString Appearance, Path;
            if (Binding.Split(TEXT("|"), &Appearance, &Path))
                if (auto* Model = Models.Find(Appearance)) Model->StrikePath = MoveTemp(Path);
        }
        Bindings.Reset();
        GConfig->GetArray(Section, TEXT("WorkClip"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            TArray<FString> Fields;
            if (Binding.ParseIntoArray(Fields, TEXT("|")) != 3) continue;
            if (auto* Model = Models.Find(Fields[0])) Model->WorkClips.Add(Fields[1], {Fields[2], {}});
        }
        for (const auto& Pair : Models)
        {
            FString Look, Least;
            if (Pair.Key.Split(TEXT("#from"), &Look, &Least)) AmountLooks.FindOrAdd(Look).Emplace(FCString::Atod(*Least), Pair.Key);
        }
        Bindings.Reset();
        GConfig->GetArray(Section, TEXT("CombatFit"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            FString Appearance, Digest;
            if (Binding.Split(TEXT("|"), &Appearance, &Digest))
                if (auto* Model = Models.Find(Appearance)) Model->FitDigest = MoveTemp(Digest);
        }
        Bindings.Reset();
        GConfig->GetArray(Section, TEXT("CombatClip"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            TArray<FString> Fields;
            Binding.ParseIntoArray(Fields, TEXT("|"));
            if (Fields.Num() != 4) continue;
            if (auto* Model = Models.Find(Fields[0]))
                Model->FittedClips.Add(Fields[1], FInstalledModel::FFittedClip{Fields[3], Fields[2] == TEXT("1"), {}});
        }
        FString MaterialPath;
        if (GConfig->GetString(Section, TEXT("TerrainMaterial"), MaterialPath, GGameIni))
            TerrainMaterial = LoadObject<UMaterialInterface>(nullptr, *MaterialPath);
        if (GConfig->GetString(Section, TEXT("RiverMaterial"), MaterialPath, GGameIni))
            RiverMaterial = LoadObject<UMaterialInterface>(nullptr, *MaterialPath);
        if (GConfig->GetString(Section, TEXT("FireVolume"), MaterialPath, GGameIni))
            if (auto* Base = LoadObject<UMaterialInterface>(nullptr, *MaterialPath))
                FirePaint = UMaterialInstanceDynamic::Create(Base, this);
        GConfig->GetString(Section, TEXT("channelTerrain"), ChannelTerrain, GGameIni);
        GConfig->GetString(Section, TEXT("riverStone"), RiverStone, GGameIni);
        GConfig->GetString(Section, TEXT("riverGrass"), RiverGrass, GGameIni);
        GConfig->GetString(Section, TEXT("riverFern"), RiverFern, GGameIni);
        GConfig->GetString(Section, TEXT("hillTree"), HillTree, GGameIni);
        GConfig->GetString(Section, TEXT("ridgeFir"), RidgeFir, GGameIni);
        GConfig->GetString(Section, TEXT("hillShrub"), HillShrub, GGameIni);
        if (GConfig->GetString(Section,TEXT("PictureMask"),MaterialPath,GGameIni))
            PictureMaskMaterial = LoadObject<UMaterialInterface>(nullptr,*MaterialPath);
        if (GConfig->GetString(Section,TEXT("SceneReveal"),MaterialPath,GGameIni))
        {
            auto* Material = LoadObject<UMaterialInterface>(nullptr,*MaterialPath);
            if (Material && PictureMaskMaterial)
            {
                MaskPlane = LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
                RevealPass = CreateDefaultSubobject<UPostProcessComponent>(TEXT("SeeThroughReveal"));
                RevealPass->SetupAttachment(GetRootComponent());
                RevealPass->bUnbound = true;
                RevealPass->bEnabled = false;
                RevealMaterial = UMaterialInstanceDynamic::Create(Material,this);
                RevealPass->Settings.AddBlendable(RevealMaterial,1.f);
            }
        }
        Bindings.Reset();
        GConfig->GetBool(Section, TEXT("LandscapeHorizon"), bLandscapeHorizon, GGameIni);
        GConfig->GetArray(Section, TEXT("Embed"), EmbeddedKeys, GGameIni);
        GConfig->GetArray(Section, TEXT("Canopy"), CanopyKeys, GGameIni);
        GConfig->GetArray(Section, TEXT("SwardForm"), Sward, GGameIni);
        GConfig->GetArray(Section, TEXT("BrushForm"), Brush, GGameIni);
        GConfig->GetArray(Section, TEXT("StoneForm"), StoneForms, GGameIni);
        GConfig->GetArray(Section, TEXT("FloorForm"), FloorForms, GGameIni);
        GConfig->GetArray(Section, TEXT("SurfaceFinish"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            FString Key, Finish;
            if (!Binding.Split(TEXT("|"), &Key, &Finish)) continue;
            if (Finish == TEXT("bedded")) SurfaceFinishes.Add(Key, EFinish::Bedded);
            if (Finish == TEXT("sawn")) SurfaceFinishes.Add(Key, EFinish::Sawn);
        }
        Bindings.Reset();
        GConfig->GetArray(Section, TEXT("Structure"), Bindings, GGameIni);
        for (const auto& Binding : Bindings)
        {
            FString Key, Hex;
            if (Binding.Split(TEXT("|"), &Key, &Hex))
                StructureColors.Add(MoveTemp(Key), FColor::FromHex(Hex));
        }
    }
}

void AOpenLegendScene::BeginPlay()
{
    Super::BeginPlay();
    GraphicsTierHandle = OnOpenLegendGraphicsTierChanged().AddUObject(
        this, &AOpenLegendScene::RefreshMutableGraphicsTier);
    LoadWork();
}

void AOpenLegendScene::EndPlay(const EEndPlayReason::Type Reason)
{
    if (GraphicsTierHandle.IsValid())
    {
        OnOpenLegendGraphicsTierChanged().Remove(GraphicsTierHandle);
        GraphicsTierHandle.Reset();
    }
#if !UE_BUILD_SHIPPING
    ClearDevCrowd();
    if (DevHearthLight.IsValid()) DevHearthLight->DestroyComponent();
    DevHearthLight.Reset();
    if (DevHearthFillLight.IsValid()) DevHearthFillLight->DestroyComponent();
    DevHearthFillLight.Reset();
#endif
    Clear();
    MutableAssets.Reset();
    Super::EndPlay(Reason);
}

void AOpenLegendScene::RefreshMutableGraphicsTier()
{
    const bool bHighLumen = OpenLegendHighLumenTier();
    if (OwnArt.Mutable) OwnArt.Mutable->RefreshGraphicsTier(MutableAssets, bHighLumen);
    for (auto& Entry : Contacts)
        if (Entry.Value.Art.Mutable) Entry.Value.Art.Mutable->RefreshGraphicsTier(MutableAssets, bHighLumen);
#if !UE_BUILD_SHIPPING
    for (auto& Extra : DevCrowd)
        if (Extra.Mutable) Extra.Mutable->RefreshGraphicsTier(MutableAssets, bHighLumen);
#endif
}

double AOpenLegendScene::FSurface::DiagonalGap(const FVector& P) const
{
    return DiagonalNormal.X * (P.X - MinX) + DiagonalNormal.Y * (P.Z - MaxZ);
}

bool AOpenLegendScene::FSurface::Contains(const FVector& P) const
{
    return P.X >= MinX - SeamEpsilon && P.X <= MaxX + SeamEpsilon
        && P.Z >= MinZ - SeamEpsilon && P.Z <= MaxZ + SeamEpsilon
        && (!HasDiagonal() || DiagonalGap(P) <= SeamEpsilon);
}

double AOpenLegendScene::FSurface::HeightAt(const FVector& P) const
{
    return Y + (P.X - MinX) * SlopeX + (P.Z - MinZ) * SlopeZ;
}

double AOpenLegendScene::FSurface::GradeArea(double X, double Z, double Radius) const
{
    const double X0 = FMath::Max(MinX, X - Radius), X1 = FMath::Min(MaxX, X + Radius);
    const double Z0 = FMath::Max(MinZ, Z - Radius), Z1 = FMath::Min(MaxZ, Z + Radius);
    const double Area = (X1 - X0) * (Z1 - Z0);
    if (!HasDiagonal()) return Area;

    // Inside the min half, the area beyond both cuts is itself a similar
    // triangle. Subtract the two far strips and restore their intersection.
    const double Width = MaxX - MinX, Depth = MaxZ - MinZ;
    const auto Beyond = [&](double CutX, double CutZ)
    {
        const double Scale = (MaxX - CutX) / Width - (CutZ - MinZ) / Depth;
        return .5 * Width * Depth * FMath::Square(FMath::Max(0., Scale));
    };
    const double MinArea = FMath::Clamp(Beyond(X0, Z0) - Beyond(X1, Z0) - Beyond(X0, Z1) + Beyond(X1, Z1), 0., Area);
    return DiagonalNormal.X > 0. ? MinArea : Area - MinArea;
}

double AOpenLegendScene::FSurface::DistanceToEdge(const FVector& P, const FVector2D& Dir) const
{
    double Exit = TNumericLimits<double>::Max();
    if (Dir.X != 0)
        Exit = FMath::Min(Exit, ((Dir.X > 0 ? MaxX : MinX) - P.X) / Dir.X);
    if (Dir.Y != 0)
        Exit = FMath::Min(Exit, ((Dir.Y > 0 ? MaxZ : MinZ) - P.Z) / Dir.Y);
    if (HasDiagonal())
    {
        const double Outward = FVector2D::DotProduct(DiagonalNormal, Dir);
        if (Outward > 1.e-12) Exit = FMath::Min(Exit, -DiagonalGap(P) / Outward);
    }
    return FMath::Max(0.0, Exit);
}

bool AOpenLegendScene::FSurface::ClearsTop(const FVector& From, const FVector& To,
    double Radius, double Height, double Tolerance) const
{
    if (SlopeX == 0. && SlopeZ == 0. && FMath::Min(From.Y, To.Y) + SupportContactTolerance >= Y)
        return true;

    // Match spatial/scene.rs::clip. A foot can start well below a neighbouring deck
    // while climbing a ramp. Only its height while the body touches the deck counts.
    double Enter = 0., Leave = 1.;
    const auto ClipPlane = [&](double StartGap, double EndGap, double Expansion)
    {
        const double Limit = Expansion - SeamEpsilon;
        const double Change = EndGap - StartGap;
        if (FMath::Abs(Change) < SeamEpsilon) return StartGap <= Limit;
        const double At = (Limit - StartGap) / Change;
        if (Change < 0.) Enter = FMath::Max(Enter, At);
        else Leave = FMath::Min(Leave, At);
        return Enter <= Leave;
    };
    constexpr double Skin = WalkSkinCm / 100.;
    const double Side = Radius + Skin;
    if ((DiagonalNormal.X <= 0. && !ClipPlane(From.X - MaxX, To.X - MaxX, Side))
        || (DiagonalNormal.X >= 0. && !ClipPlane(MinX - From.X, MinX - To.X, Side))
        // The diagonal has a unit normal. Project the round footprint, not its bounding box.
        || (HasDiagonal() && !ClipPlane(DiagonalGap(From), DiagonalGap(To), Side))
        || !ClipPlane(From.Z - MaxZ, To.Z - MaxZ, Side) || !ClipPlane(MinZ - From.Z, MinZ - To.Z, Side))
        return true;
    const double SlopePadding = Side * (FMath::Abs(SlopeX) + FMath::Abs(SlopeZ));
    const double FromTop = HeightAt(From), ToTop = HeightAt(To);
    if (!ClipPlane(From.Y - FromTop, To.Y - ToTop, Skin + SlopePadding)
        || !ClipPlane(SolidBase.Get(FromTop - Thickness) - From.Y, SolidBase.Get(ToTop - Thickness) - To.Y,
            Height + Skin + (SolidBase ? 0. : SlopePadding)))
        return true;

    const auto Above = [&](double At)
    {
        FVector Point = FMath::Lerp(From, To, At);
        if (HasDiagonal())
        {
            const double Gap = FMath::Max(0., DiagonalGap(Point));
            Point.X -= Gap * DiagonalNormal.X;
            Point.Z -= Gap * DiagonalNormal.Y;
        }
        return Point.Y + Tolerance >= HeightAt({FMath::Clamp(Point.X, MinX, MaxX), Point.Y, FMath::Clamp(Point.Z, MinZ, MaxZ)});
    };
    const auto AtEdge = [&](double A, double B, double Edge)
    {
        if (FMath::Abs(B - A) < SeamEpsilon) return true;
        const double At = (Edge - A) / (B - A);
        return At <= Enter || At >= Leave || Above(At);
    };
    if (HasDiagonal())
    {
        // The closest point also changes its linear path at the diagonal
        // and where the projected point reaches either end of that edge.
        const auto Along = [&](const FVector& P)
        {
            return (P.X - MinX) * FMath::Abs(DiagonalNormal.Y) - (P.Z - MaxZ) * FMath::Abs(DiagonalNormal.X);
        };
        const double Start = Along(From), End = Along(To);
        if (!AtEdge(DiagonalGap(From), DiagonalGap(To), 0.)
            || !AtEdge(Start, End, 0.) || !AtEdge(Start, End, FVector2D(MaxX - MinX, MaxZ - MinZ).Size()))
            return false;
    }
    return Above(Enter) && Above(Leave)
        && AtEdge(From.X, To.X, MinX) && AtEdge(From.X, To.X, MaxX)
        && AtEdge(From.Z, To.Z, MinZ) && AtEdge(From.Z, To.Z, MaxZ);
}

UStaticMeshComponent* AOpenLegendScene::Body()
{
    if (!BodyShape) return nullptr;
    auto* Mesh = NewObject<UStaticMeshComponent>(this);
    Mesh->SetStaticMesh(BodyShape);
    Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
    Mesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Mesh->SetupAttachment(GetRootComponent());
    Mesh->RegisterComponent();
    return Mesh;
}

UStaticMeshComponent* AOpenLegendScene::Box(const FVector& Center, const FVector& Size,
    bool bMovement, bool bSight, UMaterialInterface* Material, bool bPublicLayout)
{
    if (!BoxShape) return nullptr;
    auto* Mesh = NewObject<UStaticMeshComponent>(this);
    Mesh->SetStaticMesh(BoxShape);
    if (Material) Mesh->SetMaterial(0, Material);
    SetPublicCollision(*Mesh, bMovement, bSight);
    Mesh->SetupAttachment(GetRootComponent());
    Mesh->SetRelativeLocation(Center);
    Mesh->SetRelativeScale3D(Size / BoxShape->GetBoundingBox().GetSize());
    Mesh->RegisterComponent();
    if (bPublicLayout)
    {
        Geometry.Add(Mesh);
        if (bMovement)
        {
            const FVector Min = Center - Size / 2., Max = Center + Size / 2.;
            WalkingPlanes.Add(Mesh, {
                {1., 0., 0., Max.X}, {-1., 0., 0., -Min.X},
                {0., 1., 0., Max.Y}, {0., -1., 0., -Min.Y},
                {0., 0., 1., Max.Z}, {0., 0., -1., -Min.Z},
            });
        }
    }
    return Mesh;
}

UPrimitiveComponent* AOpenLegendScene::Prism(
    TConstArrayView<FVector> Top, TConstArrayView<FVector> Bottom, bool bMovement, bool bSight,
    UMaterialInterface* Material, bool bPublicLayout)
{
    const int32 Corners = Top.Num();
    TArray<FVector> Hull;
    Hull.Reserve(2 * Corners);
    FVector Center = FVector::ZeroVector;
    for (const auto Face : {Top, Bottom})
    {
        for (const FVector& Point : Face)
        {
            Hull.Add(ToScene(Point));
            Center += Hull.Last() / (2 * Corners);
        }
    }

    FWalkingPlanes Planes;
    TArray<FVector> Vertices, Normals;
    TArray<int32> Triangles;
    TArray<FVector2D> UV;
    Vertices.Reserve(24);
    Normals.Reserve(24);
    Triangles.Reserve(36);
    UV.Reserve(24);
    const auto AddFace = [&](int32 First, int32 Second, int32 Third, int32 Fourth = INDEX_NONE)
    {
        const FVector& A = Hull[First];
        const FVector& B = Hull[Second];
        const FVector& C = Hull[Third];
        FVector Normal = FVector::CrossProduct(C - A, B - A).GetSafeNormal();
        if (Normal.IsNearlyZero() && Fourth != INDEX_NONE)
            Normal = FVector::CrossProduct(Hull[Fourth] - A, C - A).GetSafeNormal();
        if (Normal.IsNearlyZero()) return;
        const bool bFlip = FVector::DotProduct(Normal, A - Center) < 0;
        if (bFlip) Normal = -Normal;
        if (bPublicLayout && bMovement) Planes.Emplace(A, Normal);
        const int32 Base = Vertices.Num();
        Vertices.Append({A, B, C});
        Normals.Append({Normal, Normal, Normal});
        UV.Append({{0, 0}, {1, 0}, {1, 1}});
        if (bFlip) Triangles.Append({Base, Base + 2, Base + 1});
        else Triangles.Append({Base, Base + 1, Base + 2});
        if (Fourth != INDEX_NONE)
        {
            Vertices.Add(Hull[Fourth]);
            Normals.Add(Normal);
            UV.Add({0, 1});
            if (bFlip) Triangles.Append({Base, Base + 3, Base + 2});
            else Triangles.Append({Base, Base + 2, Base + 3});
        }
    };
    AddFace(0, 1, 2, Corners == 4 ? 3 : INDEX_NONE);
    AddFace(Corners, 2 * Corners - 1, 2 * Corners - 2, Corners == 4 ? 5 : INDEX_NONE);
    for (int32 I = 0; I < Corners; ++I)
    {
        const int32 Next = (I + 1) % Corners;
        AddFace(I, I + Corners, Next + Corners, Next);
    }

    auto* Mesh = NewObject<UProceduralMeshComponent>(this);
    Mesh->SetupAttachment(GetRootComponent());
    Mesh->bUseComplexAsSimpleCollision = false;
    SetPublicCollision(*Mesh, bMovement, bSight);
    Mesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UV, {}, {}, false);
    if (Material) Mesh->SetMaterial(0, Material);
    Mesh->AddCollisionConvexMesh(MoveTemp(Hull));
    Mesh->RegisterComponent();
    if (bPublicLayout)
    {
        Geometry.Add(Mesh);
        // A degenerate hull needs its normal collision fallback.
        if (Planes.Num() == Corners + 2) WalkingPlanes.Add(Mesh, MoveTemp(Planes));
    }
    return Mesh;
}

void AOpenLegendScene::ClearGeometry()
{
    ClearScenery();
    ++GeometryRevision;
    for (const auto& Part : Geometry)
        if (Part.IsValid()) Part->DestroyComponent();
    Geometry.Reset();
    WalkingPlanes.Reset();
    ProtectedGround.Reset();
    PickableSupports.Reset();
    PickableBlockers.Reset();
    SupportIds.Reset();
    Surfaces.Reset();
    TilePace.Reset();
    MaxPaceFactor = 1.;
    RiverPaint.Reset();
    WadingCells.Empty();
    LastWaterStep.Reset();
    MapWidth = MapHeight = 0;
    Map.Reset();
    bHasGeometry = false;
    Sight.Reset();
    SoundBarriers.Reset();
    Hearing.Reset();
    DrawHearingGuide();
    RefreshSightGuide();
}

void AOpenLegendScene::ClearArt(FBodyArt& Art)
{
    if (auto* SceneWorld = GetWorld(); SceneWorld && Art.IdleTimer.IsValid())
        SceneWorld->GetTimerManager().ClearTimer(Art.IdleTimer);
    RefreshCombatMounts(Art, false);
    RefreshCombatMount(Art, nullptr, Art.WornAttachment);
    DropTool(Art);
    if (Art.Mutable)
    {
        Art.Mutable->Destroy();
        Art.Mutable.Reset();
    }
    for (const auto& Part : Art.Parts)
        if (Part.IsValid()) Part->DestroyComponent();
    if (Art.PictureMask.IsValid()) Art.PictureMask->DestroyComponent();
    if (Art.FireVolume.IsValid()) Art.FireVolume->DestroyComponent();
    if (Art.Illustration.IsValid()) Art.Illustration->DestroyComponent();
    Art = FBodyArt{};
}

void AOpenLegendScene::UpdatePictureAnimation(FBodyArt& Art)
{
    if (Art.Mutable) Art.Mutable->SetAnimationPaused(bPictureAnimationPaused);
    if (!Art.IdleTimer.IsValid()) return;
    if (bPictureAnimationPaused)
    {
        GetWorldTimerManager().PauseTimer(Art.IdleTimer);
        // A paused browser hearth shows the opening frame of its sheet.
        if (auto* Picture = Art.Illustration.Get())
            SetPictureFrame(*Picture, Art.PictureMask.Get(), 0);
    }
    else
        GetWorldTimerManager().UnPauseTimer(Art.IdleTimer);
}

bool AOpenLegendScene::UpdateArt(FBodyArt& Art, UStaticMeshComponent& Body, const FObject& Row,
    double Height)
{
    const FString BodyState = String(Row, TEXT("bodyState"));
    const FString Kind = String(Row, TEXT("kind"));
    Art.bClimbs = Kind != TEXT("station") && Kind != TEXT("resource");
    const auto& MutableReg = MutableCharacterRegistry();
    if (bUseArt && BodyState.IsEmpty() && MutableReg.IsConfigured())
    {
        const FString AppearanceKey = String(Row, TEXT("appearance"));
        if (const auto* Profile = MutableReg.Profiles.Find(AppearanceKey))
        {
            FMutableWardrobeState Desired = ResolveMutableWardrobeState(MutableReg, *Profile, Row, Height);
#if !UE_BUILD_SHIPPING
            if (&Art == &OwnArt && DevOwnMutableOverride.IsSet())
                Desired = *DevOwnMutableOverride;
#endif
            const bool bAlreadyMutable = Art.Mutable && SameWireText(Art.MutableAppearanceKey, AppearanceKey);
            if (!bAlreadyMutable)
            {
                ClearArt(Art);
                auto NewRuntime = MakeUnique<FMutableCharacterRuntime>();
                const bool bIsOwn = (&Art == &OwnArt);
                const bool bReady = NewRuntime->Initialize(
                    this, GetRootComponent(), MutableReg, MutableAssets, Desired, Art.Parts,
                    [Weak = TWeakObjectPtr(this), bIsOwn]()
                    {
                        if (auto* Self = Weak.Get())
                        {
                            if (bIsOwn) Self->RefreshReveal(Self->OwnArt, Self->OwnBody, nullptr);
                            else
                            {
                                for (auto& Pair : Self->Contacts)
                                    Self->RefreshReveal(Pair.Value.Art, Pair.Value.Mesh.Get(), &Pair.Value.Foot, Pair.Key == Self->HoveredContact);
                            }
                        }
                    });
                if (bReady)
                {
                    Art.Mutable = MoveTemp(NewRuntime);
                    Art.MutableAppearanceKey = AppearanceKey;
                    Art.Paths = TEXT("mutable|") + AppearanceKey;
                    Art.Model = nullptr;
                    Art.ModelYaw = MutableReg.ModelYaw;
                    Art.Height = Desired.StatureMetres;
                    Art.Offset = FVector::ZeroVector;
                    Art.bLying = false;
                    Art.Mutable->SetAnimationPaused(bPictureAnimationPaused);
                    Body.SetVisibility(false);
                    Body.SetCastShadow(false);
                    return true;
                }
            }
            else
            {
                const bool bHeightChanged = !FMath::IsNearlyEqual(Art.Height, double(Desired.StatureMetres), 1e-4);
                Art.Mutable->UpdateState(MutableReg, MutableAssets, Desired, Art.Parts);
                Art.Height = Desired.StatureMetres;
                return bHeightChanged;
            }
        }
    }
    const bool bAnimalRemains = (BodyState == TEXT("dead") || BodyState == TEXT("rotting"))
        && (Kind == TEXT("animal") || (Kind == TEXT("remains") && String(Row, TEXT("bodyPlan")) == TEXT("quadruped")));
    const bool bDowned = BodyState == TEXT("incapacitated");
    const FInstalledModel* Model = nullptr;
    if (bUseArt && (BodyState.IsEmpty() || bAnimalRemains || bDowned))
    {
        FString Key = String(Row, TEXT("appearance"));
        double Quantity;
        const bool bCounted = Number(Row, TEXT("quantity"), Quantity);
        if (const auto* Sizes = bCounted ? AmountLooks.Find(Key) : nullptr)
        {
            double Most = -1;
            for (const auto& Size : *Sizes)
                if (Size.Key <= Quantity && Size.Key > Most)
                {
                    Most = Size.Key;
                    Key = Size.Value;
                }
        }
        FString State;
        if (bCounted && Quantity == 0) State = TEXT("#depleted");
        else if (Bool(Object(Row, TEXT("heat")), TEXT("lit"))) State = TEXT("#lit");
        const auto FindAppearance = [&](const FString& Appearance) -> const FInstalledModel*
        {
            if (!State.IsEmpty())
                if (const auto* Variant = Models.Find(Appearance + State)) return Variant;
            return Models.Find(Appearance);
        };
        Model = FindAppearance(Key);
        if (!Model) Model = FindAppearance(Kind + TEXT(":") + String(Row, TEXT("subtype")));
    }
    if (Model && !Model->FitDigest.IsEmpty())
    {
        const auto Observed = Object(Row, TEXT("combatPose"));
        const auto Pose = Observed ? Observed : Object(Row, TEXT("combatAnimation"));
        const FString Clip = Observed ? String(Object(Pose, TEXT("animation")), TEXT("clip"))
            : String(Pose, TEXT("clip"));
        double FittedHeight;
        if (SameWireText(String(Pose, TEXT("fitSha256")), Model->FitDigest)
            && Model->FittedClips.Contains(Clip)
            && Number(Pose, TEXT("bodyHeight"), FittedHeight) && FittedHeight > 0)
            Height = FittedHeight; // The fitted clip already supplies the animated crouch.
    }
    const FString Path = Model ? Model->Assets : FString();
    const double ModelYaw = Model ? Model->Yaw : 0;
    const bool bPlume = Path.StartsWith(TEXT("staticFire|"), ESearchCase::CaseSensitive);
    const bool bLaid = Path.StartsWith(TEXT("laid|"), ESearchCase::CaseSensitive);
    const bool bStatic = bPlume || bLaid || Path.StartsWith(TEXT("static|"), ESearchCase::CaseSensitive);
    const bool bBurning = bPlume && FirePaint && Bool(Object(Row, TEXT("heat")), TEXT("lit"));
    const bool bLying = (bAnimalRemains || bDowned) && !Path.IsEmpty();
    if (Model == Art.Model && Path.Equals(Art.Paths, ESearchCase::CaseSensitive) && Height == Art.Height
        && ModelYaw == Art.ModelYaw && bLying == Art.bLying && bBurning == Art.FireVolume.IsValid()) return false;
    int32 LoopFrames = 0;
    if (!Path.Equals(Art.Paths, ESearchCase::CaseSensitive))
    {
        ClearArt(Art);
        TArray<FString> Parts;
        Path.ParseIntoArray(Parts, TEXT("|"));
        const bool bPicture = Parts.Num() == 4 && Parts[0] == TEXT("picture");
        if (Parts.Num() == 1 || bPicture)
        {
            if (auto* Texture = LoadObject<UTexture2D>(nullptr, *Parts.Last()))
            {
                auto* Picture = NewObject<UBillboardComponent>(this);
                Picture->SetSprite(Texture);
                if (bPicture)
                {
                    Art.PictureHeight = FCString::Atod(*Parts[1]);
                    const int32 Frames = FCString::Atoi(*Parts[2]);
                    if (Frames > 1 && Frames <= Texture->GetSizeX())
                    {
                        Picture->SetUV(0, Texture->GetSizeX() / Frames, 0, Texture->GetSizeY());
                        LoopFrames = Frames - 1;
                    }
                }
                Picture->SetHiddenInGame(false);
                Picture->SetupAttachment(&Body);
                Picture->RegisterComponent();
                Art.Illustration = Picture;
            }
        }
        const bool bAnimated = !bPicture && !bStatic && Parts.Num() >= 4;
        if (bAnimated)
        {
            Art.ModelHeight = FCString::Atod(*Parts[0]);
            if (auto* Idle = LoadObject<UAnimationAsset>(nullptr, *Parts[1]))
            {
                LoadedClips.AddUnique(Idle);
                Art.Idle = Idle;
            }
            if (auto* Run = LoadObject<UAnimationAsset>(nullptr, *Parts[2]))
            {
                LoadedClips.AddUnique(Run);
                Art.Run = Run;
            }
            for (const auto& Gait : Model->Gaits)
                if (!Gait.Clip.IsValid())
                    if (auto* Clip = LoadObject<UAnimationAsset>(nullptr, *Gait.Path))
                    {
                        LoadedClips.AddUnique(Clip);
                        Gait.Clip = Clip;
                    }
            if (!Model->StrikePath.IsEmpty())
                if (auto* Clip = LoadObject<UAnimationAsset>(nullptr, *Model->StrikePath))
                {
                    LoadedClips.AddUnique(Clip);
                    Art.Strike = Clip;
                }
        }
        const int32 FirstMesh = bStatic ? 1 : bAnimated ? 3 : Parts.Num();
        for (int32 I = FirstMesh; I < Parts.Num(); ++I)
        {
            auto* Mesh = LoadObject<UObject>(nullptr, *Parts[I]);
            UMeshComponent* Visual = nullptr;
            if (auto* Skeletal = Cast<USkeletalMesh>(Mesh))
            {
                auto* Component = NewObject<USkeletalMeshComponent>(this);
                Component->SetSkeletalMeshAsset(Skeletal);
                Visual = Component;
            }
            else if (auto* Static = Cast<UStaticMesh>(Mesh))
            {
                auto* Component = NewObject<UStaticMeshComponent>(this);
                Component->SetStaticMesh(Static);
                Visual = Component;
            }
            if (!Visual) break;
            Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Visual->SetupAttachment(GetRootComponent());
            Visual->RegisterComponent();
            if (auto* Skeletal = Cast<USkeletalMeshComponent>(Visual))
            {
                if (auto* Idle = Art.Idle.Get()) Skeletal->PlayAnimation(Idle, true);
                else Skeletal->SetComponentTickEnabled(false);
            }
            Art.Parts.Add(Visual);
        }
        if ((bStatic || bAnimated) && (Art.Parts.Num() != Parts.Num() - FirstMesh
            || (bAnimated && (!Art.Idle.IsValid() || !Art.Run.IsValid() || Art.ModelHeight <= 0))))
            ClearArt(Art);
        Art.Paths = Path;
        const bool bDrawBody = Art.Parts.IsEmpty() && !Art.Illustration.IsValid();
        Body.SetVisibility(bDrawBody);
        Body.SetCastShadow(bDrawBody);
    }
    // Keep the translucent volume out of the solid model's bounds, pick shape
    // and reveal stencil. A change of permitted art clears it with the contact.
    if (bBurning && !Art.Parts.IsEmpty() && !Art.FireVolume.IsValid())
    {
        auto* Volume = NewObject<UStaticMeshComponent>(this);
        Volume->SetStaticMesh(BoxShape);
        Volume->SetReverseCulling(true); // The exit face survives when the camera enters the box.
        Volume->SetMaterial(0, FirePaint);
        Volume->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Volume->SetCanEverAffectNavigation(false);
        Volume->SetCastShadow(false);
        Volume->SetupAttachment(GetRootComponent());
        Volume->SetRelativeScale3D(FVector(1.2, 1.2, 1.8));
        Volume->RegisterComponent();
        Art.FireVolume = Volume;
    }
    else if (!bBurning && Art.FireVolume.IsValid())
    {
        Art.FireVolume->DestroyComponent();
        Art.FireVolume.Reset();
    }
    if (Art.Model != Model) RefreshCombatMount(Art, nullptr, Art.WornAttachment);
    Art.Model = Model;
    Art.Height = Height;
    Art.ModelYaw = ModelYaw;
    if (auto* Picture = Art.Illustration.Get())
    {
        // UE draws each billboard half-extent at a quarter centimetre per texel.
        // The server-sized body owns its position, picking and movement.
        const double CanvasHeight = Art.PictureHeight > 0 ? Art.PictureHeight : Height;
        Picture->SetWorldScale3D(FVector(CanvasHeight * 200.0 / Picture->Sprite->GetSizeY()));
        Picture->SetRelativeLocation(FVector(0, 0, (CanvasHeight - Height) * 50 / Body.GetComponentScale().Z));
        AttachPictureSurface(Art,*Picture,CanvasHeight,!Bool(Object(Row,TEXT("heat")),TEXT("lit")),bLying);
        if (LoopFrames > 0)
        {
            // The first drawing is the still pose. After a hitch only update the next visible frame.
            GetWorldTimerManager().SetTimer(Art.IdleTimer,
                FTimerDelegate::CreateWeakLambda(Picture, [Picture, Mask = Art.PictureMask, LoopFrames]
                {
                    const int32 Frame = int32(Picture->U / Picture->UL);
                    SetPictureFrame(*Picture, Mask.Get(), 1 + Frame % LoopFrames);
                }), 0.25f, {.bLoop = true, .bMaxOncePerFrame = true});
            UpdatePictureAnimation(Art);
        }
    }
    if (!Art.Parts.IsEmpty())
    {
        // Animated exports stand on their origin. The imported binding pose can
        // be far smaller or higher than the body rendered by Idle and Run.
        // Remains use the authored model size, since their interaction body is shallow.
        // Keep art on the ground without moving the server-owned foot or pick shape.
        const double Scale = (bStatic || bLying) ? 1.0 : Height / Art.ModelHeight;
        FBox RestingBounds(ForceInit);
        for (const auto& Part : Art.Parts)
        {
            if (!Part.IsValid()) continue;
            Part->SetWorldScale3D(FVector(Scale));
            if (auto* Skeletal = Cast<USkeletalMeshComponent>(Part.Get()); Skeletal && bLying != Art.bLying)
            {
                auto* Idle = Art.Idle.Get();
                if (Idle) Skeletal->PlayAnimation(Idle, !bLying);
                if (bLying)
                {
                    Skeletal->Stop();
                    Skeletal->RefreshBoneTransforms();
                }
                Skeletal->SetComponentTickEnabled(Idle && !bLying);
            }
            if (!bLying && !bStatic) continue;
            if (const auto* Skeletal = Cast<USkeletalMeshComponent>(Part.Get()))
                RestingBounds += Skeletal->GetSkeletalMeshAsset()->GetImportedBounds().GetBox();
            else if (const auto* Static = Cast<UStaticMeshComponent>(Part.Get()))
                RestingBounds += Static->GetStaticMesh()->GetBoundingBox();
        }
        if (RestingBounds.IsValid)
        {
            const FQuat Rotation = bLying ? RestingArtRotation(ModelYaw) : FQuat::Identity;
            const FBox Grounded = RestingBounds.TransformBy(FTransform(Rotation));
            const FVector Center = Grounded.GetCenter();
            Art.Offset = Rotation.UnrotateVector(FVector(-Center.X, -Center.Y, -Grounded.Min.Z));
            if (bLaid)
            {
                // It starts at the server's point and lies away from it. Side branches make the
                // box wider than the wood.
                Art.Offset = FVector::ZeroVector;
                Art.LaidFrom = .01 * FMath::Max(0., Grounded.Min.X);
                Art.LaidMetres = .01 * Grounded.Max.X;
                Art.LaidThick = .007 * FMath::Min(Grounded.GetSize().Y, Grounded.GetSize().Z);
            }
        }
        else Art.Offset = FVector::ZeroVector;
    }
    if (bLying != Art.bLying)
    {
        Art.bMoving = Art.bGaitHeld = false;
        Art.RunPhase = 0;
        Art.Gait = nullptr;
        Art.StrikePhase.Reset();
    }
    Art.bLying = bLying;
    return true;
}

void AOpenLegendScene::AnimateBody(FBodyArt& Art, bool bMoving, bool bHoldGait, bool bForce)
{
    if (Art.Mutable)
    {
        AnimateBodyGait(Art, bMoving ? EMotionGait::Walk : EMotionGait::Idle, bHoldGait, bForce);
        return;
    }
    if (Art.bLying || (!bForce && Art.bMoving == bMoving && Art.bGaitHeld == bHoldGait)) return;
    const bool bChangedClip = bForce || Art.bMoving != bMoving;
    if (!bMoving)
    {
        Art.RunPhase = 0;
        Art.Gait = nullptr;
    }
    Art.bMoving = bMoving;
    Art.bGaitHeld = bHoldGait;
    if (Art.FittedPhase || Art.StrikePhase) return;
    auto* Clip = bMoving ? Art.TravelClip() : Art.Idle.Get();
    if (!Clip) return;
    for (const auto& Part : Art.Parts)
        if (auto* Skeletal = Cast<USkeletalMeshComponent>(Part.Get()))
        {
            if (bChangedClip) Skeletal->PlayAnimation(Clip, true);
            if (auto* Instance = Skeletal->GetSingleNodeInstance()) Instance->SetPlaying(Art.PlaysFreely());
        }
}

void AOpenLegendScene::AnimateBodyGait(FBodyArt& Art, EMotionGait Gait, bool bHoldGait, bool bForce)
{
    if (!Art.Mutable) return;
#if !UE_BUILD_SHIPPING
    if (&Art == &OwnArt && DevGaitOverride.IsSet())
    {
        Gait = *DevGaitOverride;
        bHoldGait = DevGaitPausePhase >= 0.f;
    }
#endif
    const bool bMoving = Gait != EMotionGait::Idle;
    if (Art.bLying || (!bForce && Art.MutableGait == Gait && Art.bMoving == bMoving && Art.bGaitHeld == bHoldGait)) return;
    Art.MutableGait = Gait;
    Art.bMoving = bMoving;
    Art.bGaitHeld = bHoldGait;
    if (Art.FittedPhase || Art.StrikePhase) return;
    if (Art.Mutable)
    {
        Art.Mutable->SetGait(Gait, bHoldGait, bForce, MutableAssets);
#if !UE_BUILD_SHIPPING
        if (&Art == &OwnArt && DevGaitOverride.IsSet() && DevGaitPausePhase >= 0.f)
        {
            if (auto* BodySkel = Art.Mutable->GetBodyComponent())
            {
                if (auto* Clip = MutableAssets.GetBodyAnim(Gait))
                {
                    const float Len = Clip->GetPlayLength();
                    if (Len > 0.f)
                    {
                        const float TimePos = FMath::Clamp(DevGaitPausePhase, 0.f, 1.f) * Len;
                        Art.Mutable->SetAnimationTime(TimePos);
                    }
                }
            }
        }
#endif
    }
}

void AOpenLegendScene::PlaceBody(UStaticMeshComponent& Body, FBodyArt& Art, const FVector& Foot,
    double Height, double Yaw, TOptional<double> VisualYaw, TOptional<FVector> VisualFoot)
{
    const FVector At = ToScene(Foot);
    const FRotator Rotation(0, Yaw, 0);
    Body.SetWorldLocationAndRotation(At + FVector(0, 0, Height * 50), Rotation);
    PlaceBodyArt(Art, VisualFoot ? ToScene(VisualFoot.GetValue()) : At, VisualYaw.Get(Yaw));
}

void AOpenLegendScene::PlaceBodyArt(FBodyArt& Art, const FVector& At, double Yaw)
{
    if (auto* Volume = Art.FireVolume.Get()) Volume->SetWorldLocation(At + FVector(0, 0, 90));
    if (auto* Picture = Art.Illustration.Get())
    {
        const double Height = Art.PictureHeight > 0 ? Art.PictureHeight : Art.Height;
        const FVector Center = At + FVector(0, 0, Art.bLying && Art.PictureMask.IsValid() ? 2 : Height * 50);
        if (!Picture->GetComponentLocation().Equals(Center)) Picture->SetWorldLocation(Center);
    }
    if (!Art.Parts.IsEmpty())
    {
        // Import-axis correction belongs to the selected mesh, after the body's real heading.
        const FQuat VisualRotation = Art.bLying
            ? FRotator(0, Yaw, 0).Quaternion() * RestingArtRotation(Art.ModelYaw)
            : FRotator(Art.Pitch, Yaw + Art.ModelYaw, 0).Quaternion();
        const double RunGroundLift = (Art.Mutable && Art.Mutable->GetCurrentGait() == EMotionGait::Run) ? 4.0 : 0.0;
        const double Climb = Art.bClimbs ? 100. * WallLift(ToWorld(At)) : 0.;
        const FVector Origin = At + VisualRotation.RotateVector(Art.Offset) + FVector(0.0, 0.0, RunGroundLift + Climb);
        for (const auto& Part : Art.Parts)
        {
            // Mutable Head, Groom, and ChaosCloth attach hierarchically to BodyComp so
            // stature scale and world transforms apply strictly once without drift.
            if (Art.Mutable && Part.Get() != Art.Mutable->GetBodyComponent()) continue;
            if (Part.IsValid() && (Part->GetComponentLocation() != Origin
                || !Part->GetComponentQuat().Equals(VisualRotation)))
                Part->SetWorldLocationAndRotation(Origin, VisualRotation);
        }
    }
}

void AOpenLegendScene::ClearActors()
{
    StopWork();
    FittedContacts.Reset();
    OwnCombatAnimation.Reset();
    EntityRows.Reset();
    ContactHealth.Reset();
    OwnHealth.Reset();
    OwnHealthAttributes.Reset();
    OwnHealthLife = -1;
    RevealOrigin.Reset();
    MovingContacts.Reset();
    ContactClockRate = 0;
    HistoryEpoch.Reset();
    SetActorTickEnabled(false);
    for (auto& Pair : FireLights) if (Pair.Value.IsValid()) Pair.Value->DestroyComponent();
    VisibleFires.Reset();
    FireLights.Reset();
    FireSeconds = 0.f;
    if (FirePaint) FirePaint->SetScalarParameterValue(TEXT("FireSeconds"), FireSeconds);
    for (auto& Entry : Contacts)
    {
        ClearArt(Entry.Value.Art);
        ClearAssembly(Entry.Value);
        if (Entry.Value.Mesh.IsValid()) Entry.Value.Mesh->DestroyComponent();
        if (Entry.Value.WalkBlocker.IsValid()) Entry.Value.WalkBlocker->DestroyComponent();
    }
    if (!Contacts.IsEmpty()) ++ChoicesRevision;
    Contacts.Reset();
    Walls.Reset();
    DrawWalls();
    PickableContacts.Reset();
    ShowConstructionPreview(nullptr);
    ClearArt(OwnArt);
    if (OwnBody) OwnBody->DestroyComponent();
    OwnBody = nullptr;
    OwnHeight = OwnWidth = 0;
    bHasLastOwnFoot = false;
#if !UE_BUILD_SHIPPING
    ClearDevCrowd();
#endif
    Sight.Reset();
    SoundBarriers.Reset();
    Hearing.Reset();
    DrawHearingGuide();
    RefreshSightGuide();
}

void AOpenLegendScene::Clear()
{
    ClearActors();
    ClearGeometry();
    World.Reset();
    Timeline.Reset();
    Scope.Reset();
    DaylightPreviewHour.Reset();
    ArtRelease.Reset();
    bUseArt = false;
    UpdateDaylight(nullptr);
}

bool AOpenLegendScene::CanPreviewDaylight(const FObject& View) const
{
#if UE_BUILD_DEBUG || UE_BUILD_DEVELOPMENT
    return View.IsValid();
#else
    return Bool(Object(View, TEXT("access")), TEXT("canOperate"));
#endif
}

TOptional<double> AOpenLegendScene::PreviewHour(const FObject& View) const
{
    if (!DaylightPreviewHour || !CanPreviewDaylight(View)) return {};
    // The HUD can receive a new view before the scene has applied it.
    if (!SameWireText(World, String(View, TEXT("worldId")))
        || !SameWireText(Timeline, String(View, TEXT("saveTimeline")))
        || !SameWireText(Scope, String(Object(View, TEXT("access")), TEXT("scope")))) return {};
    return DaylightPreviewHour;
}

bool AOpenLegendScene::ChangeDaylightPreview(const FObject& View, int32 HourStep)
{
    const auto Clock = Object(View, TEXT("clock"));
    double Hour;
    if (!CanPreviewDaylight(View) || !Number(Clock, TEXT("hour"), Hour)) return false;

    const auto Preview = PreviewHour(View);
    if (HourStep)
        DaylightPreviewHour = FMath::Fmod(Preview.Get(Hour) + HourStep + 24., 24.);
    else if (Preview)
        DaylightPreviewHour.Reset();
    else
        DaylightPreviewHour = Hour;
    UpdateDaylight(Clock);
    return true;
}

// The stock UE 5.9 cloud volume stores velocity in RGB and a uniform
// multiplier in alpha. Only the material moves, never the displayed hour.
static void SetCloudWind(UMaterialInstanceDynamic& Material, bool bStill)
{
    Material.SetVectorParameterValue(TEXT("Layout_WindControls"),
        FLinearColor(1.f, 1.f, .5f, bStill ? 0.f : 1.f/3.f));
}

void AOpenLegendScene::UpdateDaylight(const FObject& Clock)
{
#if !UE_BUILD_SHIPPING
    if (Clock) LastClockView = Clock;
#endif
    const auto Policy = Object(Clock, TEXT("daylight"));
    double Hour = 0.0, Start = 0.0, End = 0.0, Elevation = 0.0;
    const bool bHasSun = Number(Clock, TEXT("hour"), Hour) && Number(Policy, TEXT("startHour"), Start)
        && Number(Policy, TEXT("endHour"), End) && Number(Policy, TEXT("noonElevationDegrees"), Elevation)
        && Start != End;
#if !UE_BUILD_SHIPPING
    if (bHasSun && DevHourOverride.IsSet()) Hour = *DevHourOverride;
#endif
    Sky->SetVisibility(bHasSun);
    const bool bLandscapeArt = bUseArt && bLandscapeHorizon;
    const bool bShowClouds = bHasSun && bLandscapeArt;
    // The engine resolves the stock cloud material when it registers the
    // component. Tune one local instance after registration and keep its wind.
    if (bShowClouds && !Clouds->IsVisible())
    {
        auto* Base = Clouds->GetMaterial();
        if (Base && !Base->IsA<UMaterialInstanceDynamic>())
        {
            auto* SkyPaint = UMaterialInstanceDynamic::Create(Base, this);
            SkyPaint->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"), -.105f);
            SkyPaint->SetScalarParameterValue(TEXT("Cloud_GlobalDensity"), .012f);
            SkyPaint->SetScalarParameterValue(TEXT("Layout_CloudGlobalScale"), 164.f);
            SetCloudWind(*SkyPaint, bSceneryStill);
            Clouds->SetMaterial(SkyPaint);
        }
    }
    Clouds->SetVisibility(bShowClouds);
    Horizon->SetVisibility(bHasSun);
    if (!bHasSun)
    {
        SetGlassNight(false);
        SetFireShadows(true);
        Sun->SetVisibility(false);
        Moon->SetVisibility(false);
        Ambient->SetLightColor(FLinearColor::White);
        Ambient->SetIntensity(1.0f);
        UpdateWaterDaylight(1.f);
        return;
    }
    // Keep the preview inside presentation. The clock still drives all gameplay.
    // The sun follows the authored orbit (docs/world-presentation.md#sun-path).
    Hour = DaylightPreviewHour.Get(Hour);
    const double Duration = FMath::Fmod(End - Start + 24.0, 24.0);
    const double Elapsed = FMath::Fmod(Hour - Start + 24.0, 24.0);
    const bool bDay = Elapsed < Duration;
    SetGlassNight(!bDay);
    const double Phase = UE_DOUBLE_PI * (bDay ? Elapsed / Duration
        : 1.0 + (Elapsed - Duration) / (24.0 - Duration));
    const double Height = FMath::Sin(Phase);
    SetFireShadows(Height < 0.4);
    const double Tilt = FMath::DegreesToRadians(Elevation);
    const FVector ToSun(FMath::Cos(Phase), Height * FMath::Sin(Tilt), Height * FMath::Cos(Tilt));
    Sun->SetWorldRotation((-ToScene(ToSun)).Rotation());
    Sun->SetVisibility(bDay);
    const float Altitude = float(Height);
    const float Day = FMath::SmoothStep(-.29f, .34f, Altitude);
    const float HighSun = bLandscapeArt ? FMath::SmoothStep(.25f, .85f, Altitude) : 0.f;
    const float LowSun = 1.f - FMath::SmoothStep(.04f, .88f, Altitude);
    const float Afterglow = LowSun * FMath::SmoothStep(-.23f, .025f, Altitude);
    const float Night = 1.f - FMath::SmoothStep(-.68f, -.12f, Altitude);
    const float Dawn = Afterglow * float(FMath::Max(0., FMath::Cos(Phase)));

    // Pale sunlight lets foliage and stone retain their own colors at midday.
    const FLinearColor Sunlit = FMath::Lerp(FLinearColor(1.f,.925f,.81f),
        FLinearColor(1.f,.96f,.885f), HighSun);
    Sun->SetIntensity((2.76f + .77f * HighSun) * FMath::SmoothStep(0.f, .24f, Altitude) *
        (.65f + .35f * FMath::Max(Altitude, 0.f)));
    Sun->SetLightColor(FMath::Lerp(Sunlit, FLinearColor(1.f,.52f,.245f), LowSun));
    Moon->SetWorldRotation(ToScene(ToSun).Rotation());
    Moon->SetIntensity(.16f * Night);
    Moon->SetVisibility(Night > 0.f);

    // The neutral reflection source is shared with diffuse fill. Tint and fade both
    // together instead of stalling on RecaptureSky or retaining a noon capture.
    const FLinearColor SkyFill = FMath::Lerp(FLinearColor(.61f,.79f,1.f),
        FLinearColor(.55f,.76f,1.f), HighSun);
    Ambient->SetLightColor(FMath::Lerp(FLinearColor(.39f,.54f,.88f), SkyFill, Day));
    Ambient->SetIntensity(.40f + .53f * Day + .14f * Afterglow + .51f * HighSun);
    // Most forward scattering comes from the first sunlight through the
    // treeline. At noon the near field stays clear and silhouettes stay sharp.
    Sun->SetVolumetricScatteringIntensity(.28f + 2.9f * Afterglow + .9f * Dawn);
    // Give distant slopes more air separation while limiting the same density's
    // effect on the closer lit volume around the player.
    Horizon->SetVolumetricFogExtinctionScale(.44f + .85f * Dawn + .36f * Afterglow - .10f * HighSun);
    Horizon->SetFogDensity(.0095f + .012f * Dawn + .0045f * HighSun);
    Horizon->SetFogHeightFalloff(.12f + .38f * Dawn);
    const FLinearColor DistantAir = FMath::Lerp(FLinearColor(.27f,.409f,.61f),
        FLinearColor(.335f,.436f,.595f), HighSun);
    Horizon->SetFogInscatteringColor(FMath::Lerp(FLinearColor(.009f,.016f,.039f),
        DistantAir, Day) + FLinearColor(.16f,.072f,.035f) * Afterglow);
    Horizon->SetDirectionalInscatteringColor(FLinearColor(.28f,.135f,.05f) * (Afterglow * FMath::SmoothStep(0.f, .1f, Altitude)));
    UpdateWaterDaylight(Day);
}

void AOpenLegendScene::UpdateWaterDaylight(float Daylight)
{
    if (WaterDaylight == Daylight) return;
    WaterDaylight = Daylight;
    if (auto* Paint = RiverPaint.Get())
        Paint->SetScalarParameterValue(TEXT("WaterDaylight"), Daylight);
}

void AOpenLegendScene::BuildPublicScene(const FObject& NewMap)
{
    ClearGeometry();
    TArray<FSceneryPlacement> Dressing;
    if (!LoadPublicGeometry(NewMap, Dressing))
        ClearGeometry();
    else
        bHasGeometry = true;
    Map = NewMap;
    RefreshScenery(Dressing);
}

EOpenLegendOpeningFrame AOpenLegendScene::OpeningFrameState() const
{
    using EState = EOpenLegendOpeningFrame;
    if (!FApp::CanEverRender()) return EState::Ready;
    if (!bHasGeometry) return Map ? EState::Unavailable : EState::Preparing;

    // A registered component can still be absent from the first draw. On
    // Metal, the PSO can also finish before the engine installs its proxy.
    const auto Ready = [](const UPrimitiveComponent* Part)
    {
        return !Part || !Part->IsRegistered() || !Part->IsVisible() || Part->bHiddenInGame
            || !Part->bRenderInMainPass || (Part->GetSceneProxy() && !Part->IsPSOPrecaching());
    };
    const auto ReadyPart = [&Ready](const auto& Part) { return Ready(Part.Get()); };
    const auto ReadyBody = [&](const UStaticMeshComponent* Body, const FBodyArt& Art)
    {
        return Ready(Body) && ReadyPart(Art.Illustration) && ReadyPart(Art.PictureMask)
            && Algo::AllOf(Art.Parts, ReadyPart);
    };
    if (!Algo::AllOf(Geometry, ReadyPart) || !Algo::AllOf(Scenery, ReadyPart) || !ReadyBody(OwnBody, OwnArt))
        return EState::Preparing;
    for (const auto& Entry : Contacts)
        if (!ReadyBody(Entry.Value.Mesh.Get(), Entry.Value.Art) || !Algo::AllOf(Entry.Value.AssemblyPieces, ReadyPart))
            return EState::Preparing;
    return EState::Ready;
}

void AOpenLegendScene::AddSurface(FSurface Surface, UPrimitiveComponent* Shape)
{
    Surface.Mesh = Shape;
    const int32 Index = Surfaces.Add(MoveTemp(Surface));
    SupportIds.Add(Surfaces[Index].Id, Index);
    PickableSupports.Add(Shape, Index);
}

void AOpenLegendScene::IndexSupportSeams(int32 AuthoredCount)
{
    const auto JoinIfReachable = [&](int32 I, int32 J)
    {
        auto& A = Surfaces[I];
        auto& B = Surfaces[J];
        const double MinX = FMath::Max(A.MinX, B.MinX);
        const double MaxX = FMath::Min(A.MaxX, B.MaxX);
        const double MinZ = FMath::Max(A.MinZ, B.MinZ);
        const double MaxZ = FMath::Min(A.MaxZ, B.MaxZ);
        if (MinX > MaxX + 2 * SeamEpsilon || MinZ > MaxZ + 2 * SeamEpsilon) return;

        // The height difference is linear over the overlap. Extrema only
        // occur at corners. Pad the domain for Contains's coordinate allowance.
        double Lowest = TNumericLimits<double>::Max(), Highest = -Lowest;
        for (const double X : {MinX - SeamEpsilon, MaxX + SeamEpsilon})
        for (const double Z : {MinZ - SeamEpsilon, MaxZ + SeamEpsilon})
        {
            const FVector Point(X, 0, Z);
            const double Difference = A.HeightAt(Point) - B.HeightAt(Point);
            Lowest = FMath::Min(Lowest, Difference);
            Highest = FMath::Max(Highest, Difference);
        }
        if (Lowest <= SupportContactTolerance && Highest >= -SupportContactTolerance)
        {
            A.SeamCandidates.Add(J);
            B.SeamCandidates.Add(I);
        }
    };

    // Authored supports can span arbitrary parts of the finite scene.
    for (int32 I = 0; I < AuthoredCount; ++I)
        for (int32 J = I + 1; J < Surfaces.Num(); ++J)
            JoinIfReachable(I, J);

    // Generated supports each cover one tile. In release order the only
    // possible earlier neighbours are the three above and the one to the left.
    TMap<FIntPoint, int32> EarlierTiles;
    EarlierTiles.Reserve(Surfaces.Num() - AuthoredCount);
    const FIntPoint PriorNeighbours[] = {{-1, -1}, {0, -1}, {1, -1}, {-1, 0}};
    for (int32 I = AuthoredCount; I < Surfaces.Num(); ++I)
    {
        const auto& Surface = Surfaces[I];
        const FIntPoint Tile(FMath::RoundToInt(Surface.MinX + 0.5), FMath::RoundToInt(Surface.MinZ + 0.5));
        for (const auto& Offset : PriorNeighbours)
            if (const int32* Earlier = EarlierTiles.Find(Tile + Offset))
                JoinIfReachable(*Earlier, I);
        EarlierTiles.Add(Tile, I);
    }
}

bool AOpenLegendScene::LoadPublicGeometry(const FObject& NewMap, TArray<FSceneryPlacement>& Dressing)
{
    const auto Layout = Object(NewMap, TEXT("spatial"));
    const auto& Authored = Array(Layout, TEXT("surfaces"));
    const auto& Tiles = Array(NewMap, TEXT("tiles"));
    double Width, Depth, Revision;
    // These match the admitted geometry release's finite map dimensions and layout version.
    if (String(Layout, TEXT("disclosure")) != TEXT("public") || NumberOr(Layout, TEXT("version"), 0) != 1
        || !Number(Layout, TEXT("revision"), Revision) || Revision < 0
        || !Number(NewMap, TEXT("width"), Width) || Width < 2 || Width > 256
        || !Number(NewMap, TEXT("height"), Depth) || Depth < 2 || Depth > 256
        || FMath::FloorToDouble(Width) != Width || FMath::FloorToDouble(Depth) != Depth
        || Tiles.Num() != Depth || Authored.IsEmpty() || Authored.Num() > 282) return false;
    MapWidth = static_cast<int32>(Width);
    MapHeight = static_cast<int32>(Depth);
    TilePace.Reserve(MapWidth * MapHeight);

    // Derive these on each committed map revision. Removed structures reveal
    // the same seeded dressing again, without editing the saved placements.
    TArray<FBox2D> Built, TileSolids;
    for (const auto& Entry : Authored)
    {
        const auto RecordValue = Record(Entry);
        FSurface Surface{};
        Surface.Id = String(RecordValue, TEXT("id"));
        Surface.bTerrain = Bool(RecordValue, TEXT("terrain"));
        Surface.PaceFactor = NumberOr(Object(RecordValue, TEXT("footing")), TEXT("factor"), 1.);
        MaxPaceFactor = FMath::Max(MaxPaceFactor, Surface.PaceFactor);
        double Thickness, Base = 0;
        const bool bSolidBase = Number(RecordValue, TEXT("solidBase"), Base);
        if (Surface.Id.IsEmpty() || SupportIds.Contains(Surface.Id)
            || !Number(RecordValue, TEXT("minX"), Surface.MinX)
            || !Number(RecordValue, TEXT("maxX"), Surface.MaxX)
            || !Number(RecordValue, TEXT("minZ"), Surface.MinZ)
            || !Number(RecordValue, TEXT("maxZ"), Surface.MaxZ)
            || !Number(RecordValue, TEXT("y"), Surface.Y)
            || !Number(RecordValue, TEXT("slopeX"), Surface.SlopeX)
            || !Number(RecordValue, TEXT("slopeZ"), Surface.SlopeZ)
            || !Number(RecordValue, TEXT("thickness"), Thickness)
            || Surface.MinX >= Surface.MaxX || Surface.MinZ >= Surface.MaxZ || Thickness <= 0)
            return false;
        Surface.Thickness = Thickness;
        if (bSolidBase) Surface.SolidBase = Base;
        FVector Top[] = {{Surface.MinX, 0, Surface.MinZ}, {Surface.MaxX, 0, Surface.MinZ},
            {Surface.MaxX, 0, Surface.MaxZ}, {Surface.MinX, 0, Surface.MaxZ}};
        if (RecordValue->HasField(TEXT("terrainHalf")))
        {
            const FString Half = String(RecordValue, TEXT("terrainHalf"));
            const bool bMin = Half.Equals(TEXT("min"), ESearchCase::CaseSensitive);
            if (!Surface.bTerrain || (!bMin && !Half.Equals(TEXT("max"), ESearchCase::CaseSensitive)))
                return false;
            const FVector2D Normal(Surface.MaxZ - Surface.MinZ, Surface.MaxX - Surface.MinX);
            Surface.DiagonalNormal = Normal / (bMin ? Normal.Size() : -Normal.Size());
            // Retain the two shared corners and just one of the opposite
            // corners. The plane origin stays at MinX, MinZ for both halves.
            Top[bMin ? 2 : 0] = Top[3];
        }
        const int32 Corners = Surface.HasDiagonal() ? 3 : 4;
        FVector Bottom[4];
        for (int32 I = 0; I < Corners; ++I)
        {
            Top[I].Y = Surface.HeightAt(Top[I]);
            Bottom[I] = Top[I];
            Bottom[I].Y = bSolidBase ? Base : Top[I].Y - Thickness;
            if (Bottom[I].Y > Top[I].Y) return false;
        }
        UPrimitiveComponent* Shape = nullptr;
        auto* Paint = Surface.bTerrain ? nullptr : StructureMaterial(TEXT("surface"), RecordValue);
        if (BoxShape && !Surface.HasDiagonal() && Surface.SlopeX == 0 && Surface.SlopeZ == 0 && Top[0].Y > Bottom[0].Y)
        {
            // Level slabs share the cube's collision resource. A sloped support
            // uses its own convex hull so it keeps the actual walkable plane.
            const FVector Min = Bottom[0], Max = Top[2];
            Shape = Box(ToScene((Min + Max) / 2), ToScene(Max - Min).GetAbs(), true, true, Paint);
        }
        else
        {
            Shape = Prism(MakeArrayView(Top, Corners), MakeArrayView(Bottom, Corners), true, true, Paint);
        }
        if (Surface.bTerrain) ProtectGround(Shape);
        else Built.Emplace(FVector2D(Surface.MinX, Surface.MinZ), FVector2D(Surface.MaxX, Surface.MaxZ));
        SetSoundBarrier(Shape, Surface.Id, RecordValue);
        AddSurface(MoveTemp(Surface), Shape);
    }

    // LA138 counts all physical pieces together, including compound boxes.
    // Match SPATIAL_LIMITS.maxBlockers and the Rust spatial provider.
    constexpr int32 MaxBlockingPieces = 400;
    int32 Pieces = 0;
    auto AddBox = [&](const FString& Id, const FObject& Bounds, bool bMovement, bool bSight,
        UMaterialInterface* Paint, const FObject& Blocker)
    {
        FVector Min, Max;
        if (++Pieces > MaxBlockingPieces || !Point(Object(Bounds, TEXT("min")), Min)
            || !Point(Object(Bounds, TEXT("max")), Max)
            || Min.X >= Max.X || Min.Y >= Max.Y || Min.Z >= Max.Z)
            return false;
        Built.Emplace(FVector2D(Min.X, Min.Z), FVector2D(Max.X, Max.Z));
        auto* Shape = Box(ToScene((Min + Max) / 2), ToScene(Max - Min).GetAbs(), bMovement, bSight, Paint);
        SetSoundBarrier(Shape, Id, Blocker);
        if (Shape && bSight && !Id.IsEmpty()) PickableBlockers.Add(Shape, Id);
        return Shape != nullptr;
    };
    for (const auto& Entry : Array(Layout, TEXT("blockers")))
    {
        const auto Blocker = Record(Entry);
        if (!Blocker) return false;
        const FString Id = String(Blocker, TEXT("id"));
        const bool bMovement = Bool(Blocker, TEXT("movement"));
        const bool bSight = Bool(Blocker, TEXT("sight"));
        auto* Paint = StructureMaterial(TEXT("blocker"), Blocker);
        if (const auto Panel = Object(Blocker, TEXT("panel")))
        {
            FVector Top[4], Bottom[4];
            if (++Pieces > MaxBlockingPieces || !ReadPanel(Panel, Top, Bottom)) return false;
            FBox2D Footprint(ForceInit);
            for (const auto& Corner : Top) Footprint += FVector2D(Corner.X, Corner.Z);
            for (const auto& Corner : Bottom) Footprint += FVector2D(Corner.X, Corner.Z);
            Built.Add(Footprint);
            auto* Shape = Prism(Top, Bottom, bMovement, bSight, Paint);
            SetSoundBarrier(Shape, Id, Blocker);
            if (Shape && bSight && !Id.IsEmpty())
                PickableBlockers.Add(Shape, Id);
        }
        else if (const auto& Boxes = Array(Blocker, TEXT("boxes")); !Boxes.IsEmpty())
        {
            for (const auto& Bounds : Boxes)
                if (!AddBox(Id, Record(Bounds), bMovement, bSight, Paint, Blocker)) return false;
        }
        else if (!AddBox(Id, Object(Blocker, TEXT("bounds")), bMovement, bSight, Paint, Blocker)) return false;
    }

    const auto Definitions = Object(NewMap, TEXT("terrain"));
    if (!Definitions) return false;
    TMap<FString, FColor> Palette;
    TMap<FString, FColor> Treatments;
    TArray<FColor> Pixels, TerrainLayers;
    if (TerrainMaterial)
    {
        Pixels.SetNumUninitialized(MapWidth * MapHeight);
        if (bUseArt) TerrainLayers.SetNumUninitialized(MapWidth * MapHeight);
        for (const auto& Entry : Definitions->Values)
        {
            const auto Definition = Record(Entry.Value);
            const auto Presentation = Object(Definition, TEXT("presentation"));
            const FString Hex = String(Presentation, TEXT("color"));
            const FString Style = String(Presentation, TEXT("style"));
            const FString Id(Entry.Key.ToView());
            FColor Tint = Hex.StartsWith(TEXT("#")) ? FColor::FromHex(Hex) : FColor::Silver;
            // Plain mode reads RGB as colour. Full art stores terrain normals
            // there after placement. Alpha carries scree around bedded rock.
            Tint.A = 0;
            Palette.Add(Id, Tint);
            const bool bLiquid = Style == TEXT("liquid");
            // R soil, G liquid, B traversable liquid. Alpha is crown cover below.
            const uint8 Water = Id == ChannelTerrain ? 255 : 128;
            Treatments.Add(Id, FColor(Style == TEXT("earth") ? 255 : 0, bLiquid ? Water : 0,
                bLiquid && Bool(Definition, TEXT("walkable")) ? 255 : 0, 0));
        }
    }
    struct FFormation
    {
        TArray<FOutcropBlock> Blocks;
        TArray<UStaticMeshComponent*> Proxies;
    };
    TMap<UMaterialInterface*, FFormation> Formations;
    for (int32 Z = 0; Z < MapHeight; ++Z)
    {
        if (!Tiles[Z] || Tiles[Z]->Type != EJson::Array) return false;
        const auto& Row = Tiles[Z]->AsArray();
        if (Row.Num() != MapWidth) return false;
        for (int32 X = 0; X < MapWidth; ++X)
        {
            if (!Row[X] || Row[X]->Type != EJson::String) return false;
            const FString& TerrainId = Row[X]->AsString();
            const auto Terrain = Object(Definitions, *TerrainId);
            bool bWalkable;
            if (!Terrain || !Terrain->TryGetBoolField(TEXT("walkable"), bWalkable)) return false;
            const double Factor = bWalkable ? NumberOr(Object(Terrain, TEXT("footing")), TEXT("factor"), 1.) : 0.;
            TilePace.Add(Factor);
            MaxPaceFactor = FMath::Max(MaxPaceFactor, Factor);
            if (!Pixels.IsEmpty()) Pixels[X * MapHeight + Z] = Palette.FindChecked(TerrainId);
            if (!TerrainLayers.IsEmpty()) TerrainLayers[X * MapHeight + Z] = Treatments.FindChecked(TerrainId);
            const auto Solid = Object(Terrain, TEXT("solid"));
            if (!Solid) continue;
            TileSolids.Emplace(FVector2D(X - .5, Z - .5), FVector2D(X + .5, Z + .5));

            double Height;
            if (++Pieces > MaxBlockingPieces || !Number(Solid, TEXT("height"), Height) || Height <= 0)
                return false;
            double Low = TNumericLimits<double>::Max(), High = -Low;
            const auto AuthoredSurfaces = MakeArrayView(Surfaces).Left(Authored.Num());
            for (const double DX : {-0.5, 0.5})
            for (const double DZ : {-0.5, 0.5})
            {
                const FVector Foot(FMath::Clamp(X + DX, 0.0, double(MapWidth - 1)), 0,
                    FMath::Clamp(Z + DZ, 0.0, double(MapHeight - 1)));
                const FSurface* Surface = AuthoredSurfaces.FindByPredicate(
                    [&](const FSurface& S) { return S.bTerrain && S.Contains(Foot); });
                const double Y = Surface ? Surface->HeightAt(Foot) : 0;
                Low = FMath::Min(Low, Y);
                High = FMath::Max(High, Y);
            }
            High += Height;
            const bool bMovement = Bool(Solid, TEXT("movement"));
            const bool bSight = Bool(Solid, TEXT("sight"));
            auto* Shape = Box(ToScene(FVector(X, (Low + High) / 2, Z)),
                FVector(100, 100, (High - Low) * 100), bMovement, bSight,
                StructureMaterial(TEXT("terrainSolid"), Solid));
            if (!Shape) return false;
            if (SurfaceFinish(Solid) == EFinish::Bedded && TerrainMaterial)
            {
                auto& Formation = Formations.FindOrAdd(Shape->GetMaterial(0));
                Formation.Blocks.Add({X, Z, Low, High});
                Formation.Proxies.Add(Shape);
            }
            FString Id = FString::Printf(TEXT("terrain-solid:%d:%d"), X, Z);
            ProtectGround(Shape);
            SetSoundBarrier(Shape, Id, Solid);
            // Rust exposes the whole tile solid as cover. Its walkable top is a separate pick.
            if (bSight) PickableBlockers.Add(Shape, Id);
            if (bMovement)
            {
                if (SupportIds.Contains(Id)) return false;
                FSurface TileTop{MoveTemp(Id), X - 0.5, X + 0.5, Z - 0.5, Z + 0.5, High, 0, 0, false, 1., {}};
                TileTop.SolidBase = Low;
                AddSurface(MoveTemp(TileTop), Shape);
            }
        }
    }
    for (const auto& Pair : Formations)
    {
        // Use one continuous apron across adjoining rock, including the
        // lower river mesh. The scree blends into neighbouring ground.
        if (bUseArt)
        {
            for (const auto& Block : Pair.Value.Blocks)
            {
                const double FanRadius = FMath::Clamp(1.65 + .63 * (Block.High - Block.Low), 2., 4.);
                for (int32 X = FMath::Max(0, Block.X - 4); X <= FMath::Min(MapWidth - 1, Block.X + 4); ++X)
                for (int32 Z = FMath::Max(0, Block.Z - 4); Z <= FMath::Min(MapHeight - 1, Block.Z + 4); ++Z)
                {
                    const double Distance = FVector2D(X - Block.X, Z - Block.Z).Size();
                    auto& Scree = Pixels[X * MapHeight + Z].A;
                    Scree = FMath::Max(Scree, uint8(255. * (1. - FMath::SmoothStep(.34, FanRadius, Distance))));
                }
            }
        }
        const auto Stones = CreateOutcrops(*this, Pair.Value.Blocks, Pair.Key, !StoneForms.IsEmpty());
        if (Stones.IsEmpty()) continue;
        for (auto* Stone : Stones)
        {
            Geometry.Add(Stone);
            ProtectGround(Stone);
        }
        // Keep the full boxes for picking, camera, cover and movement.
        for (auto* Proxy : Pair.Value.Proxies) Proxy->SetVisibility(false);
    }
    if (bUseArt)
    {
        // Paint on map changes only, never from hidden actors or per-frame shadows.
        for (const auto& Value : Array(Layout, TEXT("scenery")))
        {
            const auto Row = Record(Value);
            FVector Foot;
            double WidthMetres, HeightMetres, Seed;
            if (!Point(Object(Row, TEXT("position")), Foot) || !Number(Row, TEXT("width"), WidthMetres)
                || !Number(Row, TEXT("height"), HeightMetres) || !Number(Row, TEXT("seed"), Seed)) continue;
            const FVector2D At(Foot.X, Foot.Z);
            const double ReachSquared = .5 * WidthMetres * WidthMetres;
            if (Built.ContainsByPredicate([&](const FBox2D& Footprint)
                { return Footprint.ComputeSquaredDistanceToPoint(At) <= ReachSquared; })) continue;
            auto& Placement = Dressing.AddDefaulted_GetRef();
            Placement = {String(Row, TEXT("appearance")), Foot, WidthMetres, HeightMetres, Seed,
                Bool(Row, TEXT("castShadows")), String(Row, TEXT("id"))};
            if (TerrainLayers.IsEmpty() || !CanopyKeys.Contains(Placement.Key)) continue;
            // Litter spreads beyond a crown. Overlapping edges can close
            // the canopy even where neither tree dominates the ground.
            const double Radius = .69 * WidthMetres;
            if (Radius <= 0.) continue;
            for (int32 X = FMath::Max(0, FMath::CeilToInt(Foot.X - Radius)); X < MapWidth && X <= Foot.X + Radius; ++X)
            for (int32 Z = FMath::Max(0, FMath::CeilToInt(Foot.Z - Radius)); Z < MapHeight && Z <= Foot.Z + Radius; ++Z)
            {
                const double Distance = FMath::Square(X - Foot.X) + FMath::Square(Z - Foot.Z);
                auto& Cover = TerrainLayers[X * MapHeight + Z].A;
                const double OpenSky = FMath::SmoothStep(.025, 1., Distance / FMath::Square(Radius));
                Cover = uint8(255 - FMath::RoundToInt((255 - Cover) * OpenSky));
            }
        }
    }
    if (bLandscapeHorizon && !TerrainLayers.IsEmpty())
    {
        // Let the wider river mouth on each public edge cut a distant saddle.
        const auto ValleyAt = [&](int32 Z)
        {
            double Center = -1.;
            int32 Longest = 0, Run = 0;
            for (int32 X = 0; X < MapWidth; ++X)
            {
                Run = TerrainLayers[X * MapHeight + Z].G == 255 ? Run + 1 : 0;
                if (Run <= Longest) continue;
                Longest = Run;
                Center = X - .5 * (Run - 1);
            }
            return Center;
        };
        ValleyCenters = FVector2D(ValleyAt(0), ValleyAt(MapHeight - 1));
    }
    // Only tile solids exclude extra ground cover. Walkable terrain itself
    // can have a solid base extending below the ground. Preserve the earlier
    // placement pass, including all its authored camera and picking wood.
    Built.Append(TileSolids);
    FordCentre.Reset();
    if (!TerrainLayers.IsEmpty())
    {
        // Filter grades once per map revision. The footprint straddles joins,
        // including corners, without moving any vertices or collision planes.
        const auto Accumulate = [&](TArray<FVector3f>& Grades, const FSurface& S, double Radius)
        {
            if (Grades.IsEmpty()) Grades.SetNumZeroed(Pixels.Num());
            const FVector3f Grade(float(-S.SlopeZ), float(S.SlopeX), 1.f);
            const int32 X0 = FMath::Max(0, FMath::FloorToInt(S.MinX - Radius) + 1);
            const int32 Z0 = FMath::Max(0, FMath::FloorToInt(S.MinZ - Radius) + 1);
            const int32 X1 = FMath::Min(MapWidth, FMath::CeilToInt(S.MaxX + Radius));
            const int32 Z1 = FMath::Min(MapHeight, FMath::CeilToInt(S.MaxZ + Radius));
            for (int32 X = X0; X < X1; ++X)
            for (int32 Z = Z0; Z < Z1; ++Z)
                Grades[X * MapHeight + Z] += Grade * float(S.GradeArea(X, Z, Radius));
        };
        // A single steep triangle otherwise paints a band of exposed stone
        // across both the track and the grass. Span the neighbouring slopes
        // too, using three times the shortest survey interval (4 m).
        constexpr float SurveyRadius = 6.f;
        TArray<FVector3f> LocalGrades, SurveyGrades;
        LocalGrades.SetNumZeroed(Pixels.Num());
        for (const FSurface& S : Surfaces)
        {
            if (!S.bTerrain) continue;
            Accumulate(LocalGrades, S, 2.);
            if (S.HasDiagonal()) Accumulate(SurveyGrades, S, SurveyRadius);
        }
        for (int32 I = 0; I < Pixels.Num(); ++I)
        {
            FVector3f Grade = LocalGrades[I];
            if (!SurveyGrades.IsEmpty())
            {
                // Z sums the covered area. Keep the original filter at the
                // survey boundary, where only half the wider square is inside.
                const FVector3f& Survey = SurveyGrades[I];
                const float Coverage = Survey.Z / FMath::Square(2.f * SurveyRadius);
                if (Coverage > .5f)
                    Grade = FMath::Lerp(Grade, Survey * (Grade.Z / Survey.Z), FMath::SmoothStep(.5f, 1.f, Coverage));
            }
            const FVector3f N = Grade.GetSafeNormal();
            const uint8 Scree = Pixels[I].A;
            Pixels[I] = FLinearColor(.5f + .5f * N.X, .5f + .5f * N.Y, N.Z).ToFColorSRGB();
            Pixels[I].A = Scree;
        }
    }
    if (!Pixels.IsEmpty()) ApplyTerrainColors(Pixels, TerrainLayers, Dressing, Built);
    IndexSupportSeams(Authored.Num());
    return true;
}

AOpenLegendScene::EFinish AOpenLegendScene::SurfaceFinish(const FObject& Definition) const
{
    return bUseArt ? SurfaceFinishes.FindRef(String(Definition, TEXT("material"))) : EFinish::Plain;
}

UMaterialInterface* AOpenLegendScene::StructureMaterial(const TCHAR* StructureRole, const FObject& Definition)
{
    if (!TerrainMaterial) return nullptr;
    const auto* Authored = bUseArt
        ? StructureColors.Find(FString(StructureRole) + TEXT(":") + String(Definition, TEXT("material"))) : nullptr;
    return SolidMaterial(Authored ? *Authored : FColor(128, 128, 128), SurfaceFinish(Definition));
}

UMaterialInterface* AOpenLegendScene::SolidMaterial(FColor Color, EFinish Finish)
{
    auto& Paint = SolidPaints.FindOrAdd((uint64(Finish) << 32) | Color.ToPackedARGB());
    if (!Paint)
    {
        auto* Instance = UMaterialInstanceDynamic::Create(TerrainMaterial, this);
        Instance->SetVectorParameterValue(TEXT("SurfaceTint"), FLinearColor(Color));
        Instance->SetScalarParameterValue(TEXT("Finish"), float(Finish));
        Paint = Instance;
    }
    return Paint;
}

void AOpenLegendScene::ApplyTerrainColors(const TArray<FColor>& Pixels, const TArray<FColor>& TerrainLayers,
    TArray<FSceneryPlacement>& Dressing, TConstArrayView<FBox2D> Built)
{
    // Each map is uploaded once. Materials retain their transient textures.
    const auto Upload = [this](const TArray<FColor>& Samples, int32 Columns, TextureFilter Filter)
    {
        auto* Texture = UTexture2D::CreateTransient(Columns, MapWidth, PF_B8G8R8A8);
        if (!Texture) return Texture;
        Texture->AddressX = TA_Clamp;
        Texture->AddressY = TA_Clamp;
        Texture->Filter = Filter;
        Texture->SRGB = true;
        auto& Mip = Texture->GetPlatformData()->Mips[0];
        FMemory::Memcpy(Mip.BulkData.Lock(LOCK_READ_WRITE), Samples.GetData(), Samples.Num() * sizeof(FColor));
        Mip.BulkData.Unlock();
        Texture->UpdateResource();
        return Texture;
    };
    auto* Texture = Upload(Pixels, MapHeight, bUseArt ? TF_Bilinear : TF_Nearest);
    if (!Texture) return;
    auto* Ground = UMaterialInstanceDynamic::Create(TerrainMaterial, this);
    Ground->SetTextureParameterValue(TEXT("TileColors"), Texture);
    if (!TerrainLayers.IsEmpty())
    {
        auto* Coverage = Upload(TerrainLayers, MapHeight, TF_Bilinear);
        if (!Coverage) return;
        Ground->SetTextureParameterValue(TEXT("SurfaceLayers"), Coverage);
    }
    Ground->SetScalarParameterValue(TEXT("MapWidth"), MapWidth);
    Ground->SetScalarParameterValue(TEXT("MapHeight"), MapHeight);
    Ground->SetScalarParameterValue(TEXT("PaintGround"), bUseArt ? 1 : 0);
    for (const auto& Surface : Surfaces)
        if (Surface.bTerrain && Surface.Mesh.IsValid()) Surface.Mesh->SetMaterial(0, Ground);
    if (RiverMaterial && !TerrainLayers.IsEmpty()) BuildRiver(Ground, TerrainLayers, Dressing, Built);
}

void AOpenLegendScene::Apply(const FObject& View)
{
    const FString NewWorld = String(View, TEXT("worldId"));
    const FString NewTimeline = String(View, TEXT("saveTimeline"));
    const FString NewScope = String(Object(View, TEXT("access")), TEXT("scope"));
    if (!View || NewWorld.IsEmpty() || NewTimeline.IsEmpty() || NewScope.IsEmpty())
    {
        Clear();
        return;
    }
    if (!World.Equals(NewWorld, ESearchCase::CaseSensitive)
        || !Timeline.Equals(NewTimeline, ESearchCase::CaseSensitive))
    {
        Clear();
        World = NewWorld;
        Timeline = NewTimeline;
    }
    if (!Scope.Equals(NewScope, ESearchCase::CaseSensitive))
    {
        ClearActors();
        Scope = NewScope;
        DaylightPreviewHour.Reset();
    }
    if (DaylightPreviewHour && !CanPreviewDaylight(View)) DaylightPreviewHour.Reset();
    FString NewHistoryEpoch = String(View, TEXT("historyEpoch"));
    const bool bHistoryChanged = !SameWireText(HistoryEpoch, NewHistoryEpoch);
    HistoryEpoch = MoveTemp(NewHistoryEpoch);
    const auto Clock = Object(View, TEXT("clock"));
    const bool bPaused = Bool(Clock, TEXT("paused"));
    const bool bPicturePaused = bPaused || Bool(Clock, TEXT("preparingNavigation"));
    const bool bPicturePauseChanged = bPictureAnimationPaused != bPicturePaused;
    const uint64 PreviousGeometry = GeometryRevision;
    const double Seconds = NumberOr(Clock, TEXT("seconds"), 0);
    const double BaseRate = NumberOr(Clock, TEXT("baseRatio"), 0);
    const double Scale = BaseRate * NumberOr(Clock, TEXT("speed"), 0);
    const double Rate = BaseRate > 0 && FMath::IsFinite(Scale) && Scale > 0 ? Scale : 0;
    const bool bClockChanged = ContactClockRate > 0 && ContactClockRate != Rate;
    ContactClockRate = Rate;
    // Fast-forwarding hurries work a little. Beyond half as fast again the arms would only blur.
    WorkPace = BaseRate > 0 ? FMath::Min(1.5, Rate / BaseRate) : 0;
#if UE_BUILD_DEVELOPMENT
    static const bool bExactMotionControl = FParse::Param(FCommandLine::Get(), TEXT("OpenLegendMeasuredContacts"));
#else
    constexpr bool bExactMotionControl = false;
#endif
    if (bPicturePauseChanged)
    {
        bPictureAnimationPaused = bPicturePaused;
        UpdatePictureAnimation(OwnArt);
        for (auto& Entry : Contacts)
        {
            auto& Contact = Entry.Value;
            UpdatePictureAnimation(Contact.Art);
        }
    }
    const bool bStill = IsGlassMotionReduced() || bPaused;
    if (bPicturePauseChanged || bSceneryStill != bStill)
        SetActorTickEnabled(!MovingContacts.IsEmpty() || !FallingTrees.IsEmpty() || WorkNeedsTick()
            || (!FireLights.IsEmpty() && !bStill && !bPicturePaused));
    if (bSceneryStill != bStill)
    {
        bSceneryStill = bStill;
        if (auto* SkyPaint = Cast<UMaterialInstanceDynamic>(Clouds->GetMaterial()))
            SetCloudWind(*SkyPaint, bStill);
        RippleOffset += (bStill ? 1.f : -1.f) * GetWorld()->GetTimeSeconds();
        if (RiverPaint.IsValid())
        {
            RiverPaint->SetScalarParameterValue(TEXT("RippleMotion"), bStill ? 0.f : 1.f);
            RiverPaint->SetScalarParameterValue(TEXT("RippleOffset"), RippleOffset);
        }
        for (const auto& Shape : Scenery)
            if (auto* Mesh = Cast<UStaticMeshComponent>(Shape.Get())) Mesh->SetEvaluateWorldPositionOffset(!bSceneryStill);
    }
    bool bReleaseChanged = false;
    const auto Release = Object(View, TEXT("presentationRelease"));
    if (ArtRelease != Release)
    {
        ArtRelease = Release;
        const bool bAllowed = IsInstalledArtRelease(Release);
        if (bAllowed != bUseArt)
        {
            bUseArt = bAllowed;
            bReleaseChanged = true;
            // Force re-evaluation even if the permission update reused the body rows.
            EntityRows.Reset();
            for (auto& Entry : Contacts) Entry.Value.Projection.Reset();
        }
    }
    UpdateDaylight(Clock);
    const auto NewMap = Object(View, TEXT("map"));
    if (bReleaseChanged || NewMap != Map)
    {
        if (!bReleaseChanged && bHasGeometry && SamePublicMap(NewMap, Map)) Map = NewMap;
        else
        {
            BuildPublicScene(NewMap);
        }
    }
    UpdateWorkables(View, Seconds);
    const auto Player = Object(View, TEXT("player"));
    CaptureSight(View, Player);
    CaptureHearing(View, Player);
    const auto PlayerSize = Object(Player, TEXT("bodySize"));
    double Width, Height;
    if (String(Player, TEXT("bodyState")) == TEXT("removed") || !Number(PlayerSize, TEXT("width"), Width)
        || !Number(PlayerSize, TEXT("height"), Height) || Width <= 0 || Height <= 0)
    {
        ClearArt(OwnArt);
        if (OwnBody) OwnBody->DestroyComponent();
        OwnBody = nullptr;
        OwnHeight = OwnWidth = 0;
        OwnHealth.Reset();
        OwnHealthAttributes.Reset();
        OwnHealthLife = -1;
    }
    else
    {
        if (!OwnBody)
        {
            OwnBody = Body();
            if (OwnBody) OwnBody->SetCollisionResponseToAllChannels(ECR_Ignore);
        }
        if (OwnBody && (Width != OwnWidth || Height != OwnHeight))
        {
            SetSize(*OwnBody, Width, Height);
            OwnWidth = Width;
            OwnHeight = Height;
        }
        if (OwnBody)
        {
            UpdateArt(OwnArt, *OwnBody, Player, Height);
            UpdateOwnCombatAnimation(Player);
            RefreshWornMount(OwnArt, Player);
        }
        const auto Attributes = Player->TryGetField(TEXT("attributes"));
        const double Life = NumberOr(Player, TEXT("life"), -1);
        if (Life != OwnHealthLife) OwnHealth.Reset();
        if (Attributes != OwnHealthAttributes || Life != OwnHealthLife)
        {
            OwnHealth = BodyHealth(Player, OwnHealth ? &*OwnHealth : nullptr);
            OwnHealthAttributes = Attributes;
            OwnHealthLife = Life;
        }
    }

    const bool bDisclosureChanged = bHistoryChanged || GeometryRevision != PreviousGeometry || bReleaseChanged;
    const bool bWitnessesInvalidated = bClockChanged || bDisclosureChanged;
    if (bWitnessesInvalidated || (bPicturePaused && bPicturePauseChanged))
    {
        for (auto& Entry : Contacts)
        {
            auto& Contact = Entry.Value;
            Contact.WitnessedPath.Reset();
            Contact.SnapshotStep.Reset();
            Contact.PreviousCombatPose.Reset();
            if (bDisclosureChanged)
            {
                Contact.FootMeasuredAt.Reset();
                Contact.CombatPose.Reset();
                FittedContacts.Remove(Entry.Key);
            }
            if (MovingContacts.Contains(Entry.Key) || Contact.Art.bMoving)
            {
                Contact.bArtOnlyTurn = false;
                Contact.ShownFoot = Contact.Foot;
                Contact.ShownYaw = ToSceneYaw(Contact.Heading);
                if (auto* Mesh = Contact.Mesh.Get())
                    PlaceBody(*Mesh,Contact.Art,Contact.Foot,Contact.Height,Contact.ShownYaw);
                AnimateBody(Contact.Art,false);
            }
            ApplyCombatAnimation(Contact);
        }
        MovingContacts.Reset();
        SetActorTickEnabled(NeedsTick());
    }
    const auto Rows = View->TryGetField(TEXT("entities"));
    FVector Viewer = FVector::ZeroVector;
    const bool bHasViewer = Point(Object(Player, TEXT("position")), Viewer);
    const bool bViewerMoved = bHasViewer != RevealOrigin.IsSet() || (bHasViewer && !Viewer.Equals(*RevealOrigin,.01));
    if (bViewerMoved) RevealOrigin = bHasViewer ? TOptional<FVector>(Viewer) : TOptional<FVector>();
    RefreshReveal(OwnArt,OwnBody,nullptr);
    if (bViewerMoved && bRevealActive && !bHeldReveal && Reveal.Mode==TEXT("nearby"))
        for (auto& Entry : Contacts) RefreshReveal(Entry.Value.Art,Entry.Value.Mesh.Get(),&Entry.Value.Foot,Entry.Key==HoveredContact);
    // A changed disclosure can revoke a retained pose while the same row
    // object is still present. Reload the ordinary pose before caching again.
    if (Rows == EntityRows && !bDisclosureChanged)
    {
        if (VisibleFires.Num() > 8 && bHasViewer && !Viewer.Equals(LastLightViewer, 0.2))
            RefreshFireLights(Viewer);
        return;
    }
    bool bFiresChanged = false;
    bool bChoicesChanged = false;
    EntityRows = Rows;
    const auto& Entities = Array(View, TEXT("entities"));
    TSet<FString> Visible;
    Visible.Reserve(Entities.Num());
    for (const auto& Value : Entities)
    {
        const auto Source = Record(Value);
        const FString Id = String(Source, TEXT("id"));
        if (Id.IsEmpty()) continue;

        // The patch adapter preserves unchanged row objects. Only re-decode
        // changed authorized contacts, even when another body changed this array.
        auto* Existing = Contacts.Find(Id);
        if (Existing && Existing->Projection == Source && !bDisclosureChanged)
        {
            Visible.Add(Id);
            continue;
        }
        const auto Observation = Object(Source, TEXT("observation"));
        if (String(Observation, TEXT("kind")) != TEXT("current")
            || String(Observation, TEXT("modality")) != TEXT("sight")
            || String(Source, TEXT("bodyState")) == TEXT("removed")) continue;
        const auto Size = Object(Source, TEXT("bodySize"));
        FVector Foot;
        double Heading;
        if (!Point(Object(Source, TEXT("position")), Foot)
            || !Number(Size, TEXT("width"), Width) || !Number(Size, TEXT("height"), Height)
            || !Number(Source, TEXT("heading"), Heading) || Width <= 0 || Height <= 0) continue;
        Visible.Add(Id);
        auto& Contact = Existing ? *Existing : Contacts.Add(Id);
        if (!bChoicesChanged)
        {
            const auto& Previous = Contact.Projection;
            bChoicesChanged = !Previous || (
                (Previous->TryGetField(TEXT("name")) != Source->TryGetField(TEXT("name"))
                    || Previous->TryGetField(TEXT("description")) != Source->TryGetField(TEXT("description")))
                && !SameWireText(ContactChoiceLabel(Previous), ContactChoiceLabel(Source)));
        }
        const bool bNew = !Contact.Mesh.IsValid();
        const FString Kind = String(Source, TEXT("kind"));
        const bool bLiving = (Kind == TEXT("actor") || Kind == TEXT("animal"))
            && String(Source, TEXT("bodyState")).IsEmpty();
        const bool bSameBody = !bNew && Contact.Projection
            && SameWireText(String(Contact.Projection, TEXT("bodyReference")), String(Source, TEXT("bodyReference")));
        TOptional<double> MeasuredAt;
        double PoseTime;
        if (bLiving && Number(Source, TEXT("positionMeasuredAt"), PoseTime)) MeasuredAt = PoseTime;
        Contact.bUsesProvedMotion = Kind == TEXT("animal") || MeasuredAt.IsSet()
            || (bSameBody && Contact.bUsesProvedMotion);
        const bool bOlderPose = bSameBody && !bDisclosureChanged && MeasuredAt && Contact.FootMeasuredAt
            && *MeasuredAt < *Contact.FootMeasuredAt;
        FString SupportSurfaceId = bOlderPose ? Contact.SupportSurfaceId : String(Source, TEXT("supportSurfaceId"));
        if (bOlderPose)
        {
            // An optional proof may have supplied a newer authorized endpoint.
            // Its absence does not make an earlier position a newer sample.
            Foot = Contact.Foot;
            Heading = Contact.Heading;
            MeasuredAt = Contact.FootMeasuredAt;
        }
        if (bNew)
        {
            Contact.Mesh = Body();
            if (Contact.Mesh.IsValid()) PickableContacts.Add(Contact.Mesh.Get(), Id);
        }
        const auto Assembly = Object(Source, TEXT("assembly"));
        const auto PreviousAssembly = Object(Contact.Projection, TEXT("assembly"));
        double AssemblyRevision, PreviousAssemblyRevision;
        const bool bSameAssembly = bSameBody && Number(Assembly, TEXT("revision"), AssemblyRevision)
            && Number(PreviousAssembly, TEXT("revision"), PreviousAssemblyRevision)
            && AssemblyRevision == PreviousAssemblyRevision;
        if (Assembly != PreviousAssembly && !bSameAssembly) UpdateAssembly(Contact, Id, Assembly);
        if (auto* Mesh = Contact.Mesh.Get(); Mesh && Assembly && (bNew || !PreviousAssembly))
        {
            ClearArt(Contact.Art);
            Mesh->SetVisibility(false);
            Mesh->SetCastShadow(false);
            Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        }
        if (auto* Mesh = Contact.Mesh.Get(); Mesh && !Assembly)
        {
            if (PreviousAssembly)
            {
                Mesh->SetVisibility(true);
                Mesh->SetCastShadow(true);
                Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
            }
            const bool bSizeChanged = bNew || Width != Contact.Width || Height != Contact.Height;
            // A lying trunk stretches this shape along itself, so it starts over each time. Art drawn
            // as a picture reads the size to place itself, so the size comes first.
            if (bSizeChanged || Contact.Art.LaidMetres > 0) SetSize(*Mesh, Width, Height);
            const bool bArtChanged = UpdateArt(Contact.Art, *Mesh, Source, Height);
            RefreshWornMount(Contact.Art, Source);
            const bool bPoseChanged = bArtChanged || bSizeChanged
                || !Foot.Equals(Contact.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER) || Heading != Contact.Heading;
            const bool bObservedMoving = bLiving && !bPicturePaused
                && (bOlderPose ? Contact.bObservedMoving : Bool(Source, TEXT("observedMoving")));
            const bool bContinuous = bLiving && bSameBody && !bSizeChanged && !bArtChanged
                && !bPicturePaused && !bWitnessesInvalidated;
            const bool bSameSupport = SameWireText(Contact.SupportSurfaceId, SupportSurfaceId);
            if (Kind == TEXT("actor") && !Contact.bUsesProvedMotion)
            {
                if (bPoseChanged || !bSameBody)
                    PlaceSnapshotContact(Contact, Id, Foot, Heading, Height, Seconds, Rate, bContinuous && bSameSupport);
                Contact.SampleTime = Seconds;
            }
            else
            {
                const bool bCanUseWitness = bContinuous && !bExactMotionControl;
                const auto Witness = bCanUseWitness && !bOlderPose ? Source->TryGetField(TEXT("witnessedMotion")) : nullptr;
                const auto& Path = Contact.WitnessedPath;
                // An ordinary update can be older than the admitted path,
                // or it can independently confirm the same exact endpoint.
                const bool bKeepsPath = bCanUseWitness && !Witness && Path && Path->HasTravel()
                    && Foot == Path->Points.Last().Foot && bSameSupport
                    && (bOlderPose || (MeasuredAt && *MeasuredAt <= Seconds && *MeasuredAt >= Path->Points.Last().At));
                if (bPoseChanged || !bSameBody || Contact.SnapshotStep || Contact.WitnessedPath || Witness
                    || Contact.bObservedMoving != bObservedMoving)
                    PlaceMeasuredContact(Contact, Id, Foot, Heading, Height, Seconds, Rate, BaseRate,
                        bContinuous, bObservedMoving, bKeepsPath, Witness);
            }
        }
        UpdateWalkBlocker(Contact, Source, Foot, Heading, Width, Height);
        if (Bool(Object(Source, TEXT("heat")), TEXT("lit")))
        {
            const auto* Previous = VisibleFires.Find(Id);
            if (!Previous || *Previous != Foot) { VisibleFires.Add(Id, Foot); bFiresChanged = true; }
        }
        else if (!WorkFires.Contains(Id) && VisibleFires.Remove(Id)) bFiresChanged = true;
        Contact.Foot = Foot;
        Contact.FootMeasuredAt = MeasuredAt;
        Contact.SupportSurfaceId = MoveTemp(SupportSurfaceId);
        Contact.Heading = Heading;
        Contact.Width = Width;
        Contact.Height = Height;
        LayAlongGround(Contact, Foot);
        UpdateCombatPose(Id, Contact, Source);
        ApplyCombatAnimation(Contact);
        if (Contact.Art.Strike.IsValid()) UpdateStrike(Contact.Art, Source);
        if (const auto& Pose = Contact.CombatPose; Pose && !bPicturePaused && Rate > 0
            && !Contact.WitnessedPath && !Contact.bObservedMoving && Pose->At < Pose->Until)
        {
            MovingContacts.Add(Id);
            SetActorTickEnabled(true);
        }
        if (!Contact.Projection || Contact.Projection->TryGetField(TEXT("attributes")) != Source->TryGetField(TEXT("attributes")))
        {
            if (const auto Health = BodyHealth(Source, ContactHealth.Find(Id))) ContactHealth.Add(Id, *Health);
            else ContactHealth.Remove(Id);
        }
        Contact.Projection = Source;
        RefreshReveal(Contact.Art,Contact.Mesh.Get(),&Contact.Foot,Id==HoveredContact);
    }
    for (auto It = Contacts.CreateIterator(); It; ++It)
    {
        if (Visible.Contains(It.Key())) continue;
        MovingContacts.Remove(It.Key());
        FittedContacts.Remove(It.Key());
        ContactHealth.Remove(It.Key());
        if (VisibleFires.Remove(It.Key())) bFiresChanged = true;
        ClearArt(It.Value().Art);
        ClearAssembly(It.Value());
        if (auto* Mesh = It.Value().Mesh.Get())
        {
            PickableContacts.Remove(Mesh);
            Mesh->DestroyComponent();
        }
        if (It.Value().WalkBlocker.IsValid()) It.Value().WalkBlocker->DestroyComponent();
        It.RemoveCurrent();
        bChoicesChanged = true;
    }
    UpdateWalls();
    if (bChoicesChanged) ++ChoicesRevision;
    if (bFiresChanged || (VisibleFires.Num() > 8 && !Viewer.Equals(LastLightViewer, 0.2))) RefreshFireLights(Viewer);
}

void AOpenLegendScene::UpdateWalkBlocker(FContact& Contact, const FObject& Row, const FVector& Foot,
    double Heading, double Width, double Height)
{
    const FString Kind = String(Row, TEXT("kind"));
    auto* Shape = Contact.WalkBlocker.Get();
    const FString State = String(Row, TEXT("bodyState"));
    if ((Kind != TEXT("actor") && Kind != TEXT("animal"))
        || (!State.IsEmpty() && State != TEXT("incapacitated")))
    {
        if (Shape) Shape->DestroyComponent();
        Contact.WalkBlocker.Reset();
        return;
    }
    // Use the last received physical pose, including an observable horizontal
    // stance, for the same occupied box that Rust sweeps against. Animation and
    // movement between received positions never move this collision component.
    FVector Extents(Width * 50, Width * 50, Height * 50);
    const auto& Effects = Array(Row, TEXT("statusEffects"));
    if (Effects.ContainsByPredicate([](const auto& Effect)
        { return String(Record(Effect), TEXT("pose")) == TEXT("horizontal"); }))
    {
        const double Sine = FMath::Abs(FMath::Sin(Heading)), Cosine = FMath::Abs(FMath::Cos(Heading));
        Extents = FVector(Sine * Width + Cosine * Height, Cosine * Width + Sine * Height, Width) * 50;
    }
    const FVector Center = ToScene(Foot) + FVector(0, 0, Extents.Z);
    if (!Shape)
    {
        Shape = NewObject<UBoxComponent>(this);
        Shape->SetupAttachment(GetRootComponent());
        Shape->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Shape->SetCollisionObjectType(ECC_Pawn);
        Shape->SetCollisionResponseToAllChannels(ECR_Ignore);
        Shape->SetCollisionResponseToChannel(Movement, ECR_Block);
        Shape->SetGenerateOverlapEvents(false);
        Shape->InitBoxExtent(Extents);
        Shape->SetWorldLocation(Center);
        Shape->RegisterComponent();
        Contact.WalkBlocker = Shape;
        return;
    }
    if (Shape->GetUnscaledBoxExtent() != Extents) Shape->SetBoxExtent(Extents, false);
    if (Shape->GetComponentLocation() != Center) Shape->SetWorldLocation(Center);
}

void AOpenLegendScene::DisplaySelf(const FVector& Foot, double Yaw)
{
    if (!OwnBody) return;
    const FVector SceneFoot = ToScene(Foot);
    OwnSceneLocation = SceneFoot;
    OwnSceneYaw = Yaw;
    const FVector Location = SceneFoot + FVector(0, 0, OwnHeight * 50);
    const FRotator Rotation(0, Yaw, 0);
    const bool bMoved = !OwnBody->GetComponentLocation().Equals(Location, UE_DOUBLE_KINDA_SMALL_NUMBER);
    const double Now = FPlatformTime::Seconds();
    EMotionGait SelfGait = EMotionGait::Idle;
    if (bMoved)
    {
        const double Dt = bHasLastOwnFoot ? FMath::Max(Now - LastOwnMoveTime, 1e-3) : 0.05;
        const double SpeedMps = bHasLastOwnFoot ? FVector::Dist(LastOwnFoot, Foot) / Dt : 2.0;
        SelfGait = SpeedMps >= 3.2 ? EMotionGait::Run : EMotionGait::Walk;
    }
    LastOwnFoot = Foot;
    LastOwnMoveTime = Now;
    bHasLastOwnFoot = true;
    if (bMoved || !OwnBody->GetComponentRotation().Equals(Rotation))
        PlaceBody(*OwnBody, OwnArt, Foot, OwnHeight, Yaw);
    else if (!OwnArt.Parts.IsEmpty())
        PlaceBodyArt(OwnArt, SceneFoot, Yaw);
    if (bMoved && !bSceneryStill && RiverPaint.IsValid())
    {
        const int32 X = TerrainCell(Foot.X), Z = TerrainCell(Foot.Z);
        if (X >= 0 && X < MapWidth && Z >= 0 && Z < MapHeight && WadingCells[X * MapHeight + Z])
        {
            // Leave a circular wave at each stride, including after the foot
            // has moved on. Dry ground beside water must never trigger a wake.
            if (!LastWaterStep || FVector::DistSquared(*LastWaterStep, Foot) > .36 * .36)
            {
                LastWaterStep = Foot;
                const FVector At = SceneFoot * .01;
                RiverPaint->SetVectorParameterValue(TEXT("StepAt"),
                    FLinearColor(At.X, At.Y, At.Z, GetWorld()->GetTimeSeconds() + RippleOffset));
            }
        }
        else LastWaterStep.Reset();
    }
    if (OwnArt.Mutable) AnimateBodyGait(OwnArt, SelfGait);
    else AnimateBody(OwnArt, bMoved);
    TickOwnCombatAnimation();
}

TOptional<AOpenLegendScene::FHealthBar> AOpenLegendScene::BodyHealth(const FObject& Source, const FHealthBar* Previous)
{
    for (const auto& Entry : Array(Source, TEXT("attributes")))
    {
        const auto Attribute = Record(Entry);
        if (!Bool(Attribute, TEXT("bodyHealth"))) continue;
        if (String(Attribute, TEXT("status")) != TEXT("known")) return {};
        const auto Numeric = Attribute->TryGetField(TEXT("value"));
        const double Min = NumberOr(Attribute, TEXT("min"), 0);
        double Max;
        if (!Numeric || Numeric->Type != EJson::Number || !Number(Attribute, TEXT("max"), Max) || Max <= Min)
            return {};
        const double Value = Numeric->AsNumber();
        const double Now = FPlatformTime::Seconds();
        FHealthBar Health;
        Health.Meter = String(Attribute, TEXT("id"));
        Health.Version = NumberOr(Attribute, TEXT("version"), -1);
        Health.Fraction = float(FMath::Clamp((Value - Min) / (Max - Min), 0., 1.));
        Health.bInjured = Value < Max;
        // Match the browser’s brief recovery tail. The timer affects presentation only.
        if (!Health.bInjured && Previous && SameWireText(Previous->Meter, Health.Meter) && Previous->Version == Health.Version)
            Health.RecoveredUntil = Previous->bInjured ? Now + 4. : Previous->RecoveredUntil;
        if (Health.IsActive(Now)) return Health;
        return {};
    }
    return {};
}

bool AOpenLegendScene::SpeechHead(bool bSelf, const FString& ContactId, FVector& Head, bool& bRendered) const
{
    const FContact* Contact = !bSelf && !ContactId.IsEmpty() ? Contacts.Find(ContactId) : nullptr;
    const auto* BodyMesh = bSelf ? OwnBody.Get() : Contact ? Contact->Mesh.Get() : nullptr;
    if (!BodyMesh) return false;
    Head = bSelf ? BodyMesh->GetComponentLocation() + FVector(0, 0, OwnHeight * 50)
        : ToScene(Contact->ShownFoot) + FVector(0, 0, Contact->Height * 100);
    // Use the renderer's existing occlusion signal. An equipped model can hide
    // its collision proxy while the illustration or body itself remains visible.
    const auto Recent = [Now = GetWorld()->GetTimeSeconds()](const UPrimitiveComponent* Component)
    {
        return Component && Component->IsVisible() && Component->GetLastRenderTimeOnScreen() > 0
            && Now - Component->GetLastRenderTimeOnScreen() <= .2;
    };
    const auto& Art = bSelf ? OwnArt : Contact->Art;
    bRendered = Recent(BodyMesh) || Recent(Art.Illustration.Get())
        || Art.Parts.ContainsByPredicate([&](const auto& Mesh) { return Recent(Mesh.Get()); });
    return true;
}

void AOpenLegendScene::VisitBodyHealthBars(TFunctionRef<void(const FVector&, float)> Paint) const
{
    if (!OwnHealth && ContactHealth.IsEmpty()) return;
    const double Now = FPlatformTime::Seconds();
    const FVector Gap(0, 0, 10);
    if (OwnBody && OwnHealth && OwnHealth->IsActive(Now))
        Paint(OwnBody->GetComponentLocation() + FVector(0, 0, OwnHeight * 50) + Gap, OwnHealth->Fraction);
    for (const auto& Entry : ContactHealth)
        if (Entry.Value.IsActive(Now))
            if (const auto* Contact = Contacts.Find(Entry.Key); Contact && Contact->Mesh.IsValid())
                Paint(ToScene(Contact->ShownFoot) + FVector(0, 0, Contact->Height * 100) + Gap, Entry.Value.Fraction);
}

void AOpenLegendScene::SetSightGuide(bool bEnabled)
{
    if (bEnabled == bSightGuide) return;
    bSightGuide = bEnabled;
    RefreshSightGuide();
}

void AOpenLegendScene::CaptureSight(const FObject& View, const FObject& Player)
{
    const auto Vision = Object(View, TEXT("vision"));
    const auto& Heights = Array(Vision, TEXT("targetHeights"));
    TOptional<FSight> Next;
    FSight Facts;
    if (bHasGeometry && Bool(Vision, TEXT("enabled")) && Point(Object(Player, TEXT("position")), Facts.Foot)
        && Number(Vision, TEXT("radius"), Facts.Radius) && Facts.Radius > 0
        && Number(Vision, TEXT("fieldOfViewRadians"), Facts.Aperture) && Facts.Aperture > 0
        && Number(Vision, TEXT("eyeHeight"), Facts.Eye)
        && Heights.IsValidIndex(1) && Heights[1] && Heights[1]->Type == EJson::Number)
    {
        const int32* Support = SupportIds.Find(String(Player, TEXT("supportSurfaceId")));
        Facts.ReferenceHeight = Heights[1]->AsNumber();
        // An all-around sense provides no heading. Directional shapes must
        // use the measured heading and never follow predicted or camera yaw.
        if (Support && FMath::IsFinite(Facts.ReferenceHeight) && (Facts.Aperture >= UE_DOUBLE_TWO_PI
            || Number(Vision, TEXT("heading"), Facts.Heading)))
        {
            // A geometry rebuild discards the guide before replacing its supports.
            Facts.Support = *Support;
            Next = MoveTemp(Facts);
        }
    }
    if (Next != Sight)
    {
        Sight = MoveTemp(Next);
        if (bSightGuide) RefreshSightGuide();
    }
}

FVector AOpenLegendScene::FGuideRay::Project(FVector Point) const
{
    for (const auto* Floor : Floors)
    {
        if (!Floor->Contains(Point)) continue;
        Point.Y = Floor->HeightAt(Point);
        return Point;
    }
    return End;
}

AOpenLegendScene::FGuideRay AOpenLegendScene::GuideRay(const FSurface& Start, const FVector& Foot,
    const FVector2D& Dir, double Range) const
{
    FGuideRay Ray;
    Ray.End = Foot;
    const FSurface* Floor = &Start;
    // A straight bearing can cross each convex patch only once. Continue
    // across internal terrain seams, never onto a deck or a rock top.
    while (Floor && Ray.Floors.Num() < Surfaces.Num())
    {
        Ray.Floors.Add(Floor);
        const double Step = FMath::Min(Range, Floor->DistanceToEdge(Ray.End, Dir));
        Ray.End += FVector(Dir.X, 0, Dir.Y) * Step;
        Ray.End.Y = Floor->HeightAt(Ray.End);
        Range -= Step;
        if (Range <= SeamEpsilon || !Floor->bTerrain) break;
        const auto& Candidates = Floor->SeamCandidates;
        Floor = nullptr;
        for (const int32 Index : Candidates)
        {
            const auto& Next = Surfaces[Index];
            if (Next.bTerrain && Next.Contains(Ray.End)
                && FMath::Abs(Next.HeightAt(Ray.End) - Ray.End.Y) <= SeamEpsilon
                && Next.DistanceToEdge(Ray.End, Dir) > SeamEpsilon)
            {
                Floor = &Next;
                break;
            }
        }
    }
    return Ray;
}

void AOpenLegendScene::RefreshSightGuide()
{
    const FSight* Facts = bSightGuide && bHasGeometry && Sight.IsSet() ? &Sight.GetValue() : nullptr;
    const FSurface* Surface = Facts ? &Surfaces[Facts->Support] : nullptr;
    if (!Surface || !Surface->Contains(Facts->Foot))
    {
        if (SightOutline) SightOutline->Flush();
        return;
    }
    if (!SightOutline)
    {
        SightOutline = NewObject<ULineBatchComponent>(this);
        SightOutline->SetupAttachment(GetRootComponent());
        SightOutline->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        SightOutline->RegisterComponent();
        SightOutline->SetComponentTickEnabled(false);
    }
    auto& Lines = SightOutline->BatchedLines;
    const FVector Eye = ToScene(Facts->Foot + FVector(0, Facts->Eye, 0));
    const FVector Anchor = ToScene(Facts->Foot);
    const double Aperture = FMath::Min(Facts->Aperture, double(UE_DOUBLE_TWO_PI));
    const bool bDirectional = Facts->Aperture < UE_DOUBLE_TWO_PI;
    // A bounded outline on connected ground. This only queries public
    // collision and never selects contacts, grants sight, or wakes the host.
    constexpr int32 Samples = 32;
    // This component belongs exclusively to the outline. Replace its lines with
    // the same storage and invalidate the render state once for the whole outline.
    Lines.Reset(Samples + 2);
    const FLinearColor Color(0.1f, 0.8f, 0.7f);
    constexpr float Lift = 1.5f;
    const auto Line = [&](const FVector& Start, const FVector& End)
    {
        Lines.Emplace(Start + FVector(0, 0, Lift), End + FVector(0, 0, Lift),
            Color, -1.0f, 1.5f, SDPG_World);
    };
    FVector Previous = Anchor;
    for (int32 I = 0; I <= Samples; ++I)
    {
        const double Angle = Facts->Heading + Aperture * (double(I) / Samples - 0.5);
        const FVector2D Dir(FMath::Sin(Angle), FMath::Cos(Angle));
        const auto Ground = GuideRay(*Surface, Facts->Foot, Dir, Facts->Radius);
        FVector End = Ground.End;
        FHitResult Hit;
        if (GetWorld()->LineTraceSingleByChannel(Hit, Eye,
            ToScene(End + FVector(0, Facts->ReferenceHeight, 0)), PublicSight))
        {
            End = Ground.Project(FMath::Lerp(Facts->Foot, End, double(Hit.Time)));
        }
        const FVector Next = ToScene(End);
        if (I != 0 || bDirectional) Line(Previous, Next);
        Previous = Next;
    }
    if (bDirectional) Line(Previous, Anchor);
    SightOutline->MarkRenderStateDirty();
}

bool AOpenLegendScene::TileWalkable(int32 X, int32 Z) const
{
    return X >= 0 && X < MapWidth && Z >= 0 && Z < MapHeight
        && TilePace[Z * MapWidth + X] > 0.;
}

bool AOpenLegendScene::IsWalkable(const FSurface& Surface, const FVector& P) const
{
    return !Surface.bTerrain || (P.X >= 0. && P.X <= MapWidth - 1 && P.Z >= 0. && P.Z <= MapHeight - 1
        && TileWalkable(TerrainCell(P.X), TerrainCell(P.Z)));
}

TOptional<double> AOpenLegendScene::StraightTravelCost(const FString& Support, const FVector& From, const FVector& To) const
{
    const int32* Index = SupportIds.Find(Support);
    if (!bHasGeometry || !Index) return {};
    const auto& Floor = Surfaces[*Index];
    if (!IsWalkable(Floor, From) || !IsWalkable(Floor, To) || Floor.PaceFactor <= 0.) return {};
    if (!Floor.bTerrain) return FVector::Distance(From, To) / Floor.PaceFactor;
    double Cost = 0.;
    if (TerrainTravelFraction(From, To, nullptr, &Cost) < 1.) return {};
    return Cost;
}

double AOpenLegendScene::TerrainTravelFraction(const FVector& From, const FVector& To, double* Budget, double* Total) const
{
    const FVector Delta = To - From;
    double Edge = 1;
    if (Delta.X > 0) Edge = FMath::Min(Edge, (MapWidth - 1 - From.X) / Delta.X);
    if (Delta.X < 0) Edge = FMath::Min(Edge, -From.X / Delta.X);
    if (Delta.Z > 0) Edge = FMath::Min(Edge, (MapHeight - 1 - From.Z) / Delta.Z);
    if (Delta.Z < 0) Edge = FMath::Min(Edge, -From.Z / Delta.Z);
    if (Edge <= 0) return 0;

    // Walk tile boundaries in order, including both neighbours of a
    // diagonal corner. Keep the clear prefix when any later tile is closed.
    int32 X = TerrainCell(From.X), Z = TerrainCell(From.Z);
    const int32 SX = Delta.X >= 0 ? 1 : -1, SZ = Delta.Z >= 0 ? 1 : -1;
    const double Never = TNumericLimits<double>::Max();
    const auto CrossX = [&] { return Delta.X == 0. ? Never : (X + 0.5 * SX - From.X) / Delta.X; };
    const auto CrossZ = [&] { return Delta.Z == 0. ? Never : (Z + 0.5 * SZ - From.Z) / Delta.Z; };
    double TX = CrossX(), TZ = CrossZ();
    double Prior = 0.;
    const double Length = Delta.Size();
    const double LargestDelta = FMath::Max(FMath::Abs(Delta.X), FMath::Abs(Delta.Z));
    const double Scale = FMath::Max3(1., FMath::Max(FMath::Abs(From.X), FMath::Abs(To.X)),
        FMath::Max(FMath::Abs(From.Z), FMath::Abs(To.Z)));
    const double CornerTolerance = LargestDelta > 0. ? 8. * std::numeric_limits<double>::epsilon() * Scale / LargestDelta : 0.;
    while (true)
    {
        const double Crossing = FMath::Min(TX, TZ);
        if ((Budget || Total) && Length > 0.)
        {
            if (!TileWalkable(X, Z)) return Prior;
            const double Factor = TilePace[Z * MapWidth + X] * WallPace(X, Z);
            const double Until = FMath::Min(Crossing, Edge);
            const double Cost = (Until - Prior) * Length / Factor;
            if (Budget && Cost > *Budget)
            {
                const double Funded = Prior + *Budget * Factor / Length;
                *Budget = 0.;
                return Funded;
            }
            if (Budget) *Budget -= Cost;
            if (Total) *Total += Cost;
            Prior = Until;
        }
        // Independent X/Z division can round a corner onto opposite sides.
        // Use the same tie as Rust for clearance and for the next priced cell.
        const bool bCorner = FMath::Abs(TX - TZ) <= CornerTolerance;
        if (Crossing <= Edge && bCorner
            && (!TileWalkable(X + SX, Z) || !TileWalkable(X, Z + SZ)))
            return FMath::Max(0.0, Crossing - SeamEpsilon / Delta.Size());
        if (Crossing >= Edge)
        {
            const FVector End = Edge == 1. ? To : From + Delta * Edge;
            return TileWalkable(TerrainCell(End.X), TerrainCell(End.Z)) ? Edge
                : FMath::Max(0.0, Edge - SeamEpsilon / Delta.Size());
        }
        if (!TileWalkable(X + (bCorner || TX == Crossing ? SX : 0), Z + (bCorner || TZ == Crossing ? SZ : 0)))
            return FMath::Max(0.0, Crossing - SeamEpsilon / Delta.Size());
        if (bCorner || TX == Crossing)
        {
            X += SX;
            TX = CrossX();
        }
        if (bCorner || TZ == Crossing)
        {
            Z += SZ;
            TZ = CrossZ();
        }
    }
}

bool AOpenLegendScene::SweepLeg(const FSurface& Surface, FVector& Foot, const FVector& Next,
    double Diameter, double Height, bool bPreviewContacts, UPrimitiveComponent** OutBlockingBody, FVector2D* OutWallNormal) const
{
    const double Radius = Diameter * 50;
    const double HalfHeight = Height * 50;
    const FVector Center(0, 0, HalfHeight);
    const double SkinRadius = Radius + WalkSkinCm;
    const double Axis = FMath::Max(0., HalfHeight - Radius);
    const auto Shape = FCollisionShape::MakeCapsule(SkinRadius, SkinRadius + Axis);
    const FVector Start = ToScene(Foot) + Center, End = ToScene(Next) + Center;
    const FVector Delta = End - Start;
    const double ContactTolerance = SupportContactTolerance
        + Diameter * 0.5 * FVector2D(Surface.SlopeX, Surface.SlopeZ).Size();
    FCollisionQueryParams Query;
    Query.AddIgnoredComponent(Surface.Mesh);
    FCollisionResponseParams Responses;
    // Already-traveled segments can use Rust’s confirmed clearance. Both a key
    // preview and the future part of a click route check current visible bodies.
    if (!bPreviewContacts) Responses.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
    const int32 PossibleHits = Geometry.Num() + (bPreviewContacts ? Contacts.Num() : 0);
    for (int32 Attempt = 0; Attempt <= PossibleHits; ++Attempt)
    {
        FHitResult Hit;
        if (!GetWorld()->SweepSingleByChannel(Hit, Start, End, FQuat::Identity, Movement, Shape, Query, Responses))
        {
            Foot = Next;
            return true;
        }
        auto* Component = Hit.GetComponent();
        const int32* Touched = PickableSupports.Find(Component);
        if (Touched)
        {
            const FSurface& Neighbour = Surfaces[*Touched];
            if (Neighbour.ClearsTop(Foot, Next, Diameter * .5, Height, ContactTolerance))
            {
                Query.AddIgnoredComponent(Neighbour.Mesh);
                continue;
            }
        }
        const bool bOccupant = Component && Component->GetCollisionObjectType() == ECC_Pawn;
        const auto* Planes = !bOccupant && Component && Hit.GetActor() == this
            ? WalkingPlanes.Find(Component) : nullptr;
        if (Hit.Time == 0 && Planes && ClearsWalkingFace(*Planes, Start, Delta, SkinRadius, Axis))
        {
            Query.AddIgnoredComponent(Component);
            continue;
        }
        // Each movement component on this scene is one convex piece. Its
        // separating plane is safe to ignore for this outward or tangent leg
        // only if the entire move keeps at least half the capsule clearance.
        if (Hit.Time == 0 && Hit.GetActor() == this && Component && !Hit.Normal.IsNearlyZero())
        {
            const double Inward = -FVector::DotProduct(Delta, Hit.Normal);
            const double Tolerance = SeamEpsilon * Delta.Size();
            const bool bLeavesSkin = Inward <= Tolerance
                && Hit.PenetrationDepth + FMath::Max(0.0, Inward) < WalkSkinCm * 0.5;
            // Match Rust's separating body sweep. Solids retain their own
            // clearance and subsequent hits along this leg still count.
            const bool bSeparatesOccupant = bPreviewContacts && Hit.bStartPenetrating
                && Hit.PenetrationDepth > 0 && bOccupant
                && Inward < -Tolerance;
            if (bLeavesSkin || bSeparatesOccupant)
            {
                Query.AddIgnoredComponent(Component);
                continue;
            }
        }
        if (bOccupant)
        {
            if (OutBlockingBody) *OutBlockingBody = Component;
        }
        else if (OutWallNormal && Component && Hit.GetActor() == this && Delta.SizeSquared2D() > 0.)
        {
            FVector Normal = Planes ? VerticalWalkingFace(*Planes, Start, Delta, SkinRadius, Axis) : FVector::ZeroVector;
            if (Normal.IsNearlyZero() && FMath::Abs(Hit.ImpactNormal.Z) <= SeamEpsilon
                && FVector::DotProduct(Hit.ImpactNormal, Hit.Normal) >= .9999)
                Normal = Hit.ImpactNormal;
            const auto WorldNormal = ToWorld(Normal);
            *OutWallNormal = FVector2D(WorldNormal.X, WorldNormal.Z).GetSafeNormal();
        }
        if (!Hit.bStartPenetrating)
        {
            const double Length = FVector::Distance(Foot, Next);
            const double Travel = FMath::Max(0.0, double(Hit.Time) - SeamEpsilon / FMath::Max(Length, SeamEpsilon));
            Foot = FMath::Lerp(Foot, Next, Travel);
        }
        return false;
    }
    return false;
}

bool AOpenLegendScene::CanWalkOn(const FSurface& Surface, const FVector& Foot, double MaxSlope) const
{
    return Surface.Contains(Foot) && IsWalkable(Surface, Foot)
        && FMath::Square(Surface.SlopeX) + FMath::Square(Surface.SlopeZ) <= FMath::Square(MaxSlope)
        && FMath::Abs(Foot.Y - Surface.HeightAt(Foot)) <= SupportContactTolerance;
}

bool AOpenLegendScene::WalkLeg(const FSurface& Surface, FVector& Foot, const FVector& Next,
    double Diameter, double Height, bool bPreviewContacts, UPrimitiveComponent** OutBlockingBody, FVector2D* OutWallNormal) const
{
    const double Clear = Surface.bTerrain ? TerrainTravelFraction(Foot, Next) : 1.;
    if (Clear <= 0.) return false;
    const FVector End = Clear < 1. ? FMath::Lerp(Foot, Next, Clear) : Next;
    return SweepLeg(Surface, Foot, End, Diameter, Height, bPreviewContacts, OutBlockingBody, OutWallNormal) && Clear == 1.;
}

bool AOpenLegendScene::ConstrainStep(FVector& Foot, FString& Support, const FVector2D& Dir,
    double Metres, double Diameter, double Height, double MaxSlope, bool bPreviewContacts,
    UPrimitiveComponent** OutBlockingBody, double* OutTravelledMetres, FVector2D* OutWallNormal, bool bTimed) const
{
    if (OutWallNormal) *OutWallNormal = FVector2D::ZeroVector;
    if (OutTravelledMetres) *OutTravelledMetres = 0.;
    if (OutBlockingBody) *OutBlockingBody = nullptr;
    const int32* Index = SupportIds.Find(Support);
    if (!bHasGeometry || !Index || Dir.IsNearlyZero() || Dir.ContainsNaN()
        || !FMath::IsFinite(Metres) || Metres <= 0 || Diameter <= 0 || Height <= 0 || MaxSlope < 0)
        return false;
    const FSurface* Surface = &Surfaces[*Index];
    // Rust plans the straight line in X/Z, then spends the 3D distance to each
    // waypoint, including any short vertical leg between adjoining supports.
    // With a clock, Metres denotes seconds times neutral pace. Reach only
    // bounds the supporting line. Charge each part at its own actual rate.
    double RemainingHorizontalMetres = Metres * (bTimed ? MaxPaceFactor : 1.);
    bool bReachedWaypoint = false;
    const auto AdvanceTo = [&](FVector Next)
    {
        const double Length = FVector::Distance(Foot, Next);
        const double Offered = Metres;
        const FVector Before = Foot;
        const bool bTiles = bTimed && Surface->bTerrain;
        const double Factor = bTimed ? Surface->PaceFactor : 1.;
        if (Factor <= 0.) return false;
        double Fraction = 1.;
        if (bTiles) Fraction = TerrainTravelFraction(Foot, Next, &Metres);
        else if (Length > Offered * Factor) { Fraction = Offered * Factor / Length; Metres = 0.; }
        else Metres = FMath::Max(0., Offered - Length / Factor);
        bReachedWaypoint = Fraction >= 1.;
        if (Length == 0.) return true;
        if (!bReachedWaypoint) Next = FMath::Lerp(Foot, Next, Fraction);
        const bool bClear = bTiles
            ? (Fraction > 0. && SweepLeg(*Surface, Foot, Next, Diameter, Height, bPreviewContacts, OutBlockingBody, OutWallNormal))
            : WalkLeg(*Surface, Foot, Next, Diameter, Height, bPreviewContacts, OutBlockingBody, OutWallNormal);
        if (!bClear)
        {
            // Contact can precede an expensive patch. Only the swept prefix
            // may reduce the time available for sliding along the wall.
            Metres = Offered;
            if (bTiles) TerrainTravelFraction(Before, Foot, &Metres);
            else Metres = FMath::Max(0., Offered - FVector::Dist(Before, Foot) / Factor);
        }
        if (OutTravelledMetres) *OutTravelledMetres += Offered - Metres;
        return bClear && (bReachedWaypoint || Metres <= 0.);
    };
    if (!CanWalkOn(*Surface, Foot, MaxSlope)) return false;
    // A ramp can lead back onto the original ground, so a path may have more legs than surfaces.
    for (int32 Leg = 0; Leg < MaxWalkingLegs; ++Leg)
    {
        const double Edge = Surface->DistanceToEdge(Foot, Dir);
        double Step = FMath::Min(RemainingHorizontalMetres, Edge);
        const auto PointAt = [&](double Distance)
        {
            FVector Point = Foot + FVector(Dir.X, 0, Dir.Y) * Distance;
            Point.Y = Surface->HeightAt(Point);
            return Point;
        };
        // The server can step onto a rising ramp at its foot, even when the
        // ground patch continues underneath it. Use only indexed nearby seams.
        int32 Candidate = INDEX_NONE;
        for (const int32 Neighbour : Surface->SeamCandidates)
        {
            const auto& NextSupport = Surfaces[Neighbour];
            const double Gain = (NextSupport.SlopeX - Surface->SlopeX) * Dir.X
                + (NextSupport.SlopeZ - Surface->SlopeZ) * Dir.Y;
            double Seam = Edge;
            if (Gain > 0)
            {
                const double Offset = NextSupport.HeightAt(Foot) - Surface->HeightAt(Foot);
                const double Crossing = FMath::Abs(Offset) <= SeamEpsilon ? 0.0 : -Offset / Gain;
                if (Crossing >= 0 && Crossing < Edge && Crossing <= Step)
                {
                    const FVector At = PointAt(Crossing);
                    if (NextSupport.Contains(At) && NextSupport.DistanceToEdge(At, Dir) > 0.)
                        Seam = Crossing;
                }
            }
            if (Seam > Step || Seam >= RemainingHorizontalMetres
                || (Seam == Step && Candidate != INDEX_NONE && Neighbour >= Candidate)) continue;
            const FVector At = PointAt(Seam);
            // Rust chooses the support line first, then checks the body's slope and
            // footing. An impassable first ramp must not let prediction select one behind it.
            if (!NextSupport.Contains(At) || NextSupport.DistanceToEdge(At, Dir) <= 0.
                || FMath::Abs(NextSupport.HeightAt(At) - At.Y) > SupportContactTolerance) continue;
            Candidate = Neighbour;
            Step = Seam;
        }
        FVector Exit = PointAt(Step);
        if (Leg == 0 && Step == 0. && Candidate != INDEX_NONE && Foot.Y != Exit.Y)
        {
            // A shorter preceding update may have ended partway up or down the
            // vertical seam. Continue from that height when already between its planes.
            const double EntryY = Surfaces[Candidate].HeightAt(Foot);
            if (Foot.Y >= FMath::Min(Exit.Y, EntryY) && Foot.Y <= FMath::Max(Exit.Y, EntryY))
                Exit = Foot;
        }
        if (!AdvanceTo(Exit)) return false;
        if (!bReachedWaypoint || Step >= RemainingHorizontalMetres) return true;
        if (Candidate == INDEX_NONE) return Metres <= SeamEpsilon;
        RemainingHorizontalMetres -= Step;
        const auto& NextSupport = Surfaces[Candidate];
        const FVector Entry(Foot.X, NextSupport.HeightAt(Foot), Foot.Z);
        if (!CanWalkOn(NextSupport, Entry, MaxSlope) || !AdvanceTo(Entry)) return false;
        if (!bReachedWaypoint) return true;
        Surface = &NextSupport;
        Support = Surface->Id;
    }
    return false;
}

AOpenLegendScene::FSteeringStep AOpenLegendScene::SteerStep(FVector& Foot, FString& Support,
    const FVector2D& Direction, double Seconds, double Pace, double Diameter, double Height, double MaxSlope) const
{
    FSteeringStep Result;
    if (Seconds <= 0. || Pace <= 0.) return Result;
    const double Metres = Seconds * Pace;
    const FVector Start = Foot;
    FVector2D WallNormal;
    double StraightMetres = 0.;
    Result.bComplete = ConstrainStep(Foot, Support, Direction, Metres, Diameter, Height, MaxSlope, true,
        &Result.BlockingBody, &StraightMetres, &WallNormal, true);
    Result.ConsumedGameSeconds = Result.bComplete ? Seconds : StraightMetres / Pace;
    if (Start.X != Foot.X || Start.Z != Foot.Z) Result.LastDirection = Direction;

    if (Result.bComplete || FVector2D::DotProduct(Direction, WallNormal) >= -SeamEpsilon)
        return Result;

    const FVector2D Tangent(-WallNormal.Y, WallNormal.X);
    const double Along = FVector2D::DotProduct(Direction, Tangent);
    const double Fraction = FMath::Abs(Along);
    const double Budget = Fraction * FMath::Max(0., Metres - StraightMetres);
    if (Fraction <= SeamEpsilon || Budget <= SeamEpsilon) return Result;

    const FVector2D SlideDirection = Along > 0. ? Tangent : -Tangent;
    const FVector Contact = Foot;
    double SlideMetres = 0.;
    Result.bComplete = ConstrainStep(Foot, Support, SlideDirection, Budget, Diameter, Height, MaxSlope, true,
        &Result.BlockingBody, &SlideMetres, nullptr, true);
    Result.ConsumedGameSeconds = Result.bComplete ? Seconds
        : FMath::Min(Seconds, (StraightMetres + SlideMetres / Fraction) / Pace);
    Result.bSlid = Contact.X != Foot.X || Contact.Z != Foot.Z;
    if (Result.bSlid) Result.LastDirection = SlideDirection;
    return Result;
}

AOpenLegendScene::FSteeringStep AOpenLegendScene::SlideCorrection(FVector& Foot, FString& Support, const FVector& Destination,
    double Metres, double Diameter, double Height, double MaxSlope) const
{
    const FVector2D Toward(Destination.X - Foot.X, Destination.Z - Foot.Z);
    const double Distance = Toward.Size();
    if (Distance <= SeamEpsilon || Metres <= 0.) return {};
    return SteerStep(Foot, Support, Toward / Distance, FMath::Min(Metres, Distance), 1. / MaxPaceFactor, Diameter, Height, MaxSlope);
}

bool AOpenLegendScene::AdvanceWalkWaypoint(FVector& Foot, FString& Support, const FVector& Target,
    const FString& TargetSupport, double& RemainingMetres, double Diameter, double Height, double MaxSlope) const
{
    const int32* From = SupportIds.Find(Support);
    const int32* To = SupportIds.Find(TargetSupport);
    if (!bHasGeometry || !From || !To || Diameter <= 0. || Height <= 0. || MaxSlope < 0.) return false;
    const FSurface& Floor = Surfaces[*From];
    if (!CanWalkOn(Floor, Foot, MaxSlope) || !CanWalkOn(Surfaces[*To], Target, MaxSlope)) return false;
    const FVector Delta = Target - Foot;
    // Rust's named support transition joins coincident X/Z coordinates. Never turn
    // an unchecked shortcut across a corner, gap or another storey into a route leg.
    if (*From != *To && (FVector2D(Delta.X, Delta.Z).SizeSquared() > FMath::Square(SeamEpsilon)
        || FMath::Abs(Delta.Y) > SupportContactTolerance)) return false;
    const double Length = Delta.Size();
    const bool bReached = Length <= RemainingMetres || FMath::IsNearlyEqual(Length, RemainingMetres, UE_DOUBLE_SMALL_NUMBER);
    if (!bReached && RemainingMetres <= 0.) return false;
    const FVector Next = bReached ? Target : Foot + Delta * (RemainingMetres / Length);
    const FVector Before = Foot;
    const bool bClear = Length == 0. || WalkLeg(Floor, Foot, Next, Diameter, Height, true, nullptr, nullptr);
    RemainingMetres = FMath::Max(0., RemainingMetres - FVector::Distance(Before, Foot));
    if (!bClear || !bReached) return false;
    if (*From != *To) Support = TargetSupport;
    return true;
}

bool AOpenLegendScene::HitsOwnBody(const FVector& Start, const FVector& End) const
{
    FHitResult Hit;
    return OwnBody && OwnBody->LineTraceComponent(Hit, Start, End, FCollisionQueryParams::DefaultQueryParam);
}

FString AOpenLegendScene::ContactAt(const FHitResult& Hit) const
{
    const auto* Id = PickableContacts.Find(Hit.GetComponent());
    return Id ? *Id : FString();
}

FObject AOpenLegendScene::CurrentContact(const FString& PublicId) const
{
    const auto* Contact = Contacts.Find(PublicId);
    return Contact ? Contact->Projection : nullptr;
}

TArray<TPair<FString, FString>> AOpenLegendScene::ContactChoices() const
{
    TArray<TPair<FString, FString>> Choices;
    Choices.Reserve(Contacts.Num());
    for (const auto& Entry : Contacts)
        Choices.Emplace(Entry.Key, ContactChoiceLabel(Entry.Value.Projection));
    Choices.Sort([](const auto& A, const auto& B)
    {
        const int32 NameOrder = A.Value.Compare(B.Value);
        return NameOrder != 0 ? NameOrder < 0 : A.Key.Compare(B.Key, ESearchCase::CaseSensitive) < 0;
    });
    return Choices;
}

FString AOpenLegendScene::SupportAt(const FHitResult& Hit) const
{
    const auto* Index = PickableSupports.Find(Hit.GetComponent());
    if (!Index) return FString();
    const auto& Surface = Surfaces[*Index];
    const FVector Foot = ToWorld(Hit.ImpactPoint);
    return Surface.Contains(Foot) && FMath::Abs(Foot.Y - Surface.HeightAt(Foot)) <= SeamEpsilon
        && IsWalkable(Surface, Foot) ? Surface.Id : FString();
}

FString AOpenLegendScene::BlockerAt(const FHitResult& Hit) const
{
    if (const auto* Id = PickableBlockers.Find(Hit.GetComponent())) return *Id;
    return {};
}

#if !UE_BUILD_SHIPPING
void AOpenLegendScene::SetDevMutableOverride(const TOptional<FMutableWardrobeState>& Override)
{
    DevOwnMutableOverride = Override;
    const auto& MutableReg = MutableCharacterRegistry();
    if (!OwnArt.Mutable || !MutableReg.IsConfigured()) return;
    if (Override.IsSet())
    {
        OwnArt.Mutable->UpdateState(MutableReg, MutableAssets, *Override, OwnArt.Parts, true);
        OwnArt.Height = Override->StatureMetres;
    }
}

void AOpenLegendScene::SetDevGaitOverride(TOptional<EMotionGait> Override, float PausePhase)
{
    DevGaitOverride = Override;
    DevGaitPausePhase = PausePhase;
    AnimateBodyGait(OwnArt, Override.Get(EMotionGait::Idle), PausePhase >= 0.f, true);
    for (auto& Extra : DevCrowd)
        AnimateBodyGait(Extra, Override.Get(EMotionGait::Idle), PausePhase >= 0.f, true);
}

void AOpenLegendScene::SetDevTimeOfDayOverride(TOptional<double> HourOverride, bool bForceHearthLight)
{
    DevHourOverride = HourOverride;
    bDevForceHearthLight = bForceHearthLight;
    if (LastClockView) UpdateDaylight(LastClockView);
    RefreshDevHearthLight();
}

void AOpenLegendScene::RefreshDevHearthLight()
{
    if (!bDevForceHearthLight)
    {
        if (DevHearthLight.IsValid()) DevHearthLight->DestroyComponent();
        DevHearthLight.Reset();
        if (DevHearthFillLight.IsValid()) DevHearthFillLight->DestroyComponent();
        DevHearthFillLight.Reset();
        return;
    }
    FVector HearthScenePos = OwnSceneLocation + FVector(120.0, 90.0, 48.0);
    // Prefer the real wayside hearth contact location when present in the scene.
    for (const auto& Entry : Contacts)
    {
        const FString Kind = String(Entry.Value.Projection, TEXT("kind"));
        const FString Sub = String(Entry.Value.Projection, TEXT("subtype"));
        if (Kind == TEXT("station") && Sub == TEXT("campfire"))
        {
            HearthScenePos = ToScene(Entry.Value.Foot) + FVector(0.0, 0.0, 48.0);
            break;
        }
    }
    auto* Light = DevHearthLight.Get();
    if (!Light)
    {
        Light = NewObject<UPointLightComponent>(this);
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetupAttachment(GetRootComponent());
        Light->SetLightColor(FLinearColor(1.f, 0.46f, 0.16f));
        Light->SetUseInverseSquaredFalloff(false);
        Light->SetIntensityUnits(ELightUnits::Unitless);
        Light->SetLightFalloffExponent(3.0f);
        Light->SetIntensity(1.35f);
        Light->SetAttenuationRadius(850.f);
        Light->SetSourceRadius(36.f);
        Light->SpecularScale = 0.10f;
        Light->ShadowBias = 0.45f;
        Light->ShadowSlopeBias = 0.85f;
        Light->SetCastShadows(true);
        Light->RegisterComponent();
        DevHearthLight = Light;
    }
    Light->SetWorldLocation(HearthScenePos);

    const FQuat HeadingQ = FRotator(0.0, OwnSceneYaw, 0.0).Quaternion();
    const FVector FillPos = OwnSceneLocation + HeadingQ.RotateVector(FVector(245.0, -135.0, 168.0));
    auto* Fill = DevHearthFillLight.Get();
    if (!Fill)
    {
        Fill = NewObject<UPointLightComponent>(this);
        Fill->SetMobility(EComponentMobility::Movable);
        Fill->SetupAttachment(GetRootComponent());
        Fill->SetLightColor(FLinearColor(1.f, 0.56f, 0.25f));
        Fill->SetUseInverseSquaredFalloff(false);
        Fill->SetIntensityUnits(ELightUnits::Unitless);
        Fill->SetLightFalloffExponent(2.0f);
        Fill->SetIntensity(2.15f);
        Fill->SetAttenuationRadius(900.f);
        Fill->SetSourceRadius(42.f);
        Fill->SpecularScale = 0.24f;
        Fill->ShadowBias = 0.50f;
        Fill->ShadowSlopeBias = 0.90f;
        Fill->SetCastShadows(true);
        Fill->RegisterComponent();
        DevHearthFillLight = Fill;
    }
    Fill->SetWorldLocation(FillPos);
}

void AOpenLegendScene::ClearDevCrowd()
{
    for (auto& Extra : DevCrowd) ClearArt(Extra);
    DevCrowd.Reset();
}

void AOpenLegendScene::SetDevCrowdCount(int32 ExtraCount)
{
    ClearDevCrowd();
    const int32 Count = FMath::Clamp(ExtraCount, 0, 3);
    const auto& MutableReg = MutableCharacterRegistry();
    if (Count <= 0 || !MutableReg.IsConfigured() || !OwnBody) return;

    struct FCrowdSpec
    {
        FVector OffsetCm;
        float Muscle, Fullness, Stature;
        const TCHAR* Dye;
        TArray<TPair<const TCHAR*, const TCHAR*>> Slots;
    };
    const FCrowdSpec Specs[3] = {
        {FVector(20.0, -110.0, 0.0), 0.0f, 0.0f, 1.74f, TEXT("UndyedFlax"), {
            {TEXT("Wardrobe_Torso"), TEXT("g01_LinenTunic")},
            {TEXT("Wardrobe_Vest"), TEXT("g02_ScoutVest")},
            {TEXT("Wardrobe_Legs"), TEXT("g03_Trousers")},
            {TEXT("Wardrobe_Boots"), TEXT("g04_ScoutBoots")},
            {TEXT("Wardrobe_Cloak"), TEXT("g05_HoodedCloak")},
        }},
        {FVector(25.0, -225.0, 0.0), 1.0f, 0.0f, 1.84f, TEXT("MossGreen"), {
            {TEXT("Wardrobe_Torso"), TEXT("a01_Cuirass")},
            {TEXT("Wardrobe_Legs"), TEXT("a01_RangerLegs")},
            {TEXT("Wardrobe_Boots"), TEXT("a01_RangerBoots")},
            {TEXT("Wardrobe_Hands"), TEXT("a01_GlovesBracers")},
            {TEXT("Wardrobe_Head"), TEXT("a01_HoodedCowl")},
        }},
        {FVector(25.0, -335.0, 0.0), 1.0f, 1.0f, 1.82f, TEXT("Charcoal"), {
            {TEXT("Wardrobe_Torso"), TEXT("p01_ArmingDoubletMail")},
            {TEXT("Wardrobe_Armor"), TEXT("p01_TorsoPlate")},
            {TEXT("Wardrobe_MailSkirt"), TEXT("p01_MailSkirt")},
            {TEXT("Wardrobe_Legs"), TEXT("p01_LegPlateSabatons")},
            {TEXT("Wardrobe_Hands"), TEXT("p01_Gauntlets30")},
            {TEXT("Wardrobe_Head"), TEXT("p01_HelmClosed")},
        }},
    };

    const FQuat HeadingQ = FRotator(0.0, OwnSceneYaw, 0.0).Quaternion();
    for (int32 I = 0; I < Count; ++I)
    {
        const auto& Spec = Specs[I];
        FMutableWardrobeState State;
        State.MuscleMass = Spec.Muscle;
        State.Fullness = Spec.Fullness;
        State.StatureMetres = Spec.Stature;
        State.bShowHair = true;
        State.WearAmount = 0.25f;
        if (const FLinearColor* Dye = MutableReg.DyePresets.Find(Spec.Dye))
            State.PrimaryDyeTint = *Dye;
        for (const auto& Pair : Spec.Slots)
            State.Wardrobe.Add(Pair.Key, Pair.Value);

        FBodyArt& Extra = DevCrowd.Emplace_GetRef();
        auto Runtime = MakeUnique<FMutableCharacterRuntime>();
        if (Runtime->Initialize(this, GetRootComponent(), MutableReg, MutableAssets, State, Extra.Parts, {}))
        {
            Extra.Mutable = MoveTemp(Runtime);
            Extra.ModelYaw = MutableReg.ModelYaw;
            Extra.Height = State.StatureMetres;
            const FVector WorldFoot = OwnSceneLocation + HeadingQ.RotateVector(Spec.OffsetCm);
            PlaceBodyArt(Extra, WorldFoot, OwnSceneYaw);
            for (const auto& Part : Extra.Parts)
            {
                if (auto* Prim = Part.Get())
                {
                    Prim->SetRenderCustomDepth(true);
                    Prim->SetCustomDepthStencilValue(0);
                }
            }
        }
    }
}

bool AOpenLegendScene::AreAllMutableCharactersReady() const
{
    if (OwnArt.Mutable && (!OwnArt.Mutable->HasCompletedFirstUpdate() || OwnArt.Mutable->IsUpdateInFlight()))
        return false;
    for (const auto& Entry : Contacts)
        if (Entry.Value.Art.Mutable && (!Entry.Value.Art.Mutable->HasCompletedFirstUpdate() || Entry.Value.Art.Mutable->IsUpdateInFlight()))
            return false;
    for (const auto& Extra : DevCrowd)
        if (Extra.Mutable && (!Extra.Mutable->HasCompletedFirstUpdate() || Extra.Mutable->IsUpdateInFlight()))
            return false;
    return true;
}

int32 AOpenLegendScene::ActiveMutableCharacterCount() const
{
    int32 Total = OwnArt.Mutable ? 1 : 0;
    for (const auto& Entry : Contacts)
        if (Entry.Value.Art.Mutable) ++Total;
    for (const auto& Extra : DevCrowd)
        if (Extra.Mutable) ++Total;
    return Total;
}

TOptional<FMutableWardrobeState> AOpenLegendScene::CurrentOwnMutableState() const
{
    if (OwnArt.Mutable) return OwnArt.Mutable->CurrentState();
    return {};
}
#endif
