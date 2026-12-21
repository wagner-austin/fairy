# Foil live delivery receipt

This records the first foil release, fairy
`f3daf0096b5ff8192dab9c815807515a098f97c7`, combining art `faab289` with the
initial string drag implementation. The current approved letter polish and
body/string interaction receipt is [LETTER-LIVE.md](LETTER-LIVE.md).

The generated `app/dist-hosted` tree was built in the isolated worktree with
`make -C app build-hosted MCPS=/home/corvis/PROJECTS/MCPs`, then published to
the canonical mirror source. A retained previous tree and a complete SHA-256
comparison guarded that replacement. No source file was edited in the main
checkout. The existing mirror delivered it to demure.

MEASURED 2026-12-21T02:54:27Z, from `date -u +%Y-%m-%dT%H:%M:%SZ`:
asset version `b12696c2f281`, bear bundle `cd820357d81f`, balloon bundle
`215309a509f0`. The unchanged serving image is
`sha256:e6ab69e33a0f9e53a9bf7fb007e9e469ff0c11f92a45bf605e41a53bb20023b1`;
the mounted application bytes were built from the fairy revision above.

## Cache and byte verification

Run from the repository root after building the same revision:

```bash
node --input-type=module > /tmp/a2-cache-after.log <<'JS'
import assert from 'node:assert/strict';
import {readdir,readFile} from 'node:fs/promises';
const root='app/dist-hosted';
const versions=await readdir(root+'/versions');
const version=prefix=>versions.find(v=>v.startsWith(prefix)).slice(prefix.length);
const asset=version('assets-');
const paths=[...(await readdir(root+'/bear')).filter(p=>p.endsWith('.webp')).map(p=>'bear/'+p),...(await readdir(root+'/balloons/sprites')).filter(p=>p.endsWith('.png')).map(p=>'balloons/sprites/'+p)];
const pairs=paths.map(p=>[p,asset]);
pairs.push(['bear.js',version('bear-js-')],['balloons.js',version('balloons-js-')]);
for(let i=0;i<pairs.length;i+=8) {
 await Promise.all(pairs.slice(i,i+8).map(async ([path,v])=>{
  const url='https://bear.austinwagner.org/'+path+'?v='+v;
  const first=await fetch(url,{method:'GET'}); assert.equal(first.status,200,url);
  const bytes=Buffer.from(await first.arrayBuffer());
  const second=await fetch(url,{method:'GET'}); assert.equal(second.status,200,url);
  const secondBytes=Buffer.from(await second.arrayBuffer());
  assert.deepEqual(bytes,secondBytes,url);
  assert.deepEqual(bytes,await readFile(root+'/'+path),url);
  const cache=second.headers.get('cache-control')??'';
  for(const value of ['public','max-age=31536000','immutable']) assert(cache.includes(value),url+' '+cache);
  assert.equal(second.headers.get('cf-cache-status'),'HIT',url);
 }));
}
console.log(JSON.stringify({version:asset,checked:pairs.length,secondHit:pairs.length,byteMatches:pairs.length}));
for(const path of ['','bear.js','bear/poster.webp','balloons/sprites/15_HEART.png']) {
 const response=await fetch('https://bear.austinwagner.org/'+path,{method:'GET'});
 const cache=response.headers.get('cache-control')??'';
 assert(cache.includes('private')&&cache.includes('no-cache'),path+' '+cache);
 await response.arrayBuffer();
}
console.log('HTML and unversioned assets private/no-cache: PASS');
JS
```

Observed: all 381 assets matched both requests and the built bytes; all 381
second requests were edge HIT with public, one-year immutable cache headers.
HTML and sampled unversioned assets remained private/no-cache.
All 362 bear sprite hashes still match both committed lists, including every
one of the 254 original frames. Only the 15 balloon/banner sprites changed.

The live HTML contains neither the old asset token `ee6d44e2ab25` nor old
bear bundle token `9782f473473d`. Only the three new sentinels exist on demure.
An origin request for the old heart URL returns 404. Previously cached URLs
remain at an edge until the existing one-hour expiry/revalidation policy
retires them; the delivered page requests only the new URLs. A direct old-heart
request was still an edge HIT at age 1966 seconds. Liaison DM 19025 accepted
this explicit distinction for A3 and confirmed no immediate CDN purge is needed.

## Load and interactions

Measurements use the committed harness, on demure for both before and after:

```bash
cd app
date -u +%Y-%m-%dT%H:%M:%SZ
node tests/delivery/load-live.ts https://bear.austinwagner.org --mode load --runs 5
node tests/delivery/load-live.ts https://bear.austinwagner.org --mode poke --pokes 5
```

The first post-publication load attempt timed out waiting for startup. A fresh
browser loaded normally without errors or 404s. That attempt is excluded from
successful medians and retained as a limitation of the measurement.

The completed retry, started at `date -u` 2026-12-21T02:56:53Z, passed all
four conditions. These are five-run medians, in milliseconds:

| Condition | Before | After | Limit |
| --- | ---: | ---: | ---: |
| Cold whole | 3269.2 | 2883.1 | 5000 |
| Returning whole | 2699.4 | 2632.4 | 4500 |
| Same-tab reload whole | 2695.4 | 2428.5 | 5000 |
| Cold, 20 Mbps/40 ms whole | 19008.8 | 19121.7 | 21000 |
| Cold awake | 732.8 | 668.4 | 1330 |
| 20 Mbps awake | 2164.3 | 2032.8 | 3210 |
| 20 Mbps poster | 542.3 | 474.7 | 580 |

Across the completed 20 navigations: zero HTTP 404s, zero page errors,
zero separate manifest requests and zero telemetry beacons. The normal cold
wire median rose from 46,036,035 to 46,495,468 bytes, reflecting the new foil
images and drag code. This is a performance sample, not an availability claim.

MEASURED 2026-12-21T02:59:37Z (`date -u`): poke press/release medians were
27.0/87.5 ms, within the 40/120 ms bars. The complete poke harness did **not**
pass: its global changed-pixel box included transient front snowflakes and
reported 108x135 pixels. The same-frame control compares only three instants;
a flake crossing a previously clear pixel during the pressed instant satisfies
its return-to-baseline predicate. Independent worker review confirmed that
path (DM 19030). This is not reported as a successful pixel-box measurement.

`app/src/bear/plush.ts` and `scene.ts` are byte-identical to the before revision.
The live bundle bytes match the reviewed build; its existing fixed offscreen
plush layer is 72x72, radius 36, inward displacement 7.5/5+2, shadow alpha
0.055. The 2026-12-19 values were radius 72, displacement 15/10+4 and shadow
0.11. Timing and unchanged implementation support preservation of quick poke;
the snow-contaminated pixel verifier needs a separate correction.

Live mouse and native touch attach, anchor and re-drag probes both passed,
including touch cancellation, zero page errors/404s and no old sprite URLs.
The operator subsequently approved the heart and requested calmer letters
and body dragging with a naturally hanging loose string. Those are explicit
follow-ups `667d4544` and `6a4cd00c`, not part of this first revision's receipt.

The independent live drag probe runs from `app/` with the same locked Playwright
dependency. It exercises the shipped page, checks all sprite requests carry the
new version, and drives mouse and native Chromium touch events:

```bash
node --input-type=module <<'JS'
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const browser = await chromium.launch({headless:true});
try {
 for (const mode of ['mouse','touch']) {
  const page = await browser.newPage({viewport:{width:1600,height:900},hasTouch:true});
  const failures = [];
  page.on('request', r => { if (/\.(png|webp)(\?|$)/.test(r.url()) && !r.url().endsWith('?v=b12696c2f281')) failures.push('stale asset '+r.url()); });
  page.on('pageerror', e => failures.push(e.message));
  page.on('response', r => {if(r.status()===404) failures.push(r.url());});
  await page.goto('https://bear.austinwagner.org');
  await page.waitForFunction(() => document.querySelector('progress')?.hidden && document.querySelector('canvas')?.dataset.stringX);
  const canvas = page.locator('canvas');
  const box = await canvas.boundingBox();
  assert(box);
  const point = (x,y) => ({x:box.x+x*box.width/1600,y:box.y+y*box.height/720});
  const state = () => canvas.evaluate(e=>({...e.dataset}));
  const cdp = await page.context().newCDPSession(page);
  async function drag(x,y,cancel=false) {
   const s = await state();
   const from = point(Number(s.stringX),Number(s.stringY)), to=point(x,y);
   if(mode==='mouse') {
    await page.mouse.move(from.x,from.y);
    await page.mouse.down();
    await page.mouse.move(to.x,to.y,{steps:16});
    await page.mouse.up();
   } else {
    const contact = p=>[{...p,id:1,radiusX:6,radiusY:6,force:1}];
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:contact(from)});
    for(let i=1;i<=16;i++) await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:contact({x:from.x+(to.x-from.x)*i/16,y:from.y+(to.y-from.y)*i/16})});
    await cdp.send('Input.dispatchTouchEvent',{type:cancel?'touchCancel':'touchEnd',touchPoints:[]});
   }
  }
  async function expectMode(expected) {
   await page.waitForFunction(value=>document.querySelector('canvas')?.dataset.heart===value,expected);
   await page.waitForTimeout(450);
   assert.equal((await state()).heart,expected);
  }
  const initial=await state();
  await drag(Number(initial.x),506);
  await expectMode('carried');
  assert.equal((await state()).carrying,'true');
  await drag(1200,520);
  await expectMode('anchored');
  assert.equal((await state()).anchorX,'1200');
  assert.equal((await state()).anchorY,'520');
  await page.waitForTimeout(800);
  assert(Math.hypot(Number((await state()).stringX)-1200,Number((await state()).stringY)-520)<12);
  await drag(1100,470);
  await expectMode('anchored');
  assert.equal((await state()).anchorX,'1100');
  await drag(Number((await state()).x),506);
  await expectMode('carried');
  if(mode==='touch') {
   await drag(Number((await state()).x),506,true);
   await expectMode('anchored');
   assert.equal((await state()).carrying,'false');
  }
  assert.deepEqual(failures,[]);
  console.log(mode+': attach, anchor, re-drag both states PASS; errors/404=0');
  await page.screenshot({path:'/tmp/a2-drag-live-'+mode+'.png'});
  await page.close();
 }
} finally {await browser.close();}
JS
```

