#include "OpenLegendPlayer.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendMenuStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

TSharedRef<SWidget> AOpenLegendPlayer::BuildConstructionPanel()
{
    return SAssignNew(BuildChoices, SVerticalBox);
}

void AOpenLegendPlayer::ReadBuildChoices()
{
    const uint64 Generation = ++BuildRequest;
    BuildDefinition.Reset();
    BuildChoices->ClearChildren();
    const auto View = Session()->GetView();
    BuildScope = String(Object(View, TEXT("access")), TEXT("scope"));
    BuildTimeline = String(View, TEXT("saveTimeline"));
    TWeakObjectPtr<AOpenLegendPlayer> Weak(this);
    Session()->Read(TEXT("/api/construction/hearths"), [Weak, Generation](int32 Code, FObject Result)
    {
        auto* P = Weak.Get();
        if (!P || !P->BuildReadIsCurrent(Generation)) return;
        auto& Style = FMenuStyle::Get();
        const auto Label = [&](const FString& Words)
        {
            if (!Words.IsEmpty()) P->BuildChoices->AddSlot().AutoHeight().Padding(4)[
                SNew(STextBlock).AutoWrapText(true).TextStyle(&Style.Label).Text(FText::FromString(Words))];
        };
        if (Code != 200 || !Result) { Label(TEXT("Building choices could not be read. Reopen Building to try again.")); return; }
        if (Array(Result, TEXT("choices")).IsEmpty()) Label(TEXT("No building plans are available here."));
        for (const auto& Row : Array(Result, TEXT("choices")))
        {
            const auto Choice = Record(Row), Definition = Object(Choice, TEXT("definition"));
            if (!Definition) continue;
            Label(String(Choice, TEXT("name")));
            Label(String(Choice, TEXT("description")));
            Label(FString::Printf(TEXT("%s × %s"), *FText::AsNumber(NumberOr(Choice, TEXT("inputQuantity"), 0)).ToString(),
                *String(Choice, TEXT("inputName"))));
            Label(String(Choice, TEXT("help")));
            P->BuildChoices->AddSlot().AutoHeight().Padding(4)[SNew(SButton).ButtonStyle(&Style.Button)
                .TextStyle(&Style.Label).HAlign(HAlign_Center).Text(FText::FromString(TEXT("Choose a site")))
                .IsEnabled_Lambda([Weak, Result] { return Weak.IsValid() && Weak->CanSubmitCommand() && Bool(Result, TEXT("authorized")); })
                .OnClicked_Lambda([Weak, Definition, Choice]
                {
                    if (auto* Player = Weak.Get(); Player && Player->ShowMenu(EOpenLegendMenuPage::Closed))
                    {
                        Player->BuildDefinition = Definition;
                        Player->BuildAction = String(Choice, TEXT("actionLabel"));
                        Player->bPickingBuildSite = true;
                        Player->Outcome = TEXT("Click a spot on the ground. Escape cancels.");
                    }
                    return FReply::Handled();
                })];
        }
        if (!Bool(Result, TEXT("authorized"))) Label(String(Result, TEXT("reason")));
    });
}

bool AOpenLegendPlayer::BuildReadIsCurrent(uint64 Request) const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    return View && MenuPage == EOpenLegendMenuPage::Building && Request == BuildRequest
        && BuildTimeline.Equals(String(View, TEXT("saveTimeline")), ESearchCase::CaseSensitive)
        && BuildScope.Equals(String(Object(View, TEXT("access")), TEXT("scope")), ESearchCase::CaseSensitive);
}

void AOpenLegendPlayer::ReviewBuildSite(const FVector& Position, const FString& Support)
{
    bPickingBuildSite = false;
    if (!BuildDefinition || !Session() || !CanSubmitCommand()) return;
    auto Definition = BuildDefinition;
    const FString Label = BuildAction;
    const FString Scope = BuildScope, Timeline = BuildTimeline;
    if (!ShowMenu(EOpenLegendMenuPage::Building) || Scope != BuildScope || Timeline != BuildTimeline) return;
    // Cancel the catalogue read from opening Building. This selection now owns the visible page.
    const uint64 Request = ++BuildRequest;
    auto Plan = MakeShared<FJsonObject>();
    auto Point = EncodePoint(Position);
    Point->SetStringField(TEXT("surfaceId"), Support);
    Plan->SetObjectField(TEXT("definition"), MakeShared<FJsonObject>(*Definition));
    Plan->SetObjectField(TEXT("site"), Point);
    TWeakObjectPtr<AOpenLegendPlayer> Weak(this);
    BuildChoices->ClearChildren();
    const auto& Style = FMenuStyle::Get();
    BuildChoices->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Checking this site…")))];
    Session()->Send(TEXT("/api/construction/hearth-preview"), Plan, [Weak, Request, Plan, Label](int32 Code, FObject Result)
    {
        auto* P = Weak.Get();
        if (!P || !P->BuildReadIsCurrent(Request)) return;
        const auto& Skin = FMenuStyle::Get();
        P->BuildChoices->ClearChildren();
        const bool bAccepted = Code == 200 && Bool(Result, TEXT("ok"));
        const auto Message = String(Result, TEXT("message"));
        P->BuildChoices->AddSlot().AutoHeight().Padding(5)[SNew(STextBlock).AutoWrapText(true)
            .TextStyle(&Skin.Label).Text(FText::FromString(Message.IsEmpty() && !bAccepted ? TEXT("This site could not be checked.") : Message))];
        if (bAccepted)
            P->BuildChoices->AddSlot().AutoHeight().Padding(4)[SNew(SButton).ButtonStyle(&Skin.Primary)
                .TextStyle(&Skin.Label).Text(FText::FromString(Label)).IsEnabled_Lambda([Weak]{return Weak.IsValid() && Weak->CanSubmitCommand();})
                .OnClicked_Lambda([Weak, Request, Plan]
                {
                    if (auto* Player = Weak.Get(); Player && Player->BuildReadIsCurrent(Request))
                    {
                        auto Command = MakeShared<FJsonObject>();
                        Command->SetStringField(TEXT("type"), TEXT("place-hearth"));
                        Command->SetObjectField(TEXT("hearthPlan"), Plan);
                        if (Player->SubmitCommand(Command)) Player->ShowMenu(EOpenLegendMenuPage::Closed);
                    }
                    return FReply::Handled();
                })];
        P->BuildChoices->AddSlot().AutoHeight().Padding(4)[SNew(SButton).ButtonStyle(&Skin.Button)
            .TextStyle(&Skin.Label).Text(FText::FromString(TEXT("Choose another site")))
            .OnClicked_Lambda([Weak]{ if (auto* Player = Weak.Get()) Player->ReadBuildChoices(); return FReply::Handled(); })];
    });
}
