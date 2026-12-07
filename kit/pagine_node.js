#!/usr/bin/env node
/* Fotografa i blocchi di una pagina del kit con il Playwright di Node, per quando il modulo Python "playwright" non c'è.
   Lo chiama kit/video_prodotto.py.

   node kit/pagine_node.js <lavoro.json>
   lavoro = {larghezza, altezza, passi: [{html, attesa_ms, js: ["<funzione JS>", ...], foto: [{selettore, n, uscita}]}]}
   Per ogni passo: apre la pagina, aspetta caratteri e immagini, chiama le funzioni JS in ordine, poi fotografa (PNG) i blocchi chiesti.
   Stampa {risultati: [[valore restituito da ogni funzione JS del passo], ...]} */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const lavoro = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const br = await chromium.launch();
  const pg = await br.newPage({ viewport: { width: lavoro.larghezza, height: lavoro.altezza }, deviceScaleFactor: 1 });
  const risultati = [];
  for (const passo of lavoro.passi) {
    await pg.goto('file://' + path.resolve(passo.html));
    await pg.waitForLoadState('load');
    await pg.evaluate(async () => {
      await document.fonts.ready;
      await Promise.all([...document.images].map(i => (i.decode ? i.decode().catch(() => {}) : null)));
    });
    await pg.waitForTimeout(passo.attesa_ms || 600);
    const r = [];
    for (const js of passo.js || []) r.push(await pg.evaluate(eval('(' + js + ')')));
    risultati.push(r);
    for (const f of passo.foto || []) await pg.locator(f.selettore).nth(f.n || 0).screenshot({ path: f.uscita });
  }
  await br.close();
  console.log(JSON.stringify({ risultati }));
})().catch(e => { console.error(e); process.exit(1); });
