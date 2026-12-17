#pragma once

#include "OpenLegendJson.h"
#include "Input/DragAndDrop.h"
#include "Widgets/Input/SButton.h"

class UOpenLegendSession;

namespace OpenLegend
{
/** One source snapshot for the menu, quick move and drag. Current checks the
 * exact originating reader, including its lifetime and publication. */
struct FInventoryMove
{
    FObject Record;
    FString Item, Source, SourceLabel, Actor, Scope;
    uint64 Available = 0;
    bool bWorldStorage = false;
    TWeakPtr<SWidget> Origin;
    TFunction<bool()> Current;
};

class FInventoryDrag final : public FDragDropOperation
{
public:
    DRAG_DROP_OPERATOR_TYPE(FInventoryDrag, FDragDropOperation)
    static TSharedRef<FInventoryDrag> Start(TSharedPtr<FInventoryMove> Source);
    TSharedPtr<FInventoryMove> Move;
    TSharedPtr<SWidget> GetDefaultDecorator() const override;
};

class SInventoryTile final : public SButton
{
public:
    TFunction<TSharedPtr<FInventoryMove>()> Begin;
    TFunction<FSimpleDelegate()> PrepareQuickMove;

private:
    FSimpleDelegate QuickMove;
    FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
    FReply OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event) override;
    FReply OnMouseButtonDoubleClick(const FGeometry& Geometry, const FPointerEvent& Event) override;
    FReply OnMouseButtonUp(const FGeometry& Geometry, const FPointerEvent& Event) override;
    void OnMouseCaptureLost(const FCaptureLostEvent& Event) override;
    FReply OnDragDetected(const FGeometry& Geometry, const FPointerEvent& Event) override;
};

/** Only items the Rust matching-stack reader admits appear. Its cursor belongs to this exact selection. */
TSharedRef<SWidget> MakeMatchingStacks(UOpenLegendSession& Session, FObject Item, const FString& Container,
    TFunction<bool()> Current, TFunction<void(FObject)> Select);
}
