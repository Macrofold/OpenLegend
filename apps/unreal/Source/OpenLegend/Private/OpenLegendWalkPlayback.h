#pragma once

#include "OpenLegendJson.h"

class AOpenLegendScene;

// A destination can outlive its issuing epoch across pause. Always compare
// both parts, including on a resumed controller's route.
struct FOpenLegendWalkRef
{
    FString Epoch;
    int64 Intent = 0;

    bool Matches(const OpenLegend::FObject& Ref) const;
    TSharedRef<FJsonObject> Encode() const;
};

// Coordinates and named supports in Rust's Y-up metres.
struct FOpenLegendWalkPoint
{
    FVector Position;
    FString Surface;
    // Endpoints carry the pace of the incoming leg. Zero is a coincident
    // support join, or an untimed correction point outside a server route.
    double Pace = 0.;

    bool Matches(const FOpenLegendWalkPoint& Other) const;
};

// A prefix overtaken in a single stream read. Keep the permitted route
// and its anchor, never intermediate world snapshots or input authority.
struct FOpenLegendWalkCut
{
    OpenLegend::FObject Route;
    FOpenLegendWalkPoint Foot;
    double Ratio = 0.;
};

// Presentation of the controlling player's pointer command. Rust publishes a bounded
// prefix of the current ground route. The frame cursor pays for each public, swept leg
// once, including turns between publications. It never grants movement or interaction.
class FOpenLegendWalkPlayback
{
public:
    using FPoint = FOpenLegendWalkPoint;
    // How much travel Rust can disclose in a single route prefix.
    static constexpr double ContinuitySeconds = .6;
    static constexpr int32 MaxCarryCorners = 8;

    FOpenLegendWalkPlayback(FPoint Start, double Heading, double Pace, double Slope, double Now, double HoldWindow);

    FOpenLegendWalkRef Walk;
    FPoint Drawn;
    double Yaw, Speed, MaxSlope;
    bool Owns(const OpenLegend::FObject& Route) const;
    bool HasGrant() const { return !ActionId.IsEmpty(); }
    void HoldUntil(double Until);
    using FTrail = TArray<FPoint, TInlineAllocator<MaxCarryCorners + 1>>;
    static void RecordTravel(FTrail& Recent, const FPoint& Foot);
    void KeepTrail(TConstArrayView<FPoint> Recent);
    bool Observe(OpenLegend::FObject Route, const FPoint& Confirmed, double Now, double Ratio, bool bClockChanged = false);
    // Transfer the short displayed route, in walking order, for a swept visual
    // correction in either direction after keys take control.
    // Install any newer same-click prefix that arrived between rendered frames first.
    TArray<FPoint> ReleaseHandoffRoute(const AOpenLegendScene& Scene, const FPoint& Confirmed,
        double Ratio, double Width, double Height);
    void Reanchor(const FPoint& Confirmed, double Heading, double Now);
    bool Draw(const AOpenLegendScene& Scene, double Now, double Ratio, double Width, double Height,
        const FVector& ConfirmedPosition, const FString& ConfirmedSupport, double ConfirmedYaw);

private:
    // The wire prefix holds up to eight knots. When a publication overtakes a frame,
    // we may also retain corners between the displayed foot and the new confirmed foot.
    using FPath = TArray<FPoint, TInlineAllocator<18>>;
    FPath Path;
    FTrail Trail;
    int32 Next = 0, RetraceThrough = 0;
    double TickedAt, RouteReceivedAt, InputExpiry;
    FString ActionId;
    TOptional<double> WaitingUntil;
    TOptional<uint64> Geometry;
    OpenLegend::FObject Latest;
    TOptional<FPoint> Anchor;
    bool bRefresh = false;
    bool bInstalled = false, bConstrained = false, bFenceJoin = false;

    // Returns how far time earned before receipt can still carry the foot along
    // the new prefix. A wait or a discontinuous grant permits no carry.
    double InstallRoute(const AOpenLegendScene& Scene, const FPoint& Confirmed, double ConfirmedYaw,
        double Ratio, double Width, double Height);
    bool ReadPoints(OpenLegend::FObject Route, FPath& Points) const;
    bool JoinForward(const FPoint& Confirmed, FPath& Incoming, FPath& Lead) const;
    bool KeepPendingContinuity(double Ratio);
    bool RetraceTo(const FPoint& Foot, FPath& Out) const;
    void Advance(const AOpenLegendScene& Scene, double& Budget, double Width, double Height);
};
