#include "OpenLegendHouse.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendScene.h"
#include "Net/OpenLegendSession.h"

#include "Algo/AllOf.h"
#include "Algo/MinElement.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

namespace
{
constexpr double Grid = .25;
// Small enough for a shed, large enough to stand in.
constexpr double ShortestSide = 2.;
constexpr double CheckDelay = .18;
constexpr double BusyDelay = 1.;
// A press that travels this far draws the room in one drag.
constexpr double DragMeters = 1.;
constexpr double StartTimeout = 12.;
// How long a finished part may take to come into view before the work counts as interrupted.
// It usually takes under a second. A busy server has taken nearly three.
constexpr double ResultDelay = 6.;

double Snap(double Meters) { return FMath::GridSnap(Meters, Grid); }

FObject BuildingOf(const FObject& Entity)
{
    const auto Assembly = Object(Entity, TEXT("assembly"));
    return String(Assembly, TEXT("implementation")) == TEXT("framed-building") ? Assembly : nullptr;
}

FString Meters(int32 Centimeters)
{
    FNumberFormattingOptions Format;
    Format.MaximumFractionalDigits = 2;
    return FText::AsNumber(Centimeters / 100., &Format).ToString();
}

TSharedRef<SWidget> Row(const FText& Text, const FSlateFontInfo& Font, const FLinearColor& Color)
{
    return SNew(STextBlock).Font(Font).ColorAndOpacity(Color).AutoWrapText(true).Text(Text);
}
}

FOpenLegendHouse::FOpenLegendHouse(FOpenLegendHouseHost InHost) : Host(MoveTemp(InHost)) {}

FObject FOpenLegendHouse::View() const
{
    const auto* Session = Host.Session();
    return Session ? Session->GetView() : nullptr;
}

bool FOpenLegendHouse::IsPaused() const
{
    return Bool(Object(View(), TEXT("clock")), TEXT("paused"));
}

void FOpenLegendHouse::Clear()
{
    Show(EStage::Closed);
    Ghosts.Reset();
    Openings.Reset();
    Materials.Reset();
    Root.Reset();
    Stopped.Reset();
    Submitted.Reset();
    Extent = FIntPoint::ZeroValue;
    Work = EWork::None;
    bKeepBuilding = bChecking = bStale = bChecked = bChoseOpenings = bPlanProblem = bOpened = false;
    ++Check;
    Revision = -1;
}

void FOpenLegendHouse::Show(EStage Next)
{
    Stage = Next;
    // Work already begun finishes. Nothing follows it out of sight.
    if (Stage == EStage::Closed) bKeepBuilding = false;
    bPressed = bKeyAim = false;
    PointedStep.Reset();
    PressedStep.Reset();
    Redraw();
}

// Menu

void FOpenLegendHouse::AddChoices(SVerticalBox& Rows, const FObject& Catalogue)
{
    const auto Building = Object(Catalogue, TEXT("building"));
    const auto Sizes = Object(Building, TEXT("sizes"));
    if (!Building || !Number(Object(Sizes, TEXT("height")), TEXT("usual"), WallHeight)
        || !Number(Sizes, TEXT("span"), Span) || !Number(Sizes, TEXT("longestWall"), LongestWall)) return;
    Definition = Object(Building, TEXT("definition"));
    Name = String(Building, TEXT("name"));
    const auto& Style = FMenuStyle::Get();
    Rows.AddSlot().AutoHeight().Padding(0, 8, 0, 2)[Row(FText::FromString(Name), Style.Title(15), Style.Ink)];
    Rows.AddSlot().AutoHeight().Padding(0, 0, 0, 6)[
        Row(FText::FromString(String(Building, TEXT("description"))), Style.Body(10.5f), Style.Ink)];
    auto Actions = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6, 6));
    const auto Add = [&](const TCHAR* Label, bool bPrimary, TFunction<void(FOpenLegendHouse&)> Open)
    {
        const auto Text = FText::FromString(Label);
        Actions->AddSlot()[SNew(SButton).ButtonStyle(bPrimary ? &Style.Primary : &Style.Quiet).TextStyle(&Style.ControlLabel)
            .Text(Text).AccessibleText(Text)
            .OnClicked_Lambda([Weak = AsWeak(), Open = MoveTemp(Open)]
            {
                if (const auto House = Weak.Pin()) { House->Host.CloseMenu(); Open(*House); }
                return FReply::Handled();
            })];
    };
    const auto Seen = View();
    FVector Foot;
    const bool bHasFoot = Point(Object(Object(Seen, TEXT("player")), TEXT("position")), Foot);
    FString Nearest;
    double Best = TNumericLimits<double>::Max();
    for (const auto& Value : Array(Seen, TEXT("entities")))
    {
        const auto Entity = Record(Value);
        const auto Assembly = BuildingOf(Entity);
        FVector At;
        if (!Assembly || !bHasFoot || !Point(Object(Assembly, TEXT("site")), At)) continue;
        if (const double Away = FVector::DistSquared(At, Foot); Away < Best)
        {
            Best = Away;
            Nearest = String(Entity, TEXT("id"));
        }
    }
    const bool bDrawn = Extent != FIntPoint::ZeroValue && Root.IsEmpty();
    if (bDrawn) Add(TEXT("Go back to your plan"), true, [](FOpenLegendHouse& House) { House.Show(EStage::Planned); House.Recheck(0); });
    if (!Nearest.IsEmpty())
        Add(TEXT("Carry on with the nearest one"), false, [Nearest](FOpenLegendHouse& House) { House.Resume(Nearest); });
    Add(TEXT("Draw one on the ground"), !bDrawn, [](FOpenLegendHouse& House) { House.Begin(); });
    Rows.AddSlot().AutoHeight().Padding(0, 0, 0, 12)[Actions];
}

void FOpenLegendHouse::Begin()
{
    Clear();
    Owner = Host.Session()->GetPrivateDraftOwner();
    Aim.Reset();
    AimSurface.Reset();
    Show(EStage::Corner);
}

void FOpenLegendHouse::Resume(const FString& Id)
{
    const FString Wanted = Id;
    Clear();
    Owner = Host.Session()->GetPrivateDraftOwner();
    for (const auto& Value : Array(View(), TEXT("entities")))
    {
        const auto Entity = Record(Value);
        const auto Assembly = BuildingOf(Entity);
        if (!Assembly || !SameWireText(String(Entity, TEXT("id")), Wanted)) continue;
        const auto At = Object(Assembly, TEXT("site"));
        if (!Point(At, Site)) return;
        Surface = String(At, TEXT("surfaceId"));
        Root = Wanted;
        Revision = NumberOr(Assembly, TEXT("revision"), -1);
        Show(EStage::Planned);
        Recheck(0);
        return;
    }
}

// Drawing

bool FOpenLegendHouse::Escape()
{
    if (Stage == EStage::Opposite) Show(EStage::Corner);
    else if (Stage != EStage::Closed) Show(EStage::Closed);
    else return false;
    return true;
}

bool FOpenLegendHouse::Key(const FKey& Key, bool bRepeat)
{
    if (!IsDrawing()) return false;
    if (Key == EKeys::Enter)
    {
        if (bRepeat || !Aim) return true;
        if (Stage == EStage::Opposite) FinishRectangle();
        else
        {
            Corner = *Aim;
            Surface = AimSurface;
            SetOpposite(FVector2D(Corner.X, Corner.Z));
            Show(EStage::Opposite);
        }
        return true;
    }
    const int32 Side = Key == EKeys::Right ? 1 : Key == EKeys::Left ? -1 : 0;
    const int32 Away = Key == EKeys::Up ? 1 : Key == EKeys::Down ? -1 : 0;
    if (!Side && !Away) return false;
    if (!Aim)
    {
        const auto Player = Object(View(), TEXT("player"));
        FVector Foot;
        if (!Point(Object(Player, TEXT("position")), Foot)) return true;
        Aim = FVector(Snap(Foot.X), Foot.Y, Snap(Foot.Z));
        AimSurface = String(Player, TEXT("supportSurfaceId"));
    }
    // Arrow keys follow the picture: up is the world axis nearest to straight ahead.
    const bool bAheadX = FMath::Abs(LastRay.X) > FMath::Abs(LastRay.Z);
    const FVector Ahead = bAheadX ? FVector(FMath::Sign(LastRay.X), 0, 0) : FVector(0, 0, LastRay.Z < 0 ? -1 : 1);
    const FVector Right(-Ahead.Z, 0, Ahead.X);
    *Aim += (Ahead * Away + Right * Side) * Grid;
    bKeyAim = true;
    if (Stage == EStage::Opposite) SetOpposite(FVector2D(Aim->X, Aim->Z));
    Redraw();
    return true;
}

void FOpenLegendHouse::AimAt(const FOpenLegendGroundPointer& Pointer)
{
    TOptional<FVector> Next;
    if (Stage == EStage::Corner)
    {
        if (Pointer.Ground) Next = FVector(Snap(Pointer.Ground->X), Pointer.Ground->Y, Snap(Pointer.Ground->Z));
        AimSurface = Pointer.Surface;
    }
    else if (Pointer.Ray.Y < -.01)
    {
        // The room keeps following the pointer past trees and people.
        const double Along = (Corner.Y - Pointer.Start.Y) / Pointer.Ray.Y;
        const FVector At = Pointer.Start + Pointer.Ray * FMath::Clamp(Along, 0., 200.);
        Next = FVector(Snap(At.X), Corner.Y, Snap(At.Z));
    }
    if (Next == Aim) return;
    Aim = Next;
    if (Aim && Stage == EStage::Opposite) SetOpposite(FVector2D(Aim->X, Aim->Z));
    Redraw();
}

void FOpenLegendHouse::SetOpposite(const FVector2D& Far)
{
    const FVector2D Reach(Snap(Far.X) - Corner.X, Snap(Far.Y) - Corner.Z);
    double X = FMath::Clamp(FMath::Abs(Reach.X), ShortestSide, LongestWall);
    double Z = FMath::Clamp(FMath::Abs(Reach.Y), ShortestSide, LongestWall);
    // One roof crosses the shorter side, so a rectangle always stays buildable.
    if (FMath::Min(X, Z) > Span) (X < Z ? X : Z) = Span;
    Site = FVector(Reach.X < 0 ? Corner.X - X : Corner.X, Corner.Y, Reach.Y < 0 ? Corner.Z - Z : Corner.Z);
    Extent = FIntPoint(FMath::RoundToInt(X * 100), FMath::RoundToInt(Z * 100));
}

void FOpenLegendHouse::FinishRectangle()
{
    Openings.Reset();
    bChoseOpenings = false;
    Ghosts.Reset();
    bChecked = false;
    Show(EStage::Planned);
    Recheck(0);
}

bool FOpenLegendHouse::Press(const FOpenLegendGroundPointer& Pointer)
{
    if (Stage == EStage::Closed) return false;
    PressedAt = Pointer.Cursor;
    if (Stage == EStage::Corner)
    {
        bPressed = true;
        if (!Pointer.Ground) return true;
        Corner = FVector(Snap(Pointer.Ground->X), Pointer.Ground->Y, Snap(Pointer.Ground->Z));
        Surface = Pointer.Surface;
        SetOpposite(FVector2D(Corner.X, Corner.Z));
        Stage = EStage::Opposite;
        DrawnAt = FPlatformTime::Seconds();
        // The same press may go on to drag out the room.
        PressedStep = TEXT("corner");
        Redraw();
        return true;
    }
    if (Stage == EStage::Opposite) return bPressed = true;
    const auto* Ghost = GhostUnder(Pointer);
    if (!Ghost) return false;
    bPressed = true;
    PressedStep = Ghost->Step;
    return true;
}

void FOpenLegendHouse::Release(const TOptional<FOpenLegendGroundPointer>& Pointer)
{
    if (!bPressed) return;
    bPressed = false;
    const FString Step = MoveTemp(PressedStep);
    PressedStep.Reset();
    if (!Pointer) return;
    if (Stage == EStage::Opposite)
    {
        AimAt(*Pointer);
        const bool bFirstCorner = !Step.IsEmpty();
        const double Drawn = FMath::Max(FMath::Abs(Aim ? Aim->X - Corner.X : 0.), FMath::Abs(Aim ? Aim->Z - Corner.Z : 0.));
        if (!bFirstCorner || Drawn >= DragMeters) FinishRectangle();
        return;
    }
    if (Stage != EStage::Planned) return;
    const auto* Ghost = GhostUnder(*Pointer);
    if (!Ghost || Ghost->Step != Step) return;
    if (!Root.IsEmpty()) Build(Step);
    else if (const auto Bay = BayOf(*Ghost)) CycleOpening(*Bay);
}

// Walls run from low to high along each side: near, far, then left, right.
TOptional<FOpenLegendHouse::FBay> FOpenLegendHouse::BayOf(const FGhost& Ghost) const
{
    if (!Ghost.Part.IsWall()) return {};
    const auto Local = [&](const FHousePart& Part) { return (Part.At - Site) * 100.; };
    const FVector At = Local(Ghost.Part);
    const bool bAlongX = Ghost.Part.bAlongX;
    const auto Line = [bAlongX](const FVector& P) { return FMath::RoundToInt(bAlongX ? P.Z : P.X); };
    FBay Bay{(bAlongX ? 0 : 2) + (Line(At) > 0 ? 1 : 0), 0};
    for (const auto& Other : Ghosts)
    {
        if (!Other.Part.IsWall() || Other.Part.bAlongX != bAlongX) continue;
        const FVector There = Local(Other.Part);
        if (Line(There) == Line(At) && (bAlongX ? There.X < At.X - 1 : There.Z < At.Z - 1)) ++Bay.Index;
    }
    return Bay;
}

bool FOpenLegendHouse::AddFirstDoor()
{
    if (!Root.IsEmpty() || bChoseOpenings || Extent == FIntPoint::ZeroValue) return false;
    FVector Foot;
    if (!Point(Object(Object(View(), TEXT("player")), TEXT("position")), Foot)) return false;
    // The middle section of the wall nearest the player.
    const FVector Far = Site + FVector(Extent.X, 0, Extent.Y) / 100.;
    const double Away[4] = {FMath::Abs(Foot.Z - Site.Z), FMath::Abs(Foot.Z - Far.Z), FMath::Abs(Foot.X - Site.X), FMath::Abs(Foot.X - Far.X)};
    const bool bBesideX = Foot.X < Site.X || Foot.X > Far.X, bBesideZ = Foot.Z < Site.Z || Foot.Z > Far.Z;
    int32 Wall = INDEX_NONE;
    for (int32 I = 0; I < 4; ++I)
    {
        // From outside, only the walls that face the player are near.
        if ((bBesideX || bBesideZ) && !(I < 2 ? bBesideZ : bBesideX)) continue;
        if (Wall == INDEX_NONE || Away[I] < Away[Wall]) Wall = I;
    }
    int32 Bays = 0;
    for (const auto& Ghost : Ghosts)
        if (const auto Bay = BayOf(Ghost); Bay && Bay->Wall == Wall) ++Bays;
    if (!Bays) return false;
    Openings.Add({{Wall, Bays / 2}, true});
    bChoseOpenings = true;
    return true;
}

void FOpenLegendHouse::CycleOpening(const FBay& Bay)
{
    const int32 At = Openings.IndexOfByPredicate([&](const FOpening& Opening) { return Opening.Bay == Bay; });
    if (At == INDEX_NONE) Openings.Add({Bay, true});
    else if (Openings[At].bDoor) Openings[At].bDoor = false;
    else Openings.RemoveAt(At);
    bChoseOpenings = true;
    Recheck(0);
}

bool FOpenLegendHouse::CanPick(const FGhost& Ghost) const
{
    return Work == EWork::None && (Root.IsEmpty() ? Ghost.Part.IsWall() : Ghost.bReady);
}

const FOpenLegendHouse::FGhost* FOpenLegendHouse::GhostUnder(const FOpenLegendGroundPointer& Pointer) const
{
    const FGhost* Found = nullptr;
    double Nearest = Pointer.Reach;
    for (const auto& Ghost : Ghosts)
    {
        FVector Hit, Normal;
        float Time;
        const FVector Travel = Pointer.Ray * 1000.;
        if (!FMath::LineExtentBoxIntersection(Ghost.Part.Bounds(), Pointer.Start, Pointer.Start + Travel, FVector::ZeroVector,
            Hit, Normal, Time)) continue;
        const double Away = FVector::Distance(Pointer.Start, Hit);
        if (Away >= Nearest) continue;
        // A nearer part that cannot be chosen still covers the ones behind it, unless the roof is only light.
        if (Ghost.Part.Role == EHouseRole::RoofSection && !CanPick(Ghost)) continue;
        Nearest = Away;
        Found = CanPick(Ghost) ? &Ghost : nullptr;
    }
    return Found;
}

void FOpenLegendHouse::Tick(const TOptional<FOpenLegendGroundPointer>& Pointer)
{
    if (Stage == EStage::Closed && Work == EWork::None) return;
    if (Pointer)
    {
        LastRay = Pointer->Ray;
        if (Pointer->Cursor != LastCursor) bKeyAim = false;
        LastCursor = Pointer->Cursor;
        if (IsDrawing() && !bKeyAim) AimAt(*Pointer);
        else if (Stage == EStage::Planned)
        {
            const auto* Ghost = GhostUnder(*Pointer);
            const FString Step = Ghost ? Ghost->Step : FString();
            if (Step != PointedStep)
            {
                PointedStep = Step;
                Redraw();
            }
        }
    }
    RequestCheck();
    const double Now = FPlatformTime::Seconds();
    // It never started, or it ended without a new part because something interrupted it.
    if (Work != EWork::None && (bSawAction ? WorkEnded > 0 && Now - WorkEnded > ResultDelay : Now - WorkSince > StartTimeout))
    {
        Work = EWork::None;
        bKeepBuilding = false;
        Submitted.Reset();
        Stopped = TEXT("The work stopped before this part was done. You can carry on.");
        Recheck(0);
    }
    if (bKeepBuilding && Work == EWork::None && !bStale && !bChecking)
    {
        if (CanBuild()) Build({});
        // The check already says why there is nothing more to do.
        else if (Host.CanSubmit()) bKeepBuilding = false;
    }
}

// Checking and building

TSharedRef<FJsonObject> FOpenLegendHouse::Request(const FString& Step) const
{
    auto Plan = MakeShared<FJsonObject>();
    Plan->SetStringField(TEXT("implementation"), TEXT("framed-building"));
    Plan->SetStringField(TEXT("familyId"), String(Definition, TEXT("id")));
    Plan->SetNumberField(TEXT("familyVersion"), NumberOr(Definition, TEXT("version"), 0));
    Plan->SetStringField(TEXT("familyDigest"), String(Definition, TEXT("digest")));
    auto At = EncodePoint(Site);
    At->SetStringField(TEXT("surfaceId"), Surface);
    Plan->SetObjectField(TEXT("site"), At);
    if (!Step.IsEmpty()) Plan->SetStringField(TEXT("step"), Step);
    if (!Root.IsEmpty())
    {
        Plan->SetStringField(TEXT("rootId"), Root);
        Plan->SetNumberField(TEXT("expectedRevision"), Revision);
        return Plan;
    }
    const auto Pair = [](int32 X, int32 Z)
    {
        return TArray<TSharedPtr<FJsonValue>>{MakeShared<FJsonValueNumber>(X), MakeShared<FJsonValueNumber>(Z)};
    };
    TArray<TSharedPtr<FJsonValue>> Walls;
    const int32 X = Extent.X, Z = Extent.Y;
    const int32 Ends[4][4] = {{0, 0, X, 0}, {0, Z, X, Z}, {0, 0, 0, Z}, {X, 0, X, Z}};
    for (int32 I = 0; I < 4; ++I)
    {
        auto Wall = MakeShared<FJsonObject>();
        Wall->SetArrayField(TEXT("a"), Pair(Ends[I][0], Ends[I][1]));
        Wall->SetArrayField(TEXT("b"), Pair(Ends[I][2], Ends[I][3]));
        TArray<TSharedPtr<FJsonValue>> Holes;
        for (const auto& Opening : Openings)
        {
            if (Opening.Bay.Wall != I) continue;
            auto Hole = MakeShared<FJsonObject>();
            Hole->SetNumberField(TEXT("bay"), Opening.Bay.Index);
            Hole->SetStringField(TEXT("kind"), Opening.bDoor ? TEXT("door") : TEXT("window"));
            Holes.Add(MakeShared<FJsonValueObject>(Hole));
        }
        if (!Holes.IsEmpty()) Wall->SetArrayField(TEXT("openings"), Holes);
        Walls.Add(MakeShared<FJsonValueObject>(Wall));
    }
    auto Roof = MakeShared<FJsonObject>();
    Roof->SetArrayField(TEXT("min"), Pair(0, 0));
    Roof->SetArrayField(TEXT("max"), Pair(X, Z));
    Roof->SetStringField(TEXT("ridge"), X >= Z ? TEXT("x") : TEXT("z"));
    auto Drawn = MakeShared<FJsonObject>();
    Drawn->SetNumberField(TEXT("height"), FMath::RoundToInt(WallHeight * 100));
    Drawn->SetArrayField(TEXT("walls"), Walls);
    Drawn->SetArrayField(TEXT("roofs"), {MakeShared<FJsonValueObject>(Roof)});
    Plan->SetObjectField(TEXT("plan"), Drawn);
    return Plan;
}

void FOpenLegendHouse::Recheck(double Delay)
{
    bStale = true;
    CheckAt = FPlatformTime::Seconds() + Delay;
}

void FOpenLegendHouse::RequestCheck()
{
    auto* Session = Host.Session();
    if (!bStale || bChecking || Stage != EStage::Planned || !Session || !Definition || FPlatformTime::Seconds() < CheckAt) return;
    bStale = false;
    bChecking = true;
    const uint64 Asked = ++Check;
    const auto Arrived = [Weak = AsWeak(), Asked](int32 Code, FObject Result)
    {
        if (const auto House = Weak.Pin(); House && House->Check == Asked)
        {
            House->bChecking = false;
            // A newer plan is already waiting. Its own answer follows.
            if (!House->bStale) House->AcceptCheck(Code, Result);
        }
    };
    if (!Session->Read(EOpenLegendRead::BoundaryPreview, Request({}), Arrived, [Weak = AsWeak(), Asked]
    {
        const auto House = Weak.Pin();
        return House && House->Check == Asked;
    })) Arrived(0, nullptr);
}

void FOpenLegendHouse::AcceptCheck(int32 Code, const FObject& Result)
{
    const double Now = FPlatformTime::Seconds();
    const auto Building = Object(Result, TEXT("building"));
    if (Code != 200 || !Building)
    {
        // Somebody else finished a part while this was on its way. The next view brings the new revision.
        if (Code == 409) return Recheck(CheckDelay);
        if (Code == 503) return Recheck(BusyDelay);
        Refusal = String(Result, TEXT("message"));
        if (Refusal.IsEmpty()) Refusal = TEXT("Could not check this plan.");
        bChecked = false;
        bKeepBuilding = false;
        return;
    }
    TArray<FGhost> Next;
    for (const auto& Value : Array(Building, TEXT("parts")))
    {
        const auto Entry = Record(Value);
        const auto Part = ReadHousePart(Entry, String(Entry, TEXT("slot")), String(Entry, TEXT("role")));
        if (!Part) continue;
        FGhost Ghost{*Part, String(Entry, TEXT("step")), String(Entry, TEXT("state")) == TEXT("ready"), Now};
        const auto* Before = Ghosts.FindByPredicate([&](const FGhost& Old)
        {
            return Old.Part.Id == Part->Id && Old.Part.Role == Part->Role && Old.Part.At.Equals(Part->At, .01);
        });
        if (Before) Ghost.Born = Before->Born;
        Next.Add(MoveTemp(Ghost));
    }
    const bool bFirst = Ghosts.IsEmpty();
    Ghosts = MoveTemp(Next);
    if (bFirst && AddFirstDoor())
    {
        Ghosts.Reset();
        return Recheck(0);
    }
    NextStep = String(Building, TEXT("next"));
    StepsLeft = int32(NumberOr(Building, TEXT("steps"), 0));
    const auto Fault = Object(Building, TEXT("problem"));
    bPlanProblem = Fault.IsValid();
    Problem = String(Fault, TEXT("message"));
    Refusal = Bool(Result, TEXT("ok")) ? FString() : String(Result, TEXT("message"));
    Materials.Reset();
    for (const auto& Value : Array(Building, TEXT("materials")))
    {
        const auto Entry = Record(Value);
        Materials.Add({String(Entry, TEXT("name")), int32(NumberOr(Entry, TEXT("needed"), 0)), int32(NumberOr(Entry, TEXT("carried"), 0))});
    }
    bChecked = true;
    RefreshMaterials();
    Redraw();
}

bool FOpenLegendHouse::CanBuild() const
{
    return Stage == EStage::Planned && bChecked && !bStale && !bChecking && Work == EWork::None && !bPlanProblem
        && Refusal.IsEmpty() && !NextStep.IsEmpty() && !IsPaused() && Host.CanSubmit();
}

void FOpenLegendHouse::Build(const FString& Step)
{
    if (!CanBuild()) return;
    auto Command = MakeShared<FJsonObject>();
    Command->SetStringField(TEXT("type"), TEXT("construction"));
    Command->SetObjectField(TEXT("constructionPlan"), Request(Step));
    // The receipt may arrive before Submit returns.
    Submitted = Command;
    Work = EWork::Asked;
    WorkSince = FPlatformTime::Seconds();
    WorkEnded = 0;
    bSawAction = false;
    Stopped.Reset();
    if (Host.Submit(Command)) return;
    Submitted.Reset();
    Work = EWork::None;
    bKeepBuilding = false;
}

void FOpenLegendHouse::StopBuilding()
{
    bKeepBuilding = false;
    if (Work != EWork::None) Host.StopWork();
}

void FOpenLegendHouse::FinishCommand(const FObject& Command, TOptional<bool> Accepted, const FString& Message)
{
    if (!Submitted || Submitted != Command) return;
    Submitted.Reset();
    // A lost answer is not a refusal. The work may have begun, and the next views show it.
    if (Accepted.Get(true))
    {
        Work = EWork::Under;
        WorkSince = FPlatformTime::Seconds();
        bOpened |= Root.IsEmpty();
        return;
    }
    Work = EWork::None;
    bKeepBuilding = false;
    Stopped = Message;
    Recheck(CheckDelay);
}

void FOpenLegendHouse::StepFinished(const FObject& Assembly)
{
    Work = EWork::None;
    Submitted.Reset();
    TSet<FString> Fitted;
    for (const auto& Value : Array(Assembly, TEXT("parts"))) Fitted.Add(String(Record(Value), TEXT("id")));
    Ghosts.RemoveAll([&](const FGhost& Ghost) { return Fitted.Contains(Ghost.Part.Id); });
    Redraw();
    Recheck(0);
}

void FOpenLegendHouse::AcceptView(const FObject& Next)
{
    if (Stage == EStage::Closed && Work == EWork::None && Extent == FIntPoint::ZeroValue && Root.IsEmpty()) return;
    if (!SameWireText(Host.Session()->GetPrivateDraftOwner(), Owner)) return Clear();
    if (!Next) return;
    if (Stage != EStage::Planned && Work == EWork::None) return;
    bool bFound = false;
    for (const auto& Value : Array(Next, TEXT("entities")))
    {
        const auto Entity = Record(Value);
        const auto Assembly = BuildingOf(Entity);
        if (!Assembly) continue;
        const auto Id = String(Entity, TEXT("id"));
        if (Root.IsEmpty())
        {
            // The first finished step makes the building. It stands where this plan was drawn.
            FVector At;
            if (!bOpened || !Point(Object(Assembly, TEXT("site")), At) || !At.Equals(Site, .02)) continue;
        }
        else if (!SameWireText(Id, Root)) continue;
        bFound = true;
        const double Now = NumberOr(Assembly, TEXT("revision"), -1);
        if (Now == Revision) break;
        Root = Id;
        Revision = Now;
        StepFinished(Assembly);
        return;
    }
    if (!Root.IsEmpty() && !bFound) return;
    const auto Player = Object(Next, TEXT("player"));
    if (Work == EWork::Under)
    {
        const bool bBusy = !String(Object(Player, TEXT("action")), TEXT("id")).IsEmpty();
        // The new part can arrive a little after the work that made it ends.
        if (bBusy) { bSawAction = true; WorkEnded = 0; }
        else if (bSawAction && WorkEnded == 0) WorkEnded = FPlatformTime::Seconds();
        return;
    }
    // Picking up or putting down materials changes what can be built next.
    double Carried;
    if (Number(Player, TEXT("inventoryRevision"), Carried) && Carried != CarriedRevision)
    {
        CarriedRevision = Carried;
        Recheck(CheckDelay);
    }
}

// Presentation

void FOpenLegendHouse::Redraw()
{
    auto* Scene = Host.Scene();
    if (!Scene) return;
    TArray<FPlannedPart> Parts;
    // Mesh ages use the world clock, which stops while the game window does.
    const double Shift = Scene->GetWorld()->GetTimeSeconds() - FPlatformTime::Seconds();
    if (Stage == EStage::Corner && Aim)
    {
        FHousePart Marker;
        Marker.At = *Aim;
        Marker.Length = Marker.Depth = .22;
        Marker.Height = WallHeight;
        Parts.Add({Marker, EPlanLook::Next, 0});
    }
    const bool bRoom = Stage == EStage::Opposite || (Stage == EStage::Planned && Ghosts.IsEmpty() && Root.IsEmpty() && !bChecked);
    if (bRoom)
    {
        const double X = Extent.X / 100., Z = Extent.Y / 100.;
        for (int32 I = 0; I < 4; ++I)
        {
            FHousePart Sheet;
            Sheet.bAlongX = I < 2;
            Sheet.At = Site + (I < 2 ? FVector(X / 2, 0, I * Z) : FVector((I - 2) * X, 0, Z / 2));
            Sheet.Length = I < 2 ? X : Z;
            Sheet.Height = WallHeight;
            Sheet.Depth = .08;
            Parts.Add({Sheet, EPlanLook::Ready, DrawnAt + Shift});
        }
    }
    if (Stage == EStage::Planned)
        for (const auto& Ghost : Ghosts)
            Parts.Add({Ghost.Part, bPlanProblem ? EPlanLook::Refused : Ghost.Step == PointedStep && !PointedStep.IsEmpty() && CanPick(Ghost) ? EPlanLook::Pointed
                : Ghost.Step == NextStep ? EPlanLook::Next : Ghost.bReady ? EPlanLook::Ready : EPlanLook::Waiting, Ghost.Born + Shift});
    Scene->ShowBuildingPlan(Parts);
}

FText FOpenLegendHouse::Size() const
{
    if (Stage == EStage::Corner || Extent == FIntPoint::ZeroValue) return {};
    return FText::FromString(Meters(FMath::Max(Extent.X, Extent.Y)) + TEXT(" × ") + Meters(FMath::Min(Extent.X, Extent.Y)) + TEXT(" m"));
}

FText FOpenLegendHouse::Status() const
{
    const auto Say = [](const TCHAR* Text) { return FText::FromString(Text); };
    if (Stage == EStage::Corner) return Say(TEXT("Choose where one corner goes."));
    if (Stage == EStage::Opposite) return Say(TEXT("Now choose the opposite corner."));
    if (IsPaused()) return Say(TEXT("The game is paused."));
    if (Work != EWork::None)
    {
        const auto Label = String(Object(Object(View(), TEXT("player")), TEXT("action")), TEXT("label"));
        if (!Label.IsEmpty()) return FText::FromString(Label);
        return Say(bSawAction ? TEXT("Just a moment…") : TEXT("Getting started…"));
    }
    if (bPlanProblem) return FText::FromString(Problem);
    if (!Refusal.IsEmpty()) return FText::FromString(Refusal);
    if (!bChecked) return Say(TEXT("Checking the plan…"));
    return Stopped.IsEmpty() ? Say(TEXT("Ready to build.")) : FText::FromString(Stopped);
}

FText FOpenLegendHouse::Hint() const
{
    const TCHAR* Text = TEXT("");
    if (Work != EWork::None) return FText();
    if (Stage == EStage::Corner) Text = TEXT("Click the ground, or hold and drag to draw the whole room. Arrow keys and Enter work too.");
    else if (Stage == EStage::Opposite) Text = TEXT("Click again or let go to finish. Escape goes back.");
    else if (Root.IsEmpty()) Text = TEXT("Click a wall section to change it between wall, door and window.");
    else if (StepsLeft > 0) Text = TEXT("Click a bright part to build that one next.");
    return FText::FromString(Text);
}

void FOpenLegendHouse::RefreshMaterials()
{
    if (!MaterialRows) return;
    MaterialRows->ClearChildren();
    const auto& Style = FMenuStyle::Get();
    if (Materials.IsEmpty()) return;
    MaterialRows->AddSlot().AutoHeight().Padding(0, 8, 0, 2)[
        Row(FText::FromString(TEXT("Carried and still needed")), Style.Eyebrow(9), Style.Muted)];
    for (const auto& Material : Materials)
    {
        const bool bEnough = Material.Carried >= Material.Needed;
        MaterialRows->AddSlot().AutoHeight().Padding(0, 1)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[Row(FText::FromString(Material.Name), Style.Body(10.5f), Style.Ink)]
            + SHorizontalBox::Slot().AutoWidth()[Row(FText::FromString(FString::Printf(TEXT("%d of %d"), Material.Carried, Material.Needed)),
                Style.Body(10.5f), bEnough ? Style.Gold : Style.Ink)]];
    }
}

TSharedRef<SWidget> FOpenLegendHouse::Panel()
{
    const auto& Style = FMenuStyle::Get();
    const auto Button = [&](TAttribute<FText> Label, bool bPrimary, TFunction<bool()> Shown, TFunction<bool()> Allowed, TFunction<void()> Press)
    {
        return SNew(SButton).ButtonStyle(bPrimary ? &Style.Primary : &Style.Quiet).TextStyle(&Style.ControlLabel)
            .Text(Label).AccessibleText(Label)
            .Visibility_Lambda([Shown = MoveTemp(Shown)] { return Shown() ? EVisibility::Visible : EVisibility::Collapsed; })
            .IsEnabled_Lambda([Allowed = MoveTemp(Allowed)] { return Allowed(); })
            .OnClicked_Lambda([Press = MoveTemp(Press)] { Press(); return FReply::Handled(); });
    };
    const auto Always = [] { return true; };
    const auto Words = [](const TCHAR* Text) { return TAttribute<FText>(FText::FromString(Text)); };
    const auto Planned = [this] { return Stage == EStage::Planned; };
    // A finished building offers nothing more to do here.
    const auto Finished = [this] { return Stage == EStage::Planned && bChecked && !Root.IsEmpty() && StepsLeft == 0; };
    const auto Busy = [this] { return bKeepBuilding || Work != EWork::None; };
    auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(6, 6));
    Buttons->AddSlot()[Button(Words(TEXT("Keep building")), true, [Planned, Busy, Finished] { return Planned() && !Busy() && !Finished(); },
        [this] { return CanBuild(); }, [this] { bKeepBuilding = true; Build({}); })];
    Buttons->AddSlot()[Button(Words(TEXT("Build one part")), false, [Planned, Busy, Finished] { return Planned() && !Busy() && !Finished(); },
        [this] { return CanBuild(); }, [this] { Build({}); })];
    Buttons->AddSlot()[Button(Words(TEXT("Stop")), true, [Planned, Busy] { return Planned() && Busy(); }, Always, [this] { StopBuilding(); })];
    Buttons->AddSlot()[Button(Words(TEXT("Draw again")), false, [this, Busy] { return Stage == EStage::Planned && Root.IsEmpty() && !Busy(); },
        Always, [this] { Begin(); })];
    Buttons->AddSlot()[Button(TAttribute<FText>::CreateLambda([this, Finished]
        { return FText::FromString(IsDrawing() ? TEXT("Cancel") : Finished() ? TEXT("Done") : TEXT("Hide plan")); }), false, Always, Always, [this] { Show(EStage::Closed); })];
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Font(Style.Title(16)).ColorAndOpacity(Style.Ink)
                .Text_Lambda([this] { return FText::FromString(Name); })]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(STextBlock).Font(Style.Body(11)).ColorAndOpacity(Style.Gold)
                .Text_Lambda([this] { return Size(); })]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)[SNew(STextBlock).Font(Style.Body(12)).ColorAndOpacity(Style.Ink)
            .AutoWrapText(true).Text_Lambda([this] { return Status(); })]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 3, 0, 0)[SNew(STextBlock).Font(Style.Body(10)).ColorAndOpacity(Style.Muted)
            .AutoWrapText(true).Text_Lambda([this] { return Hint(); })]
        + SVerticalBox::Slot().AutoHeight()[SNew(SBox)
            .Visibility_Lambda([Planned] { return Planned() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })[
                SAssignNew(MaterialRows, SVerticalBox)]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 10, 0, 0)[Buttons];
}
