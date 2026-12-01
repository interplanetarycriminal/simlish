// Leaf cards. Every card grows from a point on the centerline of wood that exists at that level of detail.
import { V, stream } from './grow.mjs';

const ortho = (n, t) => V.norm(V.mad(n, t, -V.dot(n, t)));

/** Leaf sites on the full skeleton: position, twig direction, branch and arc length. */
export function leafSites(sp, skel, wood, seed) {
  const rnd = stream(seed, 'sites'), L = sp.leaf, sites = [];
  for (const b of skel.branches) {
    const B = wood.built[b.id];
    if (!B) continue;
    // Twigs carry leaves along their outer reach. The trunk only carries some at its own tip.
    const reach = b.level === 0 ? 4 * L.spacing : L.reach * (0.8 + 0.4 * rnd());
    const from = Math.max(B.start + 0.02, B.end - reach), n = Math.max(1, Math.round((B.end - from) / L.spacing));
    for (let i = 0; i <= n; i++) { const s = from + ((B.end - from) * i) / n; sites.push({ branch: b.id, s, p: B.at(s), dir: B.curve.tan(Math.min(s, B.curve.L)), r: rnd() }); }
  }
  return sites;
}

export function buildLeaves(sp, seasonName, skel, wood0, wood, lodIndex, seed) {
  const season = sp.seasons[seasonName], L = sp.leaf;
  const out = { position: [], normal: [], uv: [], color: [], wind: [], index: [], anchors: [], cards: 0 };
  if (!season.leaf || !season.density) return out;
  const all = leafSites(sp, skel, wood0, seed);
  const scale = [1, 1.45, 2.1][lodIndex], perSite = lodIndex === 0 ? L.perSite : 1, stride = [1, 2, 4][lodIndex];
  const clumpOf = (p) => { let best = null, bd = 1e9; for (const c of skel.clumps) { const d = V.dist(c.p, p) / c.r; if (d < bd) { bd = d; best = c; } } return best; };
  all.forEach((site, i) => {
    if (i % stride) return;
    if (site.r > season.density) return;
    // The anchor has to be on wood this level of detail kept.
    let b = skel.branches[site.branch], s = site.s;
    while (!wood.keep[b.id]) { const P = wood.built[b.parent]; s = P ? P.curve.s[b.at + 1] : 0; b = skel.branches[b.parent]; }
    const B = wood.built[b.id], anchor = B.at(Math.min(s, B.end));
    const flex = B.flex(Math.min(s, B.end)), phase = B.phase;
    const reachOut = V.dist(anchor, site.p);
    const outward = V.norm(V.sub(site.p, skel.center));
    for (let k = 0; k < perSite; k++) {
      const rnd = stream(seed, `card${i}/${k}`); // per card, so coarser levels keep the same cards
      const jit = [rnd() - 0.5, rnd() - 0.5, rnd() - 0.5];
      let d = V.norm([site.dir[0] * 0.55 + outward[0] * L.outward + jit[0] * L.twist, site.dir[1] * 0.55 + outward[1] * L.outward + L.up + jit[1] * L.twist, site.dir[2] * 0.55 + outward[2] * L.outward + jit[2] * L.twist]);
      const sz = (0.82 + 0.36 * rnd()) * scale;
      let h = L.card[1] * sz, w = L.card[0] * sz;
      if (reachOut > 0.02) { const aim = V.norm(V.sub(site.p, anchor)); d = V.norm(V.add(V.mul(aim, 0.8), V.mul(d, 0.2))); h = Math.max(h, reachOut * 1.15); w = Math.max(w, h * 0.72); }
      // Card normal: roughly outward, turned around its own axis.
      let n = ortho(V.add(outward, [jit[2] * 1.2, jit[0] * 1.2 + 0.25, jit[1] * 1.2]), d);
      const side = V.cross(d, n);
      const mid = V.mad(anchor, d, h * 0.55);
      const c = clumpOf(mid);
      const cn = c ? V.norm(V.sub(mid, [c.p[0], c.p[1] - c.r * 0.25, c.p[2]])) : outward;
      const crown = V.norm(V.sub(mid, [skel.center[0], skel.center[1] - skel.reach * 0.3, skel.center[2]]));
      const nn = V.norm(V.add(V.add(V.mul(cn, c ? 0.62 : 0.3), V.mul(crown, 0.34)), V.mul(n, 0.20)));
      // Painted light: bright on the outer top of every mass, deep in the gaps and underneath.
      const depth = Math.min(1, V.dist(mid, skel.center) / skel.reach);
      const top = c ? Math.max(0, Math.min(1, ((mid[1] - c.p[1]) / c.r) * 0.5 + 0.5)) : Math.max(0, Math.min(1, (mid[1] - sp.crown.bottom) / (sp.height - sp.crown.bottom)));
      const lit = Math.min(1, 0.10 + 0.50 * depth * depth + 0.48 * top), shade = 0.50 + 0.50 * lit;
      const hue = (rnd() - 0.5) * 0.10, tone = 1 - 0.12 * rnd();
      const cool = 1 - lit; // shade drifts toward blue so shadows do not turn to mud
      const col = [Math.min(1, shade * tone * (1 + hue) * (1 - 0.10 * cool)), Math.min(1, shade * tone * (1 - 0.02 * cool)), Math.min(1, shade * tone * (1 - hue * 0.6) * (1 + 0.30 * cool))];
      const blossom = season.blossom && rnd() < season.blossomShare;
      const cell = blossom ? 3 : Math.floor(rnd() * (season.blossom ? 3 : 4));
      const u0 = (cell % 2) * 0.5 + 0.004, v0 = (cell >> 1) * 0.5 + 0.004, us = 0.492, vs = 0.492;
      const base = out.position.length / 3, flut = rnd();
      const put = (a, up, fold) => {
        const p = V.add(V.mad(V.mad(anchor, side, (a - 0.5) * w), d, up * h), V.mul(n, fold * w));
        out.position.push(...p); out.normal.push(...nn); out.uv.push(u0 + a * us, v0 + (1 - up) * vs); out.color.push(col[0], col[1], col[2], 1); out.wind.push(flex, phase, up, flut);
      };
      if (lodIndex === 0) {
        put(0, 0, 0); put(0.5, 0, 0); put(1, 0, 0); put(0, 1, -0.10); put(0.5, 1, 0.10); put(1, 1, -0.10);
        out.index.push(base, base + 1, base + 4, base, base + 4, base + 3, base + 1, base + 2, base + 5, base + 1, base + 5, base + 4);
      } else {
        put(0, 0, 0); put(1, 0, 0); put(0, 1, 0); put(1, 1, 0);
        out.index.push(base, base + 1, base + 3, base, base + 3, base + 2);
      }
      out.anchors.push(anchor); out.cards++;
    }
  });
  return out;
}
