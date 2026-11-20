# Worked example: a craftable Hearthstone (bind home / recall)

This is the full, real build that motivated KismetForge: a Pippi-style "hearthstone" recall item,
built with the T3D-paste technique plus three DataTable overlays. It is the reference for "how do
I build a logic mod end to end".

**What the player gets**
- Crafts a **Hearthstone** in their own inventory (no bench, no feat to unlock) from **5x Stone**.
- **Crouch + Use** next to one of their own campfires -> binds that campfire as **Home**.
- **Use while standing** anywhere (even at base) -> **recalls** to Home after a 5s cast.
- **120s cooldown** on every use (native, can't be dodged by carrying spares).
- Sensible messages when there is no home / no campfire near.

## The five pieces

| Piece | File | What it does | Headless? |
|---|---|---|---|
| 1. The item | `data/hearthstone_item_row.csv` + an ItemTable overlay | Defines item id 50001, `ItemClass = BP_BBT_Hearthstone`, non-stacking, icon. | Yes (data) |
| 2. The logic | `generators/mk_hearthstone_v14.py` -> T3D paste | `OnUseItem` graph: scan owned campfires, crouch=set / stand=recall, 5s cast. | No (paste) |
| 3. The recipe | `data/add_recipe.py` | RecipesTable overlay: craft 50001 from 5x Stone (10001), inventory craft (`CraftingStations=0`). | Yes (data) |
| 4. Known at start | `data/add_starting_feat_recipe.py` | FeatTable + FeatTreeTable overlay: add the recipe to the level-1 `GiveOnSpawn` Survivalist feat. | Yes (data) |
| 5. The cooldown | `data/set_item_cooldown.py` | ItemTable overlay: set item `ReuseTime = 120` (native per-player cooldown). | Yes (data) |

The `probes/` scripts are how each fact above was discovered headlessly **before** writing the
edit (the IDs, the column layout, the right field). Always probe, then edit.

## The hard-won facts (so you don't re-discover them)

- **Inventory-craftable** is `CraftingStations = 0` (NOT an empty list - there are zero
  empty-list rows in the table). `+ ThrallRecipeFeatRequirement=0 + IsRecipeEnabled=True`.
- **A recipe row key is independent of the item id.** Recipe key `50001` was already taken by a
  vanilla recipe; we used key `500001` and linked to the item via `Result1ID=50001`.
- **A craftable recipe is NOT auto-known.** Player recipe knowledge comes from **feats**. The
  level-1 `Survivalist` feat (row `1`, `GiveOnSpawn=True`) teaches the starter recipes; add your
  recipe key to its `RewardRecipe` list. Two tables carry it in this build
  (`FeatTable` unquoted ints, `FeatTreeTable` quoted strings) - edit both to be safe.
- **Persistence without SaveGame:** home is stored as the campfire's **buildable name** ("Home")
  via `SetBuildableName` / `GetBuildableName` / `ResetBuildableName` on `PlaceableBase`, scoped to
  the player with `IsOwner`. This survives server restart; Blueprint item-instance variables do
  NOT (they are runtime-only) - which is why the name trick is used.
- **Native cooldown** = the item's `ReuseTime` field (the consumable reuse cooldown; 514 base
  items use it). Per-player, per-item-type, game-enforced - a BP boolean cooldown would be
  per-instance and bypassable by crafting a second one.
- **Silent death bug:** a `Cast To ConanPlayerController` whose `Cast Failed` exec pin is left
  unwired makes the whole graph die with NO feedback if the cast ever fails. Either wire
  CastFailed or do the cast early behind a visible toast.
- **Crouch** as a set/recall modifier = `ACharacter.bIsCrouched` (BP "Is Crouched"), read off the
  event's `ownerPlayer`.

## Build order

```
# 0. Probe (headless, inside the Dev Kit editor) - learn IDs/columns
UnrealEditor-Cmd ConanSandbox.uproject -run=pythonscript -script=probes\recipe_probe.py ...

# 1. Create BP_BBT_Hearthstone (child of BPGameItemFood) + the 4 member vars   (GUI, once)
# 2. Generate + paste the logic graph
python generators\mk_hearthstone_v14.py
Get-Content -Raw hearth_bind_v14.txt | Set-Clipboard      # then Ctrl+V, fix pins, compile, save

# 3. Apply the data overlays (headless, inside the editor)
#    add the item row, the recipe, the starting-feat entry, the cooldown
UnrealEditor-Cmd ... -script=data\add_recipe.py
UnrealEditor-Cmd ... -script=data\add_starting_feat_recipe.py
UnrealEditor-Cmd ... -script=data\set_item_cooldown.py

# 4. List every asset in Local\CookInfo.ini, then cook + deploy
..\..\tools\cook.ps1   -ModName YourMod -DistDir ..\..\dist
..\..\tools\deploy-mod.ps1 -Pak ..\..\dist\YourMod.pak -ServerSsh myserver
```

> These scripts are the **actual** ones used to ship the mod, so they still reference the original
> mod name (`BraaibroodjieTweaks`), item id `50001`, and absolute `D:\MyDev\projects\conan-mod` paths.
> Treat them as a worked reference: change the mod name, IDs, ingredient, and paths for your own
> mod. The technique and the field semantics are what transfer.
