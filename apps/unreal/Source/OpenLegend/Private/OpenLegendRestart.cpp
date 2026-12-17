#include "OpenLegendPlayer.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

TSharedRef<SWidget> AOpenLegendPlayer::BuildRestartPanel()
{
    const auto& Style = FMenuStyle::Get();
    const auto Request = [this] { return Session() ? Session()->GetRestart() : nullptr; };
    const auto CanConfirm = [this]
    {
        const auto* Owner = Session();
        return MenuPage == EOpenLegendMenuPage::Restart && Owner && Owner->CanRestartScenario()
            && !Owner->GetRestart() && !RestartReviewOwner.IsEmpty()
            && SameWireText(RestartReviewOwner, Owner->GetPrivateDraftOwner());
    };
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(6, 12, 6, 8)[
            SNew(STextBlock).Font(Style.Title(15)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                .Visibility_Lambda([Request] { return Request() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
                .Text(NSLOCTEXT("OpenLegend", "RestartQuestion", "Start this scenario over for everyone?"))]
        + SVerticalBox::Slot().AutoHeight().Padding(6, 4, 6, 16)[
            SNew(STextBlock).Font(Style.Body(10.5f)).ColorAndOpacity(Style.Ink).AutoWrapText(true)
                .LineHeightPercentage(1.12f).Text_Lambda([Request]
                {
                    if (const auto* Restart = Request(); Restart && !Restart->Message.IsEmpty()) return Restart->Message;
                    return NSLOCTEXT("OpenLegend", "RestartWarning",
                        "Everyone will return to the beginning. AI spending still counts against the current allowance. "
                        "The server keeps the previous world as “Before last load”. An operator can restore it while the server is stopped.");
                })]
        + SVerticalBox::Slot().AutoHeight().Padding(6, 4)[
            SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(10, 8))
            + SWrapBox::Slot()[SNew(SBox).MinDesiredHeight(32)[
                SNew(SButton).ButtonStyle(&Style.Quiet).TextStyle(&Style.ControlLabel)
                    .Text_Lambda([Request]
                    {
                        if (const auto* Restart = Request())
                            return Restart->bFinished ? NSLOCTEXT("OpenLegend", "DismissRestart", "Dismiss result")
                                : NSLOCTEXT("OpenLegend", "CloseRestart", "Close");
                        return NSLOCTEXT("OpenLegend", "CancelRestart", "Cancel");
                    })
                    .OnClicked_Lambda([this]
                    {
                        if (auto* Owner = Session()) Owner->DismissRestartResult();
                        ShowMenu(EOpenLegendMenuPage::Closed);
                        return FReply::Handled();
                    })]]
            + SWrapBox::Slot()[SNew(SMenuReadRegion).WaitingSince_Lambda([Request]
                {
                    const auto* Restart = Request();
                    return Restart ? Restart->WaitingSince : 0.;
                })[SNew(SBox).MinDesiredHeight(32).Visibility_Lambda([Request]
                    {
                        const auto* Restart = Request();
                        return Restart && Restart->bFinished ? EVisibility::Collapsed : EVisibility::Visible;
                    })[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.ControlLabel)
                        .Text(NSLOCTEXT("OpenLegend", "ConfirmRestart", "Confirm restart"))
                        .IsEnabled_Lambda(CanConfirm).OnClicked_Lambda([this, CanConfirm]
                        {
                            if (CanConfirm()) Session()->RestartScenario();
                            return FReply::Handled();
                        })]]]];
}
