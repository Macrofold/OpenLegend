#pragma once

#include "CoreMinimal.h"
#include "OpenLegendJson.h"
#include "Templates/Function.h"
#include "Templates/SharedPointer.h"

class SButton;
class SWidget;
struct FSlateColor;

enum class EOpenLegendAimInput : uint8 { Begin, PointerRelease, DeliberateRelease, Ordinary };

/** One permitted pick in wire coordinates (metres, vertical y). */
struct FOpenLegendAim
{
    FVector Position = FVector::ZeroVector;
    TOptional<FVector2D> Cursor; // Local viewport pixel, never sent to Rust.
    FString Contact, BodyReference, Surface, Shape, PoseReference;
    double DisplayedAt = 0;
    bool bLiving = false, bAnimal = false, bDeliberate = false, bEmptySpace = false;
};

/** Owns local attack input, presentation, and the exact transient release renewal.
 * The player submits commands and recovers their original receipts. Rust checks
 * current aim, installed rules, time, resources, and actual consequences.
 */
class FOpenLegendAttack final
{
public:
    using FSubmit = TFunction<bool(TSharedPtr<FJsonObject>, const FString&)>;
    FOpenLegendAttack(FSubmit Submit, TFunction<bool()> CanSubmit, TFunction<FString()> NewCommandId,
        TFunction<void()> OnReview);

    /** Returns whether the last world aim cursor still belongs to the current attack input scope. */
    bool AcceptView(const OpenLegend::FObject& Next);
    void Begin(const TOptional<FOpenLegendAim>& Aim);
    void Release(const TOptional<FOpenLegendAim>& Aim);
    void CancelPointer();
    void Prepare(const TOptional<FOpenLegendAim>& Aim);
    void ReleasePrepared(const TOptional<FOpenLegendAim>& Aim);
    void AttackNormally(const TOptional<FOpenLegendAim>& Aim);
    const FOpenLegendAim* PreparedAim() const { return Attempt ? &Attempt->OriginalAim : nullptr; }
    bool HasPreparedPointStrike() const;
    const FVector2D* PreparedPointCursor() const;
    void RememberPreparedPoint(const FOpenLegendAim& Aim);
    void ClearPreparedPoint();
    void Cancel();
    void Toggle();
    bool IsAttackMode() const { return bMode; }
    bool BlocksSteering() const { return Review.IsSet(); }
    bool CanToggle() const { return CanAct(); }
    bool CanBegin() const;
    bool CanPrepare() const;
    bool CanRelease() const;
    bool CanCancel() const;
    bool CanConfirm() const;
    bool ShowsReviewSubmission() const;
    bool ShowsControls() const;
    void ConfirmReview();

    bool UsesDeliberateAim(EOpenLegendAimInput Input) const;
    bool HasPointStrike() const;
    bool HasRangedSource() const;
    bool HasFittedAim() const;
    bool HasShotSpread() const;
    double FreeAimRange() const;
    struct FSpreadGuide
    {
        double RadiusDegrees;
        TOptional<FVector> Origin;
        TOptional<FVector> FrozenPoint;
    };
    TOptional<FSpreadGuide> SpreadGuide() const;

    OpenLegend::FObject PendingRelease() const { return Renewal; }
    /** Clear the exact release after its renewal owner reports local expiry or replaced input authority. */
    void AcceptRenewal(const OpenLegend::FObject& SentRelease, const OpenLegend::FObject& Result);
    /** Pass the flat original outcome, including a resolved receipt lookup.
     * Clear the previous completed command slot first. A null (uncertain) result
     * clears automatic release while retaining its original request identity.
     */
    void AcceptCommandResult(const OpenLegend::FObject& OriginalEnvelope,
        const OpenLegend::FObject& Result);
    void AbandonCommandResult(const OpenLegend::FObject& OriginalEnvelope);

    FText Status() const;
    FText ReviewText(const TCHAR* Field) const;
    TOptional<float> Timing();
    FSlateColor TimingColor();

private:
    struct FOwner
    {
        FString World, Save, Scope, Actor, Epoch, Token, HistoryEpoch;
        bool operator==(const FOwner& Other) const;
    };
    struct FAttempt
    {
        FString BeginId, ActionId, ReleaseId;
        FOpenLegendAim OriginalAim;
        OpenLegend::FObject Source, Profile;
        uint64 Sequence = 0;
        double DownAt = 0, Origin = 0;
        TOptional<FVector2D> LastPointCursor;
        TOptional<FOpenLegendAim> FrozenAim;
        TOptional<FSpreadGuide> FrozenSpread;
        OpenLegend::FObject FrozenInput;
        bool bBeginUnconfirmed = false;
        bool bCancelRequested = false;
        bool bSeenInView = false;
    };
    struct FReview
    {
        OpenLegend::FObject Display, Command;
        FText Summary;
        FString Action, ConfirmId;
        bool bTimed = false, bPublished = false;
        double SubmittedAt = 0.;
    };
    struct FPointerPress
    {
        // Empty while this client owns the attempt. A recovered action must
        // still match its server identity when the player lets go.
        FString Action;
        double DownAt;
    };

    bool CanAct(bool bWhilePaused = false) const;
    bool CurrentAim(const FOpenLegendAim& Aim) const;
    bool ReviewTargetIsCurrent(const OpenLegend::FObject& Command) const;
    TOptional<FOpenLegendAim> OrdinaryAim(const TOptional<FOpenLegendAim>& Aim, bool bUseOriginal) const;
    void ReleaseInternal(const TOptional<FOpenLegendAim>& Aim, bool bOrdinary);
    void SubmitRelease();
    void SubmitRecovered(const TOptional<FOpenLegendAim>& Aim, const FString& ActionId, bool bOrdinary);
    bool CancelAction(const FString& ActionId, const FString& ReviewId = {});
    bool OfferReview(const OpenLegend::FObject& Display, const OpenLegend::FObject& Command,
        const FString& Action, bool bTimed, bool bPublished);
    void AcceptPendingRelease(const OpenLegend::FObject& Result);
    void SetMessage(FString Message);
    TSharedPtr<FJsonObject> Execution(const TCHAR* Operation, uint64 Sequence) const;
    OpenLegend::FObject Player() const;
    OpenLegend::FObject OwnAction() const;
    OpenLegend::FObject AimSource() const;
    OpenLegend::FObject OfferedRelease() const;
    void ResetAttempt();

    FSubmit Submit;
    TFunction<bool()> CanSubmit;
    TFunction<FString()> NewCommandId;
    TFunction<void()> OnReview;
    OpenLegend::FObject View, Renewal;
    FOwner Owner;
    TOptional<FAttempt> Attempt;
    TOptional<FReview> Review;
    TOptional<FPointerPress> PointerPress;
    FString ReviewedInStream, Message;
    uint64 Sequence = 0, Notice = 0;
    double ClockReceivedAt = 0;
    bool bMode = false;
};

/** Consumes the player’s on-demand permitted scene pick for the explicit attack buttons. */
TSharedRef<SWidget> MakeOpenLegendAttackPanel(TSharedRef<FOpenLegendAttack> Attack,
    TFunction<TOptional<FOpenLegendAim>(EOpenLegendAimInput)> SampleAim);
TSharedRef<SWidget> MakeOpenLegendAttackReview(TSharedRef<FOpenLegendAttack> Attack,
    TSharedPtr<SButton>& ReviewCancel);
