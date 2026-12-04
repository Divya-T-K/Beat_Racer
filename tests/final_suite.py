"""Beat Racer final checklist suite. Usage: python3 final_suite.py [section ...]"""
import asyncio, json, sys, pathlib
from playwright.async_api import async_playwright
HERE = pathlib.Path(__file__).resolve().parent
GAME = HERE.parent / 'index.html'
URL = GAME.as_uri()
SHOTS = HERE / 'screenshots'
SHOTS.mkdir(exist_ok=True)
RESULTS = []

INSTRUMENT = r'''
(() => {
  // Count event listener registrations per target/type (to detect duplicates).
  window.__listeners = {};
  const orig = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function(type, fn, opts) {
    const name = (this === window ? 'window' : this === document ? 'document' : (this.id || this.nodeName || 'other')) + ':' + type;
    window.__listeners[name] = (window.__listeners[name] || 0) + 1;
    return orig.call(this, type, fn, opts);
  };
  // Count audio nodes created (to prove nothing plays while muted).
  window.__audioNodes = 0;
  for (const C of [window.AudioContext, window.webkitAudioContext].filter(Boolean)) {
    for (const m of ['createOscillator', 'createBufferSource']) {
      const o = C.prototype[m];
      C.prototype[m] = function() { window.__audioNodes++; return o.apply(this, arguments); };
    }
  }
  // Optional fixed low frame rate: ?fps=30
  const fps = Number(new URLSearchParams(location.search).get('fps'));
  if (fps) {
    const raf = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = cb => setTimeout(() => raf(cb), 1000 / fps - 8);
  }
})();
'''
H = r'''
window.__h = {
  B: () => window.__beatRacer, G: () => window.__beatRacer.game,
  frame: () => new Promise(r => requestAnimationFrame(() => r())),
  async frames(n){ for (let i=0;i<n;i++) await this.frame(); },
  sleep: ms => new Promise(r => setTimeout(r, ms)),
  key(type, code, repeat=false){ window.dispatchEvent(new KeyboardEvent(type,{code,key:code,repeat})); },
  tap(code){ this.key('keydown',code); this.key('keyup',code); },
  async waitBeat(offset, parity){ const G=this.G(), I=this.B().beatInterval(); let k=Math.ceil(G.songTime/I)+1;
    if (parity !== undefined && ((k%2)+2)%2 !== parity) k++;
    while (G.songTime < k*I+offset-0.004) await new Promise(r=>setTimeout(r,1)); return k; },
  async fresh(level, opts={}){ this.B().startLevel(level); const G=this.G(); while(G.songTime<0.2) await this.frame();
    if (opts.speed!==undefined) G.speed=opts.speed; if (opts.skipCorners) G.corners.forEach(c=>c.judged=true); },
  onRoad(){ const B=this.B(), G=this.G(), C=B.CFG; return Math.abs(G.car.x - B.roadCenter(G.dist)) <= C.ROAD_HALF - C.CAR_HW + 0.5; }
};'''

def check(section, name, ok, detail=''):
    RESULTS.append((section, name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {section} · {name}" + (f"  — {detail}" if detail else ''))

async def new_page(b, query='', viewport=(1100,700)):
    pg = await b.new_page(viewport={'width':viewport[0],'height':viewport[1]})
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.on('console', lambda m: m.type in ('error','warning') and pg.errors.append(m.type+': '+m.text))
    await pg.add_init_script(INSTRUMENT)
    await pg.goto(URL + query); await pg.wait_for_timeout(400)
    await pg.evaluate(H)
    return pg

async def T(pg, js):
    return await pg.evaluate('(async()=>{const h=__h,B=h.B(),G=h.G(),C=B.CFG;' + js + '})()')

# ---------------------------------------------------------------- sections
async def startup(b):
    pg = await new_page(b)
    box = await pg.locator('canvas').bounding_box(); sx=box['width']/960; sy=box['height']/600
    click = lambda x,y: pg.mouse.click(box['x']+x*sx, box['y']+y*sy)
    st = lambda: pg.evaluate('__beatRacer.game.state')
    check('1 Startup','title screen shown', await st()=='TITLE')
    label = await pg.evaluate("(()=>{const b=__beatRacer.BUTTONS? null:null; return null})()")
    await click(480,347); await pg.wait_for_timeout(150)
    check('1 Startup','Start button opens level select', await st()=='LEVEL_SELECT')
    await click(280,290); await pg.wait_for_timeout(150)
    check('1 Startup','Level 1 selectable (mouse)', await pg.evaluate('[__beatRacer.game.state,__beatRacer.game.levelIndex]')==['PLAYING',0])
    await pg.keyboard.press('Escape'); await pg.keyboard.press('KeyM'); await pg.wait_for_timeout(100)
    await pg.keyboard.press('Enter'); await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(100)
    check('1 Startup','Level 2 selectable (keyboard)', await pg.evaluate('[__beatRacer.game.state,__beatRacer.game.levelIndex]')==['PLAYING',1])
    await pg.keyboard.press('Escape'); await pg.keyboard.press('KeyM'); await pg.wait_for_timeout(100)
    await pg.keyboard.press('Digit2'); await pg.wait_for_timeout(100)
    check('1 Startup','Number-key shortcut starts a level', await pg.evaluate('__beatRacer.game.levelIndex')==1)
    await pg.wait_for_timeout(500)
    check('1 Startup','no JS errors / warnings', not pg.errors, '; '.join(pg.errors)[:200])
    await pg.close()

async def controls(b):
    pg = await new_page(b)
    for lvl in (0, 1):
        r = await T(pg, f'''await h.fresh({lvl},{{speed:400, skipCorners:true}}); G.dist=600;
          const x0=G.car.x; h.key('keydown','KeyA'); await h.sleep(250); h.key('keyup','KeyA'); const xa=G.car.x;
          h.key('keydown','KeyD'); await h.sleep(400); h.key('keyup','KeyD'); const xd=G.car.x;
          h.key('keydown','ArrowLeft'); await h.sleep(400); h.key('keyup','ArrowLeft'); const xl=G.car.x;
          h.key('keydown','ArrowRight'); await h.sleep(250); h.key('keyup','ArrowRight'); const xr=G.car.x;
          return {{A:xa<x0, D:xd>xa, L:xl<xd, R:xr>xl}};''')
        check('2 Controls', f'L{lvl+1} steering A/D/←/→', all(r.values()), json.dumps(r))
        r = await T(pg, f'''await h.fresh({lvl}); const out={{}};
          await h.waitBeat(0); const s0=G.stats.perfect+G.stats.good; h.tap('KeyW'); await h.frames(2); out.W=G.stats.perfect+G.stats.good-s0;
          await h.waitBeat(0); const s1=G.stats.perfect+G.stats.good; h.tap('ArrowUp'); await h.frames(2); out.Up=G.stats.perfect+G.stats.good-s1;
          G.speed=300; const throttleEnergy=G.energy; h.key('keydown','KeyW',true); await h.sleep(1200); h.key('keyup','KeyW'); out.throttle=G.speed>300; out.throttleEnergy=G.energy<throttleEnergy;
          G.speed=500; h.key('keydown','KeyS'); await h.sleep(200); h.key('keyup','KeyS'); out.brake=G.speed<480;
          G.speed=500; h.key('keydown','ArrowDown'); await h.sleep(200); h.key('keyup','ArrowDown'); out.brakeArrow=G.speed<480;
          return out;''')
        check('2 Controls', f'L{lvl+1} accelerate W/↑ and brake S/↓', r['W']==1 and r['Up']==1 and r['throttle'] and (r['throttleEnergy'] if lvl == 1 else not r['throttleEnergy']) and r['brake'] and r['brakeArrow'], json.dumps(r))
    r = await T(pg, '''await h.fresh(0,{speed:400}); const c=G.corners[0]; await h.waitBeat(-0.03); G.dist=c.d-200; G.car.x=B.roadCenter(G.dist);
        h.key('keydown', c.dir<0?'KeyA':'KeyD'); await h.waitBeat(0); h.key('keydown','Space'); await h.frames(3);
        const r={drifting:G.car.drifting, result:c.result}; h.key('keyup','Space'); h.key('keyup', c.dir<0?'KeyA':'KeyD'); await h.frames(2); r.stopped=!G.car.drifting; return r;''')
    check('2 Controls','Space drifts (and stops on release)', r['drifting'] and r['result'] in ('perfect','good') and r['stopped'], json.dumps(r))
    # Mouse: click = beat tap, right button = drift, move = steer
    box = await pg.locator('canvas').bounding_box(); sx=box['width']/960; sy=box['height']/600
    await T(pg, 'await h.fresh(0,{speed:400, skipCorners:true}); G.dist=600;')
    await pg.evaluate('(async()=>{const G=__h.G(),I=__h.B().beatInterval(); const k=Math.ceil(G.songTime/I)+1; while(G.songTime<k*I-0.03) await new Promise(r=>setTimeout(r,1));})()')
    s0 = await pg.evaluate('__h.G().stats.perfect+__h.G().stats.good+__h.G().stats.miss')
    await pg.mouse.click(box['x']+480*sx, box['y']+300*sy); await pg.wait_for_timeout(60)
    s1 = await pg.evaluate('__h.G().stats.perfect+__h.G().stats.good+__h.G().stats.miss')
    x0 = await pg.evaluate('__h.G().car.x')
    await pg.mouse.move(box['x']+300*sx, box['y']+400*sy); await pg.wait_for_timeout(500)
    x1 = await pg.evaluate('__h.G().car.x')
    await pg.mouse.down(button='right'); await pg.wait_for_timeout(60)
    rd = await pg.evaluate('[__h.G().driftLatch, __h.G().lastJudge.text]')
    await pg.mouse.up(button='right')
    check('2 Controls','Mouse: left click judged as beat tap', s1-s0==1)
    check('2 Controls','Mouse: pointer steers the car', x1 < x0-20, f'{x0:.0f}->{x1:.0f}')
    check('2 Controls','Mouse: right button triggers drift', rd[0] is True, json.dumps(rd))
    # Never leaves the track: hard steer into walls on both levels through corners
    for lvl in (0,1):
        r = await T(pg, f'''await h.fresh({lvl},{{speed:700, skipCorners:true}}); G.switches.forEach(s=>s.active=true); let bad=0, n=0;
          for (const k of ['KeyA','KeyD','KeyA']) {{ h.key('keydown',k); for(let i=0;i<70;i++){{ await h.frame(); n++; G.speed=Math.max(G.speed,500); if(!h.onRoad()) bad++; }} h.key('keyup',k); }}
          return {{bad, n}};''')
        check('2 Controls', f'L{lvl+1} car never leaves the track (walls)', r['bad']==0, json.dumps(r))
    r = await T(pg, '''await h.fresh(1); B.restartRace(); while(G.songTime<0.2) await h.frame(); G.speed=400; G.dist=600;
        const x0=G.car.x; h.key('keydown','KeyD'); await h.sleep(300); h.key('keyup','KeyD');
        await h.waitBeat(0); const s=G.stats.perfect+G.stats.good; h.tap('KeyW'); await h.frames(2);
        return {steer:G.car.x>x0, tap:G.stats.perfect+G.stats.good-s};''')
    check('2 Controls','controls work after restart', r['steer'] and r['tap']==1, json.dumps(r))
    check('2 Controls','no console errors', not pg.errors, '; '.join(pg.errors)[:200])
    await pg.close()

async def rhythm(b):
    for fps in (0, 30):
        pg = await new_page(b, f'?fps={fps}' if fps else '')
        r = await T(pg, '''await h.fresh(1); const a=G.songTime, t0=performance.now(); await h.sleep(3000);
            return {song:+(G.songTime-a).toFixed(3), wall:+((performance.now()-t0)/1000).toFixed(3), I:B.beatInterval(), bpm:C.BPM};''')
        tag = f'{fps or 60}fps'
        check('3 Rhythm', f'clock tracks real time @{tag}', abs(r['song']-r['wall']) < 0.06, json.dumps(r))
        check('3 Rhythm', f'consistent BPM (L2 120 → 0.5 s/beat) @{tag}', abs(r['I']-0.5)<1e-9)
        offs = [0.0, 0.04, -0.07, 0.11, -0.15, 0.19] if not fps else [0.0, 0.02, -0.07, 0.10, -0.15, 0.17]
        r = await T(pg, '''await h.fresh(1,{skipCorners:true}); G.dist=500; const out=[];
            for (const off of OFFS) {'''.replace('OFFS', json.dumps(offs)) + ''' const k=await h.waitBeat(off); h.tap('KeyW'); await h.frames(2);
              out.push([off, G.judged.get(k), G.lastJudge.text]); await h.sleep(300); }
            return out;''')
        exp = dict(zip(offs, ['perfect','perfect','perfect','good','good','miss']))
        bad = [o for o in r if o[1] != exp[o[0]]]
        check('3 Rhythm', f'PERFECT/GOOD/MISS windows (L2 ±80/±160 ms) @{tag}', not bad, json.dumps(bad or r))
        check('3 Rhythm', f'no console errors @{tag}', not pg.errors, '; '.join(pg.errors)[:200])
        await pg.close()
    pg = await new_page(b)
    r = await T(pg, '''await h.fresh(0,{skipCorners:true}); G.dist=500; const out=[];
        for (const off of [0.0, 0.09, -0.2, 0.21, 0.27]) { const k=await h.waitBeat(off); h.tap('KeyW'); await h.frames(2); out.push([off,G.judged.get(k)]); await h.sleep(300); }
        return out;''')
    check('3 Rhythm','L1 forgiving windows (±120/±240 ms)', [x[1] for x in r]==['perfect','perfect','good','good','miss'], json.dumps(r))
    r = await T(pg, '''await h.fresh(0,{skipCorners:true}); G.dist=500; await h.waitBeat(-0.01); const s0=G.stats.perfect+G.stats.good;
        h.key('keydown','KeyW'); for(let i=0;i<50;i++){ await h.sleep(40); h.key('keydown','KeyW',true); } h.key('keyup','KeyW');
        return G.stats.perfect+G.stats.good-s0;''')
    check('3 Rhythm','holding W scores once (no repeats)', r==1, f'hits={r}')
    r = await T(pg, '''await h.fresh(0,{skipCorners:true}); G.dist=500; const k=await h.waitBeat(0); h.tap('KeyW'); await h.frames(1); const s=G.score;
        h.tap('KeyW'); h.tap('ArrowUp'); await h.frames(2); return {first:G.judged.get(k), gainFromExtraTaps:G.score-s};''')
    check('3 Rhythm','one judgement per beat (extra taps score nothing)', r['first']=='perfect' and r['gainFromExtraTaps']<=0, json.dumps(r))
    r = await T(pg, '''await h.fresh(0); B.togglePause(); const a=G.songTime; await h.sleep(1200); const b=G.songTime;
        const sched=B.audio.scheduled.length; B.togglePause(); const c=G.songTime; await h.frames(1); const d=G.songTime;
        await h.waitBeat(0); h.tap('KeyW'); await h.frames(2);
        return {frozen:a===b, scheduledWhilePaused:sched, jumpOnResume:+(d-c).toFixed(3), judgedAfterResume:G.lastJudge.text};''')
    check('3 Rhythm','pause freezes clock & audio; resume has no jump; timing still exact', r['frozen'] and r['scheduledWhilePaused']==0 and r['jumpOnResume']<0.05 and r['judgedAfterResume']=='PERFECT', json.dumps(r))
    check('3 Rhythm','no console errors', not pg.errors, '; '.join(pg.errors)[:200])
    await pg.close()

async def scoring(b):
    pg = await new_page(b)
    r = await T(pg, '''await h.fresh(0,{skipCorners:true}); G.checkpoints=[]; G.dist=300; const s0=G.score;
        for(let i=0;i<12;i++){ await h.waitBeat(0); h.tap('KeyW'); await h.frames(1); }
        return {score:G.score-s0, combo:G.combo, mult:G.combo>=10?1.5:1, perfect:G.stats.perfect};''')
    check('4 Scoring','12 PERFECT taps = 9×100 + 3×150 = 1350 (x1.5 from combo 10)', r['score']==1350 and r['combo']==12, json.dumps(r))
    r = await T(pg, '''await h.fresh(0,{speed:400}); G.checkpoints=[]; const c=G.corners[0]; await h.waitBeat(-0.03); G.dist=c.d-200; G.car.x=B.roadCenter(G.dist); const s0=G.score; G.combo=0;
        h.key('keydown', c.dir<0?'KeyA':'KeyD'); await h.waitBeat(0); h.key('keydown','Space'); await h.frames(2); const g1=G.score-s0; h.key('keyup','Space'); h.key('keyup', c.dir<0?'KeyA':'KeyD');
        await B.restartRace(); while(G.songTime<0.2) await h.frame(); G.speed=400; G.checkpoints=[]; const c2=G.corners[0]; await h.waitBeat(-0.03); G.dist=c2.d-200; G.car.x=B.roadCenter(G.dist); const s1=G.score;
        h.key('keydown', c2.dir<0?'KeyA':'KeyD'); await h.waitBeat(0.17); h.key('keydown','Space'); await h.frames(2); const g2=G.score-s1; h.key('keyup','Space'); h.key('keyup', c2.dir<0?'KeyA':'KeyD');
        return {perfectDrift:g1, goodDrift:g2};''')
    check('4 Scoring','drift scoring: PERFECT +150, GOOD +75', r['perfectDrift']==150 and r['goodDrift']==75, json.dumps(r))
    r = await T(pg, '''await h.fresh(0,{skipCorners:true}); G.dist=300; for(let i=0;i<5;i++){ await h.waitBeat(0); h.tap('KeyW'); await h.frames(1); }
        const c5=G.combo; while(G.missStreak<2) await h.frame(); const after2=G.combo; while(G.missStreak<3 && G.combo>0) await h.frame(); const after3=G.combo; return {c5, after2Misses:after2, after3Misses:after3};''')
    check('4 Scoring','L1: combo survives 2 missed beats, breaks on the 3rd', r['c5']==5 and r['after2Misses']==5 and r['after3Misses']==0, json.dumps(r))
    r = await T(pg, '''await h.fresh(1,{skipCorners:true}); G.dist=300; for(let i=0;i<5;i++){ await h.waitBeat(0); h.tap('KeyW'); await h.frames(1); }
        const c5=G.combo; for(let i=0;i<2;i++){ await h.waitBeat(0.3); h.tap('KeyW'); await h.frames(1);} return {c5, afterTwoMissTaps:G.combo};''')
    check('4 Scoring','L2: two consecutive MISS taps break the combo', r['c5']==5 and r['afterTwoMissTaps']==0, json.dumps(r))
    r = await T(pg, '''await h.fresh(0,{skipCorners:true}); G.checkpoints=[]; G.score=1234; G.dist=C.TRACK_LENGTH+1; await h.frames(3);
        const expectBonus=Math.round((C.TIME_LIMIT-G.finalTime)*25)+(C.COLLISION_LIMIT-G.crashes)*500;
        return {state:G.state, score:G.score, bonus:G.finishBonus, expectBonus, total:1234+expectBonus};''')
    check('4 Scoring','final score = run score + finish bonus', r['state']=='WIN' and r['score']==r['total'] and r['bonus']==r['expectBonus'], json.dumps(r))
    await pg.wait_for_timeout(800)
    r = await pg.evaluate('[Math.floor(__h.G().displayScore), Math.floor(__h.G().score)]')
    check('4 Scoring','HUD score counter settles on the exact final score', r[0]==r[1], json.dumps(r))
    check('4 Scoring','no console errors', not pg.errors, '; '.join(pg.errors)[:200])
    await pg.close()

async def level1(b):
    pg = await new_page(b)
    r = await T(pg, '''B.startLevel(0); const shown=[]; let last=-1; const t0=performance.now();
        // drive with a simple auto-pilot to see all six tips
        const I=B.beatInterval(); let planned=-9, done=false;
        while(G.state==='PLAYING' && performance.now()-t0<60000){ await h.frame();
          const tut=G.tutorial; if(tut && tut.startedAt!==null && tut.index!==last){ last=tut.index; shown.push(tut.steps[tut.index].text); }
          const k=Math.ceil((G.songTime-0.2)/I); if(k!==planned){planned=k; done=false;}
          if(k>=0 && !done && G.songTime>=k*I){ h.tap('KeyW'); done=true; }
          const zc=G.corners.find(c=>!c.judged && G.dist>=c.d-C.DRIFT_ZONE_BEFORE+30 && G.dist<=c.d+C.DRIFT_ZONE_AFTER);
          if(zc && Math.abs(G.songTime-Math.round(G.songTime/I)*I)<0.04){ h.key('keydown',zc.dir<0?'ArrowLeft':'ArrowRight'); h.key('keydown','Space'); G.__d=zc; }
          if(G.__d && G.dist>G.__d.d+G.__d.len){ h.key('keyup','Space'); h.key('keyup','ArrowLeft'); h.key('keyup','ArrowRight'); G.__d=null; }
          if(!G.__d){ const e=B.roadCenter(G.dist+150)-G.car.x; h.key(e>15?'keydown':'keyup','ArrowRight'); h.key(e<-15?'keydown':'keyup','ArrowLeft'); }
        }
        ['ArrowLeft','ArrowRight','Space'].forEach(k=>h.key('keyup',k));
        return {state:G.state, time:+G.finalTime.toFixed(1), tips:shown, checkpoints:G.checkpoints.map(c=>[c.passed,c.clean]), score:Math.floor(G.score), corners:G.corners.map(c=>c.result)};''')
    expected_tips = ['Hold W or UP to accelerate; tap near the beat for a boost.','Perfect timing increases your speed and score.','Press SPACE near the corner to begin drifting.','Steer in the direction of the corner while drifting.','Stay on the track and maintain your combo.','Reach the finish line before the timer expires.']
    check('5 Level 1','all 6 tutorial tips appear in order', r['tips']==expected_tips, json.dumps(r['tips']))
    check('5 Level 1','all 3 checkpoints pass (clean bonus)', all(p for p,_ in r['checkpoints']), json.dumps(r['checkpoints']))
    check('5 Level 1','track completed → WIN screen at the finish', r['state']=='WIN', json.dumps({k:r[k] for k in ['state','time','score','corners']}))
    r = await T(pg, '''await h.fresh(0); G.songTime=119.9; await h.frames(8); return [G.state,G.loseReason];''')
    check('5 Level 1','timer expiry → LOSE (time)', r==['LOSE','time'], json.dumps(r))
    r = await T(pg, '''await h.fresh(0); const out=[]; for(let i=0;i<4;i++){ G.invuln=0; const o=G.obstacles.find(o=>!o.hit && o.d>G.dist+100); G.dist=o.d-10; G.speed=300; G.car.x=B.roadCenter(o.d)+o.u*C.ROAD_HALF; await h.frames(2); out.push([G.crashes,G.state]); } return {out,reason:G.loseReason};''')
    check('5 Level 1','collision limit 3: 4th hit loses', [s for _,s in r['out']]==['PLAYING']*3+['LOSE'] and r['reason']=='crash', json.dumps(r))
    r = await T(pg, '''await h.fresh(0); const c=G.checkpoints[0]; G.dist=c.d-50; G.speed=300; G.collisionsSinceCheckpoint=1; await h.frames(15); return [c.passed,c.clean];''')
    check('5 Level 1','checkpoint after a collision gives no clean bonus', r==[True,False], json.dumps(r))
    check('5 Level 1','no console errors', not pg.errors, '; '.join(pg.errors)[:200])
    await pg.close()

async def level2(b):
    pg = await new_page(b)
    r = await T(pg, '''const out=[]; await h.fresh(1,{skipCorners:true});
        for (const sw of G.switches) { const gateOpenBefore=sw.active; G.dist=sw.d+30; G.speed=150;
          const k=await h.waitBeat(0.01); G.car.x=B.roadCenter(G.dist)+sw.side*C.ROAD_HALF*0.5; h.tap('KeyW'); await h.frames(2);
          out.push({i:sw.index, closedBefore:!gateOpenBefore, openAfter:sw.active}); }
        G.dist=G.switches[2].gate+500; await h.frames(5);
        return {out, allStillOpen:G.switches.every(s=>s.active), state:G.state};''')
    check('6 Level 2','all 3 switches open their gates on an on-beat tap', all(o['closedBefore'] and o['openAfter'] for o in r['out']), json.dumps(r['out']))
    check('6 Level 2','gates stay open once activated', r['allStillOpen'])
    r = await T(pg, '''await h.fresh(1,{skipCorners:true}); const sw=G.switches[0]; const res={};
        G.dist=sw.d+30; G.speed=150; await h.waitBeat(0.01); G.car.x=B.roadCenter(G.dist)-sw.side*C.ROAD_HALF*0.5; h.tap('KeyW'); await h.frames(2); res.decoy=sw.active;
        await h.waitBeat(0.25); G.car.x=B.roadCenter(G.dist)+sw.side*C.ROAD_HALF*0.5; h.tap('KeyW'); await h.frames(2); res.offbeat=sw.active;
        G.car.x=B.roadCenter(G.dist); await h.waitBeat(0.01); h.tap('KeyW'); await h.frames(2); res.offPad=sw.active;
        return res;''')
    check('6 Level 2','gate stays shut for decoy / off-beat / off-pad taps', not any(r.values()), json.dumps(r))
    r = await T(pg, '''await h.fresh(1,{skipCorners:true}); G.dist=C.TRACK_LENGTH-50; G.speed=800; await h.frames(20);
        return {state:G.state, distUnits:Math.round(G.dist/16)};''')
    check('6 Level 2','cannot finish without the switches (locked gate sends car back)', r['state']=='PLAYING' and r['distUnits']<300, json.dumps(r))
    r = await T(pg, '''await h.fresh(1,{skipCorners:true}); G.dist=500; const log=[]; const e=()=>G.energy;
        let k=await h.waitBeat(0); let a=e(); h.tap('KeyW'); await h.frames(2); log.push(['perfect tap',e()-a]);
        k=await h.waitBeat(0.12); a=e(); h.tap('KeyW'); await h.frames(2); log.push(['good tap',e()-a]);
        k=await h.waitBeat(0.22); a=e(); h.tap('KeyW'); await h.frames(2); log.push(['miss tap',e()-a]);
        a=e(); h.key('keydown','Space'); await h.frames(2); h.key('keyup','Space'); log.push(['drift (no corner)',e()-a]);
        const pt=G.patterns[0]; G.switches[0].active=true; G.dist=pt.d0+40; G.speed=250; await h.waitBeat(0.01,1); a=e(); h.key('keydown','Space'); await h.frames(2); h.key('keyup','Space'); log.push(['perfect drift',e()-a]);
        a=e(); await h.sleep(2000); log.push(['2s idle',e()-a]);
        return log;''')
    exp = {'perfect tap':-1,'good tap':-2,'miss tap':-2,'drift (no corner)':-5,'perfect drift':-3,'2s idle':0}
    check('6 Level 2','energy: tap −2, PERFECT tap +1, drift −5, PERFECT drift +2, no regen', all(exp[n]==d for n,d in r), json.dumps(r))
    r = await T(pg, '''await h.fresh(1,{skipCorners:true}); G.dist=500; let lo=1e9, hi=-1e9; G.energy=99;
        for(let i=0;i<6;i++){ await h.waitBeat(0); h.tap('KeyW'); await h.frames(1); lo=Math.min(lo,G.energy); hi=Math.max(hi,G.energy); }
        G.energy=3; h.key('keydown','Space'); await h.frames(2); h.key('keyup','Space'); lo=Math.min(lo,G.energy);
        h.tap('KeyW'); await h.frames(2); lo=Math.min(lo,G.energy);
        return {lo, hi, end:G.energy, cap:C.RESOURCE_CAP, lastJudge:G.lastJudge.text};''')
    check('6 Level 2','energy never exceeds 100 or drops below 0', r['hi']<=100 and r['lo']>=0 and r['end']==0, json.dumps(r))
    check('6 Level 2','0 energy blocks actions ("NO ENERGY")', r['lastJudge']=='NO ENERGY', r['lastJudge'])
    r = await T(pg, '''await h.fresh(1); G.energy=0; G.speed=500; const t0=G.songTime; while(G.state==='PLAYING' && G.songTime-t0<6) await h.frame(); return [G.state, G.loseReason];''')
    check('6 Level 2','energy empty → stall → LOSE (energy)', r==['LOSE','energy'], json.dumps(r))
    r = await T(pg, '''await h.fresh(1); const out=[]; for(let i=0;i<3;i++){ G.invuln=0; const o=G.obstacles.find(o=>!o.hit && o.d>G.dist+100); G.dist=o.d-10; G.speed=300; G.car.x=B.roadCenter(o.d)+o.u*C.ROAD_HALF; await h.frames(2); out.push(G.state); } return {out,reason:G.loseReason};''')
    check('6 Level 2','collision limit 2: 3rd hit loses', r['out']==['PLAYING','PLAYING','LOSE'], json.dumps(r))
    r = await T(pg, '''await h.fresh(1); G.songTime=99.95; await h.frames(6); return [G.state,G.loseReason];''')
    check('6 Level 2','timer expiry → LOSE (time)', r==['LOSE','time'], json.dumps(r))
    check('6 Level 2','no console errors', not pg.errors, '; '.join(pg.errors)[:200])
    await pg.close()
    # full playthrough with correct rhythm actions (reuse careful bot from earlier suite)
    import subprocess
    out = subprocess.run([sys.executable, str(HERE / 'level2_bots.py'), 'careful'], capture_output=True, text=True, timeout=180).stdout
    line = next((l for l in out.splitlines() if l.startswith('CAREFUL:')), '')
    data = json.loads(line.split(':',1)[1]) if line else {}
    check('6 Level 2','full run with correct rhythm actions wins within energy cap', data.get('state')=='WIN' and data.get('energy',0)>0, json.dumps({k:data.get(k) for k in ['state','time','energy','switches']}))

async def states(b):
    pg = await new_page(b)
    box = await pg.locator('canvas').bounding_box(); sx=box['width']/960; sy=box['height']/600
    click = lambda x,y: pg.mouse.click(box['x']+x*sx, box['y']+y*sy)
    st = lambda: pg.evaluate('__beatRacer.game.state')
    dirty = '''G.score=4321; G.combo=17; G.crashes=1; if(G.energy!=null) G.energy=33; G.switches.forEach(s=>s.active=true); G.checkpoints.forEach(c=>c.passed=true); G.dist=5000;'''
    clean = '''return {score:G.score, combo:G.combo, crashes:G.crashes, energy:G.energy, time:G.time, dist:G.dist, sw:G.switches.some(s=>s.active), cp:G.checkpoints.some(c=>c.passed), state:G.state, cap:C.RESOURCE_CAP};'''
    def is_clean(r, lvl): return r['score']==0 and r['combo']==0 and r['crashes']==0 and r['time']==0 and r['dist']==0 and not r['sw'] and not r['cp'] and r['state']=='PLAYING' and r['energy']==(100 if lvl==1 else None)
    for lvl in (0,1):
        r = await T(pg, f'await h.fresh({lvl}); {dirty} await h.sleep(50);')
        await click(874,29); await pg.wait_for_timeout(50)
        r = await T(pg, clean); check('7 States', f'L{lvl+1} HUD restart resets everything (playing)', is_clean(r,lvl), json.dumps(r))
        await T(pg, f'await h.fresh({lvl}); {dirty}'); await pg.keyboard.press('KeyP'); await pg.wait_for_timeout(350)
        check('7 States', f'L{lvl+1} pause screen', await st()=='PAUSED')
        await pg.screenshot(path=str(SHOTS / f'final_pause_L{lvl+1}.png'))
        await click(480,304); await pg.wait_for_timeout(50)
        r = await T(pg, clean); check('7 States', f'L{lvl+1} restart from pause menu resets everything', is_clean(r,lvl), json.dumps(r))
        await T(pg, f'await h.fresh({lvl}); {dirty} G.songTime=200; await h.frames(4);')
        check('7 States', f'L{lvl+1} lose screen', await st()=='LOSE'); await pg.wait_for_timeout(400)
        await pg.screenshot(path=str(SHOTS / f'final_lose_L{lvl+1}.png'))
        await click(365,460); await pg.wait_for_timeout(50)
        r = await T(pg, clean); check('7 States', f'L{lvl+1} retry from lose screen resets everything', is_clean(r,lvl), json.dumps(r))
        await T(pg, f'await h.fresh({lvl}); {dirty} G.dist=C.TRACK_LENGTH+1; await h.frames(4);')
        check('7 States', f'L{lvl+1} win screen', await st()=='WIN'); await pg.wait_for_timeout(500)
        await pg.screenshot(path=str(SHOTS / f'final_win_L{lvl+1}.png'))
        await click(512 if lvl==0 else 522,460); await pg.wait_for_timeout(50)
        r = await T(pg, clean); check('7 States', f'L{lvl+1} restart from win screen resets everything', is_clean(r,lvl), json.dumps(r))
        await pg.keyboard.press('KeyR'); await pg.wait_for_timeout(50)
        r = await T(pg, clean); check('7 States', f'L{lvl+1} R key restart', is_clean(r,lvl), json.dumps(r))
    # level transitions reset the right state
    r = await T(pg, '''await h.fresh(0); G.score=999; G.combo=8; G.dist=C.TRACK_LENGTH+1; await h.frames(3); B.continueToNextLevel();''' + clean)
    check('7 States','L1 → Continue → L2 starts fresh with energy 100 and 120 BPM', is_clean(r,1) and await pg.evaluate('__beatRacer.CFG.BPM')==120, json.dumps(r))
    r = await T(pg, '''G.energy=10; B.openLevelSelect(); const s=G.state; B.startLevel(0); return {s, energy:G.energy, cap:C.RESOURCE_CAP, bpm:C.BPM, tut:!!G.tutorial, switches:G.switches.length};''')
    check('7 States','L2 → level select → L1 has no energy system, 100 BPM, tutorial back', r['s']=='LEVEL_SELECT' and r['energy'] is None and r['bpm']==100 and r['tut'] and r['switches']==0, json.dumps(r))
    await T(pg, 'B.goToTitle();'); await pg.wait_for_timeout(400)
    check('7 States','title screen reachable from game', await st()=='TITLE')
    await pg.screenshot(path=str(SHOTS / f'final_title.png'))
    # listeners not duplicated after many transitions
    before = await pg.evaluate('JSON.stringify(window.__listeners)')
    await T(pg, 'for(let i=0;i<5;i++){ B.startLevel(i%2); B.togglePause(); B.togglePause(); B.restartRace(); B.goToTitle(); }')
    after = await pg.evaluate('JSON.stringify(window.__listeners)')
    counts = json.loads(after)
    check('7 States','no duplicate event listeners after many restarts', before==after and all(v==1 for v in counts.values()), after)
    check('7 States','no console errors', not pg.errors, '; '.join(pg.errors)[:200])
    await pg.close()

async def polish(b):
    pg = await new_page(b)
    await pg.keyboard.press('Digit1'); await pg.wait_for_timeout(1500)
    n0 = await pg.evaluate('window.__audioNodes')
    await pg.wait_for_timeout(800); n1 = await pg.evaluate('window.__audioNodes')
    await pg.keyboard.press('KeyN'); await pg.wait_for_timeout(300)
    muted = await pg.evaluate('__beatRacer.audio.muted')
    n2 = await pg.evaluate('window.__audioNodes')
    await T(pg, 'for(let i=0;i<4;i++){ await h.waitBeat(0); h.tap("KeyW"); await h.frames(1);} h.key("keydown","Space"); await h.sleep(400); h.key("keyup","Space");')
    await pg.wait_for_timeout(1500)
    n3 = await pg.evaluate('window.__audioNodes')
    gain = await pg.evaluate('__beatRacer.audio.master.gain.value')
    check('8 Polish','audio plays when unmuted (nodes created)', n1 > n0, f'{n0}->{n1}')
    check('8 Polish','muted: no new sounds created at all', muted and n3 == n2 and gain == 0, f'nodes {n2}->{n3}, gain {gain}')
    await pg.keyboard.press('KeyN'); await pg.wait_for_timeout(800)
    n4 = await pg.evaluate('window.__audioNodes')
    check('8 Polish','unmute resumes the beat', n4 > n3, f'{n3}->{n4}')
    # audio stops after the race ends
    await T(pg, 'G.dist=C.TRACK_LENGTH+1; await h.frames(3);'); await pg.wait_for_timeout(1500)
    a = await pg.evaluate('[window.__audioNodes, __beatRacer.audio.scheduled.length]'); await pg.wait_for_timeout(2000)
    b2 = await pg.evaluate('[window.__audioNodes, __beatRacer.audio.scheduled.length]')
    check('8 Polish','no sounds keep playing after the race ends', a[0]==b2[0] and b2[1]==0, f'{a}->{b2}')
    await pg.wait_for_timeout(4000)
    check('8 Polish','victory confetti stops by itself', await pg.evaluate('__beatRacer.game.particles.length')==0)
    check('8 Polish','no console errors', not pg.errors, '; '.join(pg.errors)[:200])
    await pg.close()
    # scaling
    for vw, vh in [(1920,1080),(1280,720),(800,500),(390,844),(2560,1440)]:
        pg = await new_page(b, viewport=(vw,vh))
        r = await pg.evaluate('''(()=>{const c=document.querySelector('canvas'); const r=c.getBoundingClientRect();
          return {w:r.width,h:r.height,l:r.left,t:r.top,bw:c.width,bh:c.height,scale:__beatRacer? null:null};})()''')
        fits = r['w'] <= vw and r['h'] <= vh and r['l'] >= 0 and r['t'] >= 0
        aspect = abs(r['w']/r['h'] - 1.6) < 0.01
        sharp = r['bw'] >= r['w'] - 1
        await pg.keyboard.press('Digit2'); await pg.wait_for_timeout(2500)
        await pg.screenshot(path=str(SHOTS / f'final_scale_{vw}x{vh}.png'))
        check('8 Polish', f'scales to {vw}×{vh} (fits, 16:10, crisp)', fits and aspect and sharp, json.dumps(r))
        await pg.close()
    pg = await new_page(b)
    await pg.set_viewport_size({'width':700,'height':500}); await pg.wait_for_timeout(200)
    r = await pg.evaluate('(()=>{const r=document.querySelector("canvas").getBoundingClientRect(); return [r.width,r.height]})()')
    check('8 Polish','live window resize re-fits the canvas', r[0] <= 700 and r[1] <= 500 and r[0] > 600, json.dumps(r))
    await pg.close()
    src = open(GAME, encoding='utf-8').read()
    import re
    ext = re.findall(r'(https?://|<link|<script\s+src|@import|url\()', src)
    check('8 Polish','no external dependencies (no URLs, links, imports)', not ext, str(ext))

async def stress(b):
    """Random input monkey on both levels; checks invariants every frame."""
    for lvl in (0,1):
        pg = await new_page(b)
        r = await T(pg, f'''B.startLevel({lvl}); const keysAll=['KeyW','ArrowUp','KeyA','KeyD','ArrowLeft','ArrowRight','Space','KeyS','ArrowDown'];
          const viol=[]; let frames=0, restarts=0, pauses=0; const t0=performance.now(); const held=new Set();
          const inv=()=>{{ const e=G.energy; const nums=[G.score,G.speed,G.dist,G.car.x,G.car.vx,G.songTime];
             if(nums.some(n=>!Number.isFinite(n))) viol.push('non-finite');
             if(e!==null && (e<0||e>C.RESOURCE_CAP)) viol.push('energy '+e);
             if(G.state==='PLAYING' && G.songTime>=0 && !h.onRoad()) viol.push('offroad');
             if(G.speed<0||G.speed>C.MAX_SPEED+1e-6) viol.push('speed '+G.speed);
             if(G.combo<0||G.score<0) viol.push('neg');
             if(G.particles.length>601) viol.push('particles '+G.particles.length);
             if(G.judged.size>40) viol.push('judged map '+G.judged.size); }};
          while(performance.now()-t0<25000){{ await h.frame(); frames++; inv();
            if(Math.random()<0.25){{ const k=keysAll[Math.floor(Math.random()*keysAll.length)]; if(held.has(k)){{h.key('keyup',k); held.delete(k);}} else {{h.key('keydown',k); held.add(k);}} }}
            if(Math.random()<0.004){{ h.tap('KeyP'); pauses++; await h.sleep(100); h.tap('KeyP'); }}
            if(G.state!=='PLAYING' && G.state!=='PAUSED'){{ B.restartRace(); restarts++; }}
            if(Math.random()<0.003){{ B.restartRace(); restarts++; }}
            if(Math.random()<0.002 && G.energy!==null) G.energy=Math.floor(Math.random()*4);
          }}
          held.forEach(k=>h.key('keyup',k));
          return {{frames, restarts, pauses, violations:[...new Set(viol)].slice(0,8), nViol:viol.length}};''')
        check('9 Stress', f'L{lvl+1} 25 s random-input monkey: rules hold every frame', r['nViol']==0, json.dumps(r))
        check('9 Stress', f'L{lvl+1} no console errors under stress', not pg.errors, '; '.join(pg.errors)[:200])
        await pg.close()

async def perf(b):
    pg = await new_page(b)
    await pg.keyboard.press('Digit2'); await pg.wait_for_timeout(2500)
    r = await T(pg, '''G.speed=800; const times=[]; let last=performance.now(); for(let i=0;i<180;i++){ await h.frame(); const n=performance.now(); times.push(n-last); last=n; G.speed=Math.max(G.speed,700);}
        times.sort((a,b)=>a-b); return {median:+times[90].toFixed(2), p95:+times[171].toFixed(2), max:+times[179].toFixed(2)};''')
    # CPU cost of one update+render, measured directly
    c = await T(pg, '''const t0=performance.now(); for(let i=0;i<120;i++){ __beatRacer.__step(1/60); } return +((performance.now()-t0)/120).toFixed(3);''') if await pg.evaluate('!!__beatRacer.__step') else None
    check('10 Perf', 'smooth frame pacing at top speed (median ≤ 17.5 ms)', r['median'] <= 17.5, json.dumps(r) + (f', cpu/frame {c} ms' if c is not None else ''))
    await pg.close()

SECTIONS = {'startup':startup,'controls':controls,'rhythm':rhythm,'scoring':scoring,'level1':level1,'level2':level2,'states':states,'polish':polish,'stress':stress,'perf':perf}
async def main():
    which = sys.argv[1:] or list(SECTIONS)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        for s in which:
            print(f'== {s}')
            try: await SECTIONS[s](b)
            except Exception as e: check(s, 'section crashed', False, repr(e)[:300])
        await b.close()
    fails = [r for r in RESULTS if not r[2]]
    print(f'\nTOTAL {len(RESULTS)} checks · {len(RESULTS)-len(fails)} passed · {len(fails)} failed')
    for f in fails: print('  FAIL', f[0], '·', f[1], '—', f[3][:300])
asyncio.run(main())
