#include "OpenLegendHouseMesh.h"
#include "OpenLegendCoordinates.h"

namespace OpenLegend
{
namespace
{
    // Visible timbering, in meters. The server's part sizes stay the outline.
    constexpr double FillDepth = .08;
    constexpr double TimberDepth = .145;
    constexpr double Sill = .14;
    constexpr double Rail = .11;
    constexpr double RailTop = 1.24;
    constexpr double Jamb = .09;
    constexpr double Bar = .045;
    constexpr double Rafter = .2;
    constexpr double Batten = .045;

    // Corners 0-3 are the lower ring and 4-7 the upper ring above them.
    const int32 Faces[6][4] = {{0, 1, 2, 3}, {4, 5, 6, 7}, {0, 1, 5, 4}, {1, 2, 6, 5}, {2, 3, 7, 6}, {3, 0, 4, 7}};
    const int32 Edges[12][2] = {{0, 1}, {1, 2}, {2, 3}, {3, 0}, {4, 5}, {5, 6}, {6, 7}, {7, 4}, {0, 4}, {1, 5}, {2, 6}, {3, 7}};

    struct FBlocks
    {
        const FHousePart& Part;
        TArray<FHouseBlock>& Out;
        // A plan keeps its outlines and drops the timbering inside them.
        bool bPlan = false;

        // Heights may differ at the two ends along the part.
        void Taper(EHouseSurface Surface, double A0, double A1, double Low0, double Low1, double High0, double High1,
            double Depth) const
        {
            if (A1 - A0 < .004 || (High0 - Low0 < .004 && High1 - Low1 < .004)) return;
            const double Half = Depth / 2.;
            Out.Add({{Part.Place(A0, Low0, -Half), Part.Place(A1, Low1, -Half), Part.Place(A1, Low1, Half), Part.Place(A0, Low0, Half),
                Part.Place(A0, High0, -Half), Part.Place(A1, High1, -Half), Part.Place(A1, High1, Half), Part.Place(A0, High0, Half)},
                Surface});
        }
        void Box(EHouseSurface Surface, double A0, double A1, double Low, double High, double Depth) const
        {
            Taper(Surface, A0, A1, Low, Low, High, High, Depth);
        }
    };

    void Wall(const FBlocks& Add, const FHousePart& Part)
    {
        using enum EHouseSurface;
        const double Half = Part.Length / 2., Top = Part.Height;
        if (!Part.Opening)
        {
            Add.Box(Fill, -Half, Half, 0, Top, FillDepth);
            if (Add.bPlan) return;
            Add.Box(Frame, -Half, Half, 0, FMath::Min(Sill, Top), TimberDepth);
            if (Top > RailTop + .3)
            {
                Add.Box(Frame, -Half, Half, RailTop - Rail, RailTop, TimberDepth);
                Add.Box(Frame, -Rail / 2., Rail / 2., Sill, RailTop - Rail, TimberDepth);
            }
            return;
        }
        const double Edge = Part.Opening->X / 2., Low = Part.Opening->Y, High = Part.Opening->Z;
        const double Outer = FMath::Min(Edge + Jamb, Half), Lintel = FMath::Min(High + Rail, Top);
        for (const double Side : {-1., 1.})
        {
            const auto Between = [&](EHouseSurface Surface, double Near, double Far, double From, double To, double Depth)
            {
                Add.Box(Surface, Side < 0 ? -Far : Near, Side < 0 ? -Near : Far, From, To, Depth);
            };
            Between(Fill, Outer, Half, 0, Top, FillDepth);
            if (!Add.bPlan) Between(Frame, Outer, Half, 0, FMath::Min(Sill, Top), TimberDepth);
            Between(Frame, Edge, Outer, Low > 0 ? Low - Rail : 0., High, TimberDepth);
        }
        Add.Box(Fill, -Outer, Outer, Lintel, Top, FillDepth);
        Add.Box(Frame, -Outer, Outer, High, Lintel, TimberDepth);
        if (Low <= 0) return;
        Add.Box(Fill, -Outer, Outer, 0, Low - Rail, FillDepth);
        if (!Add.bPlan) Add.Box(Frame, -Outer, Outer, 0, Sill, TimberDepth);
        // A deeper ledge throws a shadow under the window.
        Add.Box(Frame, -Edge, Edge, Low - Rail, Low, TimberDepth + .06);
        Add.Box(Frame, -Bar / 2., Bar / 2., Low, High, Bar);
        Add.Box(Frame, -Edge, Edge, (Low + High - Bar) / 2., (Low + High + Bar) / 2., Bar);
    }

    void Gable(const FBlocks& Add, const FHousePart& Part)
    {
        using enum EHouseSurface;
        const double Half = Part.Length / 2., Base = Part.Height;
        const FVector Top = Part.Rise + FVector(Base);
        Add.Taper(Fill, -Half, 0, 0, 0, Top.X, Top.Y, FillDepth);
        Add.Taper(Fill, 0, Half, 0, 0, Top.Y, Top.Z, FillDepth);
        if (!Add.bPlan && Top.Y > Base + .35) Add.Box(Frame, -Rail / 2., Rail / 2., Base, Top.Y - .1, TimberDepth);
    }

    void RoofFrame(const FBlocks& Add, const FHousePart& Part)
    {
        using enum EHouseSurface;
        const double Half = Part.Length / 2., Base = Part.Height, Peak = Base + Part.Rise.Y;
        const double Deep = Rafter * FMath::Sqrt(1. + FMath::Square(Part.Rise.Y / Half));
        Add.Box(Frame, -Half, Half, 0, Base, Part.Depth);
        const double Foot = FMath::Max(0., Base - Deep);
        Add.Taper(Frame, -Half, 0, Foot, Peak - Deep, Base, Peak, Part.Depth - .03);
        Add.Taper(Frame, 0, Half, Peak - Deep, Foot, Peak, Base, Part.Depth - .03);
        Add.Box(Frame, -.07, .07, Base, Peak - Deep, Part.Depth - .05);
    }

    void RoofSection(TArray<FHouseBlock>& Out, const FHousePart& Part, bool bBattens)
    {
        const double Half = Part.Length / 2., Run = Part.Depth / 2.;
        const double Climb = Part.Rise.Z - Part.Rise.X;
        const double Lift = Part.Height * FMath::Sqrt(FMath::Square(Part.Depth) + FMath::Square(Climb)) / Part.Depth;
        const auto Under = [&](double Across) { return Part.Rise.X + Climb * (Across + Run) / Part.Depth; };
        const auto Layer = [&](EHouseSurface Surface, double Near, double Far, double From, double To)
        {
            const double Low0 = Under(Near) + From, Low1 = Under(Far) + From, Thick = To - From;
            FHouseBlock Block{{Part.Place(-Half, Low0, Near), Part.Place(Half, Low0, Near), Part.Place(Half, Low1, Far),
                Part.Place(-Half, Low1, Far), Part.Place(-Half, Low0 + Thick, Near), Part.Place(Half, Low0 + Thick, Near),
                Part.Place(Half, Low1 + Thick, Far), Part.Place(-Half, Low1 + Thick, Far)}, Surface};
            const FVector Across = Part.Place(0, 0, Far) - Part.Place(0, 0, Near);
            Block.Fall = Climb > 0 ? -Across : Across;
            Out.Add(Block);
        };
        Layer(EHouseSurface::Cover, -Run, Run, 0, Lift);
        if (!bBattens) return;
        for (const double At : {.14, .38, .62, .86})
        {
            const double Middle = (2. * At - 1.) * Run;
            Layer(EHouseSurface::Frame, Middle - Batten / 2., Middle + Batten / 2., -Batten, 0);
        }
    }

    FVector FaceNormal(const FVector (&P)[4])
    {
        // A triangle's worth of area is enough when one edge has no length.
        return FVector::CrossProduct(P[2] - P[0], P[1] - P[3]).GetSafeNormal();
    }

    // Texture directions across one face, in repeats per meter.
    struct FPaint
    {
        FVector U, V;
        FVector2D Offset = FVector2D::ZeroVector;
        FVector2D At(const FVector& P) const { return FVector2D(FVector::DotProduct(P, U), FVector::DotProduct(P, V)) + Offset; }
    };

    FPaint Paint(const FHouseBlock& Block, const FVector& Normal)
    {
        const auto& C = Block.Corner;
        const FVector Up(0, 1, 0);
        const auto Shifted = [&C](FPaint Coat)
        {
            // Vertex buffers keep texture coordinates in half precision, so
            // whole repeats are dropped before they cost detail.
            const FVector2D At = Coat.At(C[0]);
            Coat.Offset -= FVector2D(FMath::FloorToDouble(At.X), FMath::FloorToDouble(At.Y));
            return Coat;
        };
        if (Block.Surface == EHouseSurface::Fill)
        {
            // Continuous over neighboring panels, two meters to a repeat.
            if (FMath::Abs(Normal.Y) > .7) return Shifted({FVector(.5, 0, 0), FVector(0, 0, .5)});
            return Shifted({FVector::CrossProduct(Up, Normal).GetSafeNormal() * .5, -Up * .5});
        }
        if (Block.Surface == EHouseSurface::Cover)
        {
            constexpr double Repeat = 1. / 2.5;
            const FVector Down = Block.Fall.GetSafeNormal();
            const FVector Ridge = FVector::CrossProduct(Down, Up).GetSafeNormal();
            FVector Out = FVector::CrossProduct(C[1] - C[0], C[3] - C[0]).GetSafeNormal();
            if (Out.Y < 0) Out = -Out;
            if (FMath::Abs(FVector::DotProduct(Normal, Out)) < .7)
            {
                // Cut ends show straw from the middle of the scan.
                const bool bVerge = FMath::Abs(FVector::DotProduct(Normal, Ridge)) > .7;
                return {(bVerge ? Down : Ridge) * Repeat, -Out * Repeat, FVector2D(0, .6 + FVector::DotProduct(C[0], Out) * Repeat)};
            }
            // The scan runs from a bound ridge to the eave, so it fits the slope
            // once. The underside skips the ridge.
            const double Length = Block.Fall.Size(), Part = Normal.Y > 0 ? 1. : .6;
            double High = TNumericLimits<double>::Max();
            for (const FVector& P : C) High = FMath::Min(High, FVector::DotProduct(P, Down));
            return {Ridge * Repeat, Down * Part / Length, FVector2D(0, 1. - Part - High * Part / Length)};
        }
        // Grain follows the longest edge. Each timber takes its own part of the scan.
        FVector Grain = C[1] - C[0];
        for (const FVector& Edge : {C[3] - C[0], C[4] - C[0]}) if (Edge.SizeSquared() > Grain.SizeSquared()) Grain = Edge;
        Grain.Normalize();
        FVector Side = FVector::CrossProduct(Normal, Grain);
        if (Side.SizeSquared() < .1)
        {
            Side = FMath::Abs(Grain.Y) > .7 ? FVector(1, 0, 0) : Up;
            Grain = FVector::CrossProduct(Normal, Side);
        }
        constexpr double Repeat = 1. / .8;
        const FVector Middle = (C[0] + C[6]) * 7.31;
        return Shifted({Side.GetSafeNormal() * Repeat, Grain.GetSafeNormal() * Repeat,
            FVector2D(FMath::Frac(Middle.X + Middle.Y * .37), FMath::Frac(Middle.Z + Middle.Y * .71))});
    }

    int32 Vertex(FHouseMesh& Out, const FVector& Point, const FVector& Normal, const FPaint& Paint)
    {
        const FVector SceneNormal = ToScene(Normal).GetSafeNormal();
        FVector Along = ToScene(Paint.U);
        Along = (Along - SceneNormal * FVector::DotProduct(Along, SceneNormal)).GetSafeNormal();
        Out.Normals.Add(SceneNormal);
        Out.UV.Add(Paint.At(Point));
        Out.Tangents.Emplace(Along, FVector::DotProduct(FVector::CrossProduct(SceneNormal, Along), ToScene(Paint.V)) < 0);
        return Out.Vertices.Add(ToScene(Point));
    }

    void Triangle(FHouseMesh& Out, int32 A, int32 B, int32 C, const FVector& SceneOutward)
    {
        const auto& P = Out.Vertices;
        const FVector Area = FVector::CrossProduct(P[C] - P[A], P[B] - P[A]);
        if (Area.SizeSquared() < 1e-6) return;
        // Procedural indices wind clockwise when seen from outside.
        if (FVector::DotProduct(Area, SceneOutward) < 0) Swap(B, C);
        Out.Indices.Append({A, B, C});
    }
}

FVector FHousePart::Place(double Along, double Up, double Across) const
{
    return At + (bAlongX ? FVector(Along, Up, Across) : FVector(Across, Up, Along));
}

FBox FHousePart::Bounds() const
{
    FBox Box(ForceInit);
    const double Top = Height + Rise.GetMax();
    for (const double A : {-Length / 2., Length / 2.})
        for (const double D : {-Depth / 2., Depth / 2.})
            for (const double Up : {0., Top}) Box += Place(A, Up, D);
    return Box;
}

TOptional<FHousePart> ReadHousePart(const FObject& Frame, const FString& Id, const FString& Role)
{
    static const TMap<FString, EHouseRole> Roles{
        {TEXT("post"), EHouseRole::Post}, {TEXT("beam"), EHouseRole::Beam}, {TEXT("wall"), EHouseRole::Wall},
        {TEXT("door-wall"), EHouseRole::Door}, {TEXT("window-wall"), EHouseRole::Window}, {TEXT("gable"), EHouseRole::Gable},
        {TEXT("roof-frame"), EHouseRole::RoofFrame}, {TEXT("roof-section"), EHouseRole::RoofSection}};
    const auto* Known = Roles.Find(Role);
    FHousePart Part;
    if (!Known || !Point(Object(Frame, TEXT("at")), Part.At) || !Number(Frame, TEXT("length"), Part.Length)
        || !Number(Frame, TEXT("height"), Part.Height) || !Number(Frame, TEXT("depth"), Part.Depth)
        || Part.Length <= 0 || Part.Height <= 0 || Part.Depth <= 0) return {};
    Part.Id = Id;
    Part.Role = *Known;
    Part.bAlongX = String(Frame, TEXT("along")) == TEXT("x");
    const auto Triple = [&](const TCHAR* Key, FVector& Value)
    {
        const auto& Entries = Array(Frame, Key);
        return Entries.Num() == 3 && Entries[0]->TryGetNumber(Value.X) && Entries[1]->TryGetNumber(Value.Y)
            && Entries[2]->TryGetNumber(Value.Z);
    };
    Triple(TEXT("rise"), Part.Rise);
    if (FVector Hole; Triple(TEXT("opening"), Hole)) Part.Opening = Hole;
    return Part;
}

void HouseBlocks(const FHousePart& Part, bool bPlan, TArray<FHouseBlock>& Out)
{
    const FBlocks Add{Part, Out, bPlan};
    switch (Part.Role)
    {
    case EHouseRole::Wall: case EHouseRole::Door: case EHouseRole::Window: Wall(Add, Part); break;
    case EHouseRole::Gable: Gable(Add, Part); break;
    case EHouseRole::RoofFrame: RoofFrame(Add, Part); break;
    case EHouseRole::RoofSection: RoofSection(Out, Part, !bPlan); break;
    default: Add.Box(EHouseSurface::Frame, -Part.Length / 2., Part.Length / 2., 0, Part.Height, Part.Depth);
    }
}

TArray<FHousePart> StackedParts(const FString& Appearance)
{
    TArray<FHousePart> Parts;
    const auto Add = [&Parts](EHouseRole Role, double Up, double Across, double Length, double Height, double Depth, double Peak = 0)
    {
        // A little unevenness reads as something people stacked by hand.
        const double Uneven = FMath::Frac(Parts.Num() * .618) - .5;
        FHousePart Part;
        Part.Role = Role;
        Part.At = FVector(Uneven * .12, Up, Across);
        Part.Length = Length;
        Part.Height = Height;
        Part.Depth = Depth;
        Part.Rise = FVector(0, Peak, 0);
        Parts.Add(Part);
    };
    if (Appearance == TEXT("stack:posts"))
    {
        for (int32 Layer = 0; Layer < 4; ++Layer)
            for (int32 I = 0; I < 6 - Layer; ++I) Add(EHouseRole::Beam, Layer * .18, (I - (5 - Layer) / 2.) * .195, 2.2, .18, .18);
    }
    else if (Appearance == TEXT("stack:walls"))
        for (int32 I = 0; I < 5; ++I) Add(EHouseRole::Wall, 0, (I - 2) * .19, 1.3, 2.1, .12);
    else if (Appearance == TEXT("stack:roof-frames"))
        for (int32 I = 0; I < 3; ++I) Add(EHouseRole::RoofFrame, 0, (I - 1) * .28, 2.6, .2, .18, 1.3);
    else if (Appearance == TEXT("stack:thatch"))
        for (int32 I = 0; I < 5; ++I) Add(EHouseRole::RoofSection, I * .21, 0, 1.4, .2, 1.2);
    return Parts;
}

void HouseHulls(const FHousePart& Part, TArray<FHouseBlock>& Out)
{
    if (Part.Role == EHouseRole::RoofSection) return RoofSection(Out, Part, false);
    const FBlocks Add{Part, Out};
    const double Half = Part.Length / 2.;
    const auto Box = [&](double A0, double A1, double Low, double High) { Add.Box(EHouseSurface::Fill, A0, A1, Low, High, Part.Depth); };
    if (!Part.Opening) return Box(-Half, Half, 0, Part.Height + (Part.Role == EHouseRole::Gable ? Part.Rise.Y : 0.));
    const double Edge = Part.Opening->X / 2.;
    Box(-Half, -Edge, 0, Part.Height);
    Box(Edge, Half, 0, Part.Height);
    Box(-Edge, Edge, 0, Part.Opening->Y);
    Box(-Edge, Edge, Part.Opening->Z, Part.Height);
}

void AddFittedBlock(const FHouseBlock& Block, FHouseMesh& Out)
{
    const auto& C = Block.Corner;
    // Sections of thatch meet end to end, so only their long edges are rounded.
    const double Soft = Block.Surface == EHouseSurface::Cover ? .06 : Block.Surface == EHouseSurface::Frame ? .012 : 0.;
    const bool bOpenEnds = Block.Surface == EHouseSurface::Cover;
    FVector Middle = FVector::ZeroVector;
    for (const FVector& Corner : C) Middle += Corner / 8.;
    int32 At[6][8];
    FMemory::Memset(At, 0xff, sizeof At);
    FVector Normals[6];
    for (int32 F = 0; F < 6; ++F)
    {
        const FVector P[4] = {C[Faces[F][0]], C[Faces[F][1]], C[Faces[F][2]], C[Faces[F][3]]};
        FVector Normal = FaceNormal(P);
        const FVector Center = (P[0] + P[1] + P[2] + P[3]) / 4.;
        if (FVector::DotProduct(Normal, Center - Middle) < 0) Normal = -Normal;
        Normals[F] = Normal;
        const FPaint Coat = Paint(Block, Normal);
        for (int32 I = 0; I < 4; ++I)
        {
            FVector Point = P[I];
            for (const int32 Next : {(I + 1) % 4, (I + 3) % 4})
            {
                const FVector Along = P[Next] - P[I];
                const double Length = Along.Size();
                // Edges 0-1 and 2-3 of a ring run along the ridge.
                const int32 A = Faces[F][I] % 4, B = Faces[F][Next] % 4;
                const bool bRidge = A != B && (A + B == 1 || A + B == 5);
                if (Length > UE_DOUBLE_SMALL_NUMBER && !(bOpenEnds && bRidge))
                    Point += Along / Length * FMath::Min(Soft, Length * .3);
            }
            At[F][Faces[F][I]] = Vertex(Out, Point, Normal, Coat);
        }
        const auto* V = At[F];
        const FVector Outward = ToScene(Normal);
        Triangle(Out, V[Faces[F][0]], V[Faces[F][1]], V[Faces[F][2]], Outward);
        Triangle(Out, V[Faces[F][0]], V[Faces[F][2]], V[Faces[F][3]], Outward);
    }
    if (Soft == 0.) return;
    // Bevels keep their neighbors' normals, so light rolls around each edge.
    for (const auto& Edge : Edges)
    {
        int32 Pair[2], Found = 0;
        for (int32 F = 0; F < 6 && Found < 2; ++F)
            if (At[F][Edge[0]] != INDEX_NONE && At[F][Edge[1]] != INDEX_NONE) Pair[Found++] = F;
        const FVector Outward = ToScene(Normals[Pair[0]] + Normals[Pair[1]]);
        Triangle(Out, At[Pair[0]][Edge[0]], At[Pair[0]][Edge[1]], At[Pair[1]][Edge[1]], Outward);
        Triangle(Out, At[Pair[0]][Edge[0]], At[Pair[1]][Edge[1]], At[Pair[1]][Edge[0]], Outward);
    }
    for (int32 Corner = 0; Corner < 8; ++Corner)
    {
        TArray<int32, TInlineAllocator<3>> Meeting;
        FVector Outward = FVector::ZeroVector;
        for (int32 F = 0; F < 6; ++F)
            if (At[F][Corner] != INDEX_NONE) { Meeting.Add(At[F][Corner]); Outward += Normals[F]; }
        Triangle(Out, Meeting[0], Meeting[1], Meeting[2], ToScene(Outward));
    }
}

void AddPlanBlock(const FHouseBlock& Block, double Age, EPlanLook Look, FHouseMesh& Out)
{
    const auto& C = Block.Corner;
    FVector Middle = FVector::ZeroVector;
    for (const FVector& Corner : C) Middle += Corner / 8.;
    for (const auto& Face : Faces)
    {
        const FVector P[4] = {C[Face[0]], C[Face[1]], C[Face[2]], C[Face[3]]};
        FVector Normal = FaceNormal(P);
        if (Normal.IsNearlyZero()) continue;
        if (FVector::DotProduct(Normal, (P[0] + P[1] + P[2] + P[3]) / 4. - Middle) < 0) Normal = -Normal;
        const FVector2D Size(FMath::Max((P[1] - P[0]).Size(), (P[2] - P[3]).Size()) * 100.,
            FMath::Max((P[3] - P[0]).Size(), (P[2] - P[1]).Size()) * 100.);
        const FVector Outward = ToScene(Normal).GetSafeNormal();
        const FVector Along = ToScene(P[1] - P[0]).GetSafeNormal();
        const int32 First = Out.Vertices.Num();
        for (int32 I = 0; I < 4; ++I)
        {
            Out.Vertices.Add(ToScene(P[I]));
            Out.Normals.Add(Outward);
            Out.Tangents.Emplace(Along, false);
            Out.UV.Emplace(I == 1 || I == 2 ? 1. : 0., I >= 2 ? 1. : 0.);
            Out.Edge.Add(Out.UV.Last());
            Out.Size.Add(Size);
            Out.Look.Emplace(Age, double(Look));
        }
        Triangle(Out, First, First + 1, First + 2, Outward);
        Triangle(Out, First, First + 2, First + 3, Outward);
    }
}

void FHouseMesh::Upload(UProceduralMeshComponent& Mesh, int32 Section) const
{
    // Collision comes from HouseHulls alone.
    Mesh.CreateMeshSection_LinearColor(Section, Vertices, Indices, Normals, UV, Edge, Size, Look, {}, Tangents, false);
}
}
