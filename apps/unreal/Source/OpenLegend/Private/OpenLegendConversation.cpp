#include "OpenLegendPlayer.h"
#include "Engine/World.h"
#include "OpenLegendArt.h"
#include "OpenLegendMap.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "OpenLegendDisclosure.h"
#include "Widgets/Layout/SScrollBox.h"
#include "OpenLegendScene.h"
#include "Framework/Application/SlateApplication.h"
#include "OpenLegendPreferences.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SMenuAnchor.h"
#include "Widgets/Input/SMultiLineEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SGridPanel.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

namespace
{
// Gildmoss uses three arrangements of the same four controls. Moving the
// slots keeps the focused edit widget and the current draft across resizing.
class SComposerFields final : public SGridPanel
{
public:
    SLATE_BEGIN_ARGS(SComposerFields) {}
        SLATE_NAMED_SLOT(FArguments, Recipient)
        SLATE_NAMED_SLOT(FArguments, Volumes)
        SLATE_NAMED_SLOT(FArguments, Draft)
        SLATE_NAMED_SLOT(FArguments, Submit)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args, double Width)
    {
        SGridPanel::Construct(SGridPanel::FArguments()
            + SGridPanel::Slot(0, 0).Expose(Recipient).VAlign(VAlign_Center)[Args._Recipient.Widget]
            + SGridPanel::Slot(2, 0).Expose(Volumes).VAlign(VAlign_Top)[Args._Volumes.Widget]
            + SGridPanel::Slot(1, 0).Expose(Draft).VAlign(VAlign_Center)[Args._Draft.Widget]
            + SGridPanel::Slot(2, 1).Expose(Submit).HAlign(HAlign_Right).VAlign(VAlign_Bottom)[Args._Submit.Widget]);
        SetCanTick(true); // Static grids turn ticking off, but this grid responds to viewport changes.
        Reflow(Width);
    }

    void Tick(const FGeometry& Geometry, const double, const float) override
    {
        Reflow(Geometry.GetLocalSize().X);
    }

private:
    void Reflow(double Width)
    {
        const int32 ColumnCount = Width > 680 ? 3 : Width > 360 ? 2 : 1;
        if (ColumnCount == CurrentColumns) return;
        CurrentColumns = ColumnCount;
        const bool bWide = ColumnCount == 3;
        const bool bStacked = ColumnCount == 1;
        SetColumnFill(0, bWide ? 0.f : 1.f);
        SetColumnFill(1, bWide ? 1.f : 0.f);
        Recipient->SetRowSpan(bWide ? 2 : 1);
        Recipient->SetPadding(bStacked ? FMargin(0) : FMargin(0, 0, 12, 0));
        Volumes->SetColumn(ColumnCount - 1);
        Volumes->SetRow(bStacked ? 1 : 0);
        Volumes->SetPadding(bWide ? FMargin(0, 0, 0, 8) : bStacked ? FMargin(0, 8, 0, 0) : FMargin(0));
        Draft->SetColumn(bWide ? 1 : 0);
        Draft->SetRow(bWide ? 0 : bStacked ? 2 : 1);
        Draft->SetRowSpan(bWide ? 2 : 1);
        Draft->SetPadding(bWide ? FMargin(0, 0, 12, 0) : FMargin(0, 8, bStacked ? 0 : 12, 0));
        Submit->SetColumn(ColumnCount - 1);
        Submit->SetRow(bStacked ? 3 : 1);
        Submit->SetPadding(bWide ? FMargin(0) : FMargin(0, 8, 0, 0));
    }

    FSlot* Recipient = nullptr;
    FSlot* Volumes = nullptr;
    FSlot* Draft = nullptr;
    FSlot* Submit = nullptr;
    int32 CurrentColumns = 0;
};

TSharedRef<SWidget> UnidentifiedRecipientArt()
{
    return SNew(SBox).WidthOverride(24).HeightOverride(24)
        [SNew(SImage).Image(FMenuStyle::Get().Icon(TEXT("ui-character")))];
}

struct FComposerRecipient
{
    FString Id;
    FString Name;
    FObject Portrait;
    bool bSelected = false;
};

class SComposerRecipients final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SComposerRecipients) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&, TArray<FComposerRecipient> InOptions, FObject InRelease,
        FText SearchLabel, TFunction<void(const FString&)> InChoose)
    {
        Options = MoveTemp(InOptions);
        Release = MoveTemp(InRelease);
        Choose = MoveTemp(InChoose);
        const auto& Style = FMenuStyle::Get();
        ChildSlot[
            SNew(SBox).WidthOverride(250)[SNew(SJadePane).Padding(8)[
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[
                    SNew(SBox).MinDesiredHeight(32)[SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6, 0)[
                            SNew(SBox).WidthOverride(15).HeightOverride(15)[SNew(SImage).Image(Style.Icon(TEXT("ui-search")))]]
                        + SHorizontalBox::Slot().FillWidth(1)[
                            SAssignNew(Search, SEditableTextBox).Style(&Style.Field).HintText(SearchLabel).AccessibleText(SearchLabel)
                                .OnTextChanged_Lambda([this](const FText& Value) { Filter(Value.ToString().TrimStartAndEnd()); })
                                .OnTextCommitted_Lambda([this](const FText&, ETextCommit::Type Reason) {
                                    if (Reason == ETextCommit::OnEnter && VisibleOptions.Num() == 1)
                                        Choose(Options[VisibleOptions[0]].Id);
                                })]]]
                + SVerticalBox::Slot().AutoHeight()[
                    SNew(SBox).MaxDesiredHeight(235)[SAssignNew(Scroller, SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                        .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(5)
                        + SScrollBox::Slot()[SAssignNew(Rows, SVerticalBox)]]]]]];
        Filter({});
    }

    TSharedPtr<SEditableTextBox> SearchBox() const { return Search; }

private:
    void Filter(const FString& Query)
    {
        const auto& Style = FMenuStyle::Get();
        Rows->ClearChildren();
        VisibleOptions.Reset();
        Scroller->ScrollToStart();
        for (int32 Index = 0; Index < Options.Num(); ++Index)
        {
            const auto& Option = Options[Index];
            if (!Query.IsEmpty() && !Option.Name.Contains(Query, ESearchCase::IgnoreCase)) continue;
            VisibleOptions.Add(Index);
            const FText Name = FText::FromString(Option.Name);
            const auto Portrait = Option.Portrait ? MakePlayerPortrait(Option.Portrait, Release, 24) : UnidentifiedRecipientArt();
            const auto Button = SNew(SMenuToggleButton).ButtonStyle(&Style.MenuRow).ContentPadding(FMargin(6, 4))
                .HAlign(HAlign_Fill).VAlign(VAlign_Center).AccessibleText(Name)
                .OnClicked_Lambda([this, Index] { Choose(Options[Index].Id); return FReply::Handled(); })[
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[
                        SNew(SBox).WidthOverride(24).HeightOverride(24)[Portrait]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                        SNew(STextBlock).TextStyle(&Style.ControlLabel).Text(Name).AutoWrapText(true)]];
            Button->SetAppearPressed(Option.bSelected);
            Rows->AddSlot().AutoHeight()[SNew(SBox).MinDesiredHeight(32)[Button]];
        }
        if (VisibleOptions.IsEmpty())
            Rows->AddSlot().AutoHeight().Padding(6, 8)[SNew(STextBlock).Font(Style.Body(10)).ColorAndOpacity(Style.Muted)
                .Text(FText::FromString(TEXT("No matches")))];
    }

    TArray<FComposerRecipient> Options;
    TArray<int32> VisibleOptions;
    FObject Release;
    TFunction<void(const FString&)> Choose;
    TSharedPtr<SEditableTextBox> Search;
    TSharedPtr<SScrollBox> Scroller;
    TSharedPtr<SVerticalBox> Rows;
};

}

FString AOpenLegendPlayer::ComposerDraftKey() const
{
    return TEXT("composer.") + FString::FromInt(static_cast<int32>(ComposerMode)) + TEXT("|") + DraftTarget;
}

namespace
{
FString DraftRequestId(const FObject& Receipt)
{
    FString Id = String(Receipt, TEXT("commandId"));
    return Id.IsEmpty() ? String(Receipt, TEXT("requestId")) : MoveTemp(Id);
}
}

TSharedPtr<AOpenLegendPlayer::FComposerDraft> AOpenLegendPlayer::CaptureComposerDraft()
{
    if (!CurrentComposerDraft && Composer && !Composer->GetText().IsEmpty())
        CurrentComposerDraft = MakeShared<FComposerDraft>(Composer->GetText());
    return CurrentComposerDraft;
}

void AOpenLegendPlayer::ShowComposerDraft(const TSharedPtr<FComposerDraft>& Draft)
{
    Composer->SetText(Draft ? Draft->Text : FText::GetEmpty());
    CurrentComposerDraft = Draft;
}

void AOpenLegendPlayer::SaveComposerDraft()
{
    if (auto* SessionOwner = Session(); SessionOwner && Composer && bComposerOpen && !bUnaddressedSpeechDraft)
        SessionOwner->RetainPrivateDraft(ComposerDraftKey(), ComposerOwner, CaptureComposerDraft());
}

void AOpenLegendPlayer::RememberSubmittedDraft()
{
    if (auto* SessionOwner = Session(); SessionOwner && bComposerOpen && !bUnaddressedSpeechDraft)
    {
        auto Draft = MakeShared<FSubmittedComposerDraft>();
        Draft->Key = ComposerDraftKey();
        Draft->RequestId = DraftRequestId(Receipt);
        Draft->Draft = CaptureComposerDraft();
        SessionOwner->RetainPrivateDraft(Draft->Key, ComposerOwner, Draft->Draft);
        SessionOwner->RetainPrivateDraft(TEXT("composer.submitted"), ComposerOwner, MoveTemp(Draft));
    }
}

void AOpenLegendPlayer::SettleSubmittedDraft(bool bAccepted)
{
    auto* SessionOwner = Session();
    const auto Submitted = SessionOwner ? StaticCastSharedPtr<FSubmittedComposerDraft>(
        SessionOwner->LoadPrivateDraft(TEXT("composer.submitted"))) : nullptr;
    if (!Submitted || !SameWireText(Submitted->RequestId, DraftRequestId(Receipt))) return;
    SessionOwner->RetainPrivateDraft(TEXT("composer.submitted"), SessionOwner->GetPrivateDraftOwner(), nullptr);
    if (!Submitted->Draft) return;
    if (!bAccepted)
    {
        // A late refusal cannot invalidate another draft's disclosure review.
        if (bComposerOpen && CurrentComposerDraft == Submitted->Draft) ScheduleSpeechPreview();
        return;
    }
    // The snapshot survives closing the editor. A later edit gets its own identity,
    // including when the player happens to type the same words again.
    if (SessionOwner->LoadPrivateDraft(Submitted->Key) == Submitted->Draft)
        SessionOwner->RetainPrivateDraft(Submitted->Key, SessionOwner->GetPrivateDraftOwner(), nullptr);
    if (SuspendedSpeechDraft && SuspendedSpeechDraft->Draft == Submitted->Draft)
        SuspendedSpeechDraft.Reset();
    if (Composer && CurrentComposerDraft == Submitted->Draft)
    {
        bUnaddressedSpeechDraft = false;
        ShowComposerDraft(nullptr);
    }
}

void AOpenLegendPlayer::ClearSpeechPreview()
{
    ++MapDraft;
    GetWorldTimerManager().ClearTimer(MapPreviewTimer);
    MapProof.Reset();
    if (AreaChoices) AreaChoices->ClearChildren();
    MapPreviewNotice.Reset();
    bSendAfterPreview = false;
}

void AOpenLegendPlayer::ScheduleSpeechPreview()
{
    ClearSpeechPreview();
    if (!bComposerOpen || !Composer || ComposerMode != EComposerMode::Speak ||
        Composer->GetText().IsEmptyOrWhitespace()) return;
    MapPreviewNotice = TEXT("Checking which areas your words will reveal…");
    GetWorldTimerManager().SetTimer(MapPreviewTimer, this, &AOpenLegendPlayer::ReadSpeechPreview, .25f, false);
}

void AOpenLegendPlayer::ReadSpeechPreview()
{
    auto* SessionOwner = Session();
    if (!SessionOwner || !bComposerOpen || !Composer || ComposerMode != EComposerMode::Speak || MapReading) return;
    const FString Text = Composer->GetText().ToString().TrimStartAndEnd();
    if (Text.IsEmpty()) return;
    const auto Draft = MakeShared<FJsonObject>();
    Draft->SetStringField(TEXT("text"), Text);
    Draft->SetStringField(TEXT("volume"), SpeechVolume);
    if (!DraftTarget.IsEmpty()) Draft->SetStringField(TEXT("targetId"), DraftTarget);
    Draft->SetBoolField(TEXT("reply"), bReply);
    if (!MapClarifications.IsEmpty()) Draft->SetArrayField(TEXT("mapChoices"),MapClarifications);
    const auto Failure = TEXT("Could not check directions. Try sending again.");
    MapReading = ++MapDraft;
    if (!SessionOwner->Read(EOpenLegendRead::SpeechPreview, Draft,
        [Weak=TWeakObjectPtr(this), Request=MapReading, Draft, Failure](int32 Code, FObject Reply)
        {
            auto* Self = Weak.Get();
            if (!Self || Self->MapReading != Request) return;
            Self->MapReading = 0;
            if (!Self->bComposerOpen || !Self->Composer) return;
            if (Self->MapDraft != Request || !SameWireText(Self->DraftTarget, String(Draft, TEXT("targetId"))) ||
                Self->bReply != Bool(Draft,TEXT("reply")) || Self->SpeechVolume != String(Draft,TEXT("volume")) ||
                !SameWireText(String(Draft,TEXT("text")),Self->Composer->GetText().ToString().TrimStartAndEnd()))
            {
                if (!Self->GetWorldTimerManager().IsTimerActive(Self->MapPreviewTimer)) Self->ReadSpeechPreview();
                return;
            }
            const bool bContinue = Self->bSendAfterPreview;
            Self->bSendAfterPreview = false;
            Self->MapProof = Code == 200 ? String(Reply,TEXT("proof")) : FString();
            if (Self->MapProof.IsEmpty())
            {
                Self->MapPreviewNotice = Failure;
                if (!Self->MapClarifications.IsEmpty())
                {
                    Self->MapClarifications.Reset();
                    Self->MapPreviewNotice = TEXT("Check the words and area again. Your area choices have been cleared.");
                }
                return;
            }
            Self->MapPreviewNotice = MapDisclosurePreview(Reply);
            Self->ShowAreaChoices(Reply);
            if (bContinue && Self->MapPreviewNotice.IsEmpty()) Self->Say();
        }))
    {
        MapReading = 0;
        bSendAfterPreview = false;
        MapPreviewNotice = Failure;
    }
}

void AOpenLegendPlayer::SetAreaChoice(int32 From, int32 To, const FObject& Key, bool bPointed)
{
    MapClarifications.RemoveAll([From](const auto& V){return NumberOr(Record(V),TEXT("start"),-1)==From;});
    if (Key)
    {
        auto Entry = MakeShared<FJsonObject>();
        Entry->SetNumberField(TEXT("start"),From);
        Entry->SetNumberField(TEXT("end"),To);
        Entry->SetObjectField(TEXT("key"),MakeShared<FJsonObject>(*Key));
        Entry->SetBoolField(TEXT("pointed"),bPointed);
        MapClarifications.Add(MakeShared<FJsonValueObject>(Entry));
        MapClarifications.Sort([](const auto& A,const auto& B){
            return NumberOr(Record(A),TEXT("start"),0)<NumberOr(Record(B),TEXT("start"),0);
        });
    }
    ScheduleSpeechPreview();
}

void AOpenLegendPlayer::ShowAreaChoices(const FObject& Preview)
{
    if (!AreaChoices || !Composer) return;
    AreaChoices->ClearChildren();
    const auto Text = Composer->GetText().ToString().TrimStartAndEnd();
    for (const auto& Item : Array(Preview,TEXT("options")))
    {
        const auto Option = Record(Item);
        const int32 From = int32(NumberOr(Option,TEXT("start"),0));
        const int32 To = int32(NumberOr(Option,TEXT("end"),0));
        auto Buttons = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4));
        auto Choose = [this,From,To](const FObject& Key)
        {
            SetAreaChoice(From, To, Key, false);
            return FReply::Handled();
        };
        for (const auto& Value : Array(Option,TEXT("keys")))
        {
            const auto Key = Value->AsObject();
            if (!Key) continue;
            Buttons->AddSlot()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Quiet)
                .Text(FText::FromString(AreaLabel(Key))).OnClicked_Lambda([Choose,Key]{return Choose(Key);})];
        }
        Buttons->AddSlot()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Quiet)
            .Text(FText::FromString(TEXT("Leave unclear"))).OnClicked_Lambda([Choose]{return Choose(nullptr);})];
        AreaChoices->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label)
            .Text(FText::FromString(TEXT("Which area do you mean by “")+Text.Mid(From,To-From)+TEXT("”?"))).AutoWrapText(true)];
        AreaChoices->AddSlot().AutoHeight()[Buttons];
    }
    const auto& Style = FMenuStyle::Get();
    auto Picker = SNew(SOpenLegendMap);
    auto Phrase = SNew(SEditableTextBox).Style(&Style.Field)
        .HintText(FText::FromString(TEXT("Copy the words that describe this area")));
    auto Controls = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4));
    for (const auto& Item : Array(Preview, TEXT("mentions")))
    {
        const auto Report = Record(Item);
        const int32 From = int32(NumberOr(Report, TEXT("start"), 0));
        const int32 To = int32(NumberOr(Report, TEXT("end"), 0));
        Controls->AddSlot()[SNew(SButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.Label)
            .Text(FText::FromString(TEXT("Show “") + Text.Mid(From,To-From) + TEXT("”")))
            .OnClicked_Lambda([Picker,Report] { Picker->FocusReport(Report); return FReply::Handled(); })];
    }
    for (const auto& Item : MapClarifications)
    {
        const auto Entry = Record(Item);
        if (!Bool(Entry, TEXT("pointed"))) continue;
        const int32 From = int32(NumberOr(Entry, TEXT("start"), 0));
        const int32 To = int32(NumberOr(Entry, TEXT("end"), 0));
        Controls->AddSlot()[SNew(SButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.Label)
            .Text(FText::FromString(TEXT("Remove “") + Text.Mid(From,To-From) + TEXT("”")))
            .OnClicked_Lambda([this,From,To] { SetAreaChoice(From,To,nullptr,true); return FReply::Handled(); })];
    }
    for (int32 Step : {-1, 1})
        Controls->AddSlot()[SNew(SButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.Label)
            .Text(FText::FromString(Step<0 ? TEXT("Previous area") : TEXT("Next area")))
            .OnClicked_Lambda([Picker, Step] { Picker->StepPlot(Step); return FReply::Handled(); })];
    Controls->AddSlot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
        .Text(FText::FromString(TEXT("Point out this area")))
        .IsEnabled_Lambda([Picker,Phrase] { return Picker->SelectedPlotKey() && !Phrase->GetText().IsEmptyOrWhitespace(); })
        .OnClicked_Lambda([this,Picker,Phrase,Text,Preview] {
            const auto Words = Phrase->GetText().ToString().TrimStartAndEnd();
            const int32 From = Text.Find(Words, ESearchCase::CaseSensitive);
            const int32 To = From + Words.Len();
            if (From < 0 || Words.IsEmpty() || Text.Find(Words, ESearchCase::CaseSensitive, ESearchDir::FromEnd) != From)
            {
                MapPreviewNotice = MapDisclosurePreview(Preview) + TEXT(" Choose a phrase that appears exactly once in your message.");
                return FReply::Handled();
            }
            for (const auto* Field : {TEXT("mentions"),TEXT("options")})
                for (const auto& Item : Array(Preview,Field))
                    if (NumberOr(Record(Item),TEXT("end"),0) > From && NumberOr(Record(Item),TEXT("start"),0) < To)
                    {
                        MapPreviewNotice = MapDisclosurePreview(Preview) + TEXT(" These words already refer to a place. Choose a different phrase.");
                        return FReply::Handled();
                    }
            SetAreaChoice(From, To, Picker->SelectedPlotKey(), true);
            return FReply::Handled();
        })];
    AreaChoices->AddSlot().AutoHeight()[SNew(SMenuDisclosure).InitiallyCollapsed(true)
        .OnAreaExpansionChanged_Lambda([this, Picker](bool bOpen) {
            if (bOpen && Session()) Picker->SetView(Session()->GetView(),Session());
            else Picker->ResetView();
        })
        .HeaderContent()[SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Describe an area on your map")))]
        .BodyContent()[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[SNew(SBox).HeightOverride(180)[Picker]]
            + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label)
                .Text_Lambda([Picker]{ return FText::FromString(Picker->InspectPlot()); })]
            + SVerticalBox::Slot().AutoHeight()[Phrase]
            + SVerticalBox::Slot().AutoHeight()[Controls]]];
}

void AOpenLegendPlayer::CloseWorldComposer()
{
    MapReading = 0;
    SaveComposerDraft();
    ClearSpeechPreview();
    MapClarifications.Reset();
    bComposerOpen = false;
    ++ActiveReplyRequest;
    bActiveRepliesLoading = false;
    ClearSelection();
    if (FSlateApplication::IsInitialized()) FSlateApplication::Get().SetAllUserFocusToGameViewport();
}

void AOpenLegendPlayer::SetComposerPortraitContact(const FString& Contact, const FObject& View)
{
    ComposerPortraitContact = Contact;
    if (Contact.IsEmpty() && !DraftTarget.IsEmpty() && ComposerMode == EComposerMode::Speak)
    {
        // A remembered addressee may have a separate visible contact. Find
        // that contact only when the player chooses a recipient or restores a draft.
        for (const auto& Entry : Array(View, TEXT("entities")))
        {
            const auto Row = Record(Entry);
            if (SameWireText(String(Row, TEXT("communicationReference")), DraftTarget))
            {
                ComposerPortraitContact = String(Row, TEXT("id"));
                break;
            }
        }
    }
    RefreshComposerPortrait(View);
}

void AOpenLegendPlayer::RefreshComposerPortrait(const FObject& View)
{
    if (!ComposerPortrait || (ComposerPortraitContact.IsEmpty() && LastComposerPortraitPath.IsEmpty())) return;
    const auto Contact = bComposerOpen && !bUnaddressedSpeechDraft && !DraftTarget.IsEmpty() && Scene
        ? Scene->CurrentContact(ComposerPortraitContact) : nullptr;
    const bool bMatchesRecipient = SameWireText(ComposerPortraitContact, DraftTarget)
        || SameWireText(String(Contact, TEXT("communicationReference")), DraftTarget);
    const auto Portrait = bMatchesRecipient ? Object(Contact, TEXT("portrait")) : nullptr;
    const auto Release = Object(View, TEXT("presentationRelease"));
    if (Portrait && Portrait == LastComposerPortrait.Pin() && Release == LastComposerRelease.Pin()) return;
    LastComposerPortrait = Portrait;
    LastComposerRelease = Release;
    const FString Path = InstalledIllustrationPath(String(Portrait, TEXT("path")), Release);
    if (SameWireText(Path, LastComposerPortraitPath)) return;
    LastComposerPortraitPath = Path;
    ComposerPortrait->SetContent(Path.IsEmpty() ? UnidentifiedRecipientArt() : MakePlayerPortrait(Portrait, Release, 48));
}

void AOpenLegendPlayer::OpenComposer(const FString& Contact)
{
    OpenWorldComposer(false, Contact);
}

void AOpenLegendPlayer::OpenWorldComposer(bool bAct, const FString& Contact)
{
    BeginWorldComposer(bAct ? EComposerMode::Act : EComposerMode::Speak, Contact);
}

void AOpenLegendPlayer::OpenTypedAction(const FString& Contact)
{
    BeginWorldComposer(EComposerMode::Describe, Contact);
}

bool AOpenLegendPlayer::ComposerSubject(EComposerMode Mode, const FString& Id, FString& Label) const
{
    Label.Reset();
    if (Id.IsEmpty()) return true;
    if (const auto Contact=Scene ? Scene->CurrentContact(Id) : nullptr)
    {
        if (Mode==EComposerMode::Speak && !Contact->HasField(TEXT("canTalk"))) return false;
        Label=String(Contact,TEXT("name"));
        return true;
    }
    if (Mode==EComposerMode::Speak && Session())
    {
        for (const auto& Entry : Array(Session()->GetView(),TEXT("communicationReferences")))
        {
            const auto Reference=Record(Entry);
            if (SameWireText(String(Reference,TEXT("id")),Id)) { Label=String(Reference,TEXT("label")); return true; }
        }
    }
    return false;
}

TSharedRef<SWidget> AOpenLegendPlayer::ComposerSubjects()
{
    const bool bSpeak = ComposerMode == EComposerMode::Speak;
    const auto View = Session() ? Session()->GetView() : nullptr;
    const auto Release = Object(View, TEXT("presentationRelease"));
    const auto& Entities = Array(View, TEXT("entities"));
    TWireStringMap<FObject> VisiblePortraits;
    if (bSpeak)
        for (const auto& Entry : Entities)
        {
            const auto Entity = Record(Entry);
            const auto Portrait = Object(Entity, TEXT("portrait"));
            const FString Reference = String(Entity, TEXT("communicationReference"));
            if (Portrait && !Reference.IsEmpty()) VisiblePortraits.Add(Reference, Portrait);
        }
    TArray<FComposerRecipient> Options;
    Options.Add({{}, bSpeak ? TEXT("Anyone who can hear") : TEXT("No target"), {}, DraftTarget.IsEmpty() && !bUnaddressedSpeechDraft});
    for (const auto& Entry : bSpeak ? Array(View, TEXT("communicationReferences")) : Entities)
    {
        const auto Row = Record(Entry);
        const FString Id = String(Row, TEXT("id"));
        const FString Name = String(Row, bSpeak ? TEXT("label") : TEXT("name"));
        if (Id.IsEmpty() || Name.IsEmpty() || (!bSpeak && (!Scene || !Scene->CurrentContact(Id)))) continue;
        auto Portrait = bSpeak ? VisiblePortraits.FindRef(Id) : Object(Row, TEXT("portrait"));
        if (InstalledIllustrationPath(String(Portrait, TEXT("path")), Release).IsEmpty()) Portrait.Reset();
        Options.Add({Id, Name, MoveTemp(Portrait), SameWireText(DraftTarget, Id) && !bUnaddressedSpeechDraft});
    }
    return SNew(SComposerRecipients, MoveTemp(Options), Release,
        FText::FromString(bSpeak ? TEXT("Find a listener…") : TEXT("Find a target…")),
        [this](const FString& Id) {
            const FString Chosen = Id;
            FSlateApplication::Get().DismissAllMenus();
            BeginWorldComposer(ComposerMode, Chosen);
        });
}

void AOpenLegendPlayer::RefreshAppeals()
{
    if (!AppealChoices) return;
    AppealChoices->ClearChildren();
    if (!bComposerOpen || ComposerMode!=EComposerMode::Speak || !DraftTarget.IsEmpty()) return;
    for (const auto& Entry : Array(SpeechAvailability,TEXT("publicAppeals")))
    {
        const auto Appeal=Record(Entry);
        const auto Id=String(Appeal,TEXT("id")), Line=String(Appeal,TEXT("text"));
        if (Id.IsEmpty() || Line.IsEmpty()) continue;
        AppealChoices->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
            .TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(String(Appeal,TEXT("label"))))
            .OnClicked_Lambda([this,Id,Line] {
                if (bMaySpeak && Composer) {
                    Composer->SetText(FText::FromString(Line)); PublicAppeal=Id; AppealWords=Line;
                    FSlateApplication::Get().SetKeyboardFocus(Composer);
                }
                return FReply::Handled();
            })];
    }
}

void AOpenLegendPlayer::BeginWorldComposer(EComposerMode Mode, FString Contact)
{
    if (!Session() || !Composer || !Steering.CanControl()) return;
    FString Label;
    if (!ComposerSubject(Mode,Contact,Label)) return;
    const auto Body=Scene ? Scene->CurrentContact(Contact) : nullptr;
    if (Mode==EComposerMode::Speak && Body && !Bool(Body,TEXT("canTalk"))) return;
    const FString Reference=Mode==EComposerMode::Speak ? String(Body,TEXT("communicationReference")) : FString();
    FString Recipient=Contact, RememberedLabel;
    if (!Reference.IsEmpty() && ComposerSubject(Mode,Reference,RememberedLabel)) { Recipient=Reference; Label=RememberedLabel; }
    // Closing the menu can restore a suspended draft and change Target. Keep
    // the chosen contact by value and transfer any unaddressed words afterwards.
    if (!ShowMenu(EOpenLegendMenuPage::Closed)) return;
    const auto Unaddressed = bComposerOpen && bUnaddressedSpeechDraft && Mode == ComposerMode ? CaptureComposerDraft() : nullptr;
    SaveComposerDraft();
    // A changing contact must not let an old action catalogue clear this composer.
    // The old draft has already been saved under its original subject.
    ClearSelection();
    ComposerMode = Mode;
    DraftTarget = Recipient;
    Target = Body && SameWireText(Recipient,Contact) ? Contact : FString();
    TargetName = Label;
    TargetRevision = String(Body, TEXT("contextActionRevision"));
    bComposerOpen = true;
    bUnaddressedSpeechDraft = false;
    ComposerOwner = Session()->GetPrivateDraftOwner();
    SetComposerPortraitContact(Body ? Contact : FString(), Session()->GetView());
    ShowComposerDraft(Unaddressed ? MakeShared<FComposerDraft>(Unaddressed->Text) : StaticCastSharedPtr<FComposerDraft>(
        Session()->LoadPrivateDraft(ComposerDraftKey())));
    ReadSpeechAvailability();
    if (ShowsReplyHistory()) ReadActiveReplies();
    FSlateApplication::Get().SetKeyboardFocus(Composer);
}

void AOpenLegendPlayer::SubmitTypedWords(const FString& Words)
{
    const auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    ExpireReceipt();
    if (!View || !CanSubmitWords()) return;
    const bool bExpression = ComposerMode == EComposerMode::Act;
    auto Request = MakeShared<FJsonObject>();
    Request->SetStringField(TEXT("requestId"), FGuid::NewGuid().ToString(EGuidFormats::Digits));
    Request->SetStringField(TEXT("text"), Words);
    if (!DraftTarget.IsEmpty()) Request->SetStringField(TEXT("targetId"), DraftTarget);
    if (!bExpression) Request->SetStringField(TEXT("mode"), TEXT("enqueue"));
    ReceiptRoute = TEXT("/api/action-attempt/receipt");
    Receipt = MakeShared<FJsonObject>(*Request);
    Receipt->SetStringField(TEXT("mode"), TEXT("enqueue"));
    Receipt->SetStringField(TEXT("timeline"), String(View, TEXT("saveTimeline")));
    if (bExpression) Receipt->SetBoolField(TEXT("expression"), true);
    SubmitRetainedRequest(View, bExpression ? TEXT("/api/expression") : TEXT("/api/action-attempt"), MoveTemp(Request), true);
}

void AOpenLegendPlayer::RestoreSpeechVolume()
{
    const FString Saved = OpenLegendPreferences::String(TEXT("Input.SpeechVolume"));
    if (Saved == TEXT("normal") || Saved == TEXT("whisper") || Saved == TEXT("shout")) SpeechVolume = Saved;
}

TSharedRef<SWidget> AOpenLegendPlayer::BuildWorldComposer(TFunction<FVector2D()> AvailableSpace)
{
    const auto& Style = FMenuStyle::Get();
    RestoreSpeechVolume();
    const auto SubmitText = [this]() -> FText
    {
        return FText::FromString(ComposerMode == EComposerMode::Speak ? TEXT("Say") :
            ComposerMode == EComposerMode::Act ? TEXT("Act") : TEXT("Attempt action"));
    };
    auto Volumes = SNew(SHorizontalBox).Visibility_Lambda([this] {
        return ComposerMode == EComposerMode::Speak ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
    });
    for (const TCHAR* Volume : {TEXT("whisper"),TEXT("normal"),TEXT("shout")})
    {
        const FString Id(Volume);
        FString Label(Id); Label[0] = FChar::ToUpper(Label[0]);
        const FText Name = FText::FromString(Label);
        const FString Icon = TEXT("speech-") + Id;
        const auto* Silver = Style.Icon(*Icon);
        const auto* Gold = Style.Icon(*Icon, true);
        auto Button = SNew(SMenuToggleButton).ButtonStyle(&Style.Tile).ContentPadding(0)
            .HAlign(HAlign_Center).VAlign(VAlign_Center).AccessibleText(Name).ToolTip(MakeJadeToolTip(Name))
            .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
            .OnClicked_Lambda([this,Id] {
                SpeechVolume = Id;
                ScheduleSpeechPreview();
                OpenLegendPreferences::Set(TEXT("Input.SpeechVolume"), Id);
                return FReply::Handled();
            })[SNew(SBox).WidthOverride(16).HeightOverride(16)[
                SNew(SImage).Image_Lambda([this, Id, Silver, Gold] { return SpeechVolume == Id ? Gold : Silver; })]];
        Button->SetAppearPressed(TAttribute<bool>::CreateLambda([this, Id] { return SpeechVolume == Id; }));
        Volumes->AddSlot().AutoWidth().Padding(Id == TEXT("shout") ? 0 : 4, 0, 0, 0)[
            SNew(SBox).WidthOverride(28).HeightOverride(28)[Button]];
    }

    const auto RecipientLabel = [this] {
        if (bUnaddressedSpeechDraft) return FText::FromString(ComposerMode == EComposerMode::Speak
            ? TEXT("Choose a listener…") : TEXT("Choose a target…"));
        if (!TargetName.IsEmpty()) return FText::FromString(TargetName);
        return FText::FromString(ComposerMode == EComposerMode::Speak ? TEXT("Anyone who can hear") : TEXT("No target"));
    };
    const auto Search = MakeShared<TWeakPtr<SEditableTextBox>>();
    const auto RecipientAnchor = SNew(SMenuAnchor).Placement(MenuPlacement_AboveAnchor)
        .Method(EPopupMethod::UseCurrentWindow).ShowMenuBackground(false)
        .OnGetMenuContent_Lambda([this, Search] {
            const auto Options = ComposerSubjects();
            *Search = StaticCastSharedRef<SComposerRecipients>(Options)->SearchBox();
            return Options;
        });
    const TWeakPtr<SMenuAnchor> WeakRecipient = RecipientAnchor;
    const auto RecipientTooltip = MakeJadeToolTip(TAttribute<FText>::CreateLambda(RecipientLabel));
    const auto RecipientButton = SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(FMargin(4, 2))
        .HAlign(HAlign_Fill).VAlign(VAlign_Center).AccessibleText_Lambda(RecipientLabel)
        .ToolTip_Lambda([WeakRecipient, RecipientTooltip]() -> TSharedPtr<IToolTip> {
            const auto Anchor = WeakRecipient.Pin();
            if (Anchor && Anchor->IsOpen()) return nullptr;
            return RecipientTooltip;
        })
        .OnClicked_Lambda([WeakRecipient, Search] {
            if (const auto Anchor = WeakRecipient.Pin(); Anchor && Anchor->ShouldOpenDueToClick())
            {
                Anchor->SetIsOpen(true, false);
                if (const auto Field = Search->Pin(); Anchor->IsOpen() && Field)
                    return FReply::Handled().SetUserFocus(Field.ToSharedRef());
            }
            return FReply::Handled();
        })[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)[
                SAssignNew(ComposerPortrait, SBox).WidthOverride(48).HeightOverride(48)
                    .HAlign(HAlign_Center).VAlign(VAlign_Center)[UnidentifiedRecipientArt()]]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                SNew(SBox).MaxDesiredHeight(41).VAlign(VAlign_Fill).Clipping(EWidgetClipping::ClipToBounds)[
                    SNew(STextBlock).Font(Style.Title(12)).ColorAndOpacity(Style.Ink)
                        .Text_Lambda(RecipientLabel).AutoWrapText(true).OverflowPolicy(ETextOverflowPolicy::Ellipsis)]]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(5, 0, 2, 0)[
                SNew(SBox).WidthOverride(12).HeightOverride(12)[SNew(SImage).Image(&Style.Combo.ComboButtonStyle.DownArrowImage)]]];
    RecipientAnchor->SetContent(RecipientButton);
    const auto Recipient = SNew(SBox).WidthOverride(200).HeightOverride(64)
        .Visibility_Lambda([this] { return ComposerMode == EComposerMode::Describe ? EVisibility::Collapsed : EVisibility::Visible; })[
            SNew(SBorder).BorderImage(&Style.Well).Padding(0)[RecipientAnchor]];
    const auto Draft = SNew(SBox).MinDesiredHeight(64).MaxDesiredHeight(140)[
        SAssignNew(Composer, SMultiLineEditableTextBox).Style(&Style.Field).AutoWrapText(true)
            .ModiferKeyForNewLine(EModifierKey::Shift)
            .HintText_Lambda([this] { return FText::FromString(ComposerMode == EComposerMode::Speak
                ? TEXT("Say something…") : TEXT("Describe your action…")); })
            .OnTextChanged_Lambda([this](const FText& Value) {
                CurrentComposerDraft.Reset();
                MapClarifications.Reset();
                ScheduleSpeechPreview();
                if (!SameWireText(Value.ToString(), AppealWords)) { PublicAppeal.Reset(); AppealWords.Reset(); }
            })
            .OnKeyDownHandler(FOnKeyDown::CreateWeakLambda(this, [this](const FGeometry&, const FKeyEvent& Event)
            {
                if (Event.GetKey() != EKeys::Escape) return FReply::Unhandled();
                CloseWorldComposer();
                return FReply::Handled();
            }))
            .ClearKeyboardFocusOnCommit(false).OnTextCommitted_Lambda([this](const FText&, ETextCommit::Type Reason)
            { if (Reason == ETextCommit::OnEnter) Say(); })];
    const auto Submit = SNew(SBox).MinDesiredWidth(92).HeightOverride(28)[
        SNew(SMenuToggleButton).ButtonStyle(&Style.Primary).ContentPadding(FMargin(6, 0))
            .HAlign(HAlign_Center).VAlign(VAlign_Center).AccessibleText_Lambda(SubmitText)
            .IsEnabled_Lambda([this] {
                return CanSubmitWords() && bMaySpeak && !bUnaddressedSpeechDraft && Composer && !Composer->GetText().IsEmptyOrWhitespace();
            })
            .OnClicked_Lambda([this] { Say(); return FReply::Handled(); })[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 5, 0)[
                    SNew(SBox).WidthOverride(15).HeightOverride(15)[SNew(SImage)
                        .ColorAndOpacity(FSlateColor::UseForeground())
                        .Image_Lambda([this] { return FMenuStyle::Get().Icon(ComposerMode == EComposerMode::Speak
                            ? TEXT("ui-speech") : TEXT("ui-act")); })]]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                    SNew(STextBlock).TextStyle(&Style.Label).Text_Lambda(SubmitText)]]];

    const auto ReplyHistory = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Text_Lambda([this] { return RecentReplyStatus; })]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 4)[SNew(STextBlock).TextStyle(&Style.Label)
            .Text(FText::FromString(TEXT("Active replies")))]
        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Text_Lambda([this] { return ActiveReplyStatus; })]
        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Text_Lambda([this] { return ActiveReplyNotice; })
            .Visibility_Lambda([this] { return ActiveReplyNotice.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible; })]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 4)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label)
                .Text(FText::FromString(TEXT("More active replies")))
                .Visibility_Lambda([this] { return ActiveReplyNext ? EVisibility::Visible : EVisibility::Collapsed; })
                .IsEnabled_Lambda([this] { return !bActiveRepliesLoading; })
                .OnClicked_Lambda([this] { ReadActiveReplies(true); return FReply::Handled(); })]];
    const auto Width = [AvailableSpace] { return FMath::Clamp(AvailableSpace().X - 48., 1., 986.); };
    constexpr float FocusClearance = 6.f;
    const auto Contents = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SComposerFields, Width() - 24.)
            .Recipient()[Recipient].Volumes()[Volumes].Draft()[Draft].Submit()[Submit]]
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(AreaChoices,SVerticalBox)]
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(AppealChoices,SVerticalBox).Visibility_Lambda([this] {
            return Composer && Composer->GetText().IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed;
        })]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Text_Lambda([this]{return FText::FromString(MapPreviewNotice);})
            .Visibility_Lambda([this]{return MapPreviewNotice.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;})]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Text_Lambda([this]{return FText::FromString(ComposerReason);})
            .Visibility_Lambda([this]{return ComposerReason.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;})]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[SNew(SMenuDisclosure).InitiallyCollapsed(true)
            .Visibility_Lambda([this] { return ComposerMode == EComposerMode::Speak
                ? EVisibility::Visible : EVisibility::Collapsed; })
            .OnAreaExpansionChanged_Lambda([this](bool bOpen) {
                bReplyHistoryOpen = bOpen;
                if (ShowsReplyHistory()) ReadActiveReplies();
                else
                {
                    ++ActiveReplyRequest;
                    bActiveRepliesLoading = false;
                }
            })
            .HeaderContent()[SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Recent replies")))]
            .BodyContent()[SNew(SBox).MaxDesiredHeight(160)[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                .ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                + SScrollBox::Slot()[ReplyHistory]]]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[SNew(SWrapBox).UseAllottedSize(true)
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Intelligence & allowance")))
                .Visibility_Lambda([this] {
                    return String(SpeechAvailability, TEXT("code")) == TEXT("ai-unavailable") ? EVisibility::Visible : EVisibility::Collapsed;
                })
                .OnClicked_Lambda([this] { ShowMenu(EOpenLegendMenuPage::Allowance); return FReply::Handled(); })]
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Cancel reply")))
                .Visibility_Lambda([this]{return PendingJob.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;})
                .OnClicked_Lambda([this]{CancelConversation();return FReply::Handled();})]
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Retry reply")))
                .Visibility_Lambda([this]{return CanRetryConversation() ? EVisibility::Visible : EVisibility::Collapsed;})
                .OnClicked_Lambda([this]{RetryConversation();return FReply::Handled();})]];
    const FText CloseLabel = FText::FromString(TEXT("Close text bar"));
    return SNew(SBox).WidthOverride_Lambda([Width] { return FOptionalSize(Width()); }).Visibility_Lambda([this] {
        return bComposerOpen && MenuPage == EOpenLegendMenuPage::Closed && Steering.CanControl()
            ? EVisibility::Visible : EVisibility::Collapsed;
    })[SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 4)[
            SNew(SBox).WidthOverride(28).HeightOverride(28)[SNew(SButton).ButtonStyle(&Style.Quiet)
                .HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(0)
                .AccessibleText(CloseLabel).ToolTip(MakeJadeToolTip(CloseLabel))
                .OnClicked_Lambda([this] { CloseWorldComposer(); return FReply::Handled(); })[
                    SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(TEXT("ui-close")))]]]]
        + SVerticalBox::Slot().AutoHeight()[SNew(SJadePane).Padding(12)[
            SNew(SBox).MaxDesiredHeight_Lambda([AvailableSpace] {
                return FOptionalSize(FMath::Max(1., AvailableSpace().Y - 88.));
            })[SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(FocusClearance)
                // The last focused field needs room below its border at the scroll edge.
                + SScrollBox::Slot().Padding(0, 0, 0, FocusClearance)[Contents]]]]];
}
