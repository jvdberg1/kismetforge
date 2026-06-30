#!/usr/bin/env python3
# crouch_probe.py -- find the BP-readable crouch accessor to gate set-vs-recall in the
# hearthstone graph. Inspect ConanCharacter / Character / CharacterMovementComponent for
# any property or function mentioning crouch/stance.
import unreal, traceback

def L(m): unreal.log("[CROUCH] " + str(m))
def E(m): unreal.log_error("[CROUCH] " + str(m))

CLASSES = [
    "/Script/ConanSandbox.ConanCharacter",
    "/Script/Engine.Character",
    "/Script/Engine.CharacterMovementComponent",
]

def inspect(path):
    cls = unreal.load_object(None, path)
    if not cls:
        L("(class not found) %s" % path); return
    L("==== %s ====" % path)
    # properties
    props = []
    try:
        for p in unreal.get_type_from_class(cls).__dict__ if False else []:
            pass
    except Exception:
        pass
    # use reflection via get_editor_property is per-instance; instead scan function + property names
    try:
        fns = [str(f) for f in unreal.CppLib.get_function_names(cls)] if hasattr(unreal, "CppLib") else []
    except Exception:
        fns = []
    # Fallback: dir() on the python-exposed class wrapper if available
    wrapper = getattr(unreal, path.split(".")[-1], None)
    names = []
    if wrapper is not None:
        names = [n for n in dir(wrapper)]
    hits = [n for n in names if "crouch" in n.lower() or "stance" in n.lower() or "prone" in n.lower()]
    L("  python-wrapper crouch/stance members (%d): %s" % (len(hits), hits))

def main():
    for c in CLASSES:
        try: inspect(c)
        except Exception as ex: E("inspect %s failed: %s" % (c, ex))
    # Direct: does the python wrapper for Character expose is_crouched / b_is_crouched?
    ch = getattr(unreal, "Character", None)
    if ch is not None:
        allm = [n for n in dir(ch)]
        L("Character wrapper has 'b_is_crouched'? %s ; 'is_crouched'? %s"
          % ("b_is_crouched" in allm, "is_crouched" in allm))
        L("Character crouch-ish: %s" % [n for n in allm if "crouch" in n.lower()])
    cc = getattr(unreal, "ConanCharacter", None)
    if cc is not None:
        allm = [n for n in dir(cc)]
        L("ConanCharacter crouch-ish: %s" % [n for n in allm if "crouch" in n.lower() or "stance" in n.lower()])
    L("---- CROUCH done ----")

if __name__ == "__main__":
    try: main()
    except Exception: E("UNCAUGHT:\n" + traceback.format_exc())
