// Copyright Open Legend contributors
#include "OpenLegendSpeechSynth.h"

#include "Async/Async.h"
#include "Containers/StringConv.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cwchar>
#include <utility>
#include <vector>

#include "Windows/AllowWindowsPlatformTypes.h"
#include "Microsoft/COMPointer.h"
THIRD_PARTY_INCLUDES_START
#include <objbase.h>
#include <mmreg.h>
#include <sapi.h>
THIRD_PARTY_INCLUDES_END
#include "Windows/HideWindowsPlatformTypes.h"

namespace OpenLegendSpeech
{
namespace
{
struct FSynthesis final : ISynthesis
{
    std::shared_ptr<std::atomic_bool> Cancelled = std::make_shared<std::atomic_bool>(false);
    void Cancel() override { Cancelled->store(true); }
    ~FSynthesis() override { Cancel(); }
};

// Keep only installed Microsoft English voice IDs across COM apartments. Sorting
// avoids recasting when the user changes the Windows default or enumeration order.
struct FWindowsCast
{
    std::vector<std::wstring> Lower, Higher;

    FWindowsCast()
    {
        TComPtr<ISpObjectTokenCategory> Category;
        TComPtr<IEnumSpObjectTokens> Tokens;
        if (FAILED(CoCreateInstance(CLSID_SpObjectTokenCategory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&Category)))
            || FAILED(Category->SetId(SPCAT_VOICES, false))
            || FAILED(Category->EnumTokens(L"Vendor=Microsoft", nullptr, &Tokens))) return;
        for (;;)
        {
            TComPtr<ISpObjectToken> Token;
            ULONG Fetched;
            if (Tokens->Next(1, &Token, &Fetched) != S_OK) break;
            TComPtr<ISpDataKey> Attributes;
            wchar_t* Language = nullptr;
            if (FAILED(Token->OpenKey(L"Attributes", &Attributes))
                || FAILED(Attributes->GetStringValue(L"Language", &Language))) continue;
            const auto Locale = std::wcstoul(Language, nullptr, 16);
            CoTaskMemFree(Language);
            if (PRIMARYLANGID(Locale) != LANG_ENGLISH) continue;
            BOOL Male = false;
            wchar_t* Id = nullptr;
            if (FAILED(Token->MatchesAttributes(L"Gender=Male", &Male)) || FAILED(Token->GetId(&Id))) continue;
            (Male ? Lower : Higher).emplace_back(Id);
            CoTaskMemFree(Id);
        }
        std::sort(Lower.begin(), Lower.end());
        std::sort(Higher.begin(), Higher.end());
    }

    bool Select(ISpVoice& Speaker, unsigned int Variant) const
    {
        const auto& Pool = Higher.empty() || ((Variant & 1) && !Lower.empty()) ? Lower : Higher;
        if (Pool.empty()) return false;
        const auto& Id = Pool[(Variant ? (Variant - 1) / 2 : 0) % Pool.size()];
        TComPtr<ISpObjectToken> Token;
        return SUCCEEDED(CoCreateInstance(CLSID_SpObjectToken, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&Token)))
            && SUCCEEDED(Token->SetId(nullptr, Id.c_str(), false))
            && SUCCEEDED(Speaker.SetVoice(Token));
    }
};

// The mixer owns the only audio buffer and its byte allowance. Give SAPI a
// forward-only PCM stream so it cannot play directly or retain a second clip.
constexpr int SampleRate = 22050;
class FSpeechStream final : public ISpStreamFormat
{
    std::atomic<ULONG> References{1};
    ULONGLONG Position = 0;
    FWrite Output;
    int PlaybackRate;
    std::shared_ptr<std::atomic_bool> Cancelled;

public:
    FSpeechStream(FWrite InOutput, float Pitch, std::shared_ptr<std::atomic_bool> Stop)
        : Output(std::move(InOutput)), PlaybackRate(std::lround(SampleRate * Pitch)), Cancelled(std::move(Stop)) {}

    STDMETHODIMP QueryInterface(REFIID Id, void** Result) override
    {
        if (!Result) return E_POINTER;
        *Result = nullptr;
        if (Id != __uuidof(IUnknown) && Id != __uuidof(ISequentialStream)
            && Id != __uuidof(IStream) && Id != __uuidof(ISpStreamFormat)) return E_NOINTERFACE;
        *Result = static_cast<ISpStreamFormat*>(this);
        AddRef();
        return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return ++References; }
    ULONG STDMETHODCALLTYPE Release() override
    {
        const ULONG Left = --References;
        if (!Left) delete this;
        return Left;
    }
    STDMETHODIMP GetFormat(GUID* Kind, WAVEFORMATEX** Format) override
    {
        if (!Kind || !Format) return E_POINTER;
        *Kind = SPDFID_WaveFormatEx;
        *Format = static_cast<WAVEFORMATEX*>(CoTaskMemAlloc(sizeof(WAVEFORMATEX)));
        if (!*Format) return E_OUTOFMEMORY;
        **Format = { WAVE_FORMAT_PCM, 1, SampleRate, SampleRate * 2, 2, 16, 0 };
        return S_OK;
    }
    STDMETHODIMP Write(const void* Data, ULONG Bytes, ULONG* Written) override
    {
        if (Written) *Written = 0;
        if (Cancelled->load() || Bytes % 2) return E_ABORT;
        if (Bytes && !Output(static_cast<const std::int16_t*>(Data), static_cast<int>(Bytes / 2), PlaybackRate))
        {
            Cancelled->store(true);
            return E_ABORT;
        }
        Position += Bytes;
        if (Written) *Written = Bytes;
        return S_OK;
    }
    STDMETHODIMP Seek(LARGE_INTEGER Offset, DWORD Origin, ULARGE_INTEGER* Result) override
    {
        if (Offset.QuadPart || (Origin == STREAM_SEEK_SET && Position)) return STG_E_INVALIDFUNCTION;
        if (Result) Result->QuadPart = Position;
        return S_OK;
    }
    STDMETHODIMP Stat(STATSTG* Info, DWORD) override
    {
        if (!Info) return E_POINTER;
        *Info = {};
        Info->type = STGTY_STREAM;
        Info->cbSize.QuadPart = Position;
        Info->grfMode = STGM_WRITE;
        return S_OK;
    }
    STDMETHODIMP Commit(DWORD) override { return S_OK; }
    STDMETHODIMP Read(void*, ULONG, ULONG*) override { return STG_E_ACCESSDENIED; }
    STDMETHODIMP Revert() override { return E_NOTIMPL; }
    STDMETHODIMP SetSize(ULARGE_INTEGER) override { return E_NOTIMPL; }
    STDMETHODIMP Clone(IStream**) override { return E_NOTIMPL; }
    STDMETHODIMP CopyTo(IStream*, ULARGE_INTEGER, ULARGE_INTEGER*, ULARGE_INTEGER*) override { return E_NOTIMPL; }
    STDMETHODIMP LockRegion(ULARGE_INTEGER, ULARGE_INTEGER, DWORD) override { return E_NOTIMPL; }
    STDMETHODIMP UnlockRegion(ULARGE_INTEGER, ULARGE_INTEGER, DWORD) override { return E_NOTIMPL; }
};

void Render(const std::string& Text, FVoice Voice, const FWrite& Output, const std::shared_ptr<std::atomic_bool>& Stop)
{
    static const FWindowsCast Voices;
    TComPtr<ISpStreamFormat> Stream;
    Stream.Attach(new FSpeechStream(Output, Voice.Pitch, Stop));
    TComPtr<ISpVoice> Speaker;
    if (FAILED(CoCreateInstance(CLSID_SpVoice, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&Speaker)))
        || !Voices.Select(*Speaker.Get(), Voice.Variant)
        || FAILED(Speaker->SetOutput(Stream, false)) || Stop->load()) return;

    // Approximate cadence after pitch shifting by playback rate. Never let dialogue be
    // interpreted as SAPI markup, even when it starts with '<'.
    Speaker->SetRate(std::lround(5.f * std::log2(Voice.Rate / Voice.Pitch)));
    Speaker->Speak(UTF8_TO_TCHAR(Text.c_str()), SPF_IS_NOT_XML, nullptr);
}
}

std::unique_ptr<ISynthesis> Synthesize(std::string Text, FVoice Voice, FWrite Write)
{
    auto Handle = std::make_unique<FSynthesis>();
    Async(EAsyncExecution::ThreadPool, [Stop = Handle->Cancelled, Words = std::move(Text), Voice, Output = std::move(Write)]
    {
        if (!Stop->load())
        {
            const HRESULT Init = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
            // A pooled worker can already belong to a different COM apartment.
            if (SUCCEEDED(Init) || Init == RPC_E_CHANGED_MODE) Render(Words, Voice, Output, Stop);
            if (SUCCEEDED(Init)) CoUninitialize();
        }
        Output(nullptr, 0, 0);
    });
    return Handle;
}
}
