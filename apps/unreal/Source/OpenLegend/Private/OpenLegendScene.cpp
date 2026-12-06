#include "OpenLegendScene.h"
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
    Sun->SetLightSourceAngle(1.f);
    Sun->SetVisibility(false);
    Sky = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Sky"));
    Sky->SetupAttachment(GetRootComponent());
    Sky->SetVisibility(false);
    // The sky atmosphere has no visible surface below the horizon. Keep the distant
    // backdrop readable as in the original world view without lighting nearby objects.
    Horizon = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("DistantHorizon"));
    Horizon->SetupAttachment(GetRootComponent());
    Horizon->SetFogDensity(.012f);
    // The playable woodland reference starts its distant haze at 63 metres.
    // Keeping nearby ground clear also applies to the elevated camera, 32 m away.
    Horizon->SetStartDistance(6300.f);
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

bool AOpenLegendScene::FSurface::Contains(const FVector& P) const
{
    return P.X >= MinX - SeamEpsilon && P.X <= MaxX + SeamEpsilon
        && P.Z >= MinZ - SeamEpsilon && P.Z <= MaxZ + SeamEpsilon;
}

double AOpenLegendScene::FSurface::HeightAt(const FVector& P) const
{
    return Y + (P.X - MinX) * SlopeX + (P.Z - MinZ) * SlopeZ;
}

double AOpenLegendScene::FSurface::DistanceToEdge(const FVector& P, const FVector2D& Dir) const
{
    double Exit = TNumericLimits<double>::Max();
    if (Dir.X != 0)
        Exit = FMath::Min(Exit, ((Dir.X > 0 ? MaxX : MinX) - P.X) / Dir.X);
    if (Dir.Y != 0)
        Exit = FMath::Min(Exit, ((Dir.Y > 0 ? MaxZ : MinZ) - P.Z) / Dir.Y);
    return FMath::Max(0.0, Exit);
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
    bool bMovement, bool bSight, UMaterialInterface* Material)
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
    Geometry.Add(Mesh);
    return Mesh;
}

UPrimitiveComponent* AOpenLegendScene::Prism(
    const FVector (&Top)[4], const FVector (&Bottom)[4], bool bMovement, bool bSight,
    UMaterialInterface* Material)
{
    TArray<FVector> Hull;
    Hull.Reserve(8);
    FVector Center = FVector::ZeroVector;
    for (const auto& Face : {Top, Bottom})
    {
        for (int32 I = 0; I < 4; ++I)
        {
            Hull.Add(ToScene(Face[I]));
            Center += Hull.Last() / 8;
        }
    }

    TArray<FVector> Vertices, Normals;
    TArray<int32> Triangles;
    TArray<FVector2D> UV;
    Vertices.Reserve(24);
    Normals.Reserve(24);
    Triangles.Reserve(36);
    UV.Reserve(24);
    const int32 Faces[6][4] = {
        {0, 1, 2, 3}, {4, 7, 6, 5}, {0, 4, 5, 1},
        {1, 5, 6, 2}, {2, 6, 7, 3}, {3, 7, 4, 0},
    };
    for (const auto& Face : Faces)
    {
        const FVector& A = Hull[Face[0]];
        const FVector& B = Hull[Face[1]];
        const FVector& C = Hull[Face[2]];
        FVector Normal = FVector::CrossProduct(C - A, B - A).GetSafeNormal();
        if (Normal.IsNearlyZero()) continue;
        const bool bFlip = FVector::DotProduct(Normal, A - Center) < 0;
        if (bFlip) Normal = -Normal;
        const int32 Base = Vertices.Num();
        for (int32 I = 0; I < 4; ++I)
        {
            Vertices.Add(Hull[Face[I]]);
            Normals.Add(Normal);
        }
        UV.Append({{0, 0}, {1, 0}, {1, 1}, {0, 1}});
        if (bFlip) Triangles.Append({Base, Base + 2, Base + 1, Base, Base + 3, Base + 2});
        else Triangles.Append({Base, Base + 1, Base + 2, Base, Base + 2, Base + 3});
    }

    auto* Mesh = NewObject<UProceduralMeshComponent>(this);
    Mesh->SetupAttachment(GetRootComponent());
    Mesh->bUseComplexAsSimpleCollision = false;
    SetPublicCollision(*Mesh, bMovement, bSight);
    Mesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UV, {}, {}, false);
    if (Material) Mesh->SetMaterial(0, Material);
    Mesh->AddCollisionConvexMesh(MoveTemp(Hull));
    Mesh->RegisterComponent();
    Geometry.Add(Mesh);
    return Mesh;
}

void AOpenLegendScene::ClearGeometry()
{
    ClearScenery();
    ++GeometryRevision;
    for (const auto& Part : Geometry)
        if (Part.IsValid()) Part->DestroyComponent();
    Geometry.Reset();
    ProtectedGround.Reset();
    PickableSupports.Reset();
    PickableBlockers.Reset();
    SupportIds.Reset();
    Surfaces.Reset();
    WalkableTiles.Reset();
    WaterPaint.Reset();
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
    if (Art.Mutable)
    {
        Art.Mutable->Destroy();
        Art.Mutable.Reset();
    }
    for (const auto& Part : Art.Parts)
        if (Part.IsValid()) Part->DestroyComponent();
    if (Art.PictureMask.IsValid()) Art.PictureMask->DestroyComponent();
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
    const FInstalledModel* Model = nullptr;
    if (bUseArt && (BodyState.IsEmpty() || bAnimalRemains))
    {
        const FString Key = String(Row, TEXT("appearance"));
        double Quantity;
        FString State;
        if (Number(Row, TEXT("quantity"), Quantity) && Quantity == 0) State = TEXT("#depleted");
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
    const bool bStatic = Path.StartsWith(TEXT("static|"), ESearchCase::CaseSensitive);
    const bool bLying = bAnimalRemains && !Path.IsEmpty();
    if (Model == Art.Model && Path.Equals(Art.Paths, ESearchCase::CaseSensitive) && Height == Art.Height
        && ModelYaw == Art.ModelYaw && bLying == Art.bLying) return false;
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
        AttachPictureSurface(Art,*Picture,CanvasHeight,!Bool(Object(Row,TEXT("heat")),TEXT("lit")));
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
        }
        else Art.Offset = FVector::ZeroVector;
    }
    if (bLying != Art.bLying) Art.bMoving = Art.bGaitHeld = false;
    Art.bLying = bLying;
    return true;
}

void AOpenLegendScene::AnimateBody(FBodyArt& Art, bool bMoving, bool bHoldGait, bool bForce)
{
    AnimateBodyGait(Art, bMoving ? EMotionGait::Walk : EMotionGait::Idle, bHoldGait, bForce);
}

void AOpenLegendScene::AnimateBodyGait(FBodyArt& Art, EMotionGait Gait, bool bHoldGait, bool bForce)
{
#if !UE_BUILD_SHIPPING
    if (&Art == &OwnArt && DevGaitOverride.IsSet())
    {
        Gait = *DevGaitOverride;
        bHoldGait = DevGaitPausePhase >= 0.f;
    }
#endif
    const bool bMoving = Gait != EMotionGait::Idle;
    if (Art.bLying || (!bForce && Art.Gait == Gait && Art.bMoving == bMoving && Art.bGaitHeld == bHoldGait)) return;
    const bool bChangedClip = bForce || Art.Gait != Gait || Art.bMoving != bMoving;
    Art.Gait = Gait;
    Art.bMoving = bMoving;
    Art.bGaitHeld = bHoldGait;
    if (Art.FittedPhase) return;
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
        return;
    }
    auto* Clip = bMoving ? Art.Run.Get() : Art.Idle.Get();
    if (!Clip) return;
    for (const auto& Part : Art.Parts)
        if (auto* Skeletal = Cast<USkeletalMeshComponent>(Part.Get()))
        {
            if (bChangedClip) Skeletal->PlayAnimation(Clip, true);
            if (auto* Instance = Skeletal->GetSingleNodeInstance()) Instance->SetPlaying(!bHoldGait);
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
    if (auto* Picture = Art.Illustration.Get())
    {
        const double Height = Art.PictureHeight > 0 ? Art.PictureHeight : Art.Height;
        const FVector Center = At + FVector(0, 0, Height * 50);
        if (!Picture->GetComponentLocation().Equals(Center)) Picture->SetWorldLocation(Center);
    }
    if (!Art.Parts.IsEmpty())
    {
        // Import-axis correction belongs to the selected mesh, after the body's real heading.
        const FQuat VisualRotation = Art.bLying
            ? FRotator(0, Yaw, 0).Quaternion() * RestingArtRotation(Art.ModelYaw)
            : FRotator(0, Yaw + Art.ModelYaw, 0).Quaternion();
        const double RunGroundLift = (Art.Mutable && Art.Mutable->GetCurrentGait() == EMotionGait::Run) ? 4.0 : 0.0;
        const FVector Origin = At + VisualRotation.RotateVector(Art.Offset) + FVector(0.0, 0.0, RunGroundLift);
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
    for (auto& Entry : Contacts)
    {
        ClearArt(Entry.Value.Art);
        if (Entry.Value.Mesh.IsValid()) Entry.Value.Mesh->DestroyComponent();
        if (Entry.Value.WalkBlocker.IsValid()) Entry.Value.WalkBlocker->DestroyComponent();
    }
    Contacts.Reset();
    PickableContacts.Reset();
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
    ArtRelease.Reset();
    bUseArt = false;
    UpdateDaylight(nullptr);
}

void AOpenLegendScene::UpdateDaylight(const FObject& Clock)
{
#if !UE_BUILD_SHIPPING
    if (Clock) LastClockView = Clock;
#endif
    const auto Policy = Object(Clock, TEXT("daylight"));
    double Hour = 0.0, Start = 0.0, End = 0.0, Elevation = 0.0;
    bool bHasSun = Number(Clock, TEXT("hour"), Hour) && Number(Policy, TEXT("startHour"), Start)
        && Number(Policy, TEXT("endHour"), End) && Number(Policy, TEXT("noonElevationDegrees"), Elevation)
        && Start != End;
#if !UE_BUILD_SHIPPING
    if (bHasSun && DevHourOverride.IsSet()) Hour = *DevHourOverride;
#endif
    Sky->SetVisibility(bHasSun);
    Horizon->SetVisibility(bHasSun);
    if (!bHasSun)
    {
        SetGlassNight(false);
        SetFireShadows(true);
        Sun->SetVisibility(false);
        Ambient->SetIntensity(1.0f);
        UpdateWaterDaylight(1.f);
        return;
    }
    // Mirror the public clock's tilted orbit (docs/world-presentation.md#sun-path).
    // Only the server's latest sample moves the light, including on pause or reconnect.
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
    const float SunIntensity = 1.2f * FMath::Max(0.0, Height);
    Sun->SetIntensity(SunIntensity);
    // In daylight, use UE's ordinary height falloff to keep the blue sky overhead.
    // At night the same far backdrop also supplies the sky above the horizon.
    Horizon->SetFogHeightFalloff(0.2f * FMath::Min(SunIntensity, 1.0f));
    const float Day = FMath::Clamp<float>(Height * 3, 0, 1);
    UpdateWaterDaylight(Day);
    // Moonless sky fill keeps the painted river and thin leaves legible. It
    // illuminates materials independently of the distant sky shown to the player.
    Ambient->SetLightColor(FMath::Lerp(FLinearColor(.30f,.44f,.65f), FLinearColor(.58f,.62f,.62f), Day));
    Ambient->SetIntensity(FMath::Lerp(.40f, 1.f, Day));
    const float Twilight = FMath::SmoothStep(-.12f, 0.f, float(Height)) * (1-float(FMath::SmoothStep(0., .35, Height)));
    const auto Haze = FMath::Lerp(FLinearColor(.003f,.006f,.015f), FLinearColor(.23f,.34f,.5f), Day);
    Horizon->SetFogInscatteringColor(FMath::Lerp(Haze, FLinearColor(.43f,.26f,.23f), Twilight));
    Sun->SetLightColor(FMath::Lerp(FLinearColor(1.f,.81f,.48f), FLinearColor(1.f,.57f,.28f), Twilight));
}

void AOpenLegendScene::UpdateWaterDaylight(float Daylight)
{
    if (WaterDaylight == Daylight) return;
    WaterDaylight = Daylight;
    if (auto* Paint = WaterPaint.Get())
        Paint->SetScalarParameterValue(TEXT("WaterDaylight"), Daylight);
}

void AOpenLegendScene::BuildPublicScene(const FObject& NewMap)
{
    ClearGeometry();
    if (!LoadPublicGeometry(NewMap))
        ClearGeometry();
    else
        bHasGeometry = true;
    Map = NewMap;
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
        if (!ReadyBody(Entry.Value.Mesh.Get(), Entry.Value.Art))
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
    const auto JoinIfCoincident = [&](int32 I, int32 J)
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
        if (Lowest <= 2 * SeamEpsilon && Highest >= -2 * SeamEpsilon)
        {
            A.SeamCandidates.Add(J);
            B.SeamCandidates.Add(I);
        }
    };

    // Authored supports can span arbitrary parts of the finite scene.
    for (int32 I = 0; I < AuthoredCount; ++I)
        for (int32 J = I + 1; J < Surfaces.Num(); ++J)
            JoinIfCoincident(I, J);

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
                JoinIfCoincident(*Earlier, I);
        EarlierTiles.Add(Tile, I);
    }
}

bool AOpenLegendScene::LoadPublicGeometry(const FObject& NewMap)
{
    const auto Layout = Object(NewMap, TEXT("spatial"));
    const auto& Authored = Array(Layout, TEXT("surfaces"));
    const auto& Tiles = Array(NewMap, TEXT("tiles"));
    double Width, Depth, Revision;
    // These match the admitted geometry release's finite map dimensions and layout version.
    if (String(Layout, TEXT("disclosure")) != TEXT("public") || NumberOr(Layout, TEXT("version"), 0) != 1
        || !Number(Layout, TEXT("revision"), Revision) || Revision < 0
        || !Number(NewMap, TEXT("width"), Width) || Width < 2 || Width > 128
        || !Number(NewMap, TEXT("height"), Depth) || Depth < 2 || Depth > 128
        || FMath::FloorToDouble(Width) != Width || FMath::FloorToDouble(Depth) != Depth
        || Tiles.Num() != Depth || Authored.IsEmpty() || Authored.Num() > 32) return false;
    MapWidth = static_cast<int32>(Width);
    MapHeight = static_cast<int32>(Depth);
    // Place the backdrop beyond the full public map and the third-person camera.
    Horizon->SetStartDistance(100.0f * (MapWidth + MapHeight + 10));
    WalkableTiles.Reserve(MapWidth * MapHeight);

    for (const auto& Entry : Authored)
    {
        const auto RecordValue = Record(Entry);
        FSurface Surface{};
        Surface.Id = String(RecordValue, TEXT("id"));
        Surface.bTerrain = Bool(RecordValue, TEXT("terrain"));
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
        FVector Top[] = {{Surface.MinX, 0, Surface.MinZ}, {Surface.MaxX, 0, Surface.MinZ},
            {Surface.MaxX, 0, Surface.MaxZ}, {Surface.MinX, 0, Surface.MaxZ}};
        FVector Bottom[4];
        for (int32 I = 0; I < 4; ++I)
        {
            Top[I].Y = Surface.HeightAt(Top[I]);
            Bottom[I] = Top[I];
            Bottom[I].Y = bSolidBase ? Base : Top[I].Y - Thickness;
            if (Bottom[I].Y > Top[I].Y) return false;
        }
        UPrimitiveComponent* Shape = nullptr;
        auto* Paint = Surface.bTerrain ? nullptr : StructureMaterial(TEXT("surface"), RecordValue);
        if (BoxShape && Surface.SlopeX == 0 && Surface.SlopeZ == 0 && Top[0].Y > Bottom[0].Y)
        {
            // Level slabs share the cube's collision resource. A sloped support
            // uses its own convex hull so it keeps the actual walkable plane.
            const FVector Min = Bottom[0], Max = Top[2];
            Shape = Box(ToScene((Min + Max) / 2), ToScene(Max - Min).GetAbs(), true, true, Paint);
        }
        else
        {
            Shape = Prism(Top, Bottom, true, true, Paint);
        }
        if (Surface.bTerrain) ProtectGround(Shape);
        SetSoundBarrier(Shape, Surface.Id, RecordValue);
        AddSurface(MoveTemp(Surface), Shape);
    }

    int32 Pieces = 0;
    auto AddBox = [&](const FString& Id, const FObject& Bounds, bool bMovement, bool bSight,
        UMaterialInterface* Paint, const FObject& Blocker)
    {
        FVector Min, Max;
        if (++Pieces > 256 || !Point(Object(Bounds, TEXT("min")), Min)
            || !Point(Object(Bounds, TEXT("max")), Max)
            || Min.X >= Max.X || Min.Y >= Max.Y || Min.Z >= Max.Z)
            return false;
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
            double Thickness;
            const auto& Corners = Array(Panel, TEXT("corners"));
            if (++Pieces > 256 || Corners.Num() != 4 || !Number(Panel, TEXT("thickness"), Thickness)
                || Thickness <= 0)
                return false;
            FVector Top[4], Bottom[4];
            for (int32 I = 0; I < 4; ++I)
                if (!Point(Record(Corners[I]), Top[I])) return false;
            const FVector Normal = FVector::CrossProduct(Top[1] - Top[0], Top[3] - Top[0]).GetSafeNormal();
            if (Normal.IsNearlyZero()) return false;
            for (int32 I = 0; I < 4; ++I)
                Bottom[I] = Top[I] - Normal * Thickness;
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
    struct FWaterStyle { FColor Ripples[4]; FColor Bank[2]; };
    TMap<FString, FWaterStyle> WaterStyles;
    TArray<FColor> Pixels, Water;
    if (TerrainMaterial)
    {
        Pixels.SetNumUninitialized(MapWidth * MapHeight);
        for (const auto& Entry : Definitions->Values)
        {
            const auto Presentation = Object(Record(Entry.Value), TEXT("presentation"));
            const FString Hex = String(Presentation, TEXT("color"));
            FColor Color = Hex.StartsWith(TEXT("#")) ? FColor::FromHex(Hex) : FColor::Silver;
            const FString Style = String(Presentation, TEXT("style"));
            Color.A = Style == TEXT("earth") ? 128 : Style == TEXT("ground") ? 0 : 255;
            const FString Id(Entry.Key.ToView());
            Palette.Add(Id, Color);
            if (bUseArt && Style == TEXT("liquid"))
            {
                auto& Paint = WaterStyles.Add(Id);
                const auto Copy = [&](const TCHAR* Key, TArrayView<FColor> Dest)
                {
                    const auto& Colors = Array(Presentation, Key);
                    for (int32 N = 0; N < Dest.Num(); ++N)
                    {
                        const FString HexValue = Colors.IsEmpty() ? FString() : Colors[N % Colors.Num()]->AsString();
                        Dest[N] = HexValue.StartsWith(TEXT("#")) ? FColor::FromHex(HexValue) : Color;
                    }
                };
                Copy(TEXT("patternColors"), MakeArrayView(Paint.Ripples));
                Copy(TEXT("bankColors"), MakeArrayView(Paint.Bank));
            }
        }
    }
    // Four public colour samples per tile give both the river and its adjoining
    // banks their authored paint without a full-resolution per-map texture.
    if (!WaterStyles.IsEmpty()) Water.Init(FColor::Transparent, MapWidth * MapHeight * 4);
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
            WalkableTiles.Add(bWalkable);
            if (!Pixels.IsEmpty()) Pixels[X * MapHeight + Z] = Palette.FindChecked(TerrainId);
            if (!Water.IsEmpty())
            {
                const int32 At = 4 * (X * MapHeight + Z);
                if (const auto* Style = WaterStyles.Find(TerrainId))
                {
                    for (int32 N = 0; N < 4; ++N) Water[At + N] = Style->Ripples[N];
                    Water[At].A = 255;
                }
                else if (X > 0)
                {
                    if (const auto* Left = WaterStyles.Find(Row[X-1]->AsString()))
                    {
                        Water[At] = Left->Bank[0];
                        Water[At].A = 128;
                        Water[At + 1] = Left->Bank[1];
                    }
                }
            }
            const auto Solid = Object(Terrain, TEXT("solid"));
            if (!Solid) continue;

            double Height;
            if (++Pieces > 256 || !Number(Solid, TEXT("height"), Height) || Height <= 0)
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
            auto* Shape = Box(ToScene(FVector(X, (Low + High) / 2, Z)),
                FVector(100, 100, (High - Low) * 100), bMovement, Bool(Solid, TEXT("sight")),
                StructureMaterial(TEXT("terrainSolid"), Solid));
            if (!Shape) return false;
            FString Id = FString::Printf(TEXT("terrain-solid:%d:%d"), X, Z);
            ProtectGround(Shape);
            SetSoundBarrier(Shape, Id, Solid);
            if (bMovement)
            {
                if (SupportIds.Contains(Id)) return false;
                AddSurface({MoveTemp(Id), X - 0.5, X + 0.5, Z - 0.5, Z + 0.5, High, 0, 0, false, {}}, Shape);
            }
        }
    }
    if (!Pixels.IsEmpty()) ApplyTerrainColors(Pixels, Water);
    IndexSupportSeams(Authored.Num());
    return true;
}

UMaterialInterface* AOpenLegendScene::StructureMaterial(const TCHAR* MaterialRole, const FObject& Definition)
{
    if (!TerrainMaterial) return nullptr;
    const auto* Authored = bUseArt
        ? StructureColors.Find(FString(MaterialRole) + TEXT(":") + String(Definition, TEXT("material"))) : nullptr;
    return SolidMaterial(Authored ? *Authored : FColor(128, 128, 128));
}

UMaterialInterface* AOpenLegendScene::SolidMaterial(FColor Color)
{
    auto& Paint = SolidPaints.FindOrAdd(Color);
    if (!Paint)
    {
        auto* Instance = UMaterialInstanceDynamic::Create(TerrainMaterial, this);
        Instance->SetVectorParameterValue(TEXT("SurfaceTint"), FLinearColor(Color));
        Paint = Instance;
    }
    return Paint;
}

void AOpenLegendScene::ApplyTerrainColors(const TArray<FColor>& Pixels, const TArray<FColor>& Water)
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
    auto* Texture = Upload(Pixels, MapHeight, TF_Nearest);
    if (!Texture) return;
    auto* Ground = UMaterialInstanceDynamic::Create(TerrainMaterial, this);
    Ground->SetTextureParameterValue(TEXT("TileColors"), Texture);
    if (!Water.IsEmpty())
    {
        Ground->SetTextureParameterValue(TEXT("WaterDetails"), Upload(Water, MapHeight * 4, TF_Nearest));
        Ground->SetScalarParameterValue(TEXT("PaintWater"), 1.f);
        Ground->SetScalarParameterValue(TEXT("WaterDaylight"), WaterDaylight);
        WaterPaint = Ground;
    }
    Ground->SetScalarParameterValue(TEXT("MapWidth"), MapWidth);
    Ground->SetScalarParameterValue(TEXT("MapHeight"), MapHeight);
    Ground->SetScalarParameterValue(TEXT("PaintGround"), bUseArt ? 1 : 0);
    Ground->SetVectorParameterValue(TEXT("TileScale"),
        FLinearColor(1.0f / (100 * MapHeight), -1.0f / (100 * MapWidth), 0, 0));
    for (const auto& Surface : Surfaces)
        if (Surface.bTerrain && Surface.Mesh.IsValid()) Surface.Mesh->SetMaterial(0, Ground);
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
    }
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
    if (bSceneryStill != bStill)
    {
        bSceneryStill = bStill;
        for (const auto& Shape : Scenery)
            if (auto* Mesh = Cast<UStaticMeshComponent>(Shape.Get())) Mesh->SetEvaluateWorldPositionOffset(!bSceneryStill);
    }
    UpdateDaylight(Clock);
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
    const auto NewMap = Object(View, TEXT("map"));
    if (bReleaseChanged || NewMap != Map)
    {
        if (!bReleaseChanged && bHasGeometry && SamePublicMap(NewMap, Map)) Map = NewMap;
        else
        {
            BuildPublicScene(NewMap);
            RefreshScenery();
        }
    }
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
        SetActorTickEnabled(false);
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
        if (auto* Mesh = Contact.Mesh.Get())
        {
            const bool bSizeChanged = bNew || Width != Contact.Width || Height != Contact.Height;
            if (bSizeChanged) SetSize(*Mesh, Width, Height);
            const bool bArtChanged = UpdateArt(Contact.Art, *Mesh, Source, Height);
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
        else if (VisibleFires.Remove(Id)) bFiresChanged = true;
        Contact.Foot = Foot;
        Contact.FootMeasuredAt = MeasuredAt;
        Contact.SupportSurfaceId = MoveTemp(SupportSurfaceId);
        Contact.Heading = Heading;
        Contact.Width = Width;
        Contact.Height = Height;
        UpdateCombatPose(Id, Contact, Source);
        ApplyCombatAnimation(Contact);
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
        if (auto* Mesh = It.Value().Mesh.Get())
        {
            PickableContacts.Remove(Mesh);
            Mesh->DestroyComponent();
        }
        if (It.Value().WalkBlocker.IsValid()) It.Value().WalkBlocker->DestroyComponent();
        It.RemoveCurrent();
    }
    if (bFiresChanged || (VisibleFires.Num() > 8 && !Viewer.Equals(LastLightViewer, 0.2))) RefreshFireLights(Viewer);
}

void AOpenLegendScene::UpdateWalkBlocker(FContact& Contact, const FObject& Row, const FVector& Foot,
    double Heading, double Width, double Height)
{
    const FString Kind = String(Row, TEXT("kind"));
    auto* Shape = Contact.WalkBlocker.Get();
    if ((Kind != TEXT("actor") && Kind != TEXT("animal")) || !String(Row, TEXT("bodyState")).IsEmpty())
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
    EMotionGait Gait = EMotionGait::Idle;
    if (bMoved)
    {
        const double Dt = bHasLastOwnFoot ? FMath::Max(Now - LastOwnMoveTime, 1e-3) : 0.05;
        const double SpeedMps = bHasLastOwnFoot ? FVector::Dist(LastOwnFoot, Foot) / Dt : 2.0;
        Gait = SpeedMps >= 3.2 ? EMotionGait::Run : EMotionGait::Walk;
    }
    LastOwnFoot = Foot;
    LastOwnMoveTime = Now;
    bHasLastOwnFoot = true;
    if (bMoved || !OwnBody->GetComponentRotation().Equals(Rotation))
        PlaceBody(*OwnBody, OwnArt, Foot, OwnHeight, Yaw);
    else if (!OwnArt.Parts.IsEmpty())
        PlaceBodyArt(OwnArt, SceneFoot, Yaw);
    AnimateBodyGait(OwnArt, Gait);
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
    // A bounded outline on the current support. This only queries public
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
        const double Distance = FMath::Min(Facts->Radius, Surface->DistanceToEdge(Facts->Foot, Dir));
        FVector End = Facts->Foot + FVector(Dir.X, 0, Dir.Y) * Distance;
        End.Y = Surface->HeightAt(End);
        FHitResult Hit;
        if (GetWorld()->LineTraceSingleByChannel(Hit, Eye,
            ToScene(End + FVector(0, Facts->ReferenceHeight, 0)), PublicSight))
        {
            End = FMath::Lerp(Facts->Foot, End, double(Hit.Time));
            End.Y = Surface->HeightAt(End);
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
        && WalkableTiles[Z * MapWidth + X];
}

bool AOpenLegendScene::IsWalkable(const FSurface& Surface, const FVector& P) const
{
    return !Surface.bTerrain || (P.X >= -SeamEpsilon && P.X <= MapWidth - 1 + SeamEpsilon
        && P.Z >= -SeamEpsilon && P.Z <= MapHeight - 1 + SeamEpsilon
        && TileWalkable(FMath::RoundToInt(P.X), FMath::RoundToInt(P.Z)));
}

double AOpenLegendScene::TerrainTravelFraction(const FVector& From, const FVector& To) const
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
    int32 X = FMath::RoundToInt(From.X), Z = FMath::RoundToInt(From.Z);
    const int32 SX = Delta.X >= 0 ? 1 : -1, SZ = Delta.Z >= 0 ? 1 : -1;
    const double Never = TNumericLimits<double>::Max();
    while (true)
    {
        const double TX = Delta.X == 0 ? Never : (X + 0.5 * SX - From.X) / Delta.X;
        const double TZ = Delta.Z == 0 ? Never : (Z + 0.5 * SZ - From.Z) / Delta.Z;
        const double Crossing = FMath::Min(TX, TZ);
        if (Crossing > Edge) return Edge;
        if ((TX <= TZ && !TileWalkable(X + SX, Z))
            || (TZ <= TX && !TileWalkable(X, Z + SZ))
            || (TX == TZ && !TileWalkable(X + SX, Z + SZ)))
            return FMath::Max(0.0, Crossing - SeamEpsilon / Delta.Size());
        if (TX <= TZ) X += SX;
        if (TZ <= TX) Z += SZ;
    }
}

bool AOpenLegendScene::SweepLeg(const FSurface& Surface, FVector& Foot, const FVector& Next,
    double Diameter, double Height, bool bPreviewContacts) const
{
    const double Radius = Diameter * 50;
    const double HalfHeight = Height * 50;
    const FVector Center(0, 0, HalfHeight);
    const auto Shape = FCollisionShape::MakeCapsule(Radius + WalkSkinCm,
        FMath::Max(Radius, HalfHeight) + WalkSkinCm);
    const FVector Delta = ToScene(Next - Foot);
    const double ContactTolerance = SupportContactTolerance
        + Diameter * 0.5 * FVector2D(Surface.SlopeX, Surface.SlopeZ).Size();
    FCollisionQueryParams Query;
    Query.AddIgnoredComponent(Surface.Mesh);
    FCollisionResponseParams Responses;
    // Confirmed playback uses Rust's accepted endpoints. Only speculative
    // steering needs to stop at the current public contact positions.
    if (!bPreviewContacts) Responses.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
    const int32 PossibleHits = Geometry.Num() + (bPreviewContacts ? Contacts.Num() : 0);
    for (int32 Attempt = 0; Attempt <= PossibleHits; ++Attempt)
    {
        FHitResult Hit;
        if (!GetWorld()->SweepSingleByChannel(Hit, ToScene(Foot) + Center,
            ToScene(Next) + Center, FQuat::Identity, Movement, Shape, Query, Responses))
        {
            Foot = Next;
            return true;
        }
        const int32* Touched = PickableSupports.Find(Hit.GetComponent());
        if (Touched)
        {
            const FSurface& Neighbour = Surfaces[*Touched];
            const auto Above = [&](const FVector& P)
            {
                const FVector Nearest(FMath::Clamp(P.X, Neighbour.MinX, Neighbour.MaxX), P.Y,
                    FMath::Clamp(P.Z, Neighbour.MinZ, Neighbour.MaxZ));
                return P.Y + ContactTolerance >= Neighbour.HeightAt(Nearest);
            };
            const auto AtEdges = [&](double A, double B, double Min, double Max)
            {
                if (A == B) return true;
                for (const double Edge : {Min, Max})
                {
                    const double Alpha = (Edge - A) / (B - A);
                    if (Alpha > 0 && Alpha < 1 && !Above(FMath::Lerp(Foot, Next, Alpha))) return false;
                }
                return true;
            };
            if (Above(Foot) && Above(Next) && AtEdges(Foot.X, Next.X, Neighbour.MinX, Neighbour.MaxX)
                && AtEdges(Foot.Z, Next.Z, Neighbour.MinZ, Neighbour.MaxZ))
            {
                Query.AddIgnoredComponent(Neighbour.Mesh);
                continue;
            }
        }
        // Each movement component on this scene is one convex piece. Its
        // separating plane is safe to ignore for this outward or tangent leg
        // only if the entire move keeps at least half the capsule clearance.
        if (Hit.Time == 0 && Hit.GetActor() == this && Hit.GetComponent() && !Hit.Normal.IsNearlyZero())
        {
            const double Inward = -FVector::DotProduct(Delta, Hit.Normal);
            if (Inward <= SeamEpsilon * Delta.Size()
                && Hit.PenetrationDepth + FMath::Max(0.0, Inward) < WalkSkinCm * 0.5)
            {
                Query.AddIgnoredComponent(Hit.GetComponent());
                continue;
            }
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

bool AOpenLegendScene::ConstrainStep(FVector& Foot, FString& Support, const FVector2D& Dir,
    double Metres, double Diameter, double Height, double MaxSlope, bool bPreviewContacts) const
{
    const int32* Index = SupportIds.Find(Support);
    if (!bHasGeometry || !Index || Dir.IsNearlyZero() || Dir.ContainsNaN()
        || !FMath::IsFinite(Metres) || Metres <= 0 || Diameter <= 0 || Height <= 0 || MaxSlope < 0)
        return false;
    const double Limit = MaxSlope * MaxSlope;
    const auto Eligible = [&](const FSurface& S, const FVector& At)
    {
        return S.Contains(At) && IsWalkable(S, At)
            && FMath::Square(S.SlopeX) + FMath::Square(S.SlopeZ) <= Limit
            && FMath::Abs(At.Y - S.HeightAt(At)) <= SeamEpsilon;
    };
    const FSurface* Surface = &Surfaces[*Index];
    // Every successful transition moves into another finite patch. Never find
    // a new floor solely by testing which one is above or below the camera.
    for (int32 Leg = 0; Leg < Surfaces.Num() && Eligible(*Surface, Foot); ++Leg)
    {
        const double Rise = Surface->SlopeX * Dir.X + Surface->SlopeZ * Dir.Y;
        const double AlongPlane = FMath::Sqrt(1 + Rise * Rise);
        const double Requested = Metres / AlongPlane;
        const double Edge = Surface->DistanceToEdge(Foot, Dir);
        double Step = FMath::Min(Requested, Edge);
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
                const double Offset = NextSupport.HeightAt(Foot) - Foot.Y;
                const double Crossing = FMath::Abs(Offset) <= SeamEpsilon ? 0.0 : -Offset / Gain;
                if (Crossing >= 0 && Crossing < Edge && Crossing <= Step)
                {
                    const FVector At = PointAt(Crossing);
                    if (NextSupport.Contains(At) && NextSupport.DistanceToEdge(At, Dir) > SeamEpsilon)
                        Seam = Crossing;
                }
            }
            if (Seam > Step || Seam >= Requested
                || (Seam == Step && Candidate != INDEX_NONE && Neighbour >= Candidate)) continue;
            const FVector At = PointAt(Seam);
            if (!Eligible(NextSupport, At) || NextSupport.DistanceToEdge(At, Dir) <= SeamEpsilon) continue;
            Candidate = Neighbour;
            Step = Seam;
        }
        FVector Next = PointAt(Step);
        const double Clear = Surface->bTerrain && Step > 0 ? TerrainTravelFraction(Foot, Next) : 1;
        if (Clear <= 0) return false;
        if (Clear < 1) Next = FMath::Lerp(Foot, Next, Clear);
        if (Step > 0 && !SweepLeg(*Surface, Foot, Next, Diameter, Height, bPreviewContacts)) return false;
        if (Clear < 1) return false;
        if (Requested <= Step + SeamEpsilon) return true;

        if (Candidate == INDEX_NONE) return false;
        Metres -= Step * AlongPlane;
        Surface = &Surfaces[Candidate];
        Support = Surface->Id;
        Foot.Y = Surface->HeightAt(Foot);
    }
    return false;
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
    {
        FString Name = String(Entry.Value.Projection, TEXT("name"));
        if (Name.IsEmpty()) Name = String(Entry.Value.Projection, TEXT("description"));
        Choices.Emplace(Entry.Key, MoveTemp(Name));
    }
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

    // Warm front-3/4 hearth bounce placed at chest/eye height (far enough from grass to avoid
    // overexposed ground circles and softly specular-damped to prevent jawline highlight streaks).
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
    // Place all 3 extra characters across the open central-right meadow (-Y from Mike) so ZERO boulders,
    // berry bushes, logs, or signposts stand in front of or overlap any character's feet or arms.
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
            // Zero-stencil CustomDepth lets crowd actors occlude background contact reveals naturally.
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
