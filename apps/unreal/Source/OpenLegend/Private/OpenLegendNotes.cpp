#include "OpenLegendNotes.h"
#include "OpenLegendGlass.h"
#include "Containers/StringConv.h"
#include "HAL/PlatformTime.h"
#include "OpenLegendMenuStyle.h"

#include "Net/OpenLegendSession.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SMultiLineEditableTextBox.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SResponsiveGridPanel.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

struct FNotesCut
{
    FString Scope, World, Timeline, History, Actor;
    double Revision = -1.0;
    bool bControlling = false;

    bool SameOwner(const FNotesCut& Other) const
    {
        return SameWireText(Scope, Other.Scope) && SameWireText(World, Other.World)
            && SameWireText(Timeline, Other.Timeline)
            && SameWireText(History, Other.History) && SameWireText(Actor, Other.Actor);
    }
};

FNotesCut ReadCut(const FObject& View)
{
    const auto Access = Object(View, TEXT("access"));
    const auto Player = Object(View, TEXT("player"));
    return {
        String(Access, TEXT("scope")), String(View, TEXT("worldId")), String(View, TEXT("saveTimeline")),
        String(View, TEXT("historyEpoch")), String(Player, TEXT("id")),
        NumberOr(Player, TEXT("knowledgeRevision"), -1), Bool(Access, TEXT("controlling")),
    };
}

struct FNickname
{
    FString Text;
    FString KnownName;
    double Revision = 0;
    bool bAvailable = false;

    static FNickname Read(const FObject& Identity, const TCHAR* KnownNameField, bool bAvailable)
    {
        return {String(Identity, TEXT("nickname")), String(Identity, KnownNameField),
            NumberOr(Identity, TEXT("revision"), 0), bAvailable};
    }

    bool SameEditBase(const FNickname& Other) const
    {
        return bAvailable == Other.bAvailable && Revision == Other.Revision && SameWireText(Text, Other.Text);
    }
};

struct FNotesDraft final : FOpenLegendPrivateDraft
{
    FObject Selected;
    FString Text, Baseline, Label, NicknameText;
    FNickname Nickname;
    bool bDirty = false;
};

struct FNicknameDraft final : FOpenLegendPrivateDraft
{
    FString BodyReference, Text;
    FNickname Base;
};

class SOpenLegendNicknameField final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendNicknameField) {}
        SLATE_ATTRIBUTE(bool, ReadOnly)
        SLATE_EVENT(FSimpleDelegate, OnSave)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        const auto& Style = FMenuStyle::Get();
        const FText Caption = FText::FromString(TEXT("Your nickname"));
        ChildSlot[
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[
                SNew(STextBlock).Font(Style.Eyebrow(10)).ColorAndOpacity(Style.Gold).Text(Caption)]
            + SVerticalBox::Slot().AutoHeight()[
                SAssignNew(Editor, SEditableTextBox).Style(&Style.Field).AccessibleText(Caption)
                .IsReadOnly(Args._ReadOnly)
                .OnTextCommitted_Lambda([Save = Args._OnSave](const FText&, ETextCommit::Type Reason)
                {
                    if (Reason == ETextCommit::OnEnter) Save.ExecuteIfBound();
                })]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[
                SNew(STextBlock).Font(Style.Body(10)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                    .Text(FText::FromString(TEXT("Only you see this name. Leave it empty to clear it.")))]];
    }

    void SetName(const FNickname& Name)
    {
        Base = Name;
        Editor->SetText(FText::FromString(Base.Text));
    }

    void RestoreDraft(const FNickname& Name, const FString& Text)
    {
        Base = Name;
        Editor->SetText(FText::FromString(Text));
    }

    bool HasEdit() const { return Base.bAvailable && !SameWireText(Base.Text, Value()); }
    FString Value() const { return Editor->GetText().ToString().TrimStartAndEnd(); }
    FString DraftText() const { return Editor->GetText().ToString(); }
    const FNickname& CurrentBase() const { return Base; }
    void Focus() const { FSlateApplication::Get().SetKeyboardFocus(Editor); }

private:
    FNickname Base;
    TSharedPtr<SEditableTextBox> Editor;
};

class SOpenLegendNotes final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendNotes) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args, TFunction<void()> InOpened)
    {
        Session = Args._Session;
        Opened = MoveTemp(InOpened);
        const auto& Style = FMenuStyle::Get();
        const FText FindPerson = FText::FromString(TEXT("Find a person"));
        const FText FindNote = FText::FromString(TEXT("Find a note"));
        const FText Note = FText::FromString(TEXT("Your note"));
        const auto Left = SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 5, 0).VAlign(VAlign_Center)[
                    SNew(SBox).WidthOverride(30).HeightOverride(30)[
                        SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(5)
                        .AccessibleText_Lambda([this, FindPerson, FindNote] { return bPeoplePage ? FindPerson : FindNote; })
                        .OnClicked_Lambda([this] {
                            if (bPeoplePage && PeopleSearch)
                            {
                                FSlateApplication::Get().SetKeyboardFocus(PeopleSearch);
                                SearchPeople(PeopleSearch->GetText());
                            }
                            else if (NoteSearch) FSlateApplication::Get().SetKeyboardFocus(NoteSearch);
                            return FReply::Handled();
                        })[Glyph(TEXT("ui-search"), 15.f)]]]
                + SHorizontalBox::Slot().FillWidth(1)[
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[SAssignNew(PeopleSearch, SEditableTextBox)
                        .Style(&Style.Field).HintText(FindPerson).AccessibleText(FindPerson)
                        .Visibility_Lambda([this] { return bPeoplePage ? EVisibility::Visible : EVisibility::Collapsed; })
                        .OnTextCommitted_Lambda([this](const FText& Value, ETextCommit::Type Reason) {
                            if (Reason == ETextCommit::OnEnter) SearchPeople(Value);
                        })]
                    + SVerticalBox::Slot().AutoHeight()[SAssignNew(NoteSearch, SEditableTextBox)
                        .Style(&Style.Field).HintText(FindNote).AccessibleText(FindNote)
                        .Visibility_Lambda([this] { return bPeoplePage ? EVisibility::Collapsed : EVisibility::Visible; })
                        .OnTextChanged_Lambda([this](const FText& Value) {
                            NotesQuery = Value.ToString().TrimStartAndEnd();
                            if (bOpen && !bPeoplePage && bCurrent && ListScroll && Choices)
                            {
                                ListScroll->ScrollToStart();
                                RenderNotes();
                            }
                        })]]]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[SNew(SBox).MaxDesiredHeight(380)[
                SAssignNew(ReadRegion, SMenuReadRegion).WaitingSince_Lambda([this] { return bPending && !bSaving ? ReadStarted : 0.; })[
                    SAssignNew(ListScroll, SScrollBox).ScrollBarStyle(&Style.ScrollBar).ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                    .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(4)
                    + SScrollBox::Slot()[SAssignNew(Choices, SVerticalBox)]]]]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[
                SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.ControlLabel).Text(FText::FromString(TEXT("More notes")))
                    .Visibility_Lambda([this] { return bPeoplePage || Cursor.IsEmpty() || !bCurrent ? EVisibility::Collapsed : EVisibility::Visible; })
                    .IsEnabled_Lambda([this] { return !bPending && !HasEdit(); })
                    .OnClicked_Lambda([this] { Read(Cursor); return FReply::Handled(); })];
        const auto Right = SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 7)[
                SNew(STextBlock).Font(Style.Title(19)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                    .Text_Lambda([this] { return FText::FromString(SelectionLabel); })
                    .Visibility_Lambda([this] { return SelectionLabel.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })]
            + SVerticalBox::Slot().AutoHeight()[SNew(SVerticalBox)
                .Visibility_Lambda([this] { return ShowEditor() ? EVisibility::Visible : EVisibility::Collapsed; })
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[SAssignNew(Name, SOpenLegendNicknameField)
                    .Visibility_Lambda([this] { return Name && Name->CurrentBase().bAvailable ? EVisibility::Visible : EVisibility::Collapsed; })
                    .ReadOnly_Lambda([this] { return bPending || !bCurrent || bConflict; })
                    .OnSave(FSimpleDelegate::CreateLambda([this] { Save(); }))]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 4)[
                    SNew(STextBlock).Font(Style.Eyebrow(10)).ColorAndOpacity(Style.Gold).Text(Note)]
                + SVerticalBox::Slot().AutoHeight()[SNew(SBox).MinDesiredHeight(156).MaxDesiredHeight(280)[
                    SAssignNew(Editor, SMultiLineEditableTextBox).Style(&Style.Field).Font(Style.Body(12)).AutoWrapText(true)
                    .AccessibleText(Note).HintText(FText::FromString(TEXT("Write a note…")))
                    .OnTextChanged_Lambda([this](const FText& Value) { NoteChanged(Value); })
                    .IsReadOnly_Lambda([this] { return bPending || !CanEditNotes(); })]]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[
                    SNew(STextBlock).Font(Style.Body(9)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                        .Text_Lambda([this] { return CountLabel(); })]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 3, 0, 0)[
                    SNew(STextBlock).Font(Style.Body(10)).ColorAndOpacity(Style.Gold).AutoWrapText(true)
                        .Text(FText::FromString(TEXT("Unsaved changes. Save or discard before choosing another note.")))
                        .Visibility_Lambda([this] { return HasEdit() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })]]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[
                SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(5, 5))
                + SWrapBox::Slot()[
                    SNew(SBox).MinDesiredHeight(32).Visibility_Lambda([this] {
                        return ShowEditor() && CanEditNotes() ? EVisibility::Visible : EVisibility::Collapsed;
                    })[SNew(SMenuToggleButton).ButtonStyle(&Style.Primary).TextStyle(&Style.ControlLabel)
                        .Text_Lambda([this] { return FText::FromString(Name && Name->HasEdit() ? TEXT("Save knowledge") : TEXT("Save note")); })
                        .IsEnabled_Lambda([this] { return CanSave(); }).OnClicked(this, &SOpenLegendNotes::Save)]]
                + SWrapBox::Slot()[
                    SNew(SBox).MinDesiredHeight(32).Visibility_Lambda([this] { return HasEdit() || bConflict ? EVisibility::Visible : EVisibility::Collapsed; })[
                        SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.ControlLabel)
                            .Text(FText::FromString(TEXT("Discard edit"))).IsEnabled_Lambda([this] { return !bPending; })
                            .OnClicked_Lambda([this] {
                                if (bConflict) { Select(LatestNote, LatestName, LatestLabel); Refresh(); }
                                else { Editor->SetText(FText::FromString(Baseline)); Name->SetName(Name->CurrentBase()); }
                                return FReply::Handled();
                            })]]];
        ChildSlot[
            SNew(SVerticalBox).Visibility_Lambda([this] { return bOpen ? EVisibility::Visible : EVisibility::Collapsed; })
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[
                SNew(STextBlock).Font(Style.Title(24)).ColorAndOpacity(Style.Ink)
                    .Text_Lambda([this] { return FText::FromString(bPeoplePage ? TEXT("People") : TEXT("Notes")); })]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)[
                SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true).Text_Lambda([this] { return Status; })
                    .Visibility_Lambda([this] {
                        return Status.IsEmpty() ? EVisibility::Collapsed
                            : bAwaitingView ? EVisibility::Hidden : EVisibility::HitTestInvisible;
                    })]
            + SVerticalBox::Slot().AutoHeight()[
                SNew(SResponsiveGridPanel, 12).ColumnGutter(12).RowGutter(8)
                .Visibility_Lambda([this] { return bAwaitingView ? EVisibility::Hidden : EVisibility::Visible; })
                + SResponsiveGridPanel::Slot(0).ColumnSpan(0, 12).ColumnSpan(560, 5).VAlign(VAlign_Top)[Left]
                + SResponsiveGridPanel::Slot(0).ColumnSpan(0, 12).ColumnSpan(560, 7).VAlign(VAlign_Top)[
                    SNew(SBorder).BorderImage(&Style.Well).Padding(10)[Right]]]];
        Args._Session->OnViewChanged.AddSP(this, &SOpenLegendNotes::Verify);
    }

    bool SetOpen(bool bWantOpen, bool bPeople)
    {
        if (bOpen == bWantOpen)
        {
            if (bOpen && bPeople != bPeoplePage)
            {
                if (bSaving || HasEdit())
                {
                    Status = FText::FromString(TEXT("Finish editing before switching pages."));
                    return false;
                }
                // An old read can finish on its own, but it no longer owns this page.
                ++RequestId;
                bPending = false;
                bPeoplePage = bPeople;
                ClearPeopleSearch();
                Choices->ClearChildren();
                Select(nullptr);
                if (bPeople && Mind && bCurrent && Cut.Revision == Current().Revision) ReadPeople();
                else Read();
            }
            return true;
        }
        if (bWantOpen)
        {
            OpenWithCut(Current(), bPeople, true);
        }
        else if (!bWantOpen && !bSaving) Close();
        return bOpen == bWantOpen;
    }
    ~SOpenLegendNotes()
    {
        RetainDraft();
        if (Session.IsValid()) Session->OnViewChanged.RemoveAll(this);
    }

private:
    void OpenWithCut(FNotesCut Next, bool bPeople, bool bOpeningTab)
    {
        if (Next.Scope.IsEmpty() || Next.Actor.IsEmpty()) return;
        Cut = MoveTemp(Next);
        DraftOwner = Session->GetPrivateDraftOwner();
        bOpen = true;
        bPeoplePage = bPeople;
        RestoreDraft();
        if (bOpeningTab) Opened();
        Read();
    }

    TSharedRef<SWidget> Glyph(const TCHAR* Icon, float Size) const
    {
        return SNew(SBox).WidthOverride(Size).HeightOverride(Size).Visibility(EVisibility::HitTestInvisible)
            [SNew(SImage).Image(FMenuStyle::Get().Icon(Icon))];
    }

    bool ShowEditor() const { return HasEdit() || (bCurrent && Mind && NoteLimit() >= 0 && (!bPeoplePage || Selected)); }

    bool CanEditNotes() const { return Cut.bControlling && NoteLimit() >= 0 && !IsPlaceNote(); }

    FText ReadStatus(const FObject& Result) const
    {
        const FString Message = String(Result, TEXT("message"));
        if (!Message.IsEmpty()) return FText::FromString(Message);
        return Object(Mind, TEXT("knowledgeLimits")) ? FText::GetEmpty()
            : FText::FromString(TEXT("Notes are unavailable in this world."));
    }

    void NoteChanged(const FText& Value)
    {
        const FString Text = Value.ToString();
        bDirty = !SameWireText(Text, Baseline);
        Characters = Text.Len();
        // The server counts Unicode characters, so count a UTF-16 pair once.
        for (int32 Index = 1; Index < Text.Len(); ++Index)
            if (StringConv::IsLowSurrogate(Text[Index]) && StringConv::IsHighSurrogate(Text[Index - 1])) --Characters;
    }

    double NoteLimit() const
    {
        return NumberOr(Selected, TEXT("maxCharacters"), NumberOr(Object(Mind, TEXT("knowledgeLimits")),
            Object(Selected, TEXT("subjectId")) ? TEXT("subject") : TEXT("general"), -1.0));
    }

    FText CountLabel() const
    {
        const double Limit = bCurrent ? NoteLimit() : -1.0;
        if (Limit < 0) return FText::Format(FText::FromString(TEXT("{0} characters")), FText::AsNumber(Characters));
        const FText Pattern = FText::FromString(Characters <= Limit ? TEXT("{0} / {1} characters")
            : TEXT("{0} / {1} characters. Shorten your note to save it."));
        return FText::Format(Pattern, FText::AsNumber(Characters), FText::AsNumber(Limit));
    }

    void SearchPeople(const FText& Value)
    {
        if (!bOpen || !bPeoplePage || HasEdit()) return;
        PeopleQuery = Value.ToString().TrimStartAndEnd().Left(120);
        if (bPending) bQueuedPeopleQuery = true;
        else ReadPeople();
    }

    FNotesCut Current() const
    {
        return ReadCut(Session.IsValid() ? Session->GetView() : nullptr);
    }

    bool HasEdit() const { return bDirty || (Name && Name->HasEdit()); }

    bool IsPersonNote() const
    {
        const FString Kind = String(Object(Selected, TEXT("subjectId")), TEXT("kind"));
        return Kind == TEXT("entity") || Kind == TEXT("individual");
    }

    void Refresh()
    {
        if (IsPersonNote()) ReadPerson(Object(Selected, TEXT("subjectId")), true);
        else Read();
    }

    void Close()
    {
        RetainDraft();
        bOpen = bPending = bSaving = bCurrent = false;
        bAwaitingView = false;
        ++RequestId;
        Mind.Reset();
        Selected.Reset();
        Choices->ClearChildren();
        Baseline.Reset();
        Editor->SetText(FText::GetEmpty());
        bDirty = bConflict = false;
        Name->SetName({});
        LatestNote.Reset();
        LatestName = {};
        SelectionLabel.Reset();
        LatestLabel.Reset();
        Status = FText::GetEmpty();
        Cursor.Reset();
        ClearPeopleSearch();
    }

    FString DraftKey() const { return bPeoplePage ? TEXT("notes.people") : TEXT("notes.journal"); }

    void RetainDraft()
    {
        if (!bOpen || !Session.IsValid()) return;
        TSharedPtr<FNotesDraft> Draft;
        if (HasEdit())
        {
            Draft = MakeShared<FNotesDraft>();
            Draft->Selected = Selected;
            Draft->Text = Editor->GetText().ToString();
            Draft->Baseline = Baseline;
            Draft->Label = SelectionLabel;
            Draft->Nickname = Name->CurrentBase();
            Draft->NicknameText = Name->DraftText();
            Draft->bDirty = bDirty;
        }
        Session->RetainPrivateDraft(DraftKey(), DraftOwner, MoveTemp(Draft));
    }

    void RestoreDraft()
    {
        const auto Draft = StaticCastSharedPtr<FNotesDraft>(Session->LoadPrivateDraft(DraftKey()));
        if (!Draft) return;
        Selected = Draft->Selected;
        Baseline = Draft->Baseline;
        SelectionLabel = Draft->Label;
        Editor->SetText(FText::FromString(Draft->Text));
        Name->RestoreDraft(Draft->Nickname, Draft->NicknameText);
        bDirty = Draft->bDirty;
        // Fresh reads below compare the saved revision; restored text never grants Save authority.
        bCurrent = false;
    }

    void ClearPeopleSearch()
    {
        ReadStarted = 0;
        ReadRegion->ShowImmediately();
        PeopleQuery.Reset();
        NotesQuery.Reset();
        PeopleSearch->SetText(FText::GetEmpty());
        NoteSearch->SetText(FText::GetEmpty());
        bQueuedPeopleQuery = false;
    }

    void Verify()
    {
        if (!bOpen) return;
        if (Session.IsValid() && Session->IsViewTemporarilyUnavailable())
        {
            // A reconnect cancels the old callbacks. Keep the selected page
            // and draft, then reconcile their permitted contents on arrival.
            ++RequestId;
            bPending = bSaving = false;
            bAwaitingView = true;
            return;
        }
        const bool bResuming = bAwaitingView;
        bAwaitingView = false;
        const auto Now = Current();
        if (!Cut.SameOwner(Now) || Cut.bControlling != Now.bControlling)
        {
            Close();
            OpenWithCut(Now, bPeoplePage, false);
            return;
        }
        if (!bPending && Cut.Revision != Now.Revision)
        {
            bCurrent = false;
            // Keep only the requested subject for an exact refresh. Old names
            // and unedited text disappear as soon as their read cut changes.
            Choices->ClearChildren();
            if (!HasEdit())
            {
                Baseline.Reset();
                Editor->SetText(FText::GetEmpty());
                Name->SetName({});
                SelectionLabel.Reset();
                bDirty = false;
            }
            Refresh();
        }
        else if (bResuming) Refresh();
    }

    bool IsPlaceNote() const
    {
        return String(Object(Selected, TEXT("subjectId")), TEXT("kind")) == TEXT("place");
    }

    bool CanSave() const
    {
        const double Limit = NoteLimit();
        return Mind && bCurrent && !bAwaitingView && !bPending && !bConflict && CanEditNotes() && HasEdit() && Characters <= Limit;
    }

    void Read(FString Page = {})
    {
        auto* Owner = Session.Get();
        if (!Owner || bPending || !bOpen || !Cut.SameOwner(Current())) return;
        Cut = Current();
        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("actorId"), Cut.Actor);
        if (!Page.IsEmpty()) Body->SetStringField(TEXT("cursor"), Page);
        const auto Before = Cut;
        const uint64 Id = ++RequestId;
        ReadStarted = FPlatformTime::Seconds();
        const auto Weak = TWeakPtr<SOpenLegendNotes>(SharedThis(this));
        bPending = Owner->Read(EOpenLegendRead::Mind, Body, [Weak, Before, Id](int32 Code, FObject Result)
        {
            if (const auto Self = Weak.Pin(); Self && Self->RequestId == Id)
                Self->Finish(Before, Code, Result, false);
        }, [Weak, Id] {
            const auto Self = Weak.Pin();
            return Self && Self->bOpen && Self->RequestId == Id;
        });
        if (!bPending) Unavailable();
    }

    void Unavailable()
    {
        bCurrent = false;
        Status = FText::FromString(TEXT("Notes are unavailable."));
    }

    void Finish(const FNotesCut& Before, int32 Code, const FObject& Result, bool bSaved)
    {
        bPending = false;
        bSaving = false;
        const double Started = ReadStarted;
        ReadStarted = 0;
        const auto Now = Current();
        if (!Before.SameOwner(Now) || Before.bControlling != Now.bControlling)
        {
            Close();
            return;
        }
        if (Code == 401 || Code == 403)
        {
            Close();
            return;
        }
        const auto Reply = Object(Result, TEXT("mind"));
        if (bSaved)
        {
            bool bAccepted = false;
            const bool bConfirmed = Code > 0 && Code < 500 && Code != 409 && Result
                && Result->TryGetBoolField(TEXT("ok"), bAccepted);
            if (bConfirmed && !bAccepted)
            {
                Status = FText::FromString(String(Result, TEXT("message")));
                Verify();
                return;
            }
            // Read the exact edited subject, even outside the first notes page.
            // The editor compares the draft to the newly permitted baseline.
            bCurrent = false;
            Refresh();
            return;
        }
        if (!Bool(Result, TEXT("ok")) || !SameWireText(String(Reply, TEXT("actorId")), Now.Actor))
        {
            Unavailable();
            const FString Reason = String(Result, TEXT("message"));
            if (!Reason.IsEmpty()) Status = FText::FromString(Reason);
            return;
        }
        if (Before.Revision != Now.Revision)
        {
            Verify();
            return;
        }
        const bool bHadDraft = HasEdit();
        const FString PriorText = Editor->GetText().ToString();
        const FObject PriorSelection = Selected;
        Mind = Reply;
        Cut = Now;
        bCurrent = true;
        if (bPeoplePage)
        {
            if (bHadDraft && Object(Selected, TEXT("subjectId"))) ReadPerson(Object(Selected, TEXT("subjectId")), true);
            else ReadPeople(nullptr, false, Started);
            return;
        }
        if (!Choices->NumSlots()) ReadRegion->Reveal(Started);
        Cursor = String(Object(Mind, TEXT("continuity")), TEXT("cursor"));
        FObject General, Match;
        for (const auto& Value : Array(Mind, TEXT("notepads")))
        {
            const auto Saved = Record(Value);
            if (!Object(Saved, TEXT("subjectId"))) General = Saved;
            if (SameSubject(Saved, PriorSelection)) Match = Saved;
        }
        RenderNotes();
        Status = ReadStatus(Result);
        const FObject Candidate = Match ? Match : General;
        const FString CurrentText = String(Candidate, TEXT("text"));
        if (!bHadDraft || (!Name->HasEdit() && SameSubject(Candidate, PriorSelection) && SameWireText(PriorText, CurrentText)))
        {
            Select(Candidate);
            return;
        }
        // Let an explicit discard load the new revision. A refresh must not
        // replace a local draft or silently give it a new expected revision.
        if (!SameSubject(Candidate, PriorSelection) || !SameWireText(Baseline, CurrentText))
        {
            LatestNote = Candidate;
            LatestName = {};
            LatestLabel = NoteLabel(Candidate);
            bConflict = true;
            Status = FText::FromString(TEXT("This saved note changed. Discard your edit to load the current version."));
        }
        else Selected = Candidate;
    }

    void ReadPerson(const FObject& Subject, bool bRefresh = false)
    {
        if (!Subject) return;
        auto Body = MakeShared<FJsonObject>();
        Body->SetObjectField(TEXT("subjectId"), MakeShared<FJsonObject>(*Subject));
        ReadPeople(Body, bRefresh);
    }

    void ReadPeople(TSharedPtr<FJsonObject> Body = nullptr, bool bRefresh = false, double Started = 0)
    {
        auto* Owner = Session.Get();
        const auto Now = Current();
        if (!bOpen || !Owner || !Mind || bPending || !Cut.SameOwner(Now) || Cut.bControlling != Now.bControlling
            || (!bRefresh && (HasEdit() || Cut.Revision != Now.Revision)))
            return;
        if (!Body)
        {
            Body = MakeShared<FJsonObject>();
            if (!PeopleQuery.IsEmpty()) Body->SetStringField(TEXT("query"), PeopleQuery);
        }
        bQueuedPeopleQuery = false;
        const auto Subject = Object(Body, TEXT("subjectId"));
        Body->SetStringField(TEXT("actorId"), Cut.Actor);
        const uint64 Id = ++RequestId;
        ReadStarted = Started > 0 ? Started : FPlatformTime::Seconds();
        const auto Weak = TWeakPtr<SOpenLegendNotes>(SharedThis(this));
        bPending = Owner->Read(EOpenLegendRead::MindSubjects, Body,
            [Weak, Now, Id, Subject, bRefresh](int32 Code, FObject Result)
        {
            const auto Self = Weak.Pin();
            if (!Self || Id != Self->RequestId) return;
            Self->bPending = false;
            const double ReadBegan = Self->ReadStarted;
            Self->ReadStarted = 0;
            const auto Current = Self->Current();
            if (Code == 401 || Code == 403 || !Now.SameOwner(Current) || Now.bControlling != Current.bControlling)
            {
                Self->Close();
                return;
            }
            if (Now.Revision != Current.Revision)
            {
                Self->Verify();
                return;
            }
            if (Self->bPeoplePage && Self->bQueuedPeopleQuery)
            {
                Self->ReadPeople();
                return;
            }
            if (!Bool(Result, TEXT("ok"))
                || !SameWireText(String(Result, TEXT("worldId")), String(Self->Mind, TEXT("worldId")))
                || !SameWireText(String(Result, TEXT("generation")), String(Self->Mind, TEXT("generation"))))
            {
                Self->Unavailable();
                return;
            }
            if (!Subject)
            {
                if (!Self->Choices->NumSlots()) Self->ReadRegion->Reveal(ReadBegan);
                Self->bCurrent = true;
                Self->Status = Self->ReadStatus(Result);
                Self->ShowPeople(Result);
                return;
            }
            Self->SelectPerson(Object(Result, TEXT("selected")), Current, bRefresh);
        }, [Weak, Id] {
            const auto Self = Weak.Pin();
            return Self && Self->bOpen && Self->RequestId == Id;
        });
        if (!bPending) Unavailable();
    }

    void SelectPerson(const FObject& Selection, const FNotesCut& Current, bool bRefresh)
    {
        const auto Person = Object(Selection, TEXT("subject"));
        const auto Subject = Object(Person, TEXT("subject"));
        if (!Subject)
        {
            if (!(bRefresh && HasEdit())) Select(nullptr);
            Unavailable();
            return;
        }
        auto Note = Object(Selection, TEXT("notepad"));
        if (!Note)
        {
            auto Empty = MakeShared<FJsonObject>();
            Empty->SetObjectField(TEXT("subjectId"), MakeShared<FJsonObject>(*Subject));
            Note = Empty;
        }
        const auto Identity = Object(Selection, TEXT("identity"));
        const auto CurrentName = FNickname::Read(Identity, TEXT("givenName"),
            Current.bControlling && Object(Mind, TEXT("knowledgeLimits")) && String(Person, TEXT("status")) != TEXT("notes-only"));
        const FString CurrentText = String(Note, TEXT("text"));
        const FString PersonLabel = String(Person, TEXT("label"));
        const bool bSameSubject = SameSubject(Note, Selected);
        if (bRefresh && bSameSubject && HasEdit())
        {
            const bool bNoteChanged = NumberOr(Selected, TEXT("revision"), 0) != NumberOr(Note, TEXT("revision"), 0);
            const bool bNameChanged = Name->HasEdit() && !Name->CurrentBase().SameEditBase(CurrentName);
            const bool bDraftMatches = SameWireText(Editor->GetText().ToString(), CurrentText)
                && (!Name->HasEdit() || SameWireText(Name->Value(), CurrentName.Text));
            if (bDraftMatches)
                Select(Note, CurrentName, PersonLabel);
            else if (bNoteChanged || bNameChanged)
            {
                LatestNote = Note;
                LatestName = CurrentName;
                LatestLabel = PersonLabel;
                bConflict = true;
            }
        }
        else
            Select(Note, CurrentName, PersonLabel);

        Cut = Current;
        bCurrent = true;
        Status = bConflict ? FText::FromString(TEXT("This note or nickname changed. Discard your edit to load the current version."))
            : ReadStatus(nullptr);
    }

    void EmptyList(const FText& Label)
    {
        const auto& Style = FMenuStyle::Get();
        Choices->AddSlot().AutoHeight().Padding(7, 4)[SNew(STextBlock).Font(Style.Body(10)).ColorAndOpacity(Style.Muted)
            .AutoWrapText(true).Text(Label)];
    }

    void ShowPeople(const FObject& Result)
    {
        Choices->ClearChildren();
        ListScroll->ScrollToStart();
        for (const auto& Value : Array(Result, TEXT("subjects")))
        {
            const auto Person = Record(Value);
            const auto Subject = Object(Person, TEXT("subject"));
            const FString Label = String(Person, TEXT("label"));
            if (!Subject || Label.IsEmpty() || String(Person, TEXT("status")) == TEXT("notes-only")) continue;
            AddChoice(Label, TEXT("ui-people"), Subject, [this, Subject] { ReadPerson(Subject); });
        }
        const FString Next = String(Result, TEXT("next"));
        if (!Next.IsEmpty())
            Choices->AddSlot().AutoHeight().HAlign(HAlign_Left)[
                SNew(SMenuToggleButton).ButtonStyle(&FMenuStyle::Get().Quiet).TextStyle(&FMenuStyle::Get().ControlLabel)
                .Text(FText::FromString(TEXT("More people"))).IsEnabled_Lambda([this] { return !bPending && !HasEdit(); })
                .OnClicked_Lambda([this, Next] {
                    auto Body = MakeShared<FJsonObject>();
                    if (!PeopleQuery.IsEmpty()) Body->SetStringField(TEXT("query"), PeopleQuery);
                    Body->SetStringField(TEXT("after"), Next);
                    ReadPeople(Body);
                    return FReply::Handled();
                })];
        if (!Choices->NumSlots()) EmptyList(FText::FromString(PeopleQuery.IsEmpty()
            ? TEXT("No people are available in your notes yet.") : TEXT("No people match your search.")));
    }

    static bool SameSubjectId(const FObject& First, const FObject& Second)
    {
        if (!First || !Second) return !First && !Second;
        if (!SameWireText(String(First, TEXT("kind")), String(Second, TEXT("kind")))) return false;
        for (const auto* Field : {TEXT("entityId"), TEXT("individualId"), TEXT("placeId"), TEXT("markerId")})
        {
            const FString Id = String(First, Field);
            if (!Id.IsEmpty()) return SameWireText(Id, String(Second, Field));
        }
        return false;
    }

    static bool SameSubject(const FObject& A, const FObject& B)
    {
        return SameSubjectId(Object(A, TEXT("subjectId")), Object(B, TEXT("subjectId")));
    }

    FString NoteLabel(const FObject& Note) const
    {
        return Object(Note, TEXT("subjectId")) ? String(Note, TEXT("label")) : FString(TEXT("General note"));
    }

    void RenderNotes()
    {
        Choices->ClearChildren();
        FObject General;
        const auto AddNote = [this](const FObject& Note) {
            const FString Label = NoteLabel(Note);
            if (!NotesQuery.IsEmpty() && !Label.Contains(NotesQuery, ESearchCase::IgnoreCase)) return;
            const auto Subject = Object(Note, TEXT("subjectId"));
            const FString Kind = String(Subject, TEXT("kind"));
            const bool bPerson = Kind == TEXT("entity") || Kind == TEXT("individual");
            AddChoice(Label, bPerson ? TEXT("ui-people") : Kind == TEXT("place") ? TEXT("ui-map") : TEXT("ui-notes"), Subject,
                [this, Note, Subject, bPerson] {
                    if (bPerson) ReadPerson(Subject);
                    else Select(Note);
                });
        };
        for (const auto& Value : Array(Mind, TEXT("notepads")))
        {
            const auto Note = Record(Value);
            if (!Object(Note, TEXT("subjectId"))) { General = Note; break; }
        }
        if (General || Object(Mind, TEXT("knowledgeLimits"))) AddNote(General);
        for (const auto& Value : Array(Mind, TEXT("notepads")))
        {
            const auto Note = Record(Value);
            if (Object(Note, TEXT("subjectId"))) AddNote(Note);
        }
        if (!Choices->NumSlots() && !NotesQuery.IsEmpty()) EmptyList(FText::FromString(TEXT("No notes match your search.")));
    }

    void AddChoice(const FString& Label, const TCHAR* Icon, const FObject& Subject, TFunction<void()> Pick)
    {
        if (Label.IsEmpty()) return;
        const auto& Style = FMenuStyle::Get();
        const FText NameText = FText::FromString(Label);
        const auto Row = SNew(SMenuToggleButton).ButtonStyle(&Style.MenuRow).ContentPadding(FMargin(7, 5))
            .HAlign(HAlign_Fill).VAlign(VAlign_Center).AccessibleText(NameText)
            .IsEnabled_Lambda([this] { return bCurrent && !bPending && !HasEdit(); })
            .OnClicked_Lambda([this, Pick = MoveTemp(Pick)] {
                if (bCurrent && !bPending && !HasEdit()) Pick();
                return FReply::Handled();
            })[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 7, 0)[Glyph(Icon, 15.f)]
                + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                    SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(NameText).AutoWrapText(true)]];
        Row->SetAppearPressed(TAttribute<bool>::CreateLambda([this, Subject] {
            return !SelectionLabel.IsEmpty() && SameSubjectId(Subject, Object(Selected, TEXT("subjectId")));
        }));
        Choices->AddSlot().AutoHeight()[SNew(SBox).MinDesiredHeight(32)[Row]];
    }

    void Select(FObject Note, FNickname Nickname = {}, FString Label = {})
    {
        Selected = Note;
        SelectionLabel = MoveTemp(Label);
        if (SelectionLabel.IsEmpty() && (Note || (!bPeoplePage && NoteLimit() >= 0))) SelectionLabel = NoteLabel(Note);
        LatestNote.Reset();
        LatestName = {};
        LatestLabel.Reset();
        bConflict = false;
        Name->SetName(Nickname);
        Baseline = String(Note, TEXT("text"));
        Editor->SetText(FText::FromString(Baseline));
        bDirty = false;
    }

    FReply Save()
    {
        auto* Owner = Session.Get();
        const auto Before = Current();
        if (!Owner || !CanSave() || !Cut.SameOwner(Before) || !Before.bControlling
            || Before.Revision != Cut.Revision)
            return FReply::Handled();
        auto Body = MakeShared<FJsonObject>();
        for (const auto* Field : {TEXT("actorId"), TEXT("worldId"), TEXT("generation")})
            Body->SetStringField(Field, String(Mind, Field));
        if (const auto Subject = Object(Selected, TEXT("subjectId")))
            Body->SetObjectField(TEXT("subjectId"), MakeShared<FJsonObject>(*Subject));
        else
            Body->SetField(TEXT("subjectId"), MakeShared<FJsonValueNull>());
        Body->SetNumberField(TEXT("expectedRevision"), NumberOr(Selected, TEXT("revision"), 0));
        Body->SetStringField(TEXT("text"), Editor->GetText().ToString());
        if (Name->HasEdit())
        {
            Body->SetStringField(TEXT("nickname"), Name->Value());
            Body->SetNumberField(TEXT("nameRevision"), Name->CurrentBase().Revision);
        }
        const uint64 Id = ++RequestId;
        bPending = Owner->Send(TEXT("/api/knowledge"), Body,
            [Weak = TWeakPtr<SOpenLegendNotes>(SharedThis(this)), Before, Id](int32 Code, FObject Result)
        {
            if (const auto Self = Weak.Pin(); Self && Self->RequestId == Id)
                Self->Finish(Before, Code, Result, true);
        });
        bSaving = bPending;
        if (!bPending) Unavailable();
        return FReply::Handled();
    }

    FNotesCut Cut;
    TWeakObjectPtr<UOpenLegendSession> Session;
    TFunction<void()> Opened;
    TSharedPtr<SMultiLineEditableTextBox> Editor;
    TSharedPtr<SEditableTextBox> PeopleSearch, NoteSearch;
    TSharedPtr<SScrollBox> ListScroll;
    TSharedPtr<SOpenLegendNicknameField> Name;
    TSharedPtr<SVerticalBox> Choices;
    TSharedPtr<SMenuReadRegion> ReadRegion;
    FObject Mind, Selected, LatestNote;
    FNickname LatestName;
    FString Baseline, Cursor, PeopleQuery, NotesQuery, SelectionLabel, LatestLabel, DraftOwner;
    FText Status;
    int32 Characters = 0;
    uint64 RequestId = 0;
    double ReadStarted = 0;
    bool bPeoplePage = false, bQueuedPeopleQuery = false, bAwaitingView = false;
    bool bOpen = false, bPending = false, bSaving = false, bCurrent = false, bDirty = false, bConflict = false;
};
class SOpenLegendNickname final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOpenLegendNickname) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args, TFunction<FObject()> InSelectedContact, TFunction<void()> InOpened)
    {
        Session = Args._Session;
        SelectedContact = MoveTemp(InSelectedContact);
        Opened = MoveTemp(InOpened);
        ChildSlot[
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[
                SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Nickname")))
                .IsEnabled_Lambda([this]
                {
                    const auto View = Session.IsValid() ? Session->GetView() : nullptr;
                    return Bool(Object(View, TEXT("access")), TEXT("controlling")) && IsPerson(SelectedContact());
                })
                .OnClicked(this, &SOpenLegendNickname::Open)]
            + SVerticalBox::Slot().AutoHeight()[
                SNew(SVerticalBox).Visibility_Lambda([this]
                {
                    return bOpen && IsSelected(SelectedContact()) ? EVisibility::Visible : EVisibility::Collapsed;
                })
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this]
                    {
                        return FText::Format(NSLOCTEXT("OpenLegend", "NicknameKnownName", "Known name: {0}"),
                            FText::FromString(Latest.KnownName.IsEmpty() ? TEXT("Unknown") : Latest.KnownName));
                    })]
                + SVerticalBox::Slot().AutoHeight()[
                    SAssignNew(Name, SOpenLegendNicknameField)
                    .ReadOnly_Lambda([this] { return !Name || !Latest.bAvailable; })
                    .OnSave(FSimpleDelegate::CreateLambda([this] { Save(); }))]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this] { return Status; }).AutoWrapText(true)]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Save nickname")))
                        .IsEnabled_Lambda([this] { return CanSave(); })
                        .OnClicked(this, &SOpenLegendNickname::Save)]
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                        .Text(FText::FromString(TEXT("Keep my edit")))
                        .Visibility_Lambda([this] { return HasConflict() ? EVisibility::Visible : EVisibility::Collapsed; })
                        .IsEnabled_Lambda([this] { return !bPending && !bNeedsRead; })
                        .OnClicked_Lambda([this]
                        {
                            Name->RestoreDraft(Latest, Name->DraftText());
                            Status = FText::GetEmpty();
                            return FReply::Handled();
                        })]
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Discard edit")))
                        .IsEnabled_Lambda([this] { return !bPending && !bNeedsRead && Name->HasEdit(); })
                        .OnClicked_Lambda([this]
                        {
                            Name->SetName(Latest);
                            Status = FText::GetEmpty();
                            return FReply::Handled();
                        })]
                    + SHorizontalBox::Slot().AutoWidth()[
                        SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(TEXT("Close")))
                        .OnClicked_Lambda([this] { Close(); return FReply::Handled(); })]]]];
        Session->OnViewChanged.AddSP(this, &SOpenLegendNickname::ViewChanged);
    }

    ~SOpenLegendNickname()
    {
        RetainDraft();
        if (Session.IsValid()) Session->OnViewChanged.RemoveAll(this);
    }

private:
    static bool IsPerson(const FObject& Contact)
    {
        return String(Contact, TEXT("kind")) == TEXT("actor")
            && !String(Contact, TEXT("bodyReference")).IsEmpty();
    }

    bool IsSelected(const FObject& Contact) const
    {
        return IsPerson(Contact) && SameWireText(Subject, String(Contact, TEXT("id")))
            && SameWireText(BodyReference, String(Contact, TEXT("bodyReference")));
    }

    FObject FindPerson(const FObject& View) const
    {
        const auto Current = ReadCut(View);
        if (!Current.bControlling || !Cut.SameOwner(Current) || !IsSelected(SelectedContact()))
            return nullptr;
        for (const auto& Value : Array(View, TEXT("entities")))
        {
            const auto Contact = Record(Value);
            if (IsSelected(Contact)) return Contact;
        }
        return nullptr;
    }

    bool SetLatest(const FObject& View, const FObject& Contact)
    {
        if (!Contact) return false;
        const auto Revision = NumberOr(View, TEXT("revision"), -1);
        if (Revision < LatestViewRevision) return false;
        LatestViewRevision = Revision;
        Latest = FNickname::Read(Object(Contact, TEXT("identity")), TEXT("knownName"), true);
        if (SubmittedName && SameWireText(*SubmittedName, Latest.Text))
        {
            if (SameWireText(Name->Value(), *SubmittedName)) Name->SetName(Latest);
            else Name->RestoreDraft(Latest, Name->DraftText());
            SubmittedName.Reset();
            bNeedsRead = false;
            Status = FText::GetEmpty();
        }
        else if (HasConflict())
        {
            if (!Name->HasEdit() || SameWireText(Name->Value(), Latest.Text)) Name->SetName(Latest);
            else if (SameWireText(Name->CurrentBase().Text, Latest.Text)) Name->RestoreDraft(Latest, Name->DraftText());
        }
        return true;
    }

    FReply Open()
    {
        const auto Contact = SelectedContact();
        if (bOpen && IsSelected(Contact))
        {
            Close();
            return FReply::Handled();
        }
        Close();
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        Cut = ReadCut(View);
        DraftOwner = Session.IsValid() ? Session->GetPrivateDraftOwner() : FString();
        Subject = String(Contact, TEXT("id"));
        BodyReference = String(Contact, TEXT("bodyReference"));
        Cut.History.Split(TEXT(":"), &Generation, nullptr);
        if (!Cut.Scope.IsEmpty() && !Cut.World.IsEmpty() && !Subject.IsEmpty() && !Generation.IsEmpty()
            && SetLatest(View, FindPerson(View)))
        {
            bOpen = true;
            const auto Draft = StaticCastSharedPtr<FNicknameDraft>(Session->LoadPrivateDraft(TEXT("nickname.") + Subject));
            if (Draft && SameWireText(Draft->BodyReference, BodyReference)) Name->RestoreDraft(Draft->Base, Draft->Text);
            if (HasConflict()) ReportConflict();
            Opened();
            Name->Focus();
        }
        return FReply::Handled();
    }

    void Close()
    {
        RetainDraft();
        bOpen = bPending = bNeedsRead = bReadUnavailable = false;
        ++RequestId;
        Cut = {};
        Subject.Reset();
        BodyReference.Reset();
        Generation.Reset();
        Status = FText::GetEmpty();
        Latest = {};
        LatestViewRevision = -1;
        SubmittedName.Reset();
        Name->SetName({});
    }

    void RetainDraft()
    {
        if (!bOpen || !Session.IsValid()) return;
        TSharedPtr<FNicknameDraft> Draft;
        if (Name->HasEdit())
        {
            Draft = MakeShared<FNicknameDraft>();
            Draft->BodyReference = BodyReference;
            Draft->Text = Name->DraftText();
            Draft->Base = Name->CurrentBase();
        }
        Session->RetainPrivateDraft(TEXT("nickname.") + Subject, DraftOwner, MoveTemp(Draft));
    }

    void ViewChanged()
    {
        if (!bOpen) return;
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto Person = FindPerson(View);
        if (!Person)
        {
            Close();
            return;
        }
        const auto Before = Latest;
        if (!SetLatest(View, Person)) return;
        if (bReadUnavailable && !Before.SameEditBase(Latest))
        {
            bNeedsRead = bReadUnavailable = false;
            SubmittedName.Reset();
            Status = FText::GetEmpty();
        }
        if (HasConflict() && !bPending && !bNeedsRead) ReportConflict();
    }

    bool HasConflict() const { return !Name->CurrentBase().SameEditBase(Latest); }
    bool CanSave() const { return bOpen && Name && !bPending && !bNeedsRead && !HasConflict() && Name->HasEdit(); }

    void ReportConflict()
    {
        const auto Current = Latest.Text.IsEmpty() ? FText::FromString(TEXT("No nickname")) : FText::FromString(Latest.Text);
        Status = FText::Format(NSLOCTEXT("OpenLegend", "NicknameConflict", "Current nickname: {0}"), Current);
    }

    void ReadBack()
    {
        auto* Owner = Session.Get();
        if (!Owner || !bOpen || bPending) return;
        if (!FindPerson(Owner->GetView()))
        {
            Close();
            return;
        }
        bNeedsRead = true;
        const uint64 Id = ++RequestId;
        const auto Weak = TWeakPtr<SOpenLegendNickname>(SharedThis(this));
        bPending = Owner->ReadGet(EOpenLegendRead::State, {},
            [Weak, Id](int32 Code, FObject View)
        {
            const auto Self = Weak.Pin();
            if (!Self || Self->RequestId != Id) return;
            Self->bPending = false;
            if (!Self->Session.IsValid() || !Self->FindPerson(Self->Session->GetView()))
            {
                Self->Close();
                return;
            }
            if (Code == 401 || Code == 403)
            {
                Self->Close();
                return;
            }
            if (Code != 200 || !View)
            {
                Self->ReadUnavailable();
                return;
            }
            const auto Person = Self->FindPerson(View);
            if (!Person)
            {
                Self->Close();
                return;
            }
            // A newer stream update can land while the read is in flight.
            Self->SetLatest(View, Person);
            Self->bNeedsRead = false;
            Self->SubmittedName.Reset();
            if (Self->HasConflict()) Self->ReportConflict();
            else Self->Status = FText::GetEmpty();
        }, [Weak, Id] {
            const auto Self = Weak.Pin();
            return Self && Self->bOpen && Self->RequestId == Id;
        });
        if (!bPending) ReadUnavailable();
    }

    void ReadUnavailable()
    {
        Status = FText::FromString(TEXT("The current nickname is unavailable."));
        // A new ordered view can supply the baseline if both reads failed.
        bReadUnavailable = true;
    }

    FReply Save()
    {
        auto* Owner = Session.Get();
        if (!Owner || !CanSave()) return FReply::Handled();
        const auto Person = FindPerson(Owner->GetView());
        if (!Person)
        {
            Close();
            return FReply::Handled();
        }
        SetLatest(Owner->GetView(), Person);
        if (!CanSave()) return FReply::Handled();
        auto Body = MakeShared<FJsonObject>();
        Body->SetStringField(TEXT("worldId"), Cut.World);
        Body->SetStringField(TEXT("generation"), Generation);
        Body->SetStringField(TEXT("subjectId"), Subject);
        Body->SetStringField(TEXT("bodyReference"), BodyReference);
        Body->SetNumberField(TEXT("expectedRevision"), Name->CurrentBase().Revision);
        SubmittedName = Name->Value();
        Body->SetStringField(TEXT("nickname"), *SubmittedName);
        const uint64 Id = ++RequestId;
        bPending = Owner->Send(TEXT("/api/nickname"), Body,
            [Weak = TWeakPtr<SOpenLegendNickname>(SharedThis(this)), Id](int32 Code, FObject Result)
        {
            const auto Self = Weak.Pin();
            if (!Self || Self->RequestId != Id) return;
            Self->bPending = false;
            if (!Self->Session.IsValid() || !Self->FindPerson(Self->Session->GetView()))
            {
                Self->Close();
                return;
            }
            if (Code == 401 || Code == 403)
            {
                Self->Close();
                return;
            }
            bool bAccepted = false;
            if ((Code == 200 && Result && Result->TryGetBoolField(TEXT("ok"), bAccepted) && bAccepted)
                || Code == 0 || Code == 409 || Code >= 500 || !Result || !Result->HasTypedField<EJson::Boolean>(TEXT("ok")))
            {
                if (Self->SubmittedName) Self->ReadBack();
                return;
            }
            Self->SubmittedName.Reset();
            Self->Status = FText::FromString(String(Result, TEXT("message")));
        });
        if (!bPending) SubmittedName.Reset();
        Status = bPending ? FText::GetEmpty() : FText::FromString(TEXT("The nickname couldn’t be sent."));
        return FReply::Handled();
    }

    FNotesCut Cut;
    FNickname Latest;
    FString Subject, BodyReference, Generation;
    double LatestViewRevision = -1;
    uint64 RequestId = 0;
    TWeakObjectPtr<UOpenLegendSession> Session;
    TFunction<FObject()> SelectedContact;
    TFunction<void()> Opened;
    TSharedPtr<SOpenLegendNicknameField> Name;
    FText Status;
    bool bOpen = false, bPending = false, bNeedsRead = false, bReadUnavailable = false;
    TOptional<FString> SubmittedName;
    FString DraftOwner;
};
}

TSharedRef<SWidget> MakeOpenLegendNotes(UOpenLegendSession& Session, TFunction<void()> Opened)
{
    return SNew(SOpenLegendNotes, MoveTemp(Opened)).Session(&Session);
}

TSharedRef<SWidget> MakeOpenLegendNickname(UOpenLegendSession& Session,
    TFunction<OpenLegend::FObject()> SelectedContact, TFunction<void()> Opened)
{
    return SNew(SOpenLegendNickname, MoveTemp(SelectedContact), MoveTemp(Opened)).Session(&Session);
}


bool SetOpenLegendNotesOpen(SWidget& Widget, bool bOpen, bool bPeople)
{
    return static_cast<SOpenLegendNotes&>(Widget).SetOpen(bOpen, bPeople);
}
