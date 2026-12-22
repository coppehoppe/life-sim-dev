"""Exercise mobile actions with normal traffic, without repositioning any person."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1]/'life-v12.html').read_text()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=which('chromium'))
    page=browser.new_page(is_mobile=True,has_touch=True)
    page.route('**/life-v12.html*',lambda r:r.fulfill(content_type='text/html',body=html))
    page.set_default_timeout(10000)
    run=page.evaluate
    for width,height in [(320,568),(390,844)]:
        page.set_viewport_size(dict(width=width,height=height))
        page.goto('http://127.0.0.1/life-v12.html?art=town',timeout=30000)
        page.wait_for_function('elapsed>0')
        run("""()=>{
          running=false;
          window.stepTrip=(goal,limit=2000)=>{
            const route=[MAPS[area].id];
            running=true;
            for(let i=0;i<limit&&!goal();i++){
              advance(.05);
              if(route.at(-1)!==MAPS[area].id)route.push(MAPS[area].id);
            }
            running=false;draw();
            if(!goal())throw Error(JSON.stringify([route,player.action,player.x,player.y,player.endpoint]));
            return route.join('/');
          };
        }""")
        def tap_map(x,y):
            xy=run("""([x,y])=>{
              const r=cv.getBoundingClientRect();
              return [r.left+(x-camX)*r.width/cv.width,r.top+(y-camY)*r.height/cv.height,
                      x>=camX&&x<camX+cv.width&&y>=camY&&y<camY+cv.height];
            }""",[x,y])
            assert xy[2],(x,y,xy,run('[player.x,player.y,camX,camY,cv.height]'))
            page.touchscreen.tap(*xy[:2])
        def tap_lane(x,y):
            # A nearby villager takes priority over a ground tap. Choose a
            # visible gap on this lane, keeping all residents in motion.
            target=run("""([x,y])=>{
              const neighbours=people.filter(n=>!n.player&&!n.inside&&n.zone===area&&
                topVisibility(n)>0&&distanceToHero(n)<=62);
              for(const dy of [0,-12,12,-24,24])for(const dx of [0,16,-16,32,-32]){
                const a=x+dx,b=y+dy;
                if(a<camX+3||a>=camX+cv.width-3||b<camY+3||b>=camY+cv.height-3||
                   !walkable(a,b,area)||gateAt(area,a,b)!==undefined)continue;
                if(neighbours.every(n=>Math.abs(n.x-a)>Math.max(22,sz*.4)+3||
                   b<n.y-sz-15||b>n.y+9))return [a,b];
              }
            }""",[x,y])
            assert target,(x,y,run('[player.x,player.y,camX,camY]'))
            tap_map(*target)
            assert run("!document.querySelector('dialog[open]')"),target
        page.tap('#rest')
        assert run('stepTrip(()=>room.open&&inOwnHome())')=='C0/NWR/NWH1'
        page.tap('#roomExit')
        page.tap('#work')
        outbound=run('stepTrip(()=>player.action==="仕事"&&farmReserved(player))')
        assert outbound=='NWH1/NWR/NWW/F1', (width,outbound)
        print(width,outbound,flush=True)
        run('stepTrip(()=>player.work>=2)')
        page.tap('#drink')
        assert run('stepTrip(()=>player.action==="飲水")')=='F1'
        run('stepTrip(()=>player.stamina>=90)')
        page.tap('#rest')
        assert run('stepTrip(()=>room.open&&inOwnHome())')=='F1/NWW/NWR/NWH1'
        page.tap('#roomExit')
        tap_map(355,268)
        run('stepTrip(()=>!player.path.length)')
        tap_map(510,215)
        run('stepTrip(()=>room.open&&currentHome.id===2)')
        page.tap('#roomExit')
        assert run('!room.open&&!player.inside&&player.zone===player.home')
        print(width,'return and visit PASS',flush=True)

        # Walk from the neighbour's house to the actual north gate.
        for x,y in [(660,295),(660,130),(660,70),(815,70)]:
            tap_lane(x,y)
            run('stepTrip(()=>!player.path.length)')
        tap_map(880,30)
        assert run("stepTrip(()=>area===lookup('NWH2')&&!player.walking)")=='NWH1/NWH2'
        tap_map(680,770)
        assert run('stepTrip(()=>player.action==="飲水")')=='NWH2'
        assert run('Math.abs(player.x-680)<36&&Math.abs(player.y-820)<8')
        page.tap('#work')
        assert run('stepTrip(()=>player.action==="仕事"&&farmReserved(player))')=='NWH2/NWR/NWW/F1'
        run('stepTrip(()=>player.work>=3)')
        # No shortcut button to another household's district. Request its
        # normal gate route and let the simulation walk back without warping.
        assert run("""()=>{
          clearMove();
          destination(player,lookup('NWH2'),4,'移動');
          return stepTrip(()=>area===lookup('NWH2')&&!player.walking);
        }""")=='F1/NWW/NWR/NWH2'
        tap_map(380,671)
        run('stepTrip(()=>!player.path.length)')
        tap_map(230,605)
        run('stepTrip(()=>room.open&&currentHome.id===11)')
        page.tap('#roomExit')
        assert run("""()=>{
          const [x,y]=point(MAPS[area].facilities[3]);
          return !room.open&&!player.inside&&player.zone===lookup('NWH2')&&Math.hypot(player.x-x,player.y-y)<8;
        }""")
        print(width,'NWH2 farm round trip and visit PASS',flush=True)

        # From house 11 follow the lower lane to the westernmost south gate.
        for x,y in [(375,671),(520,671),(520,780),(520,890),(520,1000),(520,1100),(355,1100),(195,1100),(160,1210)]:
            tap_lane(x,y)
            run('stepTrip(()=>!player.path.length)')
        tap_map(160,1290)
        assert run("stepTrip(()=>area===lookup('NWH3')&&!player.walking)")=='NWH2/NWH3'
        tap_map(345,770)
        assert run('stepTrip(()=>player.action==="飲水")')=='NWH3'
        assert run('Math.abs(player.x-345)<36&&Math.abs(player.y-820)<8')
        page.tap('#work')
        assert run('stepTrip(()=>player.action==="仕事"&&farmReserved(player))')=='NWH3/NWR/NWW/F1'
        run('stepTrip(()=>player.work>=4)')
        # Turn off the homeward route at the junction using only map taps.
        page.tap('#rest')
        assert run("stepTrip(()=>area===lookup('NWR'))")=='F1/NWW/NWR'
        for x,y in [(160,660),(160,770),(160,880),(160,990),(160,1100),(160,1210)]:
            tap_lane(x,y)
            run('stepTrip(()=>!player.path.length)')
        tap_map(160,1290)
        assert run("stepTrip(()=>area===lookup('NWH3')&&!player.walking)")=='NWR/NWH3'
        tap_map(660,671)
        run('stepTrip(()=>!player.path.length)')
        tap_map(800,605)
        run('stepTrip(()=>room.open&&currentHome.id===19)')
        page.tap('#roomExit')
        assert run("""()=>{
          const [x,y]=point(MAPS[area].facilities[4]);
          return !room.open&&!player.inside&&player.zone===lookup('NWH3')&&Math.hypot(player.x-x,player.y-y)<8;
        }""")
        print(width,'NWH3 farm round trip and visit PASS',flush=True)

        # Continue south from house 19, then take the lane east to the well.
        for x,y in [(660,671),(520,671),(520,780),(520,890),(520,1000),(520,1100),(670,1100),(820,1100),(880,1210)]:
            tap_lane(x,y)
            run('stepTrip(()=>!player.path.length)')
        tap_map(880,1290)
        assert run("stepTrip(()=>area===lookup('NWH4')&&!player.walking)")=='NWH3/NWH4'
        # A single approach brings the basin into view. Tapping the lane
        # beside the drinking spot can itself start a drink or a conversation.
        tap_lane(520,525)
        run('stepTrip(()=>!player.path.length)')
        tap_map(655,380)
        assert run('stepTrip(()=>player.action==="飲水")')=='NWH4'
        assert run('Math.abs(player.x-655)<36&&Math.abs(player.y-430)<8')
        page.tap('#work')
        assert run('stepTrip(()=>player.action==="仕事"&&farmReserved(player))')=='NWH4/NWR/NWW/F1'
        run('stepTrip(()=>player.work>=5)')
        page.tap('#rest')
        assert run("stepTrip(()=>area===lookup('NWR'))")=='F1/NWW/NWR'
        for x,y in [(160,660),(310,660),(460,660),(520,550),(520,440),(520,330),(520,220),(520,110)]:
            tap_lane(x,y)
            run('stepTrip(()=>!player.path.length)')
        tap_map(520,30)
        assert run("stepTrip(()=>area===lookup('NWH4')&&!player.walking)")=='NWR/NWH4'
        for x,y in [(520,780),(520,890),(520,1000),(520,1100),(670,1100)]:
            tap_lane(x,y)
            run("stepTrip(()=>!player.path.length)")
        tap_map(740,1040)
        run('stepTrip(()=>room.open&&currentHome.id===28)')
        page.tap('#roomExit')
        assert run("""()=>{
          const [x,y]=point(MAPS[area].facilities[6]);
          return !room.open&&!player.inside&&player.zone===lookup('NWH4')&&Math.hypot(player.x-x,player.y-y)<8;
        }""")
        print(width,'NWH4 farm round trip and visit PASS',flush=True)
