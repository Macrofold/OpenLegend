// Laying a low wall: the player marks a line in two clicks, reads what it takes, and the
// character lays one section after another.
//
// The line lives only here. The server knows single sections, so this asks about each before
// the work starts, and then for the next one when the last is finished. A place that is or
// becomes blocked is left out, which lets a line run up to a trunk and carry on behind it.
// Anything else that goes wrong ends the line.
#include "OpenLegendPlayer.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendScene.h"

#include "Algo/Reverse.h"

using namespace OpenLegend;

namespace
{
const FString WallFinishedEvent = TEXT("hearth-placed");

// Every square from one to the other. Each shares a side with the next, so a wall along
// them has no holes.
TArray<FIntPoint> SquaresBetween(const FIntPoint& From, const FIntPoint& To)
{
    const FIntPoint Reach = To - From;
    const int32 Across = FMath::Abs(Reach.X), Down = FMath::Abs(Reach.Y);
    TArray<FIntPoint> Squares{From};
    for (int32 X = 0, Y = 0; X < Across || Y < Down;)
    {
        // Step along whichever way lags behind the straight line.
        if ((1 + 2 * X) * Down < (1 + 2 * Y) * Across) ++X;
        else ++Y;
        Squares.Emplace(From.X + X * FMath::Sign(Reach.X), From.Y + Y * FMath::Sign(Reach.Y));
    }
    return Squares;
}

FString Sections(int32 Count)
{
    return Count == 1 ? FString(TEXT("1 section")) : FString::Printf(TEXT("%d sections"), Count);
}

}

// The server refuses these because of the place, not because of the builder.
bool AOpenLegendPlayer::IsPlaceRefused(const FString& Code)
{
    return Code == TEXT("blocked-placement") || Code == TEXT("occupied-placement")
        || Code == TEXT("unsupported-placement") || Code == TEXT("blocked-stance");
}

FString AOpenLegendPlayer::WallCost(const FWallLine& Line) const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    const int32 Count = Line.Sections.Num();
    const double Need = Count * Line.MaterialEach;
    const double Carried = NumberOr(Object(View, TEXT("craftStock")), *Line.Material, 0);
    FString Text = FString::Printf(TEXT("%s · %s × %s"), *Sections(Count), *FText::AsNumber(Need).ToString(), *Line.MaterialName);
    if (Carried >= Need) Text += TEXT(", and you have enough");
    else Text += FString::Printf(TEXT(", and you have %s, enough for %d"), *FText::AsNumber(Carried).ToString(),
        Line.MaterialEach > 0 ? FMath::FloorToInt32(Carried / Line.MaterialEach) : 0);
    const auto Clock = Object(View, TEXT("clock"));
    const double Rate = NumberOr(Clock, TEXT("baseRatio"), 0) * NumberOr(Clock, TEXT("speed"), 0);
    if (Rate > 0)
        Text += FString::Printf(TEXT(" · about %s seconds of work"),
            *FText::AsNumber(FMath::RoundToInt(Count * Line.WorkSeconds / Rate)).ToString());
    return Text + TEXT(".");
}

void AOpenLegendPlayer::BeginWallLine(const FObject& Choice)
{
    if (!BuildDraft) return;
    auto& Line = BuildDraft->Wall.Emplace();
    const auto& Inputs = Array(Choice, TEXT("inputs"));
    const auto Input = Inputs.IsEmpty() ? nullptr : Record(Inputs[0]);
    Line.Material = String(Input, TEXT("definitionId"));
    Line.MaterialName = String(Input, TEXT("name"));
    Line.MaterialEach = NumberOr(Input, TEXT("quantity"), 0);
    Line.WorkSeconds = NumberOr(Choice, TEXT("workSeconds"), 0);
    Line.Height = NumberOr(Choice, TEXT("heightMetres"), 0);
    MarkWallLine(BuildDraft->Cursor);
}

void AOpenLegendPlayer::MarkWallLine(const FVector2D& Cursor)
{
    if (!BuildDraft || !BuildDraft->Wall || !Scene) return;
    auto& Draft = *BuildDraft;
    auto& Line = *Draft.Wall;
    Draft.Cursor = Cursor;
    Line.Sections.Reset();
    Line.Crossed.Reset();
    Line.Blocked = 0;
    const TCHAR* Ask = Line.From ? TEXT("Click where the wall ends.") : TEXT("Click where the wall starts.");
    const auto Say = [&](const FString& Status)
    {
        Outcome = FString::Printf(TEXT("%s The arrow keys and Enter work too. Escape cancels.\n%s"), Ask, *Status);
    };
    const auto Hit = TraceSelection(Cursor);
    if (!Hit)
    {
        Line.To.Reset();
        Scene->ShowWallPreview({});
        return Say(TEXT("There is no ground at that point."));
    }
    Line.To = FIntPoint(FMath::RoundToInt32(Hit->Position.X), FMath::RoundToInt32(Hit->Position.Z));
    double NearY = Hit->Position.Y;
    int32 Standing = 0;
    // Start at the pointed end, whose height is known, and follow the ground from there.
    for (const auto& Square : SquaresBetween(*Line.To, Line.From.Get(*Line.To)))
    {
        if (Scene->HasWall(Square)) { ++Standing; continue; }
        FString Support;
        const auto Ground = Scene->WallGround(Square, NearY, Support);
        if (!Ground) { Line.Crossed.Emplace(Square.X, NearY, Square.Y); continue; }
        NearY = Ground->Y;
        Line.Sections.Add({*Ground, Support});
    }
    ShowWallLine();
    if (Line.Sections.IsEmpty())
        return Say(Standing && Line.Crossed.IsEmpty() ? TEXT("A wall already stands there.") : TEXT("A wall can't stand there. Choose dry, open ground."));
    FString Status = WallCost(Line);
    if (!Line.Crossed.IsEmpty()) Status += TEXT(" It can't stand where there is a cross.");
    Say(Status);
}

void AOpenLegendPlayer::ShowWallLine()
{
    const auto& Line = *BuildDraft->Wall;
    TArray<AOpenLegendScene::FWallMark> Marks;
    for (const auto& Section : Line.Sections) Marks.Add({Section.Position, Line.Height, true});
    for (const auto& Foot : Line.Crossed) Marks.Add({Foot, Line.Height, false});
    Scene->ShowWallPreview(Marks);
}

// The first click sets the start. The second one is ready for the review.
bool AOpenLegendPlayer::EndWallLine()
{
    if (!BuildDraft || !BuildDraft->Wall) return false;
    auto& Draft = *BuildDraft;
    auto& Line = *Draft.Wall;
    if (!Line.From)
    {
        if (Line.To && !(Line.Sections.IsEmpty() && !Scene->HasWall(*Line.To))) Line.From = Line.To;
        MarkWallLine(Draft.Cursor);
        return false;
    }
    if (Line.Sections.IsEmpty()) return false;
    // Lay it from the nearer end.
    FVector Foot;
    if (Point(Object(Object(Session()->GetView(), TEXT("player")), TEXT("position")), Foot)
        && FVector::DistSquared(Foot, Line.Sections.Last().Position) < FVector::DistSquared(Foot, Line.Sections[0].Position))
        Algo::Reverse(Line.Sections);
    RestartWallCheck();
    ++Draft.Revision;
    Draft.Preview.Reset();
    Draft.Status = TEXT("Checking the line…");
    return true;
}

void AOpenLegendPlayer::RestartWallCheck()
{
    auto& Line = *BuildDraft->Wall;
    Line.Next = 0;
    Line.First.Reset();
    if (!Line.Sections.IsEmpty()) BuildDraft->Site = Line.Sections[0];
}

// Takes the answer about one section and asks about the next. False while there are more.
// At the end, the answer about the first good section stands for the whole line: it says
// whether the builder and their stone are ready.
bool AOpenLegendPlayer::CheckWallSection(FObject& Result)
{
    auto& Draft = *BuildDraft;
    auto& Line = *Draft.Wall;
    if (!Line.Sections.IsValidIndex(Line.Next)) return true;
    const bool bFits = Bool(Result, TEXT("ok"));
    if (Result && !bFits && IsPlaceRefused(String(Result, TEXT("code"))))
    {
        Line.Crossed.Add(Line.Sections[Line.Next].Position);
        Line.Sections.RemoveAt(Line.Next);
        ++Line.Blocked;
        if (Scene) ShowWallLine();
        if (Line.Sections.IsEmpty()) return true;
    }
    else if (Line.Next++ == 0)
    {
        Line.First = Result;
        if (!bFits) return true;
    }
    const bool bMore = Line.Sections.IsValidIndex(Line.Next);
    Draft.Site = Line.Sections[bMore ? Line.Next : 0];
    if (bMore) ++Draft.Revision;
    else Result = Line.First;
    return !bMore;
}

// The player pressed the button, which asks for the first section. From here on the line
// no longer needs the review: closing it leaves the character to their work.
void AOpenLegendPlayer::BeginWallWork(const FObject& Command)
{
    const auto& Draft = *BuildDraft;
    FWallWork Next;
    Next.Definition = Draft.Definition;
    Next.Asked = Command;
    Next.Left = Draft.Wall->Sections;
    Next.Total = Next.Left.Num();
    Next.Left.RemoveAt(0);
    Next.Current.Emplace(Session()->GetView(), WallFinishedEvent);
    WallWork = MoveTemp(Next);
}

void AOpenLegendPlayer::AskForWallSection()
{
    auto& Work = *WallWork;
    if (Work.Left.IsEmpty()) return EndWallWork({});
    const auto Site = Work.Left[0];
    Work.Left.RemoveAt(0);
    auto Place = EncodePoint(Site.Position);
    Place->SetStringField(TEXT("surfaceId"), Site.Support);
    auto Plan = MakeShared<FJsonObject>();
    Plan->SetObjectField(TEXT("definition"), MakeShared<FJsonObject>(*Work.Definition));
    Plan->SetObjectField(TEXT("site"), Place);
    auto Command = MakeShared<FJsonObject>();
    Command->SetStringField(TEXT("type"), TEXT("place-hearth"));
    Command->SetObjectField(TEXT("hearthPlan"), Plan);
    Work.Current.Emplace(Session()->GetView(), WallFinishedEvent);
    Work.Asked = Command;
    if (!SubmitCommand(Command) && WallWork) EndWallWork(TEXT("Could not ask for the next section. Mark the rest again."));
}

void AOpenLegendPlayer::AnswerWallSection(const FObject& Command, TOptional<bool> Accepted, const FString& Code, const FString& Message)
{
    if (!WallWork || !WallWork->Asked || WallWork->Asked != Command) return;
    auto& Work = *WallWork;
    Work.Asked.Reset();
    if (Accepted.Get(false))
    {
        Work.Current->Begin();
        SayOfWall(FString::Printf(TEXT("Laying section %d of %d."), Work.Done + Work.LeftOut + 1, Work.Total));
    }
    else if (Accepted && IsPlaceRefused(Code))
    {
        ++Work.LeftOut;
        AskForWallSection();
    }
    else EndWallWork(Accepted ? Message : TEXT("The game could not confirm the next section."));
}

void AOpenLegendPlayer::UpdateWallWork(const FObject& View)
{
    if (!WallWork || WallWork->Asked || !WallWork->Current) return;
    switch (WallWork->Current->Read(View))
    {
    case FOwnWork::EState::Working: return;
    case FOwnWork::EState::Ended: return EndWallWork(TEXT("You stopped."));
    case FOwnWork::EState::Finished:
        if (!CanSubmitCommand()) return;
        ++WallWork->Done;
        if (!FOwnWork::IsFree(View) || Steering.HasLocalMovementInput()) return EndWallWork(TEXT("You stopped."));
        return AskForWallSection();
    // Someone or something got in the way after the character set off. If it was anything
    // else, the server refuses the next section too and says why.
    case FOwnWork::EState::Blocked:
        if (!CanSubmitCommand()) return;
        ++WallWork->LeftOut;
        AskForWallSection();
    }
}

void AOpenLegendPlayer::EndWallWork(const FString& Why)
{
    const auto Work = MoveTemp(*WallWork);
    WallWork.Reset();
    if (Work.Done == Work.Total) return SayOfWall(TEXT("The wall is finished."));
    if (Work.Done == 0) return SayOfWall(Why.IsEmpty() ? FString(TEXT("The wall can't stand there.")) : Why);
    SayOfWall(FString::Printf(TEXT("You laid %d of %s. %s"), Work.Done, *Sections(Work.Total),
        Why.IsEmpty() ? TEXT("The rest can't stand where you marked it.") : *Why));
}

// Someone marking the next line still needs to read where to click.
void AOpenLegendPlayer::SayOfWall(const FString& Text)
{
    if (!bPickingBuildSite) ShowOutcome(Text);
}
