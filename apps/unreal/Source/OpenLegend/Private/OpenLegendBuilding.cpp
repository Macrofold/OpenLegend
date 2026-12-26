#include "OpenLegendPlayer.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendScene.h"
#include "OpenLegendGlass.h"
#include "Widgets/Layout/SBox.h"

#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

namespace
{
constexpr double PreviewDelay = .18;
constexpr double KeyboardStep = 16.;

FString PlacementStatus(bool bAssembly, const FString& Status)
{
    return FString(bAssembly
        ? TEXT("Click a site or use the arrow keys. Q/E rotate the plan. Enter reviews it. Escape cancels.")
        : TEXT("Click a site or use the arrow keys. Enter reviews it. Escape cancels.")) + TEXT("\n") + Status;
}

TSharedRef<STextBlock> BuildText(const FString& Text, bool bMuted = false)
{
    const auto& Style = FMenuStyle::Get();
    return SNew(STextBlock).Font(Style.Body(10.5f)).ColorAndOpacity(bMuted ? Style.Muted : Style.Ink)
        .Text(FText::FromString(Text)).AutoWrapText(true).LineHeightPercentage(1.15f);
}

bool IsBuildingPaused(const UOpenLegendSession* Session)
{
    return Session && Bool(Object(Session->GetView(), TEXT("clock")), TEXT("paused"));
}

void BuildLabel(SVerticalBox& Panel, const FString& Text)
{
    if (!Text.IsEmpty()) Panel.AddSlot().AutoHeight().Padding(0, 0, 0, 10)[BuildText(Text)];
}

bool CanReviewMaterials(const FObject& Materials)
{
    if (!Materials) return true;
    const auto& Lines = Array(Materials, TEXT("materials"));
    if (Lines.IsEmpty() || String(Materials, TEXT("digest")).IsEmpty()) return false;
    for (const auto& Entry : Lines)
    {
        const auto Line = Record(Entry);
        if (String(Line, TEXT("name")).IsEmpty() || String(Line, TEXT("concern")).IsEmpty()) return false;
    }
    return true;
}

FString BuildCost(const FString& Name, double Quantity)
{
    return FString::Printf(TEXT("%s × %s"), *FText::AsNumber(Quantity).ToString(), *Name);
}
}

TSharedRef<SWidget> AOpenLegendPlayer::BuildConstructionPanel()
{
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(BoundaryBuildChoices, SVerticalBox)]
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(BuildChoices, SVerticalBox)]
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(CampBuildChoices, SVerticalBox)];
}

void AOpenLegendPlayer::ReadBuildChoices()
{
    ResetBuildDraft();
    if (!BuildChoices || !CampBuildChoices || !Session()) return;
    const uint64 Generation = ++BuildRequest;
    const auto View = Session()->GetView();
    const auto Scope = String(Object(View, TEXT("access")), TEXT("scope"));
    const auto Timeline = String(View, TEXT("saveTimeline"));
    const bool bRetain = SameWireText(Scope, BuildScope) && SameWireText(Timeline, BuildTimeline);
    BuildScope = Scope;
    BuildTimeline = Timeline;
    BoundaryBuildChoices->SetVisibility(EVisibility::Visible);
    ReadBoundaryBuildChoices();
    const TWeakObjectPtr<AOpenLegendPlayer> Weak(this);
    const auto Read = [&](EOpenLegendRead Observation, bool bAssembly, const TSharedPtr<SVerticalBox>& Panel)
    {
        if (!bRetain || Panel->NumSlots() == 0)
        {
            Panel->ClearChildren();
            Panel->AddSlot().AutoHeight().Padding(0, 8)[BuildText(TEXT("Reading building choices…"), true)];
        }
        const auto Arrived = [Weak, Generation, Panel, bAssembly](int32 Code, FObject Result)
        {
            auto* Player = Weak.Get();
            if (!Player || !Player->BuildOwnsCurrentView() || !Player->BuildRequestIsCurrent(Generation)) return;
            Panel->ClearChildren();
            if (Code != 200 || !Result)
            {
                BuildLabel(*Panel, bAssembly ? TEXT("Building plans could not be read.") : TEXT("Fires and workshop pieces could not be read."));
                return;
            }
            const auto Suggested = Object(Result, TEXT("suggested"));
            const bool bAuthorized = Bool(Result, TEXT("authorized"));
            const auto& Style = FMenuStyle::Get();
            const auto& Choices = Array(Result, TEXT("choices"));
            if (!bAssembly && Choices.IsEmpty() && String(Result, TEXT("boundaryLabel")).IsEmpty())
                BuildLabel(*Panel, TEXT("You can’t place a fire or a workshop piece here."));
            const auto Loose = Object(Player->Session()->GetView(), TEXT("craftStock"));
            FString Group;
            for (const auto& Entry : Choices)
            {
                const auto Choice = Record(Entry);
                if (!Object(Choice, TEXT("definition"))) continue;
                const auto Name = String(Choice, TEXT("name"));
                const auto Kind = String(Choice, TEXT("kind"));
                // The offer carries the picture of its action, which is a fire for all of these.
                const auto Glyph = Kind == TEXT("workshop") || Kind == TEXT("wall") ? FString(TEXT("ui-build"))
                    : String(Choice, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
                const bool bAllowed = bAssembly ? Bool(Choice, TEXT("authorized")) : bAuthorized;
                if (!bAssembly && !SameWireText(Kind, Group))
                {
                    Group = Kind;
                    Panel->AddSlot().AutoHeight().Padding(0, 10, 0, 4)[SNew(STextBlock).Font(Style.Title(15)).ColorAndOpacity(Style.Gold)
                        .Text(FText::FromString(Kind == TEXT("workshop") ? TEXT("Workshop") : Kind == TEXT("wall") ? TEXT("Walls") : TEXT("Fires")))];
                }
                Panel->AddSlot().AutoHeight().Padding(0, 6, 0, 10)[SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)[SNew(SBox)
                        .WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Style.Icon(*Glyph))]]
                    + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Font(Style.Eyebrow(10.5f)).ColorAndOpacity(Style.Ink)
                        .Text(FText::FromString(Name)).AutoWrapText(true)]];
                BuildLabel(*Panel, String(Choice, TEXT("description")));
                for (const auto& Value : Array(Choice, TEXT("inputs")))
                {
                    const auto Input = Record(Value);
                    FString Cost = BuildCost(String(Input, TEXT("name")), NumberOr(Input, TEXT("quantity"), 0));
                    double Available = NumberOr(Loose, *String(Input, TEXT("definitionId")), 0);
                    if (Number(Input, TEXT("available"), Available) || !bAssembly)
                        Cost += FString::Printf(TEXT(" (%s free in your pack)"), *FText::AsNumber(Available).ToString());
                    BuildLabel(*Panel, Cost);
                }
                if (bAssembly)
                {
                    TArray<FString> Tools;
                    for (const auto& Value : Array(Choice, TEXT("tools")))
                    {
                        FString ToolName;
                        if (Value && Value->TryGetString(ToolName)) Tools.Add(MoveTemp(ToolName));
                    }
                    if (!Tools.IsEmpty())
                        BuildLabel(*Panel, FString::Join(Tools, TEXT(" or ")) + TEXT(" (tool you keep)"));
                    if (bAuthorized && !bAllowed) BuildLabel(*Panel, String(Choice, TEXT("reason")));
                }
                const double Work = NumberOr(Choice, TEXT("workSeconds"), 0);
                const bool bWall = Kind == TEXT("wall");
                if (Work > 0) BuildLabel(*Panel, FText::AsNumber(Work).ToString()
                    + (bWall ? TEXT(" game seconds of work for each section, plus walking.") : TEXT(" game seconds of work, plus walking.")));
                BuildLabel(*Panel, String(Choice, TEXT("help")));

                const auto CanPick = [Weak, Generation, bAllowed] {
                    const auto* Owner = Weak.Get();
                    return Owner && bAllowed && Owner->BuildOwnsCurrentView() && Owner->BuildRequestIsCurrent(Generation)
                        && Owner->CanSubmitCommand() && !IsBuildingPaused(Owner->Session());
                };
                const FString Label = bWall ? TEXT("Mark a line") : TEXT("Choose a place");
                const auto Choose = SNew(SMenuCrestButton).Text(FText::FromString(Label))
                    .AccessibleText(FText::FromString(Label + TEXT(" for ") + Name))
                    .OnClicked_Lambda([Weak, Choice, Suggested, bAssembly, CanPick] {
                        if (auto* Owner = Weak.Get(); Owner && CanPick()) Owner->BeginBuildPlacement(Choice, Suggested, bAssembly);
                        return FReply::Handled();
                    });
                Choose->SetEnabled(TAttribute<bool>::CreateLambda(CanPick));
                Panel->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[SNew(SBox).MinDesiredHeight(36)[Choose]];
            }
            if (!bAuthorized) BuildLabel(*Panel, String(Result, TEXT("reason")));
            if (!bAssembly)
                Panel->AddSlot().AutoHeight()[SNew(SBox).Visibility_Lambda([Weak] {
                    return Weak.IsValid() && IsBuildingPaused(Weak->Session()) ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
                })[BuildText(TEXT("Resume the world to choose a place or start work."), true)]];
        };
        if (!Session()->ReadGet(Observation, {}, Arrived, [Weak, Generation] {
            const auto* Player = Weak.Get();
            return Player && Player->BuildOwnsCurrentView() && Player->BuildRequestIsCurrent(Generation);
        })) Arrived(0, nullptr);
    };
    Read(EOpenLegendRead::Hearths, false, BuildChoices);
    Read(EOpenLegendRead::Assemblies, true, CampBuildChoices);
}

bool AOpenLegendPlayer::BuildOwnsCurrentView() const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    return View && MenuPage == EOpenLegendMenuPage::Building
        && BuildTimeline.Equals(String(View, TEXT("saveTimeline")), ESearchCase::CaseSensitive)
        && BuildScope.Equals(String(Object(View, TEXT("access")), TEXT("scope")), ESearchCase::CaseSensitive);
}

bool AOpenLegendPlayer::BuildRequestIsCurrent(uint64 Request) const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    return View && (bPickingBuildSite || MenuPage == EOpenLegendMenuPage::Building) && Request == BuildRequest
        && SameWireText(BuildTimeline, String(View, TEXT("saveTimeline")))
        && SameWireText(BuildScope, String(Object(View, TEXT("access")), TEXT("scope")));
}

void AOpenLegendPlayer::BeginBuildPlacement(const FObject& Choice, const FObject& Suggested, bool bAssembly)
{
    const auto Definition = Object(Choice, TEXT("definition"));
    if (!Definition || !CanSubmitCommand() || !ShowMenu(EOpenLegendMenuPage::Closed)) return;
    auto& Draft = BuildDraft.Emplace();
    Draft.Definition = Definition;
    Draft.Action = String(Choice, TEXT("actionLabel"));
    Draft.bAssembly = bAssembly;
    bPickingBuildSite = true;
    FSlateApplication::Get().SetAllUserFocusToGameViewport();

    const auto* Client = GetWorld()->GetGameViewport();
    const FVector2D ViewSize = Client && Client->Viewport ? FVector2D(Client->Viewport->GetSizeXY()) : FVector2D::ZeroVector;
    Draft.Cursor = ViewSize * .5;
    FVector2D Pointer, Screen;
    if (ReadPickCursor(Pointer, Screen)) Draft.LastPointer = Pointer;
    if (String(Choice, TEXT("kind")) == TEXT("wall")) return BeginWallLine(Choice);
    FVector Site;
    if (const FString Support = String(Suggested, TEXT("surfaceId")); !Support.IsEmpty() && Point(Suggested, Site)
        && ProjectWorldLocationToScreen(ToScene(Site), Screen) && Screen.X >= 0 && Screen.Y >= 0
        && Screen.X < ViewSize.X && Screen.Y < ViewSize.Y)
    {
        Draft.Cursor = Screen;
        Draft.Site = FBuildSite{Site, Support};
        QueueBuildPreview(0);
    }
    else PickBuildSite(Draft.Cursor);
}

void AOpenLegendPlayer::PickBuildSite(const FVector2D& Cursor)
{
    if (!BuildDraft) return;
    auto& Draft = *BuildDraft;
    if (Draft.Wall) return MarkWallLine(Cursor);
    Draft.Cursor = Cursor;
    const auto Hit = TraceSelection(Cursor);
    const auto Site = Hit && !Hit->Surface.IsEmpty()
        ? TOptional<FBuildSite>(FBuildSite{Hit->Position, Hit->Surface}) : TOptional<FBuildSite>();
    if (!Draft.Revision || Draft.Site != Site)
    {
        Draft.Site = Site;
        QueueBuildPreview(PreviewDelay);
    }
}

void AOpenLegendPlayer::QueueBuildPreview(double Delay)
{
    if (!BuildDraft) return;
    auto& Draft = *BuildDraft;
    if (Draft.Wall) RestartWallCheck();
    ++Draft.Revision;
    Draft.Preview.Reset();
    Draft.CheckAt = FPlatformTime::Seconds() + Delay;
    Draft.Status = Draft.Site ? TEXT("Checking this site…") : TEXT("There is no supported ground at that point.");
    if (Draft.Wall) ShowWallLine();
    else if (Scene) Scene->ShowConstructionPreview(nullptr);
    if (bPickingBuildSite) Outcome = PlacementStatus(Draft.bAssembly, Draft.Status);
    else if (BuildOwnsCurrentView()) ShowBuildReview();
}

TSharedPtr<FJsonObject> AOpenLegendPlayer::MakeBuildPlan() const
{
    if (!BuildDraft || !BuildDraft->Site) return {};
    const auto& Draft = *BuildDraft;
    auto Plan = MakeShared<FJsonObject>();
    auto Point = EncodePoint(Draft.Site->Position);
    Point->SetStringField(TEXT("surfaceId"), Draft.Site->Support);
    Plan->SetObjectField(TEXT("definition"), MakeShared<FJsonObject>(*Draft.Definition));
    Plan->SetObjectField(TEXT("site"), Point);
    if (Draft.bAssembly) Plan->SetNumberField(TEXT("orientation"), Draft.Orientation);
    return Plan;
}

void AOpenLegendPlayer::UpdateBuildPlacement()
{
    if (!BuildDraft) return;
    auto& Draft = *BuildDraft;
    if (bPickingBuildSite && CanPick() && IsPointerOverWorld())
    {
        FVector2D Pointer, Screen;
        if (ReadPickCursor(Pointer, Screen) && (!Draft.LastPointer || *Draft.LastPointer != Pointer))
        {
            Draft.LastPointer = Pointer;
            PickBuildSite(Pointer);
        }
    }
    if (Draft.Wall && bPickingBuildSite) return;
    if (!Draft.Site || Draft.bChecking || Draft.Checked == Draft.Revision || FPlatformTime::Seconds() < Draft.CheckAt) return;
    const uint64 Request = BuildRequest, Revision = Draft.Revision;
    if (!BuildRequestIsCurrent(Request)) return;
    const TWeakObjectPtr<AOpenLegendPlayer> Weak(this);
    const auto Complete = [Weak, Request, Revision](int32 Code, FObject Result)
    {
        auto* Player = Weak.Get();
        if (!Player || !Player->BuildDraft || !Player->BuildRequestIsCurrent(Request)) return;
        auto& Current = *Player->BuildDraft;
        Current.bChecking = false;
        if (Current.Revision != Revision) return;
        Current.Checked = Revision;
        if (Code != 200) Result.Reset();
        if (Current.Wall && !Player->CheckWallSection(Result)) return;
        Current.Preview = Result;
        const auto Materials = Object(Current.Preview, TEXT("materialReview"));
        if (Bool(Current.Preview, TEXT("ok")) && !CanReviewMaterials(Materials))
        {
            Current.Preview.Reset();
            Current.Status = TEXT("Could not review the materials for this work.");
        }
        else Current.Status = Bool(Current.Preview, TEXT("ok"))
            ? FString(String(Result, TEXT("code")) == TEXT("hearth-route-on-start")
                ? TEXT("Start will check whether you can reach this spot.")
                : TEXT("Ready to build here."))
            : String(Result, TEXT("message"));
        if (Current.Status.IsEmpty()) Current.Status = TEXT("This site is unavailable for review.");
        if (const int32 Blocked = Current.Wall ? Current.Wall->Blocked : 0; Blocked && Bool(Current.Preview, TEXT("ok")))
            Current.Status = Blocked == 1 ? FString(TEXT("The wall can't stand at 1 section, marked with a cross. The rest can be built."))
                : FString::Printf(TEXT("The wall can't stand at %d sections, marked with crosses. The rest can be built."), Blocked);
        if (Player->Scene && !Current.Wall) Player->Scene->ShowConstructionPreview(Current.Preview);
        if (Player->bPickingBuildSite) Player->Outcome = PlacementStatus(Current.bAssembly, Current.Status);
        else if (Player->BuildOwnsCurrentView()) Player->ShowBuildReview();
    };
    Draft.bChecking = true;
    const auto Observation = Draft.bAssembly ? EOpenLegendRead::AssemblyPreview : EOpenLegendRead::HearthPreview;
    if (!Session()->Read(Observation, MakeBuildPlan(), Complete, [Weak, Request] {
        const auto* Player = Weak.Get();
        return Player && Player->BuildDraft && Player->BuildRequestIsCurrent(Request);
    })) Complete(0, nullptr);
}

bool AOpenLegendPlayer::CanStartBuild() const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    return BuildDraft && BuildDraft->Site && !BuildDraft->SubmittedCommand && BuildDraft->Checked == BuildDraft->Revision
        && Bool(BuildDraft->Preview, TEXT("ok")) && BuildRequestIsCurrent(BuildRequest) && CanSubmitCommand()
        && !Bool(Object(View, TEXT("clock")), TEXT("paused"));
}

void AOpenLegendPlayer::FinishBuildRequest(const FObject& Original, TOptional<bool> Accepted, const FString& Code, const FString& Message)
{
    // The result and its recovery lookup retain the same local command object.
    const auto Command = Object(Original, TEXT("command"));
    const bool bReviewed = BuildDraft && BuildDraft->SubmittedCommand && BuildDraft->SubmittedCommand == Command;
    // The review below tells the player why a wall can't start.
    if (bReviewed && !Accepted.Get(false) && WallWork && WallWork->Asked == Command) WallWork.Reset();
    AnswerWallSection(Command, Accepted, Code, Message);
    if (!bReviewed) return;
    auto& Draft = *BuildDraft;
    Draft.SubmittedCommand.Reset();
    if (Accepted.Get(false))
    {
        ShowMenu(EOpenLegendMenuPage::Closed);
        return;
    }
    if (!Accepted)
    {
        // A fresh preview describes the site now. It cannot confirm that the
        // earlier command started work, and it never submits another build.
        if (BuildOwnsCurrentView()) QueueBuildPreview(0);
        ShowOutcome(TEXT("The game could not confirm that building started."));
        return;
    }
    // Something came into the way of the first section since the check. Look at the line again.
    if (Draft.Wall && IsPlaceRefused(Code) && BuildOwnsCurrentView()) return QueueBuildPreview(0);
    Draft.Status = Message.IsEmpty() ? TEXT("The game declined this building request.") : Message;
    if (Draft.Preview)
    {
        // A refusal invalidates the old green outline.
        const auto Preview = MakeShared<FJsonObject>(*Draft.Preview);
        Preview->SetBoolField(TEXT("ok"), false);
        Draft.Preview = Preview;
        if (Scene && !Draft.Wall) Scene->ShowConstructionPreview(Draft.Preview);
    }
}

void AOpenLegendPlayer::ShowBuildReview()
{
    if (!BuildChoices || !BuildDraft) return;
    BuildChoices->ClearChildren();
    CampBuildChoices->ClearChildren();
    BoundaryBuildChoices->SetVisibility(EVisibility::Collapsed);
    auto& Style = FMenuStyle::Get();
    const TWeakObjectPtr<AOpenLegendPlayer> Weak(this);
    BuildChoices->AddSlot().AutoHeight().Padding(4)[SNew(STextBlock).AutoWrapText(true).TextStyle(&Style.Label)
        .Text_Lambda([Weak]
        {
            if (!Weak.IsValid() || !Weak->BuildDraft) return FText::GetEmpty();
            if (Weak->BuildDraft->SubmittedCommand)
                return FText::FromString(TEXT("Waiting for the game to confirm this work."));
            const auto View = Weak->Session() ? Weak->Session()->GetView() : nullptr;
            return FText::FromString(Bool(Object(View, TEXT("clock")), TEXT("paused"))
                ? FString(TEXT("Resume the world to start building.")) : Weak->BuildDraft->Status);
        })];
    if (BuildDraft->Wall && !BuildDraft->Wall->Sections.IsEmpty()) BuildLabel(*BuildChoices, WallCost(*BuildDraft->Wall));
    const auto ReviewedPreview = BuildDraft->Preview;
    const auto Materials = Object(ReviewedPreview, TEXT("materialReview"));
    for (const auto& Entry : Array(Materials, TEXT("materials")))
    {
        const auto Material = Record(Entry);
        const auto Source = String(Material, TEXT("source"));
        BuildLabel(*BuildChoices, BuildCost(String(Material, TEXT("name")), NumberOr(Material, TEXT("quantity"), 0))
            + (Source.IsEmpty() ? FString() : TEXT(" · ") + Source));
        BuildLabel(*BuildChoices, String(Material, TEXT("concern")));
    }
    if (BuildDraft->Wall && Materials && BuildDraft->Wall->Sections.Num() > 1)
        BuildLabel(*BuildChoices, TEXT("You check claimed stone one section at a time, so the work can stop after this one."));
    auto AddAction = [&](const FString& Label, const FButtonStyle& Button, TAttribute<bool> Enabled, FOnClicked Action)
    {
        BuildChoices->AddSlot().AutoHeight().Padding(4)[SNew(SButton).ButtonStyle(&Button)
            .TextStyle(&Style.Label).Text(FText::FromString(Label)).IsEnabled(Enabled).OnClicked(Action)];
    };
    AddAction(BuildDraft->Action.IsEmpty() ? TEXT("Start building") : BuildDraft->Action, Style.Primary,
        TAttribute<bool>::CreateLambda([Weak] { return Weak.IsValid() && Weak->CanStartBuild(); }),
        FOnClicked::CreateLambda([Weak, ReviewedPreview]
        {
            if (auto* Player = Weak.Get(); Player && Player->CanStartBuild() && Player->BuildDraft->Preview == ReviewedPreview)
            {
                const bool bAssembly = Player->BuildDraft->bAssembly;
                auto Command = MakeShared<FJsonObject>();
                Command->SetStringField(TEXT("type"), bAssembly ? TEXT("place-assembly") : TEXT("place-hearth"));
                const auto Plan = Player->MakeBuildPlan();
                const auto Digest = String(Object(ReviewedPreview, TEXT("materialReview")), TEXT("digest"));
                if (!Digest.IsEmpty()) Plan->SetStringField(TEXT("reviewDigest"), Digest);
                Command->SetObjectField(bAssembly ? TEXT("assemblyPlan") : TEXT("hearthPlan"), Plan);
                Player->BuildDraft->SubmittedCommand = Command;
                const bool bWall = Player->BuildDraft->Wall.IsSet();
                if (bWall) Player->BeginWallWork(Command);
                if (!Player->SubmitCommand(Command))
                {
                    if (bWall) Player->WallWork.Reset();
                    if (Player->BuildDraft) Player->BuildDraft->SubmittedCommand.Reset();
                }
            }
            return FReply::Handled();
        }));
    const auto CanEdit = TAttribute<bool>::CreateLambda([Weak]
    {
        return Weak.IsValid() && Weak->BuildDraft && !Weak->BuildDraft->SubmittedCommand
            && Weak->BuildOwnsCurrentView() && !IsBuildingPaused(Weak->Session());
    });
    if (BuildDraft->bAssembly) AddAction(TEXT("Rotate plan"), Style.Button, CanEdit, FOnClicked::CreateLambda([Weak]
    {
        if (auto* Player = Weak.Get()) Player->RotateBuildPlan(1);
        return FReply::Handled();
    }));
    AddAction(BuildDraft->Wall ? TEXT("Mark another line") : TEXT("Choose another site"), Style.Button, CanEdit, FOnClicked::CreateLambda([Weak]
    {
        if (auto* Player = Weak.Get(); Player && Player->BuildDraft && Player->CanSubmitCommand()
            && Player->BuildOwnsCurrentView() && !IsBuildingPaused(Player->Session()))
        {
            FBuildDraft Previous = *Player->BuildDraft;
            if (Player->ShowMenu(EOpenLegendMenuPage::Closed))
            {
                Previous.bChecking = false;
                Player->BuildDraft = MoveTemp(Previous);
                Player->bPickingBuildSite = true;
                if (auto& Wall = Player->BuildDraft->Wall)
                {
                    Wall->From.Reset();
                    Player->MarkWallLine(Player->BuildDraft->Cursor);
                }
                else Player->QueueBuildPreview(PreviewDelay);
                FSlateApplication::Get().SetAllUserFocusToGameViewport();
            }
        }
        return FReply::Handled();
    }));
}

void AOpenLegendPlayer::ReviewBuildSite()
{
    if (!BuildDraft || (BuildDraft->Wall && !EndWallLine()) || !BuildDraft->Site) return;
    BuildDraft->CheckAt = 0;
    ShowMenu(EOpenLegendMenuPage::Building);
}

void AOpenLegendPlayer::ResetBuildDraft()
{
    if (bPickingBuildSite) Outcome.Reset();
    bPickingBuildSite = false;
    if (!BuildDraft) return;
    BuildDraft.Reset();
    ++BuildRequest;
    if (Scene) Scene->ShowConstructionPreview(nullptr);
}

void AOpenLegendPlayer::CancelBuildPlacement()
{
    ResetBuildDraft();
    ShowMenu(EOpenLegendMenuPage::Building);
}

void AOpenLegendPlayer::RotateBuildPlan(int32 QuarterTurns)
{
    if (!BuildDraft || !BuildDraft->bAssembly) return;
    BuildDraft->Orientation = (BuildDraft->Orientation + QuarterTurns + 4) % 4;
    QueueBuildPreview(PreviewDelay);
}

bool AOpenLegendPlayer::BuildPlacementKey(const FKey& Key, bool bRepeat)
{
    if (!BuildDraft || !CanPick()) return false;
    if (Key == EKeys::Escape) { CancelBuildPlacement(); return true; }
    if (Key == EKeys::Enter) { if (!bRepeat) ReviewBuildSite(); return true; }
    const auto Mods = FSlateApplication::Get().GetModifierKeys();
    if (Mods.IsShiftDown() || Mods.IsControlDown() || Mods.IsCommandDown() || Mods.IsAltDown()) return false;
    auto& Draft = *BuildDraft;
    if (Draft.bAssembly && (Key == EKeys::Q || Key == EKeys::E))
    {
        if (!bRepeat) RotateBuildPlan(Key == EKeys::Q ? -1 : 1);
        return true;
    }
    const int32 X = Key == EKeys::Right ? 1 : Key == EKeys::Left ? -1 : 0;
    const int32 Y = Key == EKeys::Down ? 1 : Key == EKeys::Up ? -1 : 0;
    if (!X && !Y) return false;
    FVector2D Cursor = Draft.Cursor;
    if (Draft.Site && !Draft.Wall)
    {
        FVector2D Projected;
        if (ProjectWorldLocationToScreen(ToScene(Draft.Site->Position), Projected)) Cursor = Projected;
    }
    if (const auto* Client = GetWorld()->GetGameViewport(); Client && Client->Viewport)
    {
        const auto Size = Client->Viewport->GetSizeXY();
        Cursor.X = FMath::Clamp(Cursor.X + X * KeyboardStep, 0., double(FMath::Max(0, Size.X - 1)));
        Cursor.Y = FMath::Clamp(Cursor.Y + Y * KeyboardStep, 0., double(FMath::Max(0, Size.Y - 1)));
        PickBuildSite(Cursor);
    }
    return true;
}
