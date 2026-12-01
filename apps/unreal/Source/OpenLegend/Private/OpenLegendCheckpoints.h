#pragma once

#include "Templates/SharedPointer.h"

class SWidget;
class UOpenLegendSession;

/** Lists the current operator's saves on demand. Create/load retain an independent, recoverable receipt. */
TSharedRef<SWidget> MakeOpenLegendCheckpoints(UOpenLegendSession& Session);
bool SetOpenLegendCheckpointsOpen(SWidget& Widget, bool bOpen, bool bRestartOnly = false);
