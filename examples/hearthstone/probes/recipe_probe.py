#!/usr/bin/env python3
# recipe_probe3.py -- find (1) Stone item id, (2) how inventory-craft recipes encode
# CraftingStations (histogram + sample rows) so we can build a free inventory recipe
# producing item 50001 (Hearthstone). Run headless via UnrealEditor-Cmd.
import unreal, csv, io, traceback
from collections import Counter

def L(m): unreal.log("[RP3] " + str(m))
def E(m): unreal.log_error("[RP3] " + str(m))

def rows_csv(path):
    t = unreal.load_asset(path)
    if not t:
        E("asset not found: " + path); return []
    s = unreal.DataTableFunctionLibrary.export_data_table_to_csv_string(t)
    return s.splitlines()

def main():
    # ---- ItemTable: find Stone ----
    il = rows_csv("/Game/Items/ItemTable")
    if il:
        ih = next(csv.reader(io.StringIO(il[0])))
        L("ItemTable header[0:4]=%s" % ih[:4])
        found = []
        for ln in il[1:]:
            try: f = next(csv.reader(io.StringIO(ln)))
            except Exception: continue
            nm = f[1] if len(f) > 1 else ""
            if '"Stone"' in nm:
                found.append((f[0], nm[:90]))
        L("items whose display name == Stone (%d):" % len(found))
        for fid, nm in found[:20]:
            L("  STONE id=%s name=%s" % (fid, nm))
        # also a few stone-ish for context
        ctx = []
        for ln in il[1:]:
            try: f = next(csv.reader(io.StringIO(ln)))
            except Exception: continue
            nm = f[1] if len(f) > 1 else ""
            if "Stone" in nm and '"Stone"' not in nm:
                ctx.append((f[0], nm[:60]))
        for fid, nm in ctx[:8]:
            L("  stone-ish id=%s name=%s" % (fid, nm))

    # ---- RecipesTable: CraftingStations histogram + inventory candidates ----
    rl = rows_csv("/Game/Items/Recipes/RecipesTable")
    if not rl:
        L("---- RP3 done (no recipe table) ----"); return
    rh = next(csv.reader(io.StringIO(rl[0])))
    def ci(n):
        try: return rh.index(n)
        except ValueError: return -1
    cs = ci("CraftingStations"); r1 = ci("Result1ID"); en = ci("IsRecipeEnabled")
    i1 = ci("Ingredient1ID"); q1 = ci("Ingredient1Quantity")
    rt = ci("RecipeType"); fr = ci("ThrallRecipeFeatRequirement")
    L("idx cs=%d Result1=%d Ing1=%d Qty1=%d enabled=%d feat=%d type=%d" % (cs, r1, i1, q1, en, fr, rt))
    hist = Counter(); samples = {}
    for ln in rl[1:]:
        try: f = next(csv.reader(io.StringIO(ln)))
        except Exception: continue
        if cs >= len(f): continue
        v = f[cs].strip()
        hist[v] += 1
        if v not in samples: samples[v] = ln[:300]
    L("CraftingStations distinct values (top 15 by count):")
    for v, c in hist.most_common(15):
        L("  cs=%r count=%d sample=%s" % (v, c, samples[v]))
    L("---- candidate inventory recipes (cs in 0/empty), first 8 ----")
    shown = 0
    for ln in rl[1:]:
        try: f = next(csv.reader(io.StringIO(ln)))
        except Exception: continue
        if cs >= len(f): continue
        if f[cs].strip() in ("0", "", "None", "()"):
            L("  RID=%s type=%s ing1=%s/%s result=%s en=%s feat=%s" % (
                f[0],
                f[rt] if 0 <= rt < len(f) else "?",
                f[i1] if 0 <= i1 < len(f) else "?",
                f[q1] if 0 <= q1 < len(f) else "?",
                f[r1] if 0 <= r1 < len(f) else "?",
                f[en] if 0 <= en < len(f) else "?",
                f[fr] if 0 <= fr < len(f) else "?"))
            L("    RAW: %s" % ln[:380])
            shown += 1
            if shown >= 8: break
    L("inventory-candidate rows shown: %d" % shown)
    # is anything already producing 50001?
    for ln in rl[1:]:
        try: f = next(csv.reader(io.StringIO(ln)))
        except Exception: continue
        if 0 <= r1 < len(f) and f[r1].strip() == "50001":
            L("  EXISTING recipe for 50001: %s" % ln[:300])
    L("---- RP3 done ----")

if __name__ == "__main__":
    try: main()
    except Exception: E("UNCAUGHT:\n" + traceback.format_exc())
