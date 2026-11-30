// filmgate hook for Lantern Rock (kit/popup/out/lantern-rock.html). The contract's patch makes the served page also return its
// scene, camera, panel nodes and table; nothing on disk changes.
// __mask('book') is everything but the table; __mask('island') is the list the scene itself names as its subject (the lighthouse, its
// island, the boat, the whale and the moon), hidden by whatever stands in front of it.
// __pose(id, t) is the panel corners in the book's own frame, in page depths.
(() => {
  const s = window.__popup, P = s.__parts, T = P.THREE, DEPTH = 206;
  const ink = { w: new T.MeshBasicMaterial({ color: 0xffffff, side: T.DoubleSide }), b: new T.MeshBasicMaterial({ color: 0x000000, side: T.DoubleSide }) };
  window.__maskSeeks = true; // the panels are posed here, without drawing the 44-pass picture
  const names = s.film.subject, isIsland = (id) => names.some((n) => id === n || id.startsWith(n + '.'));
  window.__mask = (id, t) => {
    if (id === null) return true;
    if (!['book', 'island'].includes(id)) return false;
    const { st } = s.pose(t), cam = P.camera, r = s.renderer, kept = [];
    const mine = new Set();
    if (id === 'book') P.bookGroup.traverse((o) => mine.add(o));
    else for (const [k, n] of Object.entries(P.nodes)) if (isIsland(k)) n.traverse((o) => mine.add(o));
    P.scene.traverse((o) => { if (o.isMesh) { kept.push([o, o.material]); o.material = mine.has(o) ? ink.w : ink.b; } });
    cam.fov = st.fov;
    cam.position.set(...st.eye);
    cam.lookAt(...st.target);
    cam.clearViewOffset();
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld(true);
    r.setRenderTarget(null);
    r.setClearColor(0x000000, 1);
    r.clear();
    r.render(P.scene, cam);
    for (const [o, m] of kept) o.material = m;
    return true;
  };
  window.__pose = (id, t) => {
    const { frames } = s.pose(t), out = [];
    for (const [k, f] of Object.entries(frames)) {
      if (id === 'island' && !isIsland(k)) continue;
      for (let j = 0; j < 3; j++) out.push(+(f.o[j] / DEPTH).toFixed(5), +((f.o[j] + 30 * f.x[j]) / DEPTH).toFixed(5), +((f.o[j] + 30 * f.y[j]) / DEPTH).toFixed(5));
    }
    return out;
  };
})();
