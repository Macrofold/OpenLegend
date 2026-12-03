#include "Modules/ModuleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/DelayedAutoRegister.h"
#include "Misc/Parse.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, OpenLegend, "OpenLegend");

#if !WITH_EDITOR
// Unreal reads the saved fullscreen preference before the game module starts.
// Give direct launches the same window mode as the launcher before that first read.
static FDelayedAutoRegisterHelper StartWindowed(EDelayedRegisterRunPhase::FileSystemReady, []
{
    if (!FParse::Param(FCommandLine::Get(), TEXT("windowed")))
    {
        FCommandLine::Append(TEXT(" -windowed"));
    }
});
#endif
