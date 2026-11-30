# TouchTerrain

Use for turning a DEM (a local GeoTIFF or an Earth Engine download) into scaled, tiled STL or OBJ terrain models with a declared base thickness, vertical scale and a processing log for 3D printing.

> #158 · World building and environments · Source Q (world building, V16) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/ChHarding/TouchTerrain_for_CAGEO)
- Verified 2026-11-30 against default branch `main` at [`cf97353eca64`](https://github.com/ChHarding/TouchTerrain_for_CAGEO/commit/cf97353eca649cae8862c50830940f28dccec504).
- GitHub reports archive state **false** and a repository push at `2026-11-11T20:50:14Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [ReadMe.md](https://github.com/ChHarding/TouchTerrain_for_CAGEO/blob/cf97353eca649cae8862c50830940f28dccec504/ReadMe.md)
- [requirements.txt](https://github.com/ChHarding/TouchTerrain_for_CAGEO/blob/cf97353eca649cae8862c50830940f28dccec504/requirements.txt)
- [setup.py](https://github.com/ChHarding/TouchTerrain_for_CAGEO/blob/cf97353eca649cae8862c50830940f28dccec504/setup.py)
- [EarthEngine_authentication_guide.md](https://github.com/ChHarding/TouchTerrain_for_CAGEO/blob/cf97353eca649cae8862c50830940f28dccec504/EarthEngine_authentication_guide.md)
- [LICENSE](https://github.com/ChHarding/TouchTerrain_for_CAGEO/blob/cf97353eca649cae8862c50830940f28dccec504/LICENSE)

## Runtime, hardware and setup

- **Type** Python library, notebooks and web app (DEM to printable terrain). Primary language Python.
- **Platforms** Windows, Linux, macOS, Colab and Binder notebooks, Docker image.
- **Runtime** Python 3.8 or newer (setup.py), GDAL 3.2.1 to 3.9.3 (requirements.txt; the file notes it is hard to install on Windows), earthengine-api, numpy, scipy, Pillow, Flask and others. Earth Engine data needs a Google account and authentication; a local DEM does not. Version 3.6 at the pinned commit.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** A JSON or Python dict: DEM_name, bllat, bllon, trlat, trlon, importedDEM (local file), tilewidth (mm) or tilewidth_scale, ntilesx, ntilesy, printres (mm, nozzle size), basethick (mm), zscale, fileformat (STLb, STLa, obj, GeoTiff), projection (EPSG), use_geo_coords, fill_holes, ignore_leq, no_bottom, clean_diags, smooth_borders, tile_centered.
- **Credentials and services** A Google Earth Engine account and authentication for online DEMs; none for a local DEM. The authentication guide says the author is unsure whether non-research use is allowed.

| Hardware | Documented value |
| --- | --- |
| GPU | unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | No GPU use. Processing is CPU with a cell limit; the web app has a server quota, and standalone mode avoids it. Earth Engine limits requests to about 10 megapixels. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install from setup.py or requirements.txt (GDAL is hard to build), or use the author's Docker image or the Colab notebook. Run: python TouchTerrain_standalone.py config.json
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A local GDAL-readable raster (importedDEM), A lat and lon extent for an Earth Engine DEM, An optional KML or GeoJSON polygon mask, Optional GPX tracks and mask images |
| Output | A zip with one STL (binary or ASCII) or OBJ file per tile, A GeoTIFF of the raster used (all formats), or GeoTIFF only, A log file with the processing steps |
| Primary | Geodata and terrain, Procedural geometry |
| Supporting | Interchange, Mesh validation |

Skip for game or film terrain: it is print-oriented, produces tiled solids with a base and flat bottom, and has no LOD or runtime terrain format. Consider the existing project toolchain. Complementary tools include [blendergis](blendergis.md), [openscad](openscad.md), [blender](blender.md).

x and y are millimeters on the build plate by default; use_geo_coords 'UTM' gives meter UTM coordinates and 'centered' puts the UTM origin at the center for use with BlenderGIS. STL and OBJ carry no units or CRS, so keep the JSON config and the log beside the mesh. zscale is vertical exaggeration versus horizontal units.

- Skip when you cannot install GDAL or use the Docker or Colab route.
- Skip when you need a guarantee of watertight output: the README names clean_diags to remove cases that give non-manifold edges and claims no watertight result, so check in a slicer.

## Craft notes

- printres is meters per cell in print terms: set it near the nozzle width (about 0.4 mm). With tilewidth 80 mm and printres 0.4 you get about 200 cells across, so source DEM resolution below that is wasted.
- basethick counts down from the lowest elevation of the whole model, and min_elev, zscale, sqrt and the lower_leq options reshape heights. Declare zscale next to any picture or print, because exaggeration changes how a mountain reads.
- With tile_centered false, tiles share one coordinate frame and fit together in a viewer; true centers each tile for printing alone. NoData cells in a local DEM are left out, giving organic outlines; smooth_borders trims them but should be false when areas are printed side by side.

## Examples

1. **Independent** Take a local GeoTIFF of a valley, set an 80 mm tile width, 0.4 mm printres, 1 mm base and zscale 1.5, and write binary STL tiles with the log.
2. **Combined** Proposed handoff: run a local DEM through TouchTerrain with a declared zscale, then check dimensions, base, watertightness and tile joins with kit/meshgate and a slicer before any print.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs GDAL and, for online DEMs, an Earth Engine account; not run here.

## Security, privacy and licensing

- Earth Engine mode sends your extent to Google services and stores authentication tokens locally. The author's guide has you create a cloud project and grant read access.
- The server version runs a Flask app and downloads zips; do not expose it without review. polyURL fetches a KML from a public URL you give.
- Online DEM requests send the bounding box to Earth Engine; local DEM mode keeps data local. The hosted web app at touchterrain.org is a third-party server.

**Software license** GPL-3.0 (the LICENSE file is a two-line statement that the project falls under GPL v3, without the full text or an 'or later' clause)..

**Commercial use** The code is GPL-3.0. Earth Engine is a separate service: Google's terms as read on 2026-11-30 limit use to non-commercial or government research unless you pay under commercial terms, and third-party dataset licenses can add conditions. The author's guide says only that he thinks Earth Engine access works for private and research use. Models made from a local DEM follow that DEM's license.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "converts digital elevation data into digital model files (STL or OBJ) suitable for 3D printing" (ReadMe.md) |
| local_dem | importedDEM "is used as DEM" and Earth Engine is not needed for local rasters (ReadMe.md) |
| formats | fileformat: obj, STLa, STLb, GeoTiff (ReadMe.md) |
| units | "x/y coordinates are in mm and refer to the buildplate" (ReadMe.md use_geo_coords) |
| manifold | clean_diags removes cases "that lead to nonmanifold models" (ReadMe.md) |
| license | "This project falls under GPL (v3) license rules." (LICENSE) |
