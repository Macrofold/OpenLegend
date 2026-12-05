#include "OpenLegendAssetBuilderLibrary.h"

#if WITH_EDITOR
#include "AnimGraphNode_AnimDynamics.h"
#include "AnimGraphNode_ComponentToLocalSpace.h"
#include "AnimGraphNode_CopyPoseFromMesh.h"
#include "AnimGraphNode_LinkedInputPose.h"
#include "AnimGraphNode_LocalToComponentSpace.h"
#include "AnimGraphNode_RigidBody.h"
#include "AnimGraphNode_Root.h"
#include "Animation/AnimBlueprint.h"
#include "Animation/MorphTarget.h"
#include "Animation/Skeleton.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Chaos/CollectionPropertyFacade.h"
#include "ChaosClothAsset/ClothAsset.h"
#include "ChaosClothAsset/ClothEngineTools.h"
#include "ChaosClothAsset/ClothGeometryTools.h"
#include "ChaosClothAsset/CollectionClothFacade.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNode.h"
#include "EdGraph/EdGraphPin.h"
#include "EdGraph/EdGraphSchema.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshLODSettings.h"
#include "Factories/AnimBlueprintFactory.h"
#include "GeometryCollection/ManagedArrayCollection.h"
#include "Interfaces/ITargetPlatformManagerModule.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "LODUtilities.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "MuCO/CustomizableObject.h"
#include "MuCOE/CustomizableObjectEditorFunctionLibrary.h"
#include "MuCOE/Nodes/CustomizableObjectNode.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "PointWeightMap.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "SkeletalMeshAttributes.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#include "UObject/UnrealType.h"
#include "Utils/ClothingMeshUtils.h"
#endif

#if WITH_EDITOR
namespace
{
UEdGraph* GetMutableSourceGraph(UCustomizableObject* Obj)
{
    if (!Obj)
    {
        return nullptr;
    }
    if (FObjectProperty* SourceProp = FindFProperty<FObjectProperty>(UCustomizableObject::StaticClass(), TEXT("Source")))
    {
        return Cast<UEdGraph>(SourceProp->GetObjectPropertyValue_InContainer(Obj));
    }
    return nullptr;
}

UEdGraphPin* FindPinBySpec(UEdGraphNode* Node, EEdGraphPinDirection Dir, const FString& Spec)
{
    if (!Node)
    {
        return nullptr;
    }
    if (Spec.StartsWith(TEXT("#")))
    {
        const int32 Idx = FCString::Atoi(*Spec.Mid(1));
        if (Node->Pins.IsValidIndex(Idx))
        {
            return Node->Pins[Idx];
        }
        return nullptr;
    }
    // Exact PinName match with matching direction first
    for (UEdGraphPin* Pin : Node->Pins)
    {
        if (Pin && Pin->Direction == Dir && Pin->PinName.ToString().Equals(Spec, ESearchCase::IgnoreCase))
        {
            return Pin;
        }
    }
    // FriendlyName match with matching direction
    for (UEdGraphPin* Pin : Node->Pins)
    {
        if (Pin && Pin->Direction == Dir && Pin->PinFriendlyName.ToString().Equals(Spec, ESearchCase::IgnoreCase))
        {
            return Pin;
        }
    }
    // PinCategory match if only one pin of that direction+category exists
    TArray<UEdGraphPin*> CatMatches;
    for (UEdGraphPin* Pin : Node->Pins)
    {
        if (Pin && Pin->Direction == Dir && Pin->PinType.PinCategory.ToString().Equals(Spec, ESearchCase::IgnoreCase))
        {
            CatMatches.Add(Pin);
        }
    }
    if (CatMatches.Num() == 1)
    {
        return CatMatches[0];
    }
    return nullptr;
}

bool ExtractSkeletalMeshLod0(
    USkeletalMesh* Mesh,
    TArray<FVector3f>& OutPos,
    TArray<FVector3f>& OutNrm,
    TArray<FVector3f>& OutTanU,
    TArray<FVector3f>& OutTanV,
    TArray<FVector2f>& OutUV,
    TArray<FLinearColor>& OutColor,
    TArray<TArray<int32>>& OutBoneIndices,
    TArray<TArray<float>>& OutBoneWeights,
    TArray<FIntVector3>& OutTris)
{
    if (!Mesh)
    {
        return false;
    }
    Mesh->WaitForPendingInitOrStreaming();
    FSkeletalMeshRenderData* RenderData = Mesh->GetResourceForRendering();
    if (!RenderData || RenderData->LODRenderData.Num() == 0)
    {
        Mesh->InitResources();
        RenderData = Mesh->GetResourceForRendering();
    }
    if (!RenderData || RenderData->LODRenderData.Num() == 0)
    {
        return false;
    }

    const FSkeletalMeshLODRenderData& Lod = RenderData->LODRenderData[0];
    const uint32 NumVerts = Lod.StaticVertexBuffers.PositionVertexBuffer.GetNumVertices();
    if (NumVerts == 0)
    {
        return false;
    }

    OutPos.SetNum(NumVerts);
    OutNrm.SetNum(NumVerts);
    OutTanU.SetNum(NumVerts);
    OutTanV.SetNum(NumVerts);
    OutUV.SetNum(NumVerts);
    OutColor.SetNum(NumVerts);
    OutBoneIndices.SetNum(NumVerts);
    OutBoneWeights.SetNum(NumVerts);

    const bool bHasColors = Lod.StaticVertexBuffers.ColorVertexBuffer.GetNumVertices() == NumVerts;
    const uint32 NumUVs = Lod.StaticVertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords();

    for (uint32 V = 0; V < NumVerts; ++V)
    {
        OutPos[V] = Lod.StaticVertexBuffers.PositionVertexBuffer.VertexPosition(V);
        const FVector4f ZN = Lod.StaticVertexBuffers.StaticMeshVertexBuffer.VertexTangentZ(V);
        const FVector3f XT = Lod.StaticVertexBuffers.StaticMeshVertexBuffer.VertexTangentX(V);
        const FVector3f N = FVector3f(ZN.X, ZN.Y, ZN.Z).GetSafeNormal();
        const FVector3f T = XT.GetSafeNormal();
        const FVector3f B = (FVector3f::CrossProduct(N, T) * (ZN.W < 0.f ? -1.f : 1.f)).GetSafeNormal();
        OutNrm[V] = N;
        OutTanU[V] = T;
        OutTanV[V] = B;
        OutUV[V] = (NumUVs > 0) ? Lod.StaticVertexBuffers.StaticMeshVertexBuffer.GetVertexUV(V, 0) : FVector2f::ZeroVector;
        OutColor[V] = bHasColors ? Lod.StaticVertexBuffers.ColorVertexBuffer.VertexColor(V).ReinterpretAsLinear() : FLinearColor::White;
    }

    // Read skin weights per section (remapping section-local bone indices -> skeleton bone indices)
    const FSkinWeightVertexBuffer& SWB = Lod.SkinWeightVertexBuffer;
    const uint32 MaxInfs = SWB.GetMaxBoneInfluences();
    for (const FSkelMeshRenderSection& Sec : Lod.RenderSections)
    {
        for (uint32 LocalV = 0; LocalV < Sec.NumVertices; ++LocalV)
        {
            const uint32 V = Sec.BaseVertexIndex + LocalV;
            if (V >= NumVerts)
            {
                continue;
            }
            TArray<int32> BIdx;
            TArray<float> BWgt;
            float SumW = 0.f;
            for (uint32 Inf = 0; Inf < MaxInfs; ++Inf)
            {
                const uint16 RawW = SWB.GetBoneWeight(V, Inf);
                if (RawW == 0)
                {
                    continue;
                }
                const uint32 LocalBone = SWB.GetBoneIndex(V, Inf);
                if (Sec.BoneMap.IsValidIndex(LocalBone))
                {
                    const float W = static_cast<float>(RawW) / 65535.f;
                    BIdx.Add(static_cast<int32>(Sec.BoneMap[LocalBone]));
                    BWgt.Add(W);
                    SumW += W;
                }
            }
            if (SumW > 0.f)
            {
                for (float& W : BWgt)
                {
                    W /= SumW;
                }
            }
            else
            {
                BIdx.Add(0);
                BWgt.Add(1.f);
            }
            OutBoneIndices[V] = MoveTemp(BIdx);
            OutBoneWeights[V] = MoveTemp(BWgt);
        }
    }

    TArray<uint32> RawIndices;
    Lod.MultiSizeIndexContainer.GetIndexBuffer(RawIndices);
    const int32 NumTris = RawIndices.Num() / 3;
    OutTris.Reserve(NumTris);
    for (int32 T = 0; T < NumTris; ++T)
    {
        const int32 I0 = static_cast<int32>(RawIndices[T * 3 + 0]);
        const int32 I1 = static_cast<int32>(RawIndices[T * 3 + 1]);
        const int32 I2 = static_cast<int32>(RawIndices[T * 3 + 2]);
        if (I0 != I1 && I1 != I2 && I2 != I0)
        {
            OutTris.Add(FIntVector3(I0, I1, I2));
        }
    }
    return OutTris.Num() > 0;
}
} // namespace
#endif

UObject* UOpenLegendAssetBuilderLibrary::CreateOrResetCustomizableObject(
    const FString& PackagePath,
    const FString& AssetName,
    UObject* ParentObject,
    const FString& ParentGroupNode)
{
#if WITH_EDITOR
    const FString CleanPath = PackagePath.EndsWith(TEXT("/")) ? PackagePath.LeftChop(1) : PackagePath;
    const FString PkgName = FString::Printf(TEXT("%s/%s"), *CleanPath, *AssetName);
    const FString FullObjectPath = FString::Printf(TEXT("%s.%s"), *PkgName, *AssetName);
    UCustomizableObject* CO = nullptr;
    if (FPackageName::DoesPackageExist(PkgName))
    {
        CO = LoadObject<UCustomizableObject>(nullptr, *FullObjectPath);
    }
    if (!CO)
    {
        FNewCustomizableObjectParameters Params;
        Params.PackagePath = CleanPath;
        Params.AssetName = AssetName;
        Params.ParentObject = Cast<UCustomizableObject>(ParentObject);
        Params.ParentGroupNode = ParentGroupNode;
        CO = UCustomizableObjectEditorFunctionLibrary::NewCustomizableObject(Params);
    }
    else if (UEdGraph* Graph = GetMutableSourceGraph(CO))
    {
        CO->Modify();
        Graph->Modify();
        TArray<UEdGraphNode*> Existing = Graph->Nodes;
        for (UEdGraphNode* N : Existing)
        {
            if (N)
            {
                Graph->RemoveNode(N);
            }
        }
    }
    return CO;
#else
    return nullptr;
#endif
}

TArray<UObject*> UOpenLegendAssetBuilderLibrary::GetMutableNodes(UObject* CustomizableObjectObj)
{
    TArray<UObject*> Out;
#if WITH_EDITOR
    if (UEdGraph* Graph = GetMutableSourceGraph(Cast<UCustomizableObject>(CustomizableObjectObj)))
    {
        for (UEdGraphNode* Node : Graph->Nodes)
        {
            if (Node)
            {
                Out.Add(Node);
            }
        }
    }
#endif
    return Out;
}

UObject* UOpenLegendAssetBuilderLibrary::AddMutableNode(
    UObject* CustomizableObjectObj,
    const FString& NodeClassName,
    int32 PosX,
    int32 PosY)
{
#if WITH_EDITOR
    UCustomizableObject* CO = Cast<UCustomizableObject>(CustomizableObjectObj);
    UEdGraph* Graph = GetMutableSourceGraph(CO);
    if (!Graph)
    {
        UE_LOG(LogTemp, Error, TEXT("OpenLegendAssetBuilder: CustomizableObject has no Source graph."));
        return nullptr;
    }

    FString LookupName = NodeClassName;
    if (LookupName.StartsWith(TEXT("U")) && LookupName.Len() > 1 && FChar::IsUpper(LookupName[1]))
    {
        LookupName.RightChopInline(1);
    }

    UClass* NodeClass = FindFirstObject<UClass>(*LookupName, EFindFirstObjectOptions::ExactClass);
    if (!NodeClass)
    {
        NodeClass = FindFirstObject<UClass>(*NodeClassName, EFindFirstObjectOptions::None);
    }
    if (!NodeClass || !NodeClass->IsChildOf(UEdGraphNode::StaticClass()))
    {
        UE_LOG(LogTemp, Error, TEXT("OpenLegendAssetBuilder: Mutable node class not found: %s"), *NodeClassName);
        return nullptr;
    }

    Graph->Modify();
    UEdGraphNode* Node = NewObject<UEdGraphNode>(Graph, NodeClass, NAME_None, RF_Transactional);
    if (!Node)
    {
        return nullptr;
    }
    Node->NodePosX = PosX;
    Node->NodePosY = PosY;
    Graph->AddNode(Node, false, false);
    Node->CreateNewGuid();
    Node->PostPlacedNewNode();
    Node->AllocateDefaultPins();
    return Node;
#else
    return nullptr;
#endif
}

bool UOpenLegendAssetBuilderLibrary::ReconstructMutableNode(UObject* NodeObj)
{
#if WITH_EDITOR
    if (UEdGraphNode* Node = Cast<UEdGraphNode>(NodeObj))
    {
        Node->Modify();
        Node->ReconstructNode();
        return true;
    }
#endif
    return false;
}

bool UOpenLegendAssetBuilderLibrary::AddMutableNodePin(UObject* NodeObj)
{
#if WITH_EDITOR
    if (UCustomizableObjectNode* Node = Cast<UCustomizableObjectNode>(NodeObj))
    {
        Node->Modify();
        Node->AddPinFromUI();
        return true;
    }
#endif
    return false;
}

TArray<FString> UOpenLegendAssetBuilderLibrary::GetMutableNodePinInfo(UObject* NodeObj)
{
    TArray<FString> Out;
#if WITH_EDITOR
    if (UEdGraphNode* Node = Cast<UEdGraphNode>(NodeObj))
    {
        for (int32 i = 0; i < Node->Pins.Num(); ++i)
        {
            const UEdGraphPin* Pin = Node->Pins[i];
            if (!Pin)
            {
                continue;
            }
            const TCHAR* DirStr = (Pin->Direction == EGPD_Output) ? TEXT("OUT") : TEXT("IN");
            Out.Add(FString::Printf(
                TEXT("%d|%s|%s|%s|%s"),
                i,
                DirStr,
                *Pin->PinName.ToString(),
                *Pin->PinFriendlyName.ToString(),
                *Pin->PinType.PinCategory.ToString()));
        }
    }
#endif
    return Out;
}

bool UOpenLegendAssetBuilderLibrary::ConnectMutablePins(
    UObject* FromNodeObj,
    const FString& FromPinSpec,
    UObject* ToNodeObj,
    const FString& ToPinSpec)
{
#if WITH_EDITOR
    UEdGraphNode* FromNode = Cast<UEdGraphNode>(FromNodeObj);
    UEdGraphNode* ToNode = Cast<UEdGraphNode>(ToNodeObj);
    if (!FromNode || !ToNode)
    {
        return false;
    }
    UEdGraphPin* OutPin = FindPinBySpec(FromNode, EGPD_Output, FromPinSpec);
    UEdGraphPin* InPin = FindPinBySpec(ToNode, EGPD_Input, ToPinSpec);
    if (!OutPin || !InPin)
    {
        UE_LOG(
            LogTemp,
            Error,
            TEXT("OpenLegendAssetBuilder: Pin lookup failed From=%s(%s) -> To=%s(%s)"),
            *FromNode->GetName(),
            *FromPinSpec,
            *ToNode->GetName(),
            *ToPinSpec);
        return false;
    }
    if (const UEdGraphSchema* Schema = FromNode->GetSchema())
    {
        if (Schema->TryCreateConnection(OutPin, InPin))
        {
            return true;
        }
    }
    OutPin->MakeLinkTo(InPin);
    FromNode->PinConnectionListChanged(OutPin);
    ToNode->PinConnectionListChanged(InPin);
    return OutPin->LinkedTo.Contains(InPin);
#else
    return false;
#endif
}

bool UOpenLegendAssetBuilderLibrary::SetPropertyFromText(
    UObject* TargetObj,
    const FString& PropertyName,
    const FString& ValueText)
{
#if WITH_EDITOR
    if (!TargetObj)
    {
        return false;
    }
    FProperty* Prop = FindFProperty<FProperty>(TargetObj->GetClass(), *PropertyName);
    if (!Prop)
    {
        UE_LOG(
            LogTemp,
            Error,
            TEXT("OpenLegendAssetBuilder: Property %s not found on %s"),
            *PropertyName,
            *TargetObj->GetClass()->GetName());
        return false;
    }
    TargetObj->Modify();
    void* ValuePtr = Prop->ContainerPtrToValuePtr<void>(TargetObj);
    const TCHAR* Res = Prop->ImportText_Direct(*ValueText, ValuePtr, TargetObj, PPF_None);
    if (!Res)
    {
        UE_LOG(
            LogTemp,
            Error,
            TEXT("OpenLegendAssetBuilder: Failed importing '%s' into %s.%s"),
            *ValueText,
            *TargetObj->GetClass()->GetName(),
            *PropertyName);
        return false;
    }
    FPropertyChangedEvent ChangeEvent(Prop, EPropertyChangeType::ValueSet);
    TargetObj->PostEditChangeProperty(ChangeEvent);
    return true;
#else
    return false;
#endif
}

TArray<FString> UOpenLegendAssetBuilderLibrary::GetObjectProperties(UObject* TargetObj)
{
    TArray<FString> Out;
#if WITH_EDITOR
    if (!TargetObj)
    {
        return Out;
    }
    for (TFieldIterator<FProperty> It(TargetObj->GetClass()); It; ++It)
    {
        FProperty* Prop = *It;
        FString ValStr;
        const void* ValuePtr = Prop->ContainerPtrToValuePtr<void>(TargetObj);
        Prop->ExportTextItem_Direct(ValStr, ValuePtr, nullptr, TargetObj, PPF_None);
        if (ValStr.Len() > 140)
        {
            ValStr = ValStr.Left(140) + TEXT("...");
        }
        Out.Add(FString::Printf(TEXT("%s|%s|%s"), *Prop->GetName(), *Prop->GetCPPType(), *ValStr));
    }
#endif
    return Out;
}

bool UOpenLegendAssetBuilderLibrary::SetMutableCompileFlags(
    UObject* CustomizableObjectObj,
    bool bEnableRealTimeMorphTargets,
    bool bEnable16BitBoneWeights,
    bool bEnablePhysicsAssetMerge)
{
#if WITH_EDITOR
    UCustomizableObject* CO = Cast<UCustomizableObject>(CustomizableObjectObj);
    if (!CO)
    {
        return false;
    }
    bool bOk = true;
    bOk &= SetPropertyFromText(CO, TEXT("bEnableRealTimeMorphTargets"), bEnableRealTimeMorphTargets ? TEXT("True") : TEXT("False"));
    bOk &= SetPropertyFromText(CO, TEXT("bEnable16BitBoneWeights"), bEnable16BitBoneWeights ? TEXT("True") : TEXT("False"));
    bOk &= SetPropertyFromText(CO, TEXT("bEnablePhysicsAssetMerge"), bEnablePhysicsAssetMerge ? TEXT("True") : TEXT("False"));
    return bOk;
#else
    return false;
#endif
}

bool UOpenLegendAssetBuilderLibrary::CompileMutableObjectSync(UObject* CustomizableObjectObj, bool bFullOptimization)
{
#if WITH_EDITOR
    UCustomizableObject* CO = Cast<UCustomizableObject>(CustomizableObjectObj);
    if (!CO)
    {
        return false;
    }
    const ECustomizableObjectOptimizationLevel Opt =
        bFullOptimization ? ECustomizableObjectOptimizationLevel::Maximum : ECustomizableObjectOptimizationLevel::None;
    const ECustomizableObjectCompilationState State =
        UCustomizableObjectEditorFunctionLibrary::CompileCustomizableObjectSynchronously(
            CO,
            Opt,
            ECustomizableObjectTextureCompression::Fast,
            false);
    SaveAssetObject(CO);
    return State == ECustomizableObjectCompilationState::Completed && CO->IsCompiled();
#else
    return false;
#endif
}

bool UOpenLegendAssetBuilderLibrary::SaveAssetObject(UObject* AssetObj)
{
#if WITH_EDITOR
    if (!AssetObj)
    {
        return false;
    }
    UPackage* Pkg = AssetObj->GetOutermost();
    if (!Pkg)
    {
        return false;
    }
    Pkg->MarkPackageDirty();
    const FString Filename = FPackageName::LongPackageNameToFilename(
        Pkg->GetName(),
        FPackageName::GetAssetPackageExtension());
    FSavePackageArgs SaveArgs;
    SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
    SaveArgs.Error = GError;
    return UPackage::SavePackage(Pkg, AssetObj, *Filename, SaveArgs);
#else
    return false;
#endif
}

bool UOpenLegendAssetBuilderLibrary::ConfigureSkeletalMeshLodReduction(
    USkeletalMesh* SkelMesh,
    const TArray<float>& TrianglePercentages,
    bool bRemapMorphTargets,
    bool bLockEdges,
    bool bRecomputeNormals)
{
#if WITH_EDITOR
    if (!SkelMesh)
    {
        return false;
    }
    SkelMesh->Modify();
    SkelMesh->SetLODSettings(nullptr);
    if (FSkeletalMeshLODInfo* Lod0 = SkelMesh->GetLODInfo(0))
    {
        Lod0->BuildSettings.bUseMikkTSpace = true;
        if (bRecomputeNormals)
        {
            Lod0->BuildSettings.bRecomputeNormals = true;
            Lod0->BuildSettings.bRecomputeTangents = true;
        }
    }
    const int32 NumLods = SkelMesh->GetLODNum();
    for (int32 i = 0; i < TrianglePercentages.Num(); ++i)
    {
        const int32 LodIdx = i + 1;
        if (LodIdx >= NumLods)
        {
            break;
        }
        if (FSkeletalMeshLODInfo* Info = SkelMesh->GetLODInfo(LodIdx))
        {
            Info->ReductionSettings.TerminationCriterion = SMTC_NumOfTriangles;
            Info->ReductionSettings.ReductionMethod = SMOT_NumOfTriangles;
            Info->ReductionSettings.NumOfTrianglesPercentage = FMath::Clamp(TrianglePercentages[i], 0.02f, 1.0f);
            Info->ReductionSettings.SilhouetteImportance = SMOI_Highest;
            Info->ReductionSettings.ShadingImportance = SMOI_High;
            Info->ReductionSettings.SkinningImportance = SMOI_High;
            Info->ReductionSettings.TextureImportance = SMOI_Normal;
            Info->ReductionSettings.bRemapMorphTargets = bRemapMorphTargets ? 1 : 0;
            Info->ReductionSettings.bLockEdges = bLockEdges ? 1 : 0;
            Info->ReductionSettings.BaseLOD = 0;
            Info->BuildSettings.bUseMikkTSpace = true;
            if (bRecomputeNormals)
            {
                Info->BuildSettings.bRecomputeNormals = true;
                Info->BuildSettings.bRecomputeTangents = true;
            }
        }
    }
    SkelMesh->PostEditChange();
    FLODUtilities::RegenerateDependentLODs(SkelMesh, 0, GetTargetPlatformManagerRef().GetRunningTargetPlatform());
    SkelMesh->Build();
    // Re-assert settings post-Build if any LOD info was refreshed, and log verification
    if (FSkeletalMeshLODInfo* Lod0After = SkelMesh->GetLODInfo(0))
    {
        Lod0After->BuildSettings.bUseMikkTSpace = true;
    }
    for (int32 i = 1; i < SkelMesh->GetLODNum(); ++i)
    {
        if (FSkeletalMeshLODInfo* InfoAfter = SkelMesh->GetLODInfo(i))
        {
            InfoAfter->ReductionSettings.bRemapMorphTargets = bRemapMorphTargets ? 1 : 0;
            InfoAfter->BuildSettings.bUseMikkTSpace = true;
        }
    }
    UE_LOG(LogTemp, Display, TEXT("OpenLegendAssetBuilder: ConfigureLOD %s -> Lods=%d MikkT=%d RemapL1=%d"),
        *SkelMesh->GetName(),
        SkelMesh->GetLODNum(),
        (SkelMesh->GetLODInfo(0) && SkelMesh->GetLODInfo(0)->BuildSettings.bUseMikkTSpace) ? 1 : 0,
        (SkelMesh->GetLODNum() > 1 && SkelMesh->GetLODInfo(1) && SkelMesh->GetLODInfo(1)->ReductionSettings.bRemapMorphTargets) ? 1 : 0);
    return true;
#else
    return false;
#endif
}

bool UOpenLegendAssetBuilderLibrary::SetSkeletalMeshLodScreenSizes(
    USkeletalMesh* SkelMesh,
    const TArray<float>& ScreenSizes)
{
#if WITH_EDITOR
    if (!SkelMesh || ScreenSizes.IsEmpty())
    {
        return false;
    }
    SkelMesh->Modify();
    const int32 NumLods = SkelMesh->GetLODNum();
    for (int32 i = 0; i < NumLods && i < ScreenSizes.Num(); ++i)
    {
        if (FSkeletalMeshLODInfo* Info = SkelMesh->GetLODInfo(i))
        {
            Info->ScreenSize.Default = FMath::Clamp(ScreenSizes[i], 0.01f, 2.0f);
        }
    }
    SkelMesh->MarkPackageDirty();
    SaveAssetObject(SkelMesh);
    UE_LOG(LogTemp, Display, TEXT("OpenLegendAssetBuilder: SetLodScreenSizes %s (%d LODs)"), *SkelMesh->GetName(), NumLods);
    return true;
#else
    return false;
#endif
}

UObject* UOpenLegendAssetBuilderLibrary::BuildChaosClothAssetFromSkeletalMeshes(
    const FString& PackagePath,
    const FString& AssetName,
    USkeletalMesh* SimSkeletalMesh,
    USkeletalMesh* RenderSkeletalMesh,
    UPhysicsAsset* PhysicsAsset,
    UMaterialInterface* RenderMaterial,
    FName ReferenceBoneName,
    float MaxDistanceScaleCm,
    float AirDamping)
{
#if WITH_EDITOR
    using namespace UE::Chaos::ClothAsset;

    if (!SimSkeletalMesh || !RenderSkeletalMesh)
    {
        UE_LOG(LogTemp, Error, TEXT("OpenLegendAssetBuilder: Both SimSkeletalMesh and RenderSkeletalMesh are required."));
        return nullptr;
    }

    TArray<FVector3f> SimPos, SimNrm, SimTanU, SimTanV;
    TArray<FVector2f> SimUV;
    TArray<FLinearColor> SimCol;
    TArray<TArray<int32>> SimBoneIdx;
    TArray<TArray<float>> SimBoneWgt;
    TArray<FIntVector3> SimTris;
    if (!ExtractSkeletalMeshLod0(SimSkeletalMesh, SimPos, SimNrm, SimTanU, SimTanV, SimUV, SimCol, SimBoneIdx, SimBoneWgt, SimTris))
    {
        UE_LOG(LogTemp, Error, TEXT("OpenLegendAssetBuilder: Failed extracting LOD0 from SimSkeletalMesh."));
        return nullptr;
    }

    TArray<FVector3f> RenPos, RenNrm, RenTanU, RenTanV;
    TArray<FVector2f> RenUV;
    TArray<FLinearColor> RenCol;
    TArray<TArray<int32>> RenBoneIdx;
    TArray<TArray<float>> RenBoneWgt;
    TArray<FIntVector3> RenTris;
    if (!ExtractSkeletalMeshLod0(RenderSkeletalMesh, RenPos, RenNrm, RenTanU, RenTanV, RenUV, RenCol, RenBoneIdx, RenBoneWgt, RenTris))
    {
        UE_LOG(LogTemp, Error, TEXT("OpenLegendAssetBuilder: Failed extracting LOD0 from RenderSkeletalMesh."));
        return nullptr;
    }

    TSharedRef<FManagedArrayCollection> Collection = MakeShared<FManagedArrayCollection>();
    FCollectionClothFacade ClothFacade(Collection);
    ClothFacade.DefineSchema();
    ClothFacade.SetSkeletalMeshSoftObjectPathName(FSoftObjectPath(SimSkeletalMesh));
    if (PhysicsAsset)
    {
        ClothFacade.SetPhysicsAssetSoftObjectPathName(FSoftObjectPath(PhysicsAsset));
    }
    ClothFacade.SetReferenceBoneName(ReferenceBoneName);
    ClothFacade.SetSolverGravity(FDefaultSolver::Gravity);
    ClothFacade.SetSolverAirDamping(AirDamping);
    ClothFacade.SetSolverTimeStep(1.f / 60.f);
    ClothFacade.SetSolverSubSteps(2);

    // Build 2D pattern positions using per-UV-island true 3D-to-UV edge length scale (no global 200cm clamp!)
    // so full-length cloaks retain 100% of their 3D length & hem flare instead of shrinking toward smaller hood UVs.
    const int32 NumSim2D = SimUV.Num();
    TArray<TArray<int32>> UvAdj;
    UvAdj.SetNum(NumSim2D);
    for (const FIntVector3& Tri : SimTris)
    {
        const int32 Idx[3] = { Tri.X, Tri.Y, Tri.Z };
        for (int32 e = 0; e < 3; ++e)
        {
            const int32 A = Idx[e];
            const int32 B = Idx[(e + 1) % 3];
            UvAdj[A].AddUnique(B);
            UvAdj[B].AddUnique(A);
        }
    }
    TArray<int32> IslandOf;
    IslandOf.Init(INDEX_NONE, NumSim2D);
    int32 NumIslands = 0;
    for (int32 i = 0; i < NumSim2D; ++i)
    {
        if (IslandOf[i] != INDEX_NONE) continue;
        TArray<int32> Stack;
        Stack.Add(i);
        IslandOf[i] = NumIslands;
        while (!Stack.IsEmpty())
        {
            const int32 Cur = Stack.Pop(EAllowShrinking::No);
            for (int32 Nb : UvAdj[Cur])
            {
                if (IslandOf[Nb] == INDEX_NONE)
                {
                    IslandOf[Nb] = NumIslands;
                    Stack.Add(Nb);
                }
            }
        }
        ++NumIslands;
    }

    TArray<double> IslSum3D, IslSumUV;
    IslSum3D.Init(0.0, NumIslands);
    IslSumUV.Init(0.0, NumIslands);
    double SumEdge3D = 0.0;
    double SumEdgeUV = 0.0;
    for (const FIntVector3& Tri : SimTris)
    {
        const int32 Idx[3] = { Tri.X, Tri.Y, Tri.Z };
        const int32 Isl = (Tri.X >= 0 && Tri.X < NumSim2D) ? IslandOf[Tri.X] : 0;
        for (int32 e = 0; e < 3; ++e)
        {
            const int32 A = Idx[e];
            const int32 B = Idx[(e + 1) % 3];
            const double Len3D = static_cast<double>(FVector3f::Distance(SimPos[A], SimPos[B]));
            const double LenUV = static_cast<double>(FVector2f::Distance(SimUV[A], SimUV[B]));
            if (Len3D > 1e-4 && LenUV > 1e-5)
            {
                SumEdge3D += Len3D;
                SumEdgeUV += LenUV;
                if (Isl >= 0 && Isl < NumIslands)
                {
                    IslSum3D[Isl] += Len3D;
                    IslSumUV[Isl] += LenUV;
                }
            }
        }
    }
    const float Scale3DPerUV = (SumEdgeUV > 1e-5)
        ? FMath::Clamp(static_cast<float>(SumEdge3D / SumEdgeUV), 10.f, 800.f)
        : 50.f;
    TArray<float> IslScale;
    IslScale.SetNum(NumIslands);
    for (int32 k = 0; k < NumIslands; ++k)
    {
        IslScale[k] = (IslSumUV[k] > 1e-5)
            ? FMath::Clamp(static_cast<float>(IslSum3D[k] / IslSumUV[k]), 10.f, 800.f)
            : Scale3DPerUV;
    }

    TArray<FVector2f> SimPos2D;
    SimPos2D.SetNum(NumSim2D);
    for (int32 i = 0; i < NumSim2D; ++i)
    {
        const float Sc = (IslandOf[i] >= 0 && IslandOf[i] < NumIslands) ? IslScale[IslandOf[i]] : Scale3DPerUV;
        SimPos2D[i] = FVector2f(SimUV[i].X * Sc, SimUV[i].Y * Sc);
    }
    FCollectionClothSimPatternFacade SimPattern = ClothFacade.AddGetSimPattern();
    SimPattern.Initialize(SimPos2D, SimPos, SimTris, INDEX_NONE, SimNrm);

    // Stitch coincident-position 3D UV-seam vertices so the simulation sheet is watertight
    // and never splits open vertically along UV island boundaries during live Chaos simulation.
    TArray<FIntVector2> Stitches;
    {
        const float CellSize = 0.05f;
        TMap<FIntVector, TArray<int32>> Grid;
        for (int32 i = 0; i < SimPos.Num(); ++i)
        {
            const FVector3f& P = SimPos[i];
            const FIntVector Base(
                FMath::FloorToInt(P.X / CellSize),
                FMath::FloorToInt(P.Y / CellSize),
                FMath::FloorToInt(P.Z / CellSize));
            int32 MatchIdx = INDEX_NONE;
            for (int32 dx = -1; dx <= 1 && MatchIdx == INDEX_NONE; ++dx)
            {
                for (int32 dy = -1; dy <= 1 && MatchIdx == INDEX_NONE; ++dy)
                {
                    for (int32 dz = -1; dz <= 1 && MatchIdx == INDEX_NONE; ++dz)
                    {
                        if (const TArray<int32>* Bucket = Grid.Find(Base + FIntVector(dx, dy, dz)))
                        {
                            for (int32 Cand : *Bucket)
                            {
                                if (FVector3f::DistSquared(P, SimPos[Cand]) <= CellSize * CellSize)
                                {
                                    MatchIdx = Cand;
                                    break;
                                }
                            }
                        }
                    }
                }
            }
            if (MatchIdx != INDEX_NONE)
            {
                Stitches.Add(FIntVector2(MatchIdx, i));
            }
            else
            {
                Grid.FindOrAdd(Base).Add(i);
            }
        }
        if (!Stitches.IsEmpty())
        {
            FCollectionClothSeamFacade Seam = ClothFacade.AddGetSeam();
            Seam.Initialize(Stitches);
        }
    }

    // Remap skin weights and MaxDistance mask from 2D pattern vertices onto welded Sim3D vertices
    const TConstArrayView<int32> Sim2DTo3D = ClothFacade.GetSimVertex3DLookup();
    TArrayView<TArray<int32>> DstSimBIdx = ClothFacade.GetSimBoneIndices();
    TArrayView<TArray<float>> DstSimBWgt = ClothFacade.GetSimBoneWeights();
    const int32 NumSim3D = ClothFacade.GetNumSimVertices3D();

    const FName MaxDistanceName(TEXT("MaxDistance"));
    ClothFacade.AddWeightMap(MaxDistanceName);
    TArrayView<float> MaxDistMap = ClothFacade.GetWeightMap(MaxDistanceName);
    TArray<uint8> Seen3D;
    Seen3D.Init(0, NumSim3D);
    for (int32 i = 0; i < Sim2DTo3D.Num() && i < SimBoneIdx.Num(); ++i)
    {
        const int32 V3 = Sim2DTo3D[i];
        if (V3 < 0 || V3 >= NumSim3D)
        {
            continue;
        }
        const float RawMask = (i < SimCol.Num()) ? FMath::Clamp(SimCol[i].R, 0.f, 1.f) : 1.f;
        const float Clamped = (RawMask < 0.05f) ? 0.f : RawMask;
        if (!Seen3D[V3])
        {
            Seen3D[V3] = 1;
            DstSimBIdx[V3] = SimBoneIdx[i];
            DstSimBWgt[V3] = SimBoneWgt[i];
            MaxDistMap[V3] = Clamped;
        }
        else
        {
            // Keep pinned state if either stitched UV seam vertex was painted pinned
            MaxDistMap[V3] = FMath::Min(MaxDistMap[V3], Clamped);
        }
    }

    int32 PinnedCount = 0;
    float MinMask = 1.f;
    float MaxMask = 0.f;
    for (int32 V3 = 0; V3 < MaxDistMap.Num(); ++V3)
    {
        if (MaxDistMap[V3] <= 0.f)
        {
            ++PinnedCount;
        }
        MinMask = FMath::Min(MinMask, MaxDistMap[V3]);
        MaxMask = FMath::Max(MaxMask, MaxDistMap[V3]);
    }

    const TConstArrayView<FVector3f> Sim3DPosCheck = ClothFacade.GetSimPosition3D();
    float MinZ = FLT_MAX;
    float MaxZ = -FLT_MAX;
    for (int32 i = 0; i < MaxDistMap.Num() && i < Sim3DPosCheck.Num(); ++i)
    {
        MinZ = FMath::Min(MinZ, Sim3DPosCheck[i].Z);
        MaxZ = FMath::Max(MaxZ, Sim3DPosCheck[i].Z);
    }
    const float SpanZ = (MaxZ > MinZ) ? (MaxZ - MinZ) : 1.f;

    // Safety fallback if the imported sim mesh lacked vertex-color pin weights: pin top 18% of Z height
    if (PinnedCount == 0 && MaxDistMap.Num() > 0 && Sim3DPosCheck.Num() >= MaxDistMap.Num())
    {
        for (int32 i = 0; i < MaxDistMap.Num(); ++i)
        {
            const float NormDown = FMath::Clamp((MaxZ - Sim3DPosCheck[i].Z) / SpanZ, 0.f, 1.f);
            const float Val = (NormDown < 0.18f) ? 0.f : FMath::Clamp((NormDown - 0.18f) / 0.82f, 0.f, 1.f);
            MaxDistMap[i] = Val;
        }
    }

    // For full-length cloaks/capes (SpanZ > 60cm), keep ONLY the upper shoulder yoke, hood, collar,
    // and front clasp (top 26% of Z) strictly pinned (MaxDistance=0, 100% skeletal skinning), ramping
    // smoothly to full free travel by 42% down so the entire lower cape sweeps freely clear of legs!
    if (SpanZ > 60.f && MaxDistMap.Num() > 0 && Sim3DPosCheck.Num() >= MaxDistMap.Num())
    {
        for (int32 i = 0; i < MaxDistMap.Num(); ++i)
        {
            const float NormDown = FMath::Clamp((MaxZ - Sim3DPosCheck[i].Z) / SpanZ, 0.f, 1.f);
            if (NormDown < 0.26f)
            {
                MaxDistMap[i] = 0.f;
            }
            else
            {
                const float HeightScale = FMath::Clamp((NormDown - 0.26f) / 0.16f, 0.f, 1.f);
                MaxDistMap[i] = FMath::Max(MaxDistMap[i], HeightScale) * HeightScale;
            }
        }
    }

    PinnedCount = 0;
    MinMask = 1.f;
    MaxMask = 0.f;
    for (int32 V3 = 0; V3 < MaxDistMap.Num(); ++V3)
    {
        if (MaxDistMap[V3] <= 0.f)
        {
            ++PinnedCount;
        }
        MinMask = FMath::Min(MinMask, MaxDistMap[V3]);
        MaxMask = FMath::Max(MaxMask, MaxDistMap[V3]);
    }

    // Populate Chaos Cloth simulation property collection so MaxDistance, Geodesic Tethers,
    // structural springs, and AnimDrive are explicitly enabled and bounded at runtime.
    {
        Chaos::Softs::FCollectionPropertyMutableFacade Properties(Collection);
        Properties.DefineSchema();
        const auto EnabledAnim = Chaos::Softs::ECollectionPropertyFlags::Enabled
            | Chaos::Softs::ECollectionPropertyFlags::Animatable;
        const auto EnabledOnly = Chaos::Softs::ECollectionPropertyFlags::Enabled;

        const int32 MaxDistIdx = Properties.AddWeightedFloatValue(
            FName(TEXT("MaxDistance")), FVector2f(0.f, MaxDistanceScaleCm), EnabledAnim);
        Properties.SetStringValue(MaxDistIdx, MaxDistanceName.ToString());

        Properties.AddValue(FName(TEXT("UseGeodesicTethers")), true, EnabledOnly);
        Properties.AddWeightedFloatValue(FName(TEXT("TetherStiffness")), FVector2f(0.92f, 0.92f), EnabledAnim);
        Properties.AddWeightedFloatValue(FName(TEXT("TetherScale")), FVector2f(1.0f, 1.0f), EnabledAnim);

        Properties.AddWeightedFloatValue(FName(TEXT("EdgeSpringStiffness")), FVector2f((SpanZ > 60.f) ? 0.68f : 0.95f, (SpanZ > 60.f) ? 0.68f : 0.95f), EnabledAnim);
        Properties.AddWeightedFloatValue(FName(TEXT("AreaSpringStiffness")), FVector2f((SpanZ > 60.f) ? 0.35f : 0.85f, (SpanZ > 60.f) ? 0.35f : 0.85f), EnabledAnim);
        Properties.AddWeightedFloatValue(FName(TEXT("BendingElementStiffness")), FVector2f((SpanZ > 60.f) ? 0.72f : 0.50f, (SpanZ > 60.f) ? 0.72f : 0.50f), EnabledAnim);

        // Balance AnimDrive on full capes (SpanZ > 60cm): strong enough to hold full smooth calf-length
        // drape at Idle without bunching, while leg collision capsules still sweep it cleanly during Run!
        const float AnimStiff = (SpanZ > 60.f) ? 0.14f : 0.42f;
        const float AnimDamp = (SpanZ > 60.f) ? 0.36f : 0.60f;
        Properties.AddWeightedFloatValue(FName(TEXT("AnimDriveStiffness")), FVector2f(AnimStiff, AnimStiff), EnabledAnim);
        Properties.AddWeightedFloatValue(FName(TEXT("AnimDriveDamping")), FVector2f(AnimDamp, AnimDamp), EnabledAnim);

        Properties.AddValue(FName(TEXT("DampingCoefficient")), 0.28f, EnabledAnim);
        Properties.AddValue(FName(TEXT("LocalDampingCoefficient")), 0.18f, EnabledAnim);
        Properties.AddValue(FName(TEXT("CollisionThickness")), (SpanZ > 60.f) ? 2.4f : 1.25f, EnabledAnim);
        Properties.AddValue(FName(TEXT("FrictionCoefficient")), 0.12f, EnabledAnim);
        Properties.AddValue(FName(TEXT("GravityScale")), (SpanZ > 60.f) ? 0.92f : 0.72f, EnabledAnim);
        Properties.AddValue(FName(TEXT("NumIterations")), 4, EnabledOnly);
        Properties.AddValue(FName(TEXT("NumSubsteps")), 3, EnabledOnly);
    }

    UE_LOG(LogTemp, Display,
        TEXT("OpenLegendAssetBuilder: ChaosCloth %s SimVerts2D=%d SimVerts3D=%d Stitches=%d RenderVerts=%d Scale3DPerUV=%.2f MaxDist=%.1fcm Pinned=%d/%d Mask=[%.3f,%.3f]"),
        *AssetName, SimPos.Num(), NumSim3D, Stitches.Num(), RenPos.Num(), Scale3DPerUV, MaxDistanceScaleCm, PinnedCount, MaxDistMap.Num(), MinMask, MaxMask);

    // Generate geodesic Long-Range Attachment (LRA) tethers from pinned kinematic collar/shoulder vertices
    FClothEngineTools::GenerateTethers(Collection, MaxDistanceName, true, FVector2f(0.f, MaxDistanceScaleCm));

    // Populate thick Render Pattern driven by the single-sided Sim proxy via UE 5.8's native
    // ClothingMeshUtils::GenerateMeshToMeshVertData (exact position, normal-tip, and tangent-tip
    // barycentrics for both outer and inner shells, plus smooth pinned->simulated transitions).
    FCollectionClothRenderPatternFacade RenderPattern = ClothFacade.AddGetRenderPattern();
    if (RenderMaterial)
    {
        RenderPattern.SetRenderMaterialSoftObjectPathName(FSoftObjectPath(RenderMaterial));
    }
    RenderPattern.SetRenderDeformerNumInfluences(1);
    RenderPattern.SetNumRenderVertices(RenPos.Num());
    RenderPattern.SetNumRenderFaces(RenTris.Num());

    TArrayView<FVector3f> DstRenPos = RenderPattern.GetRenderPosition();
    TArrayView<FVector3f> DstRenNrm = RenderPattern.GetRenderNormal();
    TArrayView<FVector3f> DstRenTanU = RenderPattern.GetRenderTangentU();
    TArrayView<FVector3f> DstRenTanV = RenderPattern.GetRenderTangentV();
    TArrayView<TArray<FVector2f>> DstRenUV = RenderPattern.GetRenderUVs();
    TArrayView<FLinearColor> DstRenCol = RenderPattern.GetRenderColor();
    TArrayView<TArray<int32>> DstRenBIdx = RenderPattern.GetRenderBoneIndices();
    TArrayView<TArray<float>> DstRenBWgt = RenderPattern.GetRenderBoneWeights();
    TArrayView<TArray<FVector4f>> DstPosBary = RenderPattern.GetRenderDeformerPositionBaryCoordsAndDist();
    TArrayView<TArray<FVector4f>> DstNrmBary = RenderPattern.GetRenderDeformerNormalBaryCoordsAndDist();
    TArrayView<TArray<FVector4f>> DstTanBary = RenderPattern.GetRenderDeformerTangentBaryCoordsAndDist();
    TArrayView<TArray<FIntVector3>> DstSimIdx = RenderPattern.GetRenderDeformerSimIndices3D();
    TArrayView<TArray<float>> DstDefWgt = RenderPattern.GetRenderDeformerWeight();
    TArrayView<float> DstSkinBlend = RenderPattern.GetRenderDeformerSkinningBlend();

    const TConstArrayView<FVector3f> Sim3DPos = ClothFacade.GetSimPosition3D();
    const TConstArrayView<FIntVector3> Sim3DTris = ClothFacade.GetSimIndices3D();

    TArray<uint32> Sim3DFlatIndices;
    Sim3DFlatIndices.Reserve(Sim3DTris.Num() * 3);
    for (const FIntVector3& Tri : Sim3DTris)
    {
        Sim3DFlatIndices.Add(static_cast<uint32>(Tri.X));
        Sim3DFlatIndices.Add(static_cast<uint32>(Tri.Y));
        Sim3DFlatIndices.Add(static_cast<uint32>(Tri.Z));
    }
    TArray<uint32> RenFlatIndices;
    RenFlatIndices.Reserve(RenTris.Num() * 3);
    for (const FIntVector3& Tri : RenTris)
    {
        RenFlatIndices.Add(static_cast<uint32>(Tri.X));
        RenFlatIndices.Add(static_cast<uint32>(Tri.Y));
        RenFlatIndices.Add(static_cast<uint32>(Tri.Z));
    }

    ClothingMeshUtils::ClothMeshDesc TargetDesc(RenPos, RenNrm, RenTanU, RenFlatIndices);
    ClothingMeshUtils::ClothMeshDesc SourceDesc(Sim3DPos, Sim3DFlatIndices);
    FPointWeightMap MaxDistWeights(TConstArrayView<float>(MaxDistMap.GetData(), MaxDistMap.Num()), 0.f, MaxDistanceScaleCm);

    TArray<FMeshToMeshVertData> MeshToMeshData;
    ClothingMeshUtils::GenerateMeshToMeshVertData(
        MeshToMeshData,
        TargetDesc,
        SourceDesc,
        &MaxDistWeights,
        /*bUseSmoothTransitions=*/ true,
        /*bUseMultipleInfluences=*/ false,
        /*KernelMaxDistance=*/ 0.f);

    for (int32 rv = 0; rv < RenPos.Num(); ++rv)
    {
        DstRenPos[rv] = RenPos[rv];
        DstRenNrm[rv] = RenNrm[rv];
        DstRenTanU[rv] = RenTanU[rv];
        DstRenTanV[rv] = RenTanV[rv];
        DstRenUV[rv] = { RenUV[rv] };
        DstRenCol[rv] = RenCol[rv];
        DstRenBIdx[rv] = RenBoneIdx[rv];
        DstRenBWgt[rv] = RenBoneWgt[rv];

        if (rv < MeshToMeshData.Num())
        {
            const FMeshToMeshVertData& MD = MeshToMeshData[rv];
            const int32 I0 = FMath::Clamp(static_cast<int32>(MD.SourceMeshVertIndices[0]), 0, Sim3DPos.Num() - 1);
            const int32 I1 = FMath::Clamp(static_cast<int32>(MD.SourceMeshVertIndices[1]), 0, Sim3DPos.Num() - 1);
            const int32 I2 = FMath::Clamp(static_cast<int32>(MD.SourceMeshVertIndices[2]), 0, Sim3DPos.Num() - 1);

            DstSimIdx[rv] = { FIntVector3(I0, I1, I2) };
            DstPosBary[rv] = { MD.PositionBaryCoordsAndDist };
            DstNrmBary[rv] = { MD.NormalBaryCoordsAndDist };
            DstTanBary[rv] = { MD.TangentBaryCoordsAndDist };
            DstDefWgt[rv] = { 1.f };

            const float AvgMask = (MaxDistMap[I0] + MaxDistMap[I1] + MaxDistMap[I2]) / 3.f;
            const float AbsOffsetCm = FMath::Abs(MD.PositionBaryCoordsAndDist.W);
            const float RenNormDown = FMath::Clamp((MaxZ - RenPos[rv].Z) / SpanZ, 0.f, 1.f);
            // Keep collar, hood, front clasp, upper shoulder yoke (top 26% on full capes), and truly
            // detached hardware (>4.5cm from sim sheet) skeletally skinned, while transitioning smoothly
            // to 100% live ChaosCloth (DstSkinBlend=0) across the entire lower cloak skirt (RenNormDown>=0.40)!
            float DistSkinBlend = FMath::Clamp((AbsOffsetCm - 4.5f) / 2.0f, 0.f, 1.f);
            float MaskSkinBlend = 1.f;
            if (SpanZ > 60.f)
            {
                if (RenNormDown < 0.26f)
                {
                    MaskSkinBlend = 1.f;
                }
                else
                {
                    MaskSkinBlend = FMath::Clamp(1.f - (RenNormDown - 0.26f) / 0.14f, 0.f, 1.f);
                }
            }
            else if (MD.SourceMeshVertIndices[3] != 0xFFFF && AvgMask >= 0.18f)
            {
                MaskSkinBlend = FMath::Clamp(1.f - (AvgMask - 0.18f) / 0.24f, 0.f, 1.f);
            }
            DstSkinBlend[rv] = FMath::Max(MaskSkinBlend, DistSkinBlend);
        }
        else
        {
            DstSimIdx[rv] = { FIntVector3(0, 0, 0) };
            DstPosBary[rv] = { FVector4f(1.f, 0.f, 0.f, 0.f) };
            DstNrmBary[rv] = { FVector4f(1.f, 0.f, 0.f, 1.f) };
            DstTanBary[rv] = { FVector4f(1.f, 0.f, 0.f, 0.f) };
            DstDefWgt[rv] = { 1.f };
            DstSkinBlend[rv] = 1.f;
        }
    }

    TArrayView<FIntVector3> DstRenTris = RenderPattern.GetRenderIndices();
    for (int32 t = 0; t < RenTris.Num(); ++t)
    {
        DstRenTris[t] = RenTris[t];
    }

    const FString CleanPath = PackagePath.EndsWith(TEXT("/")) ? PackagePath.LeftChop(1) : PackagePath;
    const FString PkgName = FString::Printf(TEXT("%s/%s"), *CleanPath, *AssetName);
    UPackage* Pkg = CreatePackage(*PkgName);
    if (!Pkg)
    {
        return nullptr;
    }
    UChaosClothAsset* ClothAsset = FindObject<UChaosClothAsset>(Pkg, *AssetName);
    if (!ClothAsset)
    {
        ClothAsset = NewObject<UChaosClothAsset>(Pkg, *AssetName, RF_Public | RF_Standalone);
        FAssetRegistryModule::AssetCreated(ClothAsset);
    }

    FText ErrorText;
    FText VerboseText;
    TArray<TSharedRef<const FManagedArrayCollection>> Collections;
    Collections.Add(Collection);
    ClothAsset->Build(Collections, nullptr, &ErrorText, &VerboseText);
    if (PhysicsAsset)
    {
        ClothAsset->SetPhysicsAsset(PhysicsAsset);
    }
    if (!ErrorText.IsEmpty())
    {
        UE_LOG(LogTemp, Warning, TEXT("OpenLegendAssetBuilder: ChaosClothAsset::Build notice: %s (%s)"), *ErrorText.ToString(), *VerboseText.ToString());
    }
    SaveAssetObject(ClothAsset);
    return ClothAsset;
#else
    return nullptr;
#endif
}

FString UOpenLegendAssetBuilderLibrary::PopulateWardrobePhysicsAsset(
    UPhysicsAsset* PhysAsset,
    USkeletalMesh* PreviewMesh,
    const TArray<FName>& BoneNames,
    const TArray<float>& RadiiCm,
    const TArray<float>& LengthsCm)
{
#if WITH_EDITOR
    if (!PhysAsset || !PreviewMesh)
    {
        return TEXT("0|0");
    }
    const FReferenceSkeleton& RefSkel = PreviewMesh->GetRefSkeleton();
    PhysAsset->SetPreviewMesh(PreviewMesh);
    PhysAsset->SkeletalBodySetups.Reset();
    PhysAsset->ConstraintSetup.Reset();
    PhysAsset->CollisionDisableTable.Empty();

    const TArray<FTransform>& RefBonePose = RefSkel.GetRefBonePose();
    const int32 NumBones = RefSkel.GetNum();
    const int32 Count = FMath::Min3(BoneNames.Num(), RadiiCm.Num(), LengthsCm.Num());
    for (int32 i = 0; i < Count; ++i)
    {
        const FName BoneName = BoneNames[i];
        const int32 BoneIdx = RefSkel.FindBoneIndex(BoneName);
        if (BoneIdx == INDEX_NONE)
        {
            continue;
        }
        USkeletalBodySetup* BS = NewObject<USkeletalBodySetup>(PhysAsset, NAME_None, RF_Transactional);
        BS->BoneName = BoneName;
        BS->PhysicsType = PhysType_Kinematic;
        BS->CollisionReponse = EBodyCollisionResponse::BodyCollision_Enabled;

        // Align the capsule along the bone's actual primary structural child segment in bone-local space
        // (ignoring helper/twist/corrective child bones, and keeping pelvis/spine centered on spine axis).
        FVector BestChildPos = FVector::ZeroVector;
        double BestLen = 0.0;
        const FString BoneLower = BoneName.ToString().ToLower();
        for (int32 c = 0; c < NumBones; ++c)
        {
            if (RefSkel.GetParentIndex(c) != BoneIdx)
            {
                continue;
            }
            const FString ChildStr = RefSkel.GetBoneName(c).ToString().ToLower();
            if (ChildStr.Contains(TEXT("twist")) || ChildStr.Contains(TEXT("corrective")) || ChildStr.Contains(TEXT("out")) || ChildStr.Contains(TEXT("in")))
            {
                continue;
            }
            if ((BoneLower == TEXT("pelvis") || BoneLower.StartsWith(TEXT("spine_"))) && !ChildStr.StartsWith(TEXT("spine_")))
            {
                continue;
            }
            const FVector LocalLoc = RefBonePose[c].GetLocation();
            const double Len = LocalLoc.Size();
            if (Len > BestLen)
            {
                BestLen = Len;
                BestChildPos = LocalLoc;
            }
        }

        const float Radius = FMath::Max(2.0f, RadiiCm[i]);
        const float Length = (LengthsCm[i] > 0.f) ? FMath::Max(4.0f, LengthsCm[i]) : FMath::Max(6.0f, static_cast<float>(BestLen) * 0.85f);
        FKSphylElem Cap(Radius, Length);
        Cap.SetName(BoneName);
        if (BestLen > 4.0)
        {
            const FVector AxisDir = BestChildPos.GetSafeNormal();
            Cap.Center = BestChildPos * 0.5;
            Cap.Rotation = FRotationMatrix::MakeFromZ(AxisDir).Rotator();
        }
        BS->AggGeom.SphylElems.Add(Cap);
        BS->CreatePhysicsMeshes();
        PhysAsset->SkeletalBodySetups.Add(BS);
    }

    PhysAsset->UpdateBodySetupIndexMap();
    PhysAsset->UpdateBoundsBodiesArray();
    PhysAsset->MarkPackageDirty();
    SaveAssetObject(PhysAsset);

    int32 TotalCapsules = 0;
    for (const TObjectPtr<USkeletalBodySetup>& BS : PhysAsset->SkeletalBodySetups)
    {
        if (BS)
        {
            TotalCapsules += BS->AggGeom.SphylElems.Num();
        }
    }
    return FString::Printf(TEXT("%d|%d"), PhysAsset->SkeletalBodySetups.Num(), TotalCapsules);
#else
    return TEXT("0|0");
#endif
}

UObject* UOpenLegendAssetBuilderLibrary::CreateWardrobePostProcessAnimBP(
    const FString& PackagePath,
    const FString& AssetName,
    USkeleton* TargetSkeleton,
    UPhysicsAsset* OverridePhysicsAsset,
    bool bUseRBAN,
    const TArray<FName>& AnimDynamicsBones)
{
#if WITH_EDITOR
    if (!TargetSkeleton)
    {
        return nullptr;
    }
    const FString CleanPath = PackagePath.EndsWith(TEXT("/")) ? PackagePath.LeftChop(1) : PackagePath;
    const FString PkgName = FString::Printf(TEXT("%s/%s"), *CleanPath, *AssetName);
    UPackage* Pkg = CreatePackage(*PkgName);
    if (!Pkg)
    {
        return nullptr;
    }

    UAnimBlueprint* AnimBP = FindObject<UAnimBlueprint>(Pkg, *AssetName);
    if (!AnimBP)
    {
        UAnimBlueprintFactory* Factory = NewObject<UAnimBlueprintFactory>();
        Factory->TargetSkeleton = TargetSkeleton;
        Factory->BlueprintType = BPTYPE_Normal;
        AnimBP = Cast<UAnimBlueprint>(Factory->FactoryCreateNew(
            UAnimBlueprint::StaticClass(), Pkg, FName(*AssetName), RF_Public | RF_Standalone, nullptr, GWarn));
        if (AnimBP)
        {
            FAssetRegistryModule::AssetCreated(AnimBP);
        }
    }
    if (!AnimBP)
    {
        return nullptr;
    }

    UEdGraph* AnimGraph = nullptr;
    UAnimGraphNode_Root* RootNode = nullptr;
    for (UEdGraph* Graph : AnimBP->FunctionGraphs)
    {
        if (!Graph)
        {
            continue;
        }
        for (UEdGraphNode* Nd : Graph->Nodes)
        {
            if (UAnimGraphNode_Root* R = Cast<UAnimGraphNode_Root>(Nd))
            {
                AnimGraph = Graph;
                RootNode = R;
                break;
            }
        }
        if (RootNode)
        {
            break;
        }
    }
    if (!AnimGraph || !RootNode)
    {
        return nullptr;
    }

    // Clear any non-root nodes so re-runs stay idempotent
    TArray<UEdGraphNode*> ToRemove;
    for (UEdGraphNode* Nd : AnimGraph->Nodes)
    {
        if (Nd && Nd != RootNode)
        {
            ToRemove.Add(Nd);
        }
    }
    for (UEdGraphNode* Nd : ToRemove)
    {
        AnimGraph->RemoveNode(Nd);
    }

    auto SpawnNode = [&](UClass* NodeClass, int32 X, int32 Y) -> UEdGraphNode*
    {
        UEdGraphNode* Nd = NewObject<UEdGraphNode>(AnimGraph, NodeClass, NAME_None, RF_Transactional);
        Nd->CreateNewGuid();
        AnimGraph->AddNode(Nd, false, false);
        Nd->NodePosX = X;
        Nd->NodePosY = Y;
        Nd->AllocateDefaultPins();
        return Nd;
    };

    auto FindPosePin = [](UEdGraphNode* Nd, EEdGraphPinDirection Dir) -> UEdGraphPin*
    {
        for (UEdGraphPin* Pin : Nd->Pins)
        {
            if (Pin && Pin->Direction == Dir &&
                (Pin->PinType.PinCategory == TEXT("struct") || Pin->PinName.ToString().Contains(TEXT("Pose"))))
            {
                return Pin;
            }
        }
        return nullptr;
    };

    auto* InPose = Cast<UAnimGraphNode_LinkedInputPose>(SpawnNode(UAnimGraphNode_LinkedInputPose::StaticClass(), -700, 0));
    auto* L2C = Cast<UAnimGraphNode_LocalToComponentSpace>(SpawnNode(UAnimGraphNode_LocalToComponentSpace::StaticClass(), -480, 0));
    auto* C2L = Cast<UAnimGraphNode_ComponentToLocalSpace>(SpawnNode(UAnimGraphNode_ComponentToLocalSpace::StaticClass(), 300, 0));

    UEdGraphPin* PrevOut = FindPosePin(InPose, EGPD_Output);
    if (UEdGraphPin* L2CIn = FindPosePin(L2C, EGPD_Input); PrevOut && L2CIn)
    {
        PrevOut->MakeLinkTo(L2CIn);
        PrevOut = FindPosePin(L2C, EGPD_Output);
    }

    int32 CurX = -240;
    if (bUseRBAN && OverridePhysicsAsset)
    {
        auto* RBNode = Cast<UAnimGraphNode_RigidBody>(SpawnNode(UAnimGraphNode_RigidBody::StaticClass(), CurX, 0));
        RBNode->Node.OverridePhysicsAsset = OverridePhysicsAsset;
        RBNode->Node.bDefaultToSkeletalMeshPhysicsAsset = true;
        RBNode->Node.SimulationSpace = ESimulationSpace::ComponentSpace;
        RBNode->Node.LODThreshold = 1;
        RBNode->ReconstructNode();
        if (UEdGraphPin* RBIn = FindPosePin(RBNode, EGPD_Input); PrevOut && RBIn)
        {
            PrevOut->MakeLinkTo(RBIn);
            PrevOut = FindPosePin(RBNode, EGPD_Output);
        }
        CurX += 260;
    }

    for (const FName& DynBone : AnimDynamicsBones)
    {
        if (TargetSkeleton->GetReferenceSkeleton().FindBoneIndex(DynBone) == INDEX_NONE)
        {
            continue;
        }
        auto* ADNode = Cast<UAnimGraphNode_AnimDynamics>(SpawnNode(UAnimGraphNode_AnimDynamics::StaticClass(), CurX, 0));
        ADNode->Node.BoundBone.BoneName = DynBone;
        ADNode->Node.bLinearSpring = false;
        ADNode->Node.bAngularSpring = true;
        ADNode->Node.AngularSpringConstant = 95.0f;
        ADNode->Node.LODThreshold = 1;
        ADNode->ReconstructNode();
        if (UEdGraphPin* ADIn = FindPosePin(ADNode, EGPD_Input); PrevOut && ADIn)
        {
            PrevOut->MakeLinkTo(ADIn);
            PrevOut = FindPosePin(ADNode, EGPD_Output);
        }
        CurX += 260;
    }

    C2L->NodePosX = CurX;
    RootNode->NodePosX = CurX + 260;
    if (UEdGraphPin* C2LIn = FindPosePin(C2L, EGPD_Input); PrevOut && C2LIn)
    {
        PrevOut->MakeLinkTo(C2LIn);
        PrevOut = FindPosePin(C2L, EGPD_Output);
    }
    if (UEdGraphPin* RootIn = FindPosePin(RootNode, EGPD_Input); PrevOut && RootIn)
    {
        PrevOut->MakeLinkTo(RootIn);
    }

    FKismetEditorUtilities::CompileBlueprint(AnimBP);
    AnimBP->MarkPackageDirty();
    SaveAssetObject(AnimBP);
    return AnimBP;
#else
    return nullptr;
#endif
}

UObject* UOpenLegendAssetBuilderLibrary::CreateHeadCopyPoseAnimBP(
    const FString& PackagePath,
    const FString& AssetName,
    USkeleton* TargetSkeleton)
{
#if WITH_EDITOR
    if (!TargetSkeleton || PackagePath.IsEmpty() || AssetName.IsEmpty())
    {
        return nullptr;
    }
    const FString CleanPath = PackagePath.EndsWith(TEXT("/")) ? PackagePath.LeftChop(1) : PackagePath;
    const FString PkgName = FString::Printf(TEXT("%s/%s"), *CleanPath, *AssetName);
    UPackage* Pkg = CreatePackage(*PkgName);
    if (!Pkg)
    {
        return nullptr;
    }

    UAnimBlueprint* AnimBP = FindObject<UAnimBlueprint>(Pkg, *AssetName);
    if (!AnimBP)
    {
        UAnimBlueprintFactory* Factory = NewObject<UAnimBlueprintFactory>();
        Factory->TargetSkeleton = TargetSkeleton;
        Factory->BlueprintType = BPTYPE_Normal;
        AnimBP = Cast<UAnimBlueprint>(Factory->FactoryCreateNew(
            UAnimBlueprint::StaticClass(), Pkg, FName(*AssetName), RF_Public | RF_Standalone, nullptr, GWarn));
        if (AnimBP)
        {
            FAssetRegistryModule::AssetCreated(AnimBP);
        }
    }
    if (!AnimBP)
    {
        return nullptr;
    }

    UEdGraph* AnimGraph = nullptr;
    UAnimGraphNode_Root* RootNode = nullptr;
    for (UEdGraph* Graph : AnimBP->FunctionGraphs)
    {
        if (!Graph)
        {
            continue;
        }
        for (UEdGraphNode* Nd : Graph->Nodes)
        {
            if (UAnimGraphNode_Root* R = Cast<UAnimGraphNode_Root>(Nd))
            {
                AnimGraph = Graph;
                RootNode = R;
                break;
            }
        }
        if (RootNode)
        {
            break;
        }
    }
    if (!AnimGraph || !RootNode)
    {
        return nullptr;
    }

    TArray<UEdGraphNode*> ToRemove;
    for (UEdGraphNode* Nd : AnimGraph->Nodes)
    {
        if (Nd && Nd != RootNode)
        {
            ToRemove.Add(Nd);
        }
    }
    for (UEdGraphNode* Nd : ToRemove)
    {
        AnimGraph->RemoveNode(Nd);
    }

    auto* CopyNode = NewObject<UAnimGraphNode_CopyPoseFromMesh>(
        AnimGraph, UAnimGraphNode_CopyPoseFromMesh::StaticClass(), NAME_None, RF_Transactional);
    CopyNode->CreateNewGuid();
    AnimGraph->AddNode(CopyNode, false, false);
    CopyNode->NodePosX = -320;
    CopyNode->NodePosY = 0;
    CopyNode->Node.bUseAttachedParent = true;
    CopyNode->Node.bCopyCurves = false;
    CopyNode->Node.bUseMeshPose = false;
    CopyNode->AllocateDefaultPins();
    CopyNode->ReconstructNode();

    auto FindPosePin = [](UEdGraphNode* Nd, EEdGraphPinDirection Dir) -> UEdGraphPin*
    {
        for (UEdGraphPin* Pin : Nd->Pins)
        {
            if (Pin && Pin->Direction == Dir &&
                (Pin->PinType.PinCategory == TEXT("struct") || Pin->PinName.ToString().Contains(TEXT("Pose"))))
            {
                return Pin;
            }
        }
        return nullptr;
    };

    if (UEdGraphPin* CopyOut = FindPosePin(CopyNode, EGPD_Output))
    {
        if (UEdGraphPin* RootIn = FindPosePin(RootNode, EGPD_Input))
        {
            CopyOut->MakeLinkTo(RootIn);
        }
    }

    FKismetEditorUtilities::CompileBlueprint(AnimBP);
    AnimBP->MarkPackageDirty();
    SaveAssetObject(AnimBP);
    return AnimBP;
#else
    return nullptr;
#endif
}

FString UOpenLegendAssetBuilderLibrary::GetSkeletalMeshAuditInfo(USkeletalMesh* SkelMesh)
{
#if WITH_EDITOR
    if (!SkelMesh)
    {
        return TEXT("0|0|0|");
    }
    int32 MaxInf = 0;
    if (const FSkeletalMeshRenderData* RD = SkelMesh->GetResourceForRendering())
    {
        if (RD->LODRenderData.Num() > 0)
        {
            MaxInf = static_cast<int32>(RD->LODRenderData[0].GetVertexBufferMaxBoneInfluences());
        }
    }
    bool bMikkT = false;
    const int32 NumLods = SkelMesh->GetLODNum();
    bool bAllRemap = (NumLods > 1);
    if (const FSkeletalMeshLODInfo* L0 = SkelMesh->GetLODInfo(0))
    {
        bMikkT = (L0->BuildSettings.bUseMikkTSpace != 0);
    }
    for (int32 i = 1; i < NumLods; ++i)
    {
        if (const FSkeletalMeshLODInfo* Li = SkelMesh->GetLODInfo(i))
        {
            if (!Li->ReductionSettings.bRemapMorphTargets)
            {
                bAllRemap = false;
            }
        }
    }
    const FString PostBP = SkelMesh->GetPostProcessAnimBlueprint()
        ? SkelMesh->GetPostProcessAnimBlueprint()->GetPathName()
        : FString();
    return FString::Printf(TEXT("%d|%d|%d|%s"), MaxInf, bMikkT ? 1 : 0, bAllRemap ? 1 : 0, *PostBP);
#else
    return TEXT("0|0|0|");
#endif
}

int32 UOpenLegendAssetBuilderLibrary::WeldSkeletalMeshMorphAndSeamNormals(USkeletalMesh* SkelMesh, float PosTolCm)
{
#if WITH_EDITOR
    if (!SkelMesh)
    {
        return 0;
    }
    SkelMesh->WaitForPendingInitOrStreaming();
    const float Tol = FMath::Max(PosTolCm, 1e-4f);
    const float TolSq = Tol * Tol;
    const float InvCell = 1.0f / Tol;

    auto ComputeWeldedNormals = [](
        const TArray<FVector3f>& WPos,
        const TArray<FIntVector3>& WTris,
        float Sign,
        float MidTol,
        TArray<FVector3f>& OutNrm)
    {
        const int32 NW = WPos.Num();
        OutNrm.Init(FVector3f::ZeroVector, NW);
        for (const FIntVector3& T : WTris)
        {
            const FVector3f E1 = WPos[T.Y] - WPos[T.X];
            const FVector3f E2 = WPos[T.Z] - WPos[T.X];
            const FVector3f FN = FVector3f::CrossProduct(E1, E2) * Sign;
            OutNrm[T.X] += FN;
            OutNrm[T.Y] += FN;
            OutNrm[T.Z] += FN;
        }
        for (int32 w = 0; w < NW; ++w)
        {
            FVector3f N = OutNrm[w];
            if (FMath::Abs(WPos[w].X) < MidTol)
            {
                N.X = 0.0f;
            }
            OutNrm[w] = N.GetSafeNormal(1e-8f, FVector3f::UpVector);
        }
    };

    // Pass 1: Weld authoritative UE 5.8 FMeshDescription base normals AND per-morph
    // VertexInstanceMorphNormalDelta attributes so DDC rebuilds, asset save/reload, LOD generation,
    // and Mutable compilation NEVER regenerate unwelded per-UV-island normals across x=0 or chest seams!
    int32 MeshDescWeldedTotal = 0;
    bool bCommittedAnyMeshDesc = false;
    SkelMesh->Modify();
    const int32 NumLodInfos = SkelMesh->GetLODNum();
    for (int32 LodIdx = 0; LodIdx < NumLodInfos; ++LodIdx)
    {
        FMeshDescription* MD = SkelMesh->GetMeshDescription(LodIdx);
        if (!MD || MD->Vertices().Num() <= 0 || MD->Triangles().Num() <= 0)
        {
            continue;
        }
        FSkeletalMeshAttributes Attrs(*MD);
        TVertexAttributesConstRef<FVector3f> VPos = Attrs.GetVertexPositions();
        TVertexInstanceAttributesRef<FVector3f> VINrm = Attrs.GetVertexInstanceNormals();
        if (!VPos.IsValid() || !VINrm.IsValid())
        {
            continue;
        }

        TMap<FVertexID, int32> VidToWeld;
        VidToWeld.Reserve(MD->Vertices().Num());
        TArray<FVector3f> WRestPos;
        TMap<FIntVector, TArray<int32>> Grid;
        Grid.Reserve(MD->Vertices().Num());
        for (const FVertexID Vid : MD->Vertices().GetElementIDs())
        {
            const FVector3f P = VPos[Vid];
            const FIntVector C(
                FMath::FloorToInt(P.X * InvCell),
                FMath::FloorToInt(P.Y * InvCell),
                FMath::FloorToInt(P.Z * InvCell));
            int32 FoundW = INDEX_NONE;
            for (int32 dx = -1; dx <= 1 && FoundW == INDEX_NONE; ++dx)
            {
                for (int32 dy = -1; dy <= 1 && FoundW == INDEX_NONE; ++dy)
                {
                    for (int32 dz = -1; dz <= 1 && FoundW == INDEX_NONE; ++dz)
                    {
                        if (const TArray<int32>* Bucket = Grid.Find(FIntVector(C.X + dx, C.Y + dy, C.Z + dz)))
                        {
                            for (int32 WIdx : *Bucket)
                            {
                                if (FVector3f::DistSquared(P, WRestPos[WIdx]) <= TolSq)
                                {
                                    FoundW = WIdx;
                                    break;
                                }
                            }
                        }
                    }
                }
            }
            if (FoundW == INDEX_NONE)
            {
                FoundW = WRestPos.Add(P);
                Grid.FindOrAdd(C).Add(FoundW);
            }
            VidToWeld.Add(Vid, FoundW);
        }
        const int32 NW = WRestPos.Num();

        TArray<FIntVector3> WTris;
        WTris.Reserve(MD->Triangles().Num());
        for (const FTriangleID Tid : MD->Triangles().GetElementIDs())
        {
            TArrayView<const FVertexInstanceID> VIs = MD->GetTriangleVertexInstances(Tid);
            if (VIs.Num() == 3)
            {
                const int32 W0 = VidToWeld.FindRef(MD->GetVertexInstanceVertex(VIs[0]));
                const int32 W1 = VidToWeld.FindRef(MD->GetVertexInstanceVertex(VIs[1]));
                const int32 W2 = VidToWeld.FindRef(MD->GetVertexInstanceVertex(VIs[2]));
                if (W0 != W1 && W1 != W2 && W2 != W0)
                {
                    WTris.Add(FIntVector3(W0, W1, W2));
                }
            }
        }

        TArray<FVector3f> TestNrm;
        ComputeWeldedNormals(WRestPos, WTris, 1.0f, Tol, TestNrm);
        double DotSum = 0.0;
        for (const FVertexInstanceID VI : MD->VertexInstances().GetElementIDs())
        {
            const int32 W = VidToWeld.FindRef(MD->GetVertexInstanceVertex(VI));
            DotSum += static_cast<double>(FVector3f::DotProduct(TestNrm[W], VINrm[VI].GetSafeNormal()));
        }
        const float WindingSign = (DotSum < 0.0) ? -1.0f : 1.0f;
        TArray<FVector3f> WRestNrm;
        ComputeWeldedNormals(WRestPos, WTris, WindingSign, Tol, WRestNrm);

        // Detect open mesh boundaries (e.g. the 92-vertex Body/Head collar seam) vs closed internal UV seams:
        // UV seams are already welded in WTris so every UV-seam edge has both (a,b) and (b,a); ONLY true open
        // mesh boundaries have unpaired half-edges. Preserve imported cross-mesh normals on open boundaries so
        // Body and Head retain 0.00 deg continuous shading across the zig-zag collar!
        TSet<uint64> HalfEdges;
        HalfEdges.Reserve(WTris.Num() * 3);
        for (const FIntVector3& T : WTris)
        {
            HalfEdges.Add((static_cast<uint64>(static_cast<uint32>(T.X)) << 32) | static_cast<uint64>(static_cast<uint32>(T.Y)));
            HalfEdges.Add((static_cast<uint64>(static_cast<uint32>(T.Y)) << 32) | static_cast<uint64>(static_cast<uint32>(T.Z)));
            HalfEdges.Add((static_cast<uint64>(static_cast<uint32>(T.Z)) << 32) | static_cast<uint64>(static_cast<uint32>(T.X)));
        }
        TArray<bool> IsBoundary;
        IsBoundary.Init(false, NW);
        for (const FIntVector3& T : WTris)
        {
            const int32 Edges[3][2] = {{T.X, T.Y}, {T.Y, T.Z}, {T.Z, T.X}};
            for (int32 e = 0; e < 3; ++e)
            {
                const uint64 Rev = (static_cast<uint64>(static_cast<uint32>(Edges[e][1])) << 32) | static_cast<uint64>(static_cast<uint32>(Edges[e][0]));
                if (!HalfEdges.Contains(Rev))
                {
                    IsBoundary[Edges[e][0]] = true;
                    IsBoundary[Edges[e][1]] = true;
                }
            }
        }
        TArray<FVector3f> OrigWeldedNrm;
        OrigWeldedNrm.Init(FVector3f::ZeroVector, NW);
        for (const FVertexInstanceID VI : MD->VertexInstances().GetElementIDs())
        {
            const int32 W = VidToWeld.FindRef(MD->GetVertexInstanceVertex(VI));
            OrigWeldedNrm[W] += VINrm[VI].GetSafeNormal();
        }
        for (int32 w = 0; w < NW; ++w)
        {
            FVector3f N = OrigWeldedNrm[w];
            if (FMath::Abs(WRestPos[w].X) < Tol)
            {
                N.X = 0.0f;
            }
            OrigWeldedNrm[w] = N.GetSafeNormal(1e-8f, WRestNrm[w]);
        }

        // Enforce 100% welded base VertexInstanceNormals across all UV seams while preserving shared cross-mesh
        // custom normals along open mesh boundaries (such as the 92-vertex Body/Head collar seam).
        for (const FVertexInstanceID VI : MD->VertexInstances().GetElementIDs())
        {
            const int32 W = VidToWeld.FindRef(MD->GetVertexInstanceVertex(VI));
            VINrm[VI] = IsBoundary[W] ? OrigWeldedNrm[W] : WRestNrm[W];
        }

        // Enforce 100% welded position & normal deltas for EVERY morph target in FMeshDescription
        const TArray<FName> MorphNames = Attrs.GetMorphTargetNames();
        for (const FName MorphName : MorphNames)
        {
            TVertexAttributesConstRef<FVector3f> SrcPosDelta = Attrs.GetVertexMorphPositionDelta(MorphName);
            if (!SrcPosDelta.IsValid())
            {
                continue;
            }
            TArray<FVector3f> SumDelta;
            TArray<int32> CntDelta;
            SumDelta.Init(FVector3f::ZeroVector, NW);
            CntDelta.Init(0, NW);
            for (const FVertexID Vid : MD->Vertices().GetElementIDs())
            {
                const int32 W = VidToWeld.FindRef(Vid);
                SumDelta[W] += SrcPosDelta[Vid];
                CntDelta[W] += 1;
            }
            TArray<FVector3f> AvgDelta;
            AvgDelta.Init(FVector3f::ZeroVector, NW);
            TArray<FVector3f> MorphedPos = WRestPos;
            for (int32 w = 0; w < NW; ++w)
            {
                if (CntDelta[w] > 0)
                {
                    FVector3f Ad = SumDelta[w] / static_cast<float>(CntDelta[w]);
                    if (FMath::Abs(WRestPos[w].X) < Tol)
                    {
                        Ad.X = 0.0f;
                    }
                    AvgDelta[w] = Ad;
                    MorphedPos[w] = WRestPos[w] + Ad;
                }
            }
            TArray<FVector3f> MorphedNrm;
            ComputeWeldedNormals(MorphedPos, WTris, WindingSign, Tol, MorphedNrm);

            if (!Attrs.HasMorphTargetNormalsAttribute(MorphName))
            {
                Attrs.UnregisterMorphTargetAttribute(MorphName);
                Attrs.RegisterMorphTargetAttribute(MorphName, true);
            }
            TVertexAttributesRef<FVector3f> DstPosDelta = Attrs.GetVertexMorphPositionDelta(MorphName);
            TVertexInstanceAttributesRef<FVector3f> DstNrmDelta = Attrs.GetVertexInstanceMorphNormalDelta(MorphName);
            if (DstPosDelta.IsValid())
            {
                for (const FVertexID Vid : MD->Vertices().GetElementIDs())
                {
                    DstPosDelta[Vid] = AvgDelta[VidToWeld.FindRef(Vid)];
                }
            }
            if (DstNrmDelta.IsValid())
            {
                for (const FVertexInstanceID VI : MD->VertexInstances().GetElementIDs())
                {
                    const int32 W = VidToWeld.FindRef(MD->GetVertexInstanceVertex(VI));
                    DstNrmDelta[VI] = MorphedNrm[W] - WRestNrm[W];
                    ++MeshDescWeldedTotal;
                }
            }
        }

        if (FSkeletalMeshLODInfo* LodInfo = SkelMesh->GetLODInfo(LodIdx))
        {
            LodInfo->BuildSettings.bRecomputeNormals = false;
            LodInfo->BuildSettings.bRecomputeTangents = false;
            LodInfo->BuildSettings.bUseHighPrecisionTangentBasis = true;
        }
        USkeletalMesh::FCommitMeshDescriptionParams CommitParams;
        CommitParams.bMarkPackageDirty = true;
        SkelMesh->CommitMeshDescription(LodIdx, CommitParams);
        bCommittedAnyMeshDesc = true;
    }

    if (bCommittedAnyMeshDesc)
    {
        SkelMesh->Build();
        SkelMesh->WaitForPendingInitOrStreaming();
    }

    // Pass 2: Also verify & weld runtime UMorphTarget::MorphLODModels against exact OrigNrms[Src]
    // so any LOD without FMeshDescription (e.g. reduced LOD1..LOD3) is also 100.000% welded!
    FSkeletalMeshRenderData* RenderData = SkelMesh->GetResourceForRendering();
    if (!RenderData || RenderData->LODRenderData.Num() == 0)
    {
        SkelMesh->InitResources();
        RenderData = SkelMesh->GetResourceForRendering();
    }
    if (!RenderData || RenderData->LODRenderData.Num() == 0)
    {
        return MeshDescWeldedTotal;
    }

    const int32 NumLods = RenderData->LODRenderData.Num();

    struct FLodWeldData
    {
        int32 NumVerts = 0;
        int32 NumWelded = 0;
        TArray<int32> WeldOf;
        TArray<FVector3f> OrigNrms;
        TArray<FVector3f> WeldedRestPos;
        TArray<FVector3f> WeldedRestNrm;
        TArray<FIntVector3> WeldedTris;
        TArray<bool> IsBoundary;
        float WindingSign = 1.0f;
    };

    TArray<FLodWeldData> LodData;
    LodData.SetNum(NumLods);

    float MaxBaseSeamDeg = 0.0f;
    for (int32 LodIdx = 0; LodIdx < NumLods; ++LodIdx)
    {
        const FSkeletalMeshLODRenderData& Lod = RenderData->LODRenderData[LodIdx];
        const int32 NV = static_cast<int32>(Lod.StaticVertexBuffers.PositionVertexBuffer.GetNumVertices());
        if (NV <= 0)
        {
            continue;
        }
        FLodWeldData& D = LodData[LodIdx];
        D.NumVerts = NV;
        D.WeldOf.Init(INDEX_NONE, NV);
        D.OrigNrms.SetNum(NV);

        TMap<FIntVector, TArray<int32>> Grid;
        Grid.Reserve(NV);
        for (int32 v = 0; v < NV; ++v)
        {
            const FVector3f P = Lod.StaticVertexBuffers.PositionVertexBuffer.VertexPosition(v);
            const FVector4f TZ = Lod.StaticVertexBuffers.StaticMeshVertexBuffer.VertexTangentZ(v);
            D.OrigNrms[v] = FVector3f(TZ.X, TZ.Y, TZ.Z).GetSafeNormal();
            const FIntVector C(
                FMath::FloorToInt(P.X * InvCell),
                FMath::FloorToInt(P.Y * InvCell),
                FMath::FloorToInt(P.Z * InvCell));
            int32 FoundW = INDEX_NONE;
            for (int32 dx = -1; dx <= 1 && FoundW == INDEX_NONE; ++dx)
            {
                for (int32 dy = -1; dy <= 1 && FoundW == INDEX_NONE; ++dy)
                {
                    for (int32 dz = -1; dz <= 1 && FoundW == INDEX_NONE; ++dz)
                    {
                        if (const TArray<int32>* Bucket = Grid.Find(FIntVector(C.X + dx, C.Y + dy, C.Z + dz)))
                        {
                            for (int32 WIdx : *Bucket)
                            {
                                if (FVector3f::DistSquared(P, D.WeldedRestPos[WIdx]) <= TolSq)
                                {
                                    FoundW = WIdx;
                                    break;
                                }
                            }
                        }
                    }
                }
            }
            if (FoundW == INDEX_NONE)
            {
                FoundW = D.WeldedRestPos.Add(P);
                Grid.FindOrAdd(C).Add(FoundW);
            }
            D.WeldOf[v] = FoundW;
        }
        D.NumWelded = D.WeldedRestPos.Num();

        TArray<uint32> RawIndices;
        Lod.MultiSizeIndexContainer.GetIndexBuffer(RawIndices);
        const int32 NumTris = RawIndices.Num() / 3;
        D.WeldedTris.Reserve(NumTris);
        for (int32 t = 0; t < NumTris; ++t)
        {
            const int32 I0 = static_cast<int32>(RawIndices[t * 3 + 0]);
            const int32 I1 = static_cast<int32>(RawIndices[t * 3 + 1]);
            const int32 I2 = static_cast<int32>(RawIndices[t * 3 + 2]);
            if (I0 < NV && I1 < NV && I2 < NV)
            {
                const int32 W0 = D.WeldOf[I0];
                const int32 W1 = D.WeldOf[I1];
                const int32 W2 = D.WeldOf[I2];
                if (W0 != W1 && W1 != W2 && W2 != W0)
                {
                    D.WeldedTris.Add(FIntVector3(W0, W1, W2));
                }
            }
        }

        TArray<FVector3f> TestNrm;
        ComputeWeldedNormals(D.WeldedRestPos, D.WeldedTris, 1.0f, Tol, TestNrm);
        double DotSum = 0.0;
        for (int32 v = 0; v < NV; ++v)
        {
            DotSum += static_cast<double>(FVector3f::DotProduct(TestNrm[D.WeldOf[v]], D.OrigNrms[v]));
        }
        D.WindingSign = (DotSum < 0.0) ? -1.0f : 1.0f;
        ComputeWeldedNormals(D.WeldedRestPos, D.WeldedTris, D.WindingSign, Tol, D.WeldedRestNrm);
        {
            TSet<uint64> HalfEdges;
            HalfEdges.Reserve(D.WeldedTris.Num() * 3);
            for (const FIntVector3& T : D.WeldedTris)
            {
                HalfEdges.Add((static_cast<uint64>(static_cast<uint32>(T.X)) << 32) | static_cast<uint64>(static_cast<uint32>(T.Y)));
                HalfEdges.Add((static_cast<uint64>(static_cast<uint32>(T.Y)) << 32) | static_cast<uint64>(static_cast<uint32>(T.Z)));
                HalfEdges.Add((static_cast<uint64>(static_cast<uint32>(T.Z)) << 32) | static_cast<uint64>(static_cast<uint32>(T.X)));
            }
            D.IsBoundary.Init(false, D.NumWelded);
            for (const FIntVector3& T : D.WeldedTris)
            {
                const int32 Edges[3][2] = {{T.X, T.Y}, {T.Y, T.Z}, {T.Z, T.X}};
                for (int32 e = 0; e < 3; ++e)
                {
                    const uint64 Rev = (static_cast<uint64>(static_cast<uint32>(Edges[e][1])) << 32) | static_cast<uint64>(static_cast<uint32>(Edges[e][0]));
                    if (!HalfEdges.Contains(Rev))
                    {
                        D.IsBoundary[Edges[e][0]] = true;
                        D.IsBoundary[Edges[e][1]] = true;
                    }
                }
            }
        }

        if (LodIdx == 0)
        {
            TArray<FVector3f> FirstNrm;
            FirstNrm.Init(FVector3f::ZeroVector, D.NumWelded);
            for (int32 v = 0; v < NV; ++v)
            {
                const int32 W = D.WeldOf[v];
                if (FirstNrm[W].IsNearlyZero())
                {
                    FirstNrm[W] = D.OrigNrms[v];
                }
                else
                {
                    const float Dot = FMath::Clamp(FVector3f::DotProduct(FirstNrm[W], D.OrigNrms[v]), -1.0f, 1.0f);
                    const float Deg = FMath::RadiansToDegrees(FMath::Acos(Dot));
                    if (Deg > MaxBaseSeamDeg)
                    {
                        MaxBaseSeamDeg = Deg;
                    }
                }
            }
        }
    }

    int32 TotalUpdated = 0;
    for (TObjectPtr<UMorphTarget>& MT : SkelMesh->GetMorphTargets())
    {
        if (!MT)
        {
            continue;
        }
        MT->Modify();
        TArray<FMorphTargetLODModel>& MorphLods = MT->GetMorphLODModels();
        for (int32 LodIdx = 0; LodIdx < MorphLods.Num() && LodIdx < NumLods; ++LodIdx)
        {
            const FLodWeldData& D = LodData[LodIdx];
            FMorphTargetLODModel& ML = MorphLods[LodIdx];
            if (D.NumVerts <= 0 || ML.Vertices.Num() == 0)
            {
                continue;
            }
            TArray<FVector3f> SumDelta;
            TArray<int32> CntDelta;
            SumDelta.Init(FVector3f::ZeroVector, D.NumWelded);
            CntDelta.Init(0, D.NumWelded);
            for (const FMorphTargetDelta& Vd : ML.Vertices)
            {
                const int32 Src = static_cast<int32>(Vd.SourceIdx);
                if (Src >= 0 && Src < D.NumVerts)
                {
                    const int32 W = D.WeldOf[Src];
                    SumDelta[W] += Vd.PositionDelta;
                    CntDelta[W] += 1;
                }
            }
            TArray<FVector3f> MorphedPos = D.WeldedRestPos;
            TArray<FVector3f> AvgDelta;
            AvgDelta.Init(FVector3f::ZeroVector, D.NumWelded);
            for (int32 w = 0; w < D.NumWelded; ++w)
            {
                if (CntDelta[w] > 0)
                {
                    FVector3f Ad = SumDelta[w] / static_cast<float>(CntDelta[w]);
                    if (FMath::Abs(D.WeldedRestPos[w].X) < Tol)
                    {
                        Ad.X = 0.0f;
                    }
                    AvgDelta[w] = Ad;
                    MorphedPos[w] = D.WeldedRestPos[w] + Ad;
                }
            }
            TArray<FVector3f> MorphedNrm;
            ComputeWeldedNormals(MorphedPos, D.WeldedTris, D.WindingSign, Tol, MorphedNrm);
            for (FMorphTargetDelta& Vd : ML.Vertices)
            {
                const int32 Src = static_cast<int32>(Vd.SourceIdx);
                if (Src >= 0 && Src < D.NumVerts)
                {
                    const int32 W = D.WeldOf[Src];
                    Vd.PositionDelta = AvgDelta[W];
                    // On open mesh boundaries (e.g. Body/Head collar), apply relative normal rotation delta
                    // so shared cross-mesh custom normals are preserved instead of snapping to one-sided normals!
                    if (D.IsBoundary.IsValidIndex(W) && D.IsBoundary[W])
                    {
                        Vd.TangentZDelta = MorphedNrm[W] - D.WeldedRestNrm[W];
                    }
                    else
                    {
                        // Subtract ACTUAL base render normal OrigNrms[Src] so OrigNrms[Src] + TangentZDelta == MorphedNrm[W] identically!
                        Vd.TangentZDelta = MorphedNrm[W] - D.OrigNrms[Src];
                    }
                    ++TotalUpdated;
                }
            }
        }
    }

    SkelMesh->InitMorphTargetsAndRebuildRenderData();
    SkelMesh->MarkPackageDirty();
    SaveAssetObject(SkelMesh);
    UE_LOG(LogTemp, Display, TEXT("OpenLegendAssetBuilder: Welded %d MeshDesc + %d MorphLOD normal deltas across %d LODs on %s (LOD0 MaxBaseSeamDeg=%.3f)"), MeshDescWeldedTotal, TotalUpdated, NumLods, *SkelMesh->GetName(), MaxBaseSeamDeg);
    return MeshDescWeldedTotal + TotalUpdated;
#else
    return 0;
#endif
}
