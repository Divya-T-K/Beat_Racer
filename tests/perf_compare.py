"""Compare main-thread cost per frame of the Phase 5 build vs the final build."""
import asyncio, pathlib
from playwright.async_api import async_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
async def measure(b, path):
    pg = await b.new_page(viewport={'width':1600,'height':1000})
    cdp = await pg.context.new_cdp_session(pg); await cdp.send('Performance.enable')
    await pg.goto(pathlib.Path(path).as_uri()); await pg.wait_for_timeout(300)
    await pg.keyboard.press('Digit2'); await pg.wait_for_timeout(2200)
    # keep the car at speed through the course for a fair comparison
    await pg.evaluate('setInterval(()=>{const G=__beatRacer.game; G.speed=700; G.switches.forEach(s=>s.active=true); G.energy=100;},100)')
    m0 = {m['name']:m['value'] for m in (await cdp.send('Performance.getMetrics'))['metrics']}
    frames0 = await pg.evaluate('new Promise(r=>{let n=0;const t=performance.now();const f=()=>{n++; if(performance.now()-t<6000) requestAnimationFrame(f); else r(n)};requestAnimationFrame(f)})')
    m1 = {m['name']:m['value'] for m in (await cdp.send('Performance.getMetrics'))['metrics']}
    await pg.close()
    return frames0/6, (m1['ScriptDuration']-m0['ScriptDuration'])/frames0*1000, (m1['TaskDuration']-m0['TaskDuration'])/frames0*1000
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        for name, path in [('Phase 5 build', ROOT / 'phases' / 'phase5-polish.html'), ('Final build', ROOT / 'index.html')]:
            res = [await measure(b, path) for _ in range(2)]
            fps = sum(r[0] for r in res)/2; script = sum(r[1] for r in res)/2; task = sum(r[2] for r in res)/2
            print(f'{name:16s}  fps {fps:5.1f}   script {script:5.2f} ms/frame   total main-thread {task:5.2f} ms/frame')
        await b.close()
asyncio.run(main())
