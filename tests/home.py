"""Run python tests/home.py with Playwright and Chromium. Supply a directory for screenshots."""
from pathlib import Path
from shutil import which
import sys
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1]/"life-v12.html").read_text()
output = Path(sys.argv[1]) if len(sys.argv)>1 else None
if output:
    output.mkdir(parents=True,exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width":320,"height":568},is_mobile=True,has_touch=True)
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror",lambda err:errors.append(str(err)))
    page.route("**/life-v12.html*",lambda route:route.fulfill(content_type="text/html",body=html))
    run = page.evaluate

    def load(query):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        page.tap("#pause")
        assert run("!running && area===0 && !player.inside && !document.querySelector('#homeRoom[open]')")

    def advance(seconds):
        run("""seconds=>{
          running=true;
          for(let i=0;i<seconds*50;i++)advance(.02);
          running=false;draw();
        }""",seconds)

    def pillow():
        # Compare the rendered pillow while asleep and awake, outside the walking area.
        return run("""()=>{
          const c=$('roomCanvas'),ctx=c.getContext('2d');
          return [...new Uint32Array(ctx.getImageData(56,72,112,96).data.buffer)];
        }""")

    def walk_home():
        page.tap("#rest")
        assert run("area===0 && !player.inside && player.path.length>0")
        result=run("""()=>{
          running=true;
          const zones=new Set();
          for(let i=0;i<4500;i++){
            zones.add(MAPS[area].id);
            advance(.02);
            if(player.action==='休息'||player.inside)break;
          }
          running=false;draw();
          return [[...zones],player.zone===player.home,player.action,player.inside];
        }""")
        assert result[:3]==[["C0","NWR","NWH1"],True,"休息"],result
        return result[3]

    load("")
    assert page.inner_text("#rest")=="休息"
    assert not walk_home()
    assert not page.locator("#homeRoom[open]").count()
    print("Normal outdoor rest PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load("?art=town")
        assert walk_home()
        room=page.locator("#homeRoom")
        assert room.is_visible()
        assert run("player.inside && player.remaining>0 && player.path.length===0")
        for sel in ("#roomCanvas","#roomWake","#roomSpeed","#roomTable","#roomExit"):
            b=page.locator(sel).bounding_box()
            assert b and b["width"]>0 and b["height"]>0 and b["x"]>=0 and b["y"]>=0 and b["x"]+b["width"]<=w and b["y"]+b["height"]<=h,(sel,b)
        assert run("""()=>{
          const canvas=$('roomCanvas'),ctx=canvas.getContext('2d');
          return new Set(new Uint32Array(ctx.getImageData(0,0,canvas.width,canvas.height).data.buffer)).size>100;
        }""")
        if output:
            page.screenshot(path=output/f"{w}-room.png")
        asleep=pillow()
        for speed in (2,4,8,1,2):
            page.tap("#roomSpeed")
            assert run("rate")==speed
            page.wait_for_function("['speed','roomSpeed'].every(id=>$(id).textContent.includes('×'+rate))")
        assert run("!running && player.action==='休息'")
        fatigue=run("player.fatigue")
        advance(35)
        assert room.is_visible() and run("player.inside && player.remaining<=0 && player.action!=='休息'")
        awake=pillow()
        assert sum(a!=b for a,b in zip(asleep,awake))>100
        assert page.is_visible("#roomRest")
        assert run("player.fatigue")<fatigue
        page.tap("#roomTable")
        assert run("!running && indoorHero.x===97")
        assert run("indoorHero.goal?.task==='家計'")
        advance(3)
        assert page.is_visible("#roomLedger")
        assert run("""()=>{
          const h=homes[player.houseId-1];
          return h.members.length===1 && $("roomLedger").textContent===
            "所持金 "+player.money+"　世帯収入 "+h.cashIn+"　食費 "+h.cashOut;
        }""")
        if output:
            page.screenshot(path=output/f"{w}-ledger.png")
        run("player.fatigue=50;player.stamina=30")
        page.tap("#roomRest")
        advance(5)
        print(run("[player.inside,player.action,player.fatigue,player.stamina,indoorHero]"))
        assert run("player.inside && player.action==='休息' && player.fatigue<41 && player.stamina>45")
        page.tap("#roomWake")
        advance(.1)
        assert run("player.inside && player.remaining<=0 && player.action==='自宅'")
        assert pillow()==awake
        page.tap("#roomRest")
        advance(1)
        assert run("player.action==='休息' && player.remaining>0")
        page.tap("#roomTable")
        advance(3)
        assert page.is_visible("#roomLedger") and run("player.inside && player.remaining<=0")
        page.tap("#roomRest")
        advance(3)
        assert run("player.action==='休息' && player.remaining>0")
        page.tap("#roomExit")
        assert not room.is_visible()
        assert run("rate===2 && player.action!=='休息' && player.remaining<=0")
        assert run("!player.inside && player.zone===player.home && !player.path.length && walkable(player.x,player.y,player.zone)")
        advance(1)
        assert not room.is_visible()
        pt=run("""()=>{
          const f=MAPS[player.home].facilities[homes[player.houseId-1].slot];
          const b=cv.getBoundingClientRect();
          return [b.left+(f.x+f.w/2-camX)*b.width/cv.width,b.top+(f.y+f.h-22-camY)*b.height/cv.height];
        }""")
        page.touchscreen.tap(*pt)
        advance(2)
        assert room.is_visible() and run("player.inside")
        # Move only the clock to dusk, then use the ordinary simulation for the night.
        base=0 if w==320 else 29*600
        run("base=>{elapsed=sim=base+449.5;draw()}",base)
        assert not page.is_visible("#roomSleep")
        advance(.52)
        assert page.is_visible("#roomSleep")
        if output:
            page.screenshot(path=output/f"{w}-dusk.png")
        page.tap("#roomSleep")
        advance(3)
        assert run("player.action==='休息' && !running && player.inside")
        assert run("sleepUntil")==base+600
        assert page.is_disabled("#roomSpeed")
        if output:
            page.screenshot(path=output/f"{w}-night.png")
        before=run("elapsed")
        page.tap("#roomWake")
        assert run("!sleepUntil && player.inside && player.action==='自宅' && !running && rate===2")
        assert before==run("elapsed")
        page.tap("#roomSleep")
        advance(1)
        page.tap("#roomTable")
        advance(3)
        assert run("!sleepUntil && player.inside && player.action==='自宅'")
        assert page.is_visible("#roomLedger")
        page.tap("#roomSleep")
        advance(3)
        assert run("sleepUntil")==base+600
        page.tap("#roomPause")
        page.wait_for_function("elapsed%600>463 && sleepUntil>0",timeout=30000)
        page.tap("#roomPause")
        assert run("!running && sleepUntil && player.action==='休息'")
        assert run("""async ()=>{
          const frozen=elapsed;
          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
          return elapsed===frozen;
        }""")
        changed=run("""()=>{
          const previous=people.map(n=>[n.zone,n.action,n.x,n.y].join());
          running=true;
          for(let i=0;sleepUntil&&i<7500;i++)advance(Math.min(.02,sleepUntil-elapsed));
          running=false;draw();
          return people.filter((n,i)=>i&&previous[i]!==[n.zone,n.action,n.x,n.y].join()).length;
        }""")
        assert changed>0
        assert run("[elapsed,sim,day,year]")==[base+600,base+600,2 if not base else 1,128 if not base else 129]
        assert run("!sleepUntil && player.inside && player.action==='自宅' && rate===2")
        assert room.is_visible() and not page.is_visible("#roomSleep")
        print(w,"Morning",run("[day,year]"),"NPC changes",changed)
        page.tap("#roomExit")
        page.tap("#work")
        assert run("!player.inside && player.path.length>0 && player.nextAction==='仕事'")
        print(w,h,"Home round trip PASS")
    assert not errors, errors
    browser.close()
    print("PASS")
