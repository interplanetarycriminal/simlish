# terrainkit

Elevation grids to metric heightfields, terrain tiles and printable solids, with the coordinate questions answered or refused. numpy, scipy and Pillow only.

**Stands in for:** the elevation half of [BlenderGIS](https://github.com/domlysz/BlenderGIS) and [Blosm](https://github.com/vvoovv/blosm) (GeoTIFF and grids to a local metric mesh) and the core of [TouchTerrain](https://github.com/ChHarding/TouchTerrain_for_CAGEO) (a scaled solid, cut to a printer bed). It does not do what those do beyond that: no downloads, no OpenTopography or Earth Engine, no imagery, no OSM buildings, roads or vectors, no Google 3D Tiles, no Blender user interface, no GPX paths, no two-color prints, no arbitrary projections.

![Seeded island: hillshade tinted by height, and its slope map](out/island.png)

## What it does

| Step | What happens |
| --- | --- |
| Read | ESRI ASCII (corner and center registration), CSV, npy, and GeoTIFF with its own reader: strips or tiles, none or deflate, predictors 1 to 3, both byte orders, 8 to 64 bit, BigTIFF headers, GDAL nodata, GeoKeys, pixel-is-area and pixel-is-point. LZW, JPEG, rotated and multi-band files are refused with the reason. |
| Decide the CRS | What the file says and what you declare must agree. Degrees declared as meters, meters declared as degrees and a degree grid passed as local meters are refused. If nobody says, the answer is UNKNOWN (exit 2), with a hint. The vertical unit and the vertical datum are never assumed. |
| Project | WGS84 geodetic, ECEF and local ENU; UTM both ways (Kruger series to n⁶, Norway and Svalbard zones, scale and convergence). Geographic grids are resampled onto metric posts in an ENU tangent frame or in UTM. Earth curvature is left out or included by choice, and the largest drop is recorded either way. |
| Keep the record | The sidecar holds CRS, datums, origin, source extent and spacing, frame, nodata record, vertical exaggeration, rights and the sha256 of the samples. |
| Nodata | `fail` (default), `hole` (no ground there) or `fill` (nearest, linear or constant), which lists every post it invented and how far its source was. |
| Tiles and LOD | Tiles share edge posts. Neighbors at different LOD are joined by stitching (the fine border collapses onto the coarse polyline, no T-junctions) or by skirts. Cracks are measured on the built meshes: gap, what a skirt leaves open, T-junctions. |
| Shade | Horn slope, hillshade from any sun. |
| Generate | Seeded hills, ridge or island: a pure function of position and seed from integer hashing, so tiles made apart meet exactly. |
| Print | A closed block in millimeters at a real scale: base, minimum thickness, even tiles for the bed, slots for loose joining keys, binary STL plus a JSON sidecar, because an STL has no units and no CRS. The written files are read back and checked. |

## Use

```sh
python terrainkit.py info dem.tif
python terrainkit.py convert dem.tif --out hf.npy --spacing 10 --vertical-datum EGM96 --license CC-BY-4.0 --attribution "..."
python terrainkit.py convert grid.asc --crs EPSG:32632 --vertical-unit m --vertical-datum EGM96 --nodata fill --fill-method linear --out hf.npy
python terrainkit.py generate --kind island --size 257x257 --spacing 1 --seed 21 --out hf.npy
python terrainkit.py shade hf.npy --out shade.png --slope slope.png
python terrainkit.py tiles hf.npy --cells 32 --lod 1,2,4 --join stitch --out tiles
python terrainkit.py print hf.npy --scale 5000 --bed 200x200 --base 4 --exaggeration 1.5 --out print
python terrainkit.py check-print print --name terrain
```

Exit codes: 0 pass, 1 fail, 2 needs review (a fact is unknown), 3 bad input. `--crs` takes `EPSG:4326`, `EPSG:326xx`, `EPSG:327xx` or `local-m`. CSV and npy need `--grid-spacing` and `--row-order`. Heightfields are south first, posts on the grid lines, cell diagonal southwest to northeast.

Print checks, per file: sidecar and hash, size, bed, watertight and winding (trimesh), volume against an exact column sum, vertical thickness read from the triangles, and meshgate's edge, winding, degeneracy, connectivity, self-intersection and solid gates. Between tiles: the two joint faces must match vertex for vertex within 0.005 mm.

## Test

```sh
python test.py
```

Result on 2026-11-30: **pass, 78 of 78 checks**. Windows 11, Python 3.14, numpy 2.5.1, scipy 1.17.1, trimesh 4.12.2. The machine was busy; the run took between one and four minutes.

| Checked against | Result |
| --- | --- |
| UTM forward, 8 points up to 5.6 degrees off the meridian, against complex-plane numeric integration (RK4 for the complex latitude, Gauss-Legendre for the arc) | 3.5e-8 m |
| UTM northing on the meridian against Gauss-Legendre arc length | 3.7e-9 m |
| UTM scale and convergence against finite differences | 1.6e-9, 6e-9 degrees |
| UTM inverse, 3,000 points | 4e-14 degrees |
| Control: the same comparison with the series cut after two terms | notices 7.8 mm |
| ECEF and back, 4,000 points; h = 0 on the ellipsoid; ENU axes against surface finite differences | 2e-14 degrees, 2e-9 m, 2e-10 |
| GeoTIFF: 10 layouts from the test's own writer, one from Pillow | bit exact |
| Geographic grid to ENU: 60 posts against an independent Newton solve on ECEF | 0.028 m worst (bilinear error of a 90 m grid included) |
| ENU against UTM for the same ground: grid distance = ENU distance x scale / (1 + h/R) | within 1e-5 |
| Crack between LOD 1 and 2, and 1 and 4 | equals the closed form; stitched 0 m and 0 T-junctions |
| Tilted plane print | 297,600.0 mm³, closed form 297,600.0 |
| Print defects (missing and flipped triangle, no sidecar, wrong unit, edited file, joint 0.3 mm off, joint shifted, top through the base, missing tile) | 9 of 9 caught |

Two findings worth keeping. Grid distance and ENU distance differ by the point scale and also by 1 + h/R: at 800 m altitude that is 0.126 m per kilometer, which looked like a bug until the test stated the identity. And collapsing every second border post with Python's `round` is uneven at halves; the stitched border still matches exactly because the map is monotone, and the test checks that no triangle folds.

## Limits

- WGS84 and WGS84 UTM only. No datum shifts, no geoid model: a vertical datum is recorded, not converted.
- Bilinear sampling. A coarse source stays coarse.
- `local-m` is accepted on your word, except where the relief makes it absurd.
- LOD is per tile with neighbors at most one level apart, not a streaming quadtree.
- Print checks are geometry. They are not a slicer, a printer or a material profile. Slots and keys assume a 0.2 mm clearance suits your printer. Thickness is vertical, not measured along the surface normal.
- No real dataset was used in the tests; every grid is synthetic.
