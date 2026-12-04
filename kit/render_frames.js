#!/usr/bin/env node
/* Fotogrammi di una pagina animata con render(t), fatti con il Playwright di Node (quello già installato nel container:
   il modulo Python "playwright" non c'è e non va installato).
   Uso: node kit/render_frames.js <pagina.html> <cartella> <fps> <numero_fotogrammi | lista:i,j,k> [processi]
   La pagina deve avere una funzione globale render(t) che disegna l'istante t (in secondi).
   Scrive <cartella>/f_00000.jpg, f_00001.jpg, ... (jpeg qualità 93). */
const { chromium } = require('playwright');
const path = require('path');

async function lavora(html, dir, fps, indici) {
  const br = await chromium.launch();
  const pg = await br.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await pg.goto('file://' + path.resolve(html));
  await pg.waitForLoadState('load');
  await pg.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all([...document.images].map(i => (i.decode ? i.decode().catch(() => {}) : null)));
  });
  await pg.waitForTimeout(500);
  for (const i of indici) {
    await pg.evaluate(t => render(t), i / fps);
    await pg.screenshot({ path: path.join(dir, 'f_' + String(i).padStart(5, '0') + '.jpg'), type: 'jpeg', quality: 93 });
  }
  await br.close();
}

(async () => {
  const [html, dir, fpsS, quanti, procS] = process.argv.slice(2);
  if (!html || !dir || !fpsS || !quanti) {
    console.error('uso: node kit/render_frames.js <pagina.html> <cartella> <fps> <numero | lista:i,j,k> [processi]');
    process.exit(2);
  }
  const fps = Number(fpsS);
  const indici = quanti.startsWith('lista:') ? quanti.slice(6).split(',').map(Number) : [...Array(Number(quanti)).keys()];
  const n = Math.max(1, Math.min(Number(procS || 4), indici.length));
  const parti = [...Array(n)].map((_, k) => indici.filter((_, j) => j % n === k));
  await Promise.all(parti.map(p => lavora(html, dir, fps, p)));
  console.log('fotogrammi:', indici.length);
})().catch(e => { console.error(e); process.exit(1); });
