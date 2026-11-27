#include "OpenLegendPlayer.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "Widgets/Input/SComboButton.h"
#include "Widgets/Layout/SScrollBox.h"
#include "OpenLegendScene.h"
#include "Framework/Application/SlateApplication.h"
#include "Misc/ConfigCacheIni.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SMultiLineEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

FString AOpenLegendPlayer::ComposerDraftKey() const
{
    return FString::FromInt(static_cast<int32>(ComposerMode)) + TEXT("|") + DraftTarget;
}

void AOpenLegendPlayer::SaveComposerDraft()
{
    if (!Composer || !bComposerOpen || PrivateDraftScope.IsEmpty() || bUnaddressedSpeechDraft) return;
    const FText Words = Composer->GetText();
    if (Words.IsEmpty()) ComposerDrafts.Remove(ComposerDraftKey());
    else ComposerDrafts.Add(ComposerDraftKey(), Words);
}

void AOpenLegendPlayer::CloseWorldComposer()
{
    SaveComposerDraft();
    bComposerOpen = false;
    ClearSelection();
    if (FSlateApplication::IsInitialized()) FSlateApplication::Get().SetAllUserFocusToGameViewport();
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
    const bool Speak=ComposerMode==EComposerMode::Speak;
    auto Options=SNew(SVerticalBox);
    const auto Add=[this,Options](FString Id,FString Label)
    {
        Options->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button)
            .TextStyle(&FMenuStyle::Get().Label).HAlign(HAlign_Left).Text(FText::FromString(Label))
            .OnClicked_Lambda([this,Id=MoveTemp(Id)] {
                FSlateApplication::Get().DismissAllMenus();
                BeginWorldComposer(ComposerMode,Id);
                return FReply::Handled();
            })];
    };
    Add({},Speak ? TEXT("Anyone who can hear") : TEXT("No target"));
    const auto View=Session() ? Session()->GetView() : nullptr;
    for (const auto& Entry : Array(View,Speak ? TEXT("communicationReferences") : TEXT("entities")))
    {
        const auto Person=Record(Entry);
        const auto Id=String(Person,TEXT("id"));
        if (Id.IsEmpty() || (!Speak && (!Scene || !Scene->CurrentContact(Id)))) continue;
        Add(Id,String(Person,Speak ? TEXT("label") : TEXT("name")));
    }
    return SNew(SJadePane).Padding(5)[SNew(SBox).MaxDesiredHeight(230)[SNew(SScrollBox).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)+SScrollBox::Slot()[Options]]];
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

void AOpenLegendPlayer::BeginWorldComposer(EComposerMode Mode, const FString& Contact)
{
    if (!Session() || !Composer || !Steering.CanControl()) return;
    FString Label;
    if (!ComposerSubject(Mode,Contact,Label)) return;
    const auto Body=Scene ? Scene->CurrentContact(Contact) : nullptr;
    if (Mode==EComposerMode::Speak && Body && !Bool(Body,TEXT("canTalk"))) return;
    const FString Reference=Mode==EComposerMode::Speak ? String(Body,TEXT("communicationReference")) : FString();
    FString Recipient=Contact, RememberedLabel;
    if (!Reference.IsEmpty() && ComposerSubject(Mode,Reference,RememberedLabel)) { Recipient=Reference; Label=RememberedLabel; }
    const FText Unaddressed = bComposerOpen && bUnaddressedSpeechDraft && Mode==ComposerMode ? Composer->GetText() : FText::GetEmpty();
    SaveComposerDraft();
    if (!ShowMenu(EOpenLegendMenuPage::Closed)) return;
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
    ++DraftRevision;
    Composer->SetText(Unaddressed.IsEmpty() ? ComposerDrafts.FindRef(ComposerDraftKey()) : Unaddressed);
    ReadSpeechAvailability();
    FSlateApplication::Get().SetKeyboardFocus(Composer);
}

void AOpenLegendPlayer::SubmitTypedWords(const FString& Words)
{
    const auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
    if (!View || !CanSubmitCommand() || ExpireReceipt()) return;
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
    if (!RetainReceipt(View)) return;
    SubmittedDraft = DraftRevision;
    SendRetainedRequest(bExpression ? TEXT("/api/expression") : TEXT("/api/action-attempt"), Request);
}

TSharedRef<SWidget> AOpenLegendPlayer::BuildWorldComposer()
{
    const auto& Style = FMenuStyle::Get();
    FString Setting;
    if (GConfig->GetString(TEXT("OpenLegend.Input"),TEXT("SpeechVolume"),Setting,GGameUserSettingsIni)
        && (Setting == TEXT("normal") || Setting == TEXT("whisper") || Setting == TEXT("shout"))) SpeechVolume = Setting;
    const auto SubmitText = [this]() -> FText
    {
        return FText::FromString(ComposerMode == EComposerMode::Speak ? TEXT("Speak") :
            ComposerMode == EComposerMode::Act ? TEXT("Act") : TEXT("Attempt action"));
    };
    auto Volumes = SNew(SHorizontalBox);
    for (const TCHAR* Volume : {TEXT("whisper"),TEXT("normal"),TEXT("shout")})
    {
        const FString Id(Volume);
        FString Label(Id); Label[0] = FChar::ToUpper(Label[0]);
        Volumes->AddSlot().AutoWidth().Padding(1,0)[SNew(SButton).ButtonStyle(&Style.Button)
            .TextStyle(&Style.Label).Text(FText::FromString(Label))
            .ForegroundColor_Lambda([this,Id] { return FSlateColor(SpeechVolume == Id ? FMenuStyle::Get().Gold : FMenuStyle::Get().Ink); })
            .OnClicked_Lambda([this,Id] {
                SpeechVolume=Id;
                GConfig->SetString(TEXT("OpenLegend.Input"),TEXT("SpeechVolume"),*Id,GGameUserSettingsIni);
                GConfig->Flush(false,GGameUserSettingsIni);
                return FReply::Handled();
            })];
    }
    return SNew(SBox).MaxDesiredWidth(600).Visibility_Lambda([this] {
        return bComposerOpen && MenuPage == EOpenLegendMenuPage::Closed && Steering.CanControl()
            ? EVisibility::Visible : EVisibility::Collapsed;
    })[SNew(SJadePane).Padding(12)[SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(STextBlock).Font(Style.Title(14))
                .ColorAndOpacity(Style.Gold).Text_Lambda([this] {
                    FString Title(ComposerMode == EComposerMode::Speak ? TEXT("Speak") :
                        ComposerMode == EComposerMode::Act ? TEXT("Act") : TEXT("Describe an action"));
                    if (!TargetName.IsEmpty()) Title += TEXT(" · ") + TargetName;
                    return FText::FromString(Title);
                })]
            + SHorizontalBox::Slot().AutoWidth()[SNew(SBox).Visibility_Lambda([this] {
                return ComposerMode == EComposerMode::Speak ? EVisibility::Visible : EVisibility::Collapsed;
            })[Volumes]]
            + SHorizontalBox::Slot().AutoWidth().Padding(4,0,0,0)[SNew(SButton).ButtonStyle(&Style.Tile)
                .TextStyle(&Style.Label).Text(FText::FromString(TEXT("×"))).ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Close"))))
                .AccessibleText(FText::FromString(TEXT("Close composer")))
                .OnClicked_Lambda([this] { CloseWorldComposer(); return FReply::Handled(); })]]
        + SVerticalBox::Slot().AutoHeight().Padding(0,4)[SNew(SComboButton).ButtonStyle(&Style.Button)
            .OnGetMenuContent_Lambda([this]{return ComposerSubjects();})
            .Visibility_Lambda([this]{return ComposerMode==EComposerMode::Describe ? EVisibility::Collapsed : EVisibility::Visible;})
            .ButtonContent()[SNew(STextBlock).TextStyle(&Style.Label).Text_Lambda([this] {
                return FText::FromString(!TargetName.IsEmpty() ? TargetName : ComposerMode==EComposerMode::Speak ?
                    TEXT("Anyone who can hear") : TEXT("No target"));
            })]]
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(AppealChoices,SVerticalBox).Visibility_Lambda([this] {
            return Composer && Composer->GetText().IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed;
        })]
        + SVerticalBox::Slot().AutoHeight().Padding(0,6)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[SAssignNew(Composer,SMultiLineEditableTextBox).Style(&Style.Field).AutoWrapText(true).ModiferKeyForNewLine(EModifierKey::Shift)
                .HintText_Lambda([this] { return FText::FromString(ComposerMode == EComposerMode::Speak ?
                    TEXT("Say something…") : TEXT("Describe your action…")); })
                .OnTextChanged_Lambda([this](const FText& Value) {
                    ++DraftRevision;
                    if (!SameWireText(Value.ToString(),AppealWords)) { PublicAppeal.Reset(); AppealWords.Reset(); }
                })
                .OnKeyDownHandler(FOnKeyDown::CreateWeakLambda(this,[this](const FGeometry&, const FKeyEvent& Event)
                { if (Event.GetKey() == EKeys::Escape) { CloseWorldComposer(); return FReply::Handled(); } return FReply::Unhandled(); }))
                .ClearKeyboardFocusOnCommit(false).OnTextCommitted_Lambda([this](const FText&,ETextCommit::Type Reason)
                { if (Reason == ETextCommit::OnEnter) Say(); })]
            + SHorizontalBox::Slot().AutoWidth().Padding(4,0,0,0)[SNew(SButton).ButtonStyle(&Style.Primary)
                .TextStyle(&Style.Label).Text_Lambda(SubmitText)
                .IsEnabled_Lambda([this]{return CanSubmitCommand() && bMaySpeak && !bUnaddressedSpeechDraft && Composer && !Composer->GetText().IsEmptyOrWhitespace();})
                .OnClicked_Lambda([this]{Say();return FReply::Handled();})]]
        + SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Text_Lambda([this]{return FText::FromString(ComposerReason);})
            .Visibility_Lambda([this]{return ComposerReason.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;})]
        + SVerticalBox::Slot().AutoHeight()[SNew(SWrapBox).UseAllottedSize(true)
            + SWrapBox::Slot()[SAssignNew(CheckResult,SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Check result")))
                .Visibility_Lambda([this]{return Receipt ? EVisibility::Visible : EVisibility::Collapsed;}).IsEnabled_Lambda([this]{return !bSending;})
                .OnClicked_Lambda([this]{ShowConversationReceipt();return FReply::Handled();})]
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Cancel reply")))
                .Visibility_Lambda([this]{return PendingJob.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;})
                .OnClicked_Lambda([this]{CancelConversation();return FReply::Handled();})]
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Retry reply")))
                .Visibility_Lambda([this]{return CanRetryConversation() ? EVisibility::Visible : EVisibility::Collapsed;})
                .OnClicked_Lambda([this]{RetryConversation();return FReply::Handled();})]]]];
}
