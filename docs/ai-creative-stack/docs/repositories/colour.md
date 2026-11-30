# Colour

Use for color-science calculations: color space and transfer function conversions, chromatic adaptation, LUT reading and numerical verification of a pipeline's color math.

> #85 · Video composition and post-production · Source J (filmmaking, V8) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/colour-science/colour)
- Verified 2026-11-30 against default branch `develop` at [`136aa0beccd7`](https://github.com/colour-science/colour/commit/136aa0beccd772355d7abbab17655c93b16a6b9f).
- GitHub reports archive state **false** and a repository push at `2026-11-28T11:13:33Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.rst](https://github.com/colour-science/colour/blob/136aa0beccd772355d7abbab17655c93b16a6b9f/README.rst)
- [LICENSE](https://github.com/colour-science/colour/blob/136aa0beccd772355d7abbab17655c93b16a6b9f/LICENSE)
- [pyproject.toml](https://github.com/colour-science/colour/blob/136aa0beccd772355d7abbab17655c93b16a6b9f/pyproject.toml)

## Runtime, hardware and setup

- **Type** library. Primary language Python.
- **Platforms** OS Independent (pyproject classifier).
- **Runtime** At the pinned develop commit, pyproject requires Python >=3.13,<3.16 and numpy >=2.2. The v0.4.7 release (2025-12-06) requires Python >=3.11,<3.15 and numpy >=2.0. Optional extras include imageio, matplotlib, scipy, opencolorio, openimageio, onnxruntime and trimesh.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Import `colour` and call documented functions, for example colour.RGB_COLOURSPACES, colour.read_LUT, colour.read_image and colour.chromatic_adaptation. NumPy is the default array backend.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
python -m pip install colour-science   # PyPI release; the pinned commit is the develop branch
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Arrays of color values, Images through imageio or OpenImageIO, LUT files such as .cube |
| Output | Converted values, Plots (matplotlib), Written LUTs and images |
| Primary | Color management |
| Supporting | Media processing |

Skip when you need a creative grade or an interactive grading surface; use Blender's compositor or an approved grading tool. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [ffmpeg](ffmpeg.md).

A numerical reference, not a grading tool. Use it to check that a transform chain is applied once and in the right order, and to compute expected values for a test; it has no compositor or display pipeline of its own.

- Skip a full OCIO configuration pipeline; it can read and use OpenColorIO through an optional extra but is not a color-managed renderer.
- Skip pinning the develop commit for production; use a PyPI release, since the develop branch already requires a newer Python.

## Craft notes

- It is a library of algorithms and datasets, with no application or CLI: about 100 named RGB color space entries including aliases (ACES2065-1, ACEScg, Rec.709, Rec.2020, DCI-P3, ARRI, RED, Sony and others), log and transfer curves (BT.1886, ST 2084, HLG), chromatic adaptation and LUT reading.
- Use it as an independent check on a pipeline, not as the pipeline. Compute the expected values for a patch in the working and display spaces, then compare them with what the renderer or editor wrote. It catches double transforms, which a viewer can hide.
- The pyproject marks the project 'Development Status :: 3 - Alpha', and the pinned develop branch requires Python 3.13 or later while v0.4.7 allows 3.11. Pin an exact release and record it.

## Examples

1. **Independent** Convert a set of ACEScg patch values to Rec.709 with colour and compare against a rendered frame's decoded pixels.
2. **Combined** Proposed handoff: render EXR shots in blender, use colour to verify the working-to-display transform once, then encode the master with ffmpeg and tag the color metadata.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Pure Python library with no shell installer. It reads image and LUT files you pass; treat untrusted files with the usual parser caution.
- No network use is documented in the pinned README.

**Software license** BSD-3-Clause (LICENSE; Copyright 2013 Colour Developers).

**Commercial use** BSD-3-Clause permits commercial use with the notice and no-endorsement terms. Optional dependencies carry their own licenses.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | 'BSD-3-Clause' (pyproject.toml; README.rst) |
| python | `requires-python = ">=3.13,<3.16"` (pyproject.toml at the pinned commit) |
| status | 'Development Status :: 3 - Alpha' (pyproject.toml) |
