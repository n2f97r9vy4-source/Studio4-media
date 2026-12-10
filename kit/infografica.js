#!/usr/bin/env node
/* Resa delle infografiche a immagine singola (kit/infografica.py) con il Playwright di Node.

   node kit/infografica.js fermo   <pagina.html> <uscita.png> <secondi>
        un fotogramma (render(t)); stampa {testi, scatole, piccoli, stretti, rotte, righe}: i rettangoli di ciò che si legge, in pixel dell'immagine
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

// elementi marcati data-z: rettangoli di ciò che si legge (testo vero e proprio, senza lo spazio vuoto della casella), delle scatole
// (righe, caselle, striscia, blocchi del titolo) e dei testi piccoli (data-p); quelli il cui testo non entra nel proprio riquadro; immagini rotte.
// I confronti con la zona sicura e con i comandi dell'app li fa kit/infografica.py (anteprima_telefono.py).
const JS_CONTROLLO = `() => { const testi = [], scatole = [], piccoli = [], stretti = [], rotte = [];
  const R = e => { const r = e.getBoundingClientRect(); return { x0: r.left, y0: r.top, x1: r.right, y1: r.bottom }; };
  // ingombro del solo testo (non della casella che lo contiene): unione dei rettangoli delle righe di testo
  const T = e => { if (e.tagName === 'IMG') return R(e); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) { if (!n.textContent.trim()) continue; const g = document.createRange(); g.selectNodeContents(n);
      for (const r of g.getClientRects()) { if (r.width < 1) continue; x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom); } }
    return x0 > x1 ? R(e) : { x0, y0, x1, y1 }; };
  const nome = e => (e.id || e.className || e.tagName) + ' "' + (e.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 28) + '"';
  document.querySelectorAll('[data-z]').forEach(e => {
    const b = R(e); if (b.x1 - b.x0 < 1 || b.y1 - b.y0 < 1) return;
    testi.push({ nome: nome(e), ...T(e) });
    if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + Math.max(6, parseFloat(getComputedStyle(e).fontSize) * 0.3))
      stretti.push({ nome: nome(e), serve: [e.scrollWidth, e.scrollHeight], ha: [e.clientWidth, e.clientHeight] });
  });
  document.querySelectorAll('.row, .strip, .t, .nt, h1 .b, h1 .o').forEach(e => scatole.push({ nome: nome(e), ...R(e) }));
  document.querySelectorAll('[data-p]').forEach(e => piccoli.push({ nome: nome(e), ...T(e) }));
  document.querySelectorAll('img').forEach(i => { if (!i.naturalWidth) rotte.push(i.getAttribute('src')); });
  const righe = [...new Set([...document.querySelectorAll('.row')].map(r => Math.round(r.getBoundingClientRect().height)))];
  return { testi, scatole, piccoli, stretti, rotte, righe }; }`;

async function fermo(html, out, tS) {
  const br = await chromium.launch(); const pg = await apri(br, html);
  await pg.evaluate(`render(${Number(tS)})`);
  const esito = await pg.evaluate(eval(JS_CONTROLLO));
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
