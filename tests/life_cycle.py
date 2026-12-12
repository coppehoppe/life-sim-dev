"""Run with python tests/life_cycle.py (requires playwright and Chromium)."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width": 390, "height": 844},
                            is_mobile=True, has_touch=True)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_content((Path(__file__).resolve().parents[1] / "life-v12.html").read_text())
    page.wait_for_function("elapsed > 0 && document.querySelector('#heroAction').textContent")
    page.locator("#pause").tap()
    check = page.evaluate
    assert check("[people.length, homes.length, homes.filter(h=>!h.members.length).length,zones.length]") == [240,112,16,60]
    assert check("()=>{let before=elapsed; advance(.02); return !running && elapsed===before}")
    for speed in [2,4,8,1]:
        page.locator("#speed").tap()
        assert check("rate") == speed
    for width in [320,390,430]:
        page.set_viewport_size({"width":width,"height":844})
        assert check("""()=>{
          const buttons = [...document.querySelectorAll('#actions button')];
          const rects = buttons.map(b=>b.getBoundingClientRect());
          return document.body.scrollWidth<=innerWidth && buttons.length===6 &&
            rects.every(r=>r.height>=44 && r.right<=innerWidth) &&
            new Set(rects.map(r=>r.x)).size===3 && new Set(rects.map(r=>r.y)).size===2;
        }"""), width

    # Isolate the player's transactions and routes from NPC congestion and spending.
    check("""()=>{
      for(const n of people) if(!n.player) {
        n.inside=true; n.queued=false; n.path=[]; n.remaining=10000;
        n.action='休息'; n.routeRetry=null;
      }
      watch.value='1';
    }""")
    for action in ["work","deliver","eat","train","rest","drink"]:
        page.locator("#"+action).tap()
        state = check("""()=>{
          running=true;
          for(let i=0;i<8000 && player.action!=='自由行動';i++) advance(.02);
          running=false;
          draw();
          let h=homes[player.houseId-1];
          return [player.action,player.cargo,player.money,player.workPoints,
                  market.stock[0],market.fund,h.cashIn,h.cashOut,h.meals,player.skill];
        }""")
        print(action,state)
        assert state[0]=="自由行動"
        assert check("""$('heroBudget').textContent ===
          '生産物 '+player.cargo+'個　所持金 '+player.money+'　仕事点 '+player.workPoints &&
          $('heroAction').textContent==='主人公　'+player.action""")
        if action=="work":
            q=state[1]
            assert q>0 and state[2:9]==[100,0,160,10000,0,0,0]
        elif action=="deliver":
            assert state[1:9]==[0,100+3*q,q,160+q,10000-3*q,3*q,0,0]
        elif action=="eat":
            assert state[1:9]==[0,97+3*q,q,159+q,10003-3*q,3*q,3,1]
        elif action=="train":
            assert state[9]>0
    assert check("""()=>{
      let h=homes[player.houseId-1];
      let ledger=()=>JSON.stringify([people.map(n=>n.money),market.fund,market.stock,market.sold,h.cashOut]);
      market.stock[0]=market.stock[3]=0;
      let before=ledger(), aid=market.aid;
      buyMeal(player);
      return h.meals===2 && market.aid===aid+1 && ledger()===before;
    }""")
    assert not errors, errors
    # Another resident is working at the exact target, 14 px away.
    assert check("""()=>{
      const n=player, npc=people.find(o=>!o.player);
      n.zone=area=navZone=workZones[n.job];
      n.x=266;n.y=280;
      $('work').click();
      const [x,y]=n.endpoint;
      if(x!==280 || y!==280 || blockedAtFacility(n,[],14))return false;
      Object.assign(npc,{zone:n.zone,x,y,inside:false,action:'仕事'});
      n.x=x-17;
      if(blockedAtFacility(n,[npc],17))return false;
      n.x=x-14;
      n.targetZone=0;
      if(blockedAtFacility(n,[npc],14))return false;
      n.targetZone=n.zone;
      running=true;advance(.02);running=false;
      return n.action==='仕事' && n.x===266 && n.y===280;
    }""")
    # Cross the corner of a building with both points on walkable ground.
    assert check("""()=>{
      navZone=0;
      for(const f of obstacles(navZone)){
        const x=f.x-9, y=f.y-12;
        const n={player:true,x:x-2,y:y+8,zone:0,targetZone:0,endpoint:[x+8,y-2]};
        const npc={x:x+8,y:y-2};
        if(walkable(n.x,n.y)&&walkable(...n.endpoint)&&!clearSegment(n.x,n.y,...n.endpoint))
          return !blockedAtFacility(n,[npc],Math.sqrt(200));
      }
      return false;
    }""")
    browser.close()
    print("PASS")
