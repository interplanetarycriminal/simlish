# Blender MCP Assembly Skill

Use for making an agent plan joints, size primitives correctly and measure bounds and overlaps while it builds a multi-part model in Blender.

> #89 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/ProfRino/Blender-MCP-Assembly-Skill)
- Verified 2026-11-30 against default branch `main` at [`afad3b1874c8`](https://github.com/ProfRino/Blender-MCP-Assembly-Skill/commit/afad3b1874c838c8058218581b34cae301a133cd).
- GitHub reports archive state **false** and a repository push at `2026-05-25T23:20:01Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/ProfRino/Blender-MCP-Assembly-Skill/blob/afad3b1874c838c8058218581b34cae301a133cd/README.md)
- [SKILL.md](https://github.com/ProfRino/Blender-MCP-Assembly-Skill/blob/afad3b1874c838c8058218581b34cae301a133cd/SKILL.md)

## Runtime, hardware and setup

- **Type** skill.
- **Platforms** Unverified.
- **Runtime** An agent that loads SKILL.md, and a way to run Blender Python. The snippets use bpy and bmesh and the description names an MCP tool called mcp__blender__execute_blender_code.
- **Execution** local.
- **Agent paths** GitHub Copilot (through .github/copilot-instructions.md), Other agents that load SKILL.md, Manual paste into a prompt. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** The front matter (name blender-assembly) asks the agent to invoke the skill before writing any Blender geometry code. Nothing else to configure.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Copy SKILL.md into the agent's skills folder, or reference it from .github/copilot-instructions.md (README).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A model brief, A connection map written before any geometry code |
| Output | Built geometry with printed world-space bounds and overlap checks, An audit of rotation and scale on every mesh |
| Primary | 3D authoring |
| Supporting | Mesh validation |

Skip when the asset is already rigged or skinned: finalize() applies transforms, resets origins and shades smooth on every mesh, which changes the bind pose and normals. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [blender-mcp](blender-mcp.md), [blender-mcp-bridge](blender-mcp-bridge.md), [blender-skills](blender-skills.md).

The skill assumes a bridge with a run-Python tool. The seehiong bridge in this catalogue has none, so use the method with that bridge only through reviewed Blender Python, or with Blender MCP. Its finalize() step is for static props; leave it out for rigged assets.

- Skip when the connected bridge has no code-execution tool: the skill names mcp__blender__execute_blender_code and drives bpy.ops, whose behavior depends on the active object and mode.
- Skip as the only check when a measured spec exists: its verify_bounds() and verify_overlap() print to the console and never fail the run.

## Craft notes

- Cubes use size=2 so that scale equals the half-extent. With size=1, scale=0.4 gives a half-extent of 0.2, which silently halves every dimension.
- Spanning parts (legs, beams, pipes) are built with bmesh from two points, not rotated cylinders, to avoid Euler-order mistakes. Skip this for parts aligned with a world axis.
- Every joint gets a written minimum overlap (0.005 m) and is checked with world-space bounds. A gap of a few millimeters shows as an exploded model at human scale.

## Examples

1. **Independent** Write a connection map for a four-legged table, build it from size=2 cubes and bmesh legs, and run verify_overlap on every joint.
2. **Combined** Proposed handoff: turn the connection map into the part list of a measured-Blender spec, then let kit/meshgate measure the assembly in world space.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- The skill is text, but it tells an agent to write and run Blender Python. That code runs with Blender's full rights through whatever code-execution tool the agent has.
- Its description asks the agent to invoke it before any Blender geometry code. Installed globally, it shapes every Blender task, so scope it to one project.
- No network access in the skill. The README links a tutorial video.

**Software license** No license file in the pinned tree (README.md, SKILL.md, .github/copilot-instructions.md and one image only); GitHub reports none..

**Commercial use** No license grants a right to copy or redistribute SKILL.md, so do not bundle the text in a skill or kit you ship. The method (connection map, size=2 cubes, bounds and overlap checks) can be written again in your own words.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| tool_name | 'mcp__blender__execute_blender_code' (SKILL.md description) |
| license | TREE.txt lists no LICENSE file at the pinned commit |
| finalize | 'transform_apply', 'origin_set' and 'shade_smooth' on each object (SKILL.md Phase 4) |
