# Blosm

Use for importing OpenStreetMap buildings, roads and water, real terrain and Google Photorealistic 3D Tiles into Blender for a bounded area, then simplifying the result into a mesh for a game or film.

> #156 · World building and environments · Source Q (world building, V16) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/vvoovv/blosm)
- Verified 2026-11-30 against default branch `info` at [`4fe4e40e3d64`](https://github.com/vvoovv/blosm/commit/4fe4e40e3d6494222cd17f771aff08f64c8b9fe0).
- GitHub reports archive state **false** and a repository push at `2026-11-27T19:54:24Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/vvoovv/blosm/blob/4fe4e40e3d6494222cd17f771aff08f64c8b9fe0/README.md)
- [4fe4e40e3d6494222cd17f771aff08f64c8b9fe0](https://github.com/vvoovv/blosm/tree/4fe4e40e3d6494222cd17f771aff08f64c8b9fe0)

## Runtime, hardware and setup

- **Type** Blender add-on (geographic importer). Primary language Python.
- **Platforms** Any platform that runs Blender 4.5 or newer.
- **Runtime** Blender 4.5.0 or newer (blender_manifest.toml on the release branch, add-on version 2.8.2, SPDX GPL-3.0-or-later). The manifest declares network, file and clipboard permissions. The source is on the release branch (07d6963ca81790465167fa07c2f0afe53e0b7550 when read); the pinned default branch info holds only a README.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Add-on preferences hold a data directory (required for every OSM import), the OSM server (overpass-api.de, private.coffee or VK Maps), a Google Maps API key for direct Google 3D Tiles or a Cesium ion token for the ion route, and ArcGIS and Mapbox tokens for imagery. The scene origin is stored as scene lat and lon and imports use a transverse Mercator projection centered there.
- **Credentials and services** Optional per source: Google Maps API key, Cesium ion token (asset 2275207, assets:read), ArcGIS and Mapbox tokens. The ion token and Google key are visible text in add-on preferences; credentials resolved for an import stay in memory only.

| Hardware | Documented value |
| --- | --- |
| GPU | unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | No hardware requirements are stated. Large imports and many 3D Tiles are limited by Blender memory; the downloader caps a transport at 256 MiB by default (downloads/README.md on the release branch). |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Per the README, download the base version (free to download, optional payment) or the Pro version (paid) from the Gumroad pages. From source, build the Blender extension from the release branch and install the ZIP with Preferences, Get Extensions, Install from Disk.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A bounding box or area of interest (coordinates can be pasted from the clipboard), OpenStreetMap data, downloaded or a local file, GPX tracks, Terrain at about 30 m resolution, Google Photorealistic 3D Tiles through a Google key or a Cesium ion token, ArcGIS or Mapbox imagery (Pro: satellite imagery on terrain) |
| Output | Blender objects: buildings from footprints with height or floors, roads and paths as curves with a profile, water and forests as polygons, terrain mesh, 3D Tiles meshes, Pro: textured buildings, forests and single trees, baked tile textures, A persistent copyright and credits list saved in the .blend |
| Primary | Geodata and terrain, 3D authoring |
| Supporting | Architecture, Procedural geometry, Interchange |

Skip when you need a redistributable world: Google 3D Tiles and OSM carry provider terms that survive the add-on's GPL, and Google's Map Tiles policy as read bars storing and deriving geometry from its tiles. Consider [blendergis](blendergis.md). Complementary tools include [blender](blender.md), [gltf-blender-io](gltf-blender-io.md), [ez-tree](ez-tree.md).

Imports land in Blender around a stored lat and lon origin; keep that pair with the .blend because it is the only georeference. Google 3D Tiles are imported through Blender's glTF importer with a geographic offset and are meant for visualization: see the geodata guide before exporting or caching them. Documentation pinned to the release branch (07d6963...) is cited in this record's evidence, not in documentation_sources, because only the default branch SHA is the fixed inspected commit.

- Skip when you cannot run Blender 4.5 or newer.
- Skip for an invented world: it imports real places; there is no procedural placement of fictional terrain.
- Skip when you expect code in the default branch: it holds only a README, and the source is on the release branch.

## Craft notes

- Choose the extent first: 3D Tiles import has area and detail settings plus progressive and joining modes, and a single active import. Start with a few hundred meters and look at the result before widening.
- Buildings use OSM height or floor counts and many roof shapes, and sit on a terrain if one is imported first. Without a terrain they land at height zero.
- Copyright for Google tiles is gathered per import collection and shown in a Copyright panel; it survives save, undo and cancelled imports, so keep it in any credits you ship.

## Examples

1. **Independent** Import the OSM buildings and roads of a 500 m square around a chosen point over its terrain, and render a still.
2. **Combined** Proposed handoff: import a small extent, record the scene lat and lon, simplify and join the meshes, then export a GLB through Blender and check scale and seams with kit/terrainkit and kit/meshgate.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. A Blender 4.5+ add-on that needs network services and possibly a paid build; not installed or run here.

## Security, privacy and licensing

- The add-on makes network requests to OSM servers, Google 3D Tiles or Cesium ion, and ArcGIS and Mapbox tile servers; the manifest declares network, files and clipboard permissions. Downloads respect Blender's Allow Online Access setting.
- overlay/mapbox.py builds an http tile URL with the access token in the query string.
- Custom setup scripts are loaded as Python modules (util/setup_script.py), so a setup script from someone else runs with Blender's rights.
- Install the ZIP only from the author's page or a build you made from the release branch.
- Area of interest coordinates, and any key or token you configure, are sent to the selected services. Use project-scoped keys.
- Google tile copyright strings are stored in the .blend, so a shared file carries the place and credits.

**Software license** GPL-3.0-or-later on the release branch (blender_manifest.toml; LICENSE is GPLv3). The pinned default branch has no license file: its README says the source is under GPL, and that Pro customers also get the source under GPL..

**Commercial use** The add-on is GPL; the data you import is not. OpenStreetMap, Google 3D Tiles and imagery providers each have their own terms, which survive the add-on's license; see docs/world-building/geodata-and-terrain.md. Base and Pro differ: Pro adds textured buildings, forests and trees, texture baking and satellite imagery on terrain (README). The base version is free to download with optional payment.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| readme_branch | "Source code is in the branch 'release'." (GitHub description) |
| default_branch_tree | The pinned tree holds one file, README.md (3826 bytes). |
| release_manifest | release 07d6963: blender_version_min = "4.5.0", license = ["SPDX:GPL-3.0-or-later"], version 2.8.2 (blender_manifest.toml) |
| release_attribution | release 07d6963: threed_tiles/doc/Attribution.md describes a persistent attribution registry |
| release_ion | release 07d6963: threed_tiles/doc/CesiumIon.md names Cesium ion asset 2275207 |
| terrain | "real world terrain data with resolution about 30 meter" (README.md) |
| pro | "Import of forests and single trees as 3D objects" is listed under Pro (README.md) |
