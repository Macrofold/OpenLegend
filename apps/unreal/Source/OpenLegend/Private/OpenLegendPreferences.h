#pragma once

#include "CoreMinimal.h"

/** Device-wide OpenLegend choices. Game-thread access only; no credentials, drafts or game state.
 * Reads use memory immediately. First access starts one background file read; Loaded fires after
 * merging only keys unchanged since startup. Set replaces the latest value and schedules one
 * coalesced background atomic save. Consumers keep presentation state, never another disk owner.
 * See docs/projects/gameplay-io-isolation-tech-design.md#optional-io.
 */
namespace OpenLegendPreferences
{
    void Initialize();
    bool IsLoaded();
    FString String(const TCHAR* Key, const FString& Default = {});
    double Number(const TCHAR* Key, double Default);
    bool Boolean(const TCHAR* Key, bool Default = false);
    void Set(const TCHAR* Key, const FString& Value);
    void SetNumber(const TCHAR* Key, double Value);
    void SetBoolean(const TCHAR* Key, bool Value);
    // A presentation owner may defer snapshot creation (camera settling); protect its live choice
    // from the initial read immediately, without serializing a value on every pointer movement.
    void KeepCurrentDuringLoad(const TCHAR* Key);
    FSimpleMulticastDelegate& Loaded();
    // Best effort only: never joins a file operation or holds game shutdown.
    void Flush();
}
