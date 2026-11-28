# Import the RTS map into Roblox Studio

Everything in this folder came from `blender/main_island_v2.blend`.
The map was built in Blender. Studio is only used to import it and run the setup scripts.

## 1. Import the meshes
1. Open your place in Roblox Studio.
2. **Home → Import 3D**, choose `MainIsland.fbx`.
   - Keep **Anchored** on.
   - The palette texture is embedded in the FBX.
3. Insert it. Rename the model in the Explorer to **`MainIsland`**, directly under `Workspace`.
4. Do the same with `PlayerIslands.fbx` and name it **`PlayerIslands`**.

You don't need to line the models up or fix their scale by hand. Each FBX has three small `ALIGN_*` marker cubes. The setup script uses them to move the models to the origin, correct the scale and fix the axes.

## 2. Add the data and scripts
In the Explorer:

| File | Create as | Parent |
|---|---|---|
| folder | **Folder** named `RTSData` | ReplicatedStorage |
| `data/WarFXData.lua` | ModuleScript `WarFXData` | ReplicatedStorage.RTSData |
| `data/NavBlockersData.lua` | ModuleScript `NavBlockersData` | ReplicatedStorage.RTSData |
| `data/NavGridData.lua` | ModuleScript `NavGridData` | ReplicatedStorage.RTSData |
| `data/IslandsData.lua` | ModuleScript `IslandsData` | ReplicatedStorage.RTSData |
| `scripts/NavGrid.lua` | ModuleScript `NavGrid` | ReplicatedStorage.RTSData |
| `scripts/RTSWorldSetup.server.lua` | Script `RTSWorldSetup` | ServerScriptService |
| `scripts/IslandOwnership.server.lua` | Script `IslandOwnership` | ServerScriptService |
| `scripts/WarFX.server.lua` | Script `WarFX` | ServerScriptService |
| `scripts/WarFXFlicker.client.lua` | LocalScript `WarFXFlicker` | StarterPlayer → StarterPlayerScripts |

To fill each script, paste the file's whole content.

## 3. Press Play
In the Output window you should see:
- `MainIsland aligned …`
- `PlayerIslands aligned …`
- `TroopNavigation: 763 troop-only blockers`
- `WarFX: 80 fires, 30 smoke plumes`
- `<you> owns island P1`

## What each system does
- **Player collision:** buildings, rubble, vehicles, props, smoke and fire have no collision for players. Only the island ground and the harbour piers are solid, so you can walk anywhere, including through buildings.
- **Troop collision:** `Workspace.TroopNavigation` holds 763 invisible boxes covering buildings, wrecks, craters, barricades, blocked streets and the collapsed bridge. They're in the `TroopBlockers` collision group, which collides **only** with the `Troops` group. To use it for future units, set every part of a unit to `CollisionGroup = "Troops"`.
- **Troop pathfinding:** `NavGrid.FindPath(fromPos, toPos)` runs A* on the 1-stud cost grid exported from Blender.
  - Roads are cheapest, rubble is slow, water and obstacles are blocked.
  - Units route around blocked streets and over the intact bridges.
- **Live effects:** fire, embers, light smoke and heavy black smoke all use ParticleEmitters with Roblox's built-in textures, so there's nothing to upload. Fire lights flicker on each client.
- **Islands:**
  - Each joining player gets a free island (P1 to P8), spawns on its HQ pad, and the island is freed when they leave.
  - Build requests go through `ReplicatedStorage.RTSRemotes.RequestBuild` and are validated on the server: you can only build inside your own island's build zone.
- **Water and atmosphere:** Terrain water fills the sea at Y = 0, plus a war-haze atmosphere and colour grade.

## If something looks wrong
- **The map floats or is huge or tiny:** check that the `ALIGN_*` cubes were imported (Explorer search for `ALIGN`). The setup script prints the marker distance it measured.
- **The texture is missing (everything grey):** re-import with the textures option enabled, or set each MeshPart's `TextureID` to the uploaded `palette.png`.
