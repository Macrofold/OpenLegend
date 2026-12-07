#include "OpenLegendCheckpoints.h"
#include "OpenLegendGlass.h"
#include "OpenLegendJson.h"
#include "OpenLegendMenuStyle.h"
#include "Net/OpenLegendSession.h"
#include "Framework/Application/SlateApplication.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Math/Color.h"
#include "Misc/DateTime.h"
#include "Misc/Guid.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSpinBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "OpenLegendDisclosure.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;
constexpr TCHAR ReceiptRoute[] = TEXT("/api/saves/receipt");
constexpr TCHAR ScenarioStart[] = TEXT("scenario-start");
enum class ESaveOp { Idle, List, Create, Load, Restart, Delete, Check, Settings, Acknowledge };
enum class ESaveButton { Normal, Quiet, Primary, Confirm };

struct FCheckpointAccess
{
    FString Scope, Owner, Timeline;
    bool bLoad = false, bRestart = false;
    bool operator==(const FCheckpointAccess& Other) const
    {
        return SameWireText(Scope, Other.Scope) && SameWireText(Owner, Other.Owner)
            && SameWireText(Timeline, Other.Timeline) && bLoad == Other.bLoad && bRestart == Other.bRestart;
    }
};

TSharedRef<STextBlock> SaveText(const FString& Value, bool bMuted = false)
{
    const auto& Style = FMenuStyle::Get();
    return SNew(STextBlock).Font(Style.Body(bMuted ? 9.75f : 10.5f)).ColorAndOpacity(bMuted ? Style.Muted : Style.Ink)
        .Text(FText::FromString(Value)).AutoWrapText(true).LineHeightPercentage(1.12f);
}

TSharedRef<SWidget> SaveDivider()
{
    return SNew(SBox).HeightOverride(1).Visibility(EVisibility::HitTestInvisible)[SNew(SImage).Image(&FMenuStyle::Get().Divider)];
}

TSharedRef<STextBlock> SectionName(const TCHAR* Text)
{
    const auto& Style = FMenuStyle::Get();
    return SNew(STextBlock).Font(Style.Eyebrow(9)).ColorAndOpacity(Style.Muted).Text(FText::FromString(Text));
}

class SCheckpoints final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SCheckpoints) {} SLATE_END_ARGS()
    void Construct(const FArguments&, UOpenLegendSession& Owner)
    {
        Session = &Owner;
        const auto& Style = FMenuStyle::Get();
        const auto CheckpointName = FText::FromString(TEXT("Checkpoint name"));
        const auto Catalog = TAttribute<EVisibility>::CreateLambda([this]
            { return bRestartOnly ? EVisibility::Collapsed : EVisibility::Visible; });
        ChildSlot[SNew(SVerticalBox).Visibility_Lambda([this] { return bOpen ? EVisibility::Visible : EVisibility::Collapsed; })
            + SVerticalBox::Slot().AutoHeight().Padding(6, 12, 6, 8)[
                SNew(SVerticalBox).Visibility_Lambda([this] { return bRestartOnly && !bRestartFinished
                    ? EVisibility::Visible : EVisibility::Collapsed; })
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[SNew(STextBlock).Font(Style.Title(15))
                    .ColorAndOpacity(Style.Ink).Text(FText::FromString(TEXT("Start this scenario over?")))]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 14)[SaveText(TEXT(
                    "The game saves your current progress in Before last load. You can find it again in Checkpoints."))]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[Button(TEXT("Confirm restart"),
                    [this] { Mutate(ESaveOp::Restart); }, [this] { return CanWrite() && Key.bRestart; }, {}, ESaveButton::Confirm)]]
            + SVerticalBox::Slot().AutoHeight().Padding(6, 12, 6, 12)[SNew(SVerticalBox).Visibility(Catalog)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[SectionName(TEXT("SAVE THE CURRENT WORLD"))]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[SaveText(TEXT(
                    "Keep named points in this world’s history. Loading a checkpoint replaces the current world and starts it paused."))]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[SaveText(TEXT("Whole world · Save permission required"), true)]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 18)[SaveText(TEXT(
                    "“Saved” in the game’s status display reports the last ordinary save. A checkpoint is a separate recovery point."), true)]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[SaveText(TEXT("Checkpoint name"), true)]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[SNew(SBox).MinDesiredHeight(36)
                    [SAssignNew(Label, SEditableTextBox).Style(&Style.Field).Font(Style.Body(10.5f))
                        .AccessibleText(CheckpointName).HintText(FText::FromString(TEXT("Manual save")))
                        .IsReadOnly_Lambda([this] { return Busy == ESaveOp::Create || Pending.IsValid(); })]]
                + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[Button(TEXT("Create checkpoint"),
                    [this] { Mutate(ESaveOp::Create); }, [this] { return CanWrite(); }, {}, ESaveButton::Primary)]]
            + SVerticalBox::Slot().AutoHeight().Padding(6, 4)[SNew(STextBlock).Font(Style.Body(10.5f))
                .ColorAndOpacity(Style.Muted).AutoWrapText(true).Text_Lambda([this] {
                    return FText::FromString(Status.IsEmpty() && Busy == ESaveOp::List ? TEXT("Reading checkpoints…") : Status);
                }).Visibility_Lambda([this] {
                    return Status.IsEmpty() && Busy != ESaveOp::List ? EVisibility::Collapsed : EVisibility::HitTestInvisible;
                })]
            + SVerticalBox::Slot().AutoHeight().Padding(6, 8)[SNew(SBox).Visibility(Catalog)[SaveDivider()]]
            + SVerticalBox::Slot().AutoHeight().Padding(6, 0, 6, 5)[SAssignNew(Rows, SVerticalBox).Visibility(Catalog)]];
        Owner.OnViewChanged.AddSP(this, &SCheckpoints::OnView);
    }

    ~SCheckpoints() override
    {
        StopRecovery();
        if (Session.IsValid()) Session->OnViewChanged.RemoveAll(this);
    }

    bool SetOpen(bool Want, bool RestartOnly)
    {
        if (Want == bOpen && !Want) return true;
        if (Want)
        {
            const auto Current = Access();
            if (Current.Owner.IsEmpty() || (RestartOnly && !Current.bRestart)) return false;
            if (bOpen) return true;
            bOpen = true;
            bRestartOnly = RestartOnly;
            if (Current == Key) Resume();
            else Adopt(Current);
            return true;
        }
        if (Busy == ESaveOp::Delete || Busy == ESaveOp::Settings || Busy == ESaveOp::Acknowledge)
        {
            Status = TEXT("Wait for this change to finish before leaving checkpoints.");
            return false;
        }
        if (bPolicyDirty)
        {
            Status = TEXT("Save or discard your automatic checkpoint settings before leaving.");
            return false;
        }
        bOpen = false;
        StopRecovery();
        ++Sequence;
        Busy = ESaveOp::Idle;
        bRestartFinished = false;
        if (Confirm) CancelConfirm(false);
        return true;
    }

private:
    FCheckpointAccess Access() const
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        if (!Bool(Object(View, TEXT("access")), TEXT("canManageSaves"))) return {};
        const auto C = Object(View, TEXT("checkpoint"));
        return {String(C, TEXT("scope")), String(C, TEXT("recoveryScope")), String(C, TEXT("timeline")),
            Bool(C, TEXT("canLoad")), Bool(C, TEXT("canRestart"))};
    }

    bool Idle() const { return bOpen && !Key.Owner.IsEmpty() && Busy == ESaveOp::Idle; }
    bool CanWrite() const { return Idle() && !Pending && Key == Access(); }

    TSharedRef<SWidget> Button(const FString& Name, TFunction<void()> Run, TFunction<bool()> Allowed, const FString& Hint = {},
        ESaveButton Role = ESaveButton::Normal, TSharedPtr<SButton>* Focus = nullptr)
    {
        const auto& Style = FMenuStyle::Get();
        static const FLinearColor Coral = FLinearColor::FromSRGBColor(FColor(240, 138, 118));
        static const FButtonStyle Danger = FButtonStyle(Style.Button)
            .SetNormal(FSlateRoundedBoxBrush(Coral.CopyWithNewOpacity(.14f), 6.f, Coral, 1.f))
            .SetHovered(FSlateRoundedBoxBrush(Coral.CopyWithNewOpacity(.22f), 6.f, Coral, 1.f))
            .SetPressed(FSlateRoundedBoxBrush(Coral, 6.f)).SetNormalForeground(Coral)
            .SetHoveredForeground(Coral).SetPressedForeground(FLinearColor::FromSRGBColor(FColor(23, 10, 7)));
        const FButtonStyle* Face = Role == ESaveButton::Quiet ? &Style.Quiet : Role == ESaveButton::Confirm ? &Danger
            : Role == ESaveButton::Primary ? &Style.Primary : &Style.Button;
        const auto Result = SNew(SButton).ButtonStyle(Face).TextStyle(&Style.ControlLabel).Text(FText::FromString(Name))
            .IsEnabled_Lambda([Allowed] { return Allowed(); }).OnClicked_Lambda([Allowed, Run] {
                if (Allowed()) Run();
                return FReply::Handled();
            });
        if (!Hint.IsEmpty()) Result->SetToolTip(MakeJadeToolTip(FText::FromString(Hint)));
        if (Focus) *Focus = Result;
        return SNew(SBox).MinDesiredHeight(32)[Result];
    }

    void Clear()
    {
        StopRecovery();
        RecoveryDelay = 1.5f;
        bRecoveryUnavailable = false;
        ++Sequence;
        Key = {};
        Busy = ESaveOp::Idle;
        Pending.Reset();
        Saves.Reset(); Next.Reset(); Autosaves.Reset(); Confirm.Reset(); ConfirmOp = ESaveOp::Idle;
        ReturnSave.Reset(); ConfirmCancel.Reset(); RestoredChoice.Reset();
        bPolicyDirty = bPolicyOpen = false;
        bRestartFinished = false;
        Status.Reset();
        Rows->ClearChildren();
        Label->SetText(FText::GetEmpty());
    }

    void Adopt(FCheckpointAccess Current)
    {
        Clear();
        Key = MoveTemp(Current);
        if (Key.Owner.IsEmpty()) { Status = TEXT("Checkpoint access is unavailable."); return; }
        Resume();
    }

    void Resume()
    {
        FString Route;
        Pending.Reset();
        if (Session->LoadPendingReceipt(Route, Pending, Handle, EOpenLegendReceiptGroup::Checkpoint))
        {
            Status = TEXT("Confirming your earlier checkpoint request.");
            if (bRestartOnly) { CheckReceipt(); return; }
        }
        ReadList();
    }

    void OnView()
    {
        const auto Current = Access();
        if (Current == Key || (!bOpen && Key.Owner.IsEmpty())) return;
        if (bOpen) Adopt(Current);
        else Clear();
    }

    void Send(ESaveOp Op, const TCHAR* Route, TSharedPtr<FJsonObject> Body, TFunction<void(int32, FObject)> Done)
    {
        Busy = Op;
        const uint64 Id = ++Sequence;
        const auto Weak = TWeakPtr<SCheckpoints>(SharedThis(this));
        auto OnResult = [Weak, Id, Done](int32 Code, FObject Result)
            {
                const auto Self = Weak.Pin();
                if (!Self || Self->Sequence != Id || !Self->bOpen) return;
                if (!(Self->Key == Self->Access())) { Self->OnView(); return; }
                Self->Busy = ESaveOp::Idle;
                Done(Code, MoveTemp(Result));
                Self->ScheduleRecovery();
            };
        const bool bLoad = Op == ESaveOp::Restart || Op == ESaveOp::Load;
        const bool bStarted = Session.IsValid() && (bLoad
            ? Session->LoadWorld(Body, Op == ESaveOp::Restart, MoveTemp(OnResult))
            : Session->Send(Route, Body, MoveTemp(OnResult)));
        if (!bStarted)
        {
            Busy = ESaveOp::Idle;
            Done(0, nullptr);
            ScheduleRecovery();
        }
    }

    void ReadList(bool More = false)
    {
        if (!Idle() || bRestartOnly) return;
        auto Body = MakeShared<FJsonObject>();
        if (More && Next) Body->SetObjectField(TEXT("before"), MakeShared<FJsonObject>(*Next));
        Send(ESaveOp::List, TEXT("/api/saves/list"), Body, [this, More](int32 Code, FObject Result)
        {
            if (Code != 200 || !Bool(Result, TEXT("ok"))) { Message(Result, TEXT("Could not read checkpoints.")); return; }
            if (!More) Saves.Reset();
            for (const auto& Value : Array(Result, TEXT("saves")))
                if (const auto Save = Record(Value)) Saves.Add(Save);
            Next = Object(Result, TEXT("next"));
            Autosaves = Object(Result, TEXT("autosaves"));
            if (!bPolicyDirty) ResetPolicy();
            Render();
        });
    }

    void Message(const FObject& Result, const TCHAR* Otherwise)
    {
        Status = String(Result, TEXT("message"));
        if (Status.IsEmpty()) Status = Otherwise;
    }

    void Ask(ESaveOp Op, const FObject& Save)
    {
        if (!CanWrite()) return;
        ConfirmOp = Op; Confirm = Save;
        Render();
        FocusNext(ConfirmCancel);
    }

    void CancelConfirm(bool bRestoreFocus = true)
    {
        if (bRestoreFocus) ReturnSave = String(Confirm, TEXT("id"));
        Confirm.Reset();
        Render();
        if (bRestoreFocus) FocusNext(RestoredChoice);
        ReturnSave.Reset();
        ConfirmOp = ESaveOp::Idle;
    }

    void FocusNext(TSharedPtr<SButton> ButtonToFocus)
    {
        if (!ButtonToFocus) return;
        RegisterActiveTimer(0, FWidgetActiveTimerDelegate::CreateLambda([Weak = TWeakPtr<SButton>(ButtonToFocus)](double, float) {
            if (const auto Target = Weak.Pin()) FSlateApplication::Get().SetKeyboardFocus(Target, EFocusCause::SetDirectly);
            return EActiveTimerReturnType::Stop;
        }));
    }

    FReply OnPreviewKeyDown(const FGeometry&, const FKeyEvent& Event) override
    {
        if (!Confirm || Event.GetKey() != EKeys::Escape || !Idle()) return FReply::Unhandled();
        if (!Event.IsRepeat()) CancelConfirm();
        return FReply::Handled();
    }

    void Mutate(ESaveOp Op)
    {
        if (!CanWrite() || ((Op == ESaveOp::Load || Op == ESaveOp::Delete) && (!Confirm || ConfirmOp != Op))) return;
        if (Op == ESaveOp::Load && (!Key.bLoad || !Bool(Confirm, TEXT("compatible")))) return;
        if (Op == ESaveOp::Restart && (!bRestartOnly || !Key.bRestart || bRestartFinished)) return;
        auto Body = MakeShared<FJsonObject>();
        if (Op == ESaveOp::Delete)
        {
            Body->SetStringField(TEXT("id"), String(Confirm, TEXT("id")));
            Send(Op, TEXT("/api/saves/delete"), Body, [this](int32, FObject Result)
            {
                Message(Result, TEXT("Deletion could not be confirmed. Check the refreshed list."));
                Confirm.Reset();
                ReadList();
            });
            return;
        }

        const bool Create = Op == ESaveOp::Create;
        const bool Restart = Op == ESaveOp::Restart;
        FString Name = Restart ? TEXT("Restart scenario")
            : Create ? Label->GetText().ToString().TrimStartAndEnd() : String(Confirm, TEXT("label"));
        if (Name.IsEmpty() && Create) Name = TEXT("Manual save");
        if (Name.Len() > 80) { Status = TEXT("Use a checkpoint name of 80 characters or fewer."); return; }
        const auto Request = MakeShared<FJsonObject>();
        const FString Id = FGuid::NewGuid().ToString(EGuidFormats::DigitsWithHyphensLower);
        Request->SetStringField(TEXT("requestId"), Id);
        Request->SetStringField(TEXT("timeline"), Key.Timeline);
        Request->SetStringField(TEXT("operation"), Create ? TEXT("create") : TEXT("load"));
        Request->SetStringField(TEXT("label"), Name);
        if (Create) { Body->SetStringField(TEXT("id"), Id); Body->SetStringField(TEXT("label"), Name); }
        else
        {
            const FString Target = Restart ? ScenarioStart : String(Confirm, TEXT("id"));
            Request->SetStringField(TEXT("saveId"), Target);
            Body->SetStringField(TEXT("id"), Target);
            Body->SetStringField(TEXT("requestId"), Id);
        }
        if (!Session->RetainPendingReceipt(ReceiptRoute, *Request, Handle, EOpenLegendReceiptGroup::Checkpoint))
        { Status = TEXT("The checkpoint request could not be kept for recovery."); return; }
        Pending = Request;
        RecoveryDelay = 1.5f;
        if (!Create) Status = Restart ? TEXT("Restarting the scenario…") : TEXT("Loading the checkpoint…");
        Send(Op, Create ? TEXT("/api/saves/create") : TEXT("/api/saves/load"), Body,
            [this, Create](int32, FObject Result)
            {
                const FString Code = String(Result, TEXT("code"));
                const bool bApplied = Bool(Result, TEXT("ok"));
                if (bApplied || Code == TEXT("invalid-input") || Code == TEXT("loading")
                    || Code == TEXT("deferred") || (Create && Code == TEXT("busy")))
                {
                    Settle(Result);
                    if (Create && bApplied) Label->SetText(FText::GetEmpty());
                    ReadList();
                }
                else { Message(Result, TEXT("The checkpoint result is unconfirmed. Checking automatically.")); CheckReceipt(); }
            });
    }

    void Settle(const FObject& Result)
    {
        StopRecovery();
        bRestartFinished = Bool(Result, TEXT("ok")) && String(Pending, TEXT("saveId")) == ScenarioStart;
        Session->ClearPendingReceipt(Handle);
        Pending.Reset();
        Confirm.Reset();
        Message(Result, TEXT("Checkpoint request finished."));
        Render();
    }

    void CheckReceipt()
    {
        if (!Idle() || !Pending) return;
        if (Handle.IsExpired())
        {
            Session->ClearPendingReceipt(Handle);
            Pending.Reset();
            StopRecovery();
            Status = TEXT("The checkpoint result could not be confirmed. Your game may already reflect it.");
            ReadList();
            return;
        }
        Send(ESaveOp::Check, ReceiptRoute, Pending, [this](int32 Code, FObject Result)
        {
            if (Code == 200 && Bool(Result, TEXT("ok")) && SameWireText(String(Result, TEXT("scope")), Key.Scope)
                && String(Result, TEXT("status")) == TEXT("resolved") && Object(Result, TEXT("result")))
            {
                Settle(Object(Result, TEXT("result")));
                ReadList();
            }
            else
            {
                bRecoveryUnavailable = Code == 401 || Code == 403;
                Message(Result, TEXT("The checkpoint result is still unconfirmed. It will update when available."));
            }
        });
    }

    void StopRecovery()
    {
        if (const auto Timer = RecoveryTimer.Pin()) UnRegisterActiveTimer(Timer.ToSharedRef());
        RecoveryTimer.Reset();
    }

    // Observe only an unresolved request while this screen has current access.
    // The existing session bounds each read; this timer never repeats a mutation.
    void ScheduleRecovery()
    {
        if (!Idle() || !Pending || bRecoveryUnavailable || !(Key == Access()) || RecoveryTimer.IsValid()) return;
        RecoveryTimer = RegisterActiveTimer(RecoveryDelay, FWidgetActiveTimerDelegate::CreateLambda(
            [Weak = TWeakPtr<SCheckpoints>(SharedThis(this))](double, float)
            {
                if (const auto Self = Weak.Pin())
                {
                    Self->RecoveryTimer.Reset();
                    Self->RecoveryDelay = FMath::Min(Self->RecoveryDelay * 2.f, 30.f);
                    Self->CheckReceipt();
                }
                return EActiveTimerReturnType::Stop;
            }));
    }

    void ResetPolicy()
    {
        bPolicyDirty = false;
        const auto P = Object(Autosaves, TEXT("settings"));
        PolicyRevision = NumberOr(P, TEXT("revision"), -1);
        Minutes = NumberOr(P, TEXT("intervalMinutes"), 0);
        Retain = NumberOr(P, TEXT("retain"), 0);
        bAutomatic = Bool(P, TEXT("enabled"));
    }

    void PolicyChanged()
    {
        const auto P = Object(Autosaves, TEXT("settings"));
        bPolicyDirty = Minutes != NumberOr(P, TEXT("intervalMinutes"), 0)
            || Retain != NumberOr(P, TEXT("retain"), 0) || bAutomatic != Bool(P, TEXT("enabled"));
    }

    void SavePolicy()
    {
        if (!CanWrite() || PolicyRevision < 0) return;
        auto Body = MakeShared<FJsonObject>();
        Body->SetBoolField(TEXT("enabled"), bAutomatic);
        Body->SetNumberField(TEXT("intervalMinutes"), Minutes);
        Body->SetNumberField(TEXT("retain"), Retain);
        Body->SetNumberField(TEXT("revision"), PolicyRevision);
        Send(ESaveOp::Settings, TEXT("/api/saves/settings"), Body, [this](int32, FObject Result)
        {
            Message(Result, TEXT("Could not confirm automatic checkpoint settings."));
            if (Bool(Result, TEXT("ok"))) bPolicyDirty = bPolicyOpen = false;
            ReadList();
        });
    }

    void Render()
    {
        Rows->ClearChildren();
        ConfirmCancel.Reset(); RestoredChoice.Reset();
        const auto& Style = FMenuStyle::Get();
        Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 10)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SectionName(TEXT("SAVED CHECKPOINTS"))]
            + SHorizontalBox::Slot().AutoWidth()[Button(TEXT("Refresh list"), [this] { ReadList(); },
                [this] { return Idle(); }, {}, ESaveButton::Quiet)]];
        for (const auto& Save : Saves)
        {
            const auto Line = SNew(SVerticalBox);
            const FString Name = String(Save, TEXT("label"));
            const FString Kind = String(Save, TEXT("kind"));
            const TCHAR* Type = Kind == TEXT("auto") ? TEXT("Automatic checkpoint") : Kind == TEXT("recovery")
                ? TEXT("Recovery checkpoint") : Kind == TEXT("scenario") ? TEXT("Starting scenario") : TEXT("Named checkpoint");
            Line->AddSlot().AutoHeight().Padding(0, 0, 0, 3)[SNew(STextBlock).Font(Style.Eyebrow(10.5f))
                .ColorAndOpacity(Style.Ink).AutoWrapText(true).Text(FText::FromString(Name))];
            Line->AddSlot().AutoHeight()[SaveText(Type, true)];
            if (const auto Stamp = String(Save, TEXT("createdAt")); !Stamp.IsEmpty())
            {
                FDateTime Created;
                const auto When = FDateTime::ParseIso8601(*Stamp, Created) ? FText::AsDateTime(Created).ToString() : Stamp;
                Line->AddSlot().AutoHeight()[SaveText(TEXT("Saved ") + When, true)];
            }
            if (double Time; Number(Save, TEXT("simTime"), Time))
                Line->AddSlot().AutoHeight()[SaveText(TEXT("Elapsed game time: ") + FText::AsNumber(Time).ToString() + TEXT(" seconds"), true)];
            const bool bCompatible = Bool(Save, TEXT("compatible"));
            if (!bCompatible)
                Line->AddSlot().AutoHeight().Padding(0, 4)[SaveText(TEXT("This checkpoint was created by an incompatible development version."), true)];
            const bool bRestoreHere = SameWireText(ReturnSave, String(Save, TEXT("id")));
            const auto Controls = SNew(SHorizontalBox);
            if (Key.bLoad)
                Controls->AddSlot().AutoWidth().Padding(0, 0, 6, 0)[Button(TEXT("Load"), [this, Save] { Ask(ESaveOp::Load, Save); },
                    [this, bCompatible] { return CanWrite() && Key.bLoad && bCompatible; },
                    bCompatible ? TEXT("") : TEXT("This checkpoint is incompatible."),
                    ESaveButton::Normal, bRestoreHere && ConfirmOp == ESaveOp::Load ? &RestoredChoice : nullptr)];
            Controls->AddSlot().AutoWidth()[Button(TEXT("Delete"), [this, Save] { Ask(ESaveOp::Delete, Save); },
                [this] { return CanWrite(); }, {}, ESaveButton::Quiet, bRestoreHere && ConfirmOp == ESaveOp::Delete ? &RestoredChoice : nullptr)];
            Line->AddSlot().AutoHeight().Padding(0, 8, 0, 0)[Controls];
            if (Confirm && SameWireText(String(Confirm, TEXT("id")), String(Save, TEXT("id"))))
            {
                const bool Load = ConfirmOp == ESaveOp::Load;
                const auto Consequence = Load ? TEXT("This replaces the current world and opens it paused. The game writes a recovery checkpoint named Before last load first.")
                    : TEXT("This permanently removes the named checkpoint. Your current world remains open.");
                const auto Question = FString(Load ? TEXT("Load “") : TEXT("Delete “")) + Name + TEXT("”?");
                static const FSlateRoundedBoxBrush ReviewFace(FLinearColor::FromSRGBColor(FColor(71, 55, 23, 48)), 4.f,
                    FLinearColor::FromSRGBColor(FColor(219, 190, 124, 105)), 1.f);
                const auto Actions = SNew(SHorizontalBox);
                Actions->AddSlot().AutoWidth()[Button(Load ? TEXT("Confirm load") : TEXT("Confirm delete"),
                    [this] { Mutate(ConfirmOp); }, [this] { return CanWrite(); }, {}, ESaveButton::Confirm)];
                Actions->AddSlot().AutoWidth().Padding(6, 0)[Button(TEXT("Cancel"), [this] { CancelConfirm(); },
                    [this] { return Idle(); }, {}, ESaveButton::Quiet, &ConfirmCancel)];
                Line->AddSlot().AutoHeight().Padding(0, 8, 0, 0)[SNew(SBorder).BorderImage(&ReviewFace).Padding(12)
                    [SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(Style.Eyebrow(10.5f)).ColorAndOpacity(Style.Ink)
                            .Text(FText::FromString(Question)).AutoWrapText(true)]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 10)[SaveText(Consequence)]
                        + SVerticalBox::Slot().AutoHeight()[Actions]]];
            }
            Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[Line];
            Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[SaveDivider()];
        }
        if (Saves.IsEmpty()) Rows->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[SaveText(TEXT("No checkpoints are listed yet."), true)];
        if (Next) Rows->AddSlot().AutoHeight().HAlign(HAlign_Left)[Button(TEXT("More checkpoints"),
            [this] { ReadList(true); }, [this] { return Idle(); }, {}, ESaveButton::Quiet)];
        if (const auto Failure = Object(Autosaves, TEXT("failure")))
        {
            Rows->AddSlot().AutoHeight()[SaveText(String(Failure, TEXT("message")))];
            Rows->AddSlot().AutoHeight()[Button(TEXT("Acknowledge failure"), [this, Failure] {
                auto Body = MakeShared<FJsonObject>(); Body->SetStringField(TEXT("id"), String(Failure, TEXT("id")));
                Send(ESaveOp::Acknowledge, TEXT("/api/saves/acknowledge"), Body, [this](int32, FObject Result) {
                    Message(Result, TEXT("Could not acknowledge this failure.")); ReadList();
                });
            }, [this] { return CanWrite(); })];
        }
        if (!Object(Autosaves, TEXT("settings"))) return;
        Rows->AddSlot().AutoHeight().Padding(0, 12, 0, 8)[SectionName(TEXT("AUTOMATIC PROTECTION"))];
        if (Bool(Autosaves, TEXT("saving"))) Rows->AddSlot().AutoHeight()[SaveText(TEXT("A checkpoint is being written…"))];
        const auto Completed = String(Autosaves, TEXT("lastCompletedAt"));
        if (!Completed.IsEmpty()) Rows->AddSlot().AutoHeight()[SaveText(TEXT("Last automatic checkpoint: ") + Completed)];
        const auto Issue = String(Autosaves, TEXT("settingsError"));
        if (!Issue.IsEmpty()) Rows->AddSlot().AutoHeight()[SaveText(Issue)];
        const auto Missing = NumberOr(Autosaves, TEXT("unavailableSaves"), 0);
        if (Missing > 0) Rows->AddSlot().AutoHeight()[SaveText(FString::Printf(TEXT("Unavailable checkpoints: %.0f"), Missing))];
        const auto Policy = SNew(SVerticalBox);
        Policy->AddSlot().AutoHeight()[SNew(SCheckBox).Style(&FMenuStyle::Get().Check).IsChecked(bAutomatic ? ECheckBoxState::Checked : ECheckBoxState::Unchecked)
            .OnCheckStateChanged_Lambda([this](ECheckBoxState Checked) { bAutomatic = Checked == ECheckBoxState::Checked; PolicyChanged(); })
            [SaveText(TEXT("Save automatically while the world is running"))]];
        const auto AddNumber = [&](const TCHAR* Name, int32 Value, int32 Max, TFunction<void(int32)> Change)
        {
            Policy->AddSlot().AutoHeight()[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1)[SaveText(Name)]
                + SHorizontalBox::Slot().AutoWidth()[SNew(SSpinBox<int32>).Style(&FMenuStyle::Get().NumberField).Font(FMenuStyle::Get().Body(12)).Value(Value).MinValue(1).MaxValue(Max)
                    .MinFractionalDigits(0).MaxFractionalDigits(0).OnValueChanged_Lambda([Change](int32 V) { Change(V); })]];
        };
        AddNumber(TEXT("Minutes between automatic checkpoints"), Minutes, 1440, [this](int32 V) { Minutes = V; PolicyChanged(); });
        AddNumber(TEXT("Automatic checkpoints to keep"), Retain, 20, [this](int32 V) { Retain = V; PolicyChanged(); });
        Policy->AddSlot().AutoHeight()[Button(TEXT("Save settings"), [this] { SavePolicy(); }, [this] { return CanWrite() && bPolicyDirty; })];
        Policy->AddSlot().AutoHeight()[Button(TEXT("Discard edits"), [this] { ResetPolicy(); Render(); },
            [this] { return Idle() && bPolicyDirty; })];
        Rows->AddSlot().AutoHeight().Padding(0, 12)[SNew(SMenuDisclosure).InitiallyCollapsed(!bPolicyOpen)
            .OnAreaExpansionChanged_Lambda([this](bool Open) { bPolicyOpen = Open; })
            .HeaderContent()[SaveText(TEXT("Automatic checkpoint settings"))].BodyContent()[Policy]];
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    FCheckpointAccess Key;
    TSharedPtr<SEditableTextBox> Label;
    TSharedPtr<SVerticalBox> Rows;
    TSharedPtr<SButton> ConfirmCancel, RestoredChoice;
    TArray<FObject> Saves;
    FObject Confirm, Next, Autosaves;
    TSharedPtr<FJsonObject> Pending;
    FOpenLegendReceiptHandle Handle;
    ESaveOp Busy = ESaveOp::Idle, ConfirmOp = ESaveOp::Idle;
    uint64 Sequence = 0;
    TWeakPtr<FActiveTimerHandle> RecoveryTimer;
    float RecoveryDelay = 1.5f;
    bool bRecoveryUnavailable = false;
    FString Status, ReturnSave;
    bool bOpen = false, bRestartOnly = false, bRestartFinished = false;
    bool bPolicyOpen = false, bPolicyDirty = false, bAutomatic = false;
    double PolicyRevision = -1;
    int32 Minutes = 0, Retain = 0;
};
}

TSharedRef<SWidget> MakeOpenLegendCheckpoints(UOpenLegendSession& Session)
{
    return SNew(SCheckpoints, Session);
}

bool SetOpenLegendCheckpointsOpen(SWidget& Widget, bool bOpen, bool bRestartOnly)
{
    return static_cast<SCheckpoints&>(Widget).SetOpen(bOpen, bRestartOnly);
}
