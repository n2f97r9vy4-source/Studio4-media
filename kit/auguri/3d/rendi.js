#!/usr/bin/env node
/* Fotografa una scena three.js (sfondo trasparente) con il Chromium di Playwright.
   Uso: node rendi.js <cartella servita> <pagina.html?parametri> <uscita.png> */
const { chromium } = require('playwright');
const http = require('http');
const fs = require('fs');
const path = require('path');

const [radice, pagina, uscita] = process.argv.slice(2);
if (!radice || !pagina || !uscita) {
  console.error('uso: node rendi.js <cartella> <pagina.html?parametri> <uscita.png>');
  process.exit(2);
}
const ROOT = path.resolve(radice);
const TIPI = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.png': 'image/png' };

const srv = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  const f = path.normalize(path.join(ROOT, u));
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': TIPI[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
});

srv.listen(0, '127.0.0.1', async () => {
  const porta = srv.address().port;
  let codice = 0;
  const br = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  try {
    const pg = await br.newPage({ viewport: { width: 600, height: 600 } });
    pg.on('console', m => console.log('[pagina]', m.text()));
    pg.on('pageerror', e => { console.log('[errore]', e.message); codice = 1; });
    await pg.goto(`http://127.0.0.1:${porta}/${pagina}`);
    await pg.waitForFunction('window.__fatto === true', null, { timeout: 300000 });
    const dati = await pg.evaluate('window.__png');
    fs.writeFileSync(uscita, Buffer.from(dati.split(',')[1], 'base64'));
    console.log('scritto', uscita);
  } catch (e) { console.error(e.message); codice = 1; }
  await br.close();
  srv.close();
  process.exit(codice);
});
