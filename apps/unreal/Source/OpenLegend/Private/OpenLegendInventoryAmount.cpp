#include "OpenLegendInventoryAmount.h"

#include "OpenLegendCharacterFrame.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

static const FProgressBarStyle& AmountTrack()
{
    static const FProgressBarStyle Track = FProgressBarStyle()
        .SetBackgroundImage(FSlateRoundedBoxBrush(FLinearColor::FromSRGBColor(FColor(14, 20, 12)), 2.f))
        .SetFillImage(FSlateRoundedBoxBrush(FLinearColor::White, 2.f));
    return Track;
}

void SInventoryAmount::Construct(const FArguments& Args)
{
    Maximum = Args._Maximum;
    Amount = Args._Initial;
    OnChanged = Args._OnChanged;
    const auto& Style = FMenuStyle::Get();
    static const FSliderStyle Slider = [&Style] {
        const FSlateRoundedBoxBrush Track(FLinearColor::Transparent, 2.f);
        FSlateRoundedBoxBrush Thumb(Style.Gold, 8.f, FLinearColor::FromSRGBColor(FColor(14, 20, 12)), 2.f);
        Thumb.ImageSize = FVector2f(16, 16);
        return FSliderStyle().SetNormalBarImage(Track).SetHoveredBarImage(Track).SetDisabledBarImage(Track)
            .SetNormalThumbImage(Thumb).SetHoveredThumbImage(Thumb).SetDisabledThumbImage(Thumb).SetBarThickness(4.f);
    }();
    const auto Step = [this, &Style](bool bIncrease) {
        const auto Label = FText::FromString(bIncrease ? TEXT("Increase quantity") : TEXT("Decrease quantity"));
        return SNew(SBox).WidthOverride(32).HeightOverride(32)[SNew(SButton).ButtonStyle(&Style.Quiet)
            .ContentPadding(7).AccessibleText(Label).ToolTip(MakeJadeToolTip(Label))
            .IsEnabled_Lambda([this, bIncrease] { return Amount && (bIncrease ? *Amount < Maximum : *Amount > 1); })
            .OnClicked_Lambda([this, bIncrease] { if (Amount) Write(bIncrease ? *Amount + 1 : *Amount - 1); return FReply::Handled(); })
            [SNew(SImage).Image(Style.Icon(bIncrease ? TEXT("ui-plus") : TEXT("ui-minus")))]];
    };
    ChildSlot[SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()[Step(false)]
            + SHorizontalBox::Slot().AutoWidth().Padding(6, 0)[SNew(SBox).WidthOverride(64).HeightOverride(32)[
                SAssignNew(Entry, SEditableTextBox).Style(&Style.Field).Font(Style.Eyebrow(10.5f))
                .Justification(ETextJustify::Center).SelectAllTextWhenFocused(true)
                .AccessibleText(FText::FromString(TEXT("Quantity"))).Text(FText::FromString(LexToString(*Amount)))
                .OnTextChanged_Lambda([this](const FText& Text) { SetAmount(Parse(Text)); })]]
            + SHorizontalBox::Slot().AutoWidth()[Step(true)]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(8, 0)[
                SNew(STextBlock).Font(Style.Body(9.75f)).ColorAndOpacity(Style.Muted).AutoWrapText(true)
                .Text(FText::Format(FText::FromString(TEXT("of {0}")), FText::AsNumber(Maximum)))]
            + SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&Style.Quiet).ContentPadding(FMargin(8, 3))
                .OnClicked_Lambda([this] { Write(Maximum); return FReply::Handled(); })
                [SNew(STextBlock).Font(Style.Action(10.5f)).Text(FText::FromString(TEXT("Max")))]]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 10, 0, 0)[SNew(SOverlay)
            .Visibility(Maximum > 1 ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed)
            + SOverlay::Slot().VAlign(VAlign_Center).Padding(8, 0)[SNew(SBox).HeightOverride(4)
                .Visibility(EVisibility::HitTestInvisible)[SNew(SProgressBar)
                    .Percent_Lambda([this] { return TOptional<float>(Fraction()); })
                    .BorderPadding(FVector2D::ZeroVector).FillColorAndOpacity(Style.Gold).Style(&AmountTrack())]]
            + SOverlay::Slot()[SNew(SBox).MinDesiredHeight(24)[SNew(SSlider).Style(&Slider)
                .AccessibleText(FText::FromString(TEXT("Quantity slider"))).IsEnabled_Lambda([this] { return Amount.IsSet(); })
                .Value_Lambda([this] { return Fraction(); }).MouseUsesStep(true)
                .StepSize(Maximum > 1 ? float(1. / double(Maximum - 1)) : 1.f)
                .OnValueChanged_Lambda([this](float Next) { Write(1 + uint64(FMath::RoundToInt64(double(Next) * double(Maximum - 1)))); })]]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 3)[SNew(STextBlock).Font(Style.Body(9.75f)).AutoWrapText(true)
            .ColorAndOpacity(OpenLegendConditionInk(true)).Text(FText::Format(FText::FromString(TEXT("Enter a whole number from 1 to {0}.")),
                FText::AsNumber(Maximum)))
            .Visibility_Lambda([this] { return Amount ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })]];
}

TSharedRef<SWidget> SInventoryAmount::EntryWidget() const { return Entry.ToSharedRef(); }

TOptional<uint64> SInventoryAmount::Parse(const FText& Text) const
{
    const FString Digits = Text.ToString().TrimStartAndEnd();
    uint64 Value = 0;
    for (TCHAR Character : Digits)
    {
        if (Character < TEXT('0') || Character > TEXT('9')) return {};
        const uint64 Digit = Character - TEXT('0');
        if (Digit > Maximum || Value > (Maximum - Digit) / 10) return {};
        Value = Value * 10 + Digit;
    }
    return Value ? TOptional<uint64>(Value) : TOptional<uint64>();
}

float SInventoryAmount::Fraction() const { return Maximum > 1 ? float(double(Amount.Get(1) - 1) / double(Maximum - 1)) : 0.f; }
void SInventoryAmount::SetAmount(TOptional<uint64> Next)
{
    if (Amount == Next) return;
    Amount = Next;
    OnChanged.ExecuteIfBound();
}

void SInventoryAmount::Write(uint64 NewAmount)
{
    if (NewAmount < 1 || NewAmount > Maximum) return;
    SetAmount(NewAmount);
    Entry->SetText(FText::FromString(LexToString(NewAmount)));
}
