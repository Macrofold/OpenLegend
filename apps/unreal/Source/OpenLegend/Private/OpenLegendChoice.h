#pragma once

#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SComboBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Text/STextBlock.h"

namespace OpenLegend
{
struct FMenuChoice
{
    FString Id, Label;
};

// Option storage belongs to the combo for its entire open/closed lifetime.
class SMenuChoice final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SMenuChoice) {}
        SLATE_ARGUMENT(TArray<FMenuChoice>, Options)
        SLATE_ARGUMENT(TFunction<FString()>, Current)
        SLATE_ARGUMENT(TFunction<void(FString)>, Change)
        SLATE_ARGUMENT(FString, Name)
        SLATE_ARGUMENT(FText, Placeholder)
        SLATE_ARGUMENT(FString, Icon)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args)
    {
        for (const auto& Option : Args._Options) Choices.Add(MakeShared<FMenuChoice>(Option));
        const auto& Style = FMenuStyle::Get();
        const FString Value = Args._Current();
        const auto* Selected = Choices.FindByPredicate([&Value](const auto& Choice) { return Choice->Id == Value; });
        const bool bIcon = !Args._Icon.IsEmpty();
        TSharedRef<SWidget> Trigger = bIcon ? StaticCastSharedRef<SWidget>(
            SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(*Args._Icon))])
            : StaticCastSharedRef<SWidget>(SNew(STextBlock).TextStyle(&Style.Label)
                .Text_Lambda([this, Current = Args._Current, Placeholder = Args._Placeholder] {
                    const FString Value = Current();
                    for (const auto& Choice : Choices)
                        if (Choice->Id == Value) return FText::FromString(Choice->Label);
                    return Placeholder;
                }));
        ChildSlot[SAssignNew(Combo, SComboBox<TSharedPtr<FMenuChoice>>).ComboBoxStyle(&FMenuStyle::Get().Combo)
            .ItemStyle(&FMenuStyle::Get().ChoiceRow).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)
            .InitiallySelectedItem(Selected ? *Selected : nullptr)
            .HasDownArrow(!bIcon).ContentPadding(bIcon ? FMargin(1) : FMargin(8, 5)).OptionsSource(&Choices)
            .AccessibleText(FText::FromString(Args._Name)).ToolTip(MakeJadeToolTip(FText::FromString(Args._Name)))
            .OnGenerateWidget_Lambda([](TSharedPtr<FMenuChoice> Choice) { return SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Choice->Label)); })
            .OnSelectionChanged_Lambda([Change = Args._Change](TSharedPtr<FMenuChoice> Choice, ESelectInfo::Type)
            {
                if (Choice) Change(Choice->Id);
            })[Trigger]];
    }

    TSharedPtr<SWidget> FocusControl() const { return Combo; }

private:
    FReply OnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Key) override
    {
        if (!Combo->IsOpen() || Key.GetKey() != EKeys::Escape)
            return SCompoundWidget::OnPreviewKeyDown(Geometry, Key);

        // Slate's menu-stack Escape reply clears focus after the combo has restored it.
        Combo->SetIsOpen(false);
        return FReply::Handled().SetUserFocus(Combo.ToSharedRef(), EFocusCause::Navigation);
    }

    TArray<TSharedPtr<FMenuChoice>> Choices;
    TSharedPtr<SComboBox<TSharedPtr<FMenuChoice>>> Combo;
};
}
