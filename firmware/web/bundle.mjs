// Packs app.jsx with React and Materia UI into ../build/app.js and app.css, with the fonts inside. No downloads when the page opens.
import { build } from 'esbuild';
import { readFile } from 'node:fs/promises';
const drop = {                                             // see app.css: game graphics stay out of the page
  name: 'no-game-graphics', setup(b) {
    b.onLoad({ filter: /mako\.css$/ }, async a => ({ loader: 'css', contents: (await readFile(a.path, 'utf8')).replace(/^\s*--mako-[\w-]+-url: url\([^)]*\);$/gm, '') }));
  } };
const r = await build({ entryPoints: ['app.jsx'], bundle: true, minify: true, format: 'iife', target: 'es2022', jsx: 'automatic', outfile: '../build/app.js',
  loader: { '.woff': 'dataurl', '.woff2': 'dataurl' }, define: { 'process.env.NODE_ENV': '"production"' }, legalComments: 'none', plugins: [drop], write: true, metafile: true });
for (const [f, o] of Object.entries(r.metafile.outputs)) {
  const text = await readFile(f, 'utf8');
  if (/data:image\/png|SUQzBAAAA/.test(text)) throw new Error(f + ' contains graphics or sounds taken from the game');
  console.log('%s %d KB', f, o.bytes >> 10);
}
