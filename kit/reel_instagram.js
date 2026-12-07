#!/usr/bin/env node
/* Resa delle pagine dei Reel Instagram con il Playwright di Node (quello già installato: il modulo Python "playwright" non c'è).
   Lo chiama kit/reel_instagram.py. Tre modi:

   node kit/reel_instagram.js pagine  <pagina.html> <cartella> <opzioni.json>
        pagina con N blocchi .pg da 1080x1920; opzioni = {fit: "<JS del kit>", titolo: true|false}
        scrive <cartella>/p1.png ... pN.png; stampa {fit, titolo_px, ingombri:[{x0,y0,x1,y1}]}
   node kit/reel_instagram.js animato <pagina.html> <cartella> <fps> <numero | lista:i,j,k> [processi]
        pagina con render(t); scrive <cartella>/f_00000.jpg ...; stampa {fotogrammi}
   node kit/reel_instagram.js fermo   <pagina.html> <uscita.png|jpg> <secondi> [funzione JS da chiamare dopo render(t)]
        un fotogramma della pagina animata; stampa {ingombro, fuori:[...]} degli elementi con data-z visibili
*/
const { chromium } = require('playwright');
const fs = require('fs');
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
  await pg.waitForTimeout(500);
  return pg;
}

// ingombro (in pixel dello schermo 1080x1920) di tutto ciò che si legge dentro un blocco: immagini, testi, riquadri
const JS_INGOMBRO_PAGINE = `() => [...document.querySelectorAll('.pg')].map(pg => {
  const o = pg.getBoundingClientRect(); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  pg.querySelectorAll('.s *').forEach(e => {
    const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const testo = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (!(testo || e.tagName === 'IMG' || e.classList.contains('card') || e.classList.contains('cvbox'))) return;
    const r = e.getBoundingClientRect(); if (!r.width || !r.height) return;
    x0 = Math.min(x0, r.left - o.left); y0 = Math.min(y0, r.top - o.top); x1 = Math.max(x1, r.right - o.left); y1 = Math.max(y1, r.bottom - o.top);
  });
  return { x0: Math.round(x0), y0: Math.round(y0), x1: Math.round(x1), y1: Math.round(y1) };
})`;

// come in kit/video_prodotto.py: in copertina si adatta solo il titolo (massimo 100 px), il sottotitolo resta a 40 px
const JS_TITOLO = `() => { const b = document.querySelector('.cvtxt'), z = b.querySelector('.zz'), h = z.querySelector('h1');
  z.style.zoom = 1; let f = 100; h.style.fontSize = f + 'px';
  while ((h.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 1) && f > 56) { f--; h.style.fontSize = f + 'px'; }
  return f; }`;

// elementi marcati data-z nella pagina animata: ingombro di quelli visibili e nome di quelli fuori dalla zona sicura
const JS_INGOMBRO_ANIMATO = `(z) => { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; const fuori = [];
  document.querySelectorAll('[data-z]').forEach(e => {
    let op = 1; for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const cs = getComputedStyle(n); if (cs.display === 'none') op = 0; op *= parseFloat(cs.opacity); }
    if (op < 0.5) return;
    const r = e.getBoundingClientRect(); if (!r.width || !r.height) return;
    x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom);
    if (r.left < z.x0 - 1 || r.right > z.x1 + 1 || r.top < z.y0 - 1 || r.bottom > z.y1 + 1)
      fuori.push({ id: e.id || e.className, x0: Math.round(r.left), y0: Math.round(r.top), x1: Math.round(r.right), y1: Math.round(r.bottom) });
  });
  return { ingombro: { x0: Math.round(x0), y0: Math.round(y0), x1: Math.round(x1), y1: Math.round(y1) }, fuori }; }`;

async function pagine(html, dir, optFile) {
  const opt = JSON.parse(fs.readFileSync(optFile, 'utf8'));
  const br = await chromium.launch(); const pg = await apri(br, html);
  const fit = await pg.evaluate(eval(opt.fit));
  const titolo_px = opt.titolo ? await pg.evaluate(eval(JS_TITOLO)) : null;
  const ingombri = await pg.evaluate(eval(JS_INGOMBRO_PAGINE));
  const els = pg.locator('.pg'); const n = await els.count();
  for (let i = 0; i < n; i++) await els.nth(i).screenshot({ path: path.join(dir, `p${i + 1}.png`) });
  await br.close();
  console.log(JSON.stringify({ fit, titolo_px, ingombri }));
}

async function animato(html, dir, fpsS, quanti, procS) {
  const fps = Number(fpsS);
  const indici = quanti.startsWith('lista:') ? quanti.slice(6).split(',').map(Number) : [...Array(Number(quanti)).keys()];
  const n = Math.max(1, Math.min(Number(procS || 4), indici.length));
  const parti = [...Array(n)].map((_, k) => indici.filter((_, j) => j % n === k));
  await Promise.all(parti.map(async p => {
    const br = await chromium.launch(); const pg = await apri(br, html);
    for (const i of p) {
      await pg.evaluate(t => render(t), i / fps);
      await pg.screenshot({ path: path.join(dir, 'f_' + String(i).padStart(5, '0') + '.jpg'), type: 'jpeg', quality: 95 });
    }
    await br.close();
  }));
  console.log(JSON.stringify({ fotogrammi: indici.length }));
}

async function fermo(html, out, tS, dopo, zona) {
  const br = await chromium.launch(); const pg = await apri(br, html);
  await pg.evaluate(t => render(t), Number(tS));
  if (dopo && dopo !== '-') await pg.evaluate(`${dopo}()`);
  await pg.waitForTimeout(100);
  const z = zona ? JSON.parse(zona) : { x0: 0, y0: 0, x1: 1080, y1: 1920 };
  const mis = await pg.evaluate(eval(JS_INGOMBRO_ANIMATO), z);
  await pg.screenshot(out.endsWith('.png') ? { path: out } : { path: out, type: 'jpeg', quality: 95 });
  await br.close();
  console.log(JSON.stringify(mis));
}

(async () => {
  const [modo, ...a] = process.argv.slice(2);
  if (modo === 'pagine' && a.length === 3) return pagine(...a);
  if (modo === 'animato' && a.length >= 4) return animato(...a);
  if (modo === 'fermo' && a.length >= 3) return fermo(...a);
  console.error('uso: node kit/reel_instagram.js pagine|animato|fermo ... (vedi intestazione del file)');
  process.exit(2);
})().catch(e => { console.error(e); process.exit(1); });
