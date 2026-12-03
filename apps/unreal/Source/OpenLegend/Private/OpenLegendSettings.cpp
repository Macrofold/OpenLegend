#include "OpenLegendSettings.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendChoice.h"
#include "OpenLegendJson.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Net/OpenLegendSession.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/GameUserSettings.h"
#include "Widgets/SWindow.h"
#include "Misc/ConfigCacheIni.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWidgetSwitcher.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;
namespace
{
const TCHAR* Section=TEXT("OpenLegend.Interface");
struct FPreferences
{
    float Scale=0,Reading=1;
    bool Paused=false,Rate=false;
    FPreferences()
    {
        GConfig->GetFloat(Section,TEXT("Scale"),Scale,GGameUserSettingsIni);
        GConfig->GetFloat(Section,TEXT("ReadingTime"),Reading,GGameUserSettingsIni);
        GConfig->GetBool(Section,TEXT("HoldCaptions"),Paused,GGameUserSettingsIni);
        GConfig->GetBool(Section,TEXT("FrameRate"),Rate,GGameUserSettingsIni);
    }
    void Save() const
    {
        GConfig->SetFloat(Section,TEXT("Scale"),Scale,GGameUserSettingsIni);
        GConfig->SetFloat(Section,TEXT("ReadingTime"),Reading,GGameUserSettingsIni);
        GConfig->SetBool(Section,TEXT("HoldCaptions"),Paused,GGameUserSettingsIni);
        GConfig->SetBool(Section,TEXT("FrameRate"),Rate,GGameUserSettingsIni);
        GConfig->Flush(false,GGameUserSettingsIni);
    }
};
FPreferences& Prefs(){static FPreferences P;return P;}
TSharedRef<STextBlock> Words(const FString& Value,bool Heading=false)
{
    const auto& S=FMenuStyle::Get();
    return SNew(STextBlock).Text(FText::FromString(Value)).Font(Heading ? S.Title(15) : S.Body(10.5f))
        .ColorAndOpacity(Heading?S.Gold:S.Ink).AutoWrapText(true);
}
class SSettings final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SSettings) {}
        SLATE_ARGUMENT(TSharedPtr<SWidget>, Camera)
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_EVENT(FSimpleDelegate, OpenActions)
        SLATE_ARGUMENT(TFunction<void(const FOpenLegendReveal&)>, ApplyReveal)
    SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        const auto& Style = FMenuStyle::Get();
        auto Tabs = SNew(SHorizontalBox);
        Camera = A._Camera;
        Session = A._Session;
        ApplyReveal = A._ApplyReveal;
        OpenActions = A._OpenActions;
        static const TCHAR* Names[] = {TEXT("Appearance & reading"), TEXT("Camera & graphics"), TEXT("Controls & help")};
        Pages = SNew(SWidgetSwitcher);
        for (int32 Index = 0; Index < UE_ARRAY_COUNT(Names); ++Index)
        {
            Tabs->AddSlot().AutoWidth().Padding(2, 0)[SNew(SBox).HeightOverride(36)[SNew(SOverlay)
                + SOverlay::Slot()[SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.ControlLabel)
                    .ContentPadding(FMargin(8, 0)).HAlign(HAlign_Center)
                    .ForegroundColor_Lambda([this, Index, &Style] { return FSlateColor(Index == Page ? Style.Gold : Style.Ink); })
                    .Text(FText::FromString(Names[Index]))
                    .OnClicked_Lambda([this, Index] { ShowPage(Index); return FReply::Handled(); })]
                + SOverlay::Slot().VAlign(VAlign_Bottom).Padding(8, 0)[SNew(SBox).HeightOverride(1)
                    .Visibility_Lambda([this, Index] { return Index == Page ? EVisibility::HitTestInvisible : EVisibility::Hidden; })[
                        SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(Style.Gold).Padding(0)]]]];
            auto Host = SNew(SBox);
            PageHosts.Add(Host);
            Pages->AddSlot()[Host];
        }
        ChildSlot[SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[SNew(SBox).HeightOverride(36)[
                SNew(SScrollBox).Orientation(Orient_Horizontal).ScrollBarVisibility(EVisibility::Collapsed)
                    .AllowOverscroll(EAllowOverscroll::No).ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
                    + SScrollBox::Slot()[Tabs]]]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 8)[SNew(SBox).HeightOverride(1)[
                SNew(SBorder).BorderImage(&Style.Divider).Padding(0)]]
            + SVerticalBox::Slot().FillHeight(1)[Pages.ToSharedRef()]];
        Session->OnViewChanged.AddSP(SharedThis(this), &SSettings::RefreshProfile);
        RefreshProfile();
    }
    void ChoosePage(bool bControls)
    {
        ShowPage(bControls ? 2 : Page);
    }
private:
    void ShowPage(int32 Index)
    {
        Page = Index;
        auto& Host = PageHosts[Index];
        if (Host->GetChildren()->GetChildAt(0) == SNullWidget::NullWidget)
        {
            const auto& Style = FMenuStyle::Get();
            auto Body = SNew(SVerticalBox);
            Populate(*Body, Index);
            Host->SetContent(SNew(SScrollBox).ScrollBarStyle(&Style.ScrollBar)
                .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll).NavigationScrollPadding(8)
                + SScrollBox::Slot().Padding(0, 0, 8, 8)[Body]);
        }
        Pages->SetActiveWidgetIndex(Index);
    }
    void RefreshProfile()
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto NewScope = String(Object(View, TEXT("access")), TEXT("scope"));
        const auto NewEpoch = String(View, TEXT("historyEpoch"));
        if (Scope == NewScope && Epoch == NewEpoch) return;
        Scope = NewScope;
        Epoch = NewEpoch;
        ++Request;
        Reveal = {};
        if (ApplyReveal) ApplyReveal(Reveal);
        bLoaded = false;
        bReadBackNeeded = false;
        bBusy = false;
        Message.Reset();
        if (!Scope.IsEmpty()) ReadProfile();
    }
    void ReadProfile(bool bAfterSave = false)
    {
        if (!Session.IsValid() || Scope.IsEmpty()) return;
        bBusy = true;
        Message.Reset();
        const auto Current = ++Request;
        const bool bStarted = Session->Read(TEXT("/api/profile"),
            [Weak = TWeakPtr<SSettings>(SharedThis(this)), Current, bAfterSave](int32 Code, FObject Result)
            {
                auto Self = Weak.Pin();
                if (!Self || Current != Self->Request) return;
                Self->bBusy = false;
                const auto Values = Object(Result, TEXT("preferences"));
                Self->bLoaded = Code == 200 && Values.IsValid();
                Self->bReadBackNeeded = !Self->bLoaded;
                if (!Self->bLoaded)
                {
                    Self->Message = TEXT("Could not read your visibility preferences.");
                    return;
                }
                Self->Reveal.Mode = String(Values, TEXT("revealMode"));
                Self->Reveal.Radius = NumberOr(Values, TEXT("revealRadius"), 6.);
                Self->Reveal.Strength = NumberOr(Values, TEXT("revealStrength"), .7);
                if (Self->ApplyReveal) Self->ApplyReveal(Self->Reveal);
                if (bAfterSave) Self->Message = TEXT("Visibility preference saved to your player profile.");
            });
        if (!bStarted)
        {
            bBusy = false;
            Message = TEXT("Could not read your visibility preferences.");
        }
    }
    void SavePreference(const FString& Field, const FString& Value)
    {
        if (!bLoaded || bBusy || !Session.IsValid()) return;
        auto Patch = MakeShared<FJsonObject>();
        if (Field == TEXT("revealMode")) Patch->SetStringField(Field, Value);
        else Patch->SetNumberField(Field, FCString::Atof(*Value));
        bBusy = true;
        Message = TEXT("Saving your visibility preference…");
        const auto Current = ++Request;
        const bool bStarted = Session->Send(TEXT("/api/profile/preferences"), Patch,
            [Weak = TWeakPtr<SSettings>(SharedThis(this)), Current](int32 Code, FObject Result)
            {
                auto Self = Weak.Pin();
                if (!Self || Current != Self->Request) return;
                Self->bBusy = false;
                if (Code != 200 || !Bool(Result, TEXT("ok")))
                {
                    Self->bReadBackNeeded = true;
                    Self->Message = TEXT("Could not confirm your preference. Reload it to check.");
                    return;
                }
                Self->ReadProfile(true);
            });
        if (!bStarted)
        {
            bBusy = false;
            Message = TEXT("Could not save your visibility preference.");
        }
    }
    TSharedRef<SWidget> ProfileChoice(const TCHAR* Label, const TCHAR* Field, TArray<FMenuChoice> Items, TFunction<FString()> Current)
    {
        return SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[Words(Label)]
            + SVerticalBox::Slot().AutoHeight()[SNew(SMenuChoice).Name(Label).Options(MoveTemp(Items))
                .Placeholder(FText::FromString(TEXT("Unavailable")))
                .IsEnabled_Lambda([this] { return bLoaded && !bBusy; })
                .Current([this, Current] { return bLoaded ? Current() : FString(); })
                .Change([this, Field](const FString& Value) { SavePreference(Field, Value); })];
    }
    TSharedRef<SWidget> Toggle(const TCHAR* Label, TFunction<bool()> Get, TFunction<void(bool)> Set)
    {
        return SNew(SCheckBox).Style(&FMenuStyle::Get().Check)
            .IsChecked_Lambda([Get] { return Get() ? ECheckBoxState::Checked : ECheckBoxState::Unchecked; })
            .OnCheckStateChanged_Lambda([Set](ECheckBoxState State) { Set(State == ECheckBoxState::Checked); })[Words(Label)];
    }
    TSharedRef<SWidget> Options(const TCHAR* Label, const TArray<TPair<FString,float>>& Items,
        TFunction<float()> Get, TFunction<void(float)> Set)
    {
        const auto& Style = FMenuStyle::Get();
        auto Row = SNew(SWrapBox).PreferredSize_Lambda([this] {
            const double Width = GetCachedGeometry().GetLocalSize().X;
            return static_cast<float>(Width > 0 ? FMath::Max(1., Width - 12.) : 420.);
        }).InnerSlotPadding(FVector2D(4, 4));
        for (const auto& Entry : Items)
        {
            auto Choice = SNew(SMenuToggleButton).ButtonStyle(&Style.Tile)
                .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
                .TextStyle(&Style.ControlLabel).Text(FText::FromString(Entry.Key)).ContentPadding(FMargin(8, 2))
                .OnClicked_Lambda([Set, Value = Entry.Value] { Set(Value); return FReply::Handled(); });
            Choice->SetAppearPressed(TAttribute<bool>::CreateLambda([Get, Value = Entry.Value] { return FMath::IsNearlyEqual(Get(), Value); }));
            Row->AddSlot()[SNew(SBox).MinDesiredWidth(36).MinDesiredHeight(28)[Choice]];
        }
        return SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)[Words(Label)]
            + SVerticalBox::Slot().AutoHeight()[Row];
    }
    TSharedRef<SWidget> Shortcut(const TCHAR* Keys, const TCHAR* Action)
    {
        const auto& Style = FMenuStyle::Get();
        return SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Words(Action)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)[
                SNew(SBorder).BorderImage(&Style.Well).Padding(FMargin(6, 3))[
                    SNew(STextBlock).Font(Style.Action(9)).ColorAndOpacity(Style.Muted).Text(FText::FromString(Keys))]];
    }

    void Populate(SVerticalBox& Body, int32 Index)
    {
        const auto Add = [&Body](const TSharedRef<SWidget>& Widget) { Body.AddSlot().AutoHeight().Padding(0, 4)[Widget]; };
        if (Index == 0)
        {
            Add(Words(TEXT("Appearance"),true));Add(MakeOpenLegendCharacterFrameSelector());
            Add(Options(TEXT("UI scale"),{{TEXT("Auto"),0},{TEXT("90%"),.9f},{TEXT("100%"),1},{TEXT("115%"),1.15f},{TEXT("130%"),1.3f}},
                []{return Prefs().Scale;},[](float V){Prefs().Scale=V;Prefs().Save();}));
            Add(Toggle(TEXT("Reduce motion"),[]{return IsGlassMotionReduced();},[](bool B){SetGlassMotionReduced(B);}));
            Add(Words(TEXT("Speech captions"),true));
            Add(Toggle(TEXT("Pause caption countdowns"),[]{return Prefs().Paused;},[](bool B){Prefs().Paused=B;Prefs().Save();}));
            Add(Options(TEXT("Reading time"),{{TEXT("1×"),1},{TEXT("1.5×"),1.5f},{TEXT("2×"),2},{TEXT("3×"),3}},
                []{return Prefs().Reading;},[](float V){Prefs().Reading=V;Prefs().Save();}));
        }
        else if (Index == 1)
        {
            if(Camera)Add(Camera.ToSharedRef());
            Add(Words(TEXT("Graphics"),true));
            Add(Options(TEXT("Shadow quality"),{{TEXT("Economy"),1},{TEXT("Detailed"),3}},
                []{const auto* G=UGameUserSettings::GetGameUserSettings();return G&&G->GetShadowQuality()>=2?3.f:1.f;},
                [](float V){if(auto* G=UGameUserSettings::GetGameUserSettings()){G->SetShadowQuality(FMath::RoundToInt(V));G->ApplyNonResolutionSettings();G->SaveSettings();}}));
            Add(Words(TEXT("See through foreground obstructions"),true));
            Add(Words(TEXT("Your player profile · each change is saved")));
            Add(ProfileChoice(TEXT("See-through reveal"), TEXT("revealMode"),
                {{TEXT("off"),TEXT("Off")},{TEXT("player"),TEXT("Player only")},{TEXT("nearby"),TEXT("Nearby visible objects")}},
                [this]{return Reveal.Mode;}));
            TArray<FMenuChoice> Radii;
            for (int N = 2; N <= 12; N += 2) Radii.Add({FString::FromInt(N), FString::Printf(TEXT("%d metres"),N)});
            Add(ProfileChoice(TEXT("Reveal radius"),TEXT("revealRadius"),MoveTemp(Radii),
                [this]{return FString::FromInt(FMath::RoundToInt(Reveal.Radius));}));
            Add(ProfileChoice(TEXT("Reveal strength"),TEXT("revealStrength"),
                {{TEXT("0.35"),TEXT("Subtle")},{TEXT("0.7"),TEXT("Balanced")},{TEXT("0.9"),TEXT("Strong")}},
                [this]{return FString::SanitizeFloat(FMath::RoundToDouble(100. * Reveal.Strength) / 100., 0);}));
            Add(Words(TEXT("You can reveal subjects your character can already see.")));
            Add(SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).AutoWrapText(true)
                .Text_Lambda([this]{return FText::FromString(Message);}));
            Add(SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                .Visibility_Lambda([this]{return (!bLoaded || bReadBackNeeded) && !bBusy && !Scope.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed;})
                .Text(FText::FromString(TEXT("Reload visibility preferences")))
                .OnClicked_Lambda([this]{ReadProfile();return FReply::Handled();}));
            Add(Toggle(TEXT("Show rendering rate in the world"),[]{return Prefs().Rate;},[](bool B){Prefs().Rate=B;Prefs().Save();}));
        }
        else
        {
            Add(SNew(SMenuCrestButton).Text(FText::FromString(TEXT("All actions")))
                .OnClicked_Lambda([this] { OpenActions.ExecuteIfBound(); return FReply::Handled(); }));
            Add(Words(TEXT("Interacting with the world"), true));
            Add(Words(TEXT("Click the ground to walk or a subject to look closer. A short right-click opens the subject’s actions. Press V to browse what your character can see.")));
            Add(Words(TEXT("Camera"),true));
            Add(Words(TEXT("Hold the right mouse button and drag to turn or tilt. Hold Shift while right-dragging, or drag with the middle button, to pan. Scroll to zoom.")));
            Add(Words(TEXT("Use the arrow keys to turn or tilt, Shift + arrows to pan, and Home to recenter. Camera & graphics lets you lock rotation and change the camera shortcut.")));
            Add(Words(TEXT("Keyboard shortcuts"), true));
            Add(Shortcut(TEXT("W / A / S / D"), TEXT("Walk")));
            Add(Shortcut(TEXT("1–9, 0"), TEXT("Choose a quick slot")));
            Add(Shortcut(TEXT("C or I"), TEXT("Character and Inventory")));
            Add(Shortcut(TEXT("J"), TEXT("Journal")));
            Add(Shortcut(TEXT("M"), TEXT("Map")));
            Add(Shortcut(TEXT("K"), TEXT("Crafting")));
            Add(Shortcut(TEXT("B"), TEXT("Building")));
            Add(Shortcut(TEXT("X by default"), TEXT("Switch cameras")));
            Add(Shortcut(TEXT("Shift + S"), TEXT("Speak")));
            Add(Shortcut(TEXT("Shift + A"), TEXT("Act")));
            Add(Shortcut(TEXT("Shift + T"), TEXT("Combat mode")));
            Add(Shortcut(TEXT("Escape"), TEXT("Cancel the current choice or open Game")));
            Add(Words(TEXT("World owners and admins can pause or resume from Game.")));
            Add(Words(TEXT("While writing, Enter sends and Shift + Enter starts a new line.")));
        }
    }
    TWeakObjectPtr<UOpenLegendSession> Session;
    FSimpleDelegate OpenActions;
    TFunction<void(const FOpenLegendReveal&)> ApplyReveal;
    FOpenLegendReveal Reveal;
    FString Scope, Epoch, Message;
    uint64 Request = 0;
    bool bLoaded = false, bBusy = false, bReadBackNeeded = false;
    TSharedPtr<SWidgetSwitcher> Pages;
    TArray<TSharedRef<SBox>> PageHosts;
    TSharedPtr<SWidget> Camera;
    int32 Page=0;
};
}
static float WindowBackingScale(const UGameViewportClient& Viewport)
{
    const auto Window = Viewport.GetWindow();
    return Window ? Window->GetDPIScaleFactor() : 1.f;
}

FVector2D OpenLegendHudViewportSize(const UGameViewportClient& Viewport)
{
    FVector2D Size(1920, 1080);
    Viewport.GetViewportSize(Size);
    return Size / WindowBackingScale(Viewport);
}

float OpenLegendHudScale(FVector2D Size)
{ return Prefs().Scale>0?Prefs().Scale:FMath::Clamp(float(FMath::Min(Size.X/1920.,Size.Y/1080.)),.9f,1.f); }

float OpenLegendViewportUiScale(const UGameViewportClient& Viewport)
{
    // SGameLayerManager cancels window DPI against our constant engine curve.
    // Our overlay restores it independently of the player's chosen UI zoom.
    const float Backing = WindowBackingScale(Viewport);
    FVector2D Size(1920, 1080);
    Viewport.GetViewportSize(Size);
    return Backing * OpenLegendHudScale(Size / Backing);
}
bool OpenLegendCaptionTimersPaused(){return Prefs().Paused;}
float OpenLegendCaptionReadingScale(){return Prefs().Reading;}
bool OpenLegendShowFrameRate(){return Prefs().Rate;}
TSharedRef<SWidget> MakeOpenLegendSettings(UOpenLegendSession& Session, TSharedRef<SWidget> Controls,
    TFunction<void(const FOpenLegendReveal&)> ApplyReveal, FSimpleDelegate OpenActions)
{
    return SNew(SSettings).Camera(Controls).Session(&Session).ApplyReveal(MoveTemp(ApplyReveal)).OpenActions(OpenActions);
}
void SetOpenLegendSettingsPage(SWidget& Settings, bool bControls)
{ static_cast<SSettings&>(Settings).ChoosePage(bControls); }
