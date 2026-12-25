#include "OpenLegendSettings.h"
#include "OpenLegendArt.h"
#include "OpenLegendVoices.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendChoice.h"
#include "OpenLegendJson.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Net/OpenLegendSession.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "Widgets/SWindow.h"
#include "OpenLegendPreferences.h"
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
void SetGraphicsCVar(const TCHAR* Name, int32 Value)
{
    if (auto* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
    {
        // Use GameOverride priority so the player's explicit High (Lumen) choice
        // cleanly overrides DefaultEngine.ini's economical ProjectSetting defaults.
        CVar->Set(Value, ECVF_SetByGameOverride);
    }
}
FSimpleMulticastDelegate& GraphicsTierDelegate()
{
    static FSimpleMulticastDelegate Delegate;
    return Delegate;
}
void ApplyTierSetting(bool bHighLumen, bool bFromStartup)
{
    // Leave main's Economy defaults (TAA, CSM, and user-saved scalability) untouched
    // at startup unless the player explicitly opted into High (Lumen).
    if (bFromStartup && !bHighLumen)
    {
        GraphicsTierDelegate().Broadcast();
        return;
    }
    // Control Lumen GI, Lumen Reflections, and AA directly via GameOverride CVars without
    // downgrading UGameUserSettings VisualEffectQuality or ReflectionQuality (which would
    // permanently degrade main's sky atmosphere, volumetric clouds, and full-res river SSR).
    SetGraphicsCVar(TEXT("r.DynamicGlobalIlluminationMethod"), bHighLumen ? 1 : 0);
    SetGraphicsCVar(TEXT("r.Lumen.DiffuseIndirect.Allow"), bHighLumen ? 1 : 0);
    SetGraphicsCVar(TEXT("r.ReflectionMethod"), bHighLumen ? 1 : 0);
    SetGraphicsCVar(TEXT("r.Lumen.Reflections.Allow"), bHighLumen ? 1 : 0);
    // Enable Temporal Super Resolution (TSR) in High (Lumen) mode so HairStrands and Lumen GI
    // resolve cleanly without sub-pixel dropouts; restore main's TAA baseline in Economy mode.
    SetGraphicsCVar(TEXT("r.AntiAliasingMethod"), bHighLumen ? 4 : 2);
    // Per-component Groom Strands <-> Hair Cards switching is handled cleanly via GraphicsTierDelegate
    // without toggling r.HairStrands.Strands mid-session (which invalidates HairStrands RestResources).
    GraphicsTierDelegate().Broadcast();
}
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
        SLATE_ARGUMENT(OpenLegendSpeech::FVoices*, Voices)
        SLATE_EVENT(FSimpleDelegate, OpenActions)
        SLATE_ARGUMENT(TFunction<void(const FOpenLegendReveal&)>, ApplyReveal)
    SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        const auto& Style = FMenuStyle::Get();
        auto Tabs = SNew(SHorizontalBox);
        Camera = A._Camera;
        Session = A._Session;
        Voices = A._Voices;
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
        const bool bStarted = Session->ReadGet(EOpenLegendRead::Profile, {},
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
                []{return OpenLegendPreferences::Number(TEXT("Interface.Scale"), 0);},[](float V){OpenLegendPreferences::SetNumber(TEXT("Interface.Scale"), V);}));
            Add(Toggle(TEXT("Reduce motion"),[]{return IsGlassMotionReduced();},[](bool B){SetGlassMotionReduced(B);}));
            Add(Words(TEXT("Weather"),true));
            Add(Options(TEXT("Lightning flashes"),{{TEXT("Full"),0},{TEXT("Soft"),1}},[]{return OpenLegendSoftFlashes() ? 1.f : 0.f;},
                [](float V){OpenLegendPreferences::SetBoolean(TEXT("Interface.SoftFlashes"), V > 0);}));
            Add(Words(TEXT("Soft turns each flash that fills the screen into a gentle glow. You still see the bolts and hear the thunder.")));
            Add(Options(TEXT("Weather volume"),{{TEXT("Off"),0},{TEXT("Quiet"),.35f},{TEXT("Normal"),.7f},{TEXT("Loud"),1}},
                OpenLegendWeatherVolume,[](float V){OpenLegendPreferences::SetNumber(TEXT("Audio.Weather"), V);}));
            Add(Words(TEXT("Character voices"),true));
            Add(SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).AutoWrapText(true)
                .Text_Lambda([this] { return Voices->ListeningState(); }));
            Add(Options(TEXT("Voice volume"),{{TEXT("Off"),0},{TEXT("Quiet"),.35f},{TEXT("Normal"),.7f},{TEXT("Loud"),1}},
                OpenLegendVoiceVolume,[this](float V){
                    OpenLegendPreferences::SetNumber(TEXT("Audio.Voices"), V);
                    if (V <= 0) Voices->Stop();
                }));
            Add(SNew(SMenuCrestButton).Text(FText::FromString(TEXT("Stop playback")))
                .IsEnabled_Lambda([this] { return Voices->HasPlayback(); })
                .OnClicked_Lambda([this] { Voices->Stop(); return FReply::Handled(); }));
            Add(SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).AutoWrapText(true)
                .Text_Lambda([this] { return Voices->Permissions().Notice; }));
            for (const bool bSend : {false, true})
            {
                auto Option = Toggle(bSend ? TEXT("Allow ElevenLabs to voice my dialogue for listeners")
                    : TEXT("Use ElevenLabs when I listen"), [this, bSend] {
                        const auto& State = Voices->Permissions();
                        return bSend ? State.bSend : State.bListen;
                    }, [this, bSend](bool bValue) {
                        if (Session.IsValid()) Voices->ChangePermission(*Session.Get(), bSend, bValue);
                    });
                Option->SetEnabled(TAttribute<bool>::CreateLambda([this, bSend] {
                    const auto& State = Voices->Permissions();
                    return !State.bBusy && !State.Revision.IsEmpty() && (State.bAvailable || (bSend ? State.bSend : State.bListen));
                }));
                Add(Option);
            }
            Add(SNew(SMenuCrestButton).Text(FText::FromString(TEXT("Reload online choices")))
                .IsEnabled_Lambda([this] { return !Voices->Permissions().bBusy; })
                .OnClicked_Lambda([this] {
                    if (Session.IsValid()) Voices->LoadPermissions(*Session.Get(), true);
                    return FReply::Handled();
                }));
            Add(Words(TEXT("Speech text"),true));
            Add(Toggle(TEXT("Pause reading time"),[]{return OpenLegendPreferences::Boolean(TEXT("Interface.HoldCaptions"), false);},[](bool B){OpenLegendPreferences::SetBoolean(TEXT("Interface.HoldCaptions"), B);}));
            Add(Toggle(TEXT("Temporarily hide speech and stop playback"), [this]{return Voices->Suspended();},
                [this](bool bHide){ Voices->Suspend(bHide); }));
            Add(Options(TEXT("Reading time"),{{TEXT("1×"),1},{TEXT("1.5×"),1.5f},{TEXT("2×"),2},{TEXT("3×"),3}},
                []{return OpenLegendPreferences::Number(TEXT("Interface.ReadingTime"), 1);},[](float V){OpenLegendPreferences::SetNumber(TEXT("Interface.ReadingTime"), V);}));
        }
        else if (Index == 1)
        {
            if(Camera)Add(Camera.ToSharedRef());
            Add(Words(TEXT("Graphics"),true));
            if (MutableCharacterRegistry().IsConfigured())
            {
                Add(Options(TEXT("Rendering quality"),{{TEXT("Economy"),0.f},{TEXT("High (Lumen)"),1.f}},
                    []{return OpenLegendHighLumenTier()?1.f:0.f;},
                    [](float V){SetOpenLegendGraphicsTier(V>0.5f);}));
                Add(Words(TEXT("High (Lumen) turns on dynamic lighting and detailed hair for close inspection; Economy stays the default.")));
            }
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
            Add(Toggle(TEXT("Show rendering rate in the world"),[]{return OpenLegendPreferences::Boolean(TEXT("Interface.FrameRate"), false);},[](bool B){OpenLegendPreferences::SetBoolean(TEXT("Interface.FrameRate"), B);}));
        }
        else
        {
            Add(SNew(SMenuCrestButton).Text(FText::FromString(TEXT("All actions")))
                .OnClicked_Lambda([this] { OpenActions.ExecuteIfBound(); return FReply::Handled(); }));
            Add(Words(TEXT("Interacting with the world"), true));
            Add(Words(TEXT("Click the ground to walk or a subject to look closer. A short right-click opens the subject’s actions. Press V to browse what your character can see.")));
            Add(Words(TEXT("Shift-click an item or press Shift + Enter to move all available units into the active container or back to your belongings. Choose Move… for another destination or a smaller amount.")));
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
            Add(Shortcut(TEXT("Shift + V"), TEXT("Stop playback")));
            Add(Shortcut(TEXT("Shift + T"), TEXT("Combat mode")));
            Add(Shortcut(TEXT("Escape"), TEXT("Cancel the current choice or open Game")));
            Add(Words(TEXT("World owners and admins can pause or resume from Game.")));
            Add(Words(TEXT("While writing, Enter sends and Shift + Enter starts a new line.")));
        }
    }
    TWeakObjectPtr<UOpenLegendSession> Session;
    OpenLegendSpeech::FVoices* Voices = nullptr;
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
{
    const float Scale = OpenLegendPreferences::Number(TEXT("Interface.Scale"), 0);
    return Scale > 0 ? Scale : FMath::Clamp(float(FMath::Min(Size.X/1920.,Size.Y/1080.)), .9f, 1.f);
}

float OpenLegendViewportUiScale(const UGameViewportClient& Viewport)
{
    // SGameLayerManager cancels window DPI against our constant engine curve.
    // Our overlay restores it independently of the player's chosen UI zoom.
    const float Backing = WindowBackingScale(Viewport);
    FVector2D Size(1920, 1080);
    Viewport.GetViewportSize(Size);
    return Backing * OpenLegendHudScale(Size / Backing);
}
bool OpenLegendCaptionTimersPaused(){return OpenLegendPreferences::Boolean(TEXT("Interface.HoldCaptions"), false);}
float OpenLegendVoiceVolume(){return FMath::Clamp(OpenLegendPreferences::Number(TEXT("Audio.Voices"), .7), 0., 1.);}
bool OpenLegendSoftFlashes(){return OpenLegendPreferences::Boolean(TEXT("Interface.SoftFlashes"), false);}
float OpenLegendWeatherVolume(){return FMath::Clamp(OpenLegendPreferences::Number(TEXT("Audio.Weather"), .7), 0., 1.);}
float OpenLegendCaptionReadingScale(){return OpenLegendPreferences::Number(TEXT("Interface.ReadingTime"), 1);}
bool OpenLegendShowFrameRate(){return OpenLegendPreferences::Boolean(TEXT("Interface.FrameRate"), false);}
bool OpenLegendHighLumenTier(){return OpenLegendPreferences::Boolean(TEXT("Graphics.HighLumenTier"), false);}
void SetOpenLegendGraphicsTier(bool bHighLumen)
{
    OpenLegendPreferences::SetBoolean(TEXT("Graphics.HighLumenTier"), bHighLumen);
    ApplyTierSetting(bHighLumen, false);
}
void ApplyOpenLegendGraphicsTier(){ApplyTierSetting(OpenLegendHighLumenTier(), true);}
FSimpleMulticastDelegate& OnOpenLegendGraphicsTierChanged(){return GraphicsTierDelegate();}
TSharedRef<SWidget> MakeOpenLegendSettings(UOpenLegendSession& Session, OpenLegendSpeech::FVoices& Voices, TSharedRef<SWidget> Controls,
    TFunction<void(const FOpenLegendReveal&)> ApplyReveal, FSimpleDelegate OpenActions)
{
    return SNew(SSettings).Voices(&Voices).Camera(Controls).Session(&Session).ApplyReveal(MoveTemp(ApplyReveal)).OpenActions(OpenActions);
}
void SetOpenLegendSettingsPage(SWidget& Settings, bool bControls)
{ static_cast<SSettings&>(Settings).ChoosePage(bControls); }
