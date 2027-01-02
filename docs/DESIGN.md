# Local Terrain design

Nothing here is tested in game yet. `data/regions.json` is the machine-readable region list.

## Regions

| Province | Region | Rock | Surface | Color |
|---|---|---|---|---|
| Western Orogenic Belt | Karth River Canyonlands | sedimentary | sharp horizontal strata, stepped | layered tan and brown |
| Western Orogenic Belt | Druadach Karst Highlands | limestone | wind-scoured, pitted, solution grooves | white-grey |
| Western Orogenic Belt | Reach Foothill Badlands | shale and sandstone | flaking ledges, scree | dry brown and rust |
| Central Metamorphic Shield & Basin | Whiterun Glaciofluvial Plain | metamorphic | rounded, ice-smoothed, foliated | mid grey-brown |
| Central Metamorphic Shield & Basin | Redoran-Border Escarpment | metamorphic | dark, fractured, upthrust blocks | dark grey |
| Southern Thrust Belt & Highland Massif | Ilinalta Glaciated Basin | glacial till and bedrock | low, rounded, water-worn | damp grey, green tint |
| Southern Thrust Belt & Highland Massif | Jerall Alluvial Piedmont | granite | rounded boulders, moss cover | grey granite, green moss |
| Southern Thrust Belt & Highland Massif | Throat of the World Alpine Nunatak | crystalline | frost-shattered, knife-edged, vertical | cold pale grey |
| Eastern Rift Valley | Rift Graben Floor | sediment over bedrock | worn low outcrops | dark, organic-stained |
| Eastern Rift Valley | Velothi Fault-Scarp Wall | faulted bedrock | vertical fault facets, talus | grey with strong mineral stains |
| Eastmarch Geothermal Province | Aalto Travertine Terraces | travertine and sinter | stepped rims, rippled flowstone | white and ochre |
| Eastmarch Geothermal Province | Yorgrim Basalt Badlands | basalt | cooled lava, vesicles, columns | near black, sulfur yellow crust |
| Northern Glaciated Coast & Karst Lowlands | Haafingar Wave-Cut Arch & Sea Stacks | limestone | undercut, wave-worn, pitted | pale grey, dark tide line |
| Northern Glaciated Coast & Karst Lowlands | Hjaalmarch Estuarine Delta | silt-coated rock | soft, low, waterlogged | dark, peat-stained |
| Northern Glaciated Coast & Karst Lowlands | Winterhold Sea-Cliff & Pack-Ice Shelf | cliff bedrock and ice | collapsing vertical faces, ice glaze | blue-grey |
| Northern Glaciated Coast & Karst Lowlands | Pale Moraine Snowfields | glacial till and erratics | ice-scratched mixed boulders, gravel ridges | mixed grey, frost-dusted |
| Northern Glaciated Coast & Karst Lowlands | Dawnstar Ore-Belt Headland | mineralized schist | thin folded layers, quartz veins, wave-worn base | dark grey, iron rust streaks, silvery veins |
| Solstheim Volcanic Arc | Solstheim Ashfall Lowlands | volcanic tuff | soft, wind-carved, ash packed in cracks | charcoal and warm ash grey |
| Solstheim Volcanic Arc | Moesring Glaciated Range | andesite | blocky joints, ice-plucked faces | blue-black with rime ice |
| Forgotten Vale Enclave | Forgotten Vale Glacial Trough | banded gneiss | ice-polished walls, wavy bands, meltwater grooves | pale grey and white bands, blue cast |

Solstheim and the Forgotten Vale are separate worldspaces. They blend within themselves, not into mainland regions.

## Scope

Textures and parallax only (decided 2026-12-26). Parallax adds surface depth (strata, cracks, terrace rims). It does not change an object's outline, so new arches, spires or sea stacks would need new meshes.

## Blending between regions

1. **Weight map.** Every point in the world gets a weight for each nearby region. Weights change gradually across a wide band and always add up to 1.
2. **Natural borders.** Borders follow rivers, ridgelines and valley floors, with noise so they never run along cell edges.
3. **Rock and mountain objects.** The target is a per-pixel blend in the shader: an object in a band samples both regions' materials, mixed by the weight map at that pixel. Height maps decide which material shows first, so one rock appears to break through the other. This needs custom Open Shaders code and is unproven.
4. **Fallback without the shader.** Objects in a band are assigned to either region at random, with odds set by the weight map. Softer than a hard border, but each object is still one material.
5. **Ground.** Skyrim's landscape already blends texture layers. It is only touched if ground textures join the scope.
6. **Distance.** LOD textures use the same weight map.

## Region map

`tools/map/build_regions.py` builds it from the game's own land: ground heights in the LAND records (Skyrim.esm and the DLC masters) and each cell's max-height grid in `Occlusion.esp` (DynDOLOD output, mountains included). Those files are never stored in this repo.

- Borders are geologic. They come from elevation, slope, relief and river drainage, not holds or place names. The terrain itself is not changed.
- Each region has hand-placed cores on its landforms. Borders between cores settle on ridges, gorges, cliff bases and breaks in slope.
- Blend width is set border by border, from how sharp the ground is there and how the two rocks meet (fault, river cut, mountain foot, mineral crust, loose cover). It runs from 35 to 290 m and varies along each border. On stepped borders it sits downhill.
- `data/map/borders.json`: every border with its contact type, length, slope, step height and blend width (narrow, typical, wide).
- `data/map/<world>_index.png`: region ids of the four strongest regions per pixel, 255 = none. Read with point sampling. Ids follow `map.json`.
- `data/map/<world>_weight.png`: their weights, always summing to 255. 8 pixels per cell, north up.
- `data/map/cells.csv`: region mix per cell, for assigning objects in the plugin.
- `viewer/`: 3D map. Run `build_regions.py --viewer DIR`, then `export_viewer.py DIR`. `pack_preview.py OUT_DIR three.min.js` packs it into one offline HTML file plus a flat picture.

## Stone

`tools/build_textures.py` downloads one scan per region and grades it (tone ramp plus stain, moss, frost, vein and bedding layers). No two regions share a scan. Output per region: color, normal with gloss, height, all 8K.

`tools/pack_stone_preview.py` wraps the stone on Skyrim's own mountain meshes, at the game's own texture scale, in an offline 3D page (`stone/index.html`). It reads the meshes from your own `Skyrim - Meshes1.bsa`. Its output contains Bethesda geometry, so it is never committed or uploaded.

Known limit: the mountain meshes turn the texture to follow each face. Level bedding (Karth, Forgotten Vale) runs level on steep walls but tilts on slopes and some faces.

## In game

- The SKSE plugin (`src/`) swaps the stone on each mountain, cliff and rock as it loads, by position on the region map. No placed objects are edited.
- Depth uses complex material: a black mask with height in alpha (`<region>_m.dds`, 4K). Plain parallax shares a texture slot with Skyrim's projected snow and would strip the snow texture.
- **Blend shader** (`aetherius/`): for Mundus Creations, Aetherius (formerly LTBL) only, installed only with Local Terrain. `LocalTerrain.hlsli` holds the blend. `tools/patch_aetherius.py` adds the calls to Aetherius's own `Lighting.hlsl`. Aetherius is not changed. When Aetherius changes that file, rerun the script; the `shader` workflow fails until the two match, and compiles every variant.
- The plugin finds up to three regions each object reaches into and writes them into the material's envmap scale. The shader reads the region map per pixel, adds outcrop noise seeded per region (so neighbouring objects agree), and lets high rock win over low rock.
- Without the patched shader, blending turns off by itself and each object keeps one stone, picked by odds in blend zones.
- `tools/package.py` builds the installer (`fomod/`), which installs the shader only when Aetherius is chosen.

## Underground

- Each cave takes the region above its exterior entrance, looked up through its load door.
- Caves with entrances in two regions blend between them.
- Blackreach is split by the region above each part, with the same blending. Its limestone chamber look stays as the base.

## Build order

1. Region weight map from the game's cell and height data. Done.
2. Prototype: Aalto Travertine Terraces next to Yorgrim Basalt Badlands. White against near black is the hardest blend in the list.
3. LOD for the prototype.
4. Remaining regions, then underground.
