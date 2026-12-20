// Copyright Open Legend contributors
#include "OpenLegendVoices.h"

#include "Framework/Application/SlateApplication.h"
#include "Internationalization/BreakIterator.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendPreferences.h"
#include "OpenLegendSettings.h"
#include "OpenLegendVoiceOutput.h"
#include "Widgets/Accessibility/SlateAccessibleMessageHandler.h"

namespace OpenLegendSpeech
{
using namespace OpenLegend;
namespace
{
// Read only the listener's exact heard slices. Offsets are UTF-16 on both
// platforms, even where TCHAR is wider. Gaps never become synthesis input.
bool AdvanceParts(FLine& Line)
{
    const auto& Segments = Array(Line.Speech, TEXT("segments"));
    const auto& Plan = Array(Line.Speech, TEXT("readingParts"));
    const bool bPlanned = Line.Speech->HasField(TEXT("readingParts"));
    if (!bPlanned) Line.bDeviceOnly = true;
    const int32 Previous = Line.Parts.Num();
    int32 Part = 0;
    bool bGap = false;
    for (int32 Index = 0; Index < Segments.Num(); ++Index)
    {
        const auto Run = Record(Segments[Index]);
        if (String(Run, TEXT("kind")) != TEXT("heard"))
        {
            bGap = Part != 0;
            continue;
        }
        const FString Text = String(Run, TEXT("text"));
        if (Text.TrimStartAndEnd().IsEmpty()) continue;
        const auto Units = StringCast<UTF16CHAR>(*Text, Text.Len());
        int32 Start = 0;
        while (Start < Units.Length())
        {
            int32 End = Units.Length();
            bool bLast = false;
            FString Language;
            if (bPlanned)
            {
                if (!Plan.IsValidIndex(Part)) return Line.bOpen && Part == Line.Parts.Num();
                const auto Slice = Record(Plan[Part]);
                if (NumberOr(Slice, TEXT("segment"), -1) != Index || NumberOr(Slice, TEXT("start"), -1) != Start)
                    return false;
                const double To = NumberOr(Slice, TEXT("end"), -1);
                if (To <= Start || To > Units.Length() || To != int32(To)) return false;
                End = int32(To);
                Language = String(Slice, TEXT("language"));
                bLast = Bool(Slice, TEXT("endsPassage"));
            }
            else if (Part < Previous)
            {
                const auto& Known = Line.Parts[Part];
                End = Known.End;
                if (End <= Start || End > Units.Length()) return false;
                Language = Known.Language;
                bLast = Known.bEndsPassage;
            }
            else if (Line.bOpen) return true; // Unknown boundaries wait for closure.

            const auto Slice = StringCast<TCHAR>(Units.Get() + Start, End - Start);
            FPart Next{FString(Slice.Length(), Slice.Get()), Language, Index, End, bGap, bLast};
            if (Next.Words.TrimStartAndEnd().IsEmpty()) return false;
            if (Part < Previous)
            {
                const auto& Known = Line.Parts[Part];
                if (Known != Next || !SameWireText(Known.Words, Next.Words)) return false;
            }
            else Line.Parts.Add(MoveTemp(Next));
            Start = End;
            ++Part;
            bGap = false;
        }
    }
    if (Part < Previous || (bPlanned && Part != Plan.Num())) return false;
    if (!bPlanned && Part > Previous) Line.Parts.Last().bEndsPassage = true;
    return !Part || Line.Parts.Last().bEndsPassage;
}

FString DisplayText(const FObject& Presentation, const FObject& Speech, bool bOpen)
{
    FString Text = String(Presentation, TEXT("personalText"));
    const FString Delivery = String(Speech, TEXT("delivery"));
    if (Delivery == TEXT("whisper")) Text = TEXT("Whisper\n") + Text;
    else if (Delivery == TEXT("shout")) Text = TEXT("Shout\n") + Text;
    if (bOpen)
    {
        // The closing quote and any trailing cues move with the growing tail.
        // Keep them out of the confirmed prefix until the line is sealed.
        int32 End;
        if (Text.FindLastChar(TEXT('”'), End)) return Text.Left(End);
    }
    return Text;
}
}

bool FLine::SameSpeaker(const FLine& Other) const
{
    return (bSelf && Other.bSelf) || (!Speaker.IsEmpty() && SameWireText(Speaker, Other.Speaker));
}

void FLine::Silence()
{
    bSuppressed = true;
    bAdmitted = bStarted = false;
    Level = 0;
    Output.Reset();
    Parts.Reset();
}

void FLine::UpdatePiece()
{
    // HR04. Never move an already visible boundary behind the reading cursor.
    const auto Breaks = FBreakIterator::CreateCharacterBoundaryIterator();
    Breaks->SetStringRef(*Text + Start, Text.Len() - Start);
    int32 LastSpace = 0;
    int32 Limit = Start;
    for (int32 Count = 0; (Count < PieceLimit || Limit < ReadTo) && Limit < Text.Len(); ++Count)
    {
        const int32 Next = Breaks->MoveToNext();
        if (Next == INDEX_NONE) break;
        Limit = Start + Next;
        if (FChar::IsWhitespace(Text[Limit - 1])) LastSpace = Limit;
    }
    End = Limit < Text.Len() && LastSpace > Start && LastSpace >= ReadTo ? LastSpace : Limit;
    FString Next = (Start ? TEXT("… ") : TEXT("")) + Text.Mid(Start, End - Start)
        + (End < Text.Len() || bOpen ? TEXT(" …") : TEXT(""));
    if (SameWireText(Next, Piece.ToString())) return;
    Piece = FText::FromString(MoveTemp(Next));
    bVisible = false; // Refit before starting sound or charging reading time.
}

bool FLine::TryCompactPiece()
{
    // HR04. Retry once for a new page or an append that outgrew its slot.
    // UpdatePiece keeps the entire timed prefix, even if it exceeds the compact limit.
    if (ReadTo == End || PieceLimit == CompactGraphemes || End - Start <= CompactGraphemes) return false;
    PieceLimit = CompactGraphemes;
    UpdatePiece();
    return true;
}

bool FLine::Read(double Delta, float Scale)
{
    if (!bVisible)
    {
        if (ReadThrough() && !HasTurn()) return true;
        Hidden += Delta;
        return false;
    }
    Hidden = 0;
    Remaining = FMath::Max(0., Remaining - Delta);
    if (Remaining > 0) return false;
    if (ReadTo == End)
    {
        if (End == Text.Len()) return !bOpen && !HasTurn();
        Start = End;
        PieceLimit = MaxGraphemes;
        UpdatePiece();
        return false;
    }
    int32 Words = 0, Codes = 0;
    bool bWord = ReadTo > Start && !FChar::IsWhitespace(Text[ReadTo - 1]);
    for (int32 Index = ReadTo; Index < End; ++Index)
    {
        const bool bNext = !FChar::IsWhitespace(Text[Index]);
        Words += bNext && !bWord;
        bWord = bNext;
        Codes += Text[Index] < 0xdc00 || Text[Index] > 0xdfff;
    }
    // Reserve two seconds to orient on each new page, never on an append.
    const double Seconds = FMath::Min(28., FMath::Max(Words * .3, Codes * .045));
    Duration = Remaining = Scale * (ReadTo == Start ? FMath::Max(4., 2. + Seconds) : Seconds);
    ReadTo = End;
#if WITH_ACCESSIBILITY
    if (Announced < End && FSlateApplication::IsInitialized())
    {
        const auto Handler = FSlateApplication::Get().GetAccessibleMessageHandler();
        if (Handler->IsActive()) Handler->MakeAccessibleAnnouncement(Text.Mid(Announced, End - Announced));
        Announced = End;
    }
#endif
    return false;
}

void FVoices::Stop()
{
    CheckMedia(FPlatformTime::Seconds());
    for (auto& Line : Lines) Line->Silence();
}

void FVoices::Suspend(bool bHide)
{
    bSuspended = bHide;
    Previous = 0;
    if (bHide) Stop();
    for (auto& Line : Lines) Line->bVisible = false;
}

bool FVoices::HasPlayback() const
{
    return Lines.ContainsByPredicate([](const auto& Line) { return Line->HasTurn(); });
}

void FVoices::RecordMiss(bool bSelf)
{
    if (!bSelf && Missed < 100) ++Missed;
}

FText FVoices::MissNotice() const
{
    const FString Count = Reported > 99 ? TEXT("99+") : FString::FromInt(Reported);
    if (!Reported) return FText::FromString(TEXT("Speech you may have missed"));
    return FText::FromString(Count + (Reported == 1 ? TEXT(" missed line") : TEXT(" missed lines"))
        + (bIncomplete ? TEXT(", possibly more") : TEXT("")));
}

void FVoices::Admit(const TSharedPtr<FLine>& Line)
{
    int32 Pending = 0, Same = 0;
    for (const auto& Other : Lines)
    {
        Pending += Other->Slot == INDEX_NONE;
        Same += Other->SameSpeaker(*Line);
    }
    if (Pending >= 24 || Same >= 3)
    {
        int32 Victim = INDEX_NONE;
        for (int32 I = 0; I < Lines.Num(); ++I)
        {
            const auto& Other = *Lines[I];
            if (Other.Slot != INDEX_NONE || (Same >= 3 && !Line->SameSpeaker(Other))) continue;
            if (!Other.bDirect) { Victim = I; break; }
            if (Line->bDirect && Victim == INDEX_NONE) Victim = I;
        }
        if (Victim == INDEX_NONE) { RecordMiss(Line->bSelf); return; }
        if (!Lines[Victim]->ReadThrough()) RecordMiss(Lines[Victim]->bSelf);
        Lines.RemoveAt(Victim);
    }
    Lines.Add(Line);
    Promote();
}

bool FVoices::CanPromote(int32 Index) const
{
    const auto& Line = *Lines[Index];
    if (Line.Slot != INDEX_NONE || Line.Text.IsEmpty()) return false;
    for (int32 I = 0; I < Lines.Num(); ++I)
        if ((I < Index || Lines[I]->Slot != INDEX_NONE) && Lines[I]->SameSpeaker(Line)) return false;
    return true;
}

void FVoices::Promote()
{
    bool Used[Slots] = {};
    for (const auto& Line : Lines)
        if (Line->Slot != INDEX_NONE) Used[Line->Slot] = true;
    for (int32 Slot = 0; Slot < Slots; ++Slot)
    {
        if (Used[Slot]) continue;
        FLine* Next = nullptr;
        for (int32 Index = 0; Index < Lines.Num(); ++Index)
        {
            const auto& Line = Lines[Index];
            if (!CanPromote(Index)) continue;
            if (Line->bDirect) { Next = Line.Get(); break; }
            if (!Next) Next = Line.Get();
        }
        if (!Next) return;
        Next->Slot = Slot;
        Next->Hidden = 0;
        Next->UpdatePiece();
    }
}

void FVoices::MakeSpace(int32 Index)
{
    // Lend a position held solely for audio. Keep the displaced turn's
    // reading cursor, original queue order and deadline.
    auto& Needed = *Lines[Index];
    const bool bNeedsSlot = Needed.Slot == INDEX_NONE;
    if (bNeedsSlot && !CanPromote(Index)) return;
    for (const auto& Line : Lines)
    {
        if (Line->Slot == INDEX_NONE || !Line->Waiting() || !Line->ReadThrough()) continue;
        if (!bNeedsSlot && (!Line->bVisible || Line->bYieldPlacement)) continue;
        Needed.bYieldPlacement = false;
        if (bNeedsSlot)
        {
            Swap(Line->Slot, Needed.Slot);
            Line->bVisible = false;
            Needed.Hidden = 0;
            Needed.UpdatePiece();
        }
        else Line->bYieldPlacement = true;
        return;
    }
}

void FVoices::Observe(const FObject& View, uint64 Reset, bool bActive)
{
    const auto Player = Object(View, TEXT("player"));
    const auto Access = Object(View, TEXT("access"));
    const double NewLife = NumberOr(Player, TEXT("life"), 0);
    const FString NewEpoch = String(View, TEXT("historyEpoch"));
    const FString NewScope = String(Access, TEXT("scope"));
    const FString NewTimeline = String(View, TEXT("saveTimeline"));
    const FString NewPlayer = String(Player, TEXT("id"));
    const bool bControl = Player && Bool(Access, TEXT("controlling"));
    const bool bChanged = !View || !SameWireText(NewScope, Scope) || !SameWireText(NewTimeline, Timeline)
        || !SameWireText(NewPlayer, PlayerId) || !SameWireText(Epoch, NewEpoch) || bListening != bControl || Life != NewLife;
    const bool bBaseline = bChanged || Reset != LastReset;
    if (bBaseline)
    {
        Stop();
        Lines.Reset();
        Previous = 0;
        if (bChanged)
        {
            Dismiss();
            Seen.Reset();
            RecentSpeech.Reset();
            bSuspended = false;
            Choice = MakeShared<FPermissions>();
            bNeedsProfile = true;
            bUnavailable = false;
        }
    }
    Epoch = NewEpoch;
    Scope = NewScope;
    Timeline = NewTimeline;
    PlayerId = NewPlayer;
    LastReset = Reset;
    Life = NewLife;
    bListening = bControl;
    bPaused = Bool(Object(View, TEXT("clock")), TEXT("paused"));
    FVector Foot;
    const bool bPosition = Point(Object(Player, TEXT("position")), Foot);
    for (auto& Line : Lines)
        if (!bPosition || FVector::DistSquared(Foot, Line->ReceivedAt) > .25) Line->Bearing = FVector::ZeroVector;

    const auto Events = View ? View->TryGetField(TEXT("events")) : nullptr;
    if (!bBaseline && Events && Window.Pin() == Events) return;
    Window = Events;
    const bool bPlay = bControl && bActive && !bSuspended && OpenLegendPreferences::IsLoaded()
        && OpenLegendVoiceVolume() > 0.f;
    const double Now = FPlatformTime::Seconds();
    TWireStringMap<int32> Current;
    bool bOverlap = Seen.IsEmpty();
    for (const auto& Item : Array(View, TEXT("events")))
    {
        const auto Event = Record(Item);
        const FString Id = String(Event, TEXT("id"));
        if (Id.IsEmpty()) continue;
        const auto* Old = Seen.Find(Id);
        bOverlap |= Old != nullptr;
        const auto Speech = Object(Event, TEXT("speech"));
        if (!Speech && (!Old || *Old == INDEX_NONE))
        {
            Current.Add(Id, INDEX_NONE);
            continue;
        }
        const auto Publication = Object(Event, TEXT("speechPublication"));
        const int32 Revision = NumberOr(Publication, TEXT("revision"), 0);
        Current.Add(Id, Old ? FMath::Max(*Old, Revision) : Revision);
        const auto Presentation = Object(Event, TEXT("speechPresentation"));
        const auto Display = Object(Event, TEXT("presentation"));
        bool bShow = true;
        if (!Speech || !Presentation || (Display && Display->TryGetBoolField(TEXT("displayToPlayer"), bShow) && !bShow))
        {
            if (Old) Lines.RemoveAll([&](const auto& L) { return SameWireText(Id, L->Id); });
            continue;
        }
        // A temporarily evicted occurrence can re-enter a full refresh. Never
        // treat that historical line as a new delivery or buy another reading.
        if (!Old && RecentSpeech.Contains(Id)) continue;
        if (!Old) RecentSpeech.Add(Id, true);
        const FString Perception = String(Speech, TEXT("perception"));
        const bool bSelf = Perception == TEXT("self");
        if (bBaseline || !bActive || bSuspended)
        {
            if (!bChanged && !Old) RecordMiss(bSelf);
            if (bBaseline || !Old) continue;
        }
        if (Old && *Old > Revision) continue;
        const auto Found = Lines.FindByPredicate([&](const auto& L) { return SameWireText(Id, L->Id); });
        if (!Found && Old) continue; // Baseline, expired, overflowed or revoked.
        auto Line = Found ? *Found : MakeShared<FLine>();
        // A visible contact can expire or return without a new word. Renew
        // only an already associated speaker, never an anonymous voice.
        if (Found && !Line->bSelf && Line->Speech != Speech && Object(Line->Speech, TEXT("speaker")))
        {
            Line->Contact = Object(Speech, TEXT("speaker")) && !Line->Speaker.IsEmpty()
                && SameWireText(Line->Speaker, String(Speech, TEXT("speakerReference")))
                ? String(Speech, TEXT("speakerContact")) : FString();
        }
        if (Found && (!Line->bOpen || Line->Revision >= Revision)) continue;
        const bool bOpen = String(Publication, TEXT("state")) == TEXT("open");
        FString Text = DisplayText(Presentation, Speech, bOpen);
        if (Found && !Line->Text.IsEmpty() && !Text.StartsWith(Line->Text, ESearchCase::CaseSensitive))
        {
            Line->Silence();
            Lines.Remove(Line);
            continue;
        }
        if (!Found)
        {
            Line->Id = Id;
            Line->Speaker = String(Speech, TEXT("speakerReference"));
            Line->Contact = String(Speech, TEXT("speakerContact"));
            Line->After = String(Speech, TEXT("playAfterEventId"));
            Line->bSelf = bSelf;
            const FString Delivery = String(Speech, TEXT("delivery"));
            if (Delivery == TEXT("whisper")) Line->Gain = .48f;
            else if (Delivery == TEXT("shout")) Line->Gain = 1.25f;
            if (String(Speech, TEXT("intelligibility")) == TEXT("partial")) Line->Gain *= .72f;
            Line->bDirect = bSelf || (!PlayerId.IsEmpty() && SameWireText(String(Event, TEXT("targetId")), PlayerId));
            double Sector;
            if (bPosition && Number(Object(Speech, TEXT("direction")), TEXT("sector"), Sector)
                && Point(Object(Speech, TEXT("listenerPosition")), Line->ReceivedAt)
                && FVector::DistSquared(Foot, Line->ReceivedAt) <= .25)
            {
                const double Angle = Sector * UE_DOUBLE_PI / 4.;
                Line->Bearing = ToScene(FVector(FMath::Cos(Angle), 0., FMath::Sin(Angle)));
            }
        }
        Line->Text = MoveTemp(Text);
        Line->Speech = Speech;
        Line->bOpen = bOpen;
        Line->Revision = Revision;
        const FString Clarity = String(Speech, TEXT("intelligibility"));
        if (!bPlay || (!bSelf && Perception != TEXT("heard")) || (Clarity != TEXT("clear") && Clarity != TEXT("partial")))
            Line->Silence();
        if (!Line->bSuppressed && !AdvanceParts(*Line)) Line->Silence();
        if (Line->Waiting() && !Line->Deadline) Line->ReadyAt(Now);
        if (!Found) Admit(Line);
        else if (Line->Slot != INDEX_NONE) Line->UpdatePiece();
    }
    if (RecentSpeech.Num() > 1024)
    {
        // Keep insertion order when compacting so the oldest IDs leave first.
        int32 Drop = RecentSpeech.Num() - 512;
        for (auto It = RecentSpeech.CreateIterator(); It && Drop > 0; ++It, --Drop) It.RemoveCurrent();
        RecentSpeech.CompactStable();
    }
    if (!bOverlap && !Current.IsEmpty()) bIncomplete = true;
    Seen = MoveTemp(Current);
    // A normal live-window eviction preserves accepted text and settled parts.
    // An open entry can no longer acquire additional readings after eviction.
    for (const auto& Line : Lines)
        if (Line->bOpen && !Seen.Contains(Line->Id)) Line->bOpen = false;
    Promote();
}
}
