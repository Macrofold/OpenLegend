#pragma once

#include "Widgets/SCompoundWidget.h"

class SEditableTextBox;

/** Exact positive counts shared by inventory, trade and world actions.
 * A blank or out-of-range draft stays editable and cannot be submitted. */
class SInventoryAmount final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SInventoryAmount) : _Initial(1) {}
        SLATE_ARGUMENT(uint64, Maximum)
        SLATE_ARGUMENT(uint64, Initial)
        SLATE_EVENT(FSimpleDelegate, OnChanged)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);
    TOptional<uint64> GetAmount() const { return Amount; }
    TSharedRef<SWidget> EntryWidget() const;

private:
    TOptional<uint64> Parse(const FText& Text) const;
    float Fraction() const;
    void SetAmount(TOptional<uint64> Next);
    void Write(uint64 NewAmount);

    uint64 Maximum = 0;
    TOptional<uint64> Amount;
    FSimpleDelegate OnChanged;
    TSharedPtr<SEditableTextBox> Entry;
};
