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

> **Read [`docs/T3D-PASTE-GUIDE.md`](docs/T3D-PASTE-GUIDE.md) first.** It explains the one trick
> the whole repo rests on. The [`examples/hearthstone`](examples/hearthstone) folder is the full
> worked build.

---

## Table of contents

1. [Why this exists](#why-this-exists)
2. [Prerequisites](#prerequisites)
3. [How the pieces fit together](#how-the-pieces-fit-together)
4. [The mod anatomy](#the-mod-anatomy)
5. [Quick start](#quick-start)
6. [Step 1 - Dev Kit setup](#step-1---dev-kit-setup)
7. [Step 2 - Author Blueprint logic (T3D paste)](#step-2---author-blueprint-logic-t3d-paste)
8. [Step 3 - Edit data headless (items / recipes / feats)](#step-3---edit-data-headless-items--recipes--feats)
9. [Step 4 - CookInfo.ini](#step-4---cookinfoini)
10. [Step 5 - Cook](#step-5---cook)
11. [Step 6 - Deploy (server + client)](#step-6---deploy-server--client)
12. [Step 7 - Testing](#step-7---testing)
13. [Step 8 - Steam Workshop registration](#step-8---steam-workshop-registration)
14. [Failure modes and fixes](#failure-modes-and-fixes)
15. [What automates and what does not](#what-automates-and-what-does-not)
16. [For AI agents / developers: build the same kind of mod](#for-ai-agents--developers-build-the-same-kind-of-mod)
17. [Repo layout](#repo-layout)
18. [License](#license)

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

A local `.pak` only works for clients who already have that exact file. To let the public join,
the mod must be a **Steam Workshop item**: subscribers auto-download it and the server pulls it by
**Workshop ID**.

**For Conan Exiles Enhanced you must publish through the Dev Kit.** A raw command-line upload does
*not* produce a usable Enhanced item (see the warning). The catch with this repo's workflow is that
the Dev Kit GUI only lists/uploads mods that *its own* "Create a new mod" wizard registered -- a
**headless-built mod never appears** in "Select active mod" (adding a `ModController` asset by hand
does **not** register it). So to publish a headless mod you must first make it a proper
Dev-Kit-registered mod (recreate via the wizard and migrate your content into it), then Build +
Upload from the Dev Kit -- that is what applies the **Enhanced** validation/tagging.

> **WARNING (learned the hard way):** SteamCMD `workshop_build_item` *uploads* fine to app 440900
> and returns a Workshop ID -- **but the resulting item is auto-removed by Steam** ("violates
> Community & Content Guidelines, only visible to you") and flagged **incompatible with Conan Exiles
> Enhanced**, because a raw SteamCMD upload skips the Enhanced validation/tagging the Dev Kit applies.
> So the CLI is **NOT** a publish path for a public Enhanced mod. The steps below are kept for
> reference (private/other-game use, or updating the pak of an already-Dev-Kit-published item), but
> for a live Enhanced Workshop mod, use the Dev Kit.

### Prerequisites
- **`steamcmd.exe` for Windows** (https://developer.valvesoftware.com/wiki/SteamCMD): download
  `steamcmd.zip`, extract it (e.g. to `D:\Tools\steamcmd\`).
- A Steam account that **owns Conan Exiles**.
- A **250x250** preview image (jpg/png).
- A cooked `.pak` (from `cook.ps1`).
- An **alphanumeric Windows username** (a username with special characters has been reported to
  break uploads).

### Step A -- one-time Steam login (caches credentials + Steam Guard)
```
D:\Tools\steamcmd\steamcmd.exe +login <SteamLoginName> +quit
```
Use your Steam **login name** (not the numeric profile id); enter your password + Steam Guard code
at the prompt. The first run also downloads ~200 MB of Steam files.

> Heads-up: logging in here can bump your **desktop** Steam client into Offline mode. Afterwards,
> run `steamcmd +logout +quit` and set the desktop client back **Online** (Steam menu -> Go Online).

### Step B -- publish with `tools/publish-workshop.ps1`
The script stages a clean folder containing only the pak, writes the `.vdf` descriptor
(see `tools/workshop_item.vdf.example`), and runs `workshop_build_item` with your cached login --
it never handles your password.

**Create a NEW item** (`-PublishedFileId 0`):
```powershell
.\tools\publish-workshop.ps1 -SteamUser <name> -PublishedFileId 0 `
    -Pak .\dist\<ModName>.pak -PreviewFile .\workshop\preview_250.png `
    -Title "<Display Name>" -Description "<short description>" -ChangeNote "v1.0.0 initial release" `
    -Visibility 2 -SteamCmd "D:\Tools\steamcmd\steamcmd.exe"
```
On success SteamCMD prints `Create new workshop item ( PublishFileID <ID> )` -- **that number is
your Workshop ID.** Start with `-Visibility 2` (hidden) to test, then re-run to go public (below).

**UPDATE an existing item** (pass its real id):
```powershell
.\tools\publish-workshop.ps1 -SteamUser <name> -PublishedFileId <WorkshopID> `
    -Pak .\dist\<ModName>.pak -PreviewFile .\workshop\preview_250.png `
    -Title "<Display Name>" -ChangeNote "v1.0.1 - what changed" `
    -Visibility 0 -SteamCmd "D:\Tools\steamcmd\steamcmd.exe"
```
Identical command, just with the existing `PublishedFileId` -- it pushes a new version to the **same
item**, and subscribers + the server auto-pull it. (Going public = update the item with `-Visibility 0`.)

Visibility values: `0` public, `1` friends-only, `2` hidden.

### Record the Workshop ID
After the first publish, write the ID into the mod's `modinfo.json`
(`steamPublishedFileId` and `steamWorkshopFileIds`) so it is on record. The Dev Kit would do this
automatically; the CLI does not, but it does **not** affect a subscribe-based workflow -- the server
downloads by ID and clients receive the pak via their subscription.

### Deploy on the server
```bash
steamcmd +login anonymous +workshop_download_item 440900 <WorkshopID> +quit
#  -> lands at  steamapps/workshop/content/440900/<WorkshopID>/<Mod>.pak
#  copy that .pak to  ConanSandbox/Mods/<Mod>.pak ; add  *<Mod>.pak  to modlist.txt ; restart
```
App ids: **440900** = client / Workshop content, **443030** = dedicated-server binary. If your
server tooling uses a `MOD_IDS` list + installer, add `<WorkshopID>` and re-run it. The item must be
**public (or unlisted)** for the server's anonymous download -- a **hidden** item will not download
anonymously.

> If the uploaded pak is byte-identical to the one already on the server (same md5), subscribers get
> a **matching** pak and can join immediately -- you do not even have to change the server first.

### Verify a client loads it from Steam (not a leftover local pak)
1. **Remove any hand-copied pak** from `...\Conan Exiles\ConanSandbox\Mods\` and clear that folder's
   `modlist.txt`.
2. **Subscribe** to the Workshop item -> Steam downloads to
   `steamapps\workshop\content\440900\<WorkshopID>\`.
3. Launch -> **Main Menu -> Mods** -> enable it -> join. With the local Mods folder empty, the only
   possible source is the Workshop download, so a successful load proves it came from Steam.

### Gotchas
- **Version alignment:** publish a cook built against the **live** game version players run. After a
  Funcom patch, re-cook and **update the same item**.
- All players must run the **same mod version** as the server (Workshop normally keeps this in sync).
- Common errors: `Couldn't initialize SteamAPI...` (Steam/steamcmd not logged in);
  `Unexpected error ... item ... correct account on Steam?` (wrong account, or the item was removed).
- Keep overlays as small as the feature needs (a 5000-row table overlay works but is a large
  patch-break surface).

### Dev Kit GUI path (alternative, often not worth it)
The Dev Kit's toolbar Dev Kit button -> **Mod Info** -> **Build** -> **Upload** also publishes, BUT
only for mods its "Create a new mod" wizard registered. A **headless-built mod will not appear** in
"Select active mod", and adding a `ModController` asset by hand does not fix that -- so for this
repo's mods, the **CLI above is the route**. (The GUI can also crash on some setups, e.g. a D3D12
`EXCEPTION_STACK_OVERFLOW` on certain NVIDIA GPUs; launch with `-d3d11` to dodge it.)

### Sources
- SteamCMD Workshop upload (`workshop_build_item`): https://steamcommunity.com/sharedfiles/filedetails/?id=1881151743
- Conan Exiles Enhanced - Modding & Uploading (Inflexion/Funcom): https://exiles-enhanced.inflexion.io/modding/uploading/
- Dev Blog #13: Make your own mods: https://www.conanexiles.com/blog/dev-blog-13-make-your-own-mods-in-conan-exiles/
- Official Conan Exiles Wiki - Modding: https://conanexiles.fandom.com/wiki/Modding
- Server mod setup: https://xgamingserver.com/docs/conan-exiles/mod-setup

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
  docs/
    T3D-PASTE-GUIDE.md              the core technique (read first)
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
