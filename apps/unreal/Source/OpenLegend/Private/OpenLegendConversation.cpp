#include "OpenLegendPlayer.h"
#include "OpenLegendArt.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "Widgets/Input/SComboButton.h"
#include "Widgets/Layout/SScrollBox.h"
#include "OpenLegendScene.h"
#include "Framework/Application/SlateApplication.h"
#include "Misc/ConfigCacheIni.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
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
}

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
    SetComposerPortraitContact(Body ? Contact : FString(), Session()->GetView());
    ++DraftRevision;
    Composer->SetText(Unaddressed.IsEmpty() ? ComposerDrafts.FindRef(ComposerDraftKey()) : Unaddressed);
    ReadSpeechAvailability();
    FSlateApplication::Get().SetKeyboardFocus(Composer);
}

void AOpenLegendPlayer::SubmitTypedWords(const FString& Words)
{
    const auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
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
    SubmittedDraft = DraftRevision;
    SubmitRetainedRequest(View, bExpression ? TEXT("/api/expression") : TEXT("/api/action-attempt"), MoveTemp(Request));
}

TSharedRef<SWidget> AOpenLegendPlayer::BuildWorldComposer(TFunction<FVector2D()> AvailableSpace)
{
    const auto& Style = FMenuStyle::Get();
    FString Setting;
    if (GConfig->GetString(TEXT("OpenLegend.Input"),TEXT("SpeechVolume"),Setting,GGameUserSettingsIni)
        && (Setting == TEXT("normal") || Setting == TEXT("whisper") || Setting == TEXT("shout"))) SpeechVolume = Setting;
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
            .OnClicked_Lambda([this,Id] {
                if (SpeechVolume != Id)
                {
                    SpeechVolume = Id;
                    GConfig->SetString(TEXT("OpenLegend.Input"), TEXT("SpeechVolume"), *Id, GGameUserSettingsIni);
                    GConfig->Flush(false, GGameUserSettingsIni);
                }
                return FReply::Handled();
            })[SNew(SBox).WidthOverride(18).HeightOverride(18)[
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
    const auto Recipient = SNew(SBox).WidthOverride(200).HeightOverride(64)
        .Visibility_Lambda([this] { return ComposerMode == EComposerMode::Describe ? EVisibility::Collapsed : EVisibility::Visible; })[
            SNew(SBorder).BorderImage(&Style.Well).Padding(0)[
                SNew(SComboButton).ComboButtonStyle(&Style.Combo.ComboButtonStyle).ButtonStyle(&Style.Quiet)
                .ContentPadding(FMargin(4, 2)).MenuPlacement(MenuPlacement_AboveAnchor)
                .AccessibleText_Lambda([this] { return FText::FromString(ComposerMode == EComposerMode::Speak
                    ? TEXT("Choose addressee") : TEXT("Choose target")); })
                .OnGetMenuContent_Lambda([this] { return ComposerSubjects(); })
                .ButtonContent()[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)[
                        SAssignNew(ComposerPortrait, SBox).WidthOverride(48).HeightOverride(48)
                            .HAlign(HAlign_Center).VAlign(VAlign_Center)[UnidentifiedRecipientArt()]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[
                        SNew(STextBlock).Font(Style.Title(14)).ColorAndOpacity(Style.Ink)
                            .Text_Lambda(RecipientLabel).AutoWrapText(true).Clipping(EWidgetClipping::ClipToBounds)]]]];
    const auto Draft = SNew(SBox).MinDesiredHeight(40).MaxDesiredHeight(140)[
        SAssignNew(Composer, SMultiLineEditableTextBox).Style(&Style.Field).AutoWrapText(true)
            .ModiferKeyForNewLine(EModifierKey::Shift)
            .HintText_Lambda([this] { return FText::FromString(ComposerMode == EComposerMode::Speak
                ? TEXT("Say something…") : TEXT("Describe your action…")); })
            .OnTextChanged_Lambda([this](const FText& Value) {
                ++DraftRevision;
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
        SNew(SButton).ButtonStyle(&Style.Primary).ContentPadding(FMargin(6, 0))
            .HAlign(HAlign_Center).VAlign(VAlign_Center).AccessibleText_Lambda(SubmitText)
            .IsEnabled_Lambda([this] {
                return CanSubmitCommand() && bMaySpeak && !bUnaddressedSpeechDraft && Composer && !Composer->GetText().IsEmptyOrWhitespace();
            })
            .OnClicked_Lambda([this] { Say(); return FReply::Handled(); })[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 5, 0)[
                    SNew(SBox).WidthOverride(15).HeightOverride(15)[SNew(SImage)
                        .ColorAndOpacity(FSlateColor::UseForeground())
                        .Image_Lambda([this] { return FMenuStyle::Get().Icon(ComposerMode == EComposerMode::Speak
                            ? TEXT("ui-speech") : TEXT("ui-act")); })]]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[
                    SNew(STextBlock).TextStyle(&Style.Label).Text_Lambda(SubmitText)]]];

    const auto Width = [AvailableSpace] { return FMath::Clamp(AvailableSpace().X - 48., 1., 986.); };
    constexpr float FocusClearance = 6.f;
    const auto Contents = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SComposerFields, Width() - 24.)
            .Recipient()[Recipient].Volumes()[Volumes].Draft()[Draft].Submit()[Submit]]
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(AppealChoices,SVerticalBox).Visibility_Lambda([this] {
            return Composer && Composer->GetText().IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed;
        })]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true)
            .Text_Lambda([this]{return FText::FromString(ComposerReason);})
            .Visibility_Lambda([this]{return ComposerReason.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible;})]
        + SVerticalBox::Slot().AutoHeight()[SNew(SWrapBox).UseAllottedSize(true)
            + SWrapBox::Slot()[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Intelligence & allowance")))
                .Visibility_Lambda([this] {
                    return String(SpeechAvailability, TEXT("code")) == TEXT("ai-unavailable") ? EVisibility::Visible : EVisibility::Collapsed;
                })
                .OnClicked_Lambda([this] { ShowMenu(EOpenLegendMenuPage::Allowance); return FReply::Handled(); })]
            + SWrapBox::Slot()[SAssignNew(CheckResult,SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Check result")))
                .Visibility_Lambda([this]{return Receipt ? EVisibility::Visible : EVisibility::Collapsed;}).IsEnabled_Lambda([this]{return !bSending && !bRetainingReceipt;})
                .OnClicked_Lambda([this]{ShowConversationReceipt();return FReply::Handled();})]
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
