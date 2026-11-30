# AnimAide

Use for editing f-curve keys across many channels at once, with local-space curve tools, offsets and key management, when the native Graph Editor tools are not enough.

> #92 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/aresdevo/animaide)
- Verified 2026-11-30 against default branch `master` at [`d247d7181ab5`](https://github.com/aresdevo/animaide/commit/d247d7181ab5ab083d66e95649e4055c66fecda1).
- GitHub reports archive state **false** and a repository push at `2025-04-01T08:46:32Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/aresdevo/animaide/blob/d247d7181ab5ab083d66e95649e4055c66fecda1/README.md)
- [__init__.py](https://github.com/aresdevo/animaide/blob/d247d7181ab5ab083d66e95649e4055c66fecda1/__init__.py)

## Runtime, hardware and setup

- **Type** Blender add-on. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender 2.93 or later (README 1.0.38 notes; bl_info 2.93.0). No maximum is declared. The code reads Action.fcurves (utils/curve.py, curve_tools/support.py), which is the older action API.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Three panels: curveTools (Graph Editor), animOffset (with masks, Graph Editor only for the mask option) and KeyManager. Some options live in the add-on preferences.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Install the add-on zip in Blender. Docs: https://aresdevo.github.io/animaide/ (README).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Existing actions on objects, bones or blend-shape f-curves |
| Output | Edited keyframes and handles in the same actions |
| Primary | Animation |
| Supporting | — |

Skip when your Blender is newer than anything the add-on was checked against: the author says development stopped and a new animation module will most likely break it. Use the native Graph Editor. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [actionposer](actionposer.md).

Upstream says development is no longer active and that Blender's coming animation changes will most likely break it. The latest release tag is v1_0_39 (2025-04-01) while __init__.py reads 1.0.38. Treat it as optional and test on your build.

- Skip for baked game clips you can clean with native tools: filtering, decimating and cleaning curves are in Blender already.
- Skip loading it into a rig session you cannot reopen: it registers scene properties and handlers (atexit, persistent).

## Craft notes

- curveTools give each f-curve its own local space, so a slider moves many channels relative to their own values, not to one shared value.
- With no keys selected, the tools act on the key under the cursor; with auto-key on, most tools add a key when none is selected (1.0.38 notes).
- animOffset propagates an edit across the animation range and can use a mask. It turns itself off when auto-key is on, because the two cannot run together.

## Examples

1. **Independent** Select the cloak bones' curves, use a curve tool to lower overshoot on every channel at once, then mask an offset to one segment.
2. **Combined** Proposed handoff: clean ActionPoser and baked spring actions here, or with the native Graph Editor, before export.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Registers persistent handlers and imports atexit (__init__.py). Only README.md and __init__.py were read here.
- A legacy add-on zip runs with Blender's full rights; read it before enabling.
- Not inspected beyond README.md and __init__.py; no network use is documented.

**Software license** GPL-3.0-or-later (license header in __init__.py); no LICENSE file in the pinned tree; GitHub reports none..

**Commercial use** GPL-3.0-or-later per the source header. Edited animation is your own output; the README states nothing about it.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| status | 'Development no longer active' (README.md) |
| declared | bl_info 'blender': (2, 93, 0), version (1, 0, 38) (__init__.py) |
| license | 'GNU General Public License ... version 3 ... or (at your option) any later' (__init__.py header) |
