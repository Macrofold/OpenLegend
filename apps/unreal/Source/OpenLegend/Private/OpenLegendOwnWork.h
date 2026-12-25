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

    FOwnWork(const FObject& View, FString InEvent)
        : Event(MoveTemp(InEvent)), Earlier(Action(View)), LastFinished(Newest(View, *Event)),
          LastBlocked(Newest(View, StoppedEvent)), SeenAt(FPlatformTime::Seconds()) {}

    // The request was accepted.
    void Begin() { SeenAt = FPlatformTime::Seconds(); }

    EState Read(const FObject& View)
    {
        // A gap in the connection says nothing about the work.
        if (!View) return EState::Working;
        if (!Bool(Object(View, TEXT("player")), TEXT("alive"))
            || !Bool(Object(View, TEXT("access")), TEXT("controlling"))) return EState::Ended;
        const FString Now = Action(View);
        if (!Now.IsEmpty() && !SameWireText(Now, Earlier))
        {
            if (Own.IsEmpty()) Own = Now;
            if (!SameWireText(Now, Own)) return EState::Ended;
            SeenAt = FPlatformTime::Seconds();
            return EState::Working;
        }
        if (!SameWireText(Newest(View, *Event), LastFinished)) return EState::Finished;
        if ((!Own.IsEmpty() || Earlier.IsEmpty()) && !SameWireText(Newest(View, StoppedEvent), LastBlocked)) return EState::Blocked;
        // The event can trail the end of the work by a moment, and a slow answer can hold up
        // its start for longer.
        const double Patience = Own.IsEmpty() ? 10 : 2;
        return FPlatformTime::Seconds() - SeenAt > Patience ? EState::Ended : EState::Working;
    }

private:
    static constexpr const TCHAR* StoppedEvent = TEXT("action-stopped");

    static FString Action(const FObject& View)
    {
        return String(Object(Object(View, TEXT("player")), TEXT("action")), TEXT("id"));
    }

    static FString Newest(const FObject& View, const TCHAR* Type)
    {
        const FString Self = String(Object(View, TEXT("player")), TEXT("id"));
        FString Id;
        double Latest = -1;
        for (const auto& Entry : Array(View, TEXT("events")))
        {
            const auto Row = Record(Entry);
            const double At = NumberOr(Row, TEXT("time"), -1);
            if (At <= Latest || !SameWireText(String(Row, TEXT("type")), Type)
                || !SameWireText(String(Row, TEXT("actorId")), Self)) continue;
            Latest = At;
            Id = String(Row, TEXT("id"));
        }
        return Id;
    }

    FString Event, Earlier, Own, LastFinished, LastBlocked;
    double SeenAt;
};
}
