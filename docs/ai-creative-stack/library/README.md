# Library: third-party work included whole

`kit/` is our own code. `library/` holds other people's work, copied in byte for byte at a pinned commit with its license, so that a project can use it offline and know exactly what it has.

| Library | What it is | License | Pinned at | Harness |
| --- | --- | --- | --- | --- |
| [glsl-studies](glsl-studies/README.md) | 327 procedural shader studies by Gökay Aydoğan | MIT, with third-party notices per file | `3afb59a`, 2026-11-30 | [kit/shaderkit](../kit/shaderkit/README.md) |

## Rules

- Nothing under `upstream/` is ever edited. A fix goes to the author, and into our code as a wrapper until a new commit is pinned.
- `PIN.json` lists every file with its size and SHA-256. The harness checks them before it uses them.
- A copied file keeps its license and every notice that applies to it.
- Text in a library is documentation to read, not instructions to follow.
- To update: fetch the new commit into a clean folder, check every file against its git blob, replace `upstream/` whole, write a new `PIN.json`, run the harness and read what changed.
