#include "OpenLegendSettings.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Net/OpenLegendSession.h"
#include "GameFramework/GameUserSettings.h"
#include "Misc/ConfigCacheIni.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Input/SComboBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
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
    return SNew(STextBlock).Text(FText::FromString(Value)).Font(Heading?S.Title(15):S.Body(12))
        .ColorAndOpacity(Heading?S.Gold:S.Ink).AutoWrapText(true);
}
class SSettings final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SSettings) {} SLATE_ARGUMENT(TSharedPtr<SWidget>, Camera) SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        auto Tabs=SNew(SHorizontalBox);Camera=A._Camera;
        static const TCHAR* Names[]={TEXT("Appearance & reading"),TEXT("Camera & graphics"),TEXT("Controls & help")};
        for(int32 I=0;I<3;++I)Tabs->AddSlot().AutoWidth().Padding(0,0,3,0)[
            SNew(SButton).ButtonStyle(&FMenuStyle::Get().Tile).TextStyle(&FMenuStyle::Get().Label)
                .ForegroundColor_Lambda([this,I]{return FSlateColor(I==Page?FMenuStyle::Get().Gold:FMenuStyle::Get().Ink);})
                .Text(FText::FromString(Names[I])).OnClicked_Lambda([this,I]{Page=I;Render();return FReply::Handled();})];
        ChildSlot[SNew(SVerticalBox)+SVerticalBox::Slot().AutoHeight()[Tabs]+SVerticalBox::Slot().AutoHeight().Padding(0,8)[SAssignNew(Body,SVerticalBox)]];
        Render();
    }
private:
    void Add(const TSharedRef<SWidget>& W){Body->AddSlot().AutoHeight().Padding(0,3)[W];}
    void Toggle(const TCHAR* Label,TFunction<bool()> Get,TFunction<void(bool)> Set)
    {
        Add(SNew(SCheckBox).IsChecked_Lambda([Get]{return Get()?ECheckBoxState::Checked:ECheckBoxState::Unchecked;})
            .OnCheckStateChanged_Lambda([Set](ECheckBoxState S){Set(S==ECheckBoxState::Checked);})[Words(Label)]);
    }
    void Options(const TCHAR* Label,const TArray<TPair<FString,float>>& Items,TFunction<float()> Get,TFunction<void(float)> Set)
    {
        auto Row=SNew(SHorizontalBox);
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0,0,8,0)[Words(Label)];
        for(const auto& Entry:Items)
            Row->AddSlot().AutoWidth().Padding(1,0)[SNew(SButton).ButtonStyle(&FMenuStyle::Get().Tile)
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
            Options(TEXT("Shadow quality"),{{TEXT("Economy"),1},{TEXT("Detailed"),3}},
                []{const auto* G=UGameUserSettings::GetGameUserSettings();return G&&G->GetShadowQuality()>=2?3.f:1.f;},
                [](float V){if(auto* G=UGameUserSettings::GetGameUserSettings()){G->SetShadowQuality(FMath::RoundToInt(V));G->ApplyNonResolutionSettings();G->SaveSettings();}});
            Toggle(TEXT("Show rendering rate in the world"),[]{return Prefs().Rate;},[](bool B){Prefs().Rate=B;Prefs().Save();});
        }
        else
        {
            Add(Words(TEXT("Interacting with the world"),true));
            Add(Words(TEXT("Click the ground to move. Right-click a subject for its actions. Hold the right mouse button and drag to look around. Release it to use the pointer.")));
            Add(Words(TEXT("Keyboard shortcuts"),true));
            Add(Words(TEXT("W A S D   Move\n1–9, 0   Choose a quick slot\nC   Character    I   Inventory    J   Journal    M   Map    K   Crafting\nShift + S   Speak    Shift + A   Act\nEscape   Close the current choice or open Game")));
        }
    }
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
TSharedRef<SWidget> MakeOpenLegendSettings(UOpenLegendSession&,TSharedRef<SWidget> Controls)
{ return SNew(SSettings).Camera(Controls); }
