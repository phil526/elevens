// Edge on Xbox check (29 Nov 2026): serves dist/client under /elevens/, opens it with an Xbox user agent at 1920x1080
// and prints whether the menu came up, the start-up screen state and the Xbox settings. BLOCK=<part of a path> fails
// those downloads to see the start-up error screen; NOGL=1 turns WebGL off. Screenshot in scripts/out/.
import { chromium } from 'playwright-core';
import http from 'http'; import fs from 'fs'; import path from 'path';
const root = new URL('../dist/client/', import.meta.url).pathname;
const BLOCK = process.env.BLOCK || '';
const types = {'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.webmanifest':'application/manifest+json','.png':'image/png','.mp3':'audio/mpeg','.glb':'model/gltf-binary','.svg':'image/svg+xml','.txt':'text/plain'};
const srv = http.createServer((req,res)=>{ let p = decodeURIComponent(req.url.split('?')[0]).replace(/^\/elevens/,''); if(p.endsWith('/')) p+='index.html'; if (BLOCK && p.includes(BLOCK)) { res.writeHead(404); res.end(); return; } const f=path.join(root,p); fs.readFile(f,(e,d)=>{ if(e){res.writeHead(404);res.end();return;} res.writeHead(200,{'content-type':types[path.extname(f)]||'application/octet-stream'}); res.end(d);});}).listen(8766);
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; Xbox; Xbox Series X) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0';
const b = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/opt/pw-browsers/chromium', args: process.env.NOGL ? ['--disable-webgl','--disable-3d-apis'] : [] });
const ctx = await b.newContext({ userAgent: UA, viewport: { width: 1920, height: 1080 }, hasTouch: false });
const pg = await ctx.newPage();
const logs=[]; pg.on('pageerror',e=>logs.push('PAGEERR '+e.message)); pg.on('console',m=>{ if(m.type()!=='log' && m.type()!=='debug') logs.push(m.type()+' '+m.text().slice(0,200)); });
await pg.goto('http://localhost:8766/elevens/' + (process.env.Q||''));
await pg.waitForTimeout(+(process.env.WAIT||15000));
const st = await pg.evaluate(()=>({boot: document.getElementById('boot')?.innerText ?? null, ui:document.getElementById('ui')?.innerText.slice(0,120), cls:document.documentElement.className, emu: navigator.gamepadInputEmulation, touch: document.body.className, settings: localStorage.getItem('elevens.settings.v1')?.match(/"graphics":\{[^}]*\}/)?.[0], hist: history.length }));
console.log(JSON.stringify(st,null,1)); console.log([...new Set(logs)].slice(0,12).join('\n'));
await pg.screenshot({path:'scripts/out/xbox-'+(process.env.TAG||'menu')+'.png'});
await b.close(); srv.close();
