#include "OpenLegendSnowTrail.h"

#include "Engine/TextureRenderTarget2D.h"
#include "OpenLegendWeather.h"
#include "RenderingThread.h"
#include "RHICommandList.h"
#include "TextureResource.h"

namespace
{
    // The surface shaders know the side too: OLTrail in tools/WeatherSurface.ush.
    constexpr int32 TrailSide = 1024;
    constexpr double TrailReach = 4000.;
    constexpr double TrailTexel = TrailReach / TrailSide;
    constexpr int32 SlideTexels = 32;  // 1.25 m.
    constexpr int32 SlideBeyond = 64;  // Walking back and forth must not slide it every step.
    constexpr float ThinnestSnow = .4f;
    constexpr float FillSeconds = 110.f; // Real seconds for the heaviest snowfall to hide a track.
    constexpr int32 FillLevels = 3;
    constexpr int32 MostWalkers = 48;

    FIntPoint TrailCornerAround(const FVector& Place)
    {
        const auto Snap = [](double Centimetres)
        {
            return FMath::RoundToInt32(Centimetres / (TrailTexel * SlideTexels)) * SlideTexels - TrailSide / 2;
        };
        return FIntPoint(Snap(Place.X), Snap(Place.Y));
    }
}

void UOpenLegendSnowTrail::BeginPlay()
{
    Super::BeginPlay();
    Picture = LoadOpenLegendWeatherAsset<UTextureRenderTarget2D>(TEXT("SnowTrail"));
    if (!Picture) return;
    if (Picture->SizeX != TrailSide || Picture->SizeY != TrailSide || Picture->GetFormat() != PF_R8G8)
        Picture->InitCustomFormat(TrailSide, TrailSide, PF_R8G8, true);
    // A new render target clears itself on first use, which would erase the first steps.
    Picture->UpdateResourceImmediate(true);
}

void UOpenLegendSnowTrail::Forget()
{
    Marks.Empty();
    Walkers.Reset();
    Changed = FIntRect();
    Filling = 0.f;
    Area.A = 0.f;
}

void UOpenLegendSnowTrail::Stepped(const FVector& Foot, float RadiusCentimetres, float Snow)
{
    if (!Picture || Snow < ThinnestSnow || RadiusCentimetres <= 0.f) return;
    const FVector2D At(Foot);
    FWalker* Walker = nullptr;
    double Nearest = FMath::Square(150.);
    for (auto& Known : Walkers)
    {
        const double Away = FVector2D::DistSquared(Known.Foot, At);
        if (Away >= Nearest || FMath::Abs(Known.Radius - RadiusCentimetres) > 1.f) continue;
        Nearest = Away;
        Walker = &Known;
    }
    if (!Walker)
    {
        // The oldest walker has most likely left. Losing one costs a single step.
        if (Walkers.Num() >= MostWalkers) Walkers.RemoveAt(0);
        Walkers.Add({At, RadiusCentimetres, false});
        return;
    }
    const double Stride = FMath::Clamp(1.5 * RadiusCentimetres, 9., 46.);
    const FVector2D Along = (At - Walker->Foot).GetSafeNormal();
    const FVector2D Across(-Along.Y, Along.X);
    // Thin snow shows a print. Deep snow is also ploughed aside by the legs.
    const float Depth = FMath::Min(1.f, .45f + Snow / 12.f);
    const float Ploughed = .5f * FMath::SmoothStep(6.f, 24.f, Snow);
    // One slow frame can carry a walker over several strides, and each leaves its step.
    for (double Way = FMath::Sqrt(Nearest); Way >= Stride; Way -= Stride)
    {
        Walker->Foot += Along * Stride;
        Walker->bLeft = !Walker->bLeft;
        if (Ploughed > 0.f)
            Press(Walker->Foot - Along * (.5 * Stride), Along, float(Stride), RadiusCentimetres * .85f, Ploughed);
        Press(Walker->Foot + Across * (RadiusCentimetres * (Walker->bLeft ? .38 : -.38)), Along,
            FMath::Clamp(.60f * RadiusCentimetres, 4.5f, 24.f), FMath::Clamp(.30f * RadiusCentimetres, 3.5f, 14.f), Depth);
    }
}

void UOpenLegendSnowTrail::Press(const FVector2D& At, const FVector2D& Along, float HalfLong, float HalfWide, float Depth)
{
    constexpr float RimReach = 1.75f;
    const FVector2D Middle = At / TrailTexel - FVector2D(Corner);
    const double Span = RimReach * FMath::Max(HalfLong, HalfWide) / TrailTexel + 1.;
    FIntRect Touched(FMath::FloorToInt32(Middle.X - Span), FMath::FloorToInt32(Middle.Y - Span),
        FMath::CeilToInt32(Middle.X + Span), FMath::CeilToInt32(Middle.Y + Span));
    Touched.Clip(FIntRect(0, 0, TrailSide, TrailSide));
    if (Touched.Width() <= 0 || Touched.Height() <= 0) return;
    if (Marks.IsEmpty())
    {
        // The picture may still hold tracks from the last snow.
        Marks.SetNumZeroed(TrailSide * TrailSide * 2);
        Changed = FIntRect(0, 0, TrailSide, TrailSide);
    }
    for (int32 Y = Touched.Min.Y; Y < Touched.Max.Y; ++Y)
    for (int32 X = Touched.Min.X; X < Touched.Max.X; ++X)
    {
        const FVector2D Off = (FVector2D(X + .5, Y + .5) - Middle) * TrailTexel;
        const float Long = float(Off.Dot(Along)) / HalfLong;
        const float Wide = float(Off.X * Along.Y - Off.Y * Along.X) / HalfWide;
        const float Range = FMath::Sqrt(Long * Long + Wide * Wide);
        // Rounded all the way down. A flat floor with steep walls is lit as a dark ring.
        const float Hollow = Depth * (1.f - FMath::SmoothStep(0.f, 1.2f, Range));
        const float Rim = .75f * Depth * FMath::SmoothStep(.8f, 1.15f, Range)
            * (1.f - FMath::SmoothStep(1.15f, RimReach, Range));
        uint8* Mark = &Marks[(Y * TrailSide + X) * 2];
        Mark[0] = FMath::Max(Mark[0], uint8(255.f * Hollow));
        // A later step flattens the rim of an earlier one.
        const float Left = 1.f - Mark[0] / 255.f;
        Mark[1] = uint8(FMath::Min(float(FMath::Max(Mark[1], uint8(255.f * Rim))), 255.f * Left));
    }
    if (Changed.Area() > 0) Changed.Union(Touched);
    else Changed = Touched;
}

void UOpenLegendSnowTrail::Follow(const FVector& Place)
{
    const FIntPoint Next = TrailCornerAround(Place);
    const FIntPoint Slide = Next - Corner;
    const int32 Far = FMath::Max(FMath::Abs(Slide.X), FMath::Abs(Slide.Y));
    if (Far < SlideBeyond) return;
    Corner = Next;
    if (Marks.IsEmpty()) return;
    TArray<uint8> Slid;
    Slid.SetNumZeroed(Marks.Num());
    const int32 Kept = TrailSide - FMath::Abs(Slide.X);
    if (Far < TrailSide)
        for (int32 Y = FMath::Max(0, -Slide.Y); Y < FMath::Min(TrailSide, TrailSide - Slide.Y); ++Y)
            FMemory::Memcpy(&Slid[(Y * TrailSide + FMath::Max(0, -Slide.X)) * 2],
                &Marks[((Y + Slide.Y) * TrailSide + FMath::Max(0, Slide.X)) * 2], Kept * 2);
    Marks = MoveTemp(Slid);
    Changed = FIntRect(0, 0, TrailSide, TrailSide);
}

void UOpenLegendSnowTrail::Fill(int32 Levels)
{
    uint8 Deepest = 0;
    for (uint8& Mark : Marks)
    {
        Mark = Mark > Levels ? uint8(Mark - Levels) : uint8(0);
        Deepest = FMath::Max(Deepest, Mark);
    }
    if (Deepest) Changed = FIntRect(0, 0, TrailSide, TrailSide);
    else Forget();
}

void UOpenLegendSnowTrail::Send()
{
    auto* Target = Picture->GameThread_GetRenderTargetResource();
    if (!Target) return;
    const FIntRect Part = Changed;
    Changed = FIntRect();
    const int32 Pitch = Part.Width() * 2;
    TArray<uint8> Rows;
    Rows.SetNumUninitialized(Pitch * Part.Height());
    for (int32 Row = 0; Row < Part.Height(); ++Row)
        FMemory::Memcpy(&Rows[Row * Pitch], &Marks[((Part.Min.Y + Row) * TrailSide + Part.Min.X) * 2], Pitch);
    ENQUEUE_RENDER_COMMAND(OpenLegendSnowTrail)(
        [Target, Part, Pitch, Rows = MoveTemp(Rows)](FRHICommandListImmediate& RHICmdList)
        {
            FRHITexture* Texture = Target->GetRenderTargetTexture();
            if (!Texture) return;
            RHICmdList.Transition(FRHITransitionInfo(Texture, ERHIAccess::Unknown, ERHIAccess::CopyDest));
            RHICmdList.UpdateTexture2D(Texture, 0, FUpdateTextureRegion2D(Part.Min.X, Part.Min.Y, 0, 0,
                Part.Width(), Part.Height()), Pitch, Rows.GetData());
            RHICmdList.Transition(FRHITransitionInfo(Texture, ERHIAccess::CopyDest, ERHIAccess::SRVMask));
        });
}

void UOpenLegendSnowTrail::Show(const FOpenLegendWeatherFrame& Frame)
{
    if (!Picture) return;
    if (Frame.Air.SnowCentimetres < ThinnestSnow)
    {
        if (Area.A > 0.f || !Walkers.IsEmpty()) Forget();
        return;
    }
    Follow(Frame.Place);
    if (!Marks.IsEmpty())
    {
        Filling += 255.f / FillSeconds * Frame.Air.Snow * Frame.Seconds;
        if (Filling >= FillLevels)
        {
            Filling -= FillLevels;
            Fill(FillLevels);
        }
    }
    if (Changed.Area() > 0) Send();
    const FVector2D Middle = (FVector2D(Corner) + FVector2D(TrailSide * .5)) * TrailTexel;
    Area = FLinearColor(float(Middle.X), float(Middle.Y), float(1. / TrailReach), Marks.IsEmpty() ? 0.f : 1.f);
}
