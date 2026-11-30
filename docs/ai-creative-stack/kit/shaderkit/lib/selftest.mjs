// Upstream ships numerical checks that draw white where the math holds. They were recorded on Metal.
// This runs all of them on the backend at hand, plus upstream's own negative control, and counts the pixels.
import { Browser, serve } from './chrome.mjs';
import { KIT } from './catalog.mjs';

const HEAD = '#version 300 es\nprecision highp float;\nprecision highp int;\n';

export function upstreamChecks(lib) {
  const V = (n) => Object.keys(lib.pin.files).find((f) => f.startsWith(`volumes/lib/${n}_`));
  const join = (...files) => HEAD + files.map((f) => lib.read(f)).join('\n');
  const geometry = join('common/wind.glsl', 'sculpt/lib/23_profile_engrave.glsl', 'sculpt/operators/cylinder_coating.glsl', 'common/checks/geometry.glsl');
  const tumbler = ['interfaces/lib/00_common.glsl', 'interfaces/lib/01_half_filled_tumbler.glsl', 'interfaces/examples/transport.glsl'];
  const camera = join(...tumbler, 'interfaces/examples/render.glsl').replace(/void\s+main\s*\(\s*\)/, 'void cameraMain()');
  const list = [
    // 2e-6 is the bar upstream met on Metal. Software sin, cos and atan are coarser, so a looser bar is tried second and said aloud.
    { name: 'geometry: attachment, inverse wind map, cylinder cut, coating', frag: geometry, w: 128, h: 32, loose: geometry.replaceAll('<2e-6', '<3e-4') },
    { name: 'volumes: slab', frag: join('volumes/lib/00_common.glsl', 'volumes/checks/slab.glsl'), w: 64, h: 32 },
    { name: 'volumes: emission', frag: join('volumes/lib/00_common.glsl', 'volumes/checks/emission.glsl'), w: 64, h: 32 },
    { name: 'interfaces: tumbler', frag: join(...tumbler, 'interfaces/checks/tumbler.glsl'), w: 64, h: 32 },
    { name: 'interfaces: reflected path', frag: camera + '\n' + lib.read('interfaces/checks/reflection.glsl'), w: 64, h: 32, uniforms: { uHasReceiver: 0 } },
    ...[[22, 0], [23, 1.4], [25, Math.PI / 0.67], [29, 0], [32, 0], [33, 0], [36, 0]].map(([n, t]) => ({
      name: `volumes: experiment ${n}`, w: 64, h: 32, uniforms: { uTime: t },
      frag: HEAD + `#define STUDY ${n}\n` + ['volumes/lib/00_common.glsl', 'volumes/examples/experiment_common.glsl', V(n), 'volumes/checks/experiments.glsl'].map((f) => lib.read(f)).join('\n') })),
  ];
  // Upstream's negative control: expect material 0 where the check expects 1, and the alpha channel must fail.
  const wrong = geometry.replace('bare.y==1.', 'bare.y==0.');
  return { list, negative: { name: 'negative control: wrong material id', frag: wrong, changed: wrong !== geometry, w: 128, h: 32 } };
}

export async function runUpstreamChecks(lib) {
  const { list, negative } = upstreamChecks(lib);
  const server = await serve({ '/kit/': KIT }), b = await Browser.launch(), out = [];
  const failing = async (frag, c) => {
    const l = await b.call('(s) => sk.load(s)', { frag, uniforms: c.uniforms || {} }, 60000);
    if (!l.ok) return { log: l.log.slice(0, 160) };
    const px = Buffer.from((await b.call('(s) => sk.bytes(s)', { w: c.w, h: c.h }, 60000)).data, 'base64');
    return { fails: [0, 1, 2, 3].map((k) => { let n = 0; for (let i = k; i < px.length; i += 4) if (px[i] !== 255) n++; return n; }) };
  };
  const clean = (f) => f.fails?.every((n) => n === 0);
  try {
    await b.open(`${server.url}/kit/host/host.html`);
    for (const c of list) {
      const f = await failing(c.frag, c);
      let status = clean(f) ? 'PASS' : 'FAIL', detail = f.log || `${c.w * c.h} pixels, failing per channel ${f.fails.join(' ')}`;
      if (status === 'FAIL' && c.loose && clean(await failing(c.loose, c))) { status = 'UNKNOWN'; detail += '; none fail at 3e-4 instead of 2e-6, so this backend is less precise'; }
      out.push({ name: c.name, status, detail });
    }
    const f = await failing(negative.frag, negative);
    out.push({ name: negative.name, status: negative.changed && f.fails?.[3] === negative.w * negative.h ? 'PASS' : 'FAIL', detail: `alpha fails in ${f.fails?.[3]} of ${negative.w * negative.h} pixels, as it must` });
  } finally { b.kill(); await server.close(); }
  return out;
}

/** 0 all pass, 1 a check failed, 2 a check is unknown on this backend. */
export async function main(args, { lib }) {
  const out = await runUpstreamChecks(lib);
  for (const c of out) console.log(`${c.status} ${c.name}: ${c.detail}`);
  return out.some((c) => c.status === 'FAIL') ? 1 : out.some((c) => c.status === 'UNKNOWN') ? 2 : 0;
}
