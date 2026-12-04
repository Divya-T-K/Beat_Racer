"""Level 2 balance bots. Usage: python3 level2_bots.py [careful|spam|all]"""
import asyncio, json, sys, pathlib
from playwright.async_api import async_playwright
HERE = pathlib.Path(__file__).resolve().parent
URL = (HERE.parent / 'index.html').as_uri()
SHOTS = HERE / 'screenshots'
SHOTS.mkdir(exist_ok=True)
BOT = r'''
window.__bot2 = async function(mode, jitter){
  const B=window.__beatRacer, G=B.game, I=B.beatInterval(), C=B.CFG;
  const press=c=>window.dispatchEvent(new KeyboardEvent('keydown',{code:c,key:c}));
  const rel=c=>window.dispatchEvent(new KeyboardEvent('keyup',{code:c,key:c}));
  let steerKey=null; const setSteer=k=>{ if(steerKey===k) return; if(steerKey) rel(steerKey); steerKey=k; if(k) press(k); };
  let emptyAt=null, planned=-99, off=0, done=false, drift=null, flickUntil=-1, minEnergy=999, rewinds=0, lastDist=0;
  const obsAhead = (u) => G.obstacles.some(o=>!o.hit && o.d>G.dist-40 && o.d<G.dist+520 && Math.abs(o.u-u)*170 < (o.type==='cone'?12:30)+30);
  while(G.state==='PLAYING'){
    await new Promise(r=>requestAnimationFrame(r));
    const t=G.songTime;
    if (G.dist < lastDist-300) rewinds++; lastDist=G.dist;
    if (G.energy!=null) { minEnergy=Math.min(minEnergy,G.energy); if (G.energy===0 && emptyAt===null) emptyAt=Math.round(G.dist/16); }
    const k=Math.ceil((t-0.2)/I);
    if (k!==planned){ planned=k; off=(Math.random()*2-1)*jitter; done=false; }
    const due = k>=0 && !done && t>=k*I+off;
    const action = k>=0 ? B.projectedAction(k) : null;
    const sw = G.switches.find(s=>!s.active && G.dist>=s.d-20 && G.dist<=s.d+s.len);
    const pad = B.switchPadUnderCar();
    if (due){
      done=true;
      if (mode==='spam'){ press('ArrowUp'); rel('ArrowUp'); }
      else if (action==='D'){ press('Space'); flickUntil=t+0.15; }
      else if (action==='A' || (pad && !pad.decoy && !pad.sw.active) || G.speed < C.MAX_SPEED*0.82){ press('ArrowUp'); rel('ArrowUp'); }
    }
    if (flickUntil>0 && t>flickUntil && !drift){ rel('Space'); flickUntil=-1; }
    // corners
    const zc = G.corners.find(c=>G.dist>=c.d-C.DRIFT_ZONE_BEFORE && G.dist<=c.d+C.DRIFT_ZONE_AFTER && !c.judged);
    if (!drift && zc){
      const nb=Math.round(t/I); if (Math.abs(t-nb*I)<0.05 && G.dist>=zc.d-C.DRIFT_ZONE_BEFORE+30){
        setSteer(zc.dir<0?'ArrowLeft':'ArrowRight'); press('Space'); drift=zc; }
    }
    if (drift){
      if (G.dist > drift.d+drift.len){ rel('Space'); drift=null; }
      else { setSteer(drift.dir<0?'ArrowLeft':'ArrowRight');
             const err=B.roadCenter(G.dist+120)-G.car.x; if (Math.abs(err)>60) setSteer(err>0?'ArrowRight':'ArrowLeft'); continue; }
    }
    // lane choice: switch pad lane if a switch is near, else a lane free of obstacles
    let u=0;
    const nextSw = G.switches.find(s=>!s.active && s.d+s.len>G.dist && s.d-G.dist<900);
    if (nextSw) u = nextSw.side*0.5;
    else if (obsAhead(0)) u = !obsAhead(-0.5) ? -0.5 : 0.5;
    const target=B.roadCenter(G.dist+150)+u*170;
    const err=target-G.car.x;
    setSteer(err>14?'ArrowRight':err<-14?'ArrowLeft':null);
  }
  setSteer(null); rel('Space');
  return {mode, state:G.state, reason:G.loseReason, time:+G.finalTime.toFixed(1), dist:Math.round(G.dist), score:Math.floor(G.score), energy:G.energy, minEnergy,
    stats:G.stats, crashes:G.crashes, switches:G.switches.map(s=>s.active), corners:G.corners.map(c=>c.result), rewinds, emptyAtUnits:emptyAt};
};'''
async def run_bot(pg, mode, jitter):
    await pg.evaluate('__beatRacer.startLevel(1)'); await pg.wait_for_timeout(100)
    return await pg.evaluate(f'__bot2("{mode}", {jitter})')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        pg=await b.new_page(viewport={'width':1100,'height':700})
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m: m.type=='error' and errs.append(m.text))
        await pg.goto(URL); await pg.wait_for_timeout(400); await pg.evaluate(BOT)
        ev=lambda s: pg.evaluate(s)
        await pg.screenshot(path=str(SHOTS / f'l2_title.png'))
        await pg.keyboard.press('Digit2'); await pg.wait_for_timeout(300)
        print('L2 settings:', await ev('(()=>{const C=__beatRacer.CFG,G=__beatRacer.game;return {lvl:G.levelIndex, bpm:C.BPM, maxKmh:Math.round(C.MAX_SPEED*C.SPEED_TO_KMH), timer:C.TIME_LIMIT, units:C.TRACK_LENGTH/C.PX_PER_UNIT, hits:C.COLLISION_LIMIT, cap:C.RESOURCE_CAP, energy:G.energy, win:[C.PERFECT_WINDOW,C.GOOD_WINDOW]}})()'))
        which = sys.argv[1] if len(sys.argv)>1 else 'all'
        if which in ('all','careful'):
            async def shots():
                for i,ms in enumerate([5500, 4000, 3500, 4000, 5000]):
                    await pg.wait_for_timeout(ms); await pg.screenshot(path=str(SHOTS / f'l2_run{i}.png'))
            sh=asyncio.create_task(shots())
            r=await run_bot(pg,'careful',0.10); print('CAREFUL:', json.dumps(r))
            try: await asyncio.wait_for(sh, 1)
            except Exception: sh.cancel()
            await pg.wait_for_timeout(400); await pg.screenshot(path=str(SHOTS / f'l2_complete.png'))
            r=await run_bot(pg,'careful',0.10); print('CAREFUL #2:', json.dumps({k:r[k] for k in ['state','reason','time','energy','minEnergy','rewinds','crashes','switches']}))
        if which in ('all','spam'):
            r2=await run_bot(pg,'spam',0.15); print('SPAM #1:', json.dumps({k:r2[k] for k in ['state','reason','time','dist','energy','emptyAtUnits']}))
            r=await run_bot(pg,'spam',0.15); print('SPAM:', json.dumps({k:r[k] for k in ['state','reason','time','dist','energy','switches','rewinds','emptyAtUnits']}))
            await pg.wait_for_timeout(400); await pg.screenshot(path=str(SHOTS / f'l2_energy_lose.png'))
        print('ERRORS', errs)
        await b.close()
asyncio.run(main())
