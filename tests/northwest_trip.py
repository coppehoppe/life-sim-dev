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
        page.goto('http://127.0.0.1/life-v12.html?art=town')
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
            assert xy[2],xy
            page.touchscreen.tap(*xy[:2])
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
            tap_map(x,y)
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
