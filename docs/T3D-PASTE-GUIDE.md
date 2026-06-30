# The T3D Paste Technique (Blueprint logic without a node-spawn API)

This is the core trick KismetForge is built on. Read it once; everything else follows.

## The problem

The installed **Conan Exiles Enhanced Dev Kit** (UE 5.6.1) exposes a Python API through
`UnrealEditor-Cmd.exe -run=pythonscript`, but that API **cannot author Blueprint logic**:

- `BlueprintEditorLibrary` can only `add_member_variable`, `add_function_graph`,
  `find_event_graph`, `compile_blueprint`, `remove_unused_nodes`.
- There is **no** method to spawn a node, set a pin default, or wire two pins.
- `KismetEditorUtilities` is not exposed; only the abstract `K2Node` base class is, with no
  concrete subclasses (`K2Node_CallFunction`, `K2Node_IfThenElse`, ...).

So **DataTables / settings are fully headless** (export CSV, edit, re-import, cook — see ExileForge),
but **Blueprint graphs are GUI-only** to *author*.

## The workaround

Unreal's editor copy/paste uses a plain-text format called **T3D**. When you select nodes and
press Ctrl+C, the clipboard gets a T3D block of `Begin Object ... End Object` records with
`CustomProperties Pin (...)` lines describing every pin, its type, default, and `LinkedTo` links.
Ctrl+V parses that text back into nodes.

KismetForge **generates that T3D text programmatically** (`tools/kf_t3d.py`), puts it on the
clipboard, and you **paste it once**. You get the speed and version-control of code, and pay only
a single manual paste + a couple of pin fix-ups per iteration.

```
generator.py  --(kf_t3d)-->  graph.txt  --(Set-Clipboard)-->  Ctrl+V in the EventGraph
```

### Why generate it instead of hand-wiring?

Conan ships custom `+` helper macros (`Is Valid+ Get`, `Set+ Branch`, ...) that hijack the
node-search box, so hand-wiring the standard `Branch` / `IsValid` / `Get` nodes is slow and
error-prone. A generated paste is deterministic and diffable; `kf_t3d.write_graph()` asserts pin
**reciprocity** (every `LinkedTo` points back) before writing, so a broken wire fails in Python,
not as a silent dead branch in-game.

## What T3D CAN and CANNOT carry

**Carries fine:** nodes, pin types, pin defaults, exec/data links between pasted nodes, function
references, variable get/set (self and target), branches, casts, macro instances (ForEach),
latent nodes (Delay).

**Cannot carry (you fix these by hand after paste):**

1. **Cross-blueprint member variables.** A `Get/Set` of a variable that lives on the BP must have
   that variable created on the BP **first** (see "Manual variables" below) or the paste resolves
   to an unlinked stub.
2. **Some class-default object pins.** `Get All Actors Of Class` bakes its `Actor Class` default
   into the T3D, but paste sometimes drops it -> you re-pick the class (see "Set the campfire
   class" below).
3. **Macro inner wiring.** Verify the `For Each Loop` exec pins (Exec / Loop Body / Completed) and
   its Array pin actually connected.

The fix is always the same loop: paste -> Compile -> read the red error -> fix that one pin ->
Compile -> repeat. Errors are specific ("Could not find a variable named X").

---

## Step 0 - Use the Dev Kit

1. Install the **Conan Exiles Dev Kit** from the Epic Games Store (it is a separate app from the
   game). It is large (~160 GB) and Windows-only.
2. Launch it with the **`-ModDevKit`** flag, or via the Epic Launcher's **Modding** tab, or the
   mod tools / "Cook and Package" UI will not appear.
3. Open the modkit project: `<DevKit>\UE4\ConanSandbox.uproject`.
4. Your mod content lives under `<DevKit>\UE4\Content\Mods\<ModName>\`.
   - `Content/<core path>/<asset>` = an **overlay** that REPLACES the base asset at `/Game/<core path>`
     when cooked (used for DataTables: items, recipes, feats - see the hearthstone example).
   - `Local/<asset>` = a new asset that ships only in your mod (used for your custom Blueprints).

The editor's own Python console (Window -> Developer Tools -> Output Log, or `-run=pythonscript`)
is how the headless probes/data-edits in `examples/.../probes` and `examples/.../data` run.

---

## Step 1 - Create the custom class (manual, GUI)

For an item like the Hearthstone you need a Blueprint child of the right base. Example:

1. In `Content/Mods/<ModName>/`, right-click -> **Blueprint Class**.
2. Click **All Classes**, search the base (for a usable food/consumable item:
   `BPGameItemFood`), select it, name it (e.g. `BP_BBT_Hearthstone`).
3. Open it. If the editor auto-adds a `Parent: OnUseItem` call in the graph, **delete it** - your
   generated graph overrides `OnUseItem` itself.

That class path (`/Game/Mods/<ModName>/BP_BBT_Hearthstone.BP_BBT_Hearthstone_C`) is what you put
in the item's `ItemClass` column (see the item-table data step).

---

## Step 2 - Create the member variables (manual, GUI) BEFORE pasting

T3D cannot create the variables your Get/Set nodes reference. Create them first:

1. In the Blueprint, **My Blueprint** panel -> **Variables** -> **+**.
2. Add each variable with the EXACT name and type your generator expects. For the hearthstone:

   | Variable      | Type                              |
   |---------------|-----------------------------------|
   | `PlayerLoc`   | Vector                            |
   | `BestDist`    | Real (double)                     |
   | `BestCampfire`| `PlaceableBase` (Object Reference)|
   | `HomeCampfire`| `PlaceableBase` (Object Reference)|

3. **Compile** once so the variables exist on the generated class.

If you paste before the variables exist, the Get/Set nodes paste as orphans and Compile complains
`Could not find a variable named X`.

---

## Step 3 - Generate + paste the graph (T3D)

1. Run the generator (plain Python, no Dev Kit needed):
   `python examples/hearthstone/generators/mk_hearthstone_v14.py` -> writes `hearth_bind_v14.txt`.
2. Load it to the clipboard:
   `Get-Content -Raw .\hearth_bind_v14.txt | Set-Clipboard`
3. In the BP EventGraph: **Ctrl+A -> Delete** the old nodes, then **Ctrl+V**.

---

## Step 4 - Fix the pins T3D could not carry ("object update")

These are the manual touch-ups after every paste.

### Set the campfire class on `Get All Actors Of Class`

This is the key "update of object" step. The node `GETALL` ("Get All Actors Of Class") needs its
**Actor Class** drop-down set to the campfire Blueprint so the scan finds campfires:

1. Click the `Get All Actors Of Class` node.
2. On its **Actor Class** pin, open the class dropdown and pick
   **`BP_PL_Crafting_CampFire`**
   (full path `/Game/Systems/Building/Placeables/BP_PL_Crafting_CampFire.BP_PL_Crafting_CampFire_C`).

The generator bakes this default into the T3D (`DefaultObject=...BP_PL_Crafting_CampFire_C`), but
Unreal sometimes clears a class-default pin on paste, so always confirm it is set. If it is blank,
the loop iterates zero actors and nothing happens.

### Point the crouch read at the player

`ISCROUCH` ("Is Crouched", a Get of `ACharacter.bIsCrouched` with a target pin) must have its
**Target** wired to the event's `ownerPlayer`. If it shows unresolved, drag from the event's
`ownerPlayer` output onto the node's target pin.

### Verify the ForEach macro

Confirm the `For Each Loop` has its **Exec**, **Loop Body**, **Completed**, and **Array** pins
connected as in the generator's `link(...)` calls.

### Compile

Compile. Fix any remaining red pin (the message names it). Then **Save**, and **close the editor**
before cooking (the cook needs exclusive file locks).

---

## Step 5 - Register the asset to cook

Every `Local/` Blueprint and every `Content/` overlay must be listed in
`<DevKit>\UE4\Content\Mods\<ModName>\Local\CookInfo.ini`:

```
[/CookInfo]
FilesToCook=Mods/<ModName>/Local/BP_BBT_Hearthstone.uasset
FilesToCook=Mods/<ModName>/Content/Items/ItemTable.uasset
FilesToCook=Mods/<ModName>/Content/Items/Recipes/RecipesTable.uasset
FilesToCook=Mods/<ModName>/Content/Items/Feats/FeatTable.uasset
```

If a `Local/` asset is missing here, the pak omits its class and the mod fails to mount.

Then cook + deploy (see the repo README).

---

## Iteration loop (the practical rhythm)

```
edit generator.py  ->  python generator.py  ->  Set-Clipboard  ->  Ctrl+A/Del/Ctrl+V in BP
   ->  fix GETALL class + crouch target + ForEach  ->  Compile  ->  Save  ->  close editor
   ->  cook.ps1  ->  deploy-mod.ps1  ->  restart client  ->  test in-game
```

Keep a diagnostic toast (or `PrintString`) on the event entry while iterating so you can SEE the
event fire; strip it in a final clean pass once behaviour is proven. (We learned this the hard
way: an unwired `Cast` CastFailed pin can make a graph die silently with no feedback at all.)
