#include "OpenLegendWorldHud.h"
#include "OpenLegendArt.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Net/OpenLegendSession.h"
#include "Framework/Application/IMenu.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;
class SSlotButton final : public SButton
{
public:
    FSimpleDelegate Choose;
    FReply OnMouseButtonUp(const FGeometry& G,const FPointerEvent& E) override
    {
        if(E.GetEffectingButton()==EKeys::RightMouseButton){Choose.ExecuteIfBound();return FReply::Handled();}
        return SButton::OnMouseButtonUp(G,E);
    }
    FReply OnKeyDown(const FGeometry& G,const FKeyEvent& E) override
    {
        if(E.GetKey()==EKeys::F10 && E.IsShiftDown()){Choose.ExecuteIfBound();return FReply::Handled();}
        return SButton::OnKeyDown(G,E);
    }
};
class SQuickSlots final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SQuickSlots) {} SLATE_ARGUMENT(UOpenLegendSession*,Session)
        SLATE_ARGUMENT(TFunction<void(const FString&)>, OpenItem) SLATE_END_ARGS()
    void Construct(const FArguments& Args)
    {
        Session=Args._Session;OpenItem=Args._OpenItem;
        const auto& S=FMenuStyle::Get();
        auto Bar=SNew(SHorizontalBox);
        for(int32 I=0;I<UE_ARRAY_COUNT(Slots);++I)
        {
            auto& Slot=Slots[I];
            const FString Number=FString::FromInt((I+1)%10);
            Bar->AddSlot().AutoWidth().Padding(2,0)[SNew(SBox).WidthOverride(48).HeightOverride(48)[
                SAssignNew(Slot.Button,SSlotButton).ButtonStyle(&S.Tile).ContentPadding(3)
                    .ToolTip(MakeJadeToolTip(TAttribute<FText>::CreateLambda([this,I]{return Hint(I);}))).AccessibleText_Lambda([this,I]{return Hint(I);})
                    .OnClicked_Lambda([this,I]{Activate(I);return FReply::Handled();})[
                        SNew(SOverlay)+SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[SAssignNew(Slot.Art,SBox)]
                        +SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top)[SNew(STextBlock).Font(S.Body(10))
                            .ColorAndOpacity(S.Gold).Text(FText::FromString(Number))]
                        +SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom)[SAssignNew(Slot.Quantity,STextBlock).Font(S.Body(10)).ColorAndOpacity(S.Ink)]]]];
            Slot.Button->Choose=FSimpleDelegate::CreateSP(SharedThis(this),&SQuickSlots::Choose,I);
        }
        ChildSlot[Bar];Args._Session->OnViewChanged.AddSP(SharedThis(this),&SQuickSlots::Refresh);Refresh();
    }
    bool Activate(int32 I)
    {
        if(I<0 || I>=UE_ARRAY_COUNT(Slots) || Scope.IsEmpty())return false;
        if(Slots[I].Item && OpenItem)OpenItem(Slots[I].Id);
        else Choose(I);
        return true;
    }
private:
    struct FSlot {FString Id;FObject Item;TSharedPtr<SSlotButton> Button;TSharedPtr<SBox> Art;TSharedPtr<STextBlock> Quantity;};
    FText Hint(int32 I)const
    {
        const auto& Slot=Slots[I];const auto Name=String(Slot.Item,TEXT("name"));
        return FText::FromString(FString::Printf(TEXT("Quick slot %d: %s"),(I+1)%10,Name.IsEmpty()?TEXT("Empty"):*Name));
    }
    void PaintSlot(FSlot& Slot)
    {
        const auto Release=Object(Session.IsValid()?Session->GetView():nullptr,TEXT("presentationRelease"));
        Slot.Art->SetContent(Slot.Item?MakeItemArt(Slot.Item,IsInstalledArtRelease(Release),32):SNullWidget::NullWidget);
        const int32 Quantity=FMath::FloorToInt(NumberOr(Slot.Item,TEXT("quantity"),0));
        Slot.Quantity->SetText(Quantity>1?FText::AsNumber(Quantity):FText::GetEmpty());
    }
    void Refresh()
    {
        const auto View=Session.IsValid()?Session->GetView():nullptr;
        const auto Player=Object(View,TEXT("player")), Access=Object(View,TEXT("access"));
        const FString NewOwner=String(View,TEXT("worldId"))+TEXT("|")+String(View,TEXT("saveTimeline"))+TEXT("|")+String(Player,TEXT("id"));
        const bool bNewOwner=Owner!=NewOwner;
        const auto NewScope=String(Access,TEXT("scope"));
        const auto Revision=Object(Player,TEXT("inventoryReadRevision"));
        const double NewInventory=NumberOr(Player,TEXT("inventoryRevision"),-1), NewBindings=NumberOr(Revision,TEXT("bindings"),-1),
            NewDisclosure=NumberOr(Revision,TEXT("disclosure"),-1), NewControl=NumberOr(Access,TEXT("controlGeneration"),-1);
        const auto Epoch=String(View,TEXT("historyEpoch"));
        if(!bNewOwner && Scope==NewScope && LastEpoch==Epoch && NewInventory==Inventory && NewBindings==Bindings
            && NewDisclosure==Disclosure && NewControl==Control)return;
        if(bNewOwner || NewScope!=Scope || NewDisclosure!=Disclosure || LastEpoch!=Epoch)ClosePicker();
        Owner=NewOwner;Scope=NewScope;Inventory=NewInventory;Bindings=NewBindings;Disclosure=NewDisclosure;Control=NewControl;LastEpoch=Epoch;
        if(bNewOwner)
        {
            const auto& Items=Array(Player,TEXT("inventory"));
            for(int32 I=0;I<UE_ARRAY_COUNT(Slots);++I)
                Slots[I].Id=Items.IsValidIndex(I)?String(Record(Items[I]),TEXT("id")):FString();
        }
        ReadBindings();
        if(Editing!=INDEX_NONE)ReadPage({},false);
    }
    void ReadBindings()
    {
        const auto Request=++BindingGeneration;
        TArray<TSharedPtr<FJsonValue>> Ids;TSet<FString> Seen;
        for(auto& Slot:Slots)
        {
            Slot.Item.Reset();PaintSlot(Slot);
            if(!Slot.Id.IsEmpty() && !Seen.Contains(Slot.Id)){
                Seen.Add(Slot.Id);Ids.Add(MakeShared<FJsonValueString>(Slot.Id));}
        }
        if(Scope.IsEmpty() || Ids.IsEmpty() || !Session.IsValid())return;
        auto Body=MakeShared<FJsonObject>();Body->SetArrayField(TEXT("itemIds"),MoveTemp(Ids));
        Session->Send(TEXT("/api/inventory/bindings"),Body,[Weak=TWeakPtr<SQuickSlots>(SharedThis(this)),Request](int32 Code,FObject Page){
            const auto Self=Weak.Pin();if(!Self||Request!=Self->BindingGeneration||Code!=200||!Bool(Page,TEXT("ok")))return;
            for(const auto& Value:Array(Page,TEXT("items"))){
                const auto Item=Record(Value);const auto Id=String(Item,TEXT("id"));
                for(auto& Slot:Self->Slots)if(SameWireText(Slot.Id,Id)){Slot.Item=Item;Self->PaintSlot(Slot);}
            }
        });
    }
    void ClosePicker()
    {
        if(auto Popup=Menu.Pin())Popup->Dismiss();
        Menu.Reset();Editing=INDEX_NONE;Rows.Reset();++PageGeneration;
    }
    void Choose(int32 I)
    {
        if(Scope.IsEmpty()||!Session.IsValid())return;
        ClosePicker();Editing=I;Selection=Slots[I].Id;Container.Reset();
        const auto& S=FMenuStyle::Get();
        auto Panel=SNew(SBox).WidthOverride(300).MaxDesiredHeight(375)[SNew(SJadePane).Padding(10)[SNew(SVerticalBox)
            +SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(S.Title(16)).Text(FText::FromString(TEXT("Choose a quick-slot item")))]
            +SVerticalBox::Slot().AutoHeight()[SNew(SBox).MaxDesiredHeight(245)[SNew(SScrollBox)+SScrollBox::Slot()[SAssignNew(Rows,SVerticalBox)]]]
            +SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                +SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Primary).TextStyle(&S.Label).Text(FText::FromString(TEXT("Assign")))
                    .IsEnabled_Lambda([this]{return !Selection.IsEmpty();}).OnClicked_Lambda([this]{Assign(Selection);return FReply::Handled();})]
                +SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Button).TextStyle(&S.Label).Text(FText::FromString(TEXT("Clear slot")))
                    .OnClicked_Lambda([this]{Assign({});return FReply::Handled();})]
                +SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Button).TextStyle(&S.Label).Text(FText::FromString(TEXT("Cancel")))
                    .OnClicked_Lambda([this]{ClosePicker();return FReply::Handled();})]]]];
        const auto& G=Slots[I].Button->GetCachedGeometry();
        auto Popup=FSlateApplication::Get().PushMenu(Slots[I].Button.ToSharedRef(),FWidgetPath(),Panel,G.GetAbsolutePosition(),FPopupTransitionEffect(FPopupTransitionEffect::TypeInPopup));
        Menu=Popup;
        if(Popup){Popup->GetOnMenuDismissed().AddSP(SharedThis(this),&SQuickSlots::Dismissed);ReadPage({},false);}
    }
    void Dismissed(TSharedRef<IMenu> Which)
    { if(Menu.Pin()==Which){Menu.Reset();Editing=INDEX_NONE;Rows.Reset();++PageGeneration;} }
    void Assign(FString Id)
    {
        if(Editing==INDEX_NONE || Scope.IsEmpty())return;
        Slots[Editing].Id=MoveTemp(Id);ClosePicker();ReadBindings();
    }
    void ReadPage(FString Cursor,bool bAppend)
    {
        if(!Rows || !Session.IsValid())return;
        const auto Request=++PageGeneration; if(!bAppend)Rows->ClearChildren();
        if(NextButton){Rows->RemoveSlot(NextButton.ToSharedRef());NextButton.Reset();}
        auto Body=MakeShared<FJsonObject>();if(!Container.IsEmpty())Body->SetStringField(TEXT("containerId"),Container);
        if(!Cursor.IsEmpty())Body->SetStringField(TEXT("cursor"),Cursor);
        const auto Weak=TWeakPtr<SQuickSlots>(SharedThis(this));
        Session->Send(TEXT("/api/inventory"),Body,[Weak,Request,bAppend](int32 Code,FObject Page){
            const auto Self=Weak.Pin();if(!Self || Request!=Self->PageGeneration || !Self->Rows)return;
            if(Code!=200 || !Bool(Page,TEXT("ok"))){Self->AddText(TEXT("Could not read your belongings."));return;}
            const auto& S=FMenuStyle::Get();
            if(!bAppend && !Self->Container.IsEmpty())Self->Rows->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&S.Button)
                .Text(FText::FromString(TEXT("Your belongings"))).OnClicked_Lambda([Weak]{if(auto P=Weak.Pin()){P->Container.Reset();P->ReadPage({},false);}return FReply::Handled();})];
            const auto& Items=Array(Page,TEXT("items"));
            for(const auto& Value:Items){
                const auto Item=Record(Value);const auto Name=String(Item,TEXT("name"));const auto Id=String(Item,TEXT("id"));if(Id.IsEmpty())continue;
                auto Row=SNew(SHorizontalBox);Self->Rows->AddSlot().AutoHeight()[Row];
                Row->AddSlot().FillWidth(1)[SNew(SButton).ButtonStyle(&S.Tile).TextStyle(&S.Label)
                    .Text_Lambda([Weak,Name,Id]{const auto P=Weak.Pin();return FText::FromString(P&&P->Selection==Id?TEXT("✓ ")+Name:Name);})
                    .OnClicked_Lambda([Weak,Id]{if(auto P=Weak.Pin())P->Selection=Id;return FReply::Handled();})];
                if(Object(Item,TEXT("container")))Row->AddSlot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Button).TextStyle(&S.Label)
                    .Text(FText::FromString(TEXT("Open"))).OnClicked_Lambda([Weak,Id]{if(auto P=Weak.Pin()){P->Container=Id;P->ReadPage({},false);}return FReply::Handled();})];
            }
            const auto Next=String(Page,TEXT("next"));
            if(!Next.IsEmpty())Self->Rows->AddSlot().AutoHeight()[SAssignNew(Self->NextButton,SButton).ButtonStyle(&S.Button)
                .Text(FText::FromString(TEXT("More belongings"))).OnClicked_Lambda([Weak,Next]{if(auto P=Weak.Pin())P->ReadPage(Next,true);return FReply::Handled();})];
            if(Items.IsEmpty()&&!bAppend)Self->AddText(TEXT("No items here."));
        });
    }
    void AddText(const TCHAR* Text){Rows->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Text))];}
    FSlot Slots[10];
    TFunction<void(const FString&)> OpenItem;
    TWeakObjectPtr<UOpenLegendSession> Session;
    FString Owner,Scope,LastEpoch,Selection,Container;
    double Inventory=-1,Bindings=-1,Disclosure=-1,Control=-1;
    uint64 BindingGeneration=0,PageGeneration=0;
    int32 Editing=INDEX_NONE;
    TWeakPtr<IMenu> Menu;
    TSharedPtr<SVerticalBox> Rows;
    TSharedPtr<SButton> NextButton;
};
}
TSharedRef<SWidget> MakeOpenLegendQuickSlots(UOpenLegendSession& Session,TFunction<void(const FString&)> OpenItemActions)
{ return SNew(SQuickSlots).Session(&Session).OpenItem(MoveTemp(OpenItemActions)); }
bool ActivateOpenLegendQuickSlot(SWidget& Widget,int32 Index) { return static_cast<SQuickSlots&>(Widget).Activate(Index); }
