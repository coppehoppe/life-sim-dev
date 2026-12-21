"""Tap both ends of four northwest links, using the live camera and touch events."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

links = [
    (("NWH1", 1020, 1100), ("NWR", 20, 1100), 80),
    (("NWR", 20, 660), ("NWW", 1020, 660), 80),
    (("NWW", 520, 20), ("F1", 520, 1300), 60),
    (("C0", 160, 20), ("NWR", 880, 1300), 80),
]
html = (Path(__file__).resolve().parents[1] / "life-v12.html").read_text()
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(is_mobile=True, has_touch=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/life-v12.html*", lambda r: r.fulfill(content_type="text/html", body=html))
    run = page.evaluate
    for w, h in [(320, 568), (390, 844)]:
        page.set_viewport_size(dict(width=w, height=h))
        page.goto("http://127.0.0.1/life-v12.html?art=town")
        page.wait_for_function("elapsed>0")
        page.tap("#pause")
        run("""()=>{
          for(const n of people.slice(1))
            Object.assign(n,{inside:true,queued:false,path:[],routeRetry:null,action:'休息',remaining:10000});
          window.startNear=([id,x,y])=>{
            visit(MAPS.findIndex(m=>m.id===id));
            player.x=x===20?100:x===1020?940:x;
            player.y=y===20?100:y===1300?1220:y;
            draw();
          };
        }""")

        def touch(gate, offset):
            name, x, y = gate
            if x in (20, 1020):
                y += offset
            else:
                x += offset
            px, py = run("""([x,y])=>{
              const r=cv.getBoundingClientRect();
              return [r.left+(x-camX)*r.width/cv.width,r.top+(y-camY)*r.height/cv.height];
            }""", [x, y])
            assert 0 <= px < w and 0 <= py < h, (name, x, y, px, py)
            page.touchscreen.tap(px, py)

        for a, b, half in links:
            for offset in (0, 4-half, half-4):
                run("startNear", a)
                for src, dst in [(a, b), (b, a)]:
                    touch(src, offset)
                    state = run("""()=>{
                      const start=area, target=MAPS[player.targetZone]?.id;
                      running=true;
                      for(let i=0;i<180&&area===start;i++)advance(.02);
                      running=false;draw();
                      return [target,MAPS[area].id,MAPS[player.zone].id,player.x,player.y,
                        walkable(player.x,player.y,area)];
                    }""")
                    name, x, y = dst
                    if x in (20, 1020):
                        y += offset
                    else:
                        x += offset
                    assert state[:3] == [name]*3 and state[5], (w, src, dst, offset, state)
                    assert abs(state[3]-x) < 3 and abs(state[4]-y) < 3, (w, src, dst, offset, state)
            for src in (a, b):
                for offset in (-half-5, half+5):
                    run("startNear", src)
                    touch(src, offset)
                    assert run("player.targetZone==null||player.targetZone===area"), (src, offset)
        assert not errors, errors
        print(w, h, "12 round trips and 16 outside taps PASS", flush=True)
    browser.close()
