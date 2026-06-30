#!/usr/bin/env python3
# cooldown_probe.py -- determine how Conan encodes a USE/REUSE cooldown on items, so the
# hearthstone (50001) cooldown is robust (per-player, game-enforced) not per-item-instance.
# Inspect ItemTable: find rows where CoolDownTime>0 or ReuseTime>0, print name + both fields
# + GameplayTags/ItemFlags, focusing on consumables/usables (potions, recall-like items).
import unreal, csv, io, traceback

def L(m): unreal.log("[CD] " + str(m))
def E(m): unreal.log_error("[CD] " + str(m))

def main():
    t = unreal.load_asset("/Game/Items/ItemTable")
    if not t:
        E("ItemTable not found"); return
    lines = unreal.DataTableFunctionLibrary.export_data_table_to_csv_string(t).splitlines()
    hdr = next(csv.reader(io.StringIO(lines[0])))
    def ci(n):
        try: return hdr.index(n)
        except ValueError: return -1
    c_name = ci("Name"); c_cd = ci("CoolDownTime"); c_re = ci("ReuseTime")
    c_use = ci("ActionBlueprint_Use"); c_tags = ci("GameplayTags"); c_flags = ci("ItemFlags")
    L("col idx Name=%d CoolDownTime=%d ReuseTime=%d Use=%d Tags=%d Flags=%d"
      % (c_name, c_cd, c_re, c_use, c_tags, c_flags))
    def num(s):
        try: return float(s)
        except Exception: return 0.0
    cd_hits = []; re_hits = []
    for ln in lines[1:]:
        try: f = next(csv.reader(io.StringIO(ln)))
        except Exception: continue
        if c_cd >= 0 and c_cd < len(f) and num(f[c_cd]) > 0:
            cd_hits.append(f)
        if c_re >= 0 and c_re < len(f) and num(f[c_re]) > 0:
            re_hits.append(f)
    L("rows with CoolDownTime>0: %d ; ReuseTime>0: %d" % (len(cd_hits), len(re_hits)))
    def show(tag, rows):
        L("---- %s (first 12) ----" % tag)
        for f in rows[:12]:
            nm = f[c_name][:50] if c_name >= 0 and c_name < len(f) else "?"
            cd = f[c_cd] if c_cd >= 0 and c_cd < len(f) else "?"
            re = f[c_re] if c_re >= 0 and c_re < len(f) else "?"
            use = f[c_use][:60] if c_use >= 0 and c_use < len(f) else "?"
            L("  id=%s CD=%s Reuse=%s name=%s use=%s" % (f[0], cd, re, nm, use))
    show("CoolDownTime>0", cd_hits)
    show("ReuseTime>0", re_hits)
    # also: find recall/teleport-ish items for reference
    L("---- items whose name mentions recall/teleport/transportory ----")
    shown = 0
    for ln in lines[1:]:
        try: f = next(csv.reader(io.StringIO(ln)))
        except Exception: continue
        nm = f[c_name] if c_name >= 0 and c_name < len(f) else ""
        low = nm.lower()
        if any(k in low for k in ("recall", "teleport", "transportory", "waystone", "map room")):
            cd = f[c_cd] if c_cd < len(f) else "?"; re = f[c_re] if c_re < len(f) else "?"
            L("  id=%s CD=%s Reuse=%s name=%s" % (f[0], cd, re, nm[:60]))
            shown += 1
            if shown >= 10: break
    L("---- CD done ----")

if __name__ == "__main__":
    try: main()
    except Exception: E("UNCAUGHT:\n" + traceback.format_exc())
