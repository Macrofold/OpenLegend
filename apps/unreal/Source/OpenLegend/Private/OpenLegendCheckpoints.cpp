#include "OpenLegendCheckpoints.h"
#include "OpenLegendGlass.h"
#include "OpenLegendJson.h"
#include "OpenLegendMenuStyle.h"
#include "Net/OpenLegendSession.h"
#include "Misc/Guid.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSpinBox.h"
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

TSharedRef<STextBlock> SaveText(const FString& Value)
{
    return SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Value)).AutoWrapText(true);
}

class SCheckpoints final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SCheckpoints) {} SLATE_END_ARGS()
    void Construct(const FArguments&, UOpenLegendSession& Owner)
    {
        Session = &Owner;
        const auto Catalog = TAttribute<EVisibility>::CreateLambda([this]
            { return bRestartOnly ? EVisibility::Collapsed : EVisibility::Visible; });
        ChildSlot[SNew(SVerticalBox).Visibility_Lambda([this] { return bOpen ? EVisibility::Visible : EVisibility::Collapsed; })
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[
                SNew(SVerticalBox).Visibility_Lambda([this] { return bRestartOnly && !bRestartFinished
                    ? EVisibility::Visible : EVisibility::Collapsed; })
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[SaveText(TEXT(
                    "Start this scenario over? Find your previous progress in Checkpoints under Before last load."))]
                + SVerticalBox::Slot().AutoHeight()[Button(TEXT("Confirm restart"), [this] { Mutate(ESaveOp::Restart); },
                    [this] { return CanWrite() && Key.bRestart; })]]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)[
                SNew(SBox).Visibility(Catalog)[SaveText(TEXT("A checkpoint preserves the whole world. Loading one opens that world paused."))]]
            + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox).Visibility(Catalog)
                + SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 6, 0)[SAssignNew(Label, SEditableTextBox)
                    .Style(&FMenuStyle::Get().Field).HintText(FText::FromString(TEXT("Checkpoint name")))]
                + SHorizontalBox::Slot().AutoWidth()[Button(TEXT("Create checkpoint"), [this] { Mutate(ESaveOp::Create); },
                    [this] { return CanWrite(); })]]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 4)[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
                .AutoWrapText(true).Text_Lambda([this] { return FText::FromString(Status); })]
            + SVerticalBox::Slot().AutoHeight()[SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 0))
                + SWrapBox::Slot()[SNew(SBox).Visibility(Catalog)[Button(TEXT("Refresh list"), [this] { ReadList(); }, [this] { return Idle(); })]]
                + SWrapBox::Slot()[SNew(SBox)
                    .Visibility_Lambda([this] { return Pending ? EVisibility::Visible : EVisibility::Collapsed; })[
                    Button(TEXT("Check original result"), [this] { CheckReceipt(); }, [this] { return Idle() && Pending; },
                        TEXT("Look up the original checkpoint request without sending it again."))]]]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 5)[SAssignNew(Rows, SVerticalBox).Visibility(Catalog)]];
        Owner.OnViewChanged.AddSP(this, &SCheckpoints::OnView);
    }

    ~SCheckpoints() override
    {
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
            Adopt(Current);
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
        Clear();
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

    TSharedRef<SWidget> Button(const FString& Name, TFunction<void()> Run, TFunction<bool()> Allowed, const FString& Hint = {})
    {
        const auto Result = SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Name))
            .IsEnabled_Lambda([Allowed] { return Allowed(); }).OnClicked_Lambda([Allowed, Run] {
                if (Allowed()) Run();
                return FReply::Handled();
            });
        if (!Hint.IsEmpty()) Result->SetToolTip(MakeJadeToolTip(FText::FromString(Hint)));
        return Result;
    }

    void Clear()
    {
        ++Sequence;
        Key = {};
        Busy = ESaveOp::Idle;
        Pending.Reset();
        Saves.Reset(); Next.Reset(); Autosaves.Reset(); Confirm.Reset(); ConfirmOp = ESaveOp::Idle;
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
        FString Route;
        if (Session->LoadPendingReceipt(Route, Pending, Handle, EOpenLegendReceiptGroup::Checkpoint))
        {
            Status = TEXT("Check the result of your earlier checkpoint request.");
            if (bRestartOnly) { CheckReceipt(); return; }
        }
        ReadList();
    }

    void OnView()
    {
        if (!bOpen) return;
        const auto Current = Access();
        if (!(Current == Key)) Adopt(Current);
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
            };
        const bool bLoad = Op == ESaveOp::Restart || Op == ESaveOp::Load;
        const bool bStarted = Session.IsValid() && (bLoad
            ? Session->LoadWorld(Body, Op == ESaveOp::Restart, MoveTemp(OnResult))
            : Session->Send(Route, Body, MoveTemp(OnResult)));
        if (!bStarted)
        {
            Busy = ESaveOp::Idle;
            Done(0, nullptr);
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
        if (!Session->StorePendingReceipt(ReceiptRoute, *Request, Handle))
        { Status = TEXT("The checkpoint request could not be kept for recovery."); return; }
        Pending = Request;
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
                else { Message(Result, TEXT("Check the original result before trying again.")); CheckReceipt(); }
            });
    }

    void Settle(const FObject& Result)
    {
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
        Send(ESaveOp::Check, ReceiptRoute, Pending, [this](int32 Code, FObject Result)
        {
            if (Code == 200 && Bool(Result, TEXT("ok")) && SameWireText(String(Result, TEXT("scope")), Key.Scope)
                && String(Result, TEXT("status")) == TEXT("resolved") && Object(Result, TEXT("result")))
            {
                Settle(Object(Result, TEXT("result")));
                ReadList();
            }
            else Message(Result, TEXT("The original result is still unknown. Check again."));
        });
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
        for (const auto& Save : Saves)
        {
            const auto Line = SNew(SVerticalBox);
            const FString Name = String(Save, TEXT("label"));
            Line->AddSlot().AutoHeight()[SNew(STextBlock).Font(FMenuStyle::Get().Title(15)).Text(FText::FromString(Name))];
            Line->AddSlot().AutoHeight()[SaveText(String(Save, TEXT("createdAt")) + TEXT(" · ") + String(Save, TEXT("kind")))];
            const auto Controls = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(5, 2));
            Controls->AddSlot()[Button(TEXT("Load"), [this, Save] { Ask(ESaveOp::Load, Save); },
                [this, Save] { return CanWrite() && Key.bLoad && Bool(Save, TEXT("compatible")); },
                Bool(Save, TEXT("compatible")) ? TEXT("Review the checkpoint before loading it.") : TEXT("This checkpoint is incompatible."))];
            Controls->AddSlot()[Button(TEXT("Delete"), [this, Save] { Ask(ESaveOp::Delete, Save); }, [this] { return CanWrite(); })];
            Line->AddSlot().AutoHeight()[Controls];
            if (Confirm && SameWireText(String(Confirm, TEXT("id")), String(Save, TEXT("id"))))
            {
                const bool Load = ConfirmOp == ESaveOp::Load;
                const auto Question = Load ? TEXT("Replace the current world with this checkpoint and open it paused?")
                                           : TEXT("Permanently delete this checkpoint?");
                Line->AddSlot().AutoHeight()[SaveText(Question)];
                const auto Actions = SNew(SHorizontalBox);
                Actions->AddSlot().AutoWidth()[Button(Load ? TEXT("Confirm load") : TEXT("Confirm delete"),
                    [this] { Mutate(ConfirmOp); }, [this] { return CanWrite(); })];
                Actions->AddSlot().AutoWidth().Padding(4, 0)[Button(TEXT("Cancel"), [this] { Confirm.Reset(); Render(); }, [this] { return Idle(); })];
                Line->AddSlot().AutoHeight()[Actions];
            }
            Rows->AddSlot().AutoHeight().Padding(0, 4)[Line];
        }
        if (!Saves.Num()) Rows->AddSlot().AutoHeight()[SaveText(TEXT("No checkpoints saved yet."))];
        if (Next) Rows->AddSlot().AutoHeight()[Button(TEXT("More checkpoints"), [this] { ReadList(true); }, [this] { return Idle(); })];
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
        Rows->AddSlot().AutoHeight().Padding(0, 6)[SNew(STextBlock).Font(FMenuStyle::Get().Title(15))
            .Text(FText::FromString(TEXT("Automatic protection")))];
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
        Rows->AddSlot().AutoHeight().Padding(0, 7)[SNew(SMenuDisclosure).InitiallyCollapsed(!bPolicyOpen)
            .OnAreaExpansionChanged_Lambda([this](bool Open) { bPolicyOpen = Open; })
            .HeaderContent()[SaveText(TEXT("Automatic checkpoint settings"))].BodyContent()[Policy]];
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    FCheckpointAccess Key;
    TSharedPtr<SEditableTextBox> Label;
    TSharedPtr<SVerticalBox> Rows;
    TArray<FObject> Saves;
    FObject Confirm, Next, Autosaves;
    TSharedPtr<FJsonObject> Pending;
    FOpenLegendReceiptHandle Handle;
    ESaveOp Busy = ESaveOp::Idle, ConfirmOp = ESaveOp::Idle;
    uint64 Sequence = 0;
    FString Status;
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
