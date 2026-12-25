#include "OpenLegendOutcrop.h"

#include "GameFramework/Actor.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "OpenLegendCoordinates.h"
#include "ProceduralMeshComponent.h"

namespace OpenLegend
{
namespace
{
    constexpr int32 Slices = 10;
    constexpr int32 Top = 4;
    // Leave the middle of each landing exactly on its support. Only the outer
    // shoulder drops, within the previous maximum lip clearance.
    constexpr double ScarLipAllowance = .145;
    const FIntPoint Sides[] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};

    struct FSection
    {
        TArray<FVector> Vertices, Normals;
        TArray<FVector2D> UV;
        TArray<FProcMeshTangent> Tangents;
        TArray<FLinearColor> Colors;
        TArray<int32> Indices;
        TMap<FVector, int32> Seams[5];
        double BaseHeight = 0.;

        int32 Vertex(const FVector& Point, int32 Face, bool bSeam = false)
        {
            const FVector Position = ToScene(Point);
            if (bSeam)
            {
                if (const int32* Index = Seams[Face].Find(Position)) return *Index;
                Seams[Face].Add(Position, Vertices.Num());
            }
            Normals.Add(FVector::ZeroVector);
            // OutdoorSurface reads red for the fracture style and green for
            // height above local earth. Blue distinguishes these from props.
            Colors.Emplace(0.f, float(FMath::Clamp((Point.Y - BaseHeight) / 1.25, 0., 1.)), 0.f);
            UV.Emplace(0., 0.);
            Tangents.Emplace(Face < 2 ? FVector::ForwardVector : -FVector::RightVector, Face == 0 || Face == 3);
            return Vertices.Add(Position);
        }

        void Triangle(int32 A, int32 B, int32 C, const FVector& Outward = FVector::ZeroVector)
        {
            // Procedural mesh indices wind clockwise when viewed from outside.
            const FVector AreaNormal = FVector::CrossProduct(Vertices[C] - Vertices[A], Vertices[B] - Vertices[A]);
            if (AreaNormal.IsNearlyZero()) return;
            FVector Normal = AreaNormal;
            if (FVector::DotProduct(Normal, Outward) < 0.)
            {
                Swap(B, C);
                Normal = -Normal;
            }
            Indices.Append({A, B, C});
            for (const int32 I : {A, B, C}) Normals[I] += Normal;
        }

        void Quad(int32 A, int32 B, int32 C, int32 D, const FVector& Outward)
        {
            Triangle(A, B, C, Outward);
            Triangle(A, C, D, Outward);
        }

        void BlendWallNormals()
        {
            // A weathered rim rolls over into the wall. Join only the
            // coincident rim vertices, leaving the next row on either side
            // to follow the measured slope of that face.
            TMap<FVector, FVector> WallNormals;
            for (int32 Face = 0; Face <= Top; ++Face)
            for (const auto& Seam : Seams[Face])
            {
                if (auto* Combined = WallNormals.Find(Seam.Key)) *Combined += Normals[Seam.Value];
                else WallNormals.Add(Seam.Key, Normals[Seam.Value]);
            }
            for (int32 Face = 0; Face <= Top; ++Face)
            for (const auto& Seam : Seams[Face])
                Normals[Seam.Value] = WallNormals.FindChecked(Seam.Key);
        }
    };

    using FBlocksByTile = TMap<FIntPoint, const FOutcropBlock*>;

    struct FShoulder
    {
        double LipDrop, BendDrop;
    };

    // Attermire Scar's sloping returns meet much shallower flanks. For the
    // returns use Poly Haven Rock Moss Set 01 (CC0). For each transect,
    // measure the highest point within 10%, 16% and 28% of the named edge,
    // in a strip +/-10% wide. Drops below the last landmark are in metres
    // per metre of scan width. See the South Ridge study for source details.
    FShoulder ShoulderAt(bool bReturn, bool bAcrossX, double Along)
    {
        const auto Fit = [Along](FShoulder Left, FShoulder Right)
        {
            return FShoulder{FMath::Lerp(Left.LipDrop, Right.LipDrop, Along),
                FMath::Lerp(Left.BendDrop, Right.BendDrop, Along)};
        };
        if (bReturn)
        {
            // rock06 +X, at 35% and 65% of Z. A deep break at just one end.
            if (bAcrossX) return Fit({.330, .226}, {.072, .005});
            // rock01 +X, at 50% and 65% of Z.
            return Fit({.221, .171}, {.276, .135});
        }
        // Follow the crest of rock10 (Set 02) along the entire exposed run.
        // Highest Y in the outer 30% of -X and +Z respectively, in strips
        // +/-6% about the midpoints of ten equal intervals in the XZ box.
        constexpr double West[] = {.451,.536,.566,.575,.600,.650,.685,.715,.721,.670};
        constexpr double South[] = {.554,.649,.721,.803,.841,.834,.760,.714,.676,.456};
        const double* Crest = bAcrossX ? West : South;
        const double P = FMath::Clamp(10. * Along - .5, 0., 9.);
        const int32 I = FMath::Min(8, FMath::FloorToInt32(P));
        const double Drop = .850 - FMath::Lerp(Crest[I], Crest[I + 1], P - I);
        // Scale the transect once. Clipping each lower point creates a flat ledge.
        const double Lip = ScarLipAllowance * Drop / (.850 - (bAcrossX ? .451 : .456));
        // Carry the bend-to-lip ratio of the shallow Set 01 sections
        // (rock01 +Z at 35% X, rock02 -Z at 20% X) through the new crest.
        return {Lip, Lip * (bAcrossX ? .065 / .131 : .058 / .089)};
    }

    // Fit one measured descent between two landings. Rock Moss Set 02,
    // rock09 (StoneF), highest Y along X. The upper lip uses 10% bins
    // centred at 35/45/55/65% in strips at 50 and 65% Z (+/-10%).
    // Turn the steeper flank up against the wall below it. Its 5% bins
    // centre on 57.5/67.5/77.5/87.5% in strips at 60 and 65% Z (+/-5%).
    struct FDescent
    {
        double Upper = 0., Lower = 0., Along = -1., Across = 0.;

        void Consider(const FOutcropBlock& A, const FOutcropBlock& B, const FVector2D& At)
        {
            if (A.High == B.High || A.Low >= B.High || B.Low >= A.High) return;
            const FVector2D Step(B.X - A.X, B.Z - A.Z);
            const FVector2D Offset = At - FVector2D(A.X, A.Z);
            const double Reach = 2. * FVector2D::DotProduct(Offset, Step);
            // Zero is a measured endpoint. Dropping it puts an isolated
            // notch halfway along the exposed side of every sloping tile.
            const double TopY = FMath::Max(A.High, B.High), BaseY = FMath::Min(A.High, B.High);
            const double Strip = .5 + (A.High > B.High ? 1. : -1.) * (Offset.Y * Step.X - Offset.X * Step.Y);
            // Both owners (including diagonal neighbours) choose the same
            // nearest joint, then the highest lip, deepest fall and strip.
            if (Reach < Along || (Reach == Along && (TopY < Upper ||
                (TopY == Upper && (BaseY > Lower || (BaseY == Lower && Strip <= Across)))))) return;
            Upper = TopY;
            Lower = BaseY;
            Along = Reach;
            Across = Strip;
        }

        double Height(double Y, double Radius, double Foot, double Default) const
        {
            // Beyond the endpoint, join back to the free-edge transect.
            if (Along <= 0.) return FMath::Lerp(Y, Default, -Along);
            if (Y > Upper || Y <= Foot || Lower <= Foot) return Default;
            const auto Scan = [this](int32 I)
            {
                constexpr double Left[] = {.803, .685, .656, .623, .644, .604, .483, .327};
                constexpr double Right[] = {.836, .758, .675, .623, .644, .597, .461, .145};
                return FMath::Lerp(Left[I], Right[I], Across);
            };
            const double T = 3. * Radius * Along;
            const int32 I = FMath::Min(2, FMath::FloorToInt32(T));
            const double Down = Scan(0) - FMath::Lerp(Scan(I), Scan(I + 1), T - I);
            const double Up = Scan(4) - FMath::Lerp(Scan(4 + I), Scan(5 + I), T - I);
            // Keep the full measured flank only against taller faces. Inside
            // the lower landing's inner ring the lift stays below 14 cm.
            // Leave at least 10% of the rise for the intervening wall rows.
            const double Span = FMath::Min(ScarLipAllowance, .45 * (Upper - Lower));
            const double Fit = FMath::Min(1., (.9 * (Upper - Lower) - Span) / (Scan(4) - Scan(7)));
            const double Toe = Lower + Fit * Up;
            const double Lip = Upper - Span * Down / (Scan(0) - Scan(3));
            if (Y <= Lower) return FMath::Lerp(Foot, Toe, (Y - Foot) / (Lower - Foot));
            return FMath::Lerp(Toe, Lip, (Y - Lower) / (Upper - Lower));
        }
    };

    // Use the prepared rock faces on returns, Coastal Cliff along the run. Each sample
    // measures recess from the outermost rib in that scan. The crop includes
    // both endpoints, and the rows run from the foot up to the lip.
    constexpr int32 ScanWidth = 64, ScanRows = 48;
    double ScanSetback(TConstArrayView<uint8> Scan, int32 Face, double Along, double Elevation)
    {
        const double U = FMath::Clamp(Along, 0., 1.) * (ScanWidth - 1);
        const double V = FMath::Clamp(Elevation, 0., 1.) * (ScanRows - 1);
        const int32 X = FMath::Min(ScanWidth - 2, FMath::FloorToInt32(U));
        const int32 Y = FMath::Min(ScanRows - 2, FMath::FloorToInt32(V));
        const auto Row = [&](int32 J)
        {
            const int32 A = (Face * ScanRows + J) * ScanWidth + X;
            return FMath::Lerp(double(Scan[A]), double(Scan[A + 1]), U - X);
        };
        return FMath::Lerp(Row(Y), Row(Y + 1), V - Y) / 255.;
    }

    // Outer reach of the lower and upper transects through the prepared
    // Coastal Cliff 02 scan (StoneA), in metres per metre of span. Maximum
    // glTF Z in each tenth of X, at Y = 0 and .60 (+/- .05). Align across
    // the complete run so a new support doesn't restart the face.
    double Setback(double Along, double Elevation)
    {
        constexpr double Foot[] = {.093, .104, .085, .050, .033, .046, .037, .103, .082, .061};
        constexpr double Lip[] = {.056, .083, .071, .031, .016, .032, .034, .066, .080, .054};
        const double Position = FMath::Clamp(Along * 10. - .5, 0., 9.);
        const int32 I = FMath::Min(8, FMath::FloorToInt32(Position));
        return .104 - FMath::Lerp(FMath::Lerp(Foot[I], Foot[I+1], Position - I),
            FMath::Lerp(Lip[I], Lip[I+1], Position - I), Elevation);
    }

    // Rock Moss Set 02, rock10 (StoneD). In the scan's unit XZ box,
    // measure each flank from its side and each exposed corner from
    // the nearest diagonal tangent (half the minimum summed distances).
    // Four 10 cm bands centred at Y = .10, .30, .50 and .70 m.
    double EdgeCut(const FVector2D& Inward, double Elevation)
    {
        const bool bWest = Inward.X > 0., bNorth = Inward.Y > 0.;
        constexpr double Flank[][4] = {
            {.003,.003,.049,.210}, {.023,.003,.000,.082},
            {.027,.000,.042,.309}, {.004,.008,.044,.106}};
        constexpr double Corner[][4] = {
            {.108,.121,.178,.361}, {.289,.220,.209,.304},
            {.084,.089,.111,.181}, {.176,.180,.187,.226}};
        const double* Profile = Inward.X == 0. ? Flank[bNorth ? 2 : 3]
            : Inward.Y == 0. ? Flank[bWest ? 0 : 1]
            : Corner[(bNorth ? 0 : 2) + (bWest ? 0 : 1)];
        const double T = 3. * Elevation;
        const int32 I = FMath::Min(2, FMath::FloorToInt32(T));
        // Each corner reaches its largest cut in the upper band. Fit its
        // own section to the return instead of leaving the far end square.
        const double Reach = Inward.X != 0. && Inward.Y != 0. ? Profile[3] : .309;
        return FMath::Lerp(Profile[I], Profile[I + 1], T - I) / Reach;
    }

    // Every touching face evaluates the same edge from the same neighbours.
    // Where two supports meet, retreat only above the lower landing.
    struct FSite
    {
        FVector2D At, Inward, NeighborTop;
        TArray<double, TInlineAllocator<8>> Bounds;
        double Low, High, Foot, AlongX, AlongZ;
        FIntPoint Span;
        FVector2D Bed;
        FShoulder Shoulder{};
        FDescent Descent;
        TConstArrayView<uint8> Scan;

        FVector Point(double Y) const
        {
            const FVector2D Exposed(Y > NeighborTop.X || NeighborTop.X == Low ? Inward.X : 0.,
                Y > NeighborTop.Y || NeighborTop.Y == Low ? Inward.Y : 0.);
            const bool bCorner = Exposed.X != 0. && Exposed.Y != 0.;
            const double Cut = EdgeCut(Exposed, (Y - Low) / (High - Low));
            const double Lip = Y == High ? Y - Shoulder.LipDrop : Y;
            const double Height = Descent.Height(Y, 1., Foot, Lip);
            const auto Retreat = [&](bool bAcrossX, double Across, double Landing, double Along)
            {
                if (Across == 0. || Landing >= High || (Y <= Landing && Landing > Low)) return 0.;
                const double Fit = (Y - Landing) / (High - Landing);
                // Scale the whole measured section into the clearance. Clipping
                // the combined depths erases the ribs on the steepest flanks.
                const double Limit = bCorner ? .198 : ScarLipAllowance;
                const bool bLong = bAcrossX ? Span.Y > Span.X : Span.X > Span.Y;
                const double Depth = Scan.IsEmpty() ? Setback(Along, Fit) / .088 :
                    ScanSetback(Scan, bLong ? 2 : int32(bAcrossX), Along, (Height - Bed.X) / (Bed.Y - Bed.X));
                // At a free corner use the diagonal section of rock10 to
                // turn the face. Keep the ribs on either side of the turn.
                const double Relief = bCorner ? .035 : (Scan.IsEmpty() ? .088 : .11);
                double Inset = (Limit - Relief) * Cut + Relief * Depth;
                // At the end of a step the continuing wall must not jump
                // sideways as soon as it clears the next landing. Carry
                // its section up to the measured corner over the rise.
                const double Adjacent = bAcrossX ? NeighborTop.Y : NeighborTop.X;
                if (bCorner && Adjacent > Landing)
                {
                    const FVector2D Side = bAcrossX ? FVector2D(Across, 0.) : FVector2D(0., Across);
                    const double Flank = EdgeCut(Side, (Y - Low) / (High - Low));
                    const double Rib = Scan.IsEmpty() ? .088 : .11;
                    Inset = FMath::Lerp((ScarLipAllowance - Rib) * Flank + Rib * Depth,
                        Inset, (Y - Adjacent) / (High - Adjacent));
                }
                return Across * Inset * (Landing > Low ? Fit : 1.);
            };
            const double DX = Retreat(true, Inward.X, NeighborTop.X, AlongZ);
            const double DZ = Retreat(false, Inward.Y, NeighborTop.Y, AlongX);
            return FVector(At.X + DX, Height, At.Y + DZ);
        }
    };

    // Store each tile's extent along both axes. Compute once for the whole
    // formation, rather than walking to either end for every vertex.
    struct FSpan
    {
        FIntPoint First, Last, Section;
        FVector2D Bed;
    };

    TMap<FIntPoint, FSpan> FindSpans(const FBlocksByTile& ByTile)
    {
        TMap<FIntPoint, FSpan> Spans;
        // Batch nearby formations, but always keep one connected ledge
        // together. Its shared lighting and weathering cross chunk edges.
        TArray<FIntPoint> Pending;
        for (const auto& Pair : ByTile)
        {
            if (Spans.Contains(Pair.Key)) continue;
            const FIntPoint Section(Pair.Key.X / 16, Pair.Key.Y / 16);
            Pending.Reset();
            Pending.Add(Pair.Key);
            FVector2D Bed(Pair.Value->Low, Pair.Value->High);
            Spans.Add(Pair.Key, {Pair.Key, Pair.Key, Section, Bed});
            for (int32 I = 0; I < Pending.Num(); ++I)
            for (const FIntPoint& Side : Sides)
            {
                const FIntPoint Next = Pending[I] + Side;
                const auto* Neighbor = ByTile.FindRef(Next);
                if (!Neighbor || Spans.Contains(Next)) continue;
                Bed.X = FMath::Min(Bed.X, Neighbor->Low);
                Bed.Y = FMath::Max(Bed.Y, Neighbor->High);
                Spans.Add(Next, {Next, Next, Section, Bed});
                Pending.Add(Next);
            }
            // One vertical projection across steps, independent of traversal order.
            for (const auto& Tile : Pending) Spans.FindChecked(Tile).Bed = Bed;
        }
        for (const auto& Pair : ByTile)
        for (const FIntPoint Step : {FIntPoint(1, 0), FIntPoint(0, 1)})
        {
            if (ByTile.Contains(Pair.Key - Step)) continue;
            FIntPoint End = Pair.Key;
            while (ByTile.Contains(End + Step)) End += Step;
            for (FIntPoint At = Pair.Key; At != End + Step; At += Step)
            {
                auto& Span = Spans.FindChecked(At);
                const int32 Axis = Step.Y;
                Span.First[Axis] = Pair.Key[Axis];
                Span.Last[Axis] = End[Axis];
            }
        }
        return Spans;
    }

    FSite SiteAt(const FOutcropBlock& Block, int32 I, int32 J, const FBlocksByTile& ByTile,
        const TMap<FIntPoint, FSpan>& Spans)
    {
        FSite Site;
        Site.At = FVector2D(Block.X - .5 + double(I) / Slices, Block.Z - .5 + double(J) / Slices);
        const int32 DX = I == 0 ? -1 : I == Slices ? 1 : 0;
        const int32 DZ = J == 0 ? -1 : J == Slices ? 1 : 0;
        const FIntPoint Tile(Block.X, Block.Z);
        Site.Low = Site.Foot = Block.Low;
        Site.High = Block.High;
        Site.Inward = FVector2D(-DX, -DZ);
        Site.NeighborTop = FVector2D(-TNumericLimits<double>::Max(), -TNumericLimits<double>::Max());
        FIntPoint Summit = Tile;
        for (int32 X = 0; X <= FMath::Abs(DX); ++X)
        for (int32 Z = 0; Z <= FMath::Abs(DZ); ++Z)
        {
            const FIntPoint OtherTile = Tile + FIntPoint(X * DX, Z * DZ);
            if (const auto* Other = ByTile.FindRef(OtherTile))
            {
                if (X) Site.NeighborTop.X = FMath::Max(Site.NeighborTop.X, Other->High);
                if (Z) Site.NeighborTop.Y = FMath::Max(Site.NeighborTop.Y, Other->High);
                Site.Bounds.Append({Other->Low, Other->High});
                Site.Low = FMath::Min(Site.Low, Other->Low);
                // Anchor every incident wall before lifting the lower landing.
                Site.Foot = FMath::Max(Site.Foot, Other->Low);
                if (Other->High > Site.High || (Other->High == Site.High &&
                    (OtherTile.X < Summit.X || (OtherTile.X == Summit.X && OtherTile.Y < Summit.Y))))
                    Summit = OtherTile;
                Site.High = FMath::Max(Site.High, Other->High);
                for (const FIntPoint& Side : Sides)
                    if (const auto* Next = ByTile.FindRef(OtherTile + Side))
                        Site.Descent.Consider(*Other, *Next, Site.At);
            }
        }
        const FSpan& Span = Spans.FindChecked(Summit);
        Site.Span = Span.Last - Span.First;
        Site.Bed = Span.Bed;
        Site.AlongX = (Site.At.X - Span.First.X + .5) / (1. + Span.Last.X - Span.First.X);
        Site.AlongZ = (Site.At.Y - Span.First.Y + .5) / (1. + Span.Last.Y - Span.First.Y);
        const bool bStepX = DX && Site.NeighborTop.X > Site.Low && Site.NeighborTop.X < Site.High;
        const bool bStepZ = DZ && Site.NeighborTop.Y > Site.Low && Site.NeighborTop.Y < Site.High;
        const bool bAcrossX = bStepX || (!bStepZ && DX && Site.NeighborTop.X < Site.High);
        Site.Shoulder = ShoulderAt(bStepX || bStepZ, bAcrossX, bAcrossX ? Site.AlongZ : Site.AlongX);
        // Keep shared flat seams at exactly the support elevation. Allow
        // the shoulder to descend only into an exposed part of the wall.
        double Base = Site.Low;
        for (const double Y : Site.Bounds)
            if (Y < Site.High) Base = FMath::Max(Base, Y);
        const bool bExposed = (DX && Site.NeighborTop.X < Site.High) || (DZ && Site.NeighborTop.Y < Site.High);
        const double Clearance = bExposed ? FMath::Min(ScarLipAllowance, .6 * (Site.High - Base)) : 0.;
        const double Fit = FMath::Min(1., Clearance / Site.Shoulder.LipDrop);
        Site.Shoulder.LipDrop *= Fit;
        Site.Shoulder.BendDrop *= Fit;
        Site.NeighborTop.X = FMath::Max(Site.Low, Site.NeighborTop.X);
        Site.NeighborTop.Y = FMath::Max(Site.Low, Site.NeighborTop.Y);
        return Site;
    }

    using FSiteGrid = FSite[Slices + 1][Slices + 1];

    // Use the same edge for cap and wall. Between the cut corners limit
    // each turn so the cap fan cannot fold through the next face. The
    // nearest rim is .5 - .198 m from the centre, the widest run .5 m,
    // so a perpendicular shift below .302/.5 of the step keeps its winding.
    FVector EdgePoint(const FSiteGrid& Sites, int32 X, int32 Z, double Height)
    {
        FVector At = Sites[X][Z].Point(Height);
        const bool bAlongX = X > 0 && X < Slices;
        const int32 I = bAlongX ? X : Z;
        if (I == 0 || I == Slices) return At;
        const auto Sample = [&](int32 J)
        {
            return (bAlongX ? Sites[J][Z] : Sites[X][J]).Point(Height);
        };
        const int32 Along = bAlongX ? 0 : 2, Across = 2 - Along;
        const FVector First = Sample(0), Last = Sample(Slices);
        At[Along] = FMath::Lerp(First[Along], Last[Along], double(I) / Slices);
        const double Step = .60 * (Last[Along] - First[Along]) / Slices;
        double Previous = First[Across];
        for (int32 J = 1; J <= I; ++J)
        {
            const double Remaining = (Slices - J) * Step;
            const double Depth = J == I ? At[Across] : Sample(J)[Across];
            Previous = FMath::Clamp(Depth, FMath::Max(Previous - Step, Last[Across] - Remaining),
                FMath::Min(Previous + Step, Last[Across] + Remaining));
        }
        At[Across] = Previous;
        return At;
    }

    void AddCap(FSection& Mesh, const FSiteGrid& Sites, const FOutcropBlock& Block)
    {
        constexpr int32 RimSize = 4 * Slices;
        int32 Rim[RimSize], Bend[RimSize], Interior[RimSize];
        const FVector Center(Block.X, Block.High, Block.Z);
        for (int32 I = 0; I < Slices; ++I)
        {
            const FIntPoint Edge[] = {{I, 0}, {Slices, I}, {Slices - I, Slices}, {0, Slices - I}};
            for (int32 Side = 0; Side < UE_ARRAY_COUNT(Edge); ++Side)
            {
                const FIntPoint Point = Edge[Side];
                const auto& Site = Sites[Point.X][Point.Y];
                const FVector At = EdgePoint(Sites, Point.X, Point.Y, Block.High);
                const int32 Index = Side * Slices + I;
                Rim[Index] = Mesh.Vertex(At, Top, true);
                // From the scan centre, the 28% landmark is 22/40 of the
                // distance to the 10% lip. Follow the actual cut of the wall.
                FVector Inside = FMath::Lerp(Center, At, .55);
                Inside.Y = Site.Descent.Height(Block.High, .55, Site.Foot, Block.High);
                FVector Knuckle = FMath::Lerp(At, Inside, 6. / 18.);
                Knuckle.Y = Site.Descent.Height(Block.High, .85, Site.Foot,
                    At.Y < Block.High ? Block.High - Site.Shoulder.BendDrop : Block.High);
                Bend[Index] = Mesh.Vertex(Knuckle, Top);
                Interior[Index] = Mesh.Vertex(Inside, Top);
            }
        }
        // Cap and wall share a rim. The centre stays at support height.
        const int32 Middle = Mesh.Vertex(Center, Top);
        for (int32 I = 0; I < RimSize; ++I)
        {
            const int32 Next = (I + 1) % RimSize;
            Mesh.Quad(Rim[I], Rim[Next], Bend[Next], Bend[I], FVector::UpVector);
            Mesh.Quad(Bend[I], Bend[Next], Interior[Next], Interior[I], FVector::UpVector);
            Mesh.Triangle(Interior[I], Interior[Next], Middle, FVector::UpVector);
        }
    }

    struct FRow { double BedHeight; int32 Vertex; };
    using FColumn = TArray<FRow, TInlineAllocator<8>>;

    FColumn WallColumn(FSection& Mesh, const FSiteGrid& Sites, int32 Face,
        int32 X, int32 Z, double Low, double High, bool bSeam)
    {
        const FSite& Site = Sites[X][Z];
        TArray<double, TInlineAllocator<8>> Heights{Low, High};
        const auto Insert = [&](double Y) { if (Y > Low && Y < High) Heights.Add(Y); };
        for (double Height : Site.Bounds) Insert(Height);
        // Adjacent walls can have different lip drops. Sample from shared
        // bounds below both lips so the relief meets vertex for vertex.
        if (!Site.Scan.IsEmpty())
        {
            for (int32 I = 1; I < ScanRows - 1; ++I)
            {
                const double Y = FMath::Lerp(Site.Bed.X, Site.Bed.Y, double(I) / (ScanRows - 1));
                if (Y < Site.High - ScarLipAllowance) Insert(Y);
            }
        }
        Heights.Sort();
        FColumn Column;
        for (int32 I = 0; I < Heights.Num(); ++I)
        {
            const double Y = Heights[I];
            if (I > 0 && Y == Heights[I - 1]) continue;
            // Share lighting across the measured slope at both landings.
            const bool bJoin = Site.Descent.Along == 1. && Low == Site.Descent.Lower
                && High == Site.Descent.Upper && (Y == Low || Y == High);
            Column.Add({Y, Mesh.Vertex(EdgePoint(Sites, X, Z, Y), bJoin ? Top : Face, bJoin || bSeam || Y == High)});
        }
        // Estimate the solid angle hidden by the two neighbouring lips
        // from the final wall, after fitting the scan. An inclined plane
        // cancels out. Only a recessed vertex receives contact shading.
        const FVector Outward(Sides[Face].Y, -Sides[Face].X, 0.);
        for (int32 I = 1; I + 1 < Column.Num(); ++I)
        {
            const int32 Index = Column[I].Vertex;
            const auto Horizon = [&](int32 J)
            {
                const FVector Edge = Mesh.Vertices[Column[J].Vertex] - Mesh.Vertices[Index];
                return FVector::DotProduct(Outward, Edge.GetSafeNormal());
            };
            const double Above = FMath::Max(Horizon(I + 1), Horizon(FMath::Min(I + 3, Column.Num() - 1)));
            const double Below = FMath::Max(Horizon(I - 1), Horizon(FMath::Max(I - 3, 0)));
            Mesh.UV[Index].X = FMath::Max(Mesh.UV[Index].X, Above + Below);
        }
        return Column;
    }

    void AddWall(FSection& Mesh, const FSiteGrid& Sites,
        int32 Face, double Low, double High)
    {
        if (High <= Low) return;
        const FIntPoint Side = Sides[Face];
        const auto ColumnAt = [&](int32 I)
        {
            const int32 X = Side.X == 0 ? I : Side.X > 0 ? Slices : 0;
            const int32 Z = Side.Y == 0 ? I : Side.Y > 0 ? Slices : 0;
            return WallColumn(Mesh, Sites, Face, X, Z, Low, High, I == 0 || I == Slices);
        };
        const auto WallTriangle = [&](int32 A, int32 B, int32 C)
        {
            // Keep the perimeter winding even where a cleft turns across a side.
            if (Face == 1 || Face == 2) Swap(B, C);
            Mesh.Triangle(A, B, C);
        };
        FColumn Left = ColumnAt(0);
        for (int32 I = 1; I <= Slices; ++I)
        {
            FColumn Right = ColumnAt(I);
            int32 L = 0, R = 0;
            while (L + 1 < Left.Num() || R + 1 < Right.Num())
            {
                // Include the exact height of every landing that meets this edge.
                const int32 A = Left[L].Vertex, B = Right[R].Vertex;
                if (R + 1 == Right.Num() || (L + 1 < Left.Num() && Left[L + 1].BedHeight < Right[R + 1].BedHeight))
                    WallTriangle(A, B, Left[++L].Vertex);
                else
                    WallTriangle(A, B, Right[++R].Vertex);
            }
            Left = MoveTemp(Right);
        }
    }

}

TArray<UProceduralMeshComponent*> CreateOutcrops(AActor& Owner, TConstArrayView<FOutcropBlock> Blocks, UMaterialInterface* Paint, bool bScanned)
{
    if (!Paint || Blocks.IsEmpty() || !Owner.GetRootComponent()) return {};
    FBlocksByTile ByTile;
    ByTile.Reserve(Blocks.Num());
    TArray<FOutcropBlock> Rock(Blocks.GetData(), Blocks.Num());
    for (auto& Block : Rock)
    {
        const FIntPoint Tile(Block.X, Block.Z);
        if (!FMath::IsFinite(Block.Low) || !FMath::IsFinite(Block.High) || Block.High <= Block.Low || ByTile.Contains(Tile))
            return {};
        // A surveyed plane can change inside a tile. Bury the visual
        // foot 1 cm below the corner minimum to close sub-centimetre gaps.
        Block.Low -= .01;
        ByTile.Add(Tile, &Block);
    }
    // The private cook stages this alongside the horizon. Public cooks
    // use the two end transects and need no private woodland files.
    TArray<uint8> Scan;
    if (bScanned && (!FFileHelper::LoadFileToArray(Scan, *(FPaths::ProjectContentDir() /
        TEXT("Relief/Cliff.bin"))) || Scan.Num() != 3 * ScanWidth * ScanRows))
    {
        UE_LOG(LogTemp, Error, TEXT("Missing or invalid outcrop scan"));
        Scan.Reset();
    }
    const auto Spans = FindSpans(ByTile);
    TMap<FIntPoint, FSection> Sections;
    for (const auto& Block : Rock)
    {
        const FIntPoint Tile(Block.X, Block.Z);
        auto& Mesh = Sections.FindOrAdd(Spans.FindChecked(Tile).Section);
        Mesh.BaseHeight = Block.Low;
        FSiteGrid Sites;
        for (int32 X = 0; X <= Slices; ++X)
        for (int32 Z = 0; Z <= Slices; ++Z)
            if (X == 0 || Z == 0 || X == Slices || Z == Slices)
            {
                Sites[X][Z] = SiteAt(Block, X, Z, ByTile, Spans);
                Sites[X][Z].Scan = MakeArrayView(Scan);
            }
        AddCap(Mesh, Sites, Block);
        for (int32 Face = 0; Face < UE_ARRAY_COUNT(Sides); ++Face)
        {
            if (const auto* Other = ByTile.FindRef(Tile + Sides[Face]))
            {
                AddWall(Mesh, Sites, Face, Block.Low, FMath::Min(Block.High, Other->Low));
                AddWall(Mesh, Sites, Face, FMath::Max(Block.Low, Other->High), Block.High);
            }
            else AddWall(Mesh, Sites, Face, Block.Low, Block.High);
        }
    }

    TArray<UProceduralMeshComponent*> Parts;
    for (auto& Pair : Sections)
    {
        auto& Mesh = Pair.Value;
        Mesh.BlendWallNormals();
        for (int32 I = 0; I < Mesh.Normals.Num(); ++I)
        {
            FVector& Normal = Mesh.Normals[I];
            Normal = Normal.GetSafeNormal(UE_DOUBLE_SMALL_NUMBER, FVector::UpVector);
            FVector& Tangent = Mesh.Tangents[I].TangentX;
            Tangent -= Normal * FVector::DotProduct(Normal, Tangent);
            if (!Tangent.Normalize())
            {
                FVector Bitangent;
                Normal.FindBestAxisVectors(Tangent, Bitangent);
            }
        }
        auto* Part = NewObject<UProceduralMeshComponent>(&Owner);
        Part->SetupAttachment(Owner.GetRootComponent());
        Part->SetCanEverAffectNavigation(false);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->bUseComplexAsSimpleCollision = false;
        Part->CreateMeshSection_LinearColor(0, Mesh.Vertices, Mesh.Indices, Mesh.Normals, Mesh.UV,
            Mesh.Colors, Mesh.Tangents, false);
        Part->SetMaterial(0, Paint);
        Part->RegisterComponent();
        Parts.Add(Part);
    }
    return Parts;
}
} // namespace OpenLegend
