"""Touch each fingerpost and observe normal travel without a teleport."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

html=(Path(__file__).resolve().parents[1]/'life-v12.html').read_text()
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=which('chromium'))
    p=b.new_page(is_mobile=True,has_touch=True)
    p.route('**/life-v12.html*',lambda r:r.fulfill(content_type='text/html',body=html))
    run=p.evaluate
    for w,h in [(320,568),(390,844)]:
        p.set_viewport_size(dict(width=w,height=h))
        p.goto('http://127.0.0.1/life-v12.html?art=town')
        p.wait_for_function('elapsed>0')
        for dest in ['NWW','C0','NWH1']:
            x,y=run("""id=>{
              running=false;
              visit(lookup('NWR'));player.x=158;player.y=id==='NWH1'?660:1100;draw();
              const s=westSigns.find(o=>o.to===id),r=cv.getBoundingClientRect();
              return [r.left+(s.x+69-camX)*r.width/cv.width,r.top+(s.y+28-camY)*r.height/cv.height];
            }""",dest)
            if dest=='NWW':
                p.screenshot(path=f'/tmp/nwr-{w}.png')
            p.touchscreen.tap(x,y)
            assert run("""id=>{
              if(player.targetZone!==lookup(id)||!player.path.length)return false;
              running=true;
              for(let i=0;i<800&&MAPS[area].id==='NWR';i++)advance(.05);
              running=false;
              return MAPS[area].id===id;
            }""",dest),(w,dest)
        print(w,'three fingerposts PASS')
