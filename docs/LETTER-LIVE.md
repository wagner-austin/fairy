# Letter polish and body drag delivery

The current live application is fairy
`87c34470ac182618c6794ddacc17e86eb1f07c41`. It combines the approved
middle foil finish from [LETTER-POLISH.md](LETTER-POLISH.md) with body/string
dragging, a freely hanging anchored string, and the snow-aware poke verifier.

MEASURED 2026-12-21T03:36:02Z (`date -u +%Y-%m-%dT%H:%M:%SZ`):
asset version `7c432c888a93`, bear bundle `d69cf97b6581`, balloon bundle
`8263898dde48`. The unchanged demure serving image is
`sha256:e6ab69e33a0f9e53a9bf7fb007e9e469ff0c11f92a45bf605e41a53bb20023b1`;
the mounted application bytes were built from the fairy revision above.

## Review and package evidence

Independent art source GO: liaison DM 19050. Body/string and verifier source
GO: board posts `8f48f129` and `1cea95e5`, after reading the actual
`b06b44d..87c3447` diff and recomputing stable patch ID
`a28b687f8787ab91df51a1b3ce26451d2148039a`.

`make -C app check-fleet` passed on lavender at the exact live revision:
job `b045e86e-3f9d-4eee-bb7e-8d102b60976c`, 156 tests, zero failures,
100% statements and branches, 203 seconds within the 300-second budget.
It ended 2026-12-21T03:35:07Z. Art fleet evidence is in LETTER-POLISH.md.

The independent staged browser probe exposed an anchored heart being pushed
about 58 pixels away by collisions with banner letters behind it. The final
source skips heart/letter contacts while dragging or anchored, matching the
foreground drawing order. Carried-heart scattering remains unchanged.
The regression test covers a real banner overlap and both body orderings.

## Publication and preservation

Build from the repository root:

```bash
make -C app build-hosted -o setup MCPS=/home/corvis/PROJECTS/MCPs
sha256sum -c docs/foil-preview/heart-approved.sha256
sha256sum -c docs/foil-preview/bear-before.sha256
git diff --name-only 739df87 87c34470ac182618c6794ddacc17e86eb1f07c41 -- assets/balloons/sprites app/static/bear
```

Both approved heart hashes and all 362 bear hashes passed. The sprite diff
contains exactly the 14 banner letters. The 254 original bear frames and
108 carry frames were never re-rendered.

The generated publication used the following replacement with complete
byte verification and rollback. It reported 390 verified files. The existing
mirror carried the new tree to demure; no main-checkout source was edited.

```bash
python3 - <<'PY'
from pathlib import Path
import hashlib
import shutil

source = Path("/home/corvis/PROJECTS/fairy-codex-handoff-a2f9c488-0221-1221/app/dist-hosted")
target = Path("/home/corvis/PROJECTS/fairy/app/dist-hosted")
stage = target.with_name(".dist-hosted-667d-next")
backup = target.with_name(".dist-hosted-667d-rollback")

def hashes(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}

assert target.is_dir() and not stage.exists() and not backup.exists()
assert (source / "versions/assets-7c432c888a93").is_file()
expected = hashes(source)
previous = hashes(target)
shutil.copytree(source, stage)
assert hashes(stage) == expected
target.rename(backup)
try:
    stage.rename(target)
    assert hashes(target) == expected
except BaseException:
    if target.exists():
        shutil.rmtree(target)
    backup.rename(target)
    assert hashes(target) == previous
    raise
print(f"Published and verified {len(expected)} files; rollback retained at {backup}")
PY
```

The cache audit in [FOIL-LIVE.md](FOIL-LIVE.md#cache-and-byte-verification),
run against this build with its derived version tokens, passed all 381
versioned URLs: both responses matched the built bytes and all second
requests were HIT with public, one-year immutable cache headers. HTML and
sampled unversioned assets remained private/no-cache.

Only the three current sentinel files exist on demure. The live page
requests only the new asset token. The retired first-release URL returned
404 at the origin with:

```bash
ssh demure 'ls /home/corvis/ziggurat/bear-app/versions'
ssh demure 'docker exec mcp-bear-files wget -S -O /dev/null "http://127.0.0.1/balloons/sprites/01_M.png?v=b12696c2f281"'
```

Previously cached direct old URLs may remain available until their existing
edge TTL/revalidation policy expires. This is the accepted cache-retirement
behavior from liaison DM 19025, not an immediate global purge.

## Live interaction probe

Run from `app/` at the live revision:

```bash
node --input-type=module <<'JS'
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const browser = await chromium.launch({headless:true});
try {
 for (const mode of ['mouse','touch']) {
  const page = await browser.newPage({viewport:{width:1600,height:900},hasTouch:true});
  const failures = [];
  page.on('request', r => { const u=new URL(r.url()); if ((u.pathname.endsWith('.png') || u.pathname.endsWith('.webp')) && u.searchParams.get('v')!=='7c432c888a93') failures.push('stale asset '+r.url()); });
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
  async function drag(handle,x,y,cancel=false) {
   const s = await state();
   const from = handle==='body' ? point(Number(s.heartX),Number(s.heartY)) : point(Number(s.stringX),Number(s.stringY));
   const to=point(x,y);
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
   await page.waitForTimeout(expected==='carried'?1600:450);
   assert.equal((await state()).heart,expected);
  }
  await drag('body',1180,280);
  await expectMode('anchored');
  assert(Math.abs(Number((await state()).anchorX)-1180)<12);
  await page.waitForTimeout(1800);
  let s=await state();
  assert(Number(s.stringY)-Number(s.heartY)>230,'loose tail must hang below heart');
  assert(Math.abs(Number(s.stringX)-Number(s.heartX))<70,'loose tail must settle below heart');
  await drag('body',Number(s.x),430);
  await expectMode('carried');
  assert.equal((await state()).carrying,'true');
  await drag('string',1180,360);
  await expectMode('anchored');
  await page.waitForTimeout(1800);
  await page.waitForFunction(()=>{const d=document.querySelector('canvas')?.dataset; return d && Math.hypot(Number(d.heartX)-Number(d.anchorX),Number(d.heartY)-Number(d.anchorY))<45;},undefined,{timeout:6000});
  s=await state();
  assert(Number(s.stringY)-Number(s.heartY)>230,'string re-drag must leave a freely hanging tail');
  assert(Math.hypot(Number(s.heartX)-Number(s.anchorX),Number(s.heartY)-Number(s.anchorY))<45,'balloon must stay near its anchor');
  await drag('string',Number(s.x),506);
  await expectMode('carried');
  if(mode==='touch') {
   await drag('body',Number((await state()).x),430,true);
   await expectMode('anchored');
   assert.equal((await state()).carrying,'false');
  } else {
   s=await state();
   const body=point(Number(s.heartX),Number(s.heartY));
   await page.mouse.click(body.x,body.y);
   await expectMode('returning');
   assert.equal((await state()).carrying,'false');
  }
  assert.deepEqual(failures,[]);
  console.log(mode+': body/string attach, anchor, free-hanging tail, re-drag and release/cancel PASS; errors/404=0');
  await page.screenshot({path:'/tmp/a2-drag-live-'+mode+'.png'});
  await page.close();
 }
} finally {await browser.close();}
JS
```

Both mouse and native CDP touch runs passed: body and string attachment,
anchored drop, gravity-hanging tail, re-drag, carried-body tap release and
touch cancellation. No stale sprite requests, page errors or HTTP 404s were
observed. A first diagnostic attempted to grab a tail below the canvas;
the final probe uses an on-canvas drop and waits for the carried heart to
settle before its next press.

## Load and poke

Measurements use the committed CLI at the live fairy revision. Run load
on demure and poke on ziggurat, from the corresponding `app/` directory:

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
node tests/delivery/load-live.ts https://bear.austinwagner.org --mode load --runs 5
date -u +%Y-%m-%dT%H:%M:%SZ
node tests/delivery/load-live.ts https://bear.austinwagner.org --mode poke --pokes 5
```

MEASURED 2026-12-21T03:37:35Z (`date -u`): five live pokes passed with
21.60 ms median press, 91.00 ms median release and a maximum 72 x 72 pixel
dent box. All five retained the same bear frame and page errors were zero.
The raw snow-contaminated box reached 163 x 173 pixels. The verifier retains
the full 200 x 200 crop and excludes only disconnected, small, brightening
components matching the scene's snowflake bounds. It does not crop to the
expected dent radius. Its limitation is that an identically small, bright
disconnected defect could resemble a snowflake; oversized and dark defects
remain covered by negative acceptance tests.

Product poke behavior remains the approved 72-pixel patch with radius 36,
inward displacement 7.5 X and 5 + 2 Y, and shadow alpha 0.055. The original
2026-12-19 values were radius 72, displacement 15 X and 10 + 4 Y, shadow
0.11, and nominal press/release 60/220 ms. No product poke source changed in
this follow-up.

MEASURED 2026-12-21T03:36:35Z (`date -u`), five navigations per condition:

| Full-load condition | First foil release | Current release | Limit |
| --- | ---: | ---: | ---: |
| Cold fresh profile | 2883.1 ms | 3059.5 ms | 5000 ms |
| Returning visitor | 2632.4 ms | 2753.3 ms | 4500 ms |
| Same-tab reload | 2428.5 ms | 2543.8 ms | 5000 ms |
| Cold, 20 Mbps / 40 ms RTT | 19121.7 ms | 19021.3 ms | 21000 ms |

Cold awake was 657.8 ms; throttled awake was 2177.6 ms and poster 512.4 ms,
all within their 1330/3210/580 ms limits. Cold wire bytes were 46,226,894,
down from 46,495,468 in the first foil release. All 20 navigations had zero
HTTP 404s, page errors, separate manifest requests and beacon requests.
This is a sampled performance receipt, not an availability guarantee.

The prior generated-tree backup was removed only after these checks passed.
The temporary staged HTTP server was stopped. Phase 2 remains planned and
unstaffed in PLAN.md; no local reference photographs were accessed.

