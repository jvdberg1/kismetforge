#!/usr/bin/env python3
# item_cooldown.py -- set the native use-cooldown on the Hearthstone (item 50001) by writing
# ReuseTime on its row in the mod's ItemTable OVERLAY. Game-enforced, per-player, not bypassable.
import unreal, csv, io, traceback

def L(m): unreal.log("[ICD] " + str(m))
def E(m): unreal.log_error("[ICD] " + str(m))

OVR = "/Game/Mods/BraaibroodjieTweaks/Content/Items/ItemTable"
RID = "50001"
REUSE = "120.000000"   # seconds -- tweak here

def main():
    eal = unreal.EditorAssetLibrary
    dtfl = unreal.DataTableFunctionLibrary
    t = unreal.load_asset(OVR)
    if not t:
        E("overlay ItemTable not found: %s" % OVR); return
    lines = dtfl.export_data_table_to_csv_string(t).splitlines()
    header = next(csv.reader(io.StringIO(lines[0])))
    def col(n):
        try: return header.index(n)
        except ValueError:
            E("no column " + n); raise
    c_re = col("ReuseTime"); c_cd = col("CoolDownTime")
    idx = None
    for i, ln in enumerate(lines):
        if ln.startswith(RID + ","):
            idx = i; break
    if idx is None:
        E("ABORT: row %s not found in overlay" % RID); return
    f = next(csv.reader(io.StringIO(lines[idx])))
    if "Hearthstone" not in f[1]:
        E("ABORT: row %s name unexpected: %s" % (RID, f[1][:60])); return
    old = f[c_re]
    f[c_re] = REUSE
    buf = io.StringIO()
    csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\n").writerow(f)
    lines[idx] = buf.getvalue().rstrip("\n")
    L("50001 ReuseTime %s -> %s (CoolDownTime stays %s)" % (old, REUSE, f[c_cd]))
    combined = "\n".join(lines) + "\n"
    dtfl.fill_data_table_from_csv_string(t, combined)
    # verify
    ocsv = dtfl.export_data_table_to_csv_string(t)
    row = next((l for l in ocsv.splitlines() if l.split(",")[0].strip('"') == RID), "")
    rf = next(csv.reader(io.StringIO(row))) if row else []
    ok = rf and rf[c_re] == REUSE and "Hearthstone" in rf[1]
    L("verify 50001 ReuseTime=%s name_ok=%s" % (rf[c_re] if rf else "?", ("Hearthstone" in rf[1]) if rf else False))
    if not ok:
        E("ABORT: verification failed -- not saving"); return
    eal.save_asset(OVR)
    L("SAVED overlay ItemTable with 50001 ReuseTime=%s" % REUSE)
    L("---- ICD done ----")

if __name__ == "__main__":
    try: main()
    except Exception: E("UNCAUGHT:\n" + traceback.format_exc())
