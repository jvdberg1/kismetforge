#!/usr/bin/env python3
# feat_add.py -- make recipe key 500001 (Hearthstone) known from level 1 by appending it
# to the RewardRecipe list of the GiveOnSpawn=True starter feat (row "1") in BOTH feat
# tables, via full-table overlays:
#   /Game/Items/Feats/FeatTable            (RewardRecipe = (id,id,...) -- unquoted ints)
#   /Game/Systems/Progression/FeatTreeTable(RewardRecipe = ("id","id",...) -- quoted)
import unreal, csv, io, traceback

def L(m): unreal.log("[FADD] " + str(m))
def E(m): unreal.log_error("[FADD] " + str(m))

MOD = "BraaibroodjieTweaks"
NEW = "500001"
TABLES = [
    # (core_path, overlay_path, row_key, quoted)
    ("/Game/Items/Feats/FeatTable",
     "/Game/Mods/%s/Content/Items/Feats/FeatTable" % MOD, "1", False),
    ("/Game/Systems/Progression/FeatTreeTable",
     "/Game/Mods/%s/Content/Systems/Progression/FeatTreeTable" % MOD, "1", True),
]

def edit_table(core_path, ovr_path, row_key, quoted):
    eal  = unreal.EditorAssetLibrary
    dtfl = unreal.DataTableFunctionLibrary
    core = unreal.load_asset(core_path)
    if not core:
        E("core not found: %s" % core_path); return False
    core_names = [str(n) for n in dtfl.get_data_table_row_names(core)]
    lines = dtfl.export_data_table_to_csv_string(core).splitlines()
    header = next(csv.reader(io.StringIO(lines[0])))
    try: rr = header.index("RewardRecipe")
    except ValueError:
        E("%s has no RewardRecipe column" % core_path); return False

    idx = None
    for i, ln in enumerate(lines[1:], start=1):
        f0 = ln.split(",", 1)[0].strip().strip('"')
        if f0 == row_key:
            idx = i; break
    if idx is None:
        E("%s: row key %s not found" % (core_path, row_key)); return False

    f = next(csv.reader(io.StringIO(lines[idx])))
    old = f[rr]
    if NEW in old:
        L("%s row %s already teaches %s -- skip" % (core_path, row_key, NEW));
        # still (re)build overlay so it cooks; treat as success without change
    else:
        if not (old.startswith("(") and old.endswith(")")):
            E("%s RewardRecipe unexpected shape: %r" % (core_path, old[:80])); return False
        inner = old[1:-1].strip()
        add = ('"%s"' % NEW) if quoted else NEW
        new = "(" + (inner + "," + add if inner else add) + ")"
        f[rr] = new
        buf = io.StringIO()
        csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\n").writerow(f)
        lines[idx] = buf.getvalue().rstrip("\n")
        L("%s row %s RewardRecipe %s -> %s" % (core_path, row_key, old[:60], new[:80]))

    combined = "\n".join(lines) + "\n"
    if eal.does_asset_exist(ovr_path):
        eal.delete_asset(ovr_path)
    if not eal.duplicate_asset(core_path, ovr_path):
        E("duplicate failed: %s -> %s" % (core_path, ovr_path)); return False
    ovr = unreal.load_asset(ovr_path)
    dtfl.fill_data_table_from_csv_string(ovr, combined)
    ovr_names = [str(n) for n in dtfl.get_data_table_row_names(ovr)]
    ocsv = dtfl.export_data_table_to_csv_string(ovr)
    rowln = next((l for l in ocsv.splitlines()
                  if l.split(",", 1)[0].strip().strip('"') == row_key), "")
    ok = (len(ovr_names) == len(core_names)) and (NEW in rowln)
    L("%s overlay rows=%d (core=%d) teaches_%s=%s"
      % (ovr_path, len(ovr_names), len(core_names), NEW, NEW in rowln))
    if not ok:
        E("ABORT verify %s -- not saving" % ovr_path)
        if eal.does_asset_exist(ovr_path): eal.delete_asset(ovr_path)
        return False
    eal.save_asset(ovr_path)
    L("SAVED %s" % ovr_path)
    return True

def main():
    allok = True
    for core, ovr, key, q in TABLES:
        if not edit_table(core, ovr, key, q):
            allok = False
    L("ALL OK" if allok else "ONE OR MORE FAILED")
    L("---- FADD done ----")

if __name__ == "__main__":
    try: main()
    except Exception: E("UNCAUGHT:\n" + traceback.format_exc())
