// Seeded skeletons: space colonization (the method published by Runions, Lane and Prusinkiewicz, 2007) or whorls.
// No dependencies, no wall clock, no Math.random. Works in Node and in a browser.

export function hash32(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); }
  h ^= h >>> 16; h = Math.imul(h, 2246822507); h ^= h >>> 13; h = Math.imul(h, 3266489909); h ^= h >>> 16;
  return h >>> 0;
}
/** A named random stream, so adding leaves never changes the branches. */
export function stream(seed, name) {
  let a = hash32(`${seed}|${name}`);
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export const V = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  mul: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
  mad: (a, b, s) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: (a) => Math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]),
  norm: (a) => { const l = Math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  lerp: (a, b, f) => [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f],
  dist: (a, b) => Math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2),
};
const gauss = (r) => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
export const unit = (r) => { const z = 2 * r() - 1, a = 2 * Math.PI * r(), s = Math.sqrt(1 - z * z); return [s * Math.cos(a), z, s * Math.sin(a)]; };

export function profileAt(profile, u) {
  if (u <= profile[0][0]) return profile[0][1];
  for (let i = 1; i < profile.length; i++) {
    const [u0, r0] = profile[i - 1], [u1, r1] = profile[i];
    if (u <= u1) { const f = (u - u0) / (u1 - u0); return r0 + (r1 - r0) * f * f * (3 - 2 * f); }
  }
  return profile[profile.length - 1][1];
}

/** Crown center line and radii at height y, before noise. */
function crownAt(sp, y) {
  const c = sp.crown, u = (y - c.bottom) / (sp.height - c.bottom);
  const k = profileAt(c.profile, u), h = y / sp.height;
  return {
    u, rx: c.radius[0] * k, rz: c.radius[1] * k,
    cx: sp.lean[0] * h * sp.height * 0.45 + c.shear[0] * sp.height * 0.25 * Math.max(0, u),
    cz: sp.lean[1] * h * sp.height * 0.45 + c.shear[1] * sp.height * 0.25 * Math.max(0, u),
  };
}

function trunkNodes(sp, rnd) {
  const top = sp.mode === 'whorl' ? sp.height : sp.crown.bottom + (sp.height - sp.crown.bottom) * sp.leader;
  const n = Math.max(3, Math.round(top / sp.step));
  const ph = [rnd() * 6.283, rnd() * 6.283, rnd() * 6.283, rnd() * 6.283];
  const nodes = [{ p: [0, 0, 0], parent: -1, trunk: true }];
  for (let i = 1; i <= n; i++) {
    const y = (top * i) / n, h = y / sp.height;
    const c = crownAt(sp, Math.max(y, 0));
    const w = sp.wander * Math.min(1, y / 0.8);
    const x = c.cx * Math.pow(h, 0.35) + w * (Math.sin(y * 1.9 + ph[0]) + 0.6 * Math.sin(y * 4.3 + ph[1]));
    const z = c.cz * Math.pow(h, 0.35) + w * (Math.sin(y * 2.1 + ph[2]) + 0.6 * Math.sin(y * 3.9 + ph[3]));
    nodes.push({ p: [x, y, z], parent: i - 1, trunk: true });
  }
  return nodes;
}

function attraction(sp, rnd) {
  const c = sp.crown, pts = [];
  const centers = [];
  // Rounded foliage masses: dart-throw centers near the crown shell, then fill each sphere.
  let tries = 0, spacing = (c.clumpRadius[0] + c.clumpRadius[1]) * 0.62;
  const topY = sp.height - c.clumpRadius[0] * 0.9, tc = crownAt(sp, topY);
  centers.push({ p: [tc.cx, topY, tc.cz], r: c.clumpRadius[0] * 0.95 });
  while (centers.length < c.clumps && tries++ < 4000) {
    const y = c.bottom + (sp.height - c.bottom) * (0.10 + 0.80 * rnd()), q = crownAt(sp, y);
    const a = rnd() * 6.283185, f = Math.sqrt(0.12 + 0.60 * rnd());
    const r = c.clumpRadius[0] + (c.clumpRadius[1] - c.clumpRadius[0]) * rnd();
    const p = [q.cx + Math.cos(a) * q.rx * f, Math.max(c.bottom + r * 0.55, y), q.cz + Math.sin(a) * q.rz * f];
    if (centers.every((o) => V.dist(o.p, p) > spacing)) centers.push({ p, r });
    else if (tries % 60 === 0) spacing *= 0.93;
  }
  const vol = centers.reduce((s, o) => s + o.r ** 2.4, 0);
  for (const o of centers) {
    const n = Math.round(sp.points * o.r ** 2.4 / vol);
    for (let i = 0; i < n; i++) {
      const d = unit(rnd), rr = o.r * Math.pow(rnd(), 0.42);
      const p = [o.p[0] + d[0] * rr, o.p[1] + d[1] * rr * 0.82, o.p[2] + d[2] * rr];
      if (p[1] > c.bottom * 0.92) pts.push(p);
    }
  }
  return { pts, centers };
}

function colonize(sp, rnd) {
  const nodes = trunkNodes(sp, rnd);
  for (const n of nodes) n.kids = 0;
  for (let i = 1; i < nodes.length; i++) nodes[nodes[i].parent].kids++;
  const { pts, centers } = attraction(sp, rnd);
  const cell = sp.influence, grid = new Map();
  const key = (x, y, z) => `${x},${y},${z}`;
  const put = (i) => { const p = nodes[i].p, k = key(Math.floor(p[0] / cell), Math.floor(p[1] / cell), Math.floor(p[2] / cell)); if (!grid.has(k)) grid.set(k, []); grid.get(k).push(i); };
  nodes.forEach((n, i) => { if (n.p[1] >= sp.bole) put(i); });
  let live = pts.map((p) => ({ p }));
  for (let it = 0; it < 400 && live.length; it++) {
    const pull = new Map();
    for (const a of live) {
      const gx = Math.floor(a.p[0] / cell), gy = Math.floor(a.p[1] / cell), gz = Math.floor(a.p[2] / cell);
      let best = -1, bd = sp.influence * (it < 4 ? 1.8 : 1);
      for (let x = gx - 2; x <= gx + 2; x++) for (let y = gy - 2; y <= gy + 2; y++) for (let z = gz - 2; z <= gz + 2; z++) {
        const list = grid.get(key(x, y, z));
        if (list) for (const i of list) { const d = V.dist(nodes[i].p, a.p); if (d < bd) { bd = d; best = i; } }
      }
      if (best >= 0) { const d = V.norm(V.sub(a.p, nodes[best].p)); const e = pull.get(best); if (e) { e[0] += d[0]; e[1] += d[1]; e[2] += d[2]; } else pull.set(best, d.slice()); }
    }
    if (!pull.size) break;
    let grew = 0;
    for (const [i, d] of pull) {
      if (nodes[i].kids >= 3) continue;
      const u = V.norm(d);
      // Limbs leave the trunk at a rising angle and level out later.
      const lift = nodes[i].trunk ? sp.rise : (sp.rise || 0) * Math.max(0, 0.75 - 0.25 * (nodes[i].gen || 0));
      const dir = V.norm([u[0] + sp.jitter * gauss(rnd), u[1] + sp.tropism + lift + sp.jitter * gauss(rnd), u[2] + sp.jitter * gauss(rnd)]);
      const p = V.mad(nodes[i].p, dir, sp.step);
      let clash = false;
      for (let j = nodes.length - 1; j >= 0 && !clash; j--) clash = V.dist(nodes[j].p, p) < sp.step * 0.55;
      if (clash) continue;
      nodes.push({ p, parent: i, kids: 0, gen: nodes[i].trunk ? 1 : (nodes[i].gen || 0) + 1 }); nodes[i].kids++; put(nodes.length - 1); grew++;
    }
    const n = live.length;
    live = live.filter((a) => {
      for (const i of pull.keys()) if (V.dist(nodes[i].p, a.p) < sp.kill) return false;
      for (let j = Math.max(0, nodes.length - grew); j < nodes.length; j++) if (V.dist(nodes[j].p, a.p) < sp.kill) return false;
      return true;
    });
    if (!grew && live.length === n) break;
  }
  return { nodes, centers };
}

function whorl(sp, rnd) {
  const nodes = trunkNodes(sp, rnd);
  const trunkTop = nodes.length - 1, H = sp.height, b = sp.crown.bottom;
  const at = (y) => { let best = 0; for (let i = 0; i <= trunkTop; i++) if (Math.abs(nodes[i].p[1] - y) < Math.abs(nodes[best].p[1] - y)) best = i; return best; };
  let spin = rnd() * 6.283;
  for (let w = 0; w < sp.whorls; w++) {
    const f = w / (sp.whorls - 1), y = b + (H - b) * (f * 0.96) + (rnd() - 0.5) * 0.10;
    const root = at(y), n = Math.round(sp.perWhorl[1] + (sp.perWhorl[0] - sp.perWhorl[1]) * f);
    spin += 2.39996;
    for (let k = 0; k < n; k++) {
      const a = spin + (k * 2 * Math.PI) / n + gauss(rnd) * 0.12;
      const start = Math.max(1, Math.min(trunkTop - 1, root + Math.round((k / n - 0.5) * 2)));
      const pitch = ((sp.pitch[0] + (sp.pitch[1] - sp.pitch[0]) * f) * Math.PI) / 180;
      const L = sp.crown.radius[0] * profileAt(sp.crown.profile, f) * (0.86 + 0.22 * rnd());
      if (L < sp.step * 1.5) continue;
      const out = [Math.cos(a), 0, Math.sin(a)];
      const steps = Math.max(2, Math.round(L / sp.step));
      let prev = start, dir = V.norm([out[0] * Math.sin(pitch), Math.cos(pitch), out[2] * Math.sin(pitch)]);
      for (let s = 1; s <= steps; s++) {
        dir = V.norm([dir[0] + gauss(rnd) * sp.jitter * 0.3, dir[1] + 0.045, dir[2] + gauss(rnd) * sp.jitter * 0.3]);
        nodes.push({ p: V.mad(nodes[prev].p, dir, L / steps), parent: prev });
        prev = nodes.length - 1;
        if (s > 1 && s < steps && s % 2 === 0) {
          for (const side of [-1, 1]) {
            const sub = L * sp.sub * (1 - 0.45 * s / steps) * (0.8 + 0.4 * rnd()), q = Math.max(1, Math.round(sub / sp.step));
            const lateral = V.norm(V.cross(dir, [0, 1, 0]));
            let d2 = V.norm(V.add(V.mul(dir, 0.75), V.mul(lateral, side * 0.9))), p2 = prev;
            for (let j = 0; j < q; j++) { d2 = V.norm([d2[0], d2[1] - 0.02, d2[2]]); nodes.push({ p: V.mad(nodes[p2].p, d2, sub / q), parent: p2 }); p2 = nodes.length - 1; }
          }
        }
      }
    }
  }
  return { nodes, centers: [] };
}

/** Grow a skeleton: nodes with parent links, radii from the pipe model, branches as polylines. */
export function grow(sp, seed) {
  const rnd = stream(seed, 'skeleton');
  let { nodes, centers } = sp.mode === 'whorl' ? whorl(sp, rnd) : colonize(sp, rnd);
  const kidsOf = (ns) => { const k = ns.map(() => []); ns.forEach((n, i) => { if (n.parent >= 0) k[n.parent].push(i); }); return k; };
  // Drop one-node stubs on forks: they read as warts.
  let kids = kidsOf(nodes);
  const drop = new Set();
  nodes.forEach((n, i) => { if (!n.trunk && i > 0 && kids[i].length === 0 && kids[n.parent].length > 1) drop.add(i); });
  if (drop.size) {
    const map = new Map(); const kept = [];
    nodes.forEach((n, i) => { if (!drop.has(i)) { map.set(i, kept.length); kept.push(n); } });
    kept.forEach((n) => { if (n.parent >= 0) n.parent = map.get(n.parent); });
    nodes = kept; kids = kidsOf(nodes);
  }
  // Relax kinks, then let long branches sag under their own weight.
  for (let it = 0; it < 3; it++) {
    const q = nodes.map((n) => n.p);
    nodes.forEach((n, i) => {
      if (n.parent < 0 || !kids[i].length || n.trunk) return;
      const m = V.mul(kids[i].reduce((s, c) => V.add(s, q[c]), [0, 0, 0]), 1 / kids[i].length);
      n.p = V.lerp(q[i], V.lerp(q[n.parent], m, 0.5), 0.5);
    });
  }
  const run = nodes.map(() => 0);
  nodes.forEach((n, i) => { if (n.parent >= 0 && !n.trunk) run[i] = run[n.parent] + V.dist(n.p, nodes[n.parent].p); });
  if (sp.sag) nodes.forEach((n, i) => { if (!n.trunk) n.p = [n.p[0], n.p[1] - sp.sag * run[i] * run[i], n.p[2]]; });

  // Pipe model: r^n of a node equals the sum over its children plus a little growth per metre. Tips share one radius.
  const len = nodes.map((n) => (n.parent >= 0 ? V.dist(n.p, nodes[n.parent].p) : 0));
  const tips = kids.filter((k) => k.length === 0).length;
  const growth = 0.35; // tip areas added per metre of wood
  const A = nodes.map(() => 0);
  for (let i = nodes.length - 1; i >= 0; i--) A[i] = kids[i].length ? kids[i].reduce((s, c) => s + A[c] + growth * len[c], 0) : 1; // parents precede children
  const tip = sp.trunkRadius / Math.pow(A[0], 1 / sp.pipe);
  const radius = A.map((a) => tip * Math.pow(a, 1 / sp.pipe));

  // Branches: the thickest child continues the axis (straightest on a tie); the others start their own.
  const branches = [];
  const walk = (start, parentBranch, at, level) => {
    const b = { id: branches.length, parent: parentBranch, at, level, nodes: [], limb: -1 };
    branches.push(b);
    b.limb = level === 0 ? -1 : level === 1 ? b.id : branches[parentBranch].limb;
    const pending = [];
    for (let i = start; ;) {
      b.nodes.push(i);
      const ks = kids[i];
      if (!ks.length) break;
      const d0 = i > 0 ? V.norm(V.sub(nodes[i].p, nodes[nodes[i].parent].p)) : [0, 1, 0];
      const score = (c) => (nodes[c].trunk ? 1e9 : 0) + radius[c] * (1 + 0.15 * V.dot(d0, V.norm(V.sub(nodes[c].p, nodes[i].p))));
      let main = ks[0];
      for (const c of ks) if (score(c) > score(main)) main = c;
      for (const c of ks) if (c !== main) pending.push({ start: c, at: b.nodes.length - 1 });
      i = main;
    }
    for (const p of pending) walk(p.start, b.id, p.at, level + 1);
  };
  walk(0, -1, 0, 0);
  const sum = [0, 0, 0]; let cn = 0;
  nodes.forEach((n, i) => { if (!kids[i].length) { sum[0] += n.p[0]; sum[1] += n.p[1]; sum[2] += n.p[2]; cn++; } });
  const center = V.mul(sum, 1 / Math.max(1, cn));
  let reach = 0; nodes.forEach((n) => { if (n.p[1] > sp.crown.bottom * 0.8) reach = Math.max(reach, V.dist(n.p, center)); });
  return { nodes, kids, radius, A, len, growth, tip, tips, branches, center, reach, clumps: centers };
}
