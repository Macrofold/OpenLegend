#include "OpenLegendAssetBuilderLibrary.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "ChaosClothAsset/ClothAsset.h"
#include "ChaosClothAsset/ClothEngineTools.h"
#include "ChaosClothAsset/ClothGeometryTools.h"
#include "ChaosClothAsset/CollectionClothFacade.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNode.h"
#include "EdGraph/EdGraphPin.h"
#include "EdGraph/EdGraphSchema.h"
#include "Engine/SkeletalMesh.h"
#include "GeometryCollection/ManagedArrayCollection.h"
#include "Materials/MaterialInterface.h"
#include "MuCO/CustomizableObject.h"
#include "MuCOE/CustomizableObjectEditorFunctionLibrary.h"
#include "MuCOE/Nodes/CustomizableObjectNode.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#include "UObject/UnrealType.h"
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

void ComputeClosestPointOnTriangle(
    const FVector3f& P,
    const FVector3f& A,
    const FVector3f& B,
    const FVector3f& C,
    FVector3f& OutClosest,
    FVector3f& OutBary)
{
    const FVector3f AB = B - A;
    const FVector3f AC = C - A;
    const FVector3f AP = P - A;

    const float D1 = FVector3f::DotProduct(AB, AP);
    const float D2 = FVector3f::DotProduct(AC, AP);
    if (D1 <= 0.f && D2 <= 0.f)
    {
        OutClosest = A;
        OutBary = FVector3f(1.f, 0.f, 0.f);
        return;
    }

    const FVector3f BP = P - B;
    const float D3 = FVector3f::DotProduct(AB, BP);
    const float D4 = FVector3f::DotProduct(AC, BP);
    if (D3 >= 0.f && D4 <= D3)
    {
        OutClosest = B;
        OutBary = FVector3f(0.f, 1.f, 0.f);
        return;
    }

    const float VC = D1 * D4 - D3 * D2;
    if (VC <= 0.f && D1 >= 0.f && D3 <= 0.f)
    {
        const float V = D1 / FMath::Max(D1 - D3, 1e-8f);
        OutClosest = A + V * AB;
        OutBary = FVector3f(1.f - V, V, 0.f);
        return;
    }

    const FVector3f CP = P - C;
    const float D5 = FVector3f::DotProduct(AB, CP);
    const float D6 = FVector3f::DotProduct(AC, CP);
    if (D6 >= 0.f && D5 <= D6)
    {
        OutClosest = C;
        OutBary = FVector3f(0.f, 0.f, 1.f);
        return;
    }

    const float VB = D5 * D2 - D1 * D6;
    if (VB <= 0.f && D2 >= 0.f && D6 <= 0.f)
    {
        const float W = D2 / FMath::Max(D2 - D6, 1e-8f);
        OutClosest = A + W * AC;
        OutBary = FVector3f(1.f - W, 0.f, W);
        return;
    }

    const float VA = D3 * D6 - D5 * D4;
    if (VA <= 0.f && (D4 - D3) >= 0.f && (D5 - D6) >= 0.f)
    {
        const float W = (D4 - D3) / FMath::Max((D4 - D3) + (D5 - D6), 1e-8f);
        OutClosest = B + W * (C - B);
        OutBary = FVector3f(0.f, 1.f - W, W);
        return;
    }

    const float Denom = 1.f / FMath::Max(VA + VB + VC, 1e-8f);
    const float V = VB * Denom;
    const float W = VC * Denom;
    OutClosest = A + AB * V + AC * W;
    OutBary = FVector3f(1.f - V - W, V, W);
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
        OutColor[V] = bHasColors ? FLinearColor(Lod.StaticVertexBuffers.ColorVertexBuffer.VertexColor(V)) : FLinearColor::White;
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
    if (FSkeletalMeshLODInfo* Lod0 = SkelMesh->GetLODInfo(0))
    {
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
            if (bRecomputeNormals)
            {
                Info->BuildSettings.bRecomputeNormals = true;
                Info->BuildSettings.bRecomputeTangents = true;
            }
        }
    }
    SkelMesh->PostEditChange();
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

    // Build 2D pattern positions (scaled cm from UV space) + 3D welded simulation pattern
    TArray<FVector2f> SimPos2D;
    SimPos2D.SetNum(SimUV.Num());
    for (int32 i = 0; i < SimUV.Num(); ++i)
    {
        SimPos2D[i] = FVector2f(SimUV[i].X * 150.f, SimUV[i].Y * 150.f);
    }
    FCollectionClothSimPatternFacade SimPattern = ClothFacade.AddGetSimPattern();
    SimPattern.Initialize(SimPos2D, SimPos, SimTris, INDEX_NONE, SimNrm);

    // Copy skin weights onto Sim3D vertices
    TArrayView<TArray<int32>> DstSimBIdx = ClothFacade.GetSimBoneIndices();
    TArrayView<TArray<float>> DstSimBWgt = ClothFacade.GetSimBoneWeights();
    const int32 NumSim3D = ClothFacade.GetNumSimVertices3D();
    for (int32 i = 0; i < NumSim3D && i < SimBoneIdx.Num(); ++i)
    {
        DstSimBIdx[i] = SimBoneIdx[i];
        DstSimBWgt[i] = SimBoneWgt[i];
    }

    // Author MaxDistance weight map from Sim vertex color R channel (0 = pinned shoulder/collar, 1 = free hem)
    const FName MaxDistanceName(TEXT("MaxDistance"));
    ClothFacade.AddWeightMap(MaxDistanceName);
    TArrayView<float> MaxDistMap = ClothFacade.GetWeightMap(MaxDistanceName);
    for (int32 i = 0; i < MaxDistMap.Num() && i < SimCol.Num(); ++i)
    {
        const float RawMask = FMath::Clamp(SimCol[i].R, 0.f, 1.f);
        MaxDistMap[i] = (RawMask < 0.02f) ? 0.f : RawMask;
    }

    // Generate geodesic Long-Range Attachment (LRA) tethers from pinned kinematic collar/shoulder vertices
    FClothEngineTools::GenerateTethers(Collection, MaxDistanceName, true, FVector2f(0.f, MaxDistanceScaleCm));

    // Populate thick Render Pattern driven by the single-sided Sim proxy via barycentric ProxyDeformer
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
    const TConstArrayView<FVector3f> Sim3DNrm = ClothFacade.GetSimNormal();
    const TConstArrayView<FIntVector3> Sim3DTris = ClothFacade.GetSimIndices3D();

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

        // Find nearest simulation triangle for single-influence proxy deformation
        float BestDistSq = FLT_MAX;
        int32 BestTri = 0;
        FVector3f BestBary(1.f, 0.f, 0.f);
        FVector3f BestClosest = Sim3DPos[0];
        const FVector3f& P = RenPos[rv];
        for (int32 t = 0; t < Sim3DTris.Num(); ++t)
        {
            const FIntVector3& Tri = Sim3DTris[t];
            FVector3f Closest, Bary;
            ComputeClosestPointOnTriangle(P, Sim3DPos[Tri.X], Sim3DPos[Tri.Y], Sim3DPos[Tri.Z], Closest, Bary);
            const float DistSq = FVector3f::DistSquared(P, Closest);
            if (DistSq < BestDistSq)
            {
                BestDistSq = DistSq;
                BestTri = t;
                BestBary = Bary;
                BestClosest = Closest;
            }
        }

        const FIntVector3& BT = Sim3DTris[BestTri];
        const FVector3f TriN = (BestBary.X * Sim3DNrm[BT.X] + BestBary.Y * Sim3DNrm[BT.Y] + BestBary.Z * Sim3DNrm[BT.Z]).GetSafeNormal();
        const float SignedDist = FVector3f::DotProduct(P - BestClosest, TriN);

        DstSimIdx[rv] = { BT };
        DstPosBary[rv] = { FVector4f(BestBary.X, BestBary.Y, BestBary.Z, SignedDist) };
        DstNrmBary[rv] = { FVector4f(BestBary.X, BestBary.Y, BestBary.Z, SignedDist + 1.f) };
        DstTanBary[rv] = { FVector4f(BestBary.X, BestBary.Y, BestBary.Z, SignedDist) };
        DstDefWgt[rv] = { 1.f };

        // Blend smoothly back to pure skeletal skinning on fully pinned collar vertices (MaxDistance == 0)
        const float AvgMask = (MaxDistMap[BT.X] + MaxDistMap[BT.Y] + MaxDistMap[BT.Z]) / 3.f;
        DstSkinBlend[rv] = (AvgMask < 0.02f) ? 1.f : 0.f;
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
