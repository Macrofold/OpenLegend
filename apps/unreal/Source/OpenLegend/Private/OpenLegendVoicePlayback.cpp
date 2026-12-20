// Copyright Open Legend contributors
#include "OpenLegendVoices.h"

#include "AudioDevice.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendSettings.h"
#include "OpenLegendVoiceOutput.h"

namespace OpenLegendSpeech
{
using namespace OpenLegend;
namespace
{
constexpr TCHAR PermissionRoute[] = TEXT("/api/profile/voice-permissions");

void ApplyChoice(FPermissions& Choice, int32 Status, const FObject& Result)
{
    FPermissions Next;
    if (Status == 200)
    {
        Next.Revision = String(Result, TEXT("revision"));
        Next.Notice = FText::FromString(String(Result, TEXT("notice")));
        Next.bKnown = Result && Result->TryGetBoolField(TEXT("listen"), Next.bListen)
            && Result->TryGetBoolField(TEXT("send"), Next.bSend)
            && Result->TryGetBoolField(TEXT("available"), Next.bAvailable);
    }
    if (Next.bKnown && !Next.Revision.IsEmpty() && !Next.Notice.IsEmpty())
    {
        Choice = MoveTemp(Next);
        return;
    }
    // Keep the last known choices, including any immediate local withdrawal,
    // but require a confirmed revision before accepting another edit.
    Choice.bBusy = false;
    Choice.Revision.Reset();
    Choice.Notice = FText::FromString(TEXT("Couldn’t confirm your online voice choices. Reload to check them."));
}

bool Precedes(const FLine& Earlier, const FLine& Later)
{
    return Earlier.HasTurn() && (Earlier.SameSpeaker(Later) || SameWireText(Earlier.Id, Later.After));
}

void Advance(FLine& Line, double Now)
{
    const bool bYield = Line.Parts[Line.Part].bEndsPassage;
    ++Line.Part;
    const bool bMore = Line.Parts.IsValidIndex(Line.Part);
    if (bMore && Line.Parts[Line.Part].bGap) Line.BreakUntil = Now + .25;
    if (bYield || !bMore)
    {
        Line.bAdmitted = Line.bStarted = false;
        if (bMore) Line.ReadyAt(Now);
        else Line.Deadline = 0;
    }
}

void UseDevice(FLine& Line, double Now)
{
    Line.bDeviceOnly = true;
    if (!Line.Output || !Line.Output->bOnline) return;
    // Without qualified word timing, only an untouched part can restart.
    const bool bCut = Line.Output->PlayedSamples() > 0;
    Line.Output.Reset();
    Line.Level = 0;
    if (bCut) Advance(Line, Now);
}
}

void FVoices::LoadPermissions(UOpenLegendSession& Session, bool bRefresh)
{
    if (!Session.GetView() || Choice->bBusy || (!bNeedsProfile && !bRefresh)) return;
    bNeedsProfile = false;
    Choice->bBusy = true;
    const TWeakPtr<FPermissions> State = Choice;
    if (!Session.ReadGet(EOpenLegendRead::VoicePermissions, {}, [State](int32 Status, FObject Result)
    {
        if (auto Current = State.Pin()) ApplyChoice(*Current, Status, Result);
    }, [State] { return State.IsValid(); })) ApplyChoice(*Choice, 0, nullptr);
}

void FVoices::ChangePermission(UOpenLegendSession& Session, bool bSend, bool bValue)
{
    if (Choice->bBusy || Choice->Revision.IsEmpty()) return;
    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("revision"), Choice->Revision);
    Body->SetBoolField(TEXT("send"), bSend ? bValue : Choice->bSend);
    Body->SetBoolField(TEXT("listen"), bSend ? Choice->bListen : bValue);
    // Withdrawal applies to this player before the POST returns. Other listeners
    // are independently fenced by the server. A failed save stays device-only.
    if (!bValue)
    {
        if (bSend) Choice->bSend = false;
        else Choice->bListen = false;
        for (auto& Line : Lines)
            if (!bSend || Line->bSelf) Line->bDeviceOnly = true;
        CheckMedia(FPlatformTime::Seconds());
    }
    Choice->bBusy = true;
    if (!Session.Send(PermissionRoute, Body, [State = TWeakPtr<FPermissions>(Choice)](int32 Status, FObject Result)
    {
        if (auto Current = State.Pin()) ApplyChoice(*Current, Status, Result);
    })) ApplyChoice(*Choice, 0, nullptr);
}

FText FVoices::ListeningState() const
{
    if (OpenLegendVoiceVolume() <= 0) return FText::FromString(TEXT("Voice volume is off. Speech text stays on."));
    if (bSuspended) return FText::FromString(TEXT("Speech display and playback are suspended."));
    bool bOnline = false, bDevice = false, bFallback = false;
    for (const auto& Line : Lines)
    {
        if (Line->Level <= 0 || !Line->Output) continue;
        if (Line->Output->bOnline) bOnline = true;
        else
        {
            bDevice = true;
            bFallback |= Choice->OnlineFor(Line->bSelf);
        }
    }
    if (bOnline && bDevice) return FText::FromString(TEXT("Playing ElevenLabs and device voices."));
    if (bOnline) return FText::FromString(TEXT("Playing ElevenLabs voices."));
    if (bDevice) return FText::FromString(bFallback ? TEXT("Playing a device voice as a fallback.") : TEXT("Playing device voices."));
    if (bUnavailable) return FText::FromString(TEXT("Voice playback unavailable. You can still read speech."));
    if (Choice->Online()) return FText::FromString(TEXT("ElevenLabs enabled. Device voices fill in when needed."));
    if (Choice->bListen) return FText::FromString(TEXT("ElevenLabs unavailable. Using device voices."));
    return FText::FromString(TEXT("Using device voices."));
}

void FVoices::Tick(APlayerController& Owner, const ACameraActor& Camera, UOpenLegendSession& Session, bool bActive)
{
    if (bNeedsProfile) LoadPermissions(Session);
    const double Now = FPlatformTime::Seconds();
    const double Delta = Previous ? Now - Previous : 0;
    Previous = bActive && !bSuspended && !bPaused && !OpenLegendCaptionTimersPaused() ? Now : 0;
    if (Missed != Reported && Now >= ReportAt)
    {
        Reported = Missed;
        ReportAt = Now + 1.;
    }
    if (Lines.IsEmpty() || !bActive || bSuspended) return;
    if (HasPlayback())
    {
        const auto* Device = Owner.GetWorld()->GetAudioDeviceRaw();
        const bool bOutputLost = !Device || Device->GetSampleRate() <= 0 || Device->IsAudioDeviceMuted();
        if (bOutputLost || OpenLegendVoiceVolume() <= 0)
        {
            bUnavailable = bOutputLost;
            Stop();
        }
        else Schedule(Owner, Camera, Session, Now);
    }
    const float Scale = FMath::Clamp(OpenLegendCaptionReadingScale(), .5f, 3.f);
    const int32 Removed = Lines.RemoveAll([&](const auto& Line)
    {
        if (Line->Read(Previous ? Delta : 0, Scale)) return true;
        if (Line->Hidden < 60. || Line->bStarted) return false;
        if (!Line->ReadThrough()) RecordMiss(Line->bSelf);
        return true;
    });
    if (Removed) Promote();
}

void FVoices::CheckMedia(double Now)
{
    // A queued revocation must win over hiding, pausing, stopping or replacing
    // the source. Otherwise cancelling the request can lose its last frame.
    const int32 Removed = Lines.RemoveAll([&](const auto& Item)
    {
        auto& L = *Item;
        if (!L.Output || !L.Output->bOnline) return false;
        const EOutput State = L.Output->Receive(Now);
        if (State == EOutput::Revoked)
        {
            L.Silence();
            return true;
        }
        if (State == EOutput::Lost || L.bDeviceOnly || !Choice->CanRequestOnline(L.bSelf)) UseDevice(L, Now);
        return false;
    });
    if (Removed) Promote();
}

void FVoices::Schedule(APlayerController& Owner, const ACameraActor& Camera, UOpenLegendSession& Session, double Now)
{
    CheckMedia(Now);
    // Real-time freshness is independent of caption and world clocks. The
    // scheduler operates on at most 8 + 24 entries, never the event history.
    float Gain = 0;
    int32 Sources = 0;
    for (auto& Item : Lines)
    {
        auto& L = *Item;
        // A deadline, panel or pause can arrive after the mixer starts but
        // before the first visible wave. Keep that turn instead of replaying it.
        if (!L.bStarted && L.Output && L.Output->PlayedSamples() > 0) L.bStarted = true;
        if (!L.bStarted && L.Deadline && Now >= L.Deadline && L.HasTurn()) L.Silence();
        if (!L.bAdmitted) continue;
        if (!L.bStarted && (!L.bVisible || bPaused))
        {
            L.bDeviceOnly = true;
            L.Output.Reset();
            L.bAdmitted = false;
            continue;
        }
        Gain += L.Gain;
        ++Sources;
    }
    // Limit a single shout only when it would clip. Normalize overlapping
    // sources before the volume control so Quiet, Normal and Loud stay distinct.
    const float Requested = OpenLegendVoiceVolume();
    const float Volume = Requested / FMath::Max(1.f, Sources > 1 ? Gain : Gain * Requested);
    bool bSound = false;
    for (auto& Item : Lines)
    {
        auto& L = *Item;
        if (!L.bAdmitted || Now < L.BreakUntil) continue;
        const bool bOnline = Choice->CanRequestOnline(L.bSelf) && !L.bDeviceOnly;
        if (!L.Output) L.Output = StartOutput(Session, L, Now, bOnline);
        if (!L.Output) { L.Silence(); bUnavailable = true; continue; }
        const EOutput State = L.Output->Pump(Owner, Camera, L, Now, Volume);
        if (State == EOutput::Pending) continue;
        if (State == EOutput::Playing)
        {
            bSound = L.bStarted = true;
            bUnavailable = false;
            continue;
        }
        if (State == EOutput::Lost)
        {
            if (L.Output->bOnline) UseDevice(L, Now);
            else { L.Silence(); bUnavailable = true; }
            continue;
        }
        L.Output.Reset();
        L.Level = 0;
        Advance(L, Now);
    }
    // A single reverse pass propagates priority through backward-only speaker
    // and question edges, including an open predecessor with no settled words.
    int32 Waiting = 0;
    int32 Active = 0;
    for (auto& L : Lines)
    {
        L->bPriority = L->bDirect && L->HasTurn();
        Active += L->bAdmitted;
        Waiting += L->Waiting();
    }
    for (int32 I = Lines.Num() - 1; I >= 0; --I)
    {
        if (!Lines[I]->bPriority) continue;
        for (int32 J = 0; J < I; ++J)
            if (Precedes(*Lines[J], *Lines[I])) Lines[J]->bPriority = true;
    }
    while (Waiting > 24)
    {
        auto Victim = Lines.FindByPredicate([](const auto& L) { return L->Waiting() && !L->bPriority; });
        if (!Victim) Victim = Lines.FindByPredicate([](const auto& L) { return L->Waiting(); });
        (*Victim)->Silence();
        --Waiting;
    }
    // A foreground speaker blocks other starts, but the next waiting reply
    // still earns time during a long question, even when addressed to the room.
    bool bForegroundActive = false, bForegroundWaiting = false;
    for (const auto& L : Lines)
    {
        bForegroundActive |= L->bPriority && L->bAdmitted;
        bForegroundWaiting |= L->bPriority && L->Waiting();
    }

    // Earliest readiness within a priority, stable by original event order.
    TArray<int32, TInlineAllocator<24>> Order;
    for (int32 I = 0; I < Lines.Num(); ++I)
    {
        const auto& L = *Lines[I];
        if (!L.Waiting() || bForegroundWaiting != L.bPriority) continue;
        int32 At = Order.Num();
        while (At && Lines[Order[At - 1]]->Ready > L.Ready) --At;
        Order.Insert(I, At);
    }
    if (bSound && !Order.IsEmpty()) Lines[Order[0]]->Deadline = Now + 10.;
    if (bPaused || bForegroundActive) return;
    int32 Hidden = INDEX_NONE;
    for (int32 I : Order)
    {
        if (Active >= 3 || (bForegroundWaiting && Active)) break;
        auto& L = *Lines[I];
        if (!L.bVisible && (!bForegroundWaiting || Hidden != INDEX_NONE)) continue;
        bool bBlocked = false;
        for (int32 J = 0; J < I; ++J)
            if (Precedes(*Lines[J], L)) { bBlocked = true; break; }
        if (bBlocked) continue;
        if (!L.bVisible)
        {
            // Even an assigned slot can fail to fit on a crowded screen.
            // Give a newly assigned entry a layout pass before yielding space.
            if (L.Slot == INDEX_NONE || L.Hidden > 0) Hidden = I;
            continue;
        }
        L.bAdmitted = true;
        ++Active;
    }
    if (!Active && Hidden != INDEX_NONE) MakeSpace(Hidden);
}
}
