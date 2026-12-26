// Shows and sounds work on trees, rocks and workshop pieces, and trees coming down.
//
// The server says who works on what, in `workAnimation`, and nothing about single blows. The
// rhythm here is only presentation: it runs while the server says that the work is under way,
// and stops the moment it does not. Everything comes from this player's own view. A sound that
// their character only heard is reported by an event instead, with a rough direction.
//
// Which work looks and sounds like what belongs to the world (see OpenLegendWorkSounds.h).
#include "OpenLegendScene.h"

#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendGlass.h"
#include "OpenLegendJson.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

using namespace OpenLegend;

namespace
{
    // Shares of one stroke: hold the tool up, bring it down faster and faster, rest it on the
    // work, then lift. A stroke starts with the lift, so nobody hits anything at first sight.
    constexpr double RaisedUntil = .28, BlowAt = .45, RestUntil = .58;
    // Farther than this a chip is smaller than a pixel on a 1080-line screen.
    constexpr double PiecesInSight = 4500., DustInSight = 14000.;
    constexpr double CaptionSeconds = 4., CaptionAgainAfter = 30.;
    constexpr int32 MaxCaptions = 3;
    // Where to place something that was heard but not seen, in centimetres.
    constexpr double HeardFrom = 2500.;
    // An event older than this in real seconds is history, for example after a time jump.
    constexpr double EventIsFresh = 5.;

    // The right hand and forearm of each kind of rig that people use.
    const TPair<const TCHAR*, const TCHAR*> Hands[] = {{TEXT("RightHand"), TEXT("RightForeArm")},
        {TEXT("wrist_R"), TEXT("lowerarm01_R")}, {TEXT("wrist.R"), TEXT("lowerarm01.R")}, {TEXT("hand_r"), TEXT("lowerarm_r")}};

    double SwingAt(double Share)
    {
        if (Share < RaisedUntil) return 0.;
        if (Share < BlowAt) return FMath::Square((Share - RaisedUntil) / (BlowAt - RaisedUntil));
        if (Share < RestUntil) return 1.;
        return 1. - FMath::SmoothStep(0., 1., (Share - RestUntil) / (1. - RestUntil));
    }
}

void AOpenLegendScene::LoadWork()
{
    FString Json, Path;
    TSharedPtr<FJsonObject> Work;
    // A build without the released art has no such file. Work is then silent and still.
    if (FFileHelper::LoadFileToString(Json, *(FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss/Work.json")))
        && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Work) && Work)
    {
        WorkLooks.Load(Work);
        WorkSounds.Load(Object(Work, TEXT("sounds")));
    }
    if (GConfig->GetString(TEXT("OpenLegend.Art"), TEXT("DustPuff"), Path, GGameIni))
        DustPaint = LoadObject<UMaterialInterface>(nullptr, *Path);
}

void AOpenLegendScene::StopWork()
{
    for (auto& Pair : Strokes) RestFromWork(Pair.Key.IsEmpty() ? &OwnArt : Contacts.Contains(Pair.Key) ? &Contacts[Pair.Key].Art : nullptr);
    Strokes.Reset();
    WorkRows.Reset();
    OwnWork.Reset();
    WorkFires.Reset();
    EventRows.Reset();
    KnownEvents.Reset();
    Captions.Reset();
    LastCaptioned.Reset();
    WorkSounds.Stop();
    WorkBits.Clear();
}

void AOpenLegendScene::ShowWork(const FObject& View)
{
    if (!View || Scope.IsEmpty()) return;
    // Sound the falls that this view brought before reading its events, which report the same ones.
    ListenFrom();
    TickFalls();
    HearEvents(View);

    const auto Rows = View->TryGetField(TEXT("entities"));
    const auto Own = Object(Object(View, TEXT("player")), TEXT("workAnimation"));
    if (Rows == WorkRows && Own == OwnWork) return;
    WorkRows = Rows;
    OwnWork = Own;
    TSet<FString> Working;
    TMap<FString, FVector> Fires;
    const auto Follow = [&](const FString& Worker, const FObject& Work)
    {
        if (!Work) return;
        const FString Id = String(Work, TEXT("id")), Tree = String(Work, TEXT("scenery")), Piece = String(Work, TEXT("contact"));
        const FString Tool = WorkLooks.ToolLook(String(Work, TEXT("tool")));
        FString Look;
        if (const auto* Target = Workables.Find(Tree)) Look = Target->Key;
        else if (const auto* Contact = Contacts.Find(Piece)) Look = String(Contact->Projection, TEXT("appearance"));
        const auto* Kind = WorkLooks.Kind(Look, Tool);
        if (!Kind) return;
        Working.Add(Worker);
        auto& Stroke = Strokes.FindOrAdd(Worker);
        if (!SameWireText(Stroke.Work, Id) || Stroke.Kind != Kind)
        {
            Stroke = {Id, Tree, Piece, Tool, Kind, RestUntil};
            // The player's own work is on their action bar already.
            if (!Worker.IsEmpty())
                if (const auto At = WorkPlace(Stroke, Contacts.FindChecked(Worker).Foot)) Caption(*Kind, ToScene(*At), true);
        }
        if (const auto* Contact = Kind->bGlows ? Contacts.Find(Piece) : nullptr)
            Fires.Add(Piece, WorkPlace(Stroke, Worker.IsEmpty() ? ToWorld(OwnSceneLocation) : Contacts.FindChecked(Worker).Foot).Get(Contact->Foot));
    };
    Follow({}, Own);
    for (const auto& Row : Array(View, TEXT("entities")))
        if (const auto Source = Record(Row); Source && Source->HasField(TEXT("workAnimation")))
            if (const FString Id = String(Source, TEXT("id")); Contacts.Contains(Id)) Follow(Id, Object(Source, TEXT("workAnimation")));
    for (auto It = Strokes.CreateIterator(); It; ++It)
    {
        if (Working.Contains(It.Key())) continue;
        RestFromWork(It.Key().IsEmpty() ? &OwnArt : Contacts.Contains(It.Key()) ? &Contacts[It.Key()].Art : nullptr);
        It.RemoveCurrent();
    }

    // A furnace glows while someone keeps it hot. It shares the campfires' few lights.
    bool bFiresChanged = false;
    for (const auto& Pair : WorkFires)
        if (!Fires.Contains(Pair.Key) && VisibleFires.Remove(Pair.Key)) bFiresChanged = true;
    for (const auto& Pair : Fires)
        if (const auto* Lit = VisibleFires.Find(Pair.Key); !Lit || *Lit != Pair.Value)
        {
            VisibleFires.Add(Pair.Key, Pair.Value);
            bFiresChanged = true;
        }
    WorkFires = MoveTemp(Fires);
    if (bFiresChanged) RefreshFireLights(LastLightViewer);
    if (NeedsTick()) SetActorTickEnabled(true);
}

// Where the tool meets the work: on the side that faces the worker, in world metres.
TOptional<FVector> AOpenLegendScene::WorkPlace(const FStroke& Stroke, const FVector& Worker) const
{
    FVector Foot;
    double Height, Reach;
    if (const auto* Target = Workables.Find(Stroke.Scenery))
    {
        Foot = Target->Original.Foot;
        Height = Target->Height;
        Reach = Target->bTree ? Target->Trunk : .42 * Target->Width;
    }
    else if (const auto* Piece = Contacts.Find(Stroke.Contact))
    {
        Foot = Piece->Foot;
        Height = Piece->Height;
        Reach = .42 * Piece->Width;
        if (const double Length = Piece->Art.LaidMetres; Length > 0)
        {
            // Anywhere along a lying trunk will do, so take the nearest part of it.
            const FVector Along(FMath::Sin(Piece->Heading), 0., FMath::Cos(Piece->Heading));
            Foot += Along * FMath::Clamp((Worker - Foot) | Along, .2 * Length, .95 * Length);
            Foot.Y = GroundAt(Foot.X, Foot.Z, Foot.Y);
            Height = Piece->Art.LaidThick;
            Reach = .4 * Height;
        }
    }
    else return {};
    const FVector Towards(Worker.X - Foot.X, 0., Worker.Z - Foot.Z);
    return Foot + Towards.GetSafeNormal() * FMath::Min(Reach, .9 * Towards.Size())
        + FVector(0., FMath::Min(Stroke.Kind->Rise, .9 * Height), 0.);
}

void AOpenLegendScene::ShowBlow(const FWorkBlow& Blow, const FVector& At, const FVector& Out, double Ground, double Seconds)
{
    WorkSounds.Play(*this, Blow.Sound, At, Blow.Volume, Blow.Range);
    ShowBits(Blow, Blow.Pieces, At, Out, 0., Ground, Seconds);
}

void AOpenLegendScene::ShowBits(const FWorkBlow& Blow, int32 Count, const FVector& At, const FVector& Out, double Spread,
    double Ground, double DustSeconds)
{
    const bool bStill = IsGlassMotionReduced();
    const double Away = FVector::Dist(At, WorkEye);
    if (const auto* Look = Count > 0 ? WorkLooks.Piece(Blow.Piece) : nullptr; Look && Away < PiecesInSight)
        if (auto* Mesh = WorkModel(TEXT("bit.") + Blow.Piece))
            WorkBits.Throw(*this, *Mesh, *Look, Count, At, Out, Spread, Ground, bStill);
    // Dust says nothing without its movement. The pieces on the ground keep the mark instead.
    if (Blow.Dust && DustPaint && BodyShape && !bStill && Away < DustInSight)
        WorkBits.Puff(*this, *BodyShape, *DustPaint, At, *Blow.Dust * (.06f + .94f * WaterDaylight), Blow.DustMetres, DustSeconds);
}

// Work asks for these on every blow and every frame, so each is loaded once and kept.
UStaticMesh* AOpenLegendScene::WorkModel(const FString& Key)
{
    if (const auto* Known = WorkModels.Find(Key)) return *Known;
    const FString* Path = SceneryArt.Paths.Find(Key);
    return Path ? WorkModels.Add(Key, LoadObject<UStaticMesh>(nullptr, **Path)).Get() : nullptr;
}

void AOpenLegendScene::ListenFrom()
{
    const auto* Owner = GetWorld()->GetFirstPlayerController();
    const auto* Camera = Owner ? Owner->PlayerCameraManager.Get() : nullptr;
    WorkEye = Camera ? Camera->GetCameraLocation() : OwnSceneLocation;
    WorkEyeYaw = Camera ? Camera->GetCameraRotation().Yaw : OwnSceneYaw;
    WorkSounds.Tick(OwnBody ? OwnSceneLocation : WorkEye, WorkEye, bPictureAnimationPaused);
}

void AOpenLegendScene::TickWork(double Seconds)
{
    ListenFrom();
    TickFalls();
    const double Step = bPictureAnimationPaused ? 0. : Seconds;
    for (auto& Pair : Strokes) TickStroke(Pair.Key, Pair.Value, Step);
    WorkSounds.EndUnkept();
    WorkBits.Tick(Step);
    if (Step > 0. && !OpenLegendCaptionTimersPaused())
    {
        for (auto& Line : Captions) Line.Left -= Step;
        Captions.RemoveAll([](const FCaption& Line) { return Line.Left <= 0.; });
    }
}

void AOpenLegendScene::TickStroke(const FString& Worker, FStroke& Stroke, double Seconds)
{
    auto* Contact = Contacts.Find(Worker);
    if (!Contact && !Worker.IsEmpty()) return;
    auto& Art = Contact ? Contact->Art : OwnArt;
    const FVector Foot = Contact ? Contact->ShownFoot : ToWorld(OwnSceneLocation);
    const double Yaw = Contact ? Contact->ShownYaw : OwnSceneYaw;
    const auto& Kind = *Stroke.Kind;
    const double Before = Stroke.Phase;
    Stroke.Phase += Seconds * WorkPace / Kind.Seconds;
    const auto Place = WorkPlace(Stroke, Foot);
    if (Place)
    {
        const FVector At = ToScene(*Place), Out = (ToScene(Foot) - At).GetSafeNormal2D();
        const double Ground = ToScene(FVector(Foot.X, GroundAt(Place->X, Place->Z, Foot.Y), Foot.Z)).Z;
        const bool bBlow = FMath::FloorToInt(Stroke.Phase - BlowAt) > FMath::FloorToInt(Before - BlowAt);
        if (Kind.bLoops)
        {
            WorkSounds.Keep(*this, Worker + TEXT("|") + Stroke.Work, Kind.Sound, At, Kind.Volume, Kind.Range);
            if (bBlow) ShowBits(Kind, Kind.Pieces, At + FVector(0, 0, 60), Out, 0., Ground, 2.4);
        }
        else if (bBlow) ShowBlow(Kind, At, Out, Ground, 1.1);
    }
    PoseWork(Art, Stroke, Yaw);
}

// Moves the body with the nearest clip that its model has, and keeps the tool in its hand.
// A body without such a clip stands still and only works the tool.
void AOpenLegendScene::PoseWork(FBodyArt& Art, const FStroke& Stroke, double Yaw)
{
    // Walking, fighting and lying down come first.
    if (Art.Parts.IsEmpty() || Art.bMoving || Art.bLying || Art.FittedPhase || Art.StrikePhase)
    {
        Art.bWorking = false;
        DropTool(Art);
        return;
    }
    const auto& Movement = Stroke.Kind->Movement;
    const double Swing = IsGlassMotionReduced() ? 1. : SwingAt(FMath::Frac(Stroke.Phase));
    const auto* Known = Art.Model ? Art.Model->WorkClips.Find(Movement.Clip) : nullptr;
    if (Known && !Known->Clip.IsValid())
        if (auto* Loaded = LoadObject<UAnimationAsset>(nullptr, *Known->Path))
        {
            LoadedClips.AddUnique(Loaded);
            Known->Clip = Loaded;
        }
    auto* Clip = Known ? Known->Clip.Get() : nullptr;
    if (Clip)
    {
        // Something else may have started the idle clip again since the last frame.
        const bool bOther = Art.Parts.ContainsByPredicate([&](const auto& Part)
        {
            const auto* Mesh = Cast<USkeletalMeshComponent>(Part.Get());
            auto* Node = Mesh ? Mesh->GetSingleNodeInstance() : nullptr;
            return Mesh && (!Node || Node->GetCurrentAsset() != Clip);
        });
        SeekBodyClip(Art, Clip, bOther, false, FMath::Lerp(Movement.Raised, Movement.Struck, Swing));
        Art.bWorking = true;
    }

    auto* Model = Stroke.Tool.IsEmpty() ? nullptr : WorkModel(TEXT("tool.") + Stroke.Tool);
    if (!Model) return DropTool(Art);
    // Rigs disagree about which way a hand bone points, so aim the tool by the forearm.
    FVector Hand, Elbow;
    bool bHasHand = false;
    for (const auto& Part : Art.Parts)
    {
        const auto* Mesh = Cast<USkeletalMeshComponent>(Part.Get());
        for (const auto& Names : Hands)
        {
            if (bHasHand || !Mesh || Mesh->GetBoneIndex(Names.Key) == INDEX_NONE || Mesh->GetBoneIndex(Names.Value) == INDEX_NONE) continue;
            Hand = Mesh->GetSocketLocation(Names.Key);
            Elbow = Mesh->GetSocketLocation(Names.Value);
            bHasHand = true;
        }
    }
    if (!bHasHand) return DropTool(Art);
    const FQuat Facing = FRotator(0, Yaw, 0).Quaternion();
    const FVector Arm = (Hand - Elbow).GetSafeNormal();
    // An idle arm hangs down, which says nothing about where the work is.
    const FVector Level = Clip && !Arm.GetSafeNormal2D().IsZero() ? Arm.GetSafeNormal2D() : Facing.GetForwardVector();
    const double Angle = FMath::DegreesToRadians(FMath::Lerp(Movement.HaftRaised, Movement.HaftStruck, Swing));
    FVector Haft, Edge;
    if (Movement.bSweeps && Clip)
    {
        const FVector Axis = (Arm ^ FVector::UpVector).GetSafeNormal();
        Haft = FQuat(Axis, Angle).RotateVector(Arm);
        if (Haft.Z < Arm.Z) Haft = FQuat(Axis, -Angle).RotateVector(Arm);
        // The arm comes round from the right.
        Edge = -Facing.GetRightVector();
    }
    else
    {
        Haft = Level * FMath::Cos(Angle) + FVector::UpVector * FMath::Sin(Angle);
        Edge = Level * FMath::Sin(Angle) - FVector::UpVector * FMath::Cos(Angle);
    }
    auto* Tool = Art.Tool.Get();
    if (!Tool)
    {
        Tool = NewObject<UStaticMeshComponent>(this);
        Tool->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Tool->SetCanEverAffectNavigation(false);
        Tool->SetupAttachment(GetRootComponent());
        Tool->RegisterComponent();
        Art.Tool = Tool;
    }
    if (Tool->GetStaticMesh() != Model) Tool->SetStaticMesh(Model);
    // The bone sits at the wrist. The palm is a little farther along.
    Tool->SetWorldLocationAndRotation(Hand + 7. * Arm, FRotationMatrix::MakeFromZX(Haft, Edge).ToQuat());
}

void AOpenLegendScene::DropTool(FBodyArt& Art)
{
    if (auto* Tool = Art.Tool.Get()) Tool->DestroyComponent();
    Art.Tool.Reset();
}

void AOpenLegendScene::RestFromWork(FBodyArt* Art)
{
    if (!Art) return;
    DropTool(*Art);
    if (Art->bWorking) AnimateBody(*Art, Art->bMoving, Art->bGaitHeld, true);
    Art->bWorking = false;
}

// A tree cracks when it gives way, rushes down, and lands.
void AOpenLegendScene::TickFalls()
{
    if (ContactClockRate <= 0) return;
    for (const FString& Id : FallingTrees)
    {
        auto& Fall = *Workables.FindChecked(Id).Fall;
        if (!Fall.bCracked)
        {
            Fall.bCracked = true;
            Fall.bLanded = SceneryClock > Fall.LandsAt + ContactClockRate;
            const FVector At = ToScene(Fall.Strip.Foot + FVector(0., 1., 0.));
            // Someone who arrives while it is already going down has missed the crack, and one
            // who arrives after it came down has missed all of it.
            if (SceneryClock < Fall.StartsAt + .5 * ContactClockRate)
            {
                WorkSounds.Play(*this, WorkLooks.Cracks.Sound, At, WorkLooks.Cracks.Volume, WorkLooks.Cracks.Range);
                Caption(WorkLooks.Cracks, At, false);
                SeenCracks.Add(FPlatformTime::Seconds());
            }
        }
        const double Left = (Fall.LandsAt - SceneryClock) / ContactClockRate;
        // The rush ends at its loudest, so start it where it will end with the landing.
        const double Rush = WorkSounds.Seconds(WorkLooks.Rushes.Sound);
        if (!Fall.bRushed && SceneryClock >= Fall.StartsAt && Left <= Rush)
        {
            Fall.bRushed = true;
            if (Left > .1)
                WorkSounds.Play(*this, WorkLooks.Rushes.Sound, ToScene(Fall.Strip.Foot + Fall.Strip.Along() * (.5 * Fall.Strip.Length)),
                    WorkLooks.Rushes.Volume, WorkLooks.Rushes.Range, Rush - Left);
        }
        if (!Fall.bLanded && Left <= 0) LandTree(Fall);
    }
}

void AOpenLegendScene::LandTree(FWorkable::FFall& Fall)
{
    Fall.bLanded = true;
    SeenLandings.Add(FPlatformTime::Seconds());
    const auto& Lands = WorkLooks.Lands;
    const auto& Strip = Fall.Strip;
    const auto Along = [&](double Share)
    {
        const FVector At = Strip.Foot + Strip.Along() * (Share * Strip.Length);
        return ToScene(FVector(At.X, GroundAt(At.X, At.Z, At.Y), At.Z));
    };
    WorkSounds.Play(*this, Lands.Sound, Along(.5), Lands.Volume, Lands.Range);
    Caption(Lands, Along(.5), false);
    // Dust all along it, and leaves where the crown came down.
    constexpr int32 Spots = 5;
    for (int32 I = 0; I < Spots; ++I)
    {
        const double Share = (I + .8) / Spots;
        const FVector At = Along(Share);
        const bool bCrown = Share > .45;
        ShowBits(Lands, bCrown ? Lands.Pieces / 3 : 0, At + FVector(0, 0, bCrown ? 80. : 25.), FVector::ZeroVector,
            bCrown ? 35. * Strip.Crown : 0., At.Z, 2.6);
    }
}

// Events that this player's character perceived. Most falls are in view and have already
// sounded, and each of those accounts for one event. The rest were only heard, so they get a
// direction and no exact place.
void AOpenLegendScene::HearEvents(const FObject& View)
{
    const auto Rows = View->TryGetField(TEXT("events"));
    if (Rows == EventRows) return;
    const bool bFirst = !EventRows.IsValid();
    EventRows = Rows;
    TSet<FString> Now;
    for (auto* Seen : {&SeenCracks, &SeenLandings})
        Seen->RemoveAll([Oldest = FPlatformTime::Seconds() - EventIsFresh](double At) { return At < Oldest; });
    for (const auto& Value : Array(View, TEXT("events")))
    {
        const auto Event = Record(Value);
        const FString Id = String(Event, TEXT("id"));
        Now.Add(Id);
        if (bFirst || KnownEvents.Contains(Id) || ContactClockRate <= 0
            || SceneryClock - NumberOr(Event, TEXT("time"), 0) > EventIsFresh * ContactClockRate) continue;
        const FString Type = String(Event, TEXT("type"));
        const bool bCrack = SameWireText(Type, WorkLooks.Cracks.Event), bLands = SameWireText(Type, WorkLooks.Lands.Event);
        if (Type.IsEmpty() || (!bCrack && !bLands)) continue;
        if (auto& Seen = bCrack ? SeenCracks : SeenLandings; !Seen.IsEmpty()) { Seen.RemoveAt(0); continue; }
        const auto& Blow = bCrack ? WorkLooks.Cracks : WorkLooks.Lands;
        const FVector Ear = OwnBody ? OwnSceneLocation : WorkEye;
        FVector From = Ear;
        double Sector;
        if (Number(Object(Object(Event, TEXT("sound")), TEXT("direction")), TEXT("sector"), Sector))
            From += HeardFrom * ToScene(FVector(FMath::Cos(Sector * UE_DOUBLE_PI / 4.), 0., FMath::Sin(Sector * UE_DOUBLE_PI / 4.))).GetSafeNormal();
        WorkSounds.Play(*this, Blow.Sound, From, Blow.Volume, Blow.Range);
        Caption(Blow, From, false);
    }
    KnownEvents = MoveTemp(Now);
}

void AOpenLegendScene::Caption(const FWorkBlow& Blow, const FVector& At, bool bOften)
{
    const FVector Offset = At - (OwnBody ? OwnSceneLocation : WorkEye);
    if (Blow.Caption.IsEmpty() || Offset.Size() > 100. * Blow.Range) return;
    // Steady work nearby would otherwise fill the list each time that somebody starts again.
    const double Real = FPlatformTime::Seconds();
    if (const double* Last = LastCaptioned.Find(Blow.Caption); bOften && Last && Real - *Last < CaptionAgainAfter) return;
    LastCaptioned.Add(Blow.Caption, Real);
    FString Where;
    // The same way round as the sound itself, which follows the camera. Right beside the
    // character a direction would only jump about.
    if (Offset.Size2D() > 200.)
    {
        const double Turn = FMath::FindDeltaAngleDegrees(WorkEyeYaw, FMath::RadiansToDegrees(FMath::Atan2(Offset.Y, Offset.X)));
        Where = FMath::Abs(Turn) < 45. ? TEXT(", ahead") : FMath::Abs(Turn) > 135. ? TEXT(", behind you")
            : Turn < 0. ? TEXT(", to your left") : TEXT(", to your right");
    }
    const FString Text = TEXT("[") + Blow.Caption + Where + TEXT("]");
    Captions.RemoveAll([&](const FCaption& Line) { return SameWireText(Line.Text, Text); });
    if (Captions.Num() >= MaxCaptions) Captions.RemoveAt(0);
    Captions.Add({Text, CaptionSeconds * FMath::Clamp(double(OpenLegendCaptionReadingScale()), .5, 3.)});
    SetActorTickEnabled(true);
}

FString AOpenLegendScene::SoundCaptions() const
{
    return FString::JoinBy(Captions, TEXT("\n"), [](const FCaption& Line) { return Line.Text; });
}

// Work whose worker is out of sight still shows on what they work on.
void AOpenLegendScene::ShowNewCut(const FString& Id, const FWorkable& Workable)
{
    for (const auto& Pair : Strokes)
        if (SameWireText(Pair.Value.Scenery, Id)) return;
    const auto* Kind = WorkLooks.Kind(Workable.Key, {});
    if (!Kind) return;
    const auto& Foot = Workable.Original.Foot;
    ShowBlow(*Kind, ToScene(Foot + FVector(0., FMath::Min(Kind->Rise, .9 * Workable.Height), 0.)), FVector::ZeroVector,
        ToScene(Foot).Z, 1.1);
}

// A trunk is far longer than the space it takes up in the server's view. Rest both of its ends
// on the ground, and let the pointer find all of it. The usual round pick shape can't do that:
// stretching a sphere's collision leaves a small ball in the middle.
void AOpenLegendScene::LayAlongGround(FContact& Contact, const FVector& Foot)
{
    auto& Art = Contact.Art;
    auto* Pick = Contact.Mesh.Get();
    if (!Pick) return;
    const bool bLaid = Art.LaidMetres > 0.;
    if (bLaid != (Pick->GetStaticMesh() == BoxShape)) Pick->SetStaticMesh(bLaid ? BoxShape : BodyShape);
    if (!bLaid) return;
    const FVector Along(FMath::Sin(Contact.Heading), 0., FMath::Cos(Contact.Heading)), End = Foot + Along * Art.LaidMetres;
    const double Rise = GroundAt(End.X, End.Z, Foot.Y) - Foot.Y, Yaw = ToSceneYaw(Contact.Heading);
    Art.Pitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Rise, Art.LaidMetres)), -35., 35.);
    PlaceBodyArt(Art, ToScene(Foot), Yaw);
    const FRotator Lies(Art.Pitch, Yaw, 0);
    // A little thicker than the wood, so that a thin trunk is easy to point at. It begins at the cut end,
    // which leaves the stump free.
    constexpr double Spare = .2;
    Pick->SetWorldLocationAndRotation(ToScene(Foot)
        + Lies.RotateVector(50. * FVector(Art.LaidFrom + Art.LaidMetres, 0., Art.LaidThick)), Lies);
    Pick->SetWorldScale3D(100. * FVector(Art.LaidMetres - Art.LaidFrom, Art.LaidThick + Spare, Art.LaidThick + Spare)
        / Pick->GetStaticMesh()->GetBoundingBox().GetSize());
}

bool AOpenLegendScene::LiesAlongGround(const FString& Contact) const
{
    const auto* Found = Contacts.Find(Contact);
    return Found && Found->Art.LaidMetres > 0.;
}
