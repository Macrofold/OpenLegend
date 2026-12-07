#pragma once

#include "Containers/Map.h"
#include "Containers/UnrealString.h"

namespace OpenLegend
{
    inline bool SameWireText(const FString& First, const FString& Second)
    {
        return First.Equals(Second, ESearchCase::CaseSensitive);
    }

    // Wire identities use exact text. FString's default map equality folds case.
    template<typename ValueType>
    struct TWireStringKeys : TDefaultMapHashableKeyFuncs<FString, ValueType, false>
    {
        static bool Matches(const FString& First, const FString& Second) { return SameWireText(First, Second); }
    };

    template<typename ValueType>
    using TWireStringMap = TMap<FString, ValueType, FDefaultSetAllocator, TWireStringKeys<ValueType>>;
}
