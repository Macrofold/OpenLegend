#pragma once

#include "OpenLegendJson.h"
#include "Input/DragAndDrop.h"
#include "Widgets/Input/SButton.h"

class UOpenLegendSession;

namespace OpenLegend
{
/** In-process item and exact page identity. Dragging never sends an operation. */
class FInventoryDrag final : public FDragDropOperation
{
public:
    DRAG_DROP_OPERATOR_TYPE(FInventoryDrag, FDragDropOperation)
    FObject Item;
    FString Source, SourceLabel, Scope;
    TWeakPtr<SWidget> Origin;
    TFunction<bool()> Current;
    static TSharedRef<FInventoryDrag> Start(FObject Item, FString Source, FString SourceLabel, FString Scope,
        TFunction<bool()> Current);
    TSharedPtr<SWidget> GetDefaultDecorator() const override;
};

class SInventoryTile final : public SButton
{
public:
    TFunction<TSharedPtr<FInventoryDrag>()> Begin;
private:
    FReply OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event) override;
    FReply OnDragDetected(const FGeometry& Geometry, const FPointerEvent& Event) override;
};

/** Only items the Rust matching-stack reader admits appear. Its cursor belongs to this exact selection. */
TSharedRef<SWidget> MakeMatchingStacks(UOpenLegendSession& Session, FObject Item, const FString& Container,
    TFunction<bool()> Current, TFunction<void(FObject)> Select);
}
