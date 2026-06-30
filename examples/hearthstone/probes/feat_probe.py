#!/usr/bin/env python3
# feat_probe.py -- find how Conan grants player recipes at spawn (the Feats system),
# so we can make recipe key 500001 (Hearthstone) known from level 1.
# Strategy: list all "feat" DataTables; for each, export CSV, print header; then search
# every row for known starter recipe keys (18399 Rough Wraps, 14174 Twine, 12513 Silk)
# to locate the column that lists taught recipes + the always-known starter feat row.
import unreal, csv, io, traceback

def L(m): unreal.log("[FEAT] " + str(m))
def E(m): unreal.log_error("[FEAT] " + str(m))

NEEDLES = ["18399", "14174", "12513"]

def main():
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    dts = ar.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "DataTable"), True)
    feats = sorted(set(str(a.package_name) for a in dts
                       if "feat" in str(a.package_name).lower()))
    L("feat DataTables (%d): %s" % (len(feats), feats[:40]))
    dtfl = unreal.DataTableFunctionLibrary
    for path in feats:
        t = unreal.load_asset(path)
        if not t:
            L("  (load failed) %s" % path); continue
        try:
            lines = dtfl.export_data_table_to_csv_string(t).splitlines()
        except Exception as ex:
            L("  (export failed) %s : %s" % (path, ex)); continue
        if not lines:
            continue
        hdr = next(csv.reader(io.StringIO(lines[0])))
        L("==== %s : %d rows ====" % (path, len(lines) - 1))
        L("  HEADER: %s" % ",".join(hdr))
        # find rows containing any needle recipe key
        hits = 0
        for ln in lines[1:]:
            if any((nd in ln) for nd in NEEDLES):
                # which needle + show truncated row
                present = [nd for nd in NEEDLES if nd in ln]
                L("  HIT(%s) row: %s" % (",".join(present), ln[:400]))
                hits += 1
                if hits >= 4:
                    break
        if hits == 0:
            # show first 2 rows for shape
            for ln in lines[1:3]:
                L("  sample: %s" % ln[:300])
    L("---- FEAT done ----")

if __name__ == "__main__":
    try: main()
    except Exception: E("UNCAUGHT:\n" + traceback.format_exc())
