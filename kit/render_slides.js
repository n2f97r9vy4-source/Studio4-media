#!/usr/bin/env node
/* Immagini ferme da una pagina HTML, fatte con il Playwright di Node (quello già installato nel container:
   il modulo Python "playwright" non c'è e non va installato).
   Uso: node kit/render_slides.js <pagina.html> <cartella> <prefisso> <larghezza> <altezza> [selettore]
   Fotografa ogni elemento che risponde al selettore (".s" se manca; "body" per una storia a pagina intera)
   e scrive <cartella>/<prefisso>_1.png, _2.png, ...
   Se la pagina ha window.__adatta() la chiama prima di fotografare (testi che si stringono da soli) e ne stampa il risultato,
   una riga JSON: {"immagini": n, "adatta": ...}. */
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const [html, dir, pref, wS, hS, sel] = process.argv.slice(2);
  if (!html || !dir || !pref || !wS || !hS) {
    console.error('uso: node kit/render_slides.js <pagina.html> <cartella> <prefisso> <larghezza> <altezza> [selettore]');
    process.exit(2);
  }
  const br = await chromium.launch();
  const pg = await br.newPage({ viewport: { width: Number(wS), height: Number(hS) }, deviceScaleFactor: 1 });
  await pg.goto('file://' + path.resolve(html));
  await pg.waitForLoadState('load');
  await pg.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all([...document.images].map(i => (i.decode ? i.decode().catch(() => {}) : null)));
  });
  await pg.waitForTimeout(500);
  const adatta = await pg.evaluate(() => (window.__adatta ? window.__adatta() : null));
  const els = pg.locator(sel || '.s');
  const n = await els.count();
  for (let i = 0; i < n; i++) {
    await els.nth(i).screenshot({ path: path.join(dir, pref + '_' + (i + 1) + '.png'), type: 'png' });
  }
  await br.close();
  console.log(JSON.stringify({ immagini: n, adatta }));
})().catch(e => { console.error(e); process.exit(1); });
