// filmgate hook for the gears lesson film (kit/lessonkit/lessons/gears/index.html?film). The page's files are not touched.
// __mask('wheels') paints both gears white and everything else black in the page's own paint order, so labels in front hide them.
(() => {
  const css = document.createElement('style');
  css.textContent = `html.fg-mask, html.fg-mask body, html.fg-mask body * { background: #000 !important; background-image: none !important; color: #000 !important; border-color: #000 !important; outline-color: #000 !important; box-shadow: none !important; text-shadow: none !important; caret-color: transparent !important; }`;
  document.head.append(css);
  const kept = [];
  window.__mask = (id) => {
    document.documentElement.classList.remove('fg-mask');
    for (const [e, v] of kept) v === null ? e.removeAttribute('style') : e.setAttribute('style', v);
    kept.length = 0;
    if (id === null) return true;
    if (id !== 'wheels') return false;
    for (const e of document.querySelectorAll('svg *')) {
      if (!(e instanceof SVGGeometryElement) && !(e instanceof SVGTextElement) && e.tagName !== 'tspan') continue;
      const c = getComputedStyle(e), ink = e.closest('[data-part]') ? '#fff' : '#000';
      kept.push([e, e.getAttribute('style')]);
      if (c.fill !== 'none') e.style.setProperty('fill', ink, 'important');
      if (c.stroke !== 'none') e.style.setProperty('stroke', ink, 'important');
    }
    document.documentElement.classList.add('fg-mask');
    return true;
  };
})();
