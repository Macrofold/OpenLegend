#include "OpenLegendSettings.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendChoice.h"
#include "OpenLegendJson.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Net/OpenLegendSession.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "Misc/ConfigCacheIni.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;
namespace
{
const TCHAR* Section=TEXT("OpenLegend.Interface");
const TCHAR* GraphicsSection=TEXT("OpenLegend.Graphics");
void SetGraphicsCVar(const TCHAR* Name, int32 Value)
{
    if (auto* CVar = IConsoleManager::Get().FindConsoleVariable(Name))
    {
        // Use GameOverride priority so the player's explicit High (Lumen) choice
        // cleanly overrides DefaultEngine.ini's economical ProjectSetting defaults.
        CVar->Set(Value, ECVF_SetByGameOverride);
    }
}
struct FPreferences
{
    float Scale=0,Reading=1;
    bool Paused=false,Rate=false,HighLumenTier=false;
    FPreferences()
    {
        GConfig->GetFloat(Section,TEXT("Scale"),Scale,GGameUserSettingsIni);
        GConfig->GetFloat(Section,TEXT("ReadingTime"),Reading,GGameUserSettingsIni);
        GConfig->GetBool(Section,TEXT("HoldCaptions"),Paused,GGameUserSettingsIni);
        GConfig->GetBool(Section,TEXT("FrameRate"),Rate,GGameUserSettingsIni);
        GConfig->GetBool(GraphicsSection,TEXT("HighLumenTier"),HighLumenTier,GGameUserSettingsIni);
    }
    void Save() const
    {
        GConfig->SetFloat(Section,TEXT("Scale"),Scale,GGameUserSettingsIni);
        GConfig->SetFloat(Section,TEXT("ReadingTime"),Reading,GGameUserSettingsIni);
        GConfig->SetBool(Section,TEXT("HoldCaptions"),Paused,GGameUserSettingsIni);
        GConfig->SetBool(Section,TEXT("FrameRate"),Rate,GGameUserSettingsIni);
        GConfig->SetBool(GraphicsSection,TEXT("HighLumenTier"),HighLumenTier,GGameUserSettingsIni);
        GConfig->Flush(false,GGameUserSettingsIni);
    }
};
FPreferences& Prefs(){static FPreferences P;return P;}
FSimpleMulticastDelegate& GraphicsTierDelegate()
{
    static FSimpleMulticastDelegate Delegate;
    return Delegate;
}
void ApplyTierSetting(bool bHighLumen)
{
    if (auto* G = UGameUserSettings::GetGameUserSettings())
    {
        const int32 Level = bHighLumen ? 3 : 1;
        G->SetGlobalIlluminationQuality(Level);
        G->SetReflectionQuality(Level);
        G->SetVisualEffectQuality(Level);
        G->ApplyNonResolutionSettings();
        G->SaveSettings();
    }
    SetGraphicsCVar(TEXT("r.DynamicGlobalIlluminationMethod"), bHighLumen ? 1 : 0);
    SetGraphicsCVar(TEXT("r.Lumen.DiffuseIndirect.Allow"), bHighLumen ? 1 : 0);
    SetGraphicsCVar(TEXT("r.ReflectionMethod"), bHighLumen ? 1 : 0);
    SetGraphicsCVar(TEXT("r.Lumen.Reflections.Allow"), bHighLumen ? 1 : 0);
    // Enable Temporal Super Resolution (TSR) in High (Lumen) mode so HairStrands eyebrows/hair
    // and Lumen GI resolve cleanly without sub-pixel dropouts; keep fast FXAA in Economy mode.
    SetGraphicsCVar(TEXT("r.AntiAliasingMethod"), bHighLumen ? 4 : 1);
    // Per-component Groom Strands <-> Hair Cards switching is handled cleanly via GraphicsTierDelegate
    // without toggling r.HairStrands.Strands mid-session (which invalidates HairStrands RestResources).
    GraphicsTierDelegate().Broadcast();
}
TSharedRef<STextBlock> Words(const FString& Value,bool Heading=false)
{
    const auto& S=FMenuStyle::Get();
    return SNew(STextBlock).Text(FText::FromString(Value)).Font(Heading?S.Title(15):S.Body(12))
        .ColorAndOpacity(Heading?S.Gold:S.Ink).AutoWrapText(true);
}
class SSettings final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SSettings) {}
        SLATE_ARGUMENT(TSharedPtr<SWidget>, Camera)
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(TFunction<void(const FOpenLegendReveal&)>, ApplyReveal)
    SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        auto Tabs=SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4, 4));Camera=A._Camera;
        Session=A._Session;
        ApplyReveal=A._ApplyReveal;
        static const TCHAR* Names[]={TEXT("Appearance & reading"),TEXT("Camera & graphics"),TEXT("Controls & help")};
        for(int32 I=0;I<3;++I)Tabs->AddSlot()[SNew(SBorder).Padding(0).BorderImage_Lambda([this,I] {
            return I == Page ? &FMenuStyle::Get().SelectedTile.Normal : FStyleDefaults::GetNoBrush();
        })[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Quiet).TextStyle(&FMenuStyle::Get().Label)
                .ForegroundColor_Lambda([this,I]{return FSlateColor(I==Page?FMenuStyle::Get().Gold:FMenuStyle::Get().Ink);})
                .Text(FText::FromString(Names[I])).OnClicked_Lambda([this,I]{Page=I;Render();return FReply::Handled();})]];
        ChildSlot[SNew(SVerticalBox)+SVerticalBox::Slot().AutoHeight()[Tabs]+SVerticalBox::Slot().AutoHeight().Padding(0,8)[SAssignNew(Body,SVerticalBox)]];
        Render();
        Session->OnViewChanged.AddSP(SharedThis(this), &SSettings::RefreshProfile);
        RefreshProfile();
    }
    void ChoosePage(bool bControls)
    {
        Page = bControls ? 2 : 0;
        Render();
    }
private:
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
    void ProfileChoice(const TCHAR* Label, const TCHAR* Field, TArray<FMenuChoice> Items, TFunction<FString()> Current)
    {
        Add(SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0,0,8,0)[Words(Label)]
            + SHorizontalBox::Slot().AutoWidth()[SNew(SMenuChoice).Name(Label).Options(MoveTemp(Items)).Placeholder(FText::FromString(TEXT("Unavailable")))
                .IsEnabled_Lambda([this]{return bLoaded && !bBusy;})
                .Current([this,Current]{return bLoaded ? Current() : FString();})
                .Change([this,Field](const FString& Value){SavePreference(Field, Value);})]);
    }
    void Add(const TSharedRef<SWidget>& W){Body->AddSlot().AutoHeight().Padding(0,3)[W];}
    void Toggle(const TCHAR* Label,TFunction<bool()> Get,TFunction<void(bool)> Set)
    {
        Add(SNew(SCheckBox).Style(&FMenuStyle::Get().Check).IsChecked_Lambda([Get]{return Get()?ECheckBoxState::Checked:ECheckBoxState::Unchecked;})
            .OnCheckStateChanged_Lambda([Set](ECheckBoxState S){Set(S==ECheckBoxState::Checked);})[Words(Label)]);
    }
    void Options(const TCHAR* Label,const TArray<TPair<FString,float>>& Items,TFunction<float()> Get,TFunction<void(float)> Set)
    {
        auto Row=SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(4,3));
        Row->AddSlot().VAlign(VAlign_Center).Padding(0,0,4,0)[Words(Label)];
        for(const auto& Entry:Items)
            Row->AddSlot()[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Tile)
                .TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Entry.Key)).ContentPadding(FMargin(6,4))
                .ForegroundColor_Lambda([Get,V=Entry.Value]{return FSlateColor(FMath::IsNearlyEqual(Get(),V)?FMenuStyle::Get().Gold:FMenuStyle::Get().Ink);})
                .OnClicked_Lambda([Set,V=Entry.Value]{Set(V);return FReply::Handled();})];
        Add(Row);
    }
    void Render()
    {
        Body->ClearChildren();
        if(Page==0)
        {
            Add(Words(TEXT("Appearance"),true));Add(MakeOpenLegendCharacterFrameSelector());
            Options(TEXT("UI scale"),{{TEXT("Auto"),0},{TEXT("90%"),.9f},{TEXT("100%"),1},{TEXT("115%"),1.15f},{TEXT("130%"),1.3f}},
                []{return Prefs().Scale;},[](float V){Prefs().Scale=V;Prefs().Save();});
            Toggle(TEXT("Reduce motion"),[]{return IsGlassMotionReduced();},[](bool B){SetGlassMotionReduced(B);});
            Add(Words(TEXT("Speech captions"),true));
            Toggle(TEXT("Pause caption countdowns"),[]{return Prefs().Paused;},[](bool B){Prefs().Paused=B;Prefs().Save();});
            Options(TEXT("Reading time"),{{TEXT("1×"),1},{TEXT("1.5×"),1.5f},{TEXT("2×"),2},{TEXT("3×"),3}},
                []{return Prefs().Reading;},[](float V){Prefs().Reading=V;Prefs().Save();});
        }
        else if(Page==1)
        {
            if(Camera)Add(Camera.ToSharedRef());
            Add(Words(TEXT("Graphics"),true));
            Options(TEXT("Rendering quality"),{{TEXT("Economy"),0.f},{TEXT("High (Lumen)"),1.f}},
                []{return Prefs().HighLumenTier?1.f:0.f;},
                [](float V){SetOpenLegendGraphicsTier(V>0.5f);});
            Add(Words(TEXT("High (Lumen) turns on dynamic lighting and detailed hair for close inspection; Economy stays the default.")));
            Options(TEXT("Shadow quality"),{{TEXT("Economy"),1},{TEXT("Detailed"),3}},
                []{const auto* G=UGameUserSettings::GetGameUserSettings();return G&&G->GetShadowQuality()>=2?3.f:1.f;},
                [](float V){if(auto* G=UGameUserSettings::GetGameUserSettings()){G->SetShadowQuality(FMath::RoundToInt(V));G->ApplyNonResolutionSettings();G->SaveSettings();}});
            Add(Words(TEXT("See through foreground obstructions"),true));
            Add(Words(TEXT("Your player profile · each change is saved")));
            ProfileChoice(TEXT("See-through reveal"), TEXT("revealMode"),
                {{TEXT("off"),TEXT("Off")},{TEXT("player"),TEXT("Player only")},{TEXT("nearby"),TEXT("Nearby visible objects")}},
                [this]{return Reveal.Mode;});
            TArray<FMenuChoice> Radii;
            for (int N = 2; N <= 12; N += 2) Radii.Add({FString::FromInt(N), FString::Printf(TEXT("%d metres"),N)});
            ProfileChoice(TEXT("Reveal radius"),TEXT("revealRadius"),MoveTemp(Radii),
                [this]{return FString::FromInt(FMath::RoundToInt(Reveal.Radius));});
            ProfileChoice(TEXT("Reveal strength"),TEXT("revealStrength"),
                {{TEXT("0.35"),TEXT("Subtle")},{TEXT("0.7"),TEXT("Balanced")},{TEXT("0.9"),TEXT("Strong")}},
                [this]{return FString::SanitizeFloat(FMath::RoundToDouble(100. * Reveal.Strength) / 100., 0);});
            Add(Words(TEXT("You can reveal subjects your character can already see.")));
            Add(SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).AutoWrapText(true)
                .Text_Lambda([this]{return FText::FromString(Message);}));
            Add(SNew(SButton).ButtonStyle(&FMenuStyle::Get().Button).TextStyle(&FMenuStyle::Get().Label)
                .Visibility_Lambda([this]{return (!bLoaded || bReadBackNeeded) && !bBusy && !Scope.IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed;})
                .Text(FText::FromString(TEXT("Reload visibility preferences")))
                .OnClicked_Lambda([this]{ReadProfile();return FReply::Handled();}));
            Toggle(TEXT("Show rendering rate in the world"),[]{return Prefs().Rate;},[](bool B){Prefs().Rate=B;Prefs().Save();});
        }
        else
        {
            Add(Words(TEXT("Interacting with the world"),true));
            Add(Words(TEXT("Click the ground to walk or a subject to look closer. A short right-click opens the subject’s actions. Press V to browse what your character can see.")));
            Add(Words(TEXT("Camera"),true));
            Add(Words(TEXT("Hold the right mouse button and drag to turn or tilt. Hold Shift while right-dragging, or drag with the middle button, to pan. Scroll to zoom.")));
            Add(Words(TEXT("Use the arrow keys to turn or tilt, Shift + arrows to pan, and Home to recenter. Camera & graphics lets you lock rotation and change the camera shortcut.")));
            Add(Words(TEXT("Keyboard shortcuts"),true));
            Add(Words(TEXT("W / A / S / D   Walk\n1–9, 0   Choose a quick slot\nC or I   Character and inventory\nJ   Journal    M   Map    K   Crafting    B   Building\nX   Switch cameras (default)\nShift + S   Speak    Shift + A   Act    Shift + T   Combat mode\nEscape   Cancel the current choice or open Game")));
            Add(Words(TEXT("World owners and admins can pause or resume from Game.")));
            Add(Words(TEXT("While writing, Enter sends and Shift + Enter starts a new line.")));
        }
    }
    TWeakObjectPtr<UOpenLegendSession> Session;
    TFunction<void(const FOpenLegendReveal&)> ApplyReveal;
    FOpenLegendReveal Reveal;
    FString Scope, Epoch, Message;
    uint64 Request = 0;
    bool bLoaded = false, bBusy = false, bReadBackNeeded = false;
    TSharedPtr<SVerticalBox> Body;
    TSharedPtr<SWidget> Camera;
    int32 Page=0;
};
}
float OpenLegendHudScale(FVector2D Size)
{ return Prefs().Scale>0?Prefs().Scale:FMath::Clamp(float(FMath::Min(Size.X/1920.,Size.Y/1080.)),.9f,1.f); }
bool OpenLegendCaptionTimersPaused(){return Prefs().Paused;}
float OpenLegendCaptionReadingScale(){return Prefs().Reading;}
bool OpenLegendShowFrameRate(){return Prefs().Rate;}
bool OpenLegendHighLumenTier(){return Prefs().HighLumenTier;}
void SetOpenLegendGraphicsTier(bool bHighLumen)
{
    Prefs().HighLumenTier=bHighLumen;
    Prefs().Save();
    ApplyTierSetting(bHighLumen);
}
void ApplyOpenLegendGraphicsTier(){ApplyTierSetting(Prefs().HighLumenTier);}
FSimpleMulticastDelegate& OnOpenLegendGraphicsTierChanged(){return GraphicsTierDelegate();}
TSharedRef<SWidget> MakeOpenLegendSettings(UOpenLegendSession& Session,TSharedRef<SWidget> Controls,
    TFunction<void(const FOpenLegendReveal&)> ApplyReveal)
{ return SNew(SSettings).Camera(Controls).Session(&Session).ApplyReveal(MoveTemp(ApplyReveal)); }
void SetOpenLegendSettingsPage(SWidget& Settings, bool bControls)
{ static_cast<SSettings&>(Settings).ChoosePage(bControls); }
