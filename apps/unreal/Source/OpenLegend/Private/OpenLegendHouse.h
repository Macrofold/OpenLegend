#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"
#include "OpenLegendHouseMesh.h"

class AOpenLegendScene;
class SVerticalBox;
class SWidget;
class UOpenLegendSession;

// Drawing a building on the ground and raising it one step at a time.
//
// The server owns every rule. This class turns pointer and key input into a
// rectangle and its openings, asks the server which parts that makes, and draws
// the answer. It keeps no copy of the bay, support or material rules: a bay is
// whatever wall part the server returned there.
//
// An untouched plan lives only here. The first finished step saves it with the
// building, and from then on the plan and its revision come from the view.
// docs/projects/construction-tech-design.md#planning-in-the-client
struct FOpenLegendHouseHost
{
    TFunction<UOpenLegendSession*()> Session;
    TFunction<AOpenLegendScene*()> Scene;
    TFunction<bool()> CanSubmit;
    TFunction<bool(TSharedPtr<FJsonObject>)> Submit;
    TFunction<void()> StopWork;
    TFunction<void()> CloseMenu;
};

// The world under the pointer, in wire meters.
struct FOpenLegendGroundPointer
{
    FVector2D Cursor = FVector2D::ZeroVector;
    FVector Start = FVector::ZeroVector, Ray = FVector::ForwardVector;
    // Standable ground, when nothing else is in front of it.
    TOptional<FVector> Ground;
    FString Surface;
    // How far away the first solid thing is.
    double Reach = TNumericLimits<double>::Max();
};

class FOpenLegendHouse final : public TSharedFromThis<FOpenLegendHouse>
{
public:
    explicit FOpenLegendHouse(FOpenLegendHouseHost Host);

    // Add this world's building to the menu.
    void AddChoices(SVerticalBox& Rows, const OpenLegend::FObject& Catalogue);
    TSharedRef<SWidget> Panel();

    bool IsOpen() const { return Stage != EStage::Closed; }
    bool IsDrawing() const { return Stage == EStage::Corner || Stage == EStage::Opposite; }
    // The pointer is on the plan, so what stands behind it should not answer.
    bool HasPointer() const { return IsDrawing() || !PointedStep.IsEmpty(); }
    bool Escape();
    bool Key(const FKey& Key, bool bRepeat);
    // True when this press belongs to the plan instead of the world behind it.
    bool Press(const FOpenLegendGroundPointer& Pointer);
    void Release(const TOptional<FOpenLegendGroundPointer>& Pointer);
    bool HoldsPress() const { return bPressed; }
    void Tick(const TOptional<FOpenLegendGroundPointer>& Pointer);
    // The player chose to walk somewhere, so work does not continue by itself.
    void PlayerMoved() { bKeepBuilding = false; }
    void AcceptView(const OpenLegend::FObject& View);
    void FinishCommand(const OpenLegend::FObject& Command, TOptional<bool> Accepted, const FString& Message);
    void Clear();

private:
    enum class EStage : uint8 { Closed, Corner, Opposite, Planned };
    enum class EWork : uint8 { None, Asked, Under };
    struct FGhost
    {
        OpenLegend::FHousePart Part;
        FString Step;
        bool bReady = false;
        double Born = 0;
    };
    struct FBay { int32 Wall = 0, Index = 0; bool operator==(const FBay&) const = default; };
    struct FOpening { FBay Bay; bool bDoor = true; };
    struct FMaterial { FString Name; int32 Needed = 0, Carried = 0; };

    void Begin();
    void Resume(const FString& Root);
    void Show(EStage Next);
    void AimAt(const FOpenLegendGroundPointer& Pointer);
    void SetOpposite(const FVector2D& Far);
    void FinishRectangle();
    TOptional<FBay> BayOf(const FGhost& Ghost) const;
    bool AddFirstDoor();
    void CycleOpening(const FBay& Bay);
    const FGhost* GhostUnder(const FOpenLegendGroundPointer& Pointer) const;
    bool CanPick(const FGhost& Ghost) const;
    void Recheck(double Delay);
    void RequestCheck();
    void AcceptCheck(int32 Code, const OpenLegend::FObject& Result);
    void Build(const FString& Step);
    void StopBuilding();
    void StepFinished(const OpenLegend::FObject& Assembly);
    void Redraw();
    void RefreshMaterials();
    bool CanBuild() const;
    bool IsPaused() const;
    OpenLegend::FObject View() const;
    TSharedRef<FJsonObject> Request(const FString& Step) const;
    FText Size() const;
    FText Status() const;
    FText Hint() const;

    FOpenLegendHouseHost Host;
    OpenLegend::FObject Definition;
    FString Name, Owner;
    double WallHeight = 0, Span = 0, LongestWall = 0;

    EStage Stage = EStage::Closed;
    // The first corner, then the lowest corner of the finished rectangle.
    FVector Corner = FVector::ZeroVector, Site = FVector::ZeroVector;
    FString Surface;
    FIntPoint Extent = FIntPoint::ZeroValue; // Centimeters along world x and z.
    TArray<FOpening> Openings;
    bool bChoseOpenings = false;
    // Set once a part stands.
    FString Root;
    double Revision = -1, CarriedRevision = -1;

    FVector2D LastCursor = FVector2D::ZeroVector, PressedAt = FVector2D::ZeroVector;
    FVector LastRay = FVector::ForwardVector;
    TOptional<FVector> Aim; // Where a keyboard or pointer corner would go.
    FString AimSurface, PointedStep, PressedStep;
    bool bPressed = false, bKeyAim = false;

    TArray<FGhost> Ghosts;
    TArray<FMaterial> Materials;
    // Stopped says why the last work ended early. A new check does not clear it.
    FString NextStep, Problem, Refusal, Stopped;
    int32 StepsLeft = 0;
    bool bPlanProblem = false, bChecked = false, bStale = false, bChecking = false;
    double CheckAt = 0, DrawnAt = 0;
    uint64 Check = 0;

    EWork Work = EWork::None;
    OpenLegend::FObject Submitted;
    double WorkSince = 0, WorkEnded = 0;
    bool bKeepBuilding = false, bSawAction = false, bOpened = false;

    TSharedPtr<SVerticalBox> MaterialRows;
};
