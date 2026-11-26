#include "OpenLegendPlayer.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "OpenLegendScene.h"
#include "Framework/Application/SlateApplication.h"
#include "Misc/ConfigCacheIni.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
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

void AOpenLegendPlayer::BeginWorldComposer(EComposerMode Mode, const FString& Contact)
{
    if (!Session() || !Composer || !Steering.CanControl()) return;
    const auto Body = Scene ? Scene->CurrentContact(Contact) : nullptr;
    if (!Contact.IsEmpty() && !Body) return;
    SaveComposerDraft();
    if (!ShowMenu(EOpenLegendMenuPage::Closed)) return;
    // Use the explicit entry's subject. Selecting another object never silently
    // redirects words or a receipt that was already submitted.
    ++SelectionGeneration;
    ComposerMode = Mode;
    DraftTarget = Contact;
    Target = Contact;
    TargetName = String(Body, TEXT("name"));
    TargetRevision = String(Body, TEXT("contextActionRevision"));
    bComposerOpen = true;
    bUnaddressedSpeechDraft = false;
    ++DraftRevision;
    Composer->SetText(ComposerDrafts.FindRef(ComposerDraftKey()));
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
        + SVerticalBox::Slot().AutoHeight().Padding(0,6)[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1)[SAssignNew(Composer,SEditableTextBox).Style(&Style.Field)
                .HintText_Lambda([this] { return FText::FromString(ComposerMode == EComposerMode::Speak ?
                    TEXT("Say something…") : TEXT("Describe your action…")); })
                .OnTextChanged_Lambda([this](const FText&) { ++DraftRevision; })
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
