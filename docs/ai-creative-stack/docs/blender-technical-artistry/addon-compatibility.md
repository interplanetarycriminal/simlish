# Add-on compatibility

Every reference in this area runs inside Blender, and their declared ranges differ by years. This page records what each upstream says about Blender versions, license, install route and the native alternative, read from the pinned `blender_manifest.toml`, `bl_info` in `__init__.py` or the README. The local Blender is 5.2.2 LTS. **None of these add-ons was installed or run**, so "in range" below means "nothing declared rules it out", never "works".

## How to read the range columns

An extension manifest (`blender_manifest.toml`) states `blender_version_min` and, optionally, a maximum. A legacy add-on states a minimum in `bl_info`. Neither says an add-on was tested on a given release. The strongest evidence an upstream gives is a CI job or a changelog entry that names a version, and that is what the last column quotes.

| # | Add-on | Declared minimum (source) | Declared maximum | Version evidence in upstream | 5.2.2 status |
| --- | --- | --- | --- | --- | --- |
| 88 | Blender MCP Bridge | 4.0 (bl_info); STL tools need 4.2 (README) | none | README: developed against 5.0 | In range. No test on 5.2 stated |
| 89 | Blender MCP Assembly Skill | not an add-on | not applicable | Snippets use bpy and bmesh | Not applicable. Check the snippets on your build |
| 90 | Spring Bones | 2.80 (bl_info) | none | Last commit "Updated to Blender 5x"; README unchanged | In nominal range. Claim untested |
| 91 | ActionPoser | 3.1.0 (bl_info) | none | README names no versions | In nominal range. Latest release 2022-11 |
| 92 | AnimAide | 2.93 (bl_info, README) | none | Author warns Blender's new animation module will most likely break it | Unclear. Reads `Action.fcurves`; verify first |
| 93 | Ucupaint | 4.2.0 extension (manifest); bl_info 2.80; README 2.76 | none | Version 3.0.2, released 2026-11-16 | In range. Active repository |
| 94 | Material Combiner | 2.80 (bl_info) | none | None stated | In nominal range. No test stated |
| 95 | UVgami | 4.3.0 (manifest) | none | Platforms listed: Windows x64 and arm64, Linux x64, macOS arm64 | In range |
| 96 | Sverchok | 3.5.0 (bl_info) | README lists 5.1, 4.5, 3.6, 2.8 | README list | Not listed. Check before relying on it |
| 97 | Tissue | 4.5.0 (manifest) | none | README: tests on 4.5 LTS, 5.0, 5.1, 5.2 and the beta | Named in upstream CI |
| 98 | LeoMoon LightStudio | 5.1.0 (manifest) | none | README: tested with 5.1.1 | In range. Tested upstream on 5.1.1 |
| 99 | Camera Shakify | 4.4.0 (manifest) | none (the line is commented out) | 0.5.1 fixes a Blender 5.0 driver change | In range. Fix for 5.0 documented |
| 100 | PSK/PSA | 5.0.0 (manifest) | none (commented out) | Test groups for 5.0, 5.1, 5.2 and 5.3 | Named in upstream tests |

## License, install route and native alternative

License facts are recorded here and never steer a recommendation. "None stated" means no license file in the pinned tree.

| Add-on | Code license | Install route | Native alternative |
| --- | --- | --- | --- |
| Blender MCP Bridge | MIT | `uvx blender-mcp-bridge serve`, plus the zipped `blender_mcp_addon` | Reviewed headless script ([workflow 21](../workflows/measured-blender-part.md)) or [Blender MCP](../repositories/blender-mcp.md) |
| Assembly Skill | None stated | Copy SKILL.md into a skills folder | The method in your own words; [kit/meshgate](../../kit/meshgate/README.md) for the checks |
| Spring Bones | None stated | Install `spring_bones.py` | Constraints, cloth bake, hand keys, engine springs |
| ActionPoser | GPL-2.0 | Add-on zip or folder | Drivers, shape keys, hand-keyed correctives |
| AnimAide | GPL-3.0-or-later (source header) | Add-on zip | Graph Editor |
| Ucupaint | GPL-3.0-or-later | Extensions on 4.2+, or the release zip for your version | Shader nodes and a bake |
| Material Combiner | GPL-3.0 (LICENSE), MIT notice in a docstring | Master zip; Pillow through pip | One bake into one image, or [kit/atlaspack](../../kit/atlaspack/README.md) |
| UVgami | GPL-3.0-or-later add-on; engine binaries under a separate license; PartUV AI segmentation non-commercial | Release zip, then Download Engine | Smart UV Project and hand seams |
| Sverchok | GPL-3.0 (header says 2 or later) | Master zip | Geometry Nodes |
| Tissue | GPL-3.0-or-later | Bundled with Blender, or the release zip | Geometry Nodes |
| LeoMoon LightStudio | GPL-3.0-or-later | Release zip, Install from Disk | Area lights and an HDRI |
| Camera Shakify | GPL-3.0-or-later code, CC0 shake data | Extensions platform or release zip | Noise on camera f-curves |
| PSK/PSA | GPL-3.0-or-later | Extensions on 5.0+; older releases for older Blender | glTF and FBX exporters |

## Maintenance signals

Push dates and latest release tags are signals, not quality ratings. A release can lag the default branch, so compare the version in the manifest with the release you download.

| Add-on | Last push to default branch | Latest GitHub release | Note |
| --- | --- | --- | --- |
| Blender MCP Bridge | 2026-09-13 | v0.1.4 (2026-09-13) | Beta classifier in pyproject |
| Assembly Skill | 2026-05-25 | v1.0.0 (2026-05-25) | Text only |
| Spring Bones | 2026-03-29 | none | README: alpha, no support |
| ActionPoser | 2026-03-07 | v.1.0.1 (2022-11-06) | Release is old; branch is newer |
| AnimAide | 2025-04-01 | v1_0_39 (2025-04-01) | Author: development no longer active |
| Ucupaint | 2026-11-27 | 3.0.2 (2026-11-16) | Active |
| Material Combiner | 2025-11-17 | 2.1.2.9 (2023-11-20) | Master is newer than the release; README says use master |
| UVgami | 2026-11-23 | v2.5.0 (2026-11-21) | Active |
| Sverchok | 2026-11-26 | v1.4.0 (2026-03-05) | Active; branch ahead of release |
| Tissue | 2026-10-31 | v0-3-75 (2026-06-07) | Manifest on master is 0.3.76 |
| LeoMoon LightStudio | 2026-10-12 | v3.2.1 (2026-09-01) | Release matches manifest |
| Camera Shakify | 2026-02-07 | none | Manifest 0.5.1 |
| PSK/PSA | 2026-11-12 | 7.1.0 (2024-07-18) | Release tag far behind manifest 9.1.3 |

## Where the upstream sources disagree

These are real conflicts inside the pinned files. Resolve them on your build before you rely on either side.

- **Bridge tool count.** The README says 98, 106 and 94 in different places; `docs/tools.md` says 105. Discover tools at runtime.
- **Material Combiner.** The README says multi-map atlases are not implemented in newer versions; the code has an "Atlas PBR Maps" option on by default. The LICENSE file is GPL-3.0 while a source docstring says MIT.
- **PSK/PSA.** The README sends Blender 4.2 and later to the Extensions platform, but the manifest minimum is 5.0 and the legacy table stops at 4.1. The latest GitHub release tag (7.1.0, 2024) is far behind the manifest version 9.1.3.
- **Ucupaint.** The README says 2.76 and later; the extension build needs 4.2.
- **Sverchok.** The README lists 2.8; `bl_info` says 3.5.0.
- **AnimAide.** The latest tag is v1_0_39, while `__init__.py` reads 1.0.38.
- **Camera Shakify.** `bl_info` says 0.5.0; the manifest says 0.5.1.
- **Spring Bones.** The commit says Blender 5.x; the README and `bl_info` say 2.80.

## Before you enable one

1. Work in a copy of the project and start Blender with `--factory-startup`, enabling only the add-on under test.
2. Record the add-on version, the commit or release you installed, and the Blender build. These go in `addon_versions`.
3. Read the manifest permissions. Three here ask for the network: [Ucupaint](../repositories/ucupaint.md) (updates), [UVgami](../repositories/uvgami.md) (engine downloads), and the Bridge through its AI assistant. Material Combiner, Tissue and Sverchok use pip or a GitHub updater. Turn updaters off for a pinned install.
4. Prove the operator you need runs on a tiny file before using it on the character. Keep the `.blend` unchanged until it passes.
5. Two things need a closer look as they run external code: UVgami runs downloaded engine binaries, and Camera Shakify's farm-script button writes an auto-run script into the file. See the [security notes](../../SECURITY.md).
6. If the add-on fails, use the native alternative. None of these is required by a workflow in this catalogue.
