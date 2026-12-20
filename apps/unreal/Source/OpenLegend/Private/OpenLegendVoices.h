// Copyright Open Legend contributors
#pragma once

#include "OpenLegendJson.h"

class AOpenLegendScene;
class APlayerController;
class ACameraActor;
class UOpenLegendSession;
class SWidget;
struct FGeometry;
class FSlateRect;

namespace OpenLegendSpeech
{
struct FAddressedMix;
struct FOutput;
struct FPart
{
    FString Words, Language;
    int32 Segment, End;
    bool bGap, bEndsPassage;
    bool operator==(const FPart&) const = default;
};

// One shared occurrence for the live display and reader. The historical Events
// workspace never feeds this list. Neither the screen nor the mixer owns a copy.
struct FLine
{
    FString Id, Speaker, Contact, After;
    OpenLegend::FObject Speech;
    FVector Bearing = FVector::ZeroVector;
    FVector ReceivedAt = FVector::ZeroVector;
    bool bSelf = false, bDirect = false, bOpen = false;
    int32 Revision = 0;

    FString Text;
    FText Piece;
    static constexpr int32 CompactGraphemes = 160;
    static constexpr int32 MaxGraphemes = 480;
    int32 PieceLimit = MaxGraphemes;
    int32 Slot = INDEX_NONE;
    int32 Start = 0, End = 0, ReadTo = 0, Announced = 0;
    double Remaining = 0, Duration = 0, Hidden = 0;
    bool bVisible = false, bYieldPlacement = false;
    void UpdatePiece();
    bool TryCompactPiece();
    bool ReadThrough() const { return !bOpen && ReadTo == Text.Len() && Remaining <= 0; }
    bool Read(double Delta, float Scale);

    TArray<FPart> Parts;
    int32 Part = 0, Samples = 0;
    double Ready = 0, Deadline = 0, BreakUntil = 0;
    bool bSuppressed = false, bDeviceOnly = false, bPriority = false;
    bool bAdmitted = false, bStarted = false;
    float Level = 0, Gain = 1;
    TSharedPtr<FOutput> Output;
    void Silence();
    void ReadyAt(double Now) { Ready = Now; Deadline = Now + 10.; }
    bool Waiting() const { return !bSuppressed && !bAdmitted && Parts.IsValidIndex(Part); }
    bool HasTurn() const { return !bSuppressed && (bOpen || Parts.IsValidIndex(Part)); }
    bool SameSpeaker(const FLine& Other) const;
};

struct FPermissions
{
    FString Revision;
    FText Notice;
    bool bAvailable = false, bListen = false, bSend = false, bBusy = false, bKnown = false;
    bool Online() const { return bAvailable && bListen; }
    bool OnlineFor(bool bSelf) const { return Online() && (!bSelf || bSend); }
    // The server-issued stream and its current grants authorize NPC playback.
    // A pending or failed profile read alone cannot rule out that offer.
    bool CanRequestOnline(bool bSelf) const { return bKnown ? OnlineFor(bSelf) : !bSelf; }
};

class FVoices
{
public:
    static constexpr int32 Slots = 8;
    // Called for each accepted SSE view. Only Tick can dispatch a reading.
    void Observe(const OpenLegend::FObject& View, uint64 Reset, bool bActive);
    void Tick(APlayerController& Owner, const ACameraActor& Camera, UOpenLegendSession& Session, bool bActive);
    void Stop();
    void Suspend(bool bHide);
    bool Suspended() const { return bSuspended; }
    bool HasPlayback() const;
    FText ListeningState() const;
    void LoadPermissions(UOpenLegendSession& Session, bool bRefresh = false);
    void ChangePermission(UOpenLegendSession& Session, bool bSend, bool bValue);
    const FPermissions& Permissions() const { return *Choice; }
    bool HasMisses() const { return Reported || bIncomplete; }
    FText MissNotice() const;
    void Dismiss() { Missed = Reported = 0; bIncomplete = false; }
    const TArray<TSharedPtr<FLine>>& Entries() const { return Lines; }

private:
    void Admit(const TSharedPtr<FLine>& Line);
    bool CanPromote(int32 Index) const;
    void Promote();
    void MakeSpace(int32 Index);
    void CheckMedia(double Now);
    void Schedule(APlayerController& Owner, const ACameraActor& Camera, UOpenLegendSession& Session, double Now);
    TSharedPtr<FOutput> StartOutput(UOpenLegendSession& Session, FLine& Line, double Now, bool bOnline);
    void RecordMiss(bool bSelf);
    TSharedPtr<FAddressedMix> AddressedMix;
    TArray<TSharedPtr<FLine>> Lines;
    TWeakPtr<FJsonValue> Window;
    OpenLegend::TWireStringMap<int32> Seen;
    OpenLegend::TWireStringMap<bool> RecentSpeech;
    TSharedPtr<FPermissions> Choice = MakeShared<FPermissions>();
    FString Scope, Epoch, Timeline, PlayerId;
    double Life = 0, Previous = 0, ReportAt = 0;
    uint64 LastReset = 0;
    int32 Missed = 0, Reported = 0;
    bool bListening = false, bSuspended = false, bPaused = false, bUnavailable = false;
    bool bNeedsProfile = true, bIncomplete = false;
};

TSharedRef<SWidget> MakeSpeechHud(APlayerController& Owner, AOpenLegendScene& Scene, FVoices& Voices,
    TFunction<void(const FGeometry&, TArray<FSlateRect>&)> Occupied);
}
