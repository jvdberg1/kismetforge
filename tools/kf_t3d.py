#!/usr/bin/env python3
# kf_t3d.py -- KismetForge: a tiny library for emitting Unreal Blueprint EventGraph nodes as
# T3D text that you PASTE into the Dev Kit editor (Ctrl+V).
#
# WHY: the installed Conan Exiles Enhanced Dev Kit exposes NO Blueprint node-spawn / pin-wire
# Python API (BlueprintEditorLibrary can only add member variables / function graphs / compile).
# So Blueprint LOGIC cannot be authored fully headless. The workaround proven in this repo:
# generate the graph as T3D (Unreal's clipboard text format) with this library, copy it to the
# clipboard, and paste it into the graph ONCE by hand. See docs/T3D-PASTE-GUIDE.md.
#
# This module is plain Python (no 'unreal' import) -- run it with ANY python to produce a .txt.
# A generator script does:
#     from kf_t3d import *
#     evt = event("EVT", "/Game/Items/Hunger/BPGameItemFood.BPGameItemFood_C", "OnUseItem",
#                 outputs=[("invokingCharacter", OBJ("...ConanCharacter")),
#                          ("ownerPlayer",       OBJ("...ConanCharacter"))])
#     b = branch("BR", 200, 0)
#     link("EVT","then","BR","execute")
#     write_graph(["EVT","BR"], r"D:\path\out.txt")
#
# Pin reciprocity is asserted before writing -- a mismatched link fails loudly here, not as a
# silent broken paste in the editor.

import io

# ---- common class / struct paths (extend as needed) ----
MATH = "/Script/CoreUObject.Class'/Script/Engine.KismetMathLibrary'"
SYS  = "/Script/CoreUObject.Class'/Script/Engine.KismetSystemLibrary'"
TXTL = "/Script/CoreUObject.Class'/Script/Engine.KismetTextLibrary'"
STRL = "/Script/CoreUObject.Class'/Script/Engine.KismetStringLibrary'"
ACTOR= "/Script/CoreUObject.Class'/Script/Engine.Actor'"
PAWN = "/Script/CoreUObject.Class'/Script/Engine.Pawn'"
CHARC= "/Script/CoreUObject.Class'/Script/Engine.Character'"
GS   = "/Script/CoreUObject.Class'/Script/Engine.GameplayStatics'"
LATENTSS = "/Script/CoreUObject.ScriptStruct'/Script/Engine.LatentActionInfo'"

# ---- pin type builder ----
def T(cat, sub="", subobj="None", container="None", ref=False):
    so = "None" if subobj == "None" else '"%s"' % subobj
    return ('PinType.PinCategory="%s",PinType.PinSubCategory="%s",PinType.PinSubCategoryObject=%s,'
        'PinType.PinSubCategoryMemberReference=(),PinType.PinValueType=(),PinType.ContainerType=%s,'
        'PinType.bIsReference=%s,PinType.bIsConst=False,PinType.bIsWeakPointer=False,'
        'PinType.bIsUObjectWrapper=False,PinType.bSerializeAsSinglePrecisionFloat=False'
        % (cat, sub, so, container, "True" if ref else "False"))

EXEC=T("exec"); BOOL=T("bool"); STRING=T("string"); TEXT=T("text")
REAL=T("real","double"); REAL_FLOAT=T("real","float"); INT=T("int"); NAME=T("name")
LATENT=T("struct", subobj=LATENTSS)
VECTOR =T("struct", subobj="/Script/CoreUObject.ScriptStruct'/Script/CoreUObject.Vector'")
ROTATOR=T("struct", subobj="/Script/CoreUObject.ScriptStruct'/Script/CoreUObject.Rotator'")
def OBJ(class_path):   return T("object", subobj=class_path)
def OBJ_ARR(class_path): return T("object", subobj=class_path, container="Array")
OBJ_ACTOR=OBJ("/Script/CoreUObject.Class'/Script/Engine.Actor'")
ARR_ACTOR=OBJ_ARR("/Script/CoreUObject.Class'/Script/Engine.Actor'")
OBJ_UOBJ =OBJ("/Script/CoreUObject.Class'/Script/CoreUObject.Object'")
def CLASS_ACTOR():
    return ('PinType.PinCategory="class",PinType.PinSubCategory="",PinType.PinSubCategoryObject='
        '"/Script/CoreUObject.Class\'/Script/Engine.Actor\'",PinType.PinSubCategoryMemberReference=(),'
        'PinType.PinValueType=(),PinType.ContainerType=None,PinType.bIsReference=False,'
        'PinType.bIsConst=False,PinType.bIsWeakPointer=False,PinType.bIsUObjectWrapper=True,'
        'PinType.bSerializeAsSinglePrecisionFloat=False')

# ---- id / guid generators (deterministic so re-runs diff cleanly) ----
_pin = 0
def _pid():
    global _pin; _pin += 1; return "%032X" % _pin
_g = 0
def _guid():
    global _g; _g += 1; return "A0000000000000000000000000%06d" % _g

NODES = {}; LINKS = []

class Node:
    def __init__(s, n, h): s.name=n; s.header=h; s.pins={}; s.order=[]
    def add(s, n, d, t, default=None, defobj=None, friendly=None, hidden=False):
        p = {"id":_pid(),"dir":d,"typ":t,"default":default,"defobj":defobj,
             "friendly":friendly,"hidden":hidden,"links":[]}
        s.pins[n]=p; s.order.append(n); return p

def N(name, cls, props):
    n = Node(name, ['Begin Object Class=%s Name="%s"' % (cls, name)] + props)
    NODES[name] = n; return n

def link(a, ap, b, bp): LINKS.append((a, ap, b, bp))

# ---- node constructors ----
def cf(name, mp, mn, x, y, pure=False):
    props = []
    if pure: props.append("   bDefaultsToPureFunc=True")
    props.append('   FunctionReference=(MemberParent=%s,MemberName="%s")' % (mp, mn))
    props += ["   NodePosX=%d" % x, "   NodePosY=%d" % y, "   NodeGuid=%s" % _guid()]
    return N(name, "/Script/BlueprintGraph.K2Node_CallFunction", props)

def event(name, member_parent_bgc, member_name, x=-1400, y=200, member_guid="", outputs=None):
    props = ['   EventReference=(MemberParent=/Script/Engine.BlueprintGeneratedClass\'%s\',MemberName="%s"%s)'
             % (member_parent_bgc, member_name, (",MemberGuid=%s" % member_guid) if member_guid else "")]
    props += ["   bOverrideFunction=True", "   NodePosX=%d" % x, "   NodePosY=%d" % y, "   NodeGuid=%s" % _guid()]
    n = N(name, "/Script/BlueprintGraph.K2Node_Event", props)
    n.add("OutputDelegate", "EGPD_Output", T("delegate")); n.add("then", "EGPD_Output", EXEC)
    for pn, typ in (outputs or []): n.add(pn, "EGPD_Output", typ)
    return n

def setvar(name, var, typ, x, y, default=None):
    n = N(name, "/Script/BlueprintGraph.K2Node_VariableSet",
        ['   VariableReference=(MemberName="%s",bSelfContext=True)' % var,
         "   NodePosX=%d" % x, "   NodePosY=%d" % y, "   NodeGuid=%s" % _guid()])
    n.add("execute","EGPD_Input",EXEC); n.add("then","EGPD_Output",EXEC)
    p = n.add(var,"EGPD_Input",typ)
    if default is not None: p["default"]=default
    return n

def getvar(name, var, typ, x, y):
    n = N(name, "/Script/BlueprintGraph.K2Node_VariableGet",
        ['   VariableReference=(MemberName="%s",bSelfContext=True)' % var,
         "   NodePosX=%d" % x, "   NodePosY=%d" % y, "   NodeGuid=%s" % _guid()])
    n.add(var,"EGPD_Output",typ); return n

def getvar_target(name, var, typ, member_parent, target_typ, x, y):
    # read a property off ANOTHER object (e.g. ACharacter.bIsCrouched) -- has a 'self' target pin.
    n = N(name, "/Script/BlueprintGraph.K2Node_VariableGet",
        ['   VariableReference=(MemberName="%s",MemberParent=%s,bSelfContext=False)' % (var, member_parent),
         "   NodePosX=%d" % x, "   NodePosY=%d" % y, "   NodeGuid=%s" % _guid()])
    n.add("self","EGPD_Input",target_typ,friendly="Target"); n.add(var,"EGPD_Output",typ); return n

def cast(name, target_obj, x, y, asname, as_typ):
    n = N(name, "/Script/BlueprintGraph.K2Node_DynamicCast",
        ["   TargetType=%s" % target_obj, "   NodePosX=%d" % x, "   NodePosY=%d" % y, "   NodeGuid=%s" % _guid()])
    n.add("execute","EGPD_Input",EXEC); n.add("then","EGPD_Output",EXEC); n.add("CastFailed","EGPD_Output",EXEC)
    n.add("Object","EGPD_Input",OBJ_ACTOR); n.add(asname,"EGPD_Output",as_typ)
    n.add("bSuccess","EGPD_Output",BOOL,hidden=True); return n

def branch(name, x, y):
    n = N(name, "/Script/BlueprintGraph.K2Node_IfThenElse",
        ["   NodePosX=%d" % x, "   NodePosY=%d" % y, "   NodeGuid=%s" % _guid()])
    n.add("execute","EGPD_Input",EXEC); n.add("Condition","EGPD_Input",BOOL,default="false")
    n.add("then","EGPD_Output",EXEC); n.add("else","EGPD_Output",EXEC); return n

def mktext(name, s, x, y):
    n = cf(name, TXTL, "Conv_StringToText", x, y, pure=True)
    n.add("InString","EGPD_Input",STRING,default=s); n.add("ReturnValue","EGPD_Output",TEXT); return n

def delay(name, x, y, seconds="5.000000"):
    n = cf(name, SYS, "Delay", x, y)
    n.add("execute","EGPD_Input",EXEC); n.add("then","EGPD_Output",EXEC)
    n.add("WorldContextObject","EGPD_Input",OBJ_UOBJ)
    n.add("Duration","EGPD_Input",REAL_FLOAT,default=seconds)
    n.add("LatentInfo","EGPD_Input",LATENT,
          default='(Linkage=-1,UUID=-1,ExecutionFunction="",CallbackTarget=None)')
    return n

# ---- wire + verify + emit ----
def _emit(name, p):
    parts = ['PinId=%s' % p["id"], 'PinName="%s"' % name]
    if p.get("friendly"): parts.append('PinFriendlyName=NSLOCTEXT("K2Node", "Target", "%s")' % p["friendly"])
    if p["dir"] == "EGPD_Output": parts.append('Direction="EGPD_Output"')
    parts.append(p["typ"])
    if p.get("defobj"): parts.append('DefaultObject=%s' % p["defobj"])
    elif p.get("default") is not None: parts.append('DefaultValue="%s"' % p["default"])
    if p["links"]: parts.append('LinkedTo=(%s)' % "".join("%s %s," % (t, i) for (t, i) in p["links"]))
    parts.append('PersistentGuid=00000000000000000000000000000000')
    parts.append('bHidden=%s' % ("True" if p["hidden"] else "False"))
    parts.append('bNotConnectable=False,bDefaultValueIsReadOnly=False,bDefaultValueIsIgnored=False,'
                 'bAdvancedView=False,bOrphanedPin=False,')
    return "   CustomProperties Pin (%s)" % ",".join(parts)

def write_graph(order, out_path):
    """Wire all link()s, assert pin reciprocity, emit T3D, write ASCII to out_path."""
    for a, ap, b, bp in LINKS:
        assert a in NODES and b in NODES, "unknown node in link %s/%s" % (a, b)
        assert ap in NODES[a].pins, "no pin %s.%s" % (a, ap)
        assert bp in NODES[b].pins, "no pin %s.%s" % (b, bp)
        NODES[a].pins[ap]["links"].append((b, NODES[b].pins[bp]["id"]))
        NODES[b].pins[bp]["links"].append((a, NODES[a].pins[ap]["id"]))
    byid = {}
    for n in NODES.values():
        for pn, p in n.pins.items(): byid[p["id"]] = (n, pn, p)
    for n in NODES.values():
        for pn, p in n.pins.items():
            for (tn, tid) in p["links"]:
                assert p["id"] in [l for (_, l) in byid[tid][2]["links"]], "NON-RECIPROCAL %s.%s" % (n.name, pn)
    assert set(order) == set(NODES.keys()), "ORDER mismatch: %s" % (set(NODES.keys()) ^ set(order))
    out = io.StringIO()
    for nm in order:
        n = NODES[nm]
        for l in n.header: out.write(l + "\n")
        for pn in n.order: out.write(_emit(pn, n.pins[pn]) + "\n")
        out.write("End Object\n")
    txt = out.getvalue()
    txt.encode("ascii")  # fail loudly on any non-ASCII (PS 5.1 / paste safety)
    with open(out_path, "wb") as f: f.write(txt.encode("ascii"))
    import os
    print("WROTE %s bytes=%d nodes=%d links=%d (reciprocity OK)"
          % (out_path, os.path.getsize(out_path), len(order), len(LINKS)))
