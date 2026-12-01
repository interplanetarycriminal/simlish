// filmgate hook for The Ninth Light (fixtures/character-studio/film.html). Injected after the page is ready; the page's files are not touched.
// __mask('skerry') draws the current frame with the character white and everything solid black, so anything in front of her hides her.
// __pose('skerry', t) is the body's joint frames relative to the actor, in character heights, without the pennant and without drawing.
(() => {
  const S = window.__studio, T = S.THREE, HEIGHT = 1.9;
  const flat = (c, side) => new T.MeshBasicMaterial({ color: c, side, fog: false, toneMapped: false });
  const ink = { w: [0, 1, 2].map((k) => flat(0xffffff, k)), b: [0, 1, 2].map((k) => flat(0x000000, k)) };
  const kept = [];
  let wordsOff = [];
  const isGlow = (m) => m.isShaderMaterial || m.blending === T.AdditiveBlending || m.isPointsMaterial || m.isSpriteMaterial;
  function restore() {
    for (const [o, m, v] of kept) { o.material = m; o.visible = v; }
    kept.length = 0;
    for (const [e, v] of wordsOff) e.style.visibility = v;
    wordsOff = [];
  }
  window.__mask = (id) => {
    restore();
    if (id === null) return true;
    if (id !== 'skerry') return false;
    const r = S.renderer, body = new Set();
    S.ch.actor.traverse((o) => body.add(o));
    S.scene.traverse((o) => {
      if (!o.material) return;
      const m = Array.isArray(o.material) ? o.material[0] : o.material;
      kept.push([o, o.material, o.visible]);
      const mine = body.has(o);
      if (o.isPoints || o.isSprite || o.isLine || (isGlow(m) && (mine || m.transparent || m.depthWrite === false))) { o.visible = false; return; }
      if (!mine && m.transparent && m.opacity < 0.9) { o.visible = false; return; }
      o.material = (mine ? ink.w : ink.b)[m.side ?? 0];
    });
    for (const e of ['cap', 'title']) { const el = document.getElementById(e); if (el) { wordsOff.push([el, el.style.visibility]); el.style.visibility = 'hidden'; } }
    const bg = S.scene.background, col = new T.Color();
    r.getClearColor(col);
    const a = r.getClearAlpha(), sh = r.shadowMap.enabled;
    S.scene.background = null;
    r.shadowMap.enabled = false;
    r.setClearColor(0x000000, 1);
    r.setRenderTarget(null);
    r.clear();
    r.render(S.scene, S.camera);
    r.shadowMap.enabled = sh;
    r.setClearColor(col, a);
    S.scene.background = bg;
    return true;
  };
  const p = new T.Vector3();
  window.__pose = (id, t) => {
    const st = S.filmState(t, S.rootYAt), out = [];
    S.ch.pose(S.weightsAt(st.track, t), st.idle || 0, t, st.act || null);
    for (const [name, b] of Object.entries(S.ch.bones)) {
      if (/vane|root/.test(name)) continue;
      for (const q of [[0, 0, 0], [0.2, 0, 0], [0, 0.2, 0], [0, 0, 0.2]]) {
        p.set(...q).applyMatrix4(b.matrixWorld);
        S.ch.actor.worldToLocal(p);
        out.push(+(p.x / HEIGHT).toFixed(5), +((p.y - st.rootY) / HEIGHT).toFixed(5), +(p.z / HEIGHT).toFixed(5));
      }
    }
    return out;
  };
})();
