# KismetForge

**Author Conan Exiles *Enhanced* (UE 5.6) Blueprint-logic mods (mostly) headlessly.** You write
the Blueprint graph as code, generate Unreal's **T3D** clipboard text, paste it into the Dev Kit
once, then **cook and deploy from the command line**. Data (items, recipes, feats, settings) is
edited fully headless via the Dev Kit's Python.

KismetForge is the **logic-mod** sibling of [ExileForge](https://github.com/jvdberg1/exileforge):

| | ExileForge | KismetForge (this repo) |
|---|---|---|
| Scope | DataTable-override mods, **fully headless** | Blueprint **logic** mods (items, abilities, recall, GUI hooks) |
| Technique | Export/edit/import CSV, `RunUAT BuildMod` | Generate Blueprint graphs as **T3D**, paste once, then headless cook |
| Example | Level cap 60 -> 120 | A craftable Hearthstone (bind home / recall) |

Verified on the **Conan Exiles Enhanced Dev Kit**, UE `5.6.1-366792 (++exiles+release)`, Windows.

| Item | Value |
|---|---|
| Version | 0.0.2 |
| Release notes | [RELEASENOTES.md](RELEASENOTES.md) |

> **Read [`docs/T3D-PASTE-GUIDE.md`](docs/T3D-PASTE-GUIDE.md) first.** It explains the one trick
> the whole repo rests on. The [`examples/hearthstone`](examples/hearthstone) folder is the full
> worked build.

---

## Table of contents

1. [How it works (diagrams)](#how-it-works-diagrams)
2. [Why this exists](#why-this-exists)
3. [Prerequisites](#prerequisites)
4. [How the pieces fit together](#how-the-pieces-fit-together)
5. [The mod anatomy](#the-mod-anatomy)
6. [Quick start](#quick-start)
7. [Step 1 - Dev Kit setup](#step-1---dev-kit-setup)
8. [Step 2 - Author Blueprint logic (T3D paste)](#step-2---author-blueprint-logic-t3d-paste)
9. [Step 3 - Edit data headless (items / recipes / feats)](#step-3---edit-data-headless-items--recipes--feats)
10. [Step 4 - CookInfo.ini](#step-4---cookinfoini)
11. [Step 5 - Cook](#step-5---cook)
12. [Step 6 - Deploy (server + client)](#step-6---deploy-server--client)
13. [Step 7 - Testing](#step-7---testing)
14. [Step 8 - Steam Workshop registration](#step-8---steam-workshop-registration)
15. [Failure modes and fixes](#failure-modes-and-fixes)
16. [What automates and what does not](#what-automates-and-what-does-not)
17. [For AI agents / developers: build the same kind of mod](#for-ai-agents--developers-build-the-same-kind-of-mod)
18. [Repo layout](#repo-layout)
19. [License](#license)

---

## How it works (diagrams)

The editable source is [`docs/diagrams/kismetforge-architecture.drawio`](docs/diagrams/kismetforge-architecture.drawio)
(three pages). Rebuild it with `python -X utf8 docs/diagrams/build.py`. Set `DRAWIO_EXE` and
`AFLOW_PY` if draw.io or the aflow script are not in their default places.

### 1. Components

The repo is a set of scripts around the Dev Kit. A generator uses `kf_t3d.py` to write Blueprint graph
text. The data scripts edit DataTables. `cook.ps1` builds the pak, `deploy-mod.ps1` ships it, and
`publish-workshop.ps1` updates a Workshop item.

![Components of KismetForge](docs/diagrams/1-components.png)

### 2. Logical flow

![Logical flow of KismetForge](docs/diagrams/2-logical-flow.png)

1. You run a generator script. It builds a graph with `kf_t3d.py`.
2. `write_graph` checks that every pin link has a partner, then writes an ASCII T3D text file.
3. You paste the text into the Blueprint in the Dev Kit, fix the pins T3D cannot carry, compile and save.
4. Data scripts edit the item, recipe and feat tables headless. You then close the editor.
4b. If the editor is still open, `cook.ps1` stops with an error.
5. `cook.ps1` runs `RunUAT BuildMod` and produces the pak. `deploy-mod.ps1` takes it.
6. `deploy-mod.ps1` copies the pak to the server, sets owner and mode, and restarts the service. The server mounts the pak.
7. `deploy-mod.ps1` also copies the same pak to the local Steam client `Mods` folder.
8. You restart the client and join. The pak hashes must match or the server kicks you.

### 3. Physical deployment

Everything on the left runs on your Windows PC. The server is a Linux host that the script reaches with
`ssh` and `scp`, and it runs the game as a systemd service. The code does not show where that host is
hosted, so the picture does not either. Workshop uploads go through the Dev Kit.

![Physical deployment of KismetForge](docs/diagrams/3-physical-deployment.png)

---

## Why this exists

The installed Enhanced Dev Kit can edit DataTables from Python, but it **cannot author Blueprint
logic** from Python - there is no node-spawn / pin-wire API. So a recall item, a chat hook, a GUI,
any *behaviour* is "GUI only" to build.

KismetForge's answer: **generate the Blueprint graph as T3D text and paste it once.** You keep the
logic in a version-controlled Python generator, regenerate on every change, and pay only a single
Ctrl+V plus a couple of pin fix-ups per iteration. Everything downstream (cook, deploy) is
scripted. The result is a near-headless workflow for logic mods.

---

## Prerequisites

You need a **Windows PC** (the Dev Kit is Windows-only). For testing, every role below can be the
same machine.

| Thing | Why | Where |
|---|---|---|
| Conan Exiles **Dev Kit** | Author, cook, pack the `.pak`. Bundles its own Python + build tool. | Epic Games Store (separate app from the game) |
| Conan Exiles (the game) | Join the server, see the mod, test. | Steam |
| A Conan Exiles **dedicated server** | Host the mod. | Your VPS, or run one via SteamCMD app `443030` |
| **OpenSSH** (`ssh`/`scp` on PATH) | `deploy-mod.ps1` ships the pak to the server. | Built into Windows 10/11 ("OpenSSH Client" optional feature) |
| PowerShell 5.1+ | Run `cook.ps1` / `deploy-mod.ps1`. | Built in |
| Python (any 3.x) | Run the T3D generators locally. (The headless data scripts use the Dev Kit's bundled Python, no install needed.) | python.org, or use the Dev Kit's at `<DevKit>\Engine\Binaries\ThirdParty\Python3\Win64\python.exe` |
| Git (optional) | Clone this repo. | git-scm.com |

**You do not need Visual Studio / a C++ compiler.** The installed Dev Kit cannot compile C++
anyway; everything here is data + Blueprint, which is exactly what an installed-build kit supports.

**Disk:** the Dev Kit is ~160 GB. Cooking is RAM-hungry (peaks ~30 GB incl. pagefile); if your PC
freezes during a cook, move your **pagefile to a separate fast SSD** (not the OS disk, not a HDD).

---

## How the pieces fit together

Three roles. On one PC for testing, they are the same machine.

```
   [ Dev Kit ]            [ your repo / generators ]           [ dedicated server ]      [ game client ]
   author BP (paste)  <-- python gen -> T3D -> clipboard       hosts <ModName>.pak       joins server
   edit data (py)                                              must match client pak     same pak (md5)!
   cook -> <ModName>.pak  --- scp/deploy ------------------->  Mods/ + restart  <-------- restart, join
```

1. **Dev Kit (build).** Custom Blueprints live in `Content/Mods/<ModName>/Local/`; DataTable
   overlays live in `Content/Mods/<ModName>/Content/<core path>/`. `RunUAT BuildMod` cooks + packs
   them into one `<ModName>.pak`.
2. **Server (host).** Drop the `.pak` in the server's `ConanSandbox/Mods/`, list it in
   `modlist.txt`, restart. The server extracts + mounts it.
3. **Client (play).** The client must have the **same** `.pak` (matching md5) in its `Mods/` and
   the mod enabled in **Main Menu -> Mods**, or it is kicked at PreLogin ("mod mismatch").

> **The #1 gotcha:** after every cook you must update **both** the server AND the client pak, and
> **fully restart the client** (it caches pak hashes in memory). `deploy-mod.ps1` copies to both.

---

## The mod anatomy

A logic mod is usually a mix of:

- **Custom Blueprint(s)** under `Local/` - your behaviour (e.g. `BP_BBT_Hearthstone`'s `OnUseItem`).
- **DataTable overlays** under `Content/<core path>/` - placed at the same path as a base table,
  they REPLACE it on cook. Used to add an item row, a recipe, a feat entry, change settings.
- **`Local/CookInfo.ini`** - lists every asset to cook (miss one and it is silently absent).

The [hearthstone example](examples/hearthstone) uses all of these: 1 custom BP + 4 table overlays
(ItemTable, RecipesTable, FeatTable, FeatTreeTable).

---

## Quick start

```powershell
# 0. Clone, open the Dev Kit project, create your mod folder under Content\Mods\<ModName>\
# 1. Author logic: create the BP + its variables (GUI, once), then:
python examples\hearthstone\generators\mk_hearthstone_v14.py
Get-Content -Raw hearth_bind_v14.txt | Set-Clipboard          # Ctrl+V into the BP, fix pins, compile, save, CLOSE editor
# 2. Edit data headless (inside the Dev Kit's editor python) - see Step 3
# 3. List assets in Local\CookInfo.ini, then:
.\tools\cook.ps1 -ModName <ModName> -DistDir .\dist
.\tools\deploy-mod.ps1 -Pak .\dist\<ModName>.pak -ServerSsh <your-server>
# 4. Restart the client, enable the mod, join, test.
```

---

## Step 1 - Dev Kit setup

1. Install the Dev Kit from the Epic Games Store (Modding section). It is a distinct app.
2. **Launch it with the `-ModDevKit` flag** (or from the Epic Launcher Modding tab) or the
   modding UI / Cook & Package option never appears.
3. Open `<DevKit>\UE4\ConanSandbox.uproject`.
4. Create `Content\Mods\<ModName>\` with `Local\` and any `Content\<core path>\` subfolders you
   need, plus `Local\CookInfo.ini`.

Default install path used by the scripts: `C:\Program Files\Epic Games\CEUE5Devkit`. Override with
`-DevKit` on `cook.ps1`. Keep build paths SHORT - long/space-y paths can trip >260-char cook
failures (use `subst` or enable Win32 long paths if a cook dies on path length).

---

## Step 2 - Author Blueprint logic (T3D paste)

Full detail in [`docs/T3D-PASTE-GUIDE.md`](docs/T3D-PASTE-GUIDE.md). The short version:

1. **Create the class** (GUI): right-click -> Blueprint Class -> All Classes -> pick the base
   (e.g. `BPGameItemFood`) -> name it. Delete any auto-added `Parent: <Event>` node.
2. **Create the member variables** (GUI) the graph references, with exact names/types, and
   **Compile** so they exist. (T3D cannot create variables.)
3. **Generate** the graph with a `kf_t3d` script -> `*.txt`.
4. **Clipboard**: `Get-Content -Raw graph.txt | Set-Clipboard`.
5. **Paste**: Ctrl+A / Delete / Ctrl+V in the EventGraph.
6. **Fix the pins T3D could not carry** (the "object update" step):
   - set `Get All Actors Of Class` -> **Actor Class = `BP_PL_Crafting_CampFire`**
     (`/Game/Systems/Building/Placeables/BP_PL_Crafting_CampFire.BP_PL_Crafting_CampFire_C`);
   - point any target-pin variable get (e.g. `Is Crouched` off `ownerPlayer`);
   - verify the `For Each Loop` exec/array pins.
7. **Compile** (fix any named red pin) -> **Save** -> **close the editor** (cook needs the lock).

`tools/kf_t3d.py` is the generator library: `T()` pin types, `cf/setvar/getvar/getvar_target/cast/
branch/mktext/delay/event` node constructors, `link()`, and `write_graph(order, path)` which wires
everything, **asserts pin reciprocity**, and writes ASCII-clean T3D.

---

## Step 3 - Edit data headless (items / recipes / feats)

DataTable overlays are pure data, edited with the Dev Kit's Python (no GUI). Pattern (see the
`examples/hearthstone/data/*.py` and `probes/*.py`):

1. **Probe first** - export the core table to CSV, find the column indices and an example row to
   clone. Never guess IDs/columns.
2. **Build the overlay** - `EditorAssetLibrary.duplicate_asset(core, overlay)`, edit the CSV in
   memory, `DataTableFunctionLibrary.fill_data_table_from_csv_string`, verify, `save_asset`.
3. Overlay path mirrors the core: core `/Game/Items/ItemTable` ->
   `/Game/Mods/<ModName>/Content/Items/ItemTable`. On cook it replaces the base table.

Run a script inside the editor headless:

```powershell
& "<DevKit>\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "<DevKit>\UE4\ConanSandbox.uproject" `
   -run=pythonscript -script="<abs path>\add_recipe.py" `
   -unattended -nopause -nosplash -stdout -fullstdoutlogoutput -abslog="D:\tmp\out.log"
```

Then grep the log for your script's `[TAG]` lines. (See ExileForge for the data-overlay deep dive;
KismetForge's examples extend it to items, recipes, and feats.)

---

## Step 4 - CookInfo.ini

`<DevKit>\UE4\Content\Mods\<ModName>\Local\CookInfo.ini` lists EVERY asset to cook. Paths are
relative to `Content\`:

```
[/CookInfo]
FilesToCook=Mods/<ModName>/Local/BP_BBT_Hearthstone.uasset
FilesToCook=Mods/<ModName>/Content/Items/ItemTable.uasset
FilesToCook=Mods/<ModName>/Content/Items/Recipes/RecipesTable.uasset
FilesToCook=Mods/<ModName>/Content/Items/Feats/FeatTable.uasset
FilesToCook=Mods/<ModName>/Content/Systems/Progression/FeatTreeTable.uasset
```

Miss a `Local/` Blueprint here and its class is absent from the pak -> the mod fails to mount.

---

## Step 5 - Cook

```powershell
.\tools\cook.ps1 -ModName <ModName> -DistDir .\dist
```

This runs (the proven recipe):

```
RunUAT.bat -NoCompile BuildMod -Mod=<ModName> -Project=<DevKit>\UE4\ConanSandbox.uproject `
           -Cook -Pak -Compress -ScriptDir=<DevKit>/UE4/
```

- **Run from PowerShell, not Git Bash** - bash mangles the spaced `C:\Program Files\...` path and
  RunUAT dies with `'C:\Program' is not recognized`.
- The **editor must be closed** (file locks). `cook.ps1` checks and refuses otherwise.
- Output: `<DevKit>\UE4\Saved\Mods\<ModName>\Output\<ModName>.pak`. `-DistDir` copies it out.
- A typical cook is ~4-8 minutes. "BUILD SUCCESSFUL" + a `.pak` on disk = success; never trust the
  word alone, check the file.

---

## Step 6 - Deploy (server + client)

```powershell
.\tools\deploy-mod.ps1 -Pak .\dist\<ModName>.pak -ServerSsh <your-server>
```

It (1) copies the pak to your local Steam client `Mods\`, (2) `scp`s it to the server, installs it
as the game user, `chmod 664`, and restarts the systemd service. Then **fully restart the Conan
client** so it reloads the pak hash.

On the server, ensure `modlist.txt` enables it (one line per pak, `*` prefix):

```
*Pippi.pak
*<ModName>.pak
```

Server-side notes (general Conan dedicated-server practice):
- PM2/systemd: restart cleanly; do not leave a stale process holding port 7777.
- The `.pak` must be owned/readable by the OS user the server runs as.

---

## Step 7 - Testing

After deploy + client restart:

1. **Server mounts clean.** In `ConanSandbox/Saved/Logs/ConanSandbox.log`:
   - `Toc loaded : ...<ModName>-WindowsServer.utoc ... EntryCount=N` (N = your asset count),
   - `Mounted Pak file ...`,
   - **no** `too old (out of date)`, `failed mounting`, `Invalid class`, `LowLevelFatalError`.
   - `ss -ulnp | grep :7777` shows the game port listening; `systemctl show -p NRestarts` stable.
2. **Pak hashes match.** `md5sum` server pak == client pak. A mismatch = PreLogin kick.
3. **In-game behaviour.** Exercise every branch and the failure paths (e.g. use with no home set).
4. **Version alignment.** The Dev Kit ships ONE game version; if it is ahead of your live server,
   the server may reject the pak as "too old" until it updates. Conan self-heals to vanilla on a
   too-old mod, so a mismatch is safe, not fatal - but always test the pak on the live build.

If a behaviour does nothing AND shows no message, suspect a silently-dead exec path (an unwired
`Cast Failed`); add a diagnostic toast on the event entry to confirm it fires.

---

## Step 8 - Steam Workshop registration

This whole flow was proven end-to-end shipping a real mod ("Braaibroodjie Enhance", id 3754990186).
For **Conan Exiles Enhanced** the only path to a usable public mod is the **Dev Kit** - but a
headless-built mod needs the steps below to register, cook, and tag correctly.

> **Publish through the Dev Kit, NOT the CLI.** A raw SteamCMD `workshop_build_item` upload
> succeeds and returns an ID, **but Steam auto-removes the item** ("violates guidelines, only
> visible to you") and flags it *incompatible with Enhanced* - it skips the Enhanced
> validation/tagging the Dev Kit applies. `tools/publish-workshop.ps1` is kept only for reference /
> private / non-Enhanced use.

### Prerequisites
- Steam client running + logged into the account that **owns Conan Exiles**.
- A **250x250** preview image; an **alphanumeric** Windows username (special chars break uploads).

### 1. Make the Dev Kit list your (headless-built) mod
The "Select active mod" list only shows mods the Dev Kit's registry knows. A mod built the headless
way (this repo's whole approach) often does **not** appear at first, and adding a `ModController`
asset by hand does **not** fix it.
- Launch with `-ModDevKit` (use `RunDevKit.bat`, which already includes it). On NVIDIA GPUs that
  crash with a D3D12 `EXCEPTION_STACK_OVERFLOW`, add `-d3d11`.
- **Do NOT delete the existing mod folder to "recreate" it** - deleting it makes the editor crash on
  launch with an AssetRegistry stack overflow.
- Instead, use the Dev Kit button -> **Create a new mod** with a *throwaway* name. That forces a
  registry re-scan, after which **your real mod appears** in "Select active mod". Select it (ignore
  the throwaway).

### 2. Open the mod-kit window
**Window menu -> "Conan Exiles Devkit"** opens the mod-kit window (Mod Info + Build + Upload). Set
the Name (= Workshop title), description, version, **preview image**, and Steam visibility = Hidden.

### 3. Cook with the script - the GUI "Build mod" fails
The window's **Build mod** runs `BuildMod` **without** `-NoCompile` and errors
`Failed to find command BuildMod` on most installs. Cook with the repo script instead (it uses
`-NoCompile`, which resolves the command):
```powershell
.\tools\cook.ps1 -ModName <ModName> -DistDir .\dist
```

### 4. CRITICAL - the Workshop ID must be baked into the pak
Conan decides **Steam vs Local** by whether the pak's embedded `modinfo.json` has
`steamWorkshopFileIds.mainClient` (the Workshop ID). A pak cooked **before** the item existed has it
empty -> the server reports it as a **Non-Steam Mod** and every client mismatch-kicks. So it's a
two-pass dance on first publish:
1. In the mod-kit window click **Upload built mod to Steam** -> Steam creates the item, returns the
   ID, and the Dev Kit writes it into `modinfo.json` **on disk** (but the *uploaded pak* still has it
   empty, because the GUI cook failed in step 3).
2. **Re-cook** (step 3) so the pak now embeds the ID, then **Upload built mod to Steam** again.
3. Verify the ID is actually in the cooked pak before trusting it:
   ```powershell
   # Output\<Mod>.pak must contain:  "steamWorkshopFileIds": { "mainClient": "<ID>" }
   python -c "print(b'\"mainClient\": \"<ID>\"' in open(r'<DevKit>\UE4\Saved\Mods\<Mod>\Output\<Mod>.pak','rb').read())"
   ```
   (Compare against a known Steam mod like Pippi: its pak has `mainClient` set; a Local mod's is `{}`.)

### 5. Deploy on the server - it must serve the WORKSHOP pak
The server has to run the **workshop-downloaded** pak (which carries the ID -> Source: Steam), not a
hand-cooked local pak. Flip the item **Public** first (anonymous SteamCMD can't fetch a Hidden item),
then with a `MOD_IDS`-style installer:
```bash
# add <ID> to MOD_IDS, then the installer runs:
steamcmd +login anonymous +workshop_download_item 440900 <ID> +quit
#  -> copies that pak into ConanSandbox/Mods/ and writes modlist.txt -> restart
```
Confirm in the in-game server browser: **Non-Steam Mods: 0**. (If the installer rewrites modlist
purely from MOD_IDS, a manually-added local `*Mod.pak` line gets dropped - which is correct here.)

### 6. Clients
Players **Subscribe** -> Steam delivers the same pak -> they match the server and join. Steam often
lags a version behind (stale workshop cache); **Unsubscribe + re-Subscribe** forces a fresh download
(or drop the correct pak into `steamapps\workshop\content\440900\<ID>\` as a stopgap).

### Updating later
`cook.ps1` (re-cook - the ID stays embedded) -> Dev Kit **Upload built mod to Steam** (same item) ->
the server's `MOD_IDS` installer/cron re-pulls it. App ids: **440900** = client/Workshop,
**443030** = dedicated-server binary.

### Sources
- SteamCMD workshop upload (reference only): https://steamcommunity.com/sharedfiles/filedetails/?id=1881151743
- Conan Exiles Enhanced - Modding & Uploading: https://exiles-enhanced.inflexion.io/modding/uploading/
- Dev Blog #13: https://www.conanexiles.com/blog/dev-blog-13-make-your-own-mods-in-conan-exiles/
- Conan Exiles Wiki - Modding: https://conanexiles.fandom.com/wiki/Modding

---

## Failure modes and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `'C:\Program' is not recognized` from RunUAT | Ran the cook from Git Bash | Run `cook.ps1` from **PowerShell** |
| Cook fails with file-lock / "cannot open" errors | Dev Kit editor still open | Close the editor; `cook.ps1` refuses if it is running |
| "BUILD SUCCESSFUL" but no `.pak` | Wrong `-ScriptDir` / asset not staged | Use the exact `cook.ps1` recipe; check `Output\` |
| Mod does not mount; `Invalid class` | A `Local/` Blueprint missing from `CookInfo.ini` | Add `FilesToCook=Mods/<Mod>/Local/<asset>.uasset` |
| Server log: `too old (out of date)` / `failed mounting` | Dev Kit game version ahead of server build | Wait for server to update, or re-cook on the matching build; server rides vanilla meanwhile |
| Client kicked at **PreLogin** ("mod mismatch") | Client pak != server pak | Copy the new pak to the client too, **fully restart the client** |
| Pasted graph: `Could not find a variable named X` | Member variable not created before paste | Create the var (exact name/type), Compile, re-check the node |
| `Get All Actors Of Class` finds nothing | `Actor Class` pin blank after paste | Set it to `BP_PL_Crafting_CampFire` (the "object update" step) |
| Item/ability does nothing AND no message | Silently-dead exec path (unwired `Cast Failed`) | Wire CastFailed, or cast early behind a visible toast; add an entry diagnostic |
| Recipe doesn't appear in crafting | It is not "known" - recipes come from feats | Add the recipe key to a `GiveOnSpawn` feat's `RewardRecipe` |
| Cooldown bypassed by carrying a 2nd copy | Per-instance BP cooldown | Use the item's native `ReuseTime` (per-player, per item-type) |
| PC freezes mid-cook | Pagefile on the OS disk under ~30 GB swap pressure | Move pagefile to a separate fast SSD |
| Non-ASCII chars break a `.ps1`/paste | UTF-8 in code files | Keep code ASCII-only; `kf_t3d.write_graph` asserts ASCII |

---

## What automates and what does not

**Automated (scripted / headless):** DataTable edits (items, recipes, feats, settings), generating
the Blueprint graph as T3D, cooking, packing, deploying to server + client, restart, log checks.

**Manual (one-time per mod / per graph change):** creating the Blueprint class, creating member
variables, the single Ctrl+V paste, and the handful of pin fix-ups T3D cannot carry (class-default
pins, target pins, ForEach inner wiring). After that, re-runs are: regenerate -> paste -> fix pins
-> compile -> cook -> deploy.

---

## For AI agents / developers: build the same kind of mod

A reproducible recipe for "add a usable item with custom behaviour":

1. **Probe before you write.** Export the relevant table(s) to CSV inside the editor; record the
   exact column indices, a clonable example row, and the IDs you need (the target item's base
   class, ingredient item ids, the starter feat row, the cooldown field). Do not guess.
2. **Create the class + variables in the GUI once.** Child of the correct base; add every member
   variable the graph will reference (exact name + type); Compile.
3. **Write the logic as a `kf_t3d` generator.** Keep the graph in code. Use `write_graph` so pin
   reciprocity is checked. Add a diagnostic toast/print on the event entry while iterating.
4. **Generate -> clipboard -> paste -> fix pins -> compile -> save -> close.**
5. **Add the data overlays** (item row, recipe, starting-feat entry, cooldown) with headless
   Python, each duplicating the core table and editing the minimum rows; verify before save.
6. **List every asset in `CookInfo.ini`.**
7. **Cook (`cook.ps1`) -> deploy to server AND client (`deploy-mod.ps1`) -> restart client.**
8. **Verify** the server mounts clean (EntryCount, no critical errors, 7777 up) and md5s match,
   then test every branch in-game including failure paths.
9. **Iterate** by editing the generator/data script and repeating; only the paste + pin fix-ups
   are manual.
10. **Persist state the right way:** Blueprint item-instance variables are runtime-only. For
    durable per-player state without SaveGame, piggyback on an in-world owned object (the
    hearthstone uses a campfire's buildable name + `IsOwner`).

Hard-won field facts worth carrying over: inventory-craft = `CraftingStations=0`; recipe row keys
are independent of item ids; recipes are taught by feats (`GiveOnSpawn` for level 1); native
cooldown = `ReuseTime`; an unwired `Cast Failed` pin = silent failure. See
[`examples/hearthstone`](examples/hearthstone) for the worked detail.

---

## Repo layout

```
kismetforge/
  README.md                         this file
  LICENSE                           MIT
  RELEASENOTES.md                   release history
  docs/
    T3D-PASTE-GUIDE.md              the core technique (read first)
    diagrams/                       draw.io source, JSON pages, build.py, PNGs, changelog
  .git-hooks/pre-commit             docs gate: README + RELEASENOTES must be staged with code
  tools/
    kf_t3d.py                       T3D Blueprint-graph generator library
    cook.ps1                        headless cook + pack (RunUAT BuildMod)
    deploy-mod.ps1                  deploy pak to server + client, restart
    publish-workshop.ps1            automate Workshop UPDATES via SteamCMD workshop_build_item
    workshop_item.vdf.example       reference descriptor for the above
  examples/
    hearthstone/
      README.md                     the full worked build
      generators/                   the T3D logic generators (the OnUseItem graph)
      data/                         headless item / recipe / feat / cooldown edits
      probes/                       headless table/field discovery scripts
```

---

## License

MIT - see [LICENSE](LICENSE). Built from a real Conan Exiles Enhanced server mod; the example
scripts reference the original mod name and absolute paths on purpose, as an authentic record.
Adapt names/IDs/paths for your own mod.
