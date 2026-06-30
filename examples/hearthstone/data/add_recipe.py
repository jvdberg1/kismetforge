#!/usr/bin/env python3
# recipe_add.py -- add a FREE INVENTORY recipe (no bench, no feat) that crafts
# item 50001 (Hearthstone) from 5x Stone (10001). Clones a known cs=0 inventory
# recipe row (18399 Rough Wraps) for correct column shape, overrides the few
# fields, appends as recipe key 50001 into a full overlay of the core RecipesTable.
import unreal, csv, io, traceback

def L(m): unreal.log("[RADD] " + str(m))
def E(m): unreal.log_error("[RADD] " + str(m))

MOD   = "BraaibroodjieTweaks"
CORE  = "/Game/Items/Recipes/RecipesTable"
OVR   = "/Game/Mods/%s/Content/Items/Recipes/RecipesTable" % MOD
TEMPLATE_RID = "18399"   # Rough Wraps: cs=0 inventory, feat=0, enabled=True (known from start)
NEW_RID    = "500001"
STONE_ID   = "10001"
STONE_QTY  = "5"
RESULT_ID  = "50001"
RESULT_QTY = "1"
ICON       = "/Game/UI/Textures/Icons/Items/icon_dice_D4.icon_dice_D4"
RNAME = 'NSLOCTEXT("", "RecipesTable_500001_RecipeName", "Hearthstone")'
RDESC = 'NSLOCTEXT("", "RecipesTable_500001_ShortDesc", "Crafted from stone. Use near an owned campfire to bind it as Home, then use anywhere to recall.")'

def main():
    eal  = unreal.EditorAssetLibrary
    dtfl = unreal.DataTableFunctionLibrary
    core = unreal.load_asset(CORE)
    if not core:
        E("core RecipesTable not found"); return
    core_names = [str(n) for n in dtfl.get_data_table_row_names(core)]
    lines = dtfl.export_data_table_to_csv_string(core).splitlines()
    header = next(csv.reader(io.StringIO(lines[0])))
    def col(n):
        try: return header.index(n)
        except ValueError:
            E("no column " + n); raise
    c_name = col("RecipeName"); c_desc = col("ShortDesc"); c_icon = col("Icon")
    c_cs = col("CraftingStations"); c_i1 = col("Ingredient1ID"); c_q1 = col("Ingredient1Quantity")
    c_r1 = col("Result1ID"); c_rq1 = col("Result1Quantity")
    c_feat = col("ThrallRecipeFeatRequirement"); c_en = col("IsRecipeEnabled")

    if NEW_RID in core_names:
        E("ABORT: recipe key %s already exists in core" % NEW_RID); return

    tline = None
    for ln in lines[1:]:
        if ln.startswith(TEMPLATE_RID + ","):
            tline = ln; break
    if tline is None:
        E("ABORT: template row %s not found" % TEMPLATE_RID); return
    f = next(csv.reader(io.StringIO(tline)))
    if f[c_cs].strip() != "0":
        E("ABORT: template cs != 0 (%s)" % f[c_cs]); return

    f[0] = NEW_RID
    f[c_name] = RNAME
    f[c_desc] = RDESC
    f[c_icon] = ICON
    f[c_cs] = "0"
    f[c_i1] = STONE_ID; f[c_q1] = STONE_QTY
    for nm in ("Ingredient2ID","Ingredient2Quantity","Ingredient3ID","Ingredient3Quantity","Ingredient4ID","Ingredient4Quantity"):
        f[col(nm)] = "0"
    f[c_r1] = RESULT_ID; f[c_rq1] = RESULT_QTY
    for nm in ("Result2ID","Result2Quantity","Result3ID","Result3Quantity","Result4ID","Result4Quantity"):
        f[col(nm)] = "0"
    f[c_feat] = "0"
    f[c_en] = "True"

    buf = io.StringIO()
    csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\n").writerow(f)
    newline = buf.getvalue().rstrip("\n")
    lines.append(newline)
    L("new recipe row (first 200): %s" % newline[:200])

    combined = "\n".join(lines) + "\n"
    if eal.does_asset_exist(OVR):
        eal.delete_asset(OVR)
    if not eal.duplicate_asset(CORE, OVR):
        E("duplicate core -> overlay failed"); return
    ovr = unreal.load_asset(OVR)
    dtfl.fill_data_table_from_csv_string(ovr, combined)

    ovr_names = [str(n) for n in dtfl.get_data_table_row_names(ovr)]
    ovr_csv = dtfl.export_data_table_to_csv_string(ovr)
    row = next((l for l in ovr_csv.splitlines() if l.split(",")[0].strip('"') == NEW_RID), "")
    rf = next(csv.reader(io.StringIO(row))) if row else []
    ok = (len(ovr_names) == len(core_names) + 1 and NEW_RID in ovr_names
          and rf and rf[c_r1] == RESULT_ID and rf[c_i1] == STONE_ID
          and rf[c_q1] == STONE_QTY and rf[c_cs] == "0" and rf[c_en] == "True"
          and rf[c_feat] == "0")
    L("rows core=%d overlay=%d (expect +1)" % (len(core_names), len(ovr_names)))
    if rf:
        L("verify 50001: result=%s ing1=%s/%s cs=%s feat=%s enabled=%s"
          % (rf[c_r1], rf[c_i1], rf[c_q1], rf[c_cs], rf[c_feat], rf[c_en]))
    if not ok:
        E("ABORT: verification failed -- not saving")
        if eal.does_asset_exist(OVR):
            eal.delete_asset(OVR)
        return
    eal.save_asset(OVR)
    L("SAVED overlay recipe 50001 = %s Stone -> Hearthstone, inventory craft, no feat. rows=%d"
      % (STONE_QTY, len(ovr_names)))
    L("---- RADD done ----")

if __name__ == "__main__":
    try: main()
    except Exception: E("UNCAUGHT:\n" + traceback.format_exc())
