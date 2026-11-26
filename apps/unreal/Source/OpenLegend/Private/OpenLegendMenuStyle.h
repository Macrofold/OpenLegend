#pragma once

#include "Styling/SlateTypes.h"

namespace OpenLegend
{
// Native controls share the Gildmoss surface, text and interaction roles from
// apps/client/src/design-system/gildmoss/tokens.json.
struct FMenuStyle
{
    static const FMenuStyle& Get();

    FSlateBrush Panel;
    FButtonStyle Button;
    FEditableTextBoxStyle Field;
    FLinearColor Ink, Gold;

private:
    FMenuStyle();
};
}
