# BlenderGIS

Use for importing shapefiles, GeoTIFF DEMs, rasters and OSM data into Blender with a declared CRS and scene origin, building terrain from a DEM, and placing objects on it.

> #157 · World building and environments · Source Q (world building, V16) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/domlysz/BlenderGIS)
- Verified 2026-11-30 against default branch `master` at [`2add45ffec54`](https://github.com/domlysz/BlenderGIS/commit/2add45ffec547f419cc77563a7fe976fd6c8f0c4).
- GitHub reports archive state **false** and a repository push at `2025-12-20T18:19:10Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/domlysz/BlenderGIS/blob/2add45ffec547f419cc77563a7fe976fd6c8f0c4/README.md)
- [__init__.py](https://github.com/domlysz/BlenderGIS/blob/2add45ffec547f419cc77563a7fe976fd6c8f0c4/__init__.py)
- [prefs.py](https://github.com/domlysz/BlenderGIS/blob/2add45ffec547f419cc77563a7fe976fd6c8f0c4/prefs.py)
- [io_get_dem.py](https://github.com/domlysz/BlenderGIS/blob/2add45ffec547f419cc77563a7fe976fd6c8f0c4/operators/io_get_dem.py)
- [geoscene.py](https://github.com/domlysz/BlenderGIS/blob/2add45ffec547f419cc77563a7fe976fd6c8f0c4/geoscene.py)

## Runtime, hardware and setup

- **Type** Blender add-on (GIS bridge). Primary language Python.
- **Platforms** Any platform that runs a supported Blender.
- **Runtime** Blender 2.83 or newer; __init__.py raises an error on Blender major versions above 5 (add-on version 2.2.14, release tag 2215). The add-on writes a rotating log to ~/.bgis/bgis.log. Optional services: OpenTopography (API key), GMRT, Overpass servers and web map tile services.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Preferences hold the OpenTopography API key, a MapTiler key, the DEM server (OpenTopography SRTM 30 m or 90 m, or GMRT), the Overpass server and predefined CRS entries. The scene stores CRS, origin in CRS units and a scale denominator (geoscene.py).
- **Credentials and services** An OpenTopography API key (free after registering) for its DEM service; a MapTiler key for MapTiler maps. SRTM and GMRT choices need none stated.

| Hardware | Documented value |
| --- | --- |
| GPU | unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | No hardware requirements are stated. DEM import has a Step setting and a 'raw' per-pixel mode the UI warns is slow. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Install the add-on ZIP in Blender's preferences (see the wiki Quick start the README links). Not installed here.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Shapefile, GeoTIFF and other GDAL rasters, ASC grids, OSM XML, A bounding box taken from the view or the scene, Web map tiles and SRTM, GMRT or OpenTopography DEM downloads, Geotagged photos for camera setup |
| Output | Blender meshes from DEMs (displacement, per-pixel mesh or a point-cloud style raw build), vector layers, OSM buildings and roads, Delaunay terrain, Georeferenced scene properties, Shapefile export |
| Primary | Geodata and terrain, 3D authoring |
| Supporting | Spatial reconstruction, Interchange, Procedural geometry |

Skip when your Blender is newer than major version 5: the add-on refuses to load there. Consider [blosm](blosm.md). Complementary tools include [blender](blender.md), [touchterrain](touchterrain.md), [gltf-blender-io](gltf-blender-io.md).

The scene origin and CRS are the contract. DEFAULT_CRS tells you EPSG:4326 is not for use as a scene CRS, and EPSG:3857 has high distortions and is not for precision modeling, so pick a local projected metric CRS such as a UTM zone. TouchTerrain's use_geo_coords centered option is documented as working together with BlenderGIS.

- Skip for a final shipped terrain without checking: DEM import is displacement of a mesh, and heights depend on the grid, the Subsurf setting and nodata filling.
- Skip when you need data beyond SRTM coverage from the default DEM servers: the SRTM options stop at 60 degrees north and 56 degrees south.
- Skip when you cannot send area coordinates to third-party services.

## Craft notes

- Set the scene CRS to a local projected metric CRS before any import. The preferences label EPSG:4326 'DO NOT USE AS SCENE CRS', and degrees are not meters.
- The default DEM servers are SRTM through OpenTopography and GMRT; SRTM is refused above 60 degrees north and below 56 degrees south, and OpenTopography needs a key since 2022 (README).
- Import DEM as displacement for a clean grid, or raw mode for exact pixel heights on small areas; enable Fill nodata for DEMs with holes, and use Step to thin large rasters.

## Examples

1. **Independent** Set a UTM scene CRS, fetch a 3 km SRTM tile around a peak, build a terrain mesh and drop a few objects onto it.
2. **Combined** Proposed handoff: build the terrain here, record the CRS and origin, export tiles through Blender's glTF exporter, and check seam heights and units with kit/terrainkit before the runtime loads them.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs Blender, an OpenTopography key and live services; not run here.

## Security, privacy and licensing

- Makes HTTP requests to OpenTopography (API key in the URL), GMRT (plain http), Overpass servers and web map tile servers.
- The basemap definitions include Google and Bing tile URLs with a referer header set to the provider's site; treat them as a provider-terms risk, not a feature to rely on.
- Writes a log file under your home directory and replaces sys.excepthook globally (__init__.py).
- Bounding boxes of your area go to the DEM, OSM and tile services you choose. The OpenTopography key travels in the request URL and appears in debug logs.

**Software license** GPL-3.0 (LICENSE is GPLv3; __init__.py headers say version 3 or any later version)..

**Commercial use** The add-on is GPL. DEM, imagery and OSM data have separate terms. The built-in basemap list includes Google, Bing, Esri and OSM tile URLs; using those tiles is governed by each provider, not by this license.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| blender | 'blender': (2, 83, 0) and a version check that rejects major version above 5 (__init__.py) |
| api_key | "the OpenTopography web service requires an API key" (README.md) |
| crs_warning | 'DO NOT USE AS SCENE CRS' for EPSG:4326 (prefs.py DEFAULT_CRS) |
| srtm_limits | "SRTM is not available beyond 60 degrees north" (operators/io_get_dem.py) |
| dem_modes | importMode items include 'DEM as displacement texture' and 'DEM raw data build [slow]' (operators/io_import_georaster.py) |
| license | GNU GENERAL PUBLIC LICENSE Version 3 (LICENSE) |
