# Arcada

Use for sketching a dimensioned 2D floor plan (walls, doors, windows, furniture, several floors) in the browser to agree room sizes before any 3D work starts.

> #152 · World building and environments · Source Q (world building, V16) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/mehanix/arcada)
- Verified 2026-11-30 against default branch `master` at [`556516142332`](https://github.com/mehanix/arcada/commit/5565161423322d3ded824e42a0f8e81c4a7343de).
- GitHub reports archive state **false** and a repository push at `2026-10-14T20:43:34Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/mehanix/arcada/blob/5565161423322d3ded824e42a0f8e81c4a7343de/README.md)
- [package.json](https://github.com/mehanix/arcada/blob/5565161423322d3ded824e42a0f8e81c4a7343de/package.json)
- [IFurnitureSerializable.ts](https://github.com/mehanix/arcada/blob/5565161423322d3ded824e42a0f8e81c4a7343de/src/editor/editor/persistence/IFurnitureSerializable.ts)
- [constants.ts](https://github.com/mehanix/arcada/blob/5565161423322d3ded824e42a0f8e81c4a7343de/src/editor/editor/constants.ts)
- [api-client.tsx](https://github.com/mehanix/arcada/blob/5565161423322d3ded824e42a0f8e81c4a7343de/src/api/api-client.tsx)

## Runtime, hardware and setup

- **Type** Browser floor-plan editor (client plus separate backend). Primary language TypeScript.
- **Platforms** Browser.
- **Runtime** Node and npm for the React 18 client (react-scripts 5, Pixi.js 6.3, Mantine 4, Zustand 3; package.json). A separate backend repository, arcada-backend (Express with MongoDB, default port 4133), serves the furniture catalog, door and window definitions and furniture images. The README also points to a third-party docker-compose setup. A hosted demo exists at arcada.nicoleta.cc.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** REACT_APP_SERVICE_URI sets the backend address; the client falls back to http://localhost:4133/ (src/api/api-client.tsx). The committed .env sets a different variable, API_URL, that the client code does not read.
- **Credentials and services** None in this repository. The backend is a separate repository that was not read.

| Hardware | Documented value |
| --- | --- |
| GPU | unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | No hardware requirements are stated. The editor draws with Pixi.js (WebGL). |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm i
npm run start   (client)
node app.js     (from the arcada-backend repository)
# or the docker-compose setup the README links
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Mouse edits in the browser, A saved plan file (floor_plan.txt, JSON) to reload |
| Output | floor_plan.txt: JSON with floors, wall nodes (x, y, id), wall node links and furniture records, A browser print of the 2D plan |
| Primary | Architecture, Level design |
| Supporting | Prototyping |

Skip when you need a 3D model, a standard plan format or any export other than the saved JSON and a browser print: Arcada is a 2D planner. Consider [pascal-editor](pascal-editor.md). Complementary tools include [three-js](three-js.md).

Saves are one JSON file, so an adapter can read it. Wall nodes and furniture x and y are Pixi pixels at 100 px per meter; furniture width and height are saved in meters; doors and windows are furniture sprites attached to wall nodes by id. There is no 3D export and no sill or head height, so an adapter must supply every vertical dimension. Proposed, not documented upstream.

- Skip when you cannot run its backend: the furniture catalog, door and window data and the sprite images are served by arcada-backend, so a saved plan only resolves against that catalog.
- Skip for new work that needs current dependencies: package.json pins Create React App 5, React 18, Pixi.js 6.3 and Mantine 4.

## Craft notes

- All geometry is in Pixi pixels at 100 px per meter (METER = 100 in constants.ts), with fixed wall thickness of 0.2 m outside and 0.16 m inside. Divide by 100 and treat y as pointing down before using any coordinate.
- Doors and windows are sprites in the furniture list, attached to wall nodes by attachedToLeft and attachedToRight ids, with a texturePath that only the backend catalog can resolve. A plan file is not self-contained and holds no heights.
- Furniture is a top-down image with a width and height in meters and no 3D model, so clearance checks in Arcada are footprint checks only; the measure tool and print are the intended outputs.

## Examples

1. **Independent** Draw a 4 m by 3 m room with a door in the south wall and a window in the east wall, add a 2.2 m sofa and a dresser, check the sofa clears the door, and save floor_plan.txt.
2. **Combined** Proposed handoff: read the saved JSON with a small reviewed adapter that divides pixels by 100, writes a world manifest for kit/worldkit, and let worldkit build and measure the room as a GLB.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Runs a React dev server plus a separate Node and MongoDB backend that you must host and secure yourself.
- Loading a plan runs JSON.parse on the file; treat a plan from someone else as untrusted data.
- The hosted demo is a third-party service: do not enter a real home layout there. What it stores was not read.
- In the client code read, Save downloads a file through the browser (file-saver). What the backend keeps in MongoDB was not read.

**Software license** Apache-2.0 (LICENSE at the pinned commit).

**Commercial use** Apache-2.0 code. Furniture images come from the backend's catalog, whose asset terms were not read; check them before reusing any sprite. The separate arcada-backend repository is also Apache-2.0 per GitHub metadata and was last pushed 2023-11-09 (not pinned here).

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "react & pixi.js interior design software / floor plan creator" (GitHub description) |
| backend | "Launch the back-end using `node app.js`." (README.md) |
| units | "how many pixels is a meter" METER = 100 (src/editor/editor/constants.ts) |
| save | SaveAction writes a Blob and calls saveAs(blob, "floor_plan.txt") (src/editor/editor/actions/SaveAction.ts) |
| furniture_units | Furniture.serialize stores width: this.width / METER (src/editor/editor/objects/Furniture.ts) |
| license | Apache License Version 2.0 (LICENSE) |
