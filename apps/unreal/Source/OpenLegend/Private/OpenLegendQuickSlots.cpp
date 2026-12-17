#include "OpenLegendWorldHud.h"
#include "OpenLegendHotbarStyle.h"
#include "OpenLegendSettings.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "OpenLegendArt.h"
#include "OpenLegendChoice.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "Net/OpenLegendSession.h"
#include "Framework/Application/IMenu.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SWindow.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;
class SSlotButton final : public SMenuToggleButton
{
public:
    FSimpleDelegate Choose;
    FReply OnMouseButtonDown(const FGeometry& G,const FPointerEvent& E) override
    {
        // A plain button lets a secondary press reach the game viewport. Own
        // the whole gesture so its release returns to the slot that was pressed.
        if (E.GetEffectingButton()==EKeys::RightMouseButton && Choose.IsBound())
            return FReply::Handled().CaptureMouse(AsShared());
        return SButton::OnMouseButtonDown(G,E);
    }
    FReply OnMouseButtonUp(const FGeometry& G,const FPointerEvent& E) override
    {
        if (E.GetEffectingButton()==EKeys::RightMouseButton && HasMouseCapture())
        {
            if (G.IsUnderLocation(E.GetScreenSpacePosition())) Choose.ExecuteIfBound();
            return FReply::Handled().ReleaseMouseCapture();
        }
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
        SLATE_ARGUMENT(TFunction<void(const FString&, const FString&)>, OpenItem) SLATE_END_ARGS()
    void Construct(const FArguments& Args)
    {
        Session=Args._Session;OpenItem=Args._OpenItem;
        const auto& S=FMenuStyle::Get();
        auto Bar=SNew(SHorizontalBox);
        for(int32 I=0;I<UE_ARRAY_COUNT(Slots);++I)
        {
            auto& Slot=Slots[I];
            const FString Number=FString::FromInt((I+1)%10);
            Bar->AddSlot().AutoWidth().Padding(2,0)[SNew(SBox).WidthOverride_Lambda([]{return QuickSlotSize().X;}).HeightOverride_Lambda([]{return QuickSlotSize().Y;})[
                SAssignNew(Slot.Button,SSlotButton).ButtonStyle(&HotbarTile(true)).ContentPadding(4)
                    .ToolTip(MakeJadeToolTip(TAttribute<FText>::CreateLambda([this,I]{return Hint(I);}))).AccessibleText_Lambda([this,I]{return Hint(I);})
                    .OnClicked_Lambda([this,I]{Activate(I);return FReply::Handled();})[
                        SNew(SOverlay)+SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[SAssignNew(Slot.Art,SBox)]
                        +SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top)[SNew(STextBlock).Font(S.Eyebrow(8.25f))
                            .ColorAndOpacity(S.Muted).Text(FText::FromString(Number))]
                        +SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top)[
                            SAssignNew(Slot.Held,SBox).WidthOverride(10).HeightOverride(10).Visibility(EVisibility::Collapsed)[
                                SNew(SImage).Image(S.Icon(TEXT("ui-act"), true))]]
                        +SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom)[SAssignNew(Slot.Quantity,STextBlock).Font(S.Eyebrow(9)).ColorAndOpacity(S.Ink)]]]];
            Slot.Button->Choose=FSimpleDelegate::CreateSP(SharedThis(this),&SQuickSlots::Choose,I);
        }
        ChildSlot[Bar];Args._Session->OnViewChanged.AddSP(SharedThis(this),&SQuickSlots::Refresh);Refresh();
    }
    bool Activate(int32 I)
    {
        if(I<0 || I>=UE_ARRAY_COUNT(Slots) || Scope.IsEmpty())return false;
        if(Slots[I].Item && OpenItem)OpenItem(Slots[I].Id,String(Slots[I].Item,TEXT("name")));
        else Choose(I);
        return true;
    }
    void DismissForHudRemoval()
    {
        const auto Popup = Menu.Pin();
        Menu.Reset();
        if (Popup) Popup->Dismiss();
        ClosePicker();
    }
private:
    static FVector2D QuickSlotSize()
    {
        if (!GEngine || !GEngine->GameViewport) return FVector2D(52,52);
        const FVector2D Size = OpenLegendHudViewportSize(*GEngine->GameViewport);
        const float Scale = OpenLegendHudScale(Size);
        const double Width = Size.X / Scale;
        if (Width < 720 || Size.Y / Scale <= 600) return FVector2D(FMath::Clamp((Width - 60.) / 10., 28., 48.),40);
        return Width < 1200 ? FVector2D(40,44) : FVector2D(52,52);
    }
    struct FSlot {FString Id;FObject Item;TSharedPtr<SSlotButton> Button;TSharedPtr<SBox> Art,Held;TSharedPtr<STextBlock> Quantity;};
    FText Hint(int32 I)const
    {
        const auto& Slot=Slots[I];const auto Name=String(Slot.Item,TEXT("name"));
        return FText::FromString(FString::Printf(TEXT("Quick slot %d: %s"),(I+1)%10,Name.IsEmpty() ? (Scope.IsEmpty() || Slot.Id.IsEmpty() ? TEXT("Empty") : TEXT("Item unavailable")) : *Name));
    }
    void PaintSlot(FSlot& Slot)
    {
        Slot.Button->SetButtonStyle(&HotbarTile(Slot.Id.IsEmpty()));
        Slot.Held->SetVisibility(Bool(Slot.Item, TEXT("equipped")) ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
        if(Slot.Item) Slot.Art->SetContent(MakeItemArt(Slot.Item,bShowItemArt,44));
        else if(!Scope.IsEmpty() && !Slot.Id.IsEmpty())
            Slot.Art->SetContent(SNew(SBox).WidthOverride(20).HeightOverride(20)[SNew(SImage).Image(FMenuStyle::Get().Icon(TEXT("ui-unavailable")))]);
        else Slot.Art->SetContent(SNullWidget::NullWidget);
        const int32 Quantity=FMath::FloorToInt(NumberOr(Slot.Item,TEXT("quantity"),0));
        Slot.Quantity->SetText(Quantity>1?FText::AsNumber(Quantity):FText::GetEmpty());
    }
    void Refresh()
    {
        const auto View=Session.IsValid()?Session->GetView():nullptr;
        const auto Player=Object(View,TEXT("player")), Access=Object(View,TEXT("access"));
        const auto DraftScope=String(Access,TEXT("privateDraftScope"));
        const bool bHasOwner=!DraftScope.IsEmpty() && SameWireText(String(Access,TEXT("actorId")),String(Player,TEXT("id")));
        const bool bTemporaryLoss=!View && Session.IsValid() && Session->IsViewTemporarilyUnavailable();
        const FString NewOwner=bHasOwner ? DraftScope+TEXT("|")+String(View,TEXT("worldId"))+TEXT("|")+String(View,TEXT("saveTimeline")) : bTemporaryLoss ? Owner : FString();
        const bool bNewOwner=!SameWireText(Owner,NewOwner);
        const auto NewScope=bHasOwner?String(Access,TEXT("scope")):FString();
        const auto Revision=Object(Player,TEXT("inventoryReadRevision"));
        const double NewInventory=NumberOr(Player,TEXT("inventoryRevision"),-1), NewBindings=NumberOr(Revision,TEXT("bindings"),-1),
            NewControl=NumberOr(Access,TEXT("controlGeneration"),-1);
        const auto NewDisclosure=String(Revision,TEXT("disclosure"));
        const auto Epoch=String(View,TEXT("historyEpoch"));
        const auto Projected=Player ? Player->TryGetField(TEXT("inventory")) : nullptr;
        const bool bSameScope=SameWireText(Scope,NewScope);
        const bool bSameEpoch=SameWireText(LastEpoch,Epoch);
        const bool bSameDisclosure=SameWireText(NewDisclosure,Disclosure);
        const bool bPreviousArt=bShowItemArt;
        bShowItemArt=IsInstalledArtRelease(Object(View,TEXT("presentationRelease")));
        if(!bNewOwner && bSameScope && bSameEpoch
            && NewInventory==Inventory && Projected==InventoryRows.Pin()
            && ((!bHasUnprojectedBindings && Editing==INDEX_NONE) || NewBindings==Bindings)
            && bSameDisclosure && NewControl==Control)
        {
            if (bPreviousArt != bShowItemArt)
            {
                ClosePicker();
                for (auto& Slot : Slots) PaintSlot(Slot);
            }
            return;
        }
        if(bNewOwner || !bSameScope || !bSameDisclosure || !bSameEpoch || bPreviousArt!=bShowItemArt)ClosePicker();
        Owner=NewOwner;Scope=NewScope;Inventory=NewInventory;Bindings=NewBindings;Disclosure=NewDisclosure;Control=NewControl;LastEpoch=Epoch;
        InventoryRows=Projected;
        if(bNewOwner)
        {
            const auto& Items=Array(Player,TEXT("inventory"));
            for(int32 I=0;I<UE_ARRAY_COUNT(Slots);++I)
                Slots[I].Id=bHasOwner && Items.IsValidIndex(I)?String(Record(Items[I]),TEXT("id")):FString();
        }
        ReadBindings();
        if(Editing!=INDEX_NONE)ReadPage({},false);
    }
    void ReadBindings()
    {
        const auto Request=++BindingGeneration;
        // The compact own view already authorizes these exact items. Ask Rust
        // for the rest, since an item outside that view may still be carried.
        TWireStringMap<FObject> Projected;
        if(!Scope.IsEmpty() && Session.IsValid())
        {
            const auto& Items=Array(Object(Session->GetView(),TEXT("player")),TEXT("inventory"));
            Projected.Reserve(Items.Num());
            for(const auto& Value:Items)
            {
                const auto Item=Record(Value);
                Projected.Add(String(Item,TEXT("id")),Item);
            }
        }
        TArray<TSharedPtr<FJsonValue>> Ids;
        TWireStringMap<bool> Seen;
        for(auto& Slot:Slots)
        {
            Slot.Item=Projected.FindRef(Slot.Id);
            PaintSlot(Slot);
            if(!Slot.Item && !Scope.IsEmpty() && !Slot.Id.IsEmpty() && !Seen.Contains(Slot.Id))
            {
                Seen.Add(Slot.Id,true);
                Ids.Add(MakeShared<FJsonValueString>(Slot.Id));
            }
        }
        bHasUnprojectedBindings=!Ids.IsEmpty();
        if(!bHasUnprojectedBindings || !Session.IsValid())return;
        auto Body=MakeShared<FJsonObject>();Body->SetArrayField(TEXT("itemIds"),MoveTemp(Ids));
        Session->Read(EOpenLegendRead::InventoryBindings,Body,[Weak=TWeakPtr<SQuickSlots>(SharedThis(this)),Request](int32 Code,FObject Page){
            const auto Self=Weak.Pin();if(!Self||Request!=Self->BindingGeneration||Code!=200||!Bool(Page,TEXT("ok")))return;
            for(const auto& Value:Array(Page,TEXT("items"))){
                const auto Item=Record(Value);const auto Id=String(Item,TEXT("id"));
                for(auto& Slot:Self->Slots)if(SameWireText(Slot.Id,Id)){Slot.Item=Item;Self->PaintSlot(Slot);}
            }
        });
    }
    void ClosePicker()
    {
        if(auto Timer=SearchTimer.Pin())UnRegisterActiveTimer(Timer.ToSharedRef());
        SearchTimer.Reset();
        if(auto Popup=Menu.Pin())Popup->Dismiss();
        Menu.Reset();Editing=INDEX_NONE;Rows.Reset();Grid.Reset();Selection.Reset();NextButton.Reset();++PageGeneration;
    }
    void Choose(int32 I)
    {
        if(Scope.IsEmpty()||!Session.IsValid())return;
        ClosePicker();Editing=I;Selection=Slots[I].Item;
        Container.Reset();Query.Reset();Filter.Reset();Sort.Reset();
        auto* Viewport=GEngine ? GEngine->GameViewport.Get() : nullptr;
        if(!Viewport){ClosePicker();return;}
        const FVector2D Available = OpenLegendHudViewportSize(*Viewport);
        const float Scale=OpenLegendHudScale(Available);
        const auto& S=FMenuStyle::Get();
        auto Filters = SNew(SHorizontalBox);
        struct FFilter { const TCHAR* Value; const TCHAR* Label; const TCHAR* Icon; };
        for(const FFilter& F : { FFilter{TEXT(""),TEXT("All items"),TEXT("ui-all")}, FFilter{TEXT("equipped"),TEXT("Equipped"),TEXT("ui-check")},
            FFilter{TEXT("containers"),TEXT("Containers"),TEXT("ui-inventory")} })
        {
            Filters->AddSlot().AutoWidth().Padding(1,0)[SNew(SButton).ButtonStyle(&S.Tile).ContentPadding(4)
                .AccessibleText(FText::FromString(F.Label)).ToolTip(MakeJadeToolTip(FText::FromString(F.Label)))
                .OnClicked_Lambda([this,F]{if(Filter!=F.Value){Filter=F.Value;ReadPage({},false);}return FReply::Handled();})[
                    SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image_Lambda([this,F]{return FMenuStyle::Get().Icon(F.Icon,Filter==F.Value);})]]];
        }
        TArray<FMenuChoice> Order{{TEXT(""),TEXT("Default order")},{TEXT("name-asc"),TEXT("Name A–Z")},{TEXT("name-desc"),TEXT("Name Z–A")},{TEXT("quantity-desc"),TEXT("Quantity high–low")}};
        Filters->AddSlot().AutoWidth().Padding(3,0)[SNew(SMenuChoice).Name(TEXT("Sort your belongings")).Options(MoveTemp(Order))
            .Current([this]{return Sort;}).Change([this](FString V){if(Sort!=V){Sort=MoveTemp(V);ReadPage({},false);}})];
        TSharedPtr<SEditableTextBox> SearchField;
        const auto SearchLabel=FText::FromString(TEXT("Search inventory"));
        auto Panel=SNew(SBox).WidthOverride(FMath::Clamp(Available.X/Scale-32,1.,560.))
            .HeightOverride(FMath::Clamp(Available.Y/Scale-32,1.,535.))[SNew(SJadePane).Padding(20)[SNew(SVerticalBox)
            +SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Font(S.Title(18)).ColorAndOpacity(S.Ink)
                .Text(FText::FromString(FString::Printf(TEXT("Quick slot %d"),(I+1)%10)))]
            +SVerticalBox::Slot().AutoHeight().Padding(0,6)[SNew(STextBlock).Font(S.Title(16)).ColorAndOpacity(S.Ink).Text(FText::FromString(TEXT("Your belongings")))]
            +SVerticalBox::Slot().AutoHeight()[SAssignNew(SearchField,SEditableTextBox).Style(&S.Field)
                .HintText(SearchLabel).AccessibleText(SearchLabel).ClearKeyboardFocusOnCommit(false)
                .OnKeyDownHandler(FOnKeyDown::CreateLambda([this](const FGeometry&,const FKeyEvent& Event) {
                    if (Event.GetKey()!=EKeys::Escape) return FReply::Unhandled();
                    ClosePicker();
                    return FReply::Handled();
                }))
                .OnTextChanged_Lambda([this](const FText& V){
                    Query=V.ToString().Left(160);
                    if(auto Timer=SearchTimer.Pin())UnRegisterActiveTimer(Timer.ToSharedRef());
                    SearchTimer=RegisterActiveTimer(.2f,FWidgetActiveTimerDelegate::CreateSP(SharedThis(this),&SQuickSlots::Search));
                })]
            +SVerticalBox::Slot().AutoHeight().Padding(0,4)[Filters]
            +SVerticalBox::Slot().FillHeight(1)[SNew(SScrollBox).ScrollBarStyle(&S.ScrollBar)
                .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
                +SScrollBox::Slot()[SAssignNew(Rows,SVerticalBox)]]
            +SVerticalBox::Slot().AutoHeight().Padding(0,4)[SNew(STextBlock).TextStyle(&S.Label).Text_Lambda([this]{
                return Selection?FText::FromString(TEXT("Selected: ")+String(Selection,TEXT("name"))):FText::GetEmpty();})]
            +SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                +SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Primary).TextStyle(&S.Label).Text(FText::FromString(TEXT("Set shortcut")))
                    .IsEnabled_Lambda([this]{return Selection.IsValid();}).OnClicked_Lambda([this]{Assign(String(Selection,TEXT("id")));return FReply::Handled();})]
                +SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Button).TextStyle(&S.Label).Text(FText::FromString(TEXT("Empty slot")))
                    .OnClicked_Lambda([this]{Assign({});return FReply::Handled();})]
                +SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Button).TextStyle(&S.Label).Text(FText::FromString(TEXT("Cancel")))
                    .OnClicked_Lambda([this]{ClosePicker();return FReply::Handled();})]]]];
        const auto Popup=PushHostedGlassMenu(*Viewport,Slots[I].Button.ToSharedRef(),Panel,
            FPopupTransitionEffect(FPopupTransitionEffect::TypeInPopup));
        Menu=Popup;
        if(!Popup){ClosePicker();return;}
        Popup->GetOnMenuDismissed().AddSP(SharedThis(this),&SQuickSlots::Dismissed);
        FSlateApplication::Get().SetKeyboardFocus(SearchField,EFocusCause::SetDirectly);
        ReadPage({},false);
    }
    EActiveTimerReturnType Search(double, float)
    {
        SearchTimer.Reset();
        if (Rows) ReadPage({},false);
        return EActiveTimerReturnType::Stop;
    }
    void Dismissed(TSharedRef<IMenu> Which)
    {
        if (Menu.Pin()!=Which) return;
        const auto Trigger=Editing==INDEX_NONE ? TWeakPtr<SSlotButton>() : TWeakPtr<SSlotButton>(Slots[Editing].Button);
        Menu.Reset(); ClosePicker();
        RegisterActiveTimer(0,FWidgetActiveTimerDelegate::CreateLambda([Trigger](double,float)
        {
            auto& Slate=FSlateApplication::Get();
            if (!Slate.AnyMenusVisible() && !Slate.GetKeyboardFocusedWidget())
            {
                if (const auto Button=Trigger.Pin()) Slate.SetKeyboardFocus(Button,EFocusCause::SetDirectly);
                else Slate.SetAllUserFocusToGameViewport();
            }
            return EActiveTimerReturnType::Stop;
        }));
    }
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
        if(!Query.IsEmpty())Body->SetStringField(TEXT("query"),Query);
        if(!Filter.IsEmpty())Body->SetStringField(TEXT("filter"),Filter);
        if(!Sort.IsEmpty())Body->SetStringField(TEXT("sort"),Sort);
        const auto Weak=TWeakPtr<SQuickSlots>(SharedThis(this));
        Session->Read(EOpenLegendRead::Inventory,Body,[Weak,Request,bAppend](int32 Code,FObject Page){
            const auto Self=Weak.Pin();if(!Self || Request!=Self->PageGeneration || !Self->Rows)return;
            if(Code!=200 || !Bool(Page,TEXT("ok"))){Self->AddText(TEXT("Could not read your belongings."));return;}
            const auto& S=FMenuStyle::Get();
            if(!bAppend && !Self->Container.IsEmpty())Self->Rows->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(&S.Button)
                .Text(FText::FromString(TEXT("Your belongings"))).OnClicked_Lambda([Weak]{if(auto P=Weak.Pin()){P->Container.Reset();P->ReadPage({},false);}return FReply::Handled();})];
            const auto& Items=Array(Page,TEXT("items"));
            if(!bAppend)
            {
                Self->Grid=SNew(SWrapBox).PreferredSize(480).UseAllottedSize(true).InnerSlotPadding(FVector2D(4,4));
                Self->Rows->AddSlot().AutoHeight()[Self->Grid.ToSharedRef()];
                Self->Cells=0;
            }
            const bool bInstalled=IsInstalledArtRelease(Object(Self->Session->GetView(),TEXT("presentationRelease")));
            for(const auto& Value:Items){
                const auto Item=Record(Value);const auto Name=String(Item,TEXT("name"));const auto Id=String(Item,TEXT("id"));if(Id.IsEmpty())continue;
                ++Self->Cells;
                TSharedPtr<SSlotButton> Tile;
                Self->Grid->AddSlot()[SNew(SBox).WidthOverride(48).HeightOverride(48)[
                    SAssignNew(Tile,SSlotButton).ButtonStyle(&S.ItemSlot()).ContentPadding(2)
                    .AccessibleText(FText::FromString(Name)).ToolTip(MakeJadeToolTip(FText::FromString(Name)))
                    .ButtonColorAndOpacity_Lambda([Weak,Id]{const auto P=Weak.Pin();return P&&SameWireText(String(P->Selection,TEXT("id")),Id)?FMenuStyle::Get().Gold:FLinearColor::White;})
                    .OnClicked_Lambda([Weak,Item]{if(auto P=Weak.Pin())P->Selection=Item;return FReply::Handled();})[
                        MakeItemArt(Item,bInstalled,40)]]];
                Tile->Choose=FSimpleDelegate::CreateLambda([Weak,Item,Id]{
                    if(auto P=Weak.Pin()){
                        P->Selection=Item;
                        if(Object(Item,TEXT("container"))){P->Container=Id;P->ReadPage({},false);}
                    }
                });
            }
            const auto Next=String(Page,TEXT("next"));
            if(!Next.IsEmpty())Self->Rows->AddSlot().AutoHeight()[SAssignNew(Self->NextButton,SButton).ButtonStyle(&S.Button)
                .Text(FText::FromString(TEXT("More belongings"))).OnClicked_Lambda([Weak,Next]{if(auto P=Weak.Pin())P->ReadPage(Next,true);return FReply::Handled();})];
            if(Next.IsEmpty())
                for(int32 Empty=Self->Cells;Empty<36;++Empty)
                    Self->Grid->AddSlot()[SNew(SBox).WidthOverride(48).HeightOverride(48)[SNew(SImage).Image(&S.ItemSlot(false).Normal)]];
            if(Items.IsEmpty()&&!bAppend)Self->AddText(Self->Query.IsEmpty()?TEXT("No items here."):TEXT("Nothing matches this search."));
        });
    }
    void AddText(const TCHAR* Text){Rows->AddSlot().AutoHeight()[SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Text))];}
    FSlot Slots[10];
    TFunction<void(const FString&, const FString&)> OpenItem;
    TWeakObjectPtr<UOpenLegendSession> Session;
    FString Owner,Scope,LastEpoch,Container,Query,Sort,Filter,Disclosure;
    FObject Selection;
    TWeakPtr<FJsonValue> InventoryRows;
    TWeakPtr<FActiveTimerHandle> SearchTimer;
    TSharedPtr<SWrapBox> Grid;
    int32 Cells=0;
    double Inventory=-1,Bindings=-1,Control=-1;
    bool bShowItemArt=false,bHasUnprojectedBindings=false;
    uint64 BindingGeneration=0,PageGeneration=0;
    int32 Editing=INDEX_NONE;
    TWeakPtr<IMenu> Menu;
    TSharedPtr<SVerticalBox> Rows;
    TSharedPtr<SButton> NextButton;
};
}
TSharedRef<SWidget> MakeOpenLegendQuickSlots(UOpenLegendSession& Session,TFunction<void(const FString&, const FString&)> OpenItemActions)
{ return SNew(SQuickSlots).Session(&Session).OpenItem(MoveTemp(OpenItemActions)); }
bool ActivateOpenLegendQuickSlot(SWidget& Widget,int32 Index) { return static_cast<SQuickSlots&>(Widget).Activate(Index); }
void DismissOpenLegendQuickSlotPicker(SWidget& Widget) { static_cast<SQuickSlots&>(Widget).DismissForHudRemoval(); }
