"""Run python tests/farm_slots.py with Playwright and Chromium."""
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1] / "life-v12.html").read_text()
setup = """()=>{
    running=false;
    clearMove();
    // Isolate the local workers and market from unrelated traffic and sales.
    for(const n of people){
        if(n.player)continue;
        Object.assign(n,{inside:true,queued:false,path:[],routeRetry:null,
            remaining:500,action:'休息',nextAction:null,chatUntil:0});
    }
    window.crew=[player,...people.filter(n=>!n.player&&!n.child&&n.job===0).slice(0,8)];
    window.place=(n,[x,y])=>Object.assign(n,{zone:FARM,x,y:y+32,inside:false,stamina:100});
    window.until=(test,seconds)=>{
        running=true;
        for(let i=0;i<seconds*50&&!test();i++)advance(.02);
        running=false;
        draw();
        return test();
    };
    window.work=n=>destination(n,FARM,4,'仕事');
    return [MAPS[FARM].id,MAPS[WORK].id,player.job,crew.length];
}"""

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    for width, height in [(320, 568), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height},
                                is_mobile=True, has_touch=True)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.route("**/life-v12.html*", lambda route: route.fulfill(
            content_type="text/html", body=html))
        run = page.evaluate

        def reset():
            page.goto("http://127.0.0.1/life-v12.html?art=town")
            page.wait_for_function("elapsed>0")
            assert run(setup) == ["F1", "NWW", 0, 9]

        reset()
        assert run("""()=>{
            navZone=FARM;
            const fields=MAPS[FARM].facilities.filter(f=>f.type==='畑');
            return fields.map(f=>farmSlots.filter(([x,y])=>walkable(x,y,FARM)&&
                x>=f.x&&x<=f.x+f.w&&y>=f.y&&y<=f.y+f.h).length);
        }""") == [4, 4]
        run("""farmSlots.forEach((spot,i)=>place(crew[i],spot));
               place(crew[8],[500,600]); draw()""")
        page.tap("#work")
        run("crew.slice(1,8).forEach(work)")
        assert run("""crew.slice(0,8).every((n,i)=>farmReserved(n)&&
                      String(n.farmSpot)===String(farmSlots[i])) &&
                      new Set(crew.slice(0,8).map(n=>String(n.farmSpot))).size===8""")
        run("work(crew[8])")
        assert run("!farmReserved(crew[8]) && crew[8].nextAction!=='仕事'")
        assert run("""until(()=>crew.slice(0,8).every(n=>n.action==='仕事'&&
            farmReserved(n)&&Math.hypot(n.x-n.farmSpot[0],n.y-n.farmSpot[1])<12),6)"""), run(
            "crew.map(n=>[n.id,n.x,n.y,n.action,n.farmSpot])")
        run("clearMove(); work(crew[8])")
        # An unreserved row remains blocked until the person steps away.
        assert run("!farmReserved(player)&&!farmReserved(crew[8])")
        run("place(player,farmSlots[0]); work(crew[8])")
        assert run("""!farmReserved(player)&&farmReserved(crew[8])&&
                     String(crew[8].farmSpot)===String(farmSlots[0])""")
        run("destination(crew[1],WORK,4,'納品'); until(()=>Math.hypot(crew[1].x-farmSlots[1][0],crew[1].y-farmSlots[1][1])>25,2)")
        assert run("!farmReserved(crew[1])")
        page.tap("#work")
        assert run("farmReserved(player)&&String(player.farmSpot)===String(farmSlots[1])")
        page.tap("#deliver")
        assert run("!farmReserved(player)&&player.targetZone===WORK")

        # Keep the request alive while all eight beds are taken.
        reset()
        run("""farmSlots.forEach(([x,y],i)=>Object.assign(crew[i+1],{
          zone:FARM,x,y,inside:false,action:'仕事',remaining:90,farmSpot:farmSlots[i]}));
          place(player,[520,620]);draw()""")
        page.tap('#work')
        assert run("waitingFarm && until(()=>!player.path.length&&!player.nextAction,12)")
        run("crew[1].inside=true;crew[1].action='休息'")
        assert run("until(()=>player.action==='仕事',20)&&!waitingFarm&&farmReserved(player)")
        run("clearMove();crew[1].inside=false;work(player);clearMove();checkFarmQueue()")
        assert run("!waitingFarm&&!player.nextAction&&!player.path.length")

        reset()
        run("place(player,farmSlots.at(-1)); draw()")
        page.tap("#work")
        assert run("until(()=>player.action==='仕事',6)")
        assert run("until(()=>player.action==='自由行動',26)&&!farmReserved(player)")
        qty, money, points, stock, fund = run("""[player.cargo,player.money,player.workPoints,
                                                 market.stock[0],market.fund]""")
        assert qty > 0 and points == 0 and run("market.delivered[0]===0")
        page.tap("#work")
        assert run("farmReserved(player)&&String(player.farmSpot)===String(farmSlots.at(-1))")
        page.tap("#deliver")
        assert run("!farmReserved(player)&&player.targetZone===WORK")
        assert run("until(()=>player.action==='納品',90)"), run(
            "[player.zone,player.x,player.y,player.action,player.path]")
        assert run("""[player.zone,player.cargo,player.money,player.workPoints,market.stock[0],
                       market.fund,market.delivered[0],market.prices[0]]""") == [
            run("WORK"), 0, money+qty*3, points+qty, stock+qty, fund-qty*3, qty, 3]
        assert not errors, errors
        print(f"{width}x{height}: 8 workers, overflow, reuse, F1 → NWW delivery of {qty} OK")
        page.close()
    browser.close()
