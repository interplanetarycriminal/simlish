# Corrections to the V16.1 manual

The V8 to V16.1 manual is the user's research. Every claim this catalogue could test against a pinned file was tested; this page lists what differed and what was confirmed. The registry and guides carry the corrected facts. Quotes are short and name their file. "Pinned" means the commit in each record.

The package's own tests were rerun here on 2026-11-30: mesh gate 6 of 6, gear model 6 of 6, runtime gate 8 of 8, frame-clock oracle 3 of 3 (Plus edition only), world contract 7 of 7 and film direction 8 of 8.

## V8: character performance and filmmaking

1. **SMPL-X license scope.** Manual: upstream "restricts its model/software to noncommercial scientific research". `vchoutas/smplx` LICENSE at 1265df7 grants use "for the sole purpose of performing non-commercial scientific research, non-commercial education, or non-commercial artistic projects"; README header says "non-commercial scientific research purposes". Commercial use is barred in both. LICENSE also forbids redistribution, fake or defamatory content, and training models for commercial, military or surveillance use. GitHub label is NOASSERTION.
2. **Hunyuan3D 2.1 license is territory-limited, and covers Output.** Manual: "review Tencent model terms". LICENSE at 82920d6 defines Territory as worldwide excluding the EU, UK and South Korea, and section 5(c) bars using the Works, Output or results outside it. Also: a Tencent license above 1 million monthly active users (4), no use of Works or Output to improve another AI model (5(b)), disclosure of the real service provider (3(e)), no claim to Outputs (6(d)). GitHub label NOASSERTION.
3. **Hunyuan3D paint on an external mesh.** Manual: "test supported import and UV requirements". `hy3dpaint/textureGenPipeline.py` takes a `mesh_path`, `use_remesh=True` by default writes `white_mesh_remesh.obj` and decimates to 40,000 faces (`target_count=40000`), and `mesh_uv_wrap` (xatlas) always runs. So there is no UV requirement: topology and UVs are replaced. Paint before retopology and rigging, or bake back.
4. **TripoSG licensing not in the manual.** MIT per LICENSE at fc5c409, but NOTICE lists code derived from Tencent HunyuanDiT and FlashVDM; `triposg/LICENSE` is the FlashVDM Community License (excludes EU, UK, South Korea; 1 million MAU clause), and RMBG-1.4 (bria-rmbg-1.4) is used for background removal. Weights: MIT (HF API).
5. **TripoSG output.** Confirmed shape only: `scripts/inference_triposg.py` exports a trimesh of vertices and faces, no UVs or texture. Adds a `--faces` pymeshlab decimation and a TripoSG-scribble model the manual does not mention.
6. **FLUX output rights are ambiguous in the dev license.** Manual: dev is non-commercial, "recheck output rights". Confirmed. Detail: `model_licenses/LICENSE-FLUX1-dev` v1.1.1 section 2(d) says Outputs may be used for any purpose including commercial, but 4(a) prohibits use of the model or "any data produced by" it for commercial or production purposes. Kontext, Fill, Canny, Depth, Redux and Krea carry the same dev license; schnell is the only Apache-2.0 weight. Counsel should read it for a commercial film.
7. **4D-Humans needs a separate tracker.** Manual: estimates bodies and tracks from video. README at efe18de: tracking needs PHALP installed from git; output is a pickled tracklet `.pkl`; the SMPL neutral model must be registered and placed in `./data/`. `demo.py` derives camera translation from a fixed focal length scaled to image size, so root position is estimated (consistent with the manual's "global camera-space motion" warning).
8. **MoMask output detail.** Manual: joint arrays and BVH. Pinned README: 22 joints at 20 fps, lengths rounded to a multiple of 4, BVH built from joints by an IK pass, a `_ik` foot-IK variant that "sometimes will fail", retarget advice (Keemap over Rokoko, author-reported). No weights license is stated; weights come from Google Drive via gdown.
9. **FreeMoCap export is not a rigged armature (V10 section 5, workflow 49).** Manual: "FreeMoCap or Rokoko to Blender retarget to baked action". FreeMoCap `freemocap-docs/docs/guides/blender-export.mdx` at 18901a2 says export builds a skeleton mesh from keypoint `.npy` files plus hand and face meshes, camera frustums and a center-of-mass track, for MediaPipe only; RTMPose output has no working export. Joint rotations are not documented. The pinned README is the `development` branch rewrite (uv, port 8005, Electron), latest tag v2.0.0-alpha.26, AGPL-3.0.
10. **Audio2Face-3D hub contents.** Confirmed "central collection... not one universal Blender addon": README at 4d61b6b names SDK (MIT), training framework (Apache), Maya ACE v2.0 (MIT), Unreal plugin v2.5 for UE 5.5 and 5.6 (5.4 older zip) (MIT), NIM (NVIDIA agreement), models (NVIDIA Open Model License), Audio2Emotion (custom, Audio2Face only), sample dataset (evaluation only). No Blender add-on. No LICENSE file in the pinned tree. GitHub label is null.
11. **Colour version trap.** Manual: use for color math. At the pinned develop commit, `pyproject.toml` requires Python >=3.13 and numpy >=2.2, while tag v0.4.7 requires >=3.11; classifier is "Development Status :: 3 - Alpha". Pin a release.
12. **RIFE.** Manual: preserve duration and sync, remap audio. README confirms `--fps` slow motion removes audio. Adds: numpy pinned to 1.23.5 or lower, weights by manual Google Drive or Baidu download, newer models only in Practical-RIFE.
13. **Auto-Editor packaging.** Confirmed rule-based CLI with timeline export (Premiere, Resolve, Final Cut Pro, ShotCut, Kdenlive, CMX 3600 EDL, clips). Not in the manual: no longer published on pip, unsigned binaries, release binaries "may be under various open source licenses", whisper subcommand with ggml models, bundled agent skills.
14. **Rokoko Studio Live license (record owned by another area).** The pinned README badge says MIT; `LICENSE.md` at a074176 is the GNU LGPL 3.0. Studio 2.4.8 or later and a T-pose character are required.

Confirmed claims that were uncertain: Hunyuan3D 2.1 10, 21 and 29 GB VRAM (README); MMAudio code MIT and checkpoints CC BY-NC 4.0 (README License section; HF API); FLUX schnell Apache-2.0 and dev non-commercial (README table); `docs/text-to-image.md` exists at the cited path; Blender's GitHub repository is the "Official mirror of Blender", GPL v3 (README, COPYING); SMPL-X is a distinct model from SMPL and needs registered data.

Not established: any runtime behavior of the V8 tools; MoMask and RIFE weights licenses; FLUX, MoMask, 4D-Humans and SMPL-X hardware figures; Audio2Face SDK, Maya and Unreal plugin internals (only the hub README was read); Blender hardware figures.

## V9: Blender technical artistry

1. **#88 listeners (manual: "Use isolated local session", "Keep network listeners local").** The advice is right, but the defaults are not local. `config.py` and `.env.example` at e1cdb2c default `MCP_BRIDGE_HOST` to 0.0.0.0 (port 8008). `blender_mcp_addon/utils.py` makes the add-on socket fall back to `"0.0.0.0"` (port 8888). `blender_mcp_bridge/server.py` adds CORS with `allow_origins=["*"]`. No authentication is documented. The README's `127.0.0.1` is the bridge's address for the add-on and the example client URL. Set both hosts to 127.0.0.1.
2. **#88 tool count (manual: "Upstream tool count changes between versions").** Confirmed, and it differs inside one commit: README says 98, then 106 ("103 forwarded plus 3 local"), then 94; `docs/tools.md` says 105, and its category counts add to 105.
3. **#88 role in the rig stage (manual diagram: bridge writes to the rig stage).** At e1cdb2c the tool reference has no armature, bone, skin-weight or UV-unwrap tool, and the add-on's modeling and animation modules contain no armature, bone, vertex-group or unwrap code (searched). It also has no run-Python tool. Rig and UV work cannot go through this bridge.
4. **#88 export formats.** README says STL, 3MF or GLB; `docs/tools.md` lists `export_model` as STL or 3MF; the add-on code (`tools/printing.py`) also calls the glTF exporter for GLB. Add-on `bl_info` minimum is Blender 4.0, the STL tools need 4.2, README says developed against 5.0.
5. **#88 link.** The manual's `docs/tools.md` link exists at the pinned commit. Confirmed.
6. **#89 (manual: "do not assume its named code-execution tool exists").** Confirmed. SKILL.md names `mcp__blender__execute_blender_code`, which the seehiong bridge does not list. New facts: no LICENSE file in the pinned tree; `finalize()` runs transform_apply, origin_set and shade_smooth on every mesh, which supports the manual's rigged-asset warning; `verify_bounds` and `verify_overlap` only print.
7. **#90 (manual: "README identifies Blender 2.8 alpha/proof of concept").** Confirmed. New: the last commit (77ee0fb, 2026-03-29) is titled "Updated to Blender 5x" while README and `bl_info` (2.80) did not change; there is no license file.
8. **#91 (manual: "Pose and corrective setups"; "Does not create the initial skeleton automatically").** README says "creation of action constraint driven rigging" and "Currently only the Pose type is supported". It does not use the word corrective and does not state the skeleton limit. Both are reasonable readings, but they are the manual's wording. License is GPL-2.0 (LICENSE.txt); `bl_info` minimum is 3.1.0; latest release v.1.0.1 is from 2022-11.
9. **#92 (manual: "Original development inactive").** Confirmed by README. New: minimum 2.93; the code reads `Action.fcurves`; no LICENSE file (GPL-3.0-or-later in the `__init__.py` header); latest tag v1_0_39 while `__init__.py` says 1.0.38.
10. **#93.** Manual gives no versions. Extension build needs 4.2.0; `bl_info` says 2.80; README says 2.76 and later. Manifest declares files and network permissions (updater, branch change). Current version 3.0.2.
11. **#94 (manual: "Newer releases omit some multi-map features documented for older versions").** The README says that, and also that UV packing is not implemented in newer versions (supported in 1.1.6.3), which the manual omits. But the pinned code has `smc_include_extra_textures` ("Atlas PBR Maps", default True, shown in the main panel on modern Blender) that builds separate metallic, roughness, specular, normal and emission atlases. The README looks stale for master. The release 2.1.2.9 (2023-11-20) predates master. Also: LICENSE is GPL-3.0 but an `__init__.py` docstring says MIT; Pillow is installed with pip at run time; no alpha or opacity mapping found in `utils/materials.py`.
12. **#95 (manual: "PartUV GPU engine has noncommercial restriction").** README says the non-commercial limit (NVIDIA license) applies to PartUV AI segmentation. The PartUV engine itself is a 2 MB download with geometric and tree segmentation. AI segmentation needs an NVIDIA GPU and a CUDA PyTorch 2.3.0 environment. The add-on is GPL-3.0-or-later and the engine binaries have a separate license (not read). Minimum Blender 4.3. "OptCuts and xatlas CPU options" confirmed.
13. **#96.** Manual advice confirmed. README lists Blender 5.1, 4.5, 3.6 and 2.8 (not 5.2); `bl_info` minimum is 3.5.0; it has Scripted and exec nodes; GPL-3.0 with a "2 or later" source header.
14. **#97.** Manual gives no versions. Manifest minimum 4.5.0; README says tests run on 4.5 LTS, 5.0, 5.1, 5.2 and beta; it ships with Blender; no LICENSE file in the tree (manifest: GPL-3.0-or-later).
15. **#98 (manual: "advanced mesh lights use Cycles, basic lights support Eevee").** Confirmed by README Limitations. New: manifest minimum 5.1.0 and README "Tested with Blender 5.1.1"; install the release zip, not the source zip.
16. **#99 (manual: "0.5+ requires Blender 4.4+; code GPL-3.0, data CC0").** Confirmed (README, manifest, LICENSE_CODE.md, LICENSE_DATA.md). New: 0.5.1 (2026-02-07) fixes a Blender 5.0 driver API change; the farm-script button writes an auto-execute script into the .blend; `bl_info` still says 0.5.0.
17. **#100 (manual: "PSKX extras are import-only").** Confirmed. New: manifest minimum is Blender 5.0 and CI covers 5.0 to 5.3, while README tells 4.2 and later users to use the Extensions platform and the legacy table stops at 4.1. The latest GitHub release (7.1.0, 2024-07-18) is far behind the manifest (9.1.3).
18. **Hollow Warden arithmetic.** Checked and kept as author-reported. 1 - 80,000 / 395,358 = 79.77% (manual: about 79.8%); 395,358 / 80,000 = 4.942 (manual: 4.94 times); 78 / 129 = 60.47% (manual: 60.5%); the other 51 bones are not described. If "80k" means 75,000 to 85,000, the reduction is 78.5% to 81.0%. Not reproduced; the post gives no exact final count, hardware, engine, draws, frame time or texture size.

## V10: code-driven cinema

### Video Shotcraft (existing record, id `video-shotcraft`, number 64): does the manual's claim still hold?

Yes, with two wording notes. No new record was written.

- Manual: 124 recipe cards and 150 motion previews. README.md at 1152363 (the record's inspected commit) says "124 cards / 150 shots" and "124 recipe cards in 10 categories, 150 shots in total". The tree has exactly 124 card files `references/shots/<category>/*.md` (camera 10, data 5, effects 15, interaction 11, opening 11, outro 6, rhythm 8, transition 15, typography 22, ui-entrance 21).
- Wording note 1: 150 is a count of **shots**, not of preview files. The Gallery previews are hosted on GitHub Pages. The pinned tree holds `gallery/source/*.md` (124) and 54 poster JPEGs in `gallery/media/poster/`, and no `.mp4` or `.webm`. Say "150 shots" and do not claim 150 preview files in the repository. The hosted previews were not fetched.
- Wording note 2: the existing record's craft note "Typography 25, Light & Emphasis 23, UI Entrance 22, Transitions 19" are README **shot** counts per category. Card counts are Typography 22, effects (Light & Emphasis) 15, UI Entrance 21 and Transitions 15. Suggest "(shots) Typography 25, ...".
- Drift: upstream main is now 28c4648 (pushed 2026-11-29), four commits ahead of 1152363. README at 28c4648 still says 124 cards / 150 shots and the tree still has 124 card files. The record can stay pinned at 1152363.
- Manual: "captured real product pages, Remotion output and editable project delivery". README.md lines 34 to 39 ("captures your real pages", "It is not a video generator") agree.
- Related: Video Motion Craft's THIRD-PARTY-NOTICES.md says its 157 technique names come from video-shotcraft. The count differs from 150 because the upstream library grew after the translation. Not a conflict, but proof the two overlap.

### 101 CineCode (c8a3e75)

- Manual: "HTML/Three.js scenes". README.en.md: Quick mode is one `film.html` using Canvas 2D or three.js and WebGL; Film mode uses three.js scenes. Not Three.js only.
- Manual lists it only under code-only graphics. README.en.md also covers long documentaries (research, source on every claim), music videos on your own song, a film like a reference video, and cutting your own footage (needs Whisper). It spans routes 1, 3 and part of 4.
- Confirmed: "some enforcement hooks are Claude-specific". README.en.md: "the guard hooks ... run only in Claude Code"; `make.py` and `qc.py` checks run everywhere. SKILL.md frontmatter registers UserPromptSubmit, Stop and PreToolUse (matcher `*`) hooks.
- Confirmed: Chrome, Python, Node and FFmpeg. Versions: Node 22+, Python 3.9+. Narration credentials are optional (Gemini free tier, ElevenLabs, or the system voice).
- Missing from the manual: "a whole film made on Windows is not tried yet" (README.en.md Requirements); hooks need Claude Code 2.1.295+; three.js loads from a CDN at render time.
- License question, resolved at merge: `styles/LICENSE-lemo-opuscar` (MIT, Copyright (c) 2026 LemoLab) covers 51 vendored style recipes, while the catalogue's `lemo-opuscar` record says CC BY-NC 4.0 for docs and prompts. Lemo Opuscar was plain MIT until its 2.0.0 release on 2026-11-12 and says earlier versions keep the license they were published under (its LICENSE history, read 2026-11-30), so both statements are true of their versions.

### 102 Every Frame is Code (603357f)

- Manual is silent that the packaged skill is named `motion-kit` (README title, SKILL.md `name: motion-kit`, install path `~/.claude/skills/motion-kit`). The repo and README banner use "Every frame is code".
- Manual: "use seeded randomness and precomputed state for simulations". Confirmed in spirit. But 01-pipeline.md says "the render script proceeds sequentially, so this works". `render/render.mjs` at that SHA splits the film into chunks and runs several browsers (default a quarter of the CPU cores, 1 to 6). A stepped simulation breaks unless `--workers 1` or cached checkpoints are used. Treat upstream's pipeline note as wrong for the default settings.
- Contract is `window.__meta`, `window.__draw(t)`, `window.__ready` (README, render/README.md), not `window.__scene.seek(t)`. kit/framecap needs a shim.
- Confirmed: shared audio events ("The Web Audio score reads the same event list as the drawing code").

### 103 Marketing Videos (696073f)

- Confirmed: Remotion scaffold, Higgsfield footage, licensed music, code-only examples first ("Both example films need no AI provider, no MCP server and no credits").
- Manual says verify Remotion licensing. README.md says only "The Remotion side is free, it is your own CPU", which is not a license statement. Verify remotion.dev/license separately.
- Not in the manual: five skills, 11 invariants (CLAUDE.md) such as "No AI video clip is generated before a human approves the still", 16:9 and 9:16 from one scene tree, supersampled delivery; WebGL stills are blank without `--gl=angle` (docs/gotchas.md). Music is licensed only while you subscribe and must stay out of Git (README License).

### 104 Cinematic Video Skill (0fbcccc)

- Manual: "treat score synthesis as optional". SKILL.md makes the numpy score Phase 5 and `template/tools/build.sh` runs music before the QA gate. It is skippable by editing the build, not optional by design.
- Manual: "Verify claims". SKILL.md Phase 2 requires a source for every date and number, but only layout is automated (`qa.mjs`, FAILS 0). No tool checks facts.
- New caution: Phase 2 says an upbeat film "may skip lawsuits or shut-down products" and tells the agent to report exclusions. Fact-checked is not balanced.
- Chinese-first defaults: Noto Sans SC, trigger words, `output/时间线_vN.md`. SKILL.md and README.md are English.
- Remotion license wording: README says free for individuals and small teams, a company license for larger companies. The catalogue's cinetic record says "up to 3 people". Use remotion.dev/license, not either summary.

### 105 Video Motion Craft (c17ab30)

- Manual treats it as an independent "motion and editing skill". README.md and THIRD-PARTY-NOTICES.md: "Assembled from four open projects"; the largest part is video-shotcraft's case law (Apache-2.0, translated). The other three are MIT. Licensing therefore mixes MIT and Apache-2.0.
- SKILL.md says "Load ALWAYS before the first line of video code" and lists broad triggers. That is the competing-skill risk the manual warns about, and it overlaps video-shotcraft directly.
- Confirmed: Remotion plus FFmpeg and Whisper. Rule 11 bans `Date.now()` and `Math.random()`.

### 106 Motion Lab (06daab8)

- No license file in the pinned tree (TREE.txt has none; GitHub's label is null; the license API answers 404). The manual does not mention it. Recorded as "No license file in the pinned tree".
- Confirmed: Remotion for final video, Motion Canvas separate with its own tsconfig, Satori and resvg for static images, paused GSAP with `tl.seek(frame / fps)`, `@remotion/three`.
- Not in the manual: "There is no test suite"; vendored official `remotion-dev/skills` (skills-lock.json) with unknown terms; whisper.cpp v1.9.5 is cloned and built, models (0.5 to 1 GB) are downloaded from Hugging Face; ThreeScene downloads an HDRI at render time; Persian is the default transcription language.

### 107 ESCAPEMENT (02cf7a4)

- Manual: "36-second short". README.md says 36 s. `edit/edl.json` conforms 877 frames at 24 fps (36.54 s) from 27 of 30 shots. `shotlist.json` totals 1082 cut frames (45.08 s). `BRIEF.md` says about 42 s.
- Manual: "some costly cloud shots were dropped or simplified". README: 4A (cloud emergence) and two temple close-ups, 4D and 4E, were cut; the later cloud rework in `act4_temple.py` was too heavy and the earlier cloud deck was used.
- Confirmed: "fast-motion shots were rendered at 83% resolution and 16 samples", then upscaled.
- Not in the manual: Windows only (README Requirements; `rb.py` uses `tasklist`; `stay_awake.ps1`); Blender 5.2 with EEVEE; one Blender process at a time after a 0x119 bluescreen; 6-hour job timeout; made by Claude Code (Opus 5.5).
- Manual: "do not redistribute its sound assets". The repository contains no audio files; `audio/manifest.json` lists them. The Mixkit license forbids standalone redistribution (README).
- The film's own license is not stated apart from "Code: MIT". Release assets were not inspected.

### Claims confirmed that were uncertain

- Pixel equality across GPUs or browsers is not guaranteed: kit/framecap's README says byte stability only on the same machine, browser build and backend.
- "Marketing Videos documents external AI footage and subscription music": confirmed in README and `.mcp.json.example`.
- "Cinematic Video Skill shares a timeline between picture and music": confirmed (`timeline.json` is "the single source of truth").
- Motion Lab keeps pipelines separate: confirmed by its README table.

## V10: character studio

1. **Effekseer and glTF.** Manual (section 6): "do not assume a GLB contains the effect project"; row 115: "glTF does not carry arbitrary effect graphs." Confirmed for Blender's exporter. But `Dev/Editor/EffekseerCore/Exporter/glTFExporter.cs` at b570008 writes a glTF with `extensionsUsed: ["Effekseer"]` and a node binding, so Effekseer's own editor can put an effect in a glTF that only an Effekseer-aware loader reads. Add that nuance.
2. **Effekseer branch and runtimes.** Manual: "effect editor/runtime." README at b570008: "master branch is the development branch. Please don't use master branch for production" (master is 1.8 WIP; branches 1.3x to 1.7x listed). It links runtimes for Unity, Unreal, Godot (repository named `EffekseerForGodot3`), Cocos2d-x and DXLib and lists WebGL, but names no Three.js adapter and no Godot 4 repository. The manual's "Godot or Three.js" targets are unverified.
3. **FreeMoCap Blender export.** Manual: "its documented Blender export currently distinguishes MediaPipe from other tracking outputs." Confirmed (`blender-export.mdx`: "MediaPipe only (for now)"). Add: the export builds a skeleton mesh from keypoints (`mediapipe_body_3d_xyz.npy` and others) plus camera frustums, not an armature, so the row-113 "supported Blender export" is not a rig and retargeting is mandatory. No BVH, FBX or armature code appears in the 18901a2 tree.
4. **FreeMoCap maturity and docs.** Manual does not say the pinned version is `2.0.0-alpha.26` (pyproject), that the post-hoc guide calls it an alpha, or that the docs site says "A robot wrote these docs." README quickstart says Python 3.9 to 3.11 but pyproject requires `>=3.11`; README says the server is on `localhost:8005`, code prefers 53117 (`server_constants.py`). Post-hoc 3D Reconstruction settings are not passed into the pipeline in this build.
5. **FreeMoCap telemetry.** Intro says no login or internet is needed after model download. Code: `read_telemetry_enabled()` "Defaults to True if no config file exists"; an `app_opened` event with OS, CPU count and RAM goes to skellypings. Opt-out exists.
6. **Rokoko license and versions.** Manual: "hardware and commercial service requirements are independent of the plugin licence." Confirmed. Add: README badge says MIT, `LICENSE.md` is LGPL-3.0. README says Blender 2.80+, `__init__.py` refuses below 3.3 (soft minimum 4.4), and `version_compatibility.json` lists 1.4.4 for Blender 3.3.0 to 5.2.99 (so Blender 5.2.2 is in range).
7. **Rokoko behavior the manual omits.** `core/library_manager.py` runs `pip install --target` and retries with `sudo` on non-Windows; `core/login_manager.py` sets an unverified default HTTPS context at module level and embeds an AppSync API key; a recorder converts live data to keyframes at the receiver FPS (this is the manual's "record or bake validated takes").
8. **glTF-Blender-IO.** Manual: "Use Blender's bundled glTF exporter ... instead of installing a separate copy." Confirmed (README: "Blender 2.80 and higher bundle this addon"). Add: the pinned main branch is add-on 5.4.23 with `blender: (5, 3, 0)`, newer than the catalogue's Blender 5.2.2, and GitHub's "latest release" is 2.79 (2020), a stale label. Manual: "Export only necessary deform bones." The default is the opposite: `export_def_bones` is False; `export_extras` and `export_apply` are also False; influences default to 4; animation mode is `ACTIONS`; force sampling and optimize animation size are on.
9. **Sockets.** Manual: "Rigid armour may be parented to bones." Confirmed in the exporter: `blender/exp/nodes.py` `get_objects_parented_to_bones` writes bone-parented objects as children of the joint node. With `export_extras`, custom properties on objects, bones and actions become glTF extras. No timeline-marker export appears in `animations.py` or `action.py`, so event times need a manifest.
10. **GameRig.** Manual: "Rigify-based export-oriented deformation hierarchy." Confirmed. Add: README scopes it to Blender 4.5.4 LTS and 5.0 ("other versions might be compatible"); `__init__.py` declares blender (4, 5, 4); it overrides name-mangled private Rigify `Generator` methods, which the author says Rigify updates can break. The catalogue's Blender 5.2.2 is outside the stated range.
11. **BlenRig.** Manual: "upstream version and biped limitations matter." Confirmed. `bl_info` is version (5,0,0), blender (5,0,0), "BlenRig 6", the readme heading says "(Beta) ... Blender 5.0+". The same readme's intro still says "Blender 3.1+ families" and its changelog says Blender 3 and prior are unsupported. `LICENSE` is GPL-3.0; file headers say GPL v2 or later. Baker operators are "Bake current pose to armature" and "to mesh". Repo is about 400 MB and commits `.pyc` files.
12. **Hunyuan3D-2.** Manual: "Verify checkpoint variant, hardware and licence; compare with Hunyuan3D 2.1." Confirmed. Numbers: 2.0 is 6 GB shape and 16 GB shape plus texture; 2.1 is 10, 21 and 29 GB with a 2B PBR Paint model. License is the Tencent Hunyuan 3D 2.0 Community License (GitHub label NOASSERTION; HF `license:other`): excludes the EU, UK and South Korea; over 1 million monthly active users needs a separate grant; outputs may not improve other AI models. The 2.0 README's model zoo lists 2.1 checkpoints at 3.0B, while the 2.1 README says 3.3B. `api_server.py` defaults to host 0.0.0.0, port 8081, CORS `*`, no auth; the README example uses 8080. The 2.0 tree has `blender_addon.py`; the 2.1 tree has none.
13. **TRELLIS.** Manual: "compare with TRELLIS.2 rather than chaining blindly." Confirmed. Existing id `trellis-2` is a separate repository (4B, 24 GB, PBR). TRELLIS v1: 1.2B image model, at least 16 GB, tested on A100 and A6000, Linux only tested, CUDA 11.8 or 12.2, outputs Gaussians, radiance field and mesh, GLB with baked texture. README: image conditioning is always recommended over the text models. ComfyUI-3D-Pack supports v1 only (per the trellis-2 record).
14. **TripoSR.** Manual: "Distinct from TripoSG." Confirmed. TripoSR: about 6 GB, under 0.5 s on an A100 (author-reported), OBJ by default with vertex colors, `--bake-texture` for an atlas, MIT. TripoSG (performance area's record) is a separate 1.5B shape model. TripoSR's Hugging Face card points to SF3D as the newer model. `run.py` falls back to CPU.
15. **Taichi.** Manual: "Not a ready-made VFX editor ... explicit adapter." Confirmed: no Blender or glTF integration in the ba0e81d tree. Python support is stated three ways (README 3.6 to 3.10, `setup.py` >=3.9 with classifiers to 3.11, PyPI 1.7.4 wheels cp39 to cp313 on 2026-11-30). `version.txt` reads v1.8.0 while the latest release is v1.7.4. `_version_check.py` posts version, platform, Python and a stored UUID to metadata.taichi.graphics at most daily; `TI_SKIP_VERSION_CHECK=ON` disables it. The C API docs say "still under development and subject to change."
16. **Motion sources (manual section 5).** "Compare with MoMask and 4D-Humans." From their pinned READMEs: MoMask writes joint positions `(frames, 22, 3)`, BVH and MP4 at 20 fps with naive foot IK variants, and its author reports Rokoko retargeting "usually leads to large error on foot"; 4D-Humans writes a `.pkl` of SMPL pose and shape tracklets, needs a separately registered SMPL download and has no BVH. These facts belong to the performance area's records; the studio guide cites them.
17. **Confirmed, no change:** roles and gates (section 4 table); one write authority per scene; "gameplay physics owns actual movement"; "this is a fictional character VFX workflow, not real propulsion engineering"; React Three Fiber is optional; never store biometric data in public repositories.

## V13: draw to post

1. **mg-styles-15, style families.** Manual says the families include "line boil, vector, isometric, 3D, morph, collage, sticker, HUD, glass, geometric, retro, pixel, liquid and caption-led" (14 names). README.md at 51703de lists 15 films and the missing one is line art (`02-line-art`, ATELIER LINEA). The 15 are line boil, isometric 2.5D, flat vector, line art, 3D render, shape morph, sticker explainer, cyberpunk HUD, collage, aurora and glass, Bauhaus, synthwave and VHS, pixel art, liquid motion and variety captions (9:16). Count of 15 confirmed (15 demo folders and 15 prompts).
2. **mg-styles-15, facts the manual omits.** Each film is 10 seconds, made by Claude Opus 5.5 writing code (README.md). Node must be 22.12 or later and Python 3.11 or later; Chrome is found only at the default macOS path unless `MG_CHROME` is set (README.md, harness/render.mjs). Repository is about 570 MB. Author-reported jury scores are 7.57 to 8.21 out of 10 (README.md); the manual's "AI ratings" caution is confirmed.
3. **mg-styles-15, determinism.** Manual says "deterministic render". README.md at the pin: soundtrack scripts are deterministic in one environment, but rerun with the pinned requirements only 4 of 15 match the published audio within the least significant bit and 11 differ. harness/render.mjs notes about 38 to 51 dB PSNR between NVIDIA Linux and Mac renders. Reproducibility is measured, not byte identity.
4. **anidoodle, "32 drawing approaches".** Confirmed as 32 styles: `skills/anidoodle/references/styles/INDEX.md` lists 32 rows and the README table has 32. Two inconsistencies upstream: the README text says "Thirty-one full recipes", and `references/styles/` holds 30 per-style recipe files plus INDEX.md, with none for crayon (`balloon`) or single-line engraving (`mellan`). Record as 32 styles.
5. **anidoodle, scope.** Manual calls it a "code-native illustration skill and runtime". The README also documents composed music (21 genres), narration with cloud and local voices, a launch-film kit with shipped captions, 3D films through three.js, interactive web elements and drawing lessons. Illustration and loops are one slice.
6. **anidoodle, "supported alpha WebM".** Confirmed: `references/formats.md` lists WebM (VP9) with alpha kept and APNG for "alpha loops that play in every browser". Neither claim covers a specific player; confirm alpha in the target.
7. **anidoodle, rights.** Manual: "Apache-2.0; check assets, fonts and audio separately". Confirmed, and NOTICE adds: the optional 373 MB sound pack (not in the repository) uses CC0 samples (VCSL) and CC BY 4.0 room impulse responses (OpenAIR, University of York) whose attribution must travel with redistribution; the Van Gogh reference image is public domain and outside the Apache grant. The repository carries no other images, fonts or audio apart from three named exceptions (three.js, Poppins Bold under OFL 1.1, baked narration takes) per `references/determinism-and-contract.md`.
8. **anidoodle, determinism.** Manual cautions against assuming byte-identical outputs across devices. Confirmed and sharper: the README says every render is identical "byte for byte", while `references/determinism-and-contract.md` sets the working bar at matching hashes first, then PSNR above 45 dB, records one probe frame that differed by a few anti-aliased pixels across page counts, and records one first cold run that failed 0 of 12 and could not be reproduced.
9. **papercraft, runtime.** Manual: "Python/Playwright capture path, verify dependencies and FFmpeg". Confirmed and specific: Python 3 with numpy and Pillow; capture.py needs Playwright with Chrome and ffmpeg; the template import map loads `three@0.187.0` from cdn.jsdelivr.net at run time; the fast capture path uses Chrome's WebCodecs encoder on the GPU and falls back to PNG screenshots.
10. **papercraft, validation.** Manual: "validate intersections and framing". Upstream documents a check that the hero's cards do not cut into each other, look metrics from `measure.py`, an ffprobe frame-count check and `checkContinuity` for cuts and loop seams. It documents no rigidity or general collision check for fold sequences. kit/popup fills that gap.
11. **papercraft, fabrication.** Manual says visual fold plausibility does not certify a printable pattern. Confirmed from upstream's own SKILL.md description: "Not for real folding instructions, printable craft patterns".
12. **papercraft, assets.** Manual: "review referenced assets separately". Confirmed: `assets/gallery/` holds five worlds from the source game (with close-ups) and sixteen generated direction frames, shipped as a quality bar; the README says none of it is content to copy. Engine ports (Godot, Unity, Unreal, Blender) in `references/engines.md` are marked "porting notes only, not tested".
13. **Excalidraw.** Confirmed: MIT; open `.excalidraw` JSON with PNG, SVG and clipboard export; no timeline export documented. Added facts: latest GitHub release v0.18.1 (2026-04-21) while master moved on to the pinned commit; Node 18 or later for development; a separate `@excalidraw/cli` renders drawings to PNG with npx and converts Mermaid; the hosted app has generative AI and Excalidraw+ has an MCP server and REST API behind an account.
14. **Lottie Web, status and scope.** Confirmed MIT player. Added: package.json says 5.13.0 and the pinned commit is from 2024-11-19; GitHub shows no release and the last repository push is 2025-09-01. README lists image sequences, videos and audio as unsupported and warns against negative layer stretching. `setSubframe` defaults to true, which matters for frame sampling. No reduced-motion handling is documented. The repository carries a 19.7 MB `bodymovin.zxp`.
15. **Lottie Web, identity.** Manual interprets the truncated URL as `airbnb/lottie-web`. The repository exists and matches a browser player, so the pin stands, but the original truncated URL was never seen. Keep it labelled as an interpretation. The README names separate Android, iOS, React Native and Windows runtimes as other repositories; they stay out of the registry.
16. **rembg, default model and license.** Manual: "individual model weights/asset rights must be checked". Specific: the default model is bria-rmbg (RMBG-2.0), about 1.02 GB, under a BRIA license that requires a paid agreement for commercial use (README.md, Models). Python is `>=3.11,<3.14`. Latest release v2.0.88 (2026-11-24). `-dc`, `-a`, `-vm` and `-ppm` are documented edge modes; `-dc` and `-a` are alternatives, not layers.
17. **rembg, video.** Manual: "video extraction requires separate temporal-consistency checks". Confirmed: `rembg b` streams RGB24 frames from ffmpeg frame by frame, with no temporal model documented. Also documented and absent from the manual: cloud backends (withoutbg, atlascloud) that send images to third parties, and an HTTP server (`rembg s`, example binds 0.0.0.0, URL fetch parameter).
18. **unslop, tests.** Manual: "Approved audit → scoped patches → before/after render and functional/accessibility tests". Upstream documents render comparison, a checklist, contrast at 4.5 to 1 and a visible focus ring. SKILL.md, README.md and the four reference files read (tokens, signs, visuals, effects) never mention reduced motion, screen readers or running tests. Those gates belong to the catalogue.
19. **unslop, agents.** Manual: "Inspect skill and agent compatibility". README names Claude Code, Codex and Google Antigravity. Hosts beyond those are not documented.
20. **unslop, license.** Confirmed CC BY 4.0 (LICENSE, README.md, SKILL.md metadata, CITATION.cff, plugin.json). Required credit: Damir Sokolovsky (@heydamir) with a link to https://github.com/heydamir/unslop; SKILL.md says "keep this credit in any copy or adaptation", and the story video carries an "unslop by @heydamir" line. CC BY 4.0 section 3 also requires indicating changes and linking the license. Not legal advice.
21. **unslop, documentation link.** Manual's evidence link ends in `?ref=seailife`, a tracking parameter. Records use the pinned README.
22. **Manual numbering.** Manual workflows 59 to 63 are catalogue Workflows 29 to 33 here. Manual-wide totals ("131 GitHub references", "63 workflow patterns", "29 embedded Mermaid diagrams") were not re-counted for this area; this area adds 7 records, 5 workflows and 8 diagrams.
23. **Template.** `illustration-motion-spec.json` and its schema keep every field. Changes: `color_space` is the preferred spelling and `colour_space` stays accepted (exactly one must appear); optional `render.matte` names the color an opaque output is flattened over (the example had `alpha: straight` and only an opaque MP4 output); cross-field rules refuse `validated` with any `not_run` or `fail`, and refuse a duplicate terminal frame or a passing loop seam on a non-loop. The first-version example validates under the new schema; the new example does not validate under the old one. Checked with Python jsonschema: 20 checks, all as expected.

Confirmed that the manual left uncertain: Node 20 or later for anidoodle; Apache-2.0, MIT, MIT, MIT, MIT and CC BY 4.0 code or content licenses by LICENSE file; papercraft's documented JS templates for 3D and 2D; mg-styles-15 fonts not bundled; Lottie's Bodymovin route needs After Effects only for authoring.

## V14 and V15: learning and runtime proof

### Reference 151, CraftBench-UE

| Manual or source file says | Evidence says |
| --- | --- |
| SOURCES_V15: "Direct GitHub fetch failed; candidate URL" | The repository resolves and is pinned. `main`, 3,353 files in the tree, last push 2026-09-22 |
| SOURCES_V15: "MIT licence reported by index" | Confirmed, with a boundary. LICENSE is plain MIT (c) 2026 ramenvr. THIRD-PARTY.md section 2 keeps 87 committed Epic template source files and 881 restored content files (about 260 MB) under the Unreal EULA |
| SOURCES_V15: 46/70 and 25/70 "not independently checked against the full paper" | **Confirmed in the paper** (section 5.1, Tables 3, 8, 9). Author-reported, not reproduced here |
| 30.0 and 42.9 points | Confirmed in the abstract and Table 9 (46 against 25, and 50 against 20, of 70) |
| 42.2% and 50.0% | Confirmed in the abstract and Table 14: 19 of 45, and 20 of 40, on-time Blueprint submissions on the ten pairs that passed asset checks |
| "70 tasks, seven models; ten matched gameplay tasks" | Confirmed. The pinned tree has exactly ten names present as both -cpp and -bp. It also ships 47 tasks outside the study: 117 in all |
| Article title: "Opus 5.5 ... Writes Blueprints Thirty Points Worse" | **Not supported.** The seven models are Sonnet 5, DeepSeek V4 Pro, Gemini 3.7 Flash, GPT-5.6 Luna, GPT-5.6 Sol, Grok 4.6 and GLM-5.3 Flash. No Opus. SOURCES_V15 already says "not an Opus-only result"; the stronger fact is that Opus is not in it at all. Thirty points is the seven-model total |
| Manual treats the paper as reproducible from the repository | Not from this commit. README: "No run results of any kind ship in this repository". Paper appendix B.2 says the release includes retained submissions and analysis code; the pinned tree has neither |
| Implied: the gap is Blueprint against C++ in general | Scope is narrower. One attempt per cell, a prompt limit of one play test, 40-minute limit, Unreal 5.8 on Windows through Claude Code, MCP2 made by the authors' organization, tool permissions differ. After the limit 7 and 10 more Blueprint runs passed. Files and shell alone already gave 45/70 in C++. Basic graph tasks and repairs passed 34/35 under both tool sets |
| Not in the manual | CB's default agent ceiling is 1,200 s (docs/RUNNING.md). The paper scores at 40 minutes and stops at 60. A default run is not comparable |
| Not in the manual | CB upstream inconsistencies: THIRD-PARTY.md cites a scope note at the bottom of LICENSE that is not there; l2_pie.py's docstring says -ReportOutputPath while its code passes -ReportExportPath; README lists five arms, THIRD-PARTY.md and CONTEXT.md three |
| Registry field "Python" language, "Benchmark and evaluation harness reference" | Kept. Harness is Python standard library only; optional psutil; the dashboard has its own UI requirements |

### Reference 150, Unreal Engine

| Manual or source file says | Evidence says |
| --- | --- |
| Gated by account linkage and EULA, not open source | Confirmed. `gh api repos/EpicGames/UnrealEngine` returns 404; EpicGames/.github profile README at b778561b says account linkage and license acceptance are required, and that unclear repositories should be treated as EULA-gated. EpicGames/Signup page agrees (it does not mention the EULA itself) |
| Unreal MCP "indexed as 5.9; experimental toolsets include Blueprint creation and automation testing" | Confirmed for 5.9. Also: a separate 5.8 page exists, Experimental, with Auto Start Server **off** and manual enabling; 5.9 enables the plugin and auto-start by default. 5.8's overview lists automation tests but not Blueprints; the paper's 5.8 runs nevertheless wrote Blueprint graphs directly in 95 of 175 runs |
| Article section 1 (recovered here): the plugin does not reach compiling or Live Coding | **Contradicted.** Epic 5.8 API documents `ULiveCodingToolset::CompileLiveCoding`, AICallable, "Triggers a Live Coding compile and waits for the result". It is not a clean build or a game-target build, so the separate build gate stands |
| Article section 6: seven automation functions in 5.8 | Confirmed: DiscoverTests, ListTests, RunTests, RunTestsByFilter, GetTestStatus, GetTestResults, StopTests (Epic 5.8 API) |
| Article section 3: about thirty PCG tool functions | Confirmed: 30 listed on the UPCGToolset 5.8 page |
| Article section 5: Epic warns large Live Coding changes are unpredictable and crash | Partly. Epic's page ties that warning to Object Reinstancing being **disabled**; it is on by default |
| Manual: "5.9 preview features" treated as a near release | 5.9 is Preview 2. Release notes title "Preview", last updated 11/19/26; Epic's forum post (9 November) says a 5.9 release next year and to test on a copy. The release notes say AllToolsets is on by default in Preview 2; the forum post lists toolset plugins being off in new projects as a known issue |
| Official MCP is 5.8 or later (task statement) | Verified two ways: the 5.7 API plugin index (A to P read) shows no MCP, and the studio PC's 5.7.3 launcher install has 778 plugin descriptors, none for ModelContextProtocol or a toolset registry. "Toolset" matches there are mesh-modeling plugins |
| PCG and Python present at 5.7 | Verified on disk: PCG is not marked beta or experimental (off by default); Python Editor Script Plugin, Editor Scripting Utilities, PCG Python Interop and Gauntlet are marked beta; AIAssistant is experimental and off |
| Editor Python is not gameplay scripting | Confirmed on the 5.7 and 5.9 pages: not available in PIE, standalone or cooked builds. Python 3.11.8 bundled |
| PCG workflow page "indexed as 5.9" | Confirmed. It says the server does not start by itself, which disagrees with the 5.9 MCP page. Semantic Search needs an embedding API key; the page does not say what data leaves |
| Epic staff tutorial l0R8y on a personal Python bridge | **Not confirmed.** The page returned no body here. Nothing in this area relies on it |
| License notes | Royalty figure (5% over 1 million USD) is from Epic's GitHub profile README. The EULA page returned HTTP 403, so seat fees and other terms are not recorded |
| Registry status | verification_status "unavailable", inspected_commit null, documentation_sources from pages fetched here plus the pinned .github profile README |

### Source recovery

| Package says | Here |
| --- | --- |
| V15 article recovered as sections 1 to 3 only | The exact-ID mirror (nitter.gq) fetched in full: seven sections. A third-party mirror read through a summarizer; treat wording as paraphrase. Sections 4 to 7 (rebuild latency, Live Coding, "agents check that the asset exists", summary) are used only where Epic or the paper confirms them. Its build-time, shader and cook figures are **reported, not confirmed** |
| V14 article recovered as indexed excerpts | The teapaw.org mirror fetched in full: nine steps and a bonus. Figures (122,818 views, 10-minute build, 2,160 frames, 95,245 changed pixels) are author-reported. Its `seek` replays the tour from zero, a stepped clock in the time contract's terms |

### V14 and V15 package artifacts

| Package artifact | Finding | What replaces it |
| --- | --- | --- |
| templates/interactive-lesson.schema.json | Accepts `"model": "passed"` with no evidence, an empty expected case, min above max, unknown fields, an expected case naming an unknown input, and a blank assumption (tested with jsonschema). Has no outputs, omissions, controls, prediction or invalid cases | templates/interactive-lesson.schema.json, templates/interactive-lesson.json. 17 planted defects rejected |
| V14 gear model | Pure in (inputs, t), but a tooth change while running recomputes the past: 40 to 41 teeth at 10 s and 60 rpm moves the wheel 43.9 degrees. The "zero speed" test wraps the value in Math.abs, which hides the negative zero | The contract makes the author choose an input-change policy, and the example has a case for it |
| templates/unreal-runtime-contract.example.json | No schema, free-text statuses, no cases, no variants, no build hash, one line | templates/runtime-contract.schema.json and a rewritten templates/unreal-runtime-contract.example.json. 16 planted defects rejected |
| examples/v15-runtime-gate | Accepts any non-empty string as evidence_ref, as its README states. Sound as a report shape | kit/runtimegate. Not copied |
| V15 sentence "The new GitHub references as optional tool-selection inputs" and "IDs 132 to 149 reserved" | Kept. IDs 150 and 151 used | |

### Anatomy (63)

The record was corrected from this review: the project-scoped install command is documented, Node needs differ between the kit and the CLI, the pinned tree is 27.6 MB, publishing sends more than the figure, and its motion runs on a wall clock. See the [guide](repositories/anatomy.md).

## V16: world building

### Findings where the manual and the pinned evidence differ

1. **Google 3D Tiles and Blosm (manual: Blosm "inspect imported geometry then export a simplified game/cinematic mesh").** Google's Map Tiles policy page, read twice, bars pre-fetching, storing or caching except as the terms allow, limits use to visualization, names building 3D or terrain models from its content as not allowed, and lists offline use as not permitted. Blosm itself records tile copyrights but grants no rights. Workflow 42 therefore routes real terrain through a licensed DEM and says not to plan on exporting Google tiles. Needs a human or legal check before any use.
2. **Pascal Editor Node version (manual: "Node >=22.13 in inspected snapshot").** Pinned package.json engines and SETUP.md: `^22.23.4 || ^24.22.1 || >=26.12.1`; Node 23 and 25 are unsupported. The CLI README says the initial supported release is macOS, one Linux arm64 container passed, and it is not an x86_64 or Windows result.
3. **Pascal exports (manual: "export only supported formats").** The headless MCP server's `export_glb` returns `not_implemented` (packages/mcp/README.md Limitations; skills/pascal-3d/SKILL.md says report it as unsupported). The browser editor's `ModelExportFormat` is `glb`, `usdz`, `stl`, `obj`, `ifc`, `print-stl`, `print-3mf` (packages/editor/src/lib/model-export.ts). `export_json` serializes the scene graph.
4. **Pascal scene graph.** Confirmed as documented: flat `Record<id, Node>` with `parentId` and `children`, type-prefixed ids, metadata field (docs/architecture.md). Adds: IFC import through @pascal-app/ifc-converter; headless mode does not regenerate derived geometry.
5. **Pascal WebGPU, services, telemetry.** WebGPU confirmed (viewer README, architecture doc; no fallback stated). Local CLI needs no account and keeps projects in `~/.pascal/data/pascal.db`; hosted workspace and Architect credits are separate. No analytics package in apps/editor/package.json; network calls were not audited. The CLI downloads a runtime of about 126 MiB compressed, SHA-256 checked.
6. **Arcada (manual: "React/Pixi.js application; inspect actual data format and maintenance").** Needs a separate backend, arcada-backend (Express, MongoDB, port 4133), for the furniture catalog and door and window data. Save format is JSON named floor_plan.txt: wall nodes and links, furniture with texturePath, x and y in Pixi pixels (100 per meter), width and height in meters; no 3D export, no heights. Maintenance: last push 2026-10-14, no releases, backend last pushed 2023-11-09 (GitHub metadata, not pinned). The committed .env sets API_URL while the client reads REACT_APP_SERVICE_URI.
7. **KayKit Furniture Bits (manual: "50+ assets, CC0").** 53 models per format: glTF (external .bin and PNG), OBJ (+ .mtl), FBX in two folders. One 1024 by 1024 atlas. LICENSE.txt is a CC0 notice, not the full text, hence GitHub's NOASSERTION. Pivot at floor level; the couch is 3.0 units wide, so one unit is not one meter.
8. **KayKit City Builder Bits (manual: "32+ models, shared atlas, OBJ/FBX/GLTF").** README says 32+, the tree has 41 models in the glTF and FBX folders and 61 files in OBJ (20 separate wheel meshes; in glTF the wheels are child nodes). Tiles are 2 by 2 units and 0.1 high; `_withoutBase` buildings start at y 0.1.
9. **BlenderGIS (manual: "OpenTopography API key required for its service").** Confirmed (README). Declared Blender: 2.83 minimum and the add-on raises an error above major version 5. Default DEM servers are OpenTopography SRTM 30 and 90 m and GMRT (plain http); SRTM is refused above 60 N and below 56 S. EPSG:4326 is labeled not for scene CRS. Basemap list includes direct Google and Bing tile URLs with referer headers. License GPL-3.0 (headers say version 3 or later).
10. **TouchTerrain (manual: "STL has no reliable units or CRS; watertightness").** The README states the mesh file cannot contain the CRS and x and y are millimeters on the plate. It makes no watertight claim; `clean_diags` removes cases leading to non-manifold edges. Local GeoTIFF mode (`importedDEM`) needs no Earth Engine. License is a two-line GPL v3 notice. Earth Engine's own terms (read) limit free use to non-commercial or government research. `use_geo_coords: "centered"` is documented as working with BlenderGIS.
11. **EZ-Tree (manual: "verify export, licensing, determinism, textures, shaders").** Determinism confirmed: own RNG seeded from `options.seed`, no `Math.random` in tree.js, changelog says output per seed is bit-identical across the refactor. GLB and PNG export exist only in the demo app (GLTFExporter in src/app/ui.js), not the library. The library bundles no textures since the 2.0.0 changelog entry; demo bark textures are CC0 (ambientCG) and Git LFS pointers in the tree; leaf textures are under the project license. The changelog dates 2.0.0, with the LOD API, 2026-07-16, but npm's latest, the newest tag and package.json are all 1.1.0 (checked 2026-11-30).
12. **Goxel (manual: "confirm export format").** The code registers glTF and GLB (palette texture, simplify option), OBJ, PLY, vox, qubicle, gox, PNG, PNG slices, text, POV-Ray. README's export list is stale and omits glTF. GPL-3.0 with a commercial license offer. Latest release 0.15.1 (2024-07-28). Language is C (README: C99), not C++.
13. **OpenSCAD (manual: "license, export formats, manifold").** GPL-2.0-or-later with a CGAL linking exception (GitHub shows NOASSERTION). At the pinned commit the default 3D backend is Manifold (`--backend`), CGAL is "old/slow". Export: STL, OFF, OBJ, 3MF (colors, unit enum), DXF, SVG, PDF, PNG, POV, WRL; import STL, OFF, OBJ, 3MF, DXF, SVG, JSON. Latest stable is 2021.01 (no Manifold); 2026.11-RC0 is a pre-release (2026-11-07).
14. **Meshroom (manual: "photogrammetry pipeline; GPU/CUDA").** The pinned repository describes itself as a node-based visual programming framework; photogrammetry nodes come from AliceVision, a separate MPL-2.0 repository that must be on PATH. CUDA is not stated in this repository (a plugin manifest example shows `CUDA >= X.X`). AliceVision's INSTALL.md (default branch develop at f450d62, not pinned) lists Cuda 11.0 or newer for feature extraction and depth maps. No sample data in the pinned tree. MPL-2.0 confirmed. A splat plugin (MrGSplat) overlaps Gaussian Splatting; the manual treats them as different steps.
15. **SuperSplat (manual: "exact import and export formats").** Import: .ply, .splat, .ksplat, .spz, .sog, animated .gsaf, .ssproj, bundles (SOG meta.json or lod-meta.json, LCC .lcc and .lcc2), camera poses from COLMAP images.txt or JSON. Export: PLY (optionally compressed), SPLAT, SOG, SPZ v3 or v4, standalone HTML or ZIP viewer. WebGPU only (`deviceTypes: ['webgpu']`). Adds 32 WebMCP tools and publishing to superspl.at with a token. Not a mesh converter, as the manual says.
16. **Material Maker (manual: "export targets, Godot version, library licenses").** Godot 4.7 (project.godot; changelog upgrade to 4.7.2); latest release 1.8. Material export targets in material.mmg: Blender (images only), GLTF/Plane, Godot 3 Spatial, Godot 4 ORM, Godot 4 Standard, Unity 3D, HDRP, URP, Unreal 4 and 5. The doc page still describes Godot export as a SpatialMaterial .tres. MIT; no per-material license metadata in library/base.json and no license text beside the bundled HDRIs.
17. **model-viewer (manual: "AR modes and what each needs").** `ar-modes` default `webxr scene-viewer quick-look`. WebXR needs the hit-test API; Scene Viewer is Android only through the Google app and gets a remote URL (blob URLs are not passed, so only the base model of a multi-model page); Quick Look uses `ios-src` or a USDZ generated in the browser. Peer dependency `three ^0.183.0` (0.183.x only), unlike the three r187 used by other pages here. Default Draco and KTX2 decoders load from gstatic.com.
18. **Manual workflow numbers 74 to 79** are catalogue workflows 40 to 45 (38 and 39 reserved). The manual's fixture labels axes "ENU"; the runtime mapping (x, y, z) = (east, up, -north) was checked as right-handed.
19. **Source attribution.** The post URL is not established and the post was not fetched. The six workflow patterns are the user's synthesis (SOURCES_V16.md).

### Confirmed, with some uncertainty in the manual

- KayKit packs are CC0 and the paid extras are separate and unread. Blosm base and Pro differ, and Pro adds textured buildings, forests, trees and satellite imagery. BlenderGIS needs a key for OpenTopography. SuperSplat PLY holds splat attributes. model-viewer is not a game engine or splat viewer.

## V16.1: directing

### Sources

1. **The article was readable.** SOURCES_V16_1.md says direct requests and mirror pages failed and only indexed excerpts were available. The teapaw.org mirror of post 2124125885632590224 was read in full on 2026-11-30 through a fetcher (article-notes.md): title "Directing Fable 5.2: How to Get a Real Film Out of One Prompt", @0xclayo, "Nov 21" with no year. Third-party mirror, so wording is paraphrase and figures are author-reported.
2. **It is not the source of the 16 world-building repositories.** SOURCES_V16.md attributes that list to this post. SOURCES_V16_1.md withdraws the attribution, and the full text confirms it: the article is about directing code-made films. The list's own post URL stays unknown.
3. **blender-skills is identified.** SOURCES_V16_1.md: "not sufficient to identify a new canonical entry". The page links EL4CTEO/blender-skills, which is already in the catalogue (66).
4. **motion2code is still unconfirmed.** The page names it without a URL. lovisdotio/motion2code matches the description. Do not add it.
5. Repositories linked on the page that the catalogue already holds: excalidraw (127), tldraw (119), penpot, remotion, remotion-skills, hyperframes, blender-skills (66). Linked or named and not counted: greensock/gsap-skills, emollick/ai-portals, bradautomates/claude-video, ChromeDevTools/chrome-devtools-mcp.

### V16.1 statements

| V16.1 says | What was found here (2026-11-30) |
| --- | --- |
| Section 6: "inspect subject regions separately" so camera motion does not hide frozen actors | Necessary, not sufficient. A fixed screen region missed the freeze (2.79 to 2.62 gray). So did a loose 170 px box around the actor (2.78 to 0.78, never below 0.5), because background shows in the corners. A box inside the silhouette that follows the subject found all 119 frozen steps (0.85 to 0.15, and 0.71 to 0.02) |
| Section 6: run FFmpeg freeze detection | Kept as a lead only. At -60 dB and 0.5 s it called a 170 px turning hero on a plain background frozen for all 4 s, and a 600 px one too. It missed a 1 s freeze under grain, and a 12-frame stall |
| Section 6: projected bounds "can overestimate when occluded" | Confirmed, and wider: 747 px box for a 40 px silhouette when turned, 219 px for 66 px when leaving frame. The visible span over-reads as well behind a fence (112 px span, widest piece 30 px) |
| Section 3: compare the loop boundary with ordinary steps and velocity | Not enough for symmetric subjects. A wheel exported 2 frames too long ticks backward with a seam step equal to the ordinary step. kit/loopgate passed all three seam checks. A period rule finds it |
| Section 3: round once from rational beats | Confirmed and quantified: 128 BPM at 60 fps drifts 8 frames in 64 beats if the step is rounded, 16 frames at 24 fps. New: Python `round` and JavaScript `Math.round` disagree on 4 of the 8 half-frame beats |
| Section 3: random access by `renderAt(seconds)` or `renderFrame(index)` | Prefer the index. `floor((n/60)*60)` is not n for 47 of 3,600 frames, and `floor((t - start) * 60)` is wrong for 66 of 360 frames in a shot starting at 2 s |
| Section 6: loudness after the encode | Confirmed: a WAV at -1.8 dBTP became -0.1 (192k) and +0.3 (128k); clipped noise at -1.7 became +1.2 to +2.2 |
| Section 6: -14 LUFS and -2 dBTP as starting targets | They cannot both hold for a quiet film: -24.9 LUFS and -6.2 dBTP needed 10.9 dB of gain, peak +4.7 dBTP. The example contract uses -20 and logs the deviation |
| Section 3: validate encoded sync | Confirmed. MP4 was 1 sample off. Ignoring the edit list, copying the AAC out, or stream-copying to MKV each gave 1,025 samples (21.4 ms, 1.28 frames at 60 fps) |
| Section 8: the validator checks "reported evidence fields" | It reads one pair, `reported_min_width_px` and `required_width_px`. `evidence_status` is never read |
| Section 2: "choose damping", 0.5, 0.8, 1.0 | These are damping ratios, which the text does not say. 0.5 typed as a spring's damping coefficient at stiffness 100 and mass 1 is a ratio of 0.025 |
| Section 2: minimum width 170 px | Needs an axis and a rule for what is measured. The contract names both |
| VALIDATION_V16_1.md: eight tests pass | Reproduced: 8 of 8 on an unmodified copy |

### The package's `validate.py`, run unmodified on crafted inputs

Baseline accepted. Six claims checked:

| Kind | Crafted input | Verdict |
| --- | --- | --- |
| 1 trusts reported numbers | `reported_min_width_px` 999999 in a 1920 frame; required width lowered to 1 with 1 reported | Accepted both |
| 2 overlapping or missing sound | No `audio_frame` on any event; `events` empty; `events` missing; two sounds on one frame; sound 419 frames after its picture; sound 180 frames before it; overlapping `audio_clips` | Accepted all seven |
| 3 wide exception for every shot | Every shot wide with reason "x", `true`, or one space; wide shot with a failing width as well | Accepted all |
| 4 any evidence text | `evidence_status` "passed", "all checks passed and watched with sound", empty, null, 12345, a list, or absent | Accepted all |
| 5 events with no shot | Event naming shot S9 that does not exist; events and shots with no ids at all | Accepted. **Claim 5 is only partly right:** an event cannot fall outside every shot in time, because shots must tile the film (an empty shot list is rejected), but nothing links an event to a shot |
| 6 evidence not bound to a file | `evidence` claiming PASS with no file, or with sha256 "nope" | Accepted both |

Also: `events` or `shots` of the wrong type raises AttributeError instead of returning an error; `fps` 1 and 100000 are accepted; 30000/1001 cannot be written (integers only); an event id of one space, two events on one frame and unknown fields are accepted; a float `fps`, NaN, infinity and `true` as a frame are rejected correctly. Replaced by `templates/director-contract.schema.json` and `scripts/check-director-contract.py`: 6 clean contracts accepted, 81 planted defects rejected for the predicted reason (schema 36, cross-field 40, files 5): kind 1 twelve, kind 2 eight, kind 3 seven, kind 4 six, kind 5 five, kind 6 ten, and 33 others (playback 9, time 11, picture 6, caps and roles 7). Silencing the cross-field layer breaks the self test for 40 defects (28 accepted outright, 12 caught by another layer), silencing the file layer for 5, so the test is not vacuous. The package's code is not copied.

### Confirmed that was uncertain

8 s at 60 fps is 480 frames, last index 479. 120 BPM at 60 fps is 30 frames a beat. x264 picks High profile for 8-bit yuv420p by default. The springs in fixtures/expressive-motion (180/9/1) have a damping ratio of 0.335 and 32.7 percent overshoot, which is the 65.3 px the fixture measured over 200 px. papercraft's 8 to 15 percent overshoot is a damping ratio of 0.63 to 0.52, so it agrees with the article's 0.5 for characters.

Not established: whether the starting numbers make better films; any of the article's cost, effort or rule-count figures; behavior in other players, encoders or FFmpeg versions; the probes on real footage.

### Numbers: the article against this catalogue

#### Agreements

| Article | Catalogue |
| --- | --- |
| H.264 High, yuv420p, CRF 18, AAC 192k, faststart | kit/framecap defaults are the same (`--crf 18`, `-b:a 192k`, `+faststart`); profile follows from x264 |
| Frames 0 to N-1, no copy of frame 0 at the end | docs/illustration-paper/paper-and-loops.md frame table; loopgate `terminalDuplicate` |
| Judge the seam against the loop's own steps | paper-and-loops.md; loopgate `seam` |
| Frame 300 equals frame 300 rendered after 299 | deterministic-frames.md repeat checks; framecap, seekable-scene |
| One timing file first | Time contract, cinetic's `track.py`, code-driven-cinema "audio cues" row |
| -14 LUFS | CineCode and Lemo Opuscar master to -14; exhibit-film says use the platform's. Agrees with V16.1: a starting value |
| Contact sheet every 0.25 s | Huashu Motion's `om qa --sheet` tiles 4 frames a second |
| 0.5 damping for characters | papercraft's 8 to 15 percent overshoot (above) |
| Word and list stagger 40 to 120 ms | papercraft 50 to 100 ms; Video Motion Craft 3 to 6 frames (100 to 200 ms at 30 fps, 50 to 100 ms at 60) |
| Exits 40 to 50 percent shorter than entrances | motionmaxxing: landing decelerates, leaving accelerates |
| Stills approved before motion | Marketing Videos' still gate, workflow 24 and 27 draft steps |
| 120 BPM grid | ESCAPEMENT cue sheet, Cinematic Video Skill |

#### Conflicts, with a recommendation each

| # | Conflict | Recommendation |
| --- | --- | --- |
| 1 | Article 1920x1080 at 60 fps. framecap defaults 1280x720 at 30 fps; films here run at 24 and 30 | Keep framecap's defaults. The contract states size and rate, and the command passes them. 60 fps when motion carries the meaning |
| 2 | Still means: below 0.5 mean gray change between neighbors (article), -60 dB (0.255) against the first frame of the run (freezedetect), an adaptive share of the local median at 320 px (loopgate), more than 3 flat frames (motionmaxxing) | Whole-frame figures are leads. Decide per region with a mask that follows the subject, against declared holds. Use the article's 0.5 and 30 frames only inside that region |
| 3 | The article's own numbers: hold a full beat (30 frames at 120 BPM, 60 fps) and flag 30 still frames | Every hold is declared with a reason, at most half of the film |
| 4 | Final hold: at least 1 s (shot-planning skill), fail over 1.4 s (motionmaxxing G3), 3 to 5 s (Cinematic Video Skill), idle motion over 2 s (Video Motion Craft) | 1 to 1.4 s by default, longer only with text to read or something alive. |
| 5 | Sound one frame late. Catalogue: cue within one frame (deterministic-frames), six cues within 40 ms (character-studio) | Offset 0 by default, a declared offset with a reason when wanted, tolerance measured against the declared sample |
| 6 | Hero at least 170 px. The catalogue had no size rule ("one focal point", "reads at phone size") | Adopt as a Reflex default in the director contract: visible pixels, named axis, named frames. 170 px of 1920 is about 35 px on a 390 px phone |
| 7 | Lens 35, 50, 85 with no sensor. The shot list says "framing and lens" | Contract requires sensor and checks the angle. The shot list now has the sensor |
| 8 | `round(t * fps)` (deterministic-frames), `floor(t * fps)` (ownership, pixel-effects, CineCode's footage rule) | Integer frames. Where only time is known, half-up once, or floor with 1e-6. Both pages were corrected in V16.1 |
| 9 | Loudness: Finish tier in QUALITY_GATES, required evidence in V16.1 | Move measurement to Reflex. Done in V16.1. Leave the tuning itself in Finish |
| 10 | Interface 100 to 200 ms. creative-direction skill "measured" is 200 to 300 ms; designmd warns outside 50 to 1000 ms | No change. `DESIGN.md` owns interface durations, and film numbers do not apply to interfaces |
| 11 | Product damping 0.8 (1.5 percent overshoot) beside a pop curve that overshoots 9.8 percent | Treat them as different looks. Note in docs/directing |
| 12 | Squash values 1.2x0.75, 0.85x1.28, 1.25x0.75 keep neither area (0.90, 1.09, 0.94) nor volume | Use as poses, and set depth to 1/(xy) in 3D or say why not. Note in docs/directing |
| 13 | Sheet every 0.25 s against collections.md's sample every 0.1 s for jumps | Both. Sheets for composition, every-frame metrics for motion. A 0.2 s stall gave a pixel-identical sheet |
| 14 | Two renders in parallel against one GPU job at a time (ESCAPEMENT, Every Frame is Code) | Cap 2 for CPU and browser renders, 1 on a shared GPU |
| 15 | Three revisions per shot against `retry_limit` 2 in work packages | Keep both. The shot cap counts creative revisions; the package limit counts failed runs |
| 16 | Shared rules under 40 lines | AGENTS.md is 25 long lines. Opinion about prompt size, not carried as a gate |
| 17 | framecap cuts audio that runs past the picture, writes no color tags and measures no loudness | Not a framecap defect, but the contract rejects a sound past the end, and the evidence page names the rest |
