// Trees and loose rocks that people have changed. The public map lists every one as the
// world began and never changes. The server's `scenery` list says how the present differs.
//
// The forest draws thousands of instances in a few batches. Rebuilding a batch stalls the
// frame, so a changed tree only has its own instances scaled to nothing. Whatever stands
// there now is a separate part at the same foot. Keep it that way when adding new looks.
#include "OpenLegendScene.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/LineBatchComponent.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendGlass.h"
#include "OpenLegendJson.h"

using namespace OpenLegend;

namespace
{
    // Degrees that a cracked tree leans before it goes.
    constexpr double CrackedLean = 2.;
    const FColor CutWood(214, 180, 128), OldWood(112, 92, 72);
}

void AOpenLegendScene::UpdateWorkables(const FObject& View, double Seconds)
{
    // Views arrive a little unevenly. Follow the world clock forward, and only step back
    // when it really did.
    if (Seconds > SceneryClock || SceneryClock - Seconds > FMath::Max(1., ContactClockRate)) SceneryClock = Seconds;
    const auto Rows = View->TryGetField(TEXT("scenery"));
    if (Rows != SceneryRows)
    {
        SceneryRows = Rows;
        TWireStringMap<TSharedPtr<FJsonValue>> Changes;
        for (const auto& Row : Array(View, TEXT("scenery"))) Changes.Add(String(Record(Row), TEXT("id")), Row);
        for (auto& Pair : Workables)
        {
            const auto Change = Changes.FindRef(Pair.Key);
            auto& Shown = Pair.Value.Change;
            if (Change == Shown || (Change && Shown && FJsonValue::CompareEqual(*Change, *Shown))) continue;
            // Only work that goes on in front of the player makes a sound. A tree that comes into
            // view already cut had no row before.
            const auto Cut = [](const TSharedPtr<FJsonValue>& Row) { return NumberOr(Record(Row), TEXT("cut"), 0); };
            const bool bNewCut = Shown && Cut(Change) > Cut(Shown);
            auto Was = Pair.Value.Fall;
            Shown = Change;
            ShowWorkable(Pair.Key, Pair.Value, Record(Change));
            if (bNewCut) ShowNewCut(Pair.Key, Pair.Value);
            if (!Was) continue;
            auto& Now = Pair.Value.Fall;
            if (Now && Now->LandsAt == Was->LandsAt)
            {
                Now->bCracked = Was->bCracked;
                Now->bRushed = Was->bRushed;
                Now->bLanded = Was->bLanded;
            }
            // The server may report the landing a moment before this clock gets there.
            else if (!Was->bLanded && FMath::Abs(SceneryClock - Was->LandsAt) < 3. * ContactClockRate) LandTree(*Was);
        }
    }
    if (!FallingTrees.IsEmpty()) SetActorTickEnabled(true);

    FWorkOutline Next{WorkOutline.Hovered};
    if (const auto Cutting = FFallStrip::Read(Object(Object(Object(View, TEXT("player")), TEXT("action")), TEXT("fallStrip"))))
        Next.Strips.Add(*Cutting);
    for (const FString& Id : FallingTrees) Next.Strips.Add(Workables.FindChecked(Id).Fall->Strip);
    RefreshWorkOutline(MoveTemp(Next));
}

TOptional<AOpenLegendScene::FFallStrip> AOpenLegendScene::FFallStrip::Read(const FObject& Row)
{
    FFallStrip Strip;
    if (!Point(Object(Row, TEXT("position")), Strip.Foot) || !Number(Row, TEXT("heading"), Strip.Heading)
        || !Number(Row, TEXT("length"), Strip.Length) || !Number(Row, TEXT("trunk"), Strip.Trunk)
        || !Number(Row, TEXT("crown"), Strip.Crown)) return {};
    return Strip;
}

bool AOpenLegendScene::FFallStrip::Covers(const FVector& At, double Margin) const
{
    const FVector2D Along(FMath::Sin(Heading), FMath::Cos(Heading)), Offset(At.X - Foot.X, At.Z - Foot.Z);
    const double Reach = Offset | Along, Side = FMath::Abs(Offset ^ Along);
    return Reach > 0. && Reach < Length + Margin && Side < .5 * (2. * Reach < Length ? Trunk : Crown) + Margin;
}

FString AOpenLegendScene::FallWarning(const FObject& View) const
{
    // Warn a little beyond the edge, but not behind the foot, where whoever cut it stands.
    // The server decides who is hurt.
    constexpr double Margin = .5;
    FVector Foot;
    if (FallingTrees.IsEmpty() || !Point(Object(Object(View, TEXT("player")), TEXT("position")), Foot)) return {};
    for (const FString& Id : FallingTrees)
        if (const auto& Fall = *Workables.FindChecked(Id).Fall; Fall.Strip.Covers(Foot, Margin)) return Fall.Warns;
    return {};
}

AOpenLegendScene::FWorkableSize AOpenLegendScene::WorkableSize(const FString& Key, double Height) const
{
    const auto* Sizes = WorkableSizes.Find(Key);
    const auto* Size = Sizes ? Sizes->FindByPredicate([&](const FWorkableSize& Size) { return Height < Size.Below; }) : nullptr;
    return Size ? *Size : FWorkableSize{};
}

void AOpenLegendScene::ShowWorkable(const FString& Id, FWorkable& Workable, const FObject& Change)
{
    // The camera may have been resting against the trunk that goes, or have room for the new one.
    ++TrunksRevision;
    for (const auto& Part : Workable.Parts)
    {
        Scenery.Remove(Part);
        if (Part.IsValid()) Part->DestroyComponent();
    }
    Workable.Parts.Reset();
    Workable.Fall.Reset();
    FallingTrees.Remove(Id);

    auto Now = Workable.Original;
    const bool bOriginal = !Change || Bool(Change, TEXT("original"));
    if (!bOriginal)
    {
        const auto Look = Object(Change, TEXT("look"));
        Now.Key = String(Look, TEXT("appearance"));
        Now.Width = NumberOr(Look, TEXT("width"), 0);
        Now.Height = NumberOr(Look, TEXT("height"), 0);
    }
    Workable.Key = Now.Key;
    Workable.Name = Change ? String(Change, TEXT("name")) : Workable.OriginalName;
    Workable.Width = Now.Width;
    Workable.Height = Now.Height;
    Workable.bTree = CanopyKeys.Contains(Now.Key);
    Workable.Trunk = WorkableSize(Now.Key, Now.Height).Trunk;

    const auto Fall = Object(Change, TEXT("fall"));
    const auto Strip = FFallStrip::Read(Object(Fall, TEXT("strip")));
    const bool bShowOriginal = bOriginal && !Strip;
    if (Workable.bOriginalShown != bShowOriginal)
    {
        Workable.bOriginalShown = bShowOriginal;
        for (const auto& Drawn : Workable.Drawn)
            if (auto* Batch = Drawn.Batch.Get())
            {
                // Same place, no size. This also drops the trunk's camera collision.
                auto At = Drawn.Whole;
                if (!bShowOriginal) At.SetScale3D(FVector::ZeroVector);
                Batch->UpdateInstanceTransform(Drawn.Index, At, false, true, true);
            }
    }
    if (Now.Height <= 0. || Now.Width <= 0.) return;
    if (!bShowOriginal)
    {
        // Without a model of its own, a stump shares the forest's old one. A build without
        // that art draws a low plain shape.
        const FString Key = SceneryArt.Paths.Contains(SceneryArt.VisibleKey(Now)) ? SceneryArt.VisibleKey(Now)
            : FloorForms.IsValidIndex(1) ? FloorForms[1] : FString();
        const FString* Path = SceneryArt.Paths.Find(Key);
        if (auto* Model = Path ? LoadObject<UStaticMesh>(nullptr, **Path) : nullptr)
        {
            const bool bWood = Workable.bTree && Model->ContainsPhysicsTriMeshData(false);
            auto* Part = PlantBatch(Key, *Model, {FTransform(FRotator(0, FSceneryArt::Bearing(Now), 0), FVector::ZeroVector,
                FVector(Now.Width, Now.Width, Now.Height))}, bWood, true);
            // Banks and rocks sit in the soil, as the ones that the map drew do.
            const double Sink = EmbeddedKeys.Contains(Now.Key) ? .16 * Now.Height : 0.;
            Part->SetWorldLocation(ToScene(Now.Foot - FVector(0., Sink, 0.)));
            Scenery.Add(Part);
            Workable.Parts.Add(Part);
        }
        else Workable.Parts.Add(PlainPart(Now.Foot, Now.Width, 2. * Now.Height, OldWood));
    }
    if (Strip)
    {
        const FVector Towards = ToScene(FVector(FMath::Sin(Strip->Heading), 0., FMath::Cos(Strip->Heading))).GetSafeNormal();
        Workable.Fall = FWorkable::FFall{NumberOr(Fall, TEXT("startsAt"), 0), NumberOr(Fall, TEXT("landsAt"), 0),
            FVector::UpVector ^ Towards, *Strip, String(Fall, TEXT("warns"))};
        FallingTrees.Add(Id);
        PoseFallingTree(Workable);
    }
    else if (const int32 Cut = int32(NumberOr(Change, TEXT("cut"), 0))) AddCutMarks(Workable, Now, Cut);
}

// Hinges on the foot. The tree gathers speed as it goes, so someone who arrives late sees
// it at the same angle as everyone else.
void AOpenLegendScene::PoseFallingTree(FWorkable& Workable) const
{
    const auto& Fall = *Workable.Fall;
    double Share = FMath::Clamp((SceneryClock - Fall.StartsAt) / FMath::Max(1., Fall.LandsAt - Fall.StartsAt), 0., 1.);
    if (IsGlassMotionReduced()) Share = Share > 0. ? 1. : 0.;
    const double Lean = CrackedLean + (90. - CrackedLean) * Share * Share;
    for (const auto& Part : Workable.Parts)
        if (Part.IsValid()) Part->SetWorldRotation(FQuat(Fall.Axis, FMath::DegreesToRadians(Lean)));
}

UStaticMeshComponent* AOpenLegendScene::PlainPart(const FVector& Foot, double Width, double Height, FColor Color)
{
    auto* Part = NewObject<UStaticMeshComponent>(this);
    Part->SetupAttachment(GetRootComponent());
    Part->SetStaticMesh(BodyShape);
    Part->SetMaterial(0, SolidMaterial(Color));
    Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Part->SetCanEverAffectNavigation(false);
    Part->SetWorldLocation(ToScene(Foot));
    Part->SetWorldScale3D(100. * FVector(Width, Width, Height) / BodyShape->GetBoundingBox().GetSize());
    Part->RegisterComponent();
    return Part;
}

// Started work shows from every side: a widening band of axe cuts around a trunk, or more pieces
// lying around a rock or a stump.
void AOpenLegendScene::AddCutMarks(FWorkable& Workable, const FSceneryPlacement& Placement, int32 Quarters)
{
    if (Workable.bTree)
    {
        FVector Centre = Placement.Foot + FVector(0., FMath::Min(.6, .3 * Placement.Height), 0.);
        // A sapling comes without a size.
        double Trunk = FMath::Max(.05, 2. * Workable.Trunk);
        // Measure the drawn trunk, because trunks lean and are rarely round. A wide sweep finds a
        // thin one that stands beside its foot. Lines from both sides, one way and then the other,
        // give its middle and width. A tree without collision keeps the guess.
        const double Reach = FMath::Max(1., .25 * Placement.Height);
        const auto Side = [&](const FVector& From, double Radius = 0.) -> TOptional<FHitResult>
        {
            FHitResult Hit;
            if (!GetWorld()->SweepSingleByChannel(Hit, ToScene(Centre + From), ToScene(Centre - From), FQuat::Identity, ECC_Camera,
                FCollisionShape::MakeSphere(Radius), FCollisionQueryParams(NAME_None, true)) || SceneryOf(Hit) != Placement.Id) return {};
            return Hit;
        };
        const FVector East(Reach, 0., 0.), South(0., 0., Reach);
        for (const FVector& From : {East, South, -East, -South})
            if (const auto Found = Side(From, 40.))
            {
                const FVector Inside = ToWorld(Found->ImpactPoint - 3. * Found->ImpactNormal);
                Centre = FVector(Inside.X, Centre.Y, Inside.Z);
                break;
            }
        for (const FVector& From : {East, South})
        {
            const auto Near = Side(From), Far = Side(-From);
            if (!Near || !Far) continue;
            const FVector A = ToWorld(Near->ImpactPoint), B = ToWorld(Far->ImpactPoint);
            Centre += (.5 * (A + B) - Centre) * FVector(1., 0., 1.);
            Trunk = FVector::Dist(A, B);
        }
        const FString Key(TEXT("cut-mark"));
        auto* Model = WorkModel(Key);
        if (!Model)
        {
            Workable.Parts.Add(PlainPart(Centre, 1.16 * Trunk, .09 * (1 + Quarters), CutWood));
            return;
        }
        constexpr int32 Marks = 9;
        // Each overlaps the next one a little.
        const double Wide = 1.35 * UE_PI * Trunk / Marks;
        TArray<FTransform> Band;
        for (int32 I = 0; I < Marks; ++I)
        {
            const double Angle = Placement.Seed + UE_TWO_PI * I / Marks, Tall = (.05 + .035 * Quarters) * (1. + .15 * FMath::Sin(2.4 * I));
            const FVector From(FMath::Cos(Angle), 0., FMath::Sin(Angle)), Out = ToScene(From).GetSafeNormal();
            const auto Bark = Side(Reach * From);
            // Bark is rough, so its own slope counts only in part.
            const FVector Away = Bark ? (Out + Bark->ImpactNormal).GetSafeNormal() : Out;
            Band.Emplace(FRotationMatrix::MakeFromYZ(Away, FVector::UpVector).ToQuat(),
                Bark ? FVector(Bark->ImpactPoint) : ToScene(Centre + .5 * Trunk * From), FVector(Wide, Wide, Tall));
        }
        auto* Part = PlantBatch(Key, *Model, Band, false, false);
        Scenery.Add(Part);
        Workable.Parts.Add(Part);
        return;
    }
    // The same pieces that its blows throw.
    const auto* Kind = WorkLooks.Kind(Placement.Key, {});
    const FString Key = Kind ? TEXT("bit.") + Kind->Piece : FString();
    auto* Model = Kind ? WorkModel(Key) : nullptr;
    if (!Model) return;
    const double Across = FMath::Max(1., Model->GetBoundingBox().GetSize().GetMax());
    FRandomStream Random(int32(1000. * Placement.Seed) + 17);
    TArray<FTransform> Pieces;
    for (int32 I = 0; I < 5 * Quarters; ++I)
    {
        const double Angle = Placement.Seed + 2.399963 * I, Size = FMath::Lerp(.05, .17, FMath::Square(Random.FRand()));
        const FVector Lies = Placement.Foot + FVector(FMath::Cos(Angle), 0., FMath::Sin(Angle))
            * (.5 * Placement.Width + Random.FRandRange(.02f, .4f));
        // Each rests a little into the grass.
        Pieces.Emplace(FRotator(Random.FRandRange(-40.f, 40.f), Random.FRandRange(0.f, 360.f), Random.FRandRange(-40.f, 40.f)),
            ToScene(FVector(Lies.X, GroundAt(Lies.X, Lies.Z, Lies.Y) + .2 * Size, Lies.Z)), FVector(100. * Size / Across));
    }
    auto* Part = PlantBatch(Key, *Model, Pieces, false, true);
    Scenery.Add(Part);
    Workable.Parts.Add(Part);
}

TOptional<AOpenLegendScene::FSceneryHit> AOpenLegendScene::SceneryAt(const FVector& Start, const FVector& Direction,
    double MaxDistance) const
{
    TOptional<FSceneryHit> Nearest;
    const FVector2D Flat(Direction);
    const double Run = Flat.SizeSquared();
    for (const auto& Pair : Workables)
    {
        const auto& Object = Pair.Value;
        if (Object.Name.IsEmpty() || Object.Height <= 0.) continue;
        const FVector Foot = ToScene(Object.Original.Foot);
        const double Radius = 100. * (Object.bTree ? FMath::Max(.35, Object.Trunk) : FMath::Max(.25, .5 * Object.Width));
        double From = 0., To = MaxDistance;
        const auto Keep = [&](double A, double B) { From = FMath::Max(From, FMath::Min(A, B)); To = FMath::Min(To, FMath::Max(A, B)); };
        const FVector2D Offset(Start - Foot);
        if (Run > UE_DOUBLE_SMALL_NUMBER)
        {
            const double Half = (Offset | Flat) / Run;
            const double Inside = Half * Half - (Offset.SizeSquared() - Radius * Radius) / Run;
            if (Inside < 0.) continue;
            Keep(-Half - FMath::Sqrt(Inside), -Half + FMath::Sqrt(Inside));
        }
        else if (Offset.SizeSquared() > Radius * Radius) continue;
        const double Low = Foot.Z - Start.Z, High = Low + 100. * Object.Height;
        if (FMath::Abs(Direction.Z) > UE_DOUBLE_SMALL_NUMBER) Keep(Low / Direction.Z, High / Direction.Z);
        else if (Low > 0. || High < 0.) continue;
        if (From > To) continue;
        MaxDistance = From;
        Nearest = FSceneryHit{Pair.Key, Start + From * Direction};
    }
    return Nearest;
}

// Drawn trunks are thicker and more crooked than the cylinder above, and stop the pointer
// before it gets there.
FString AOpenLegendScene::SceneryOf(const FHitResult& Hit) const
{
    const auto* Batch = Cast<UHierarchicalInstancedStaticMeshComponent>(Hit.GetComponent());
    if (!Batch) return {};
    for (const auto& Pair : Workables)
    {
        const auto& Object = Pair.Value;
        if (!Object.Name.IsEmpty() && (Object.Parts.Contains(Batch) || Object.Drawn.ContainsByPredicate(
            [&](const FWorkable::FDrawn& Drawn) { return Drawn.Batch == Batch && Drawn.Index == Hit.Item; })))
            return Pair.Key;
    }
    return {};
}

FString AOpenLegendScene::SceneryName(const FString& Id) const
{
    const auto* Object = Workables.Find(Id);
    FString Name = Object ? Object->Name : FString();
    if (!Name.IsEmpty()) Name[0] = FChar::ToUpper(Name[0]);
    return Name;
}

FString AOpenLegendScene::OwnWorkedScenery() const
{
    const auto* Own = Strokes.Find(FString());
    return Own ? Own->Scenery : FString();
}

double AOpenLegendScene::GroundAt(double X, double Z, double Otherwise) const
{
    const FVector At(X, 0., Z);
    for (const auto& Surface : Surfaces)
        if (Surface.bTerrain && Surface.Contains(At)) return Surface.HeightAt(At);
    return Otherwise;
}

void AOpenLegendScene::SetHoveredScenery(const FString& Id)
{
    RefreshWorkOutline({Workables.Contains(Id) ? Id : FString(), WorkOutline.Strips});
}

// Draws a ring around the object under the pointer, and the ground that trees will land on.
// Both follow the slope.
void AOpenLegendScene::RefreshWorkOutline(FWorkOutline Next)
{
    if (Next == WorkOutline) return;
    WorkOutline = MoveTemp(Next);
    if (!WorkOutlineLines)
    {
        WorkOutlineLines = NewObject<ULineBatchComponent>(this);
        WorkOutlineLines->SetupAttachment(GetRootComponent());
        WorkOutlineLines->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        WorkOutlineLines->RegisterComponent();
        WorkOutlineLines->SetComponentTickEnabled(false);
    }
    WorkOutlineLines->Flush();
    const auto Draw = [&](TConstArrayView<FVector2D> Corners, double Height, const FLinearColor& Color)
    {
        const auto Rest = [&](const FVector2D& At)
        { return ToScene(FVector(At.X, GroundAt(At.X, At.Y, Height) + .06, At.Y)); };
        for (int32 I = 0; I < Corners.Num(); ++I)
        {
            const FVector2D A = Corners[I], B = Corners[(I + 1) % Corners.Num()];
            const int32 Steps = FMath::Max(1, FMath::CeilToInt(FVector2D::Distance(A, B)));
            for (int32 Step = 0; Step < Steps; ++Step)
                WorkOutlineLines->BatchedLines.Emplace(Rest(FMath::Lerp(A, B, double(Step) / Steps)),
                    Rest(FMath::Lerp(A, B, double(Step + 1) / Steps)), Color, -1.f, 2.f, SDPG_World);
        }
    };
    if (const auto* Object = Workables.Find(WorkOutline.Hovered))
    {
        constexpr int32 Sides = 20;
        // Trunks spread at the foot.
        const double Radius = Object->bTree ? FMath::Max(.45, 1.5 * Object->Trunk) : FMath::Max(.3, .58 * Object->Width);
        TArray<FVector2D, TInlineAllocator<Sides>> Ring;
        for (int32 I = 0; I < Sides; ++I)
            Ring.Emplace(Object->Original.Foot.X + Radius * FMath::Cos(UE_DOUBLE_TWO_PI * I / Sides),
                Object->Original.Foot.Z + Radius * FMath::Sin(UE_DOUBLE_TWO_PI * I / Sides));
        Draw(Ring, Object->Original.Foot.Y, FLinearColor(FColor(207, 223, 182)));
    }
    for (const auto& Strip : WorkOutline.Strips)
    {
        const FVector2D Along(FMath::Sin(Strip.Heading), FMath::Cos(Strip.Heading)), Across(Along.Y, -Along.X);
        const auto At = [&](double Reach, double Side)
        { return FVector2D(Strip.Foot.X, Strip.Foot.Z) + Along * Reach + Across * Side; };
        const double Half = .5 * Strip.Length, Trunk = .5 * Strip.Trunk, Crown = .5 * Strip.Crown;
        const FVector2D Corners[] = {At(0, -Trunk), At(Half, -Trunk), At(Half, -Crown), At(Strip.Length, -Crown),
            At(Strip.Length, Crown), At(Half, Crown), At(Half, Trunk), At(0, Trunk)};
        Draw(Corners, Strip.Foot.Y, FLinearColor(FColor(240, 190, 118)));
    }
    WorkOutlineLines->UpdateBounds();
    WorkOutlineLines->MarkRenderStateDirty();
}
