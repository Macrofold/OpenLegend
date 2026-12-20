#pragma once

#include "CoreMinimal.h"
#include "HAL/Runnable.h"
#include "HAL/ThreadSafeBool.h"
#include "HAL/CriticalSection.h"
#include <atomic>

class FRunnableThread;
class FJsonObject;
struct curl_slist;

/** Curl and its request handles live on a single I/O thread. Data crosses to the game thread in bounded byte buffers. */
struct FOpenLegendHttpCall
{
    struct FDelivery
    {
        TArray<uint8> Bytes;
        FString Type;
        FString VoiceStream;
        FString Cookie;
        int32 Status = 0;
        double EventBytesReceivedAt = 0;
        bool bDone = false;
    };

    FOpenLegendHttpCall(FString Url, FString Origin, FString Connection, FString Cookie,
                        FString Scope, FString Body, bool bPost, bool bEvents,
                        double Timeout, int32 BufferBytes, bool bVoice = false);
    ~FOpenLegendHttpCall();
    FDelivery Take();
    void Cancel();
    void SetInput(TSharedPtr<FJsonObject> Packet, double MovementDeadline, double ReleaseDeadline, bool bUrgent);
    bool CancelMovement();

private:
    friend class FOpenLegendHttp;
    bool Begin(void* Multi);
    void End(void* Multi, bool bSucceeded);
    static SIZE_T ReadHeader(char* Text, SIZE_T Size, SIZE_T Count, void* Context);
    static SIZE_T ReadBody(char* Data, SIZE_T Size, SIZE_T Count, void* Context);

    const FString Url;
    const FString Origin;
    const FString Connection;
    const FString Cookie;
    const FString Scope;
    FString Body;
    TSharedPtr<FJsonObject> Input;
    double MovementUntil = 0., ReleaseUntil = 0.;
    bool bPriority = false;
    std::atomic_bool bMovementTaken{false};
    const bool bPost;
    const bool bEvents;
    const bool bVoice;
    int32 VoiceBytes = 0;
    const double Timeout;
    const int32 BufferBytes;
    FCriticalSection Lock;
    FDelivery Delivery;
    void* ActiveVoiceMulti = nullptr;
    FThreadSafeBool bCanceled = false;
    void* Handle = nullptr;
    curl_slist* Headers = nullptr;
};

class FOpenLegendHttp final : private FRunnable
{
public:
    FOpenLegendHttp();
    ~FOpenLegendHttp() override;
    bool IsReady() const { return Thread != nullptr; }
    void Start(TSharedRef<FOpenLegendHttpCall, ESPMode::ThreadSafe> Call);
    void Wake();

private:
    uint32 Run() override;

    FCriticalSection Lock;
    TArray<TSharedRef<FOpenLegendHttpCall, ESPMode::ThreadSafe>> Pending;
    void* MultiHandle = nullptr;
    bool bCurlInitialized = false;
    FRunnableThread* Thread = nullptr;
    FThreadSafeBool bStop = false;
};
