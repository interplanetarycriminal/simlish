// One self-contained HTML file from a lesson folder. It opens from disk with no server and no network.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { KIT } from './page.mjs';

export async function pack(dir) {
  dir = resolve(dir);
  const lesson = JSON.parse(readFileSync(join(dir, 'lesson.json'), 'utf8'));
  // Modules become data: URLs behind an import map. Relative imports cannot work between data: URLs, so each is
  // rewritten to a bare name first.
  const modules = new Map();
  const name = (file) => {
    const inKit = file.startsWith(join(KIT, 'player'));
    return (inKit ? 'kit-player/' : 'lesson/') + file.slice((inKit ? join(KIT, 'player') : dir).length + 1).split('\\').join('/');
  };
  const add = (file) => {
    const key = name(file);
    if (modules.has(key)) return key;
    modules.set(key, '');
    const text = readFileSync(file, 'utf8').replace(/(from\s+|import\s+)'(\.[^']+)'/g, (all, lead, spec) => `${lead}'${add(resolve(dirname(file), spec))}'`);
    modules.set(key, `data:text/javascript;base64,${Buffer.from(text).toString('base64')}`);
    return key;
  };
  const player = add(join(KIT, 'player', 'player.mjs')), model = add(join(dir, 'model.mjs')), view = add(join(dir, 'view.mjs'));
  const json = (v) => JSON.stringify(v).replace(/</g, '\\u003c');
  const css = readFileSync(join(KIT, 'player', 'player.css'), 'utf8');
  const text = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${text(lesson.title)}</title>
<link rel="icon" href="data:,">
<style>
${css}</style>
<script type="importmap">${json({ imports: Object.fromEntries(modules) })}</script>
</head>
<body>
<main id="lesson"><noscript>This lesson needs JavaScript to run its model.</noscript></main>
<script type="application/json" id="lesson-data">${json(lesson)}</script>
<script type="module">
import { mount } from '${player}';
import * as model from '${model}';
import * as view from '${view}';
mount({ root: document.getElementById('lesson'), lesson: JSON.parse(document.getElementById('lesson-data').textContent), model, view });
</script>
</body>
</html>
`;
}
