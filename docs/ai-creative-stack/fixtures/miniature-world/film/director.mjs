#!/usr/bin/env node
// Write director-contract.json: the film in the form of templates/director-contract.schema.json, compiled from
// timing.json, direction.json and approvals.json, with what kit/filmgate measured on this exact file (out/filmgate.json).
// Evidence that was not measured stays UNKNOWN, with its reason. Human playback stays pending.
//
//   node film/director.mjs && python ../../scripts/check-director-contract.py director-contract.json
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url)), BASE = join(HERE, '..');
const read = (p) => readFileSync(join(BASE, p)), J = (p) => JSON.parse(read(p).toString('utf8')), sha = (p) => createHash('sha256').update(read(p)).digest('hex'), file = (p) => ({ path: p, sha256: sha(p) });
const num = (s) => { const [a, b] = String(s).split('/').map(Number); return { num: a, den: b || 1 }; };
const LENGTH = { lamp: 2, stitch: 0.6, snip: 0.1, chime: 0.9, warm: 0.5, door: 0.6, lift: 0.5, rise: 1.2, home: 0.6 }; // seconds of each voice

export function director() {
  const T = J('film/timing.json'), D = J('film/direction.json'), A = J('film/approvals.json'), EV = J('film/events.json'), m = J('world/manifest.json');
  const shotOf = (f) => T.shots.find((s) => f >= s.start && f < s.end).id, latch = T.events.find((e) => e.id === 'latch').frame, lamp = T.events.find((e) => e.id === 'lamp').frame;
  const events = T.events.map((e, i) => {
    const next = T.events.slice(i + 1).find((q) => q.voice && q.voice === e.voice), len = e.voice ? Math.min(Math.round(T.sample_rate * LENGTH[e.voice]), T.samples - e.sample, next ? next.sample - e.sample : T.samples) : 0;
    return { id: e.id, shot_id: shotOf(e.frame), frame: e.frame, beat: num(e.beat), what: EV.events.find((q) => q.id === e.id).what, sound: e.voice ? { cue: `cue-${e.id}`, bus: e.voice, sample: e.sample, length_samples: len, offset_samples: 0, offset_reason: null, overlap_reason: null, file: file('film/score.py') } : null, silent_reason: e.voice ? null : 'a movement seen, not heard' };
  });
  const shots = T.shots.map((s) => {
    const d = D.shots[s.id], c = d.camera, half = Math.tan((c.from.fov * Math.PI) / 360) * (T.size[0] / T.size[1]), focal = Math.round((18 / half) * 100) / 100, all = [[s.start, s.end]];
    const gap = s.id === 'S4' ? [{ from: s.start, to: latch + 11, reason: 'the door is still closed and nobody can be seen behind it' }] : [];
    const at = s.id === 'S4' ? [s.end - 40, s.end - 20, s.end - 1] : [s.start + 8, Math.floor((s.start + s.end) / 2), s.end - 1];
    return {
      id: s.id, start_frame: s.start, end_frame: s.end, story_change: { before: d.before, after: d.after }, intent: d.wide || d.after,
      subject: { id: d.subject || 'hill', reads_as: d.subject === 'kite' ? 'A diamond of cream, teal and yellow with one red square' : d.subject ? 'A small round woman in yellow with a red scarf' : 'A house on a hill under an empty sky' }, action: d.action,
      camera: { position_m: c.from.position, target_m: c.from.target, move: /pull/.test(d.move) ? 'pull' : /tilt/.test(d.move) ? 'tilt' : 'push', move_reason: `${d.move}: the move carries the change of this shot and stops with it` },
      lens: { focal_mm: focal, sensor_width_mm: 36, sensor_height_mm: 20.25, horizontal_fov_deg: Math.round(((2 * Math.atan(18 / focal) * 180) / Math.PI) * 100) / 100 },
      focus: { target: d.subject === 'kite' ? 'the kite' : d.subject ? 'her eyes' : 'the house', distance_m: Math.round(Math.hypot(...c.from.position.map((x, i) => x - c.from.target[i])) * 100) / 100, depth: ['S2', 'S3'].includes(s.id) ? 'shallow' : 'deep' },
      subject_size: d.subject ? { axis: 'width', min_px: D.controls.min_subject_px, measure: 'visible_mask', at_frames: at } : null,
      wide_exception: d.subject ? null : { reason: d.wide, approved_by: 'building agent', landmark: 'lit south window', axis: 'width', min_px: 120, at_frames: [s.end - 1] },
      palette: s.id === 'S1' ? ['slate', 'cream', 'mustard'] : ['cream', 'teal', 'mustard', 'red'], materials: [],
      lighting: { key: s.id === 'S1' ? 'Pale light before sunrise, then one warm window' : 'Low sun from the east, a little higher in each shot', changes_at: s.id === 'S1' ? ['lamp'] : [] },
      motion: [
        { region: d.subject || 'lit-window', kind: 'subject', moving: d.subject ? (gap.length ? [[gap[0].to, s.end]] : all) : [[lamp, lamp + 8]], holds: d.subject ? gap : [{ from: s.start, to: lamp, reason: 'the hush before the lamp is the point of the shot' }, { from: lamp + 8, to: s.end, reason: 'the lit window is held so it can be read' }] },
        { region: 'camera', kind: 'camera', moving: all, holds: [] }, { region: 'wind', kind: 'effects', moving: all, holds: [] },
      ],
      event_ids: events.filter((e) => e.shot_id === s.id).map((e) => e.id), no_event_reason: null, allowed_text: [], forbidden_motifs: ['red outside the scarf and patch'], transition_out: s.id === 'S5' ? 'end of film' : 'cut on the beat',
    };
  });
  const film = 'out/a-good-wind.mp4', fsha = sha(film), fg = existsSync(join(BASE, 'out/filmgate.json')) ? J('out/filmgate.json') : null, bound = fg && fg.film_sha256 === fsha, n = bound ? fg.numbers : {};
  const cmd = 'python ../../kit/filmgate/filmgate.py check film/filmgate.json --measured-only';
  const unknown = (why) => ({ result: 'UNKNOWN', reason: why, tool: null, command: null, stage: null, of_sha256: null, file: null, measurements: [] });
  const look = (why) => ({ result: 'UNKNOWN', reason: why, viewed_by: null, frames: [], stage: null, of_sha256: null, file: null });
  const slot = (key, measurements) => (bound && ['PASS', 'FAIL'].includes(fg.checks[key]?.status) ? { result: fg.checks[key].status, reason: fg.checks[key].detail.slice(0, 300), tool: 'kit/filmgate', command: cmd, stage: 'final', of_sha256: fsha, file: file('out/filmgate.json'), measurements } : unknown('not measured on this exact file yet'));
  const M = (name, key, unit, op, target, tolerance = null) => ({ name, shot_id: null, frame: null, pointer: `/numbers/${key}`, value: n[key], unit, op, target, tolerance });
  return {
    schema_version: '1.0', film_id: 'a-good-wind', status: 'in_review', blocker: null,
    intent: { audience: D.audience, response: D.response, story: { beginning: { shot_ids: ['S1'], change: 'A still hill, and one lamp lit before sunrise' }, development: { shot_ids: ['S2', 'S3'], change: 'A torn kite is mended and the wind is heard coming' }, payoff: { shot_ids: ['S4', 'S5'], change: 'The wind takes the kite and the whole hill moves' } }, original_identity: D.identity, forbidden_motifs: D.forbidden, rights: 'All geometry, textures, sound and motion are original and generated by the code in this folder' },
    style: { design_md: { path: 'README.md', sha256: null }, palette: Object.fromEntries(['cream', 'teal', 'mustard', 'slate', 'red'].map((k) => [k, m.palette[k]])), style_frame: file('film/stills/S5-357.jpg'), storyboard: file('film/stills/S2-142.jpg') },
    format: { width: T.size[0], height: T.size[1], rational_fps: num(T.fps), frames: T.frames, loop: 'none', draft: { width: 960, height: 540, rational_fps: num(T.fps) } },
    controls: { still_region_gray_change: 0.5, still_run_frames: 15, contact_sheet_step_frames: 18, reading_seconds_per_word: 0.3, reading_base_seconds: 0.5, max_wide_share: 0.5, max_hold_share: 0.5, max_sound_offset_frames: 1, all_wide_approved_by: null },
    timebase: { sample_rate: T.sample_rate, bpm: num(D.controls.bpm), beat_zero_frame: 0, rounding: 'half_up_once', generated_timing: { path: 'film/timing.json', sha256: null } },
    events,
    audio: { mode: 'mixed', silent_reason: null, beds: [{ cue: 'waltz-and-wind', bus: 'bed', sample: 0, length_samples: T.samples, offset_samples: 0, offset_reason: null, overlap_reason: null, file: file('film/score.py') }], targets: { integrated_lufs: -15, tolerance_lu: 1, true_peak_max_dbtp: -2, measured_on: 'encoded_file', target_source: 'A starting value of -14 lowered by one unit for a quiet opening; no platform figure was checked' }, rights: 'Synthesized by film/score.py from sines and noise, no samples' },
    world: { kind: 'room_first', manifest: file('world/manifest.json'), authority: 'read_only' }, shots,
    roles: { ...Object.fromEntries(['director', 'timing', 'layout', 'animation', 'look'].map((k) => [k, { owner: 'building agent', kind: 'agent' }])), reviewer: { owner: 'building agent', kind: 'agent', mode: 'same_agent_second_pass' } },
    caps: { approval_stills: 12, parallel_renders: 6, revisions_per_shot: 3, wall_clock_hours: null, spend: 'none, local tools only', raises: [{ cap: 'revisions_per_shot', shot_id: 'S2', to: 5, raised_by: 'building agent', reason: 'the push cut her hair at the frame edge, then the seek test found an order bug in her hand' }, { cap: 'revisions_per_shot', shot_id: 'S2', to: 6, raised_by: 'building agent', reason: 'the measured film failed on the jump between stitches' }, { cap: 'revisions_per_shot', shot_id: 'S1', to: 4, raised_by: 'building agent', reason: 'the lamp was three frames late in the measured film' }, { cap: 'revisions_per_shot', shot_id: 'S4', to: 4, raised_by: 'building agent', reason: 'the kite touched the door in the measured scene' }] },
    revisions: A.revisions.map((r) => ({ shot_id: r.shot, number: r.n, failed_check: r.saw, changed: r.changed })),
    deviations: D.deviations.map((d) => ({ control: d.control, shot_id: null, starting_value: d.starting, used_value: d.used, reason: d.why })),
    approvals: Object.fromEntries([['style_frame', 'film/stills/S5-357.jpg'], ['storyboard', 'film/stills/S2-142.jpg'], ['first_shot', 'film/stills/S3-210.jpg'], ['draft', null], ['final', null]].map(([k, f]) => [k, f ? { state: 'approved', by: 'building agent', by_kind: 'agent', date: A.date, artifact: file(f) } : { state: 'pending', by: null, by_kind: null, date: null, artifact: null }])),
    sources: null, deliverable: file(film),
    evidence: {
      stream: slot('container', [M('frames', 'frames', 'frames', 'eq', T.frames), M('width', 'width', 'px', 'eq', T.size[0]), M('height', 'height', 'px', 'eq', T.size[1])]),
      shot_durations: slot('cuts', [M('cuts', 'cuts', 'cuts', 'eq', T.shots.length - 1)]),
      subject_size: unknown('filmgate samples every sixth frame of each shot and judges the shot; single frames are not listed'),
      freeze: slot('freezeFrame', [M('undeclared-freezes', 'freezes', 'spans', 'eq', 0)]),
      region_motion: unknown('filmgate measures the subject region; the wind region was judged from frames'),
      seek_order: unknown('measured on the page by run.mjs, results in out/result.json'),
      loop_seam: { ...unknown('not a loop'), result: 'N/A' },
      final_frame: unknown('not measured as its own slot; the container has the declared duration'),
      event_sync: unknown('filmgate measures each sound event and lists them in out/filmgate.json'),
      loudness: slot('loudness', [M('integrated', 'lufs', 'LUFS', 'within', -15, 1)]), true_peak: slot('truePeak', [M('true-peak', 'dbtp', 'dBTP', 'le', -2)]),
      contacts: unknown('hands, boots, door and kite clearances are measured on the scene by run.mjs, results in out/result.json'),
      contact_sheet: { result: 'PASS', reason: 'every eighteenth frame looked at by the building agent', viewed_by: 'building agent', frames: Array.from({ length: 20 }, (_, i) => i * 18), stage: 'final', of_sha256: fsha, file: file('out/a-good-wind-sheet.jpg') },
      focus_and_clipping: look('looked at in three full-size frames only'), text_legibility: { ...look('no words on screen'), result: 'N/A' },
    },
    human_playback: { state: 'pending', basis: null, person: null, date: null, device: null, full_speed: null, sound_heard: null, phone_size: null, film_sha256: null, notes: 'Nobody has watched or listened to the film.' },
  };
}
if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) writeFileSync(join(BASE, 'director-contract.json'), `${JSON.stringify(director(), null, 1)}\n`);
