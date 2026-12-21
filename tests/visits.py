"""Touch every door and walk in and out in town mode. Run with python tests/visits.py."""
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright


html = (Path(__file__).resolve().parents[1] / "life-v12.html").read_text()
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(is_mobile=True, has_touch=True)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.route("**/life-v12.html*", lambda r: r.fulfill(content_type="text/html", body=html))
    run = page.evaluate
    for w, h in [(320, 568), (390, 844)]:
        page.set_viewport_size(dict(width=w, height=h))
        page.goto("http://127.0.0.1/life-v12.html?art=town")
        page.wait_for_function("elapsed>0")
        page.tap("#pause")
        # Keep NPCs stationary. Alternate residents at home and away, including
        # indoor residents elsewhere, to distinguish presence from membership.
        assert run("""()=>{
          for(const n of people.slice(1)){
            const family=homes[n.houseId-1];
            Object.assign(n,{inside:true,entryFrom:null,queued:false,path:[],routeRetry:null,
              action:'休息',remaining:10000,zone:family.members.indexOf(n.id)%2?0:n.home});
          }
          window.npcState=()=>JSON.stringify(people.slice(1).map(n=>[n.zone,n.inside,n.x,n.y]));
          window.initialNPCs=npcState();
          window.tickVisit=()=>{
            running=true;
            for(let i=0;i<120&&!room.open;i++)advance(.02);
            running=false;draw();
          };
          return [homes.length,new Set(homes.map(h=>h.id)).size,
            new Set(homes.map(h=>h.zone)).size,new Set(homes.map(h=>h.zone+'/'+h.slot)).size,
            homes.filter(h=>!h.members.length).length,
            homes.every(h=>h.members.every(id=>people[id].houseId===h.id&&people[id].home===h.zone))];
        }""") == [112, 112, 16, 112, 16, True]
        for i in range(112):
            if i % 28 == 0:
                print(w, h, 'visiting', i+1, flush=True)
            x, y = run("""i=>{
              const h=homes[i],f=MAPS[h.zone].facilities[h.slot];
              visit(h.zone);
              player.x=f.x+f.w/2;player.y=f.y+f.h+44;
              draw();
              const r=cv.getBoundingClientRect();
              return [r.left+(player.x-camX)*r.width/cv.width,
                      r.top+(f.y+f.h-20-camY)*r.height/cv.height];
            }""", i)
            assert 0 <= x < w and 0 <= y < h, (w, i, x, y)
            page.touchscreen.tap(x, y)
            run("tickVisit()")
            assert run("i=>room.open&&player.inside&&currentHome===homes[i]", i), (
                w, i, run("[player.action,player.zone,player.x,player.y]"))
            assert run("""i=>{
              const h=homes[i],roster=$('roomResidents').innerText;
              const surnames=[...new Set(h.members.map(id=>people[id].surname))];
              const label=MAPS[h.zone].facilities[h.slot].name+' '+(surnames.join('・')||'空室');
              if(homeSign(h)!==label||!$('roomTitle').innerText.includes(label))return false;
              if(!h.members.length&&!roster.includes('空室'))return false;
              for(const id of h.members){
                const n=people[id];
                if(!n.player&&$('roomResidents').children[h.members.indexOf(id)].textContent!==
                   (n.zone===n.home?'在宅 ':'外出 ')+n.name)
                  return false;
              }
              for(const id of ['roomTitle','roomCanvas','roomExit','roomResidents']){
                const el=$(id),r=el.getBoundingClientRect();
                if(id==='roomResidents'&&h.id===player.houseId)continue;
                if(!r.width||!r.height||r.left<0||r.top<0||r.right>innerWidth||r.bottom>innerHeight)
                  throw Error('Offscreen '+id+' '+JSON.stringify(r));
              }
              if(h.id===player.houseId)return player.action==='自宅';
              return player.action==='訪問'&&['roomRest','roomTable','roomWake','roomSleep','roomLedger']
                .every(id=>!$(id).getClientRects().length);
            }""", i), (w, i, page.inner_text("#homeRoom"))
            if i == 1:
                assert run("""()=>{
                  const n=people[currentHome.members[0]],row=$('roomResidents').firstElementChild;
                  n.inside=false;drawRoom();
                  if(row.textContent!=='外出 '+n.name)return false;
                  n.inside=true;drawRoom();
                  return row.textContent==='在宅 '+n.name;
                }""")
                canvas = page.locator("#roomCanvas").bounding_box()
                for frac in (.2, .8):
                    page.touchscreen.tap(canvas["x"] + canvas["width"] * frac,
                                         canvas["y"] + canvas["height"] * .3)
                    assert run("!indoorHero.goal&&!sleepUntil&&$('roomLedger').hidden&&player.action==='訪問'")
            exit_box = page.locator("#roomExit").bounding_box()
            page.touchscreen.tap(exit_box["x"] + exit_box["width"] / 2,
                                 exit_box["y"] + exit_box["height"] / 2)
            assert run("""i=>{
              const h=homes[i],[x,y]=point(MAPS[h.zone].facilities[h.slot]);
              return !room.open&&!player.inside&&area===h.zone&&player.zone===area&&
                player.x===x&&player.y===y&&walkable(x,y,area)&&npcState()===initialNPCs;
            }""", i), (w, i, run("[player.x,player.y,player.zone,player.action]"))
        assert not errors, errors
        print(w, h, "112 round trips including 16 vacant homes PASS", flush=True)
    browser.close()
