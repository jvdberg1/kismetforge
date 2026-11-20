#!/usr/bin/env python3
# mk_hearth_bind.py -- v12 EXPLICIT-BIND hearthstone (BP_BBT_Hearthstone OnUseItem).
# v12 = v11 with ALL [BBT] debug PrintString nodes stripped (clean server log).
#   Removed: P_USED, P_BIND, P_RECALL, D1, D2 (+ their feeders CONV1/CONC1/GBDP/CONV2/CONC2).
#   Exec spine rewired around them. User-facing feedback is still the toasts (NBIND/NREC/etc).
# Use NEAR your own campfire  -> BIND: name that campfire "Home" (SetBuildableName).
# Use ANYWHERE else           -> RECALL: find your owned campfire named "Home", teleport to it.
# Restart-proof (buildable name persists), per-player (IsOwner), home follows the campfire,
# clears when the campfire is picked up. Zero/underground-location guard on recall (Bug 2).
#
# MEMBER VARS required on BP_BBT_Hearthstone (create BEFORE paste):
#   PlayerLoc     : Vector
#   BestDist      : Real (double)
#   BestCampfire  : PlaceableBase (Object Reference)   <- nearest owned campfire (bind target)
#   HomeCampfire  : PlaceableBase (Object Reference)   <- owned campfire named "Home" (recall)
#
# POST-PASTE manual steps (T3D cannot carry these):
#   1. Get All Actors Of Class -> set Actor Class = BP_PL_Crafting_CampFire.
#   2. Verify For Each Loop exec wires (Exec / Loop Body / Completed) + Array.
#   3. If any node shows an unresolved pin, screenshot -> we fix the MemberName.
import io

MATH="/Script/CoreUObject.Class'/Script/Engine.KismetMathLibrary'"
SYS ="/Script/CoreUObject.Class'/Script/Engine.KismetSystemLibrary'"
TXTL="/Script/CoreUObject.Class'/Script/Engine.KismetTextLibrary'"
STRL="/Script/CoreUObject.Class'/Script/Engine.KismetStringLibrary'"
ACTOR="/Script/CoreUObject.Class'/Script/Engine.Actor'"
PAWN="/Script/CoreUObject.Class'/Script/Engine.Pawn'"
GS  ="/Script/CoreUObject.Class'/Script/Engine.GameplayStatics'"
PB_OBJ="/Script/CoreUObject.Class'/Script/ConanSandbox.PlaceableBase'"
PC_OBJ="/Script/CoreUObject.Class'/Script/ConanSandbox.ConanPlayerController'"
CAMPFIRE="/Script/Engine.BlueprintGeneratedClass'/Game/Systems/Building/Placeables/BP_PL_Crafting_CampFire.BP_PL_Crafting_CampFire_C'"

def T(cat,sub="",subobj="None",container="None",ref=False):
    so="None" if subobj=="None" else '"%s"'%subobj
    return ('PinType.PinCategory="%s",PinType.PinSubCategory="%s",PinType.PinSubCategoryObject=%s,'
        'PinType.PinSubCategoryMemberReference=(),PinType.PinValueType=(),PinType.ContainerType=%s,'
        'PinType.bIsReference=%s,PinType.bIsConst=False,PinType.bIsWeakPointer=False,'
        'PinType.bIsUObjectWrapper=False,PinType.bSerializeAsSinglePrecisionFloat=False'
        %(cat,sub,so,container,"True" if ref else "False"))
EXEC=T("exec");BOOL=T("bool");STRING=T("string");TEXT=T("text");REAL=T("real","double");INT=T("int")
VECTOR=T("struct",subobj="/Script/CoreUObject.ScriptStruct'/Script/CoreUObject.Vector'")
ROTATOR=T("struct",subobj="/Script/CoreUObject.ScriptStruct'/Script/CoreUObject.Rotator'")
OBJ_ACTOR=T("object",subobj="/Script/CoreUObject.Class'/Script/Engine.Actor'")
ARR_ACTOR=T("object",subobj="/Script/CoreUObject.Class'/Script/Engine.Actor'",container="Array")
OBJ_UOBJ=T("object",subobj="/Script/CoreUObject.Class'/Script/CoreUObject.Object'")
OBJ_PAWN=T("object",subobj="/Script/CoreUObject.Class'/Script/Engine.Pawn'")
OBJ_CTRL=T("object",subobj="/Script/CoreUObject.Class'/Script/Engine.Controller'")
OBJ_PC=T("object",subobj=PC_OBJ)
OBJ_PB=T("object",subobj=PB_OBJ)
OBJ_CHAR=T("object",subobj="/Script/CoreUObject.Class'/Script/ConanSandbox.ConanCharacter'")
def CLASS_ACTOR():
    return ('PinType.PinCategory="class",PinType.PinSubCategory="",PinType.PinSubCategoryObject='
        '"/Script/CoreUObject.Class\'/Script/Engine.Actor\'",PinType.PinSubCategoryMemberReference=(),'
        'PinType.PinValueType=(),PinType.ContainerType=None,PinType.bIsReference=False,'
        'PinType.bIsConst=False,PinType.bIsWeakPointer=False,PinType.bIsUObjectWrapper=True,'
        'PinType.bSerializeAsSinglePrecisionFloat=False')
_pin=0
def pid():
    global _pin;_pin+=1;return "%032X"%_pin
_g=0
def guid():
    global _g;_g+=1;return "A0000000000000000000000000%06d"%_g
NODES={};LINKS=[]
class Node:
    def __init__(s,n,h):s.name=n;s.header=h;s.pins={};s.order=[]
    def add(s,n,d,t,default=None,defobj=None,friendly=None,hidden=False):
        p={"id":pid(),"dir":d,"typ":t,"default":default,"defobj":defobj,"friendly":friendly,"hidden":hidden,"links":[]}
        s.pins[n]=p;s.order.append(n);return p
def N(name,cls,props):
    n=Node(name,['Begin Object Class=%s Name="%s"'%(cls,name)]+props);NODES[name]=n;return n
def link(a,ap,b,bp):LINKS.append((a,ap,b,bp))
def cf(name,mp,mn,x,y,pure=False):
    props=[]
    if pure:props.append("   bDefaultsToPureFunc=True")
    props.append("   FunctionReference=(MemberParent=%s,MemberName=\"%s\")"%(mp,mn))
    props+=["   NodePosX=%d"%x,"   NodePosY=%d"%y,"   NodeGuid=%s"%guid()]
    return N(name,"/Script/BlueprintGraph.K2Node_CallFunction",props)
def setvar(name,var,typ,x,y):
    n=N(name,"/Script/BlueprintGraph.K2Node_VariableSet",
        ["   VariableReference=(MemberName=\"%s\",bSelfContext=True)"%var,"   NodePosX=%d"%x,"   NodePosY=%d"%y,"   NodeGuid=%s"%guid()])
    n.add("execute","EGPD_Input",EXEC);n.add("then","EGPD_Output",EXEC);n.add(var,"EGPD_Input",typ)
    return n
def getvar(name,var,typ,x,y):
    n=N(name,"/Script/BlueprintGraph.K2Node_VariableGet",
        ["   VariableReference=(MemberName=\"%s\",bSelfContext=True)"%var,"   NodePosX=%d"%x,"   NodePosY=%d"%y,"   NodeGuid=%s"%guid()])
    n.add(var,"EGPD_Output",typ);return n
def cast(name,target_obj,x,y,asname):
    n=N(name,"/Script/BlueprintGraph.K2Node_DynamicCast",
        ["   TargetType=%s"%target_obj,"   NodePosX=%d"%x,"   NodePosY=%d"%y,"   NodeGuid=%s"%guid()])
    n.add("execute","EGPD_Input",EXEC);n.add("then","EGPD_Output",EXEC);n.add("CastFailed","EGPD_Output",EXEC)
    n.add("Object","EGPD_Input",OBJ_ACTOR);n.add(asname,"EGPD_Output",OBJ_PB if "Placeable" in target_obj else OBJ_PC)
    n.add("bSuccess","EGPD_Output",BOOL,hidden=True);return n
def branch(name,x,y):
    n=N(name,"/Script/BlueprintGraph.K2Node_IfThenElse",["   NodePosX=%d"%x,"   NodePosY=%d"%y,"   NodeGuid=%s"%guid()])
    n.add("execute","EGPD_Input",EXEC);n.add("Condition","EGPD_Input",BOOL,default="false")
    n.add("then","EGPD_Output",EXEC);n.add("else","EGPD_Output",EXEC);return n
def mktext(name,s,x,y):
    n=cf(name,TXTL,"Conv_StringToText",x,y,pure=True)
    n.add("InString","EGPD_Input",STRING,default=s);n.add("ReturnValue","EGPD_Output",TEXT);return n
def toast(name,x,y,positive):
    n=cf(name,PC_OBJ,"ClientHUDShowNotification",x,y)
    n.add("execute","EGPD_Input",EXEC);n.add("then","EGPD_Output",EXEC);n.add("self","EGPD_Input",OBJ_PC,friendly="Target")
    n.add("Text","EGPD_Input",TEXT);n.add("Positive","EGPD_Input",BOOL,default=("true" if positive else "false"));return n

# ---- event + spine ----
evt=N("EVT","/Script/BlueprintGraph.K2Node_Event",[
  "   EventReference=(MemberParent=/Script/Engine.BlueprintGeneratedClass'/Game/Items/Hunger/BPGameItemFood.BPGameItemFood_C',MemberName=\"OnUseItem\",MemberGuid=6DE158D44A51ABE235B7B088359F122A)",
  "   bOverrideFunction=True","   NodePosX=-1400","   NodePosY=300","   NodeGuid=%s"%guid()])
evt.add("OutputDelegate","EGPD_Output",T("delegate"));evt.add("then","EGPD_Output",EXEC)
evt.add("invokingCharacter","EGPD_Output",OBJ_CHAR);evt.add("ownerPlayer","EGPD_Output",OBJ_CHAR)

gpl=cf("GPL",ACTOR,"K2_GetActorLocation",-1240,460,pure=True)
gpl.add("self","EGPD_Input",OBJ_ACTOR,friendly="Target");gpl.add("ReturnValue","EGPD_Output",VECTOR)
setploc=setvar("SETPLOC","PlayerLoc",VECTOR,-1080,300)
setd=setvar("SETD","BestDist",REAL,-940,300);setd.pins["BestDist"]["default"]="99999999.0"
setnc=setvar("SETNC","BestCampfire",OBJ_PB,-800,300)
sethc=setvar("SETHC","HomeCampfire",OBJ_PB,-660,300)
getall=cf("GETALL",GS,"GetAllActorsOfClass",-500,300)
getall.add("execute","EGPD_Input",EXEC);getall.add("then","EGPD_Output",EXEC)
getall.add("WorldContextObject","EGPD_Input",OBJ_UOBJ)
getall.add("ActorClass","EGPD_Input",CLASS_ACTOR(),defobj=CAMPFIRE)
getall.add("OutActors","EGPD_Output",ARR_ACTOR)
fe=N("FOREACH","/Script/BlueprintGraph.K2Node_MacroInstance",[
  '   MacroGraphReference=(MacroGraph="/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop",GraphBlueprint="/Engine/EditorBlueprintResources/StandardMacros.StandardMacros")',
  "   NodePosX=-300","   NodePosY=300","   NodeGuid=%s"%guid()])
fe.add("Exec","EGPD_Input",EXEC);fe.add("Array","EGPD_Input",ARR_ACTOR)
fe.add("LoopBody","EGPD_Output",EXEC);fe.add("Array Element","EGPD_Output",OBJ_ACTOR)
fe.add("Array Index","EGPD_Output",INT);fe.add("Completed","EGPD_Output",EXEC)

# ---- loop body ----
castpb=cast("CASTPB",PB_OBJ,-60,420,"AsPlaceable Base")
isown=cf("ISOWN",PB_OBJ,"IsOwner",180,420)
isown.add("execute","EGPD_Input",EXEC);isown.add("then","EGPD_Output",EXEC)
isown.add("self","EGPD_Input",OBJ_PB,friendly="Target");isown.add("Pawn","EGPD_Input",OBJ_PAWN)
isown.add("SendGUINotification","EGPD_Input",BOOL,default="false");isown.add("ReturnValue","EGPD_Output",BOOL)
brown=branch("BROWN",420,420)
cfloc=cf("CFLOC",ACTOR,"K2_GetActorLocation",420,700,pure=True)
cfloc.add("self","EGPD_Input",OBJ_ACTOR,friendly="Target");cfloc.add("ReturnValue","EGPD_Output",VECTOR)
gplg=getvar("GPLG","PlayerLoc",VECTOR,420,780)
dist=cf("DIST",MATH,"Vector_Distance",620,720,pure=True)
dist.add("V1","EGPD_Input",VECTOR);dist.add("V2","EGPD_Input",VECTOR);dist.add("ReturnValue","EGPD_Output",REAL)
gbd=getvar("GBD","BestDist",REAL,620,860)
lessd=cf("LESSD",MATH,"Less_DoubleDouble",820,760,pure=True)
lessd.add("A","EGPD_Input",REAL);lessd.add("B","EGPD_Input",REAL);lessd.add("ReturnValue","EGPD_Output",BOOL)
brnear=branch("BRNEAR",640,420)
setnc2=setvar("SETNC2","BestCampfire",OBJ_PB,860,400)
setd2=setvar("SETD2","BestDist",REAL,1060,400)
namecall=cf("NAMECALL",PB_OBJ,"GetBuildableName",1280,440)
namecall.add("execute","EGPD_Input",EXEC);namecall.add("then","EGPD_Output",EXEC)
namecall.add("self","EGPD_Input",OBJ_PB,friendly="Target");namecall.add("ReturnValue","EGPD_Output",TEXT)
tostr=cf("TOSTR",TXTL,"Conv_TextToString",1280,620,pure=True)
tostr.add("InText","EGPD_Input",TEXT);tostr.add("ReturnValue","EGPD_Output",STRING)
cont=cf("CONT",STRL,"Contains",1480,620,pure=True)
cont.add("SearchIn","EGPD_Input",STRING);cont.add("Substring","EGPD_Input",STRING,default="Home");cont.add("ReturnValue","EGPD_Output",BOOL)
namebr=branch("NAMEBR",1500,440)
sethc2=setvar("SETHC2","HomeCampfire",OBJ_PB,1720,420)

# ---- after loop: controller ----
getctrl=cf("GETCTRL",PAWN,"GetController",-300,40,pure=True)
getctrl.add("self","EGPD_Input",OBJ_PAWN,friendly="Target");getctrl.add("ReturnValue","EGPD_Output",OBJ_CTRL)
pcc=cast("PCC",PC_OBJ,-80,40,"AsConan Player Controller")
gbd2=getvar("GBD2","BestDist",REAL,160,160)
le=cf("LE",MATH,"LessEqual_DoubleDouble",340,160,pure=True)
le.add("A","EGPD_Input",REAL);le.add("B","EGPD_Input",REAL,default="1500.000000");le.add("ReturnValue","EGPD_Output",BOOL)
mainbr=branch("MAINBR",360,40)

# ---- BIND branch ----
ghc=getvar("GHC","HomeCampfire",OBJ_PB,560,60)
isvh=cf("ISVH",SYS,"IsValid",740,60,pure=True)
isvh.add("Object","EGPD_Input",OBJ_UOBJ);isvh.add("ReturnValue","EGPD_Output",BOOL)
resetbr=branch("RESETBR",760,-160)
resetn=cf("RESETN",PB_OBJ,"ResetBuildableName",980,-260)
resetn.add("execute","EGPD_Input",EXEC);resetn.add("then","EGPD_Output",EXEC);resetn.add("self","EGPD_Input",OBJ_PB,friendly="Target")
gbc=getvar("GBC","BestCampfire",OBJ_PB,980,40)
mkhome=mktext("MKHOME","Home",980,160)
setname=cf("SETNAME",PB_OBJ,"SetBuildableName",1200,-160)
setname.add("execute","EGPD_Input",EXEC);setname.add("then","EGPD_Output",EXEC);setname.add("self","EGPD_Input",OBJ_PB,friendly="Target")
setname.add("Name","EGPD_Input",TEXT)
mkbindtxt=mktext("MKBINDTXT","Home bound to this campfire",1200,40)
nbind=toast("NBIND",1420,-160,True)

# ---- RECALL branch ----
ghc3=getvar("GHC3","HomeCampfire",OBJ_PB,560,360)
isvh2=cf("ISVH2",SYS,"IsValid",740,360,pure=True)
isvh2.add("Object","EGPD_Input",OBJ_UOBJ);isvh2.add("ReturnValue","EGPD_Output",BOOL)
homebr=branch("HOMEBR",560,240)
ghc4=getvar("GHC4","HomeCampfire",OBJ_PB,760,420)
hloc=cf("HLOC",ACTOR,"K2_GetActorLocation",940,420,pure=True)
hloc.add("self","EGPD_Input",OBJ_ACTOR,friendly="Target");hloc.add("ReturnValue","EGPD_Output",VECTOR)
hsize=cf("HSIZE",MATH,"VSize",1120,520,pure=True)
hsize.add("A","EGPD_Input",VECTOR);hsize.add("ReturnValue","EGPD_Output",REAL)
gt=cf("GT",MATH,"Greater_DoubleDouble",1300,520,pure=True)
gt.add("A","EGPD_Input",REAL);gt.add("B","EGPD_Input",REAL,default="1000.000000");gt.add("ReturnValue","EGPD_Output",BOOL)
guardbr=branch("GUARDBR",980,240)
offset=cf("OFFSET",MATH,"Add_VectorVector",1300,360,pure=True)
offset.add("A","EGPD_Input",VECTOR);offset.add("B","EGPD_Input",VECTOR,default="300.000000,0.000000,100.000000");offset.add("ReturnValue","EGPD_Output",VECTOR)
getrot=cf("GETROT",ACTOR,"K2_GetActorRotation",1300,180,pure=True)
getrot.add("self","EGPD_Input",OBJ_ACTOR,friendly="Target");getrot.add("ReturnValue","EGPD_Output",ROTATOR)
mkrec=mktext("MKREC","Recalling home",1200,120)
nrec=toast("NREC",1200,240,True)
tele=cf("TELE",PC_OBJ,"TeleportPlayerServer",1500,240)
tele.add("execute","EGPD_Input",EXEC);tele.add("then","EGPD_Output",EXEC);tele.add("self","EGPD_Input",OBJ_PC,friendly="Target")
tele.add("TargetLocation","EGPD_Input",VECTOR);tele.add("TargetRotation","EGPD_Input",ROTATOR)
tele.add("bRunCheatCheck","EGPD_Input",BOOL,default="false");tele.add("bForceTeleportClients","EGPD_Input",BOOL,default="false");tele.add("bUsePawnRotationInstead","EGPD_Input",BOOL,default="false")
mkbad=mktext("MKBAD","Home location invalid",1100,640)
nbad=toast("NBAD",1300,640,False)
mknohome=mktext("MKNOHOME","No home set - use the hearthstone next to your campfire",760,560)
nnohome=toast("NNOHOME",980,560,False)

# ---- links ----
link("EVT","then","SETPLOC","execute")
link("EVT","ownerPlayer","GPL","self");link("GPL","ReturnValue","SETPLOC","PlayerLoc")
link("SETPLOC","then","SETD","execute")
link("SETD","then","SETNC","execute");link("SETNC","then","SETHC","execute");link("SETHC","then","GETALL","execute")
link("EVT","ownerPlayer","GETALL","WorldContextObject")
link("GETALL","then","FOREACH","Exec");link("GETALL","OutActors","FOREACH","Array")
# loop
link("FOREACH","LoopBody","CASTPB","execute");link("FOREACH","Array Element","CASTPB","Object")
link("CASTPB","then","ISOWN","execute");link("CASTPB","AsPlaceable Base","ISOWN","self")
link("EVT","ownerPlayer","ISOWN","Pawn")
link("ISOWN","then","BROWN","execute");link("ISOWN","ReturnValue","BROWN","Condition")
link("BROWN","then","BRNEAR","execute")
link("FOREACH","Array Element","CFLOC","self")
link("GPLG","PlayerLoc","DIST","V1");link("CFLOC","ReturnValue","DIST","V2")
link("DIST","ReturnValue","LESSD","A");link("GBD","BestDist","LESSD","B")
link("LESSD","ReturnValue","BRNEAR","Condition")
link("BRNEAR","then","SETNC2","execute");link("CASTPB","AsPlaceable Base","SETNC2","BestCampfire")
link("SETNC2","then","SETD2","execute");link("DIST","ReturnValue","SETD2","BestDist")
link("SETD2","then","NAMECALL","execute");link("BRNEAR","else","NAMECALL","execute")
link("CASTPB","AsPlaceable Base","NAMECALL","self")
link("NAMECALL","then","NAMEBR","execute")
link("NAMECALL","ReturnValue","TOSTR","InText");link("TOSTR","ReturnValue","CONT","SearchIn")
link("CONT","ReturnValue","NAMEBR","Condition")
link("NAMEBR","then","SETHC2","execute");link("CASTPB","AsPlaceable Base","SETHC2","HomeCampfire")
# after loop
link("FOREACH","Completed","PCC","execute")
link("EVT","ownerPlayer","GETCTRL","self");link("GETCTRL","ReturnValue","PCC","Object")
link("PCC","then","MAINBR","execute")
link("GBD2","BestDist","LE","A");link("LE","ReturnValue","MAINBR","Condition")
# bind
link("MAINBR","then","RESETBR","execute")
link("GHC","HomeCampfire","ISVH","Object");link("ISVH","ReturnValue","RESETBR","Condition")
link("RESETBR","then","RESETN","execute");link("GHC","HomeCampfire","RESETN","self")
link("RESETN","then","SETNAME","execute");link("RESETBR","else","SETNAME","execute")
link("GBC","BestCampfire","SETNAME","self");link("MKHOME","ReturnValue","SETNAME","Name")
link("SETNAME","then","NBIND","execute")
link("PCC","AsConan Player Controller","NBIND","self");link("MKBINDTXT","ReturnValue","NBIND","Text")
# recall
link("MAINBR","else","HOMEBR","execute")
link("GHC3","HomeCampfire","ISVH2","Object");link("ISVH2","ReturnValue","HOMEBR","Condition")
link("HOMEBR","then","GUARDBR","execute")
link("GHC4","HomeCampfire","HLOC","self")
link("HLOC","ReturnValue","HSIZE","A");link("HSIZE","ReturnValue","GT","A");link("GT","ReturnValue","GUARDBR","Condition")
link("GUARDBR","then","NREC","execute")
link("HLOC","ReturnValue","OFFSET","A");link("OFFSET","ReturnValue","TELE","TargetLocation")
link("EVT","ownerPlayer","GETROT","self");link("GETROT","ReturnValue","TELE","TargetRotation")
link("PCC","AsConan Player Controller","NREC","self");link("MKREC","ReturnValue","NREC","Text")
link("NREC","then","TELE","execute");link("PCC","AsConan Player Controller","TELE","self")
link("GUARDBR","else","NBAD","execute")
link("PCC","AsConan Player Controller","NBAD","self");link("MKBAD","ReturnValue","NBAD","Text")
link("HOMEBR","else","NNOHOME","execute")
link("PCC","AsConan Player Controller","NNOHOME","self");link("MKNOHOME","ReturnValue","NNOHOME","Text")

# ---- wire + verify reciprocity ----
for a,ap,b,bp in LINKS:
    assert a in NODES and b in NODES,"node %s/%s"%(a,b)
    assert ap in NODES[a].pins,"pin %s.%s"%(a,ap)
    assert bp in NODES[b].pins,"pin %s.%s"%(b,bp)
    NODES[a].pins[ap]["links"].append((b,NODES[b].pins[bp]["id"]))
    NODES[b].pins[bp]["links"].append((a,NODES[a].pins[ap]["id"]))
byid={}
for n in NODES.values():
    for pn,p in n.pins.items():byid[p["id"]]=(n,pn,p)
for n in NODES.values():
    for pn,p in n.pins.items():
        for (tn,tid) in p["links"]:
            assert p["id"] in [l for (_,l) in byid[tid][2]["links"]],"NONRECIP %s.%s"%(n.name,pn)

def emit(nm,name,p):
    parts=['PinId=%s'%p["id"],'PinName="%s"'%name]
    if p.get("friendly"):parts.append('PinFriendlyName=NSLOCTEXT("K2Node", "Target", "%s")'%p["friendly"])
    if p["dir"]=="EGPD_Output":parts.append('Direction="EGPD_Output"')
    parts.append(p["typ"])
    if p.get("defobj"):parts.append('DefaultObject=%s'%p["defobj"])
    elif p.get("default") is not None:parts.append('DefaultValue="%s"'%p["default"])
    if p["links"]:parts.append('LinkedTo=(%s)'%"".join("%s %s,"%(t,i) for(t,i) in p["links"]))
    parts.append('PersistentGuid=00000000000000000000000000000000')
    parts.append('bHidden=%s'%("True" if p["hidden"] else "False"))
    parts.append('bNotConnectable=False,bDefaultValueIsReadOnly=False,bDefaultValueIsIgnored=False,bAdvancedView=False,bOrphanedPin=False,')
    return "   CustomProperties Pin (%s)"%",".join(parts)

ORDER=["EVT","GPL","SETPLOC","SETD","SETNC","SETHC","GETALL","FOREACH",
       "CASTPB","ISOWN","BROWN","CFLOC","GPLG","DIST","GBD","LESSD","BRNEAR","SETNC2","SETD2",
       "NAMECALL","TOSTR","CONT","NAMEBR","SETHC2",
       "GETCTRL","PCC","GBD2","LE","MAINBR",
       "GHC","ISVH","RESETBR","RESETN","GBC","MKHOME","SETNAME","MKBINDTXT","NBIND",
       "GHC3","ISVH2","HOMEBR","GHC4","HLOC","HSIZE","GT","GUARDBR","OFFSET","GETROT",
       "MKREC","NREC","TELE","MKBAD","NBAD","MKNOHOME","NNOHOME"]
assert set(ORDER)==set(NODES.keys()),"ORDER mismatch: %s"%(set(NODES.keys())^set(ORDER))
out=io.StringIO()
for nm in ORDER:
    n=NODES[nm]
    for l in n.header:out.write(l+"\n")
    for pn in n.order:out.write(emit(nm,pn,n.pins[pn])+"\n")
    out.write("End Object\n")
txt=out.getvalue();txt.encode("ascii")
open(r"D:\MyDev\projects\conan-mod\hearth_bind_v12.txt","wb").write(txt.encode("ascii"))
import os
print("WROTE hearth_bind_v12.txt bytes=%d nodes=%d links=%d"%(os.path.getsize(r"D:\MyDev\projects\conan-mod\hearth_bind_v12.txt"),len(ORDER),len(LINKS)))
print("reciprocity OK")
