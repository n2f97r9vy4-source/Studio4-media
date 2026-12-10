#!/usr/bin/env node
/* Resa delle infografiche a immagine singola (kit/infografica.py) con il Playwright di Node.

   node kit/infografica.js fermo   <pagina.html> <uscita.png> <secondi> <zona.json>
        un fotogramma (render(t)); stampa {ingombro, fuori:[...], stretti:[...]} degli elementi con data-z
   node kit/infografica.js animato <pagina.html> <cartella> <fps> <numero fotogrammi> [processi]
        scrive <cartella>/f_00000.jpg ...
*/
const { chromium } = require('playwright');
const path = require('path');
const VP = { viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 };

async function apri(br, html) {
  const pg = await br.newPage(VP);
  await pg.goto('file://' + path.resolve(html));
  await pg.waitForLoadState('load');
  await pg.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all([...document.images].map(i => (i.decode ? i.decode().catch(() => {}) : null)));
  });
  await pg.waitForTimeout(400);
  return pg;
}

// elementi marcati data-z: ingombro complessivo, quelli fuori dalla zona sicura, quelli il cui testo non entra nel proprio riquadro
const JS_CONTROLLO = `(z) => { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; const fuori = [], stretti = [], rotte = [];
  document.querySelectorAll('[data-z]').forEach(e => {
    const r = e.getBoundingClientRect(); if (!r.width || !r.height) return;
    x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom);
    const nome = (e.id || e.className) + ' "' + (e.textContent || '').trim().slice(0, 28) + '"';
    if (r.left < z.x0 - 1 || r.right > z.x1 + 1 || r.top < z.y0 - 1 || r.bottom > z.y1 + 1)
      fuori.push({ nome, x0: Math.round(r.left), y0: Math.round(r.top), x1: Math.round(r.right), y1: Math.round(r.bottom) });
    if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + Math.max(6, parseFloat(getComputedStyle(e).fontSize) * 0.3))
      stretti.push({ nome, serve: [e.scrollWidth, e.scrollHeight], ha: [e.clientWidth, e.clientHeight] });
  });
  document.querySelectorAll('img').forEach(i => { if (!i.naturalWidth) rotte.push(i.getAttribute('src')); });
  const righe = [...new Set([...document.querySelectorAll('.row')].map(r => Math.round(r.getBoundingClientRect().height)))];
  return { ingombro: { x0: Math.round(x0), y0: Math.round(y0), x1: Math.round(x1), y1: Math.round(y1) }, fuori, stretti, rotte, righe }; }`;

async function fermo(html, out, tS, zona) {
  const br = await chromium.launch(); const pg = await apri(br, html);
  await pg.evaluate(`render(${Number(tS)})`);
  const esito = await pg.evaluate(eval(JS_CONTROLLO), JSON.parse(zona));
  await pg.screenshot({ path: out, type: out.endsWith('.png') ? 'png' : 'jpeg', ...(out.endsWith('.png') ? {} : { quality: 93 }) });
  await br.close();
  console.log(JSON.stringify(esito));
}

async function animato(html, dir, fpsS, nS, procS) {
  const fps = Number(fpsS), tot = Number(nS);
  const n = Math.max(1, Math.min(Number(procS || 4), tot));
  const parti = [...Array(n)].map((_, k) => [...Array(tot).keys()].filter(j => j % n === k));
  await Promise.all(parti.map(async p => {
    const br = await chromium.launch(); const pg = await apri(br, html);
    for (const i of p) {
      await pg.evaluate(`render(${i / fps})`);
      await pg.screenshot({ path: path.join(dir, 'f_' + String(i).padStart(5, '0') + '.jpg'), type: 'jpeg', quality: 93 });
    }
    await br.close();
  }));
  console.log(JSON.stringify({ fotogrammi: tot }));
}

const [modo, ...a] = process.argv.slice(2);
({ fermo, animato }[modo] || (() => { console.error('modo sconosciuto: ' + modo); process.exit(2); }))(...a)
  .catch(e => { console.error(e); process.exit(1); });
