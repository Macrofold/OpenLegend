#pragma once

#include "HAL/PlatformTime.h"
#include "OpenLegendJson.h"

namespace OpenLegend
{
// Follows one piece of work that the player asked for, so that a screen can ask for the
// next one. Make it before the request goes out, because short work can be over by the time
// the answer arrives.
//
// The player's own event says that the work is finished, or that something got in its way.
// Stopping, walking off and dying send no such event, so any of them ends a row of jobs and
// keeps what is already done. So does any other work, even of the same kind.
class FOwnWork
{
public:
    enum class EState { Working, Finished, Blocked, Ended };

    // One of the player's own events.
    struct FSeen
    {
        FString Id, Text;
        double Time = -1;

        // The view keeps only the latest events, so the one remembered here can be gone.
        bool IsAfter(const FSeen& Last) const { return !Id.IsEmpty() && Time >= Last.Time && !SameWireText(Id, Last.Id); }
    };

    // The last time that something got in the way of the player's work, and what it was.
    static FSeen LatestStop(const FObject& View) { return Newest(View, StoppedEvent); }

    FOwnWork(const FObject& View, FString InEvent)
        : Event(MoveTemp(InEvent)), Earlier(Action(View)), SeenAt(FPlatformTime::Seconds())
    {
        Remember(View);
    }

    // The request was accepted.
    void Begin() { SeenAt = FPlatformTime::Seconds(); }

    // Nothing else has begun, so the next one can be asked for.
    static bool IsFree(const FObject& View) { return Action(View).IsEmpty(); }

    EState Read(const FObject& View)
    {
        // A gap in the connection says nothing about the work.
        if (!View) return EState::Working;
        if (!Bool(Object(View, TEXT("player")), TEXT("alive"))
            || !Bool(Object(View, TEXT("access")), TEXT("controlling"))) return EState::Ended;
        const FString Now = Action(View);
        const bool bOther = !Now.IsEmpty() && !SameWireText(Now, Earlier);
        if (bOther && Own.IsEmpty())
        {
            Own = Now;
            // Whatever ended before this one began was the earlier work.
            Remember(View);
        }
        if (bOther && SameWireText(Now, Own))
        {
            SeenAt = FPlatformTime::Seconds();
            return EState::Working;
        }
        // It can be finished even if something else has begun since.
        if (Newest(View, *Event).IsAfter(LastFinished)) return EState::Finished;
        if (bOther) return EState::Ended;
        if ((!Own.IsEmpty() || Earlier.IsEmpty()) && Newest(View, StoppedEvent).IsAfter(LastBlocked)) return EState::Blocked;
        // The event can trail the end of the work by a moment, and a slow answer can hold up
        // its start for longer.
        const double Patience = Own.IsEmpty() ? 10 : 2;
        return FPlatformTime::Seconds() - SeenAt > Patience ? EState::Ended : EState::Working;
    }

private:
    static constexpr const TCHAR* StoppedEvent = TEXT("action-stopped");

    void Remember(const FObject& View)
    {
        LastFinished = Newest(View, *Event);
        LastBlocked = Newest(View, StoppedEvent);
    }

    static FString Action(const FObject& View)
    {
        return String(Object(Object(View, TEXT("player")), TEXT("action")), TEXT("id"));
    }

    static FSeen Newest(const FObject& View, const TCHAR* Type)
    {
        const FString Self = String(Object(View, TEXT("player")), TEXT("id"));
        FSeen Latest;
        for (const auto& Entry : Array(View, TEXT("events")))
        {
            const auto Row = Record(Entry);
            const double At = NumberOr(Row, TEXT("time"), -1);
            if (At <= Latest.Time || !SameWireText(String(Row, TEXT("type")), Type)
                || !SameWireText(String(Row, TEXT("actorId")), Self)) continue;
            Latest = {String(Row, TEXT("id")), String(Row, TEXT("text")), At};
        }
        return Latest;
    }

    FString Event, Earlier, Own;
    FSeen LastFinished, LastBlocked;
    double SeenAt;
};
}
