#include "OpenLegendPreferences.h"

#include "Async/Async.h"
#include "Containers/StringView.h"
#include "Containers/Ticker.h"
#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#if PLATFORM_WINDOWS
#include "Windows/WindowsHWrapper.h"
#else
#include <cstdio>
#endif

namespace OpenLegendPreferences
{
namespace
{
struct FPreferences : TSharedFromThis<FPreferences, ESPMode::ThreadSafe>
{
    TMap<FString, FString> Values;
    TSet<FString> ChangedDuringLoad;
    FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("OpenLegendPreferences.json"));
    FSimpleMulticastDelegate OnLoaded;
    FTSTicker::FDelegateHandle SaveTimer;
    bool bStarted = false, bLoaded = false, bWriting = false, bDirty = false, bFlushing = false;

    void Load()
    {
        if (bStarted) return;
        bStarted = true;
        Async(EAsyncExecution::ThreadPool, [Self = AsShared(), File = Path]
        {
            FString Text;
            TSharedPtr<FJsonObject> Object;
            TMap<FString, FString> Saved;
            if (FFileHelper::LoadFileToString(Text, *File)
                && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Object) && Object)
                for (const auto& Entry : Object->Values)
                {
                    FString Value;
                    if (Entry.Value->TryGetString(Value)) Saved.Add(FString(*Entry.Key), MoveTemp(Value));
                }
            AsyncTask(ENamedThreads::GameThread, [Self, Saved = MoveTemp(Saved)]() mutable
            {
                for (auto& Entry : Saved)
                    if (!Self->ChangedDuringLoad.Contains(Entry.Key)) Self->Values.Add(Entry.Key, MoveTemp(Entry.Value));
                Self->ChangedDuringLoad.Reset();
                Self->bLoaded = true;
                Self->OnLoaded.Broadcast();
                if (Self->bFlushing) Self->Write();
                else Self->Schedule();
            });
        });
    }

    void Schedule()
    {
        if (!bDirty || !bLoaded || bWriting || SaveTimer.IsValid()) return;
        // One fixed settling window, not an indefinitely postponed write during continuous orbit.
        SaveTimer = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self = AsShared()](float)
        {
            Self->SaveTimer.Reset();
            Self->Write();
            return false;
        }), .5f);
    }

    void Write()
    {
        if (!bDirty || !bLoaded || bWriting) return;
        bDirty = false;
        bWriting = true;
        // Copy plain values once per batch; serialization and file APIs remain off the game thread.
        Async(EAsyncExecution::ThreadPool, [Self = AsShared(), Snapshot = Values, File = Path]
        {
            auto Object = MakeShared<FJsonObject>();
            for (const auto& Entry : Snapshot) Object->SetStringField(Entry.Key, Entry.Value);
            FString Text;
            FJsonSerializer::Serialize(Object, TJsonWriterFactory<>::Create(&Text));
            const FString Temp = File + TEXT(".") + FGuid::NewGuid().ToString(EGuidFormats::Digits) + TEXT(".tmp");
            IFileManager::Get().MakeDirectory(*FPaths::GetPath(File), true);
            bool bSaved = FFileHelper::SaveStringToFile(Text, *Temp, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            if (bSaved)
            {
                // Generic UE Move deletes the destination first on Windows. Use replace/rename
                // in the same directory so readers observe the entire old or new snapshot.
#if PLATFORM_WINDOWS
                bSaved = !!MoveFileExW(*Temp, *File, MOVEFILE_REPLACE_EXISTING);
#else
                bSaved = std::rename(TCHAR_TO_UTF8(*Temp), TCHAR_TO_UTF8(*File)) == 0;
#endif
            }
            if (!bSaved) IFileManager::Get().Delete(*Temp, false, true);
            AsyncTask(ENamedThreads::GameThread, [Self, bSaved]
            {
                Self->bWriting = false;
                if (!bSaved) UE_LOG(LogTemp, Warning, TEXT("OpenLegend preferences could not be saved; current choices remain active."));
                // No automatic I/O retry on failure. A newer choice still gets its own latest batch.
                if (Self->bFlushing) Self->Write();
                else Self->Schedule();
            });
        });
    }
};

FPreferences& State()
{
    static const auto Owner = MakeShared<FPreferences, ESPMode::ThreadSafe>();
    Owner->Load();
    return *Owner;
}

const FString* Find(FStringView Key)
{
    // FStringView uses FString's hash and equality without allocating a key in Slate or camera updates.
    return State().Values.FindByHash(GetTypeHash(Key), Key);
}
}

void Initialize() { State().bFlushing = false; }
bool IsLoaded() { return State().bLoaded; }
FString String(const TCHAR* Key, const FString& Default)
{
    const FString* Value = Find(Key);
    return Value ? *Value : Default;
}
double Number(const TCHAR* Key, double Default)
{
    const FString* Value = Find(Key);
    double Parsed;
    return Value && LexTryParseString(Parsed, **Value) && FMath::IsFinite(Parsed) ? Parsed : Default;
}
bool Boolean(const TCHAR* Key, bool Default)
{
    const FString* Value = Find(Key);
    return Value && *Value == TEXT("true") ? true : Value && *Value == TEXT("false") ? false : Default;
}
void Set(const TCHAR* Key, const FString& Value)
{
    auto& Owner = State();
    if (!Owner.bLoaded) Owner.ChangedDuringLoad.Add(Key);
    if (const auto* Current = Owner.Values.Find(Key); Current && *Current == Value) return;
    Owner.Values.Add(Key, Value);
    Owner.bDirty = true;
    Owner.Schedule();
}
void SetNumber(const TCHAR* Key, double Value) { Set(Key, FString::SanitizeFloat(Value)); }
void SetBoolean(const TCHAR* Key, bool Value) { Set(Key, Value ? TEXT("true") : TEXT("false")); }
void KeepCurrentDuringLoad(const TCHAR* Key)
{
    auto& Owner = State();
    if (!Owner.bLoaded) Owner.ChangedDuringLoad.Add(Key);
}
FSimpleMulticastDelegate& Loaded() { return State().OnLoaded; }
void Flush()
{
    auto& Owner = State();
    Owner.bFlushing = true;
    FTSTicker::GetCoreTicker().RemoveTicker(Owner.SaveTimer);
    Owner.SaveTimer.Reset();
    Owner.Write();
}
}
