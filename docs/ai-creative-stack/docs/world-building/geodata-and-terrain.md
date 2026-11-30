# Geodata and terrain

Real elevation and map data are optional in a miniature world. When you use them, the failures are quiet: degrees treated as meters, a tile that sits 3 m lower than its neighbor, a mountain exaggerated twice and labeled once, a dataset whose terms forbid the cache you just made. This page is the checklist. Which tool does which step is in [representations](representations.md); the working paths are [workflow 42](../workflows/terrain-diorama.md) and [workflow 43](../workflows/printable-terrain.md).

What the tools say about themselves, from pinned files (none was run): [BlenderGIS](../repositories/blendergis.md) stores a CRS, an origin in CRS units and a scale in the scene; [Blosm](../repositories/blosm.md) stores a lat and lon origin and projects with a transverse Mercator centered there; [TouchTerrain](../repositories/touchterrain.md) reprojects an Earth Engine DEM to the UTM zone of the model center and writes x and y in millimeters on the build plate.

## Coordinates and datums

- **Pick a local projected metric CRS** for the area, such as a UTM zone, and record its EPSG code. BlenderGIS labels EPSG:4326 "DO NOT USE AS SCENE CRS" and calls EPSG:3857 high-distortion and unsuitable for precision modeling.
- **Degrees are not distances.** At 45 degrees north, 0.01 degree of longitude is about 790 m and 0.01 degree of latitude is about 1,110 m. Convert before you measure anything.
- **Record both datums.** Horizontal (for example WGS84) and vertical (heights above a geoid model or above the ellipsoid). The tools read here do not state the vertical datum of their DEMs, so take it from each dataset's metadata and write it in the sidecar. Never mix datums across tiles.
- **Keep original coordinates in a sidecar**, not as world-space floats. A scene 500 km from the origin loses precision in 32-bit floats; rebase to a local origin and tile large worlds.

## The local frame and the runtime axes

Work in a local east, north, up (ENU) frame in meters, with the origin at a stated point inside the extent. For a Y-up, right-handed runtime such as Three.js:

```text
x = east,   y = up,   z = -north        (x cross y = z, so the frame is right-handed)
```

North is then the direction a default camera looks down, minus z. The manual's synthetic fixture labels its axes "ENU" for the source data; the transform to the runtime is a separate, documented step and belongs in the sidecar. Test it with at least three known control points that land within one DEM cell. Godot and Unreal use other axis conventions: write the mapping you use, once.

## Nodata, fill and seams

- **Count nodata first.** Report how many cells are missing and where. BlenderGIS offers "Fill nodata values" by interpolation; TouchTerrain leaves undefined cells out, which gives organic outlines, and offers `fill_holes`. Either is a choice you record. Never invent missing elevation without writing the fill strategy down.
- **Water and sea level.** Zero is not always sea level in a DEM; TouchTerrain's `ignore_leq` says experiment with small positive values for a sharp coastline.
- **Seams.** Adjacent tiles must sample the same edge positions at the same datum. Test seam heights before export: for every shared edge, the maximum height difference stays under the tolerance in the manifest (the manual's fixture uses 0.001 m). A visible crack is a data error, not a shader problem.
- **Resolution.** Choose a cell size from the source, not the other way round. Oversampling a 30 m DEM to 1 m adds no detail. SRTM options in BlenderGIS stop at 60 degrees north and 56 degrees south; ALOS, 3DEP and others in TouchTerrain's list have their own coverage.

## Vertical exaggeration and print scale

These are two different numbers. Declare both, next to every picture and every print.

- **Vertical exaggeration** multiplies heights against horizontal distance. TouchTerrain calls it `zscale`. A 2x exaggeration makes a 1,000 m relief read as 2,000 m.
- **Print scale** maps ground meters to millimeters. At 1:50,000 a 4 km wide area is 80 mm wide and a 1,000 m relief is 20 mm tall; with `zscale` 2 the relief is 40 mm. TouchTerrain derives this from `tilewidth` or `tilewidth_scale`.
- **Base and bed.** Base thickness counts down from the lowest elevation of the whole model; TouchTerrain recommends at least twice the filament thickness. Check tile size against the bed.
- STL has no unit and no CRS. Keep the config, the log and a sidecar with the mesh.

## A sidecar to keep with every tile

```json
{
  "tile": "t-0-0", "source": "name, URL, access date, license or terms",
  "crs": "EPSG:32613", "horizontal_datum": "WGS84", "vertical_datum": "stated by the dataset",
  "local_origin_crs": [0, 0], "extent_m": [0, 0, 4000, 4000], "cell_size_m": 30,
  "nodata": {"count": 0, "policy": "none or the fill method"},
  "runtime_axes": "x east, y up, z -north",
  "vertical_exaggeration": 1.0, "print_scale": null, "edge_sampling": "shared"
}
```

kit/terrainkit works with this kind of record; read [its README](../../kit/terrainkit/README.md) for its own format.

## Provider terms

License facts here are recorded, not advice. The summaries below come from pages read on 2026-11-30 through a fetch tool; confirm on the provider's page before you cache, derive or redistribute.

| Source | What the page says | What follows |
| --- | --- | --- |
| OpenStreetMap | Data is under the Open Database License. You must credit OpenStreetMap and make clear the data is under the ODbL. "If you alter or build upon our data, you may distribute the result only under the same license." | Keep the credit in the scene and in credits. Treat derived datasets (extracted footprints, roads) as share-alike candidates and check with the ODbL text. |
| Google Photorealistic 3D Tiles (Map Tiles API) | Show Google Maps attribution and the tile copyright strings; respect `Cache-Control`; pre-fetching, storing or caching is prohibited outside the Agreement; use only for visualization; no extraction of geometry or derived objects; no offline use. | Blosm can import these tiles, but a simplified mesh exported for a game or film is storing and deriving. Do not plan on it without a written license. Blosm keeps the copyright strings in the .blend. |
| Google Earth Engine | Commercial use needs enrolling and paying under commercial terms; free use is for non-commercial or government research. Third-party datasets can add their own terms, and those govern. | TouchTerrain's online mode depends on this. Use a local GeoTIFF when terms are unclear. |
| OpenTopography | BlenderGIS needs an API key since 2022 (README); the service is free to register. | Keep the key out of repositories and logs. Check each dataset's license on the service. |
| SRTM, ALOS, 3DEP, GMRT | Not read. | Record each dataset's license and attribution in the sidecar before use. |
| Basemap tiles (Google, Bing, Esri) listed in BlenderGIS | Not read. The add-on lists direct tile URLs. | Treat as provider-governed; prefer sources whose terms permit your use. |

The add-ons' own licenses (GPL for Blosm, BlenderGIS and TouchTerrain) cover their code only. They do not relicense the data you pull through them.

## Checks before a terrain ships

1. CRS, both datums and the local origin are in the sidecar and match the files.
2. Control points reproduce within one cell through the ENU and runtime-axis transform.
3. Heights stay inside the source range after resampling; nodata count is known.
4. Every shared edge passes the seam tolerance, in the units of the manifest.
5. Vertical exaggeration and print scale are written next to the output.
6. Attribution is displayed and a rights line exists per dataset; no keys or private coordinates in a public repo.
7. For prints, a slicer confirms closed solids; a render does not. See [measured parts](../verifiable-blender/README.md) for the numeric method.
