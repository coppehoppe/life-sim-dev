"""Run python tests/town.py with Playwright and Chromium. Supply a directory for screenshots."""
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
        assert run("!running && !marketTrial && people.length===240 && homes.length===112")
        assert run("market.fund===10000 && market.prices.join()==='3,3,3,3'")

    # Sample the actual rendered terrain with no UI or moving people in the image.
    def terrain():
        return run("""()=>{
          const prints={};
          cv.width=MW;cv.height=MH;
          for(let i=0;i<MAPS.length;i++){
            navZone=i;
            c.save();drawTerrain(i);c.restore();
            const pixels=new Uint32Array(c.getImageData(0,0,MW,MH).data.buffer);
            let hash=2166136261;
            for(let j=0;j<pixels.length;j+=37)hash=Math.imul(hash^pixels[j],16777619);
            prints[MAPS[i].id]=hash;
          }
          cv.width=400;fitField();navZone=area;draw();
          return prints;
        }""")

    load("")
    original = terrain()
    geometry = run("JSON.stringify(MAPS)")
    load("?art=town")
    assert run("JSON.stringify(MAPS)")==geometry
    candidate = terrain()
    painted = {k for k in original if original[k]!=candidate[k]}
    expected = set(run("""MAPS.filter(m=>['住宅','街道'].includes(m.type)||
                                       ['C0','C1','F1','NWW'].includes(m.id)).map(m=>m.id)"""))
    print("Repainted",len(painted),sorted(painted))
    assert painted==expected and len(painted)==28

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        page.wait_for_function("Math.abs(cv.height-400*cv.clientHeight/cv.clientWidth)<1")
        run("visit(0);draw()")
        assert run("document.body.scrollWidth<=innerWidth && $('place').textContent==='中央広場'")
        if output:
            page.screenshot(path=output/f"{w}-start.png")
        # Travel with NPCs active before isolating the door checks.
        page.tap("[data-view=routes]")
        page.select_option("#travel",str(run("lookup('NWH1')")))
        page.tap("#go")
        path=run("""()=>{
          running=true;
          const visited=new Set([MAPS[area].id]);
          for(let i=0;i<4500;i++){
            advance(.02);
            visited.add(MAPS[area].id);
            if(!walkable(player.x,player.y,area))throw Error('Blocked position '+area);
            if(area===lookup('NWH1')&&!player.path.length)break;
          }
          running=false;draw();return [...visited];
        }""")
        assert path==["C0","NWR","NWH1"],path
        print("Walk",w,path)
        run("""()=>{
          for(const n of people)if(!n.player)
            Object.assign(n,{inside:true,queued:false,path:[],routeRetry:null,remaining:10000,action:'休息'});
        }""")
        doors=run("""()=>{
          let count=0;
          running=true;
          for(const m of MAPS.filter(m=>m.type==='住宅')){
            const z=lookup(m.id);
            for(const f of m.facilities.filter(f=>f.type==='建物')){
              const x=f.x+f.w/2,y=f.y+f.h;
              visit(z);player.x=x;player.y=y+42;draw();
              if($('place').textContent!==m.name)throw Error('Unmarked '+m.id);
              for(const side of [-1,0,1]){
                clearMove();player.x=x;player.y=y+42;
                const r=cv.getBoundingClientRect();
                tapMove({clientX:r.left+(x+side*(doorHalf(f)-2)-camX)*r.width/cv.width,
                         clientY:r.top+(y-20-camY)*r.height/cv.height});
                if(!player.endpoint||player.endpoint[1]!==y+16)throw Error('Target '+f.id);
                for(let i=0;i<75&&player.path.length;i++)advance(.02);
                if(player.zone!==z||Math.abs(player.y-y-16)>4||
                   Math.abs(player.x-x)>doorHalf(f)||!walkable(player.x,player.y,z))
                   throw Error('Door '+f.id);
                const own=z===player.home&&f===m.facilities[homes[player.houseId-1].slot];
                if(!room.open||!player.inside||inOwnHome()!==own||
                   currentHome.zone!==z||homeDoor(currentHome)!==f)throw Error('Entry '+f.id);
                $('roomExit').click();
              }
              count++;
            }
          }
          running=false;return count;
        }""")
        assert doors==112
        print("House frontages",w,doors)
        basins=run("""()=>{
          let count=0;
          running=true;
          for(const m of MAPS.filter(m=>['住宅','街道'].includes(m.type))){
            const f=m.facilities.find(f=>f.name==='水飲み場');
            if(!f)continue;
            const [x,y]=point(f);
            visit(lookup(m.id));player.x=x;player.y=y+42;player.stamina=30;draw();
            const r=cv.getBoundingClientRect();
            tapMove({clientX:r.left+(f.x+f.w/2-camX)*r.width/cv.width,
                     clientY:r.top+(f.y+f.h/2-camY)*r.height/cv.height});
            if(player.endpoint?.join()!==[x,y].join())throw Error('Basin target '+m.id);
            for(let i=0;i<120;i++)advance(.02);
            if(player.action!=='飲水'||Math.hypot(player.x-x,player.y-y)>4||
               player.stamina<50)throw Error('Drink '+m.id+' '+player.action+' '+player.stamina);
            count++;
          }
          running=false;return count;
        }""")
        assert basins==23
        run("running=true;for(let i=0;i<300;i++)advance(.02);running=false;draw()")
        print("Drinking fountains",w,basins)
        # Check a real touchscreen event after mobile coordinate conversion.
        p=run("""()=>{
          visit(lookup('NWH1'));player.x=190;player.y=279;draw();
          const r=cv.getBoundingClientRect();
          return [r.left+(190-camX)*r.width/cv.width,r.top+(215-camY)*r.height/cv.height];
        }""")
        page.touchscreen.tap(*p)
        assert run("player.endpoint && Math.abs(player.endpoint[0]-190)<2 && player.endpoint[1]===251")
        if output:
            for zone,x,y in [("NWH1",190,258),("NEH2",510,258),("SWH3",820,258),
                             ("SEH4",740,1075),("NWR",520,660),("RE",520,660),
                             ("C0",520,660),("C1",800,282),
                             ("F1",300,510),("NWW",745,280)]:
                run("""([id,x,y])=>{
                  visit(lookup(id));player.x=x;player.y=y;player.dir='down';
                  Object.assign(people[66],{zone:area,x:x+62,y,inside:false,dir:'down',walking:false});
                  draw();
                }""",[zone,x,y])
                page.screenshot(path=output/f"{w}-{zone}.png")
        if w==320:
            load("?art=town")
    assert not errors,errors
    browser.close()
    print("PASS")
