#pragma once

#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Widgets/Input/SComboBox.h"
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
    SLATE_END_ARGS()
    void Construct(const FArguments& Args)
    {
        for (const auto& Option : Args._Options) Choices.Add(MakeShared<FMenuChoice>(Option));
        ChildSlot[SNew(SComboBox<TSharedPtr<FMenuChoice>>).ComboBoxStyle(&FMenuStyle::Get().Combo)
            .ItemStyle(&FMenuStyle::Get().ChoiceRow).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)
            .ContentPadding(FMargin(8, 5)).OptionsSource(&Choices)
            .AccessibleText(FText::FromString(Args._Name)).ToolTip(MakeJadeToolTip(FText::FromString(Args._Name)))
            .OnGenerateWidget_Lambda([](TSharedPtr<FMenuChoice> Choice) { return SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Choice->Label)); })
            .OnSelectionChanged_Lambda([Change = Args._Change](TSharedPtr<FMenuChoice> Choice, ESelectInfo::Type)
            {
                if (Choice) Change(Choice->Id);
            })[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([this, Current = Args._Current, Placeholder = Args._Placeholder] {
                const FString Value = Current();
                for (const auto& Choice : Choices)
                    if (Choice->Id == Value) return FText::FromString(Choice->Label);
                return Placeholder;
            })]];
    }
private:
    TArray<TSharedPtr<FMenuChoice>> Choices;
};
}
