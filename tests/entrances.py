"""Run with python tests/entrances.py. Check all directed exits and all building doors."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width":320,"height":568},is_mobile=True,has_touch=True)
    errors = []
    page.on("pageerror",lambda err:errors.append(str(err)))
    page.set_content((Path(__file__).resolve().parents[1]/"life-v12.html").read_text())
    page.wait_for_function("elapsed>0")
    run = page.evaluate
    page.tap("#pause")
    # Park other people indoors for isolated input tests. Test the normal update loop.
    run("""()=>{
      for(const n of people)if(!n.player)
        Object.assign(n,{inside:true,queued:false,path:[],routeRetry:null,action:'休息',remaining:10000});
      window.placeHero=(z,x,y)=>{
        joy=null;visit(z);player.x=x;player.y=y;
        if(!walkable(x,y,z))throw Error('Unwalkable setup '+[z,x,y]);
        camX=clamp(x-200,0,MW-400);camY=clamp(y-cv.height/2,0,MH-cv.height);
      };
      window.onScreen=(x,y)=>{
        const r=cv.getBoundingClientRect();
        return {clientX:r.left+(x-camX)*r.width/cv.width,clientY:r.top+(y-camY)*r.height/cv.height};
      };
    }""")
    results = run("""()=>{
      const failures=[];
      let gates=0,doors=0;
      running=true;
      for(let z=0;z<MAPS.length;z++){
        for(const to of links[z]){
          const tag=MAPS[z].id+'→'+MAPS[to].id;
          const half=[z,to].some(i=>MAPS[i].type==='街道')?80:60;
          if(gateHalf(z,to)!==half)failures.push('width '+tag);
          const edge=(a,b)=>{
            const [x,y]=gatePoint(a,b);
            return {x,y,dx:x===20?-1:x===MW-20?1:0,dy:y===20?-1:y===MH-20?1:0};
          };
          const {x,y,dx,dy}=edge(z,to);
          for(const lateral of [0,half-1,1-half,half+1,-half-1]){
            for(const depth of [1,59,61]){
              const tx=x+dy*lateral+dx*(20-depth), ty=y+dx*lateral+dy*(20-depth);
              const hit=gateAt(z,tx,ty);
              if(hit!==(Math.abs(lateral)<half&&depth<60?to:undefined))
                failures.push('hit '+[tag,lateral,depth,hit]);
            }
          }
          for(const side of [0,half-2,2-half]){
            placeHero(z,x-50*dx,y-50*dy);
            tapMove(onScreen(x+dy*side,y+dx*side));
            for(let k=0;k<120&&player.zone===z;k++)advance(.02);
            if(player.zone!==to||area!==to||!walkable(player.x,player.y,to))
              failures.push('tap '+tag);

            placeHero(z,x-50*dx+dy*side,y-50*dy+dx*side);
            const length=side>0?56:25;
            player.stamina=100;player.exhausted=false;
            joy={dx:dx*length,dy:dy*length,drag:true};
            for(let k=0;k<40&&player.zone===z;k++)advance(.02);
            if(player.zone!==to||area!==to||!walkable(player.x,player.y,to))
              failures.push('drag '+tag);
            const back=edge(to,z);
            if(joy){
              joy.dx=back.dx*56; joy.dy=back.dy*56;
              for(let k=0;k<30;k++)advance(.02);
              if(player.zone!==to)failures.push('crossed twice '+tag);
            }
          }
          gates++;
        }
        for(const f of MAPS[z].facilities.filter(f=>f.type==='建物')){
          const half=f.w>=220?32:24, x=f.x+f.w/2, y=f.y+f.h;
          if(doorHalf(f)!==half)failures.push('door width '+f.id);
          for(const side of [-1,0,1]){
            placeHero(z,x,y+44);
            tapMove(onScreen(x+side*(half-1),y-50));
            for(let k=0;k<75&&player.path.length;k++)advance(.02);
            if(player.zone!==z||player.inside||Math.abs(player.y-y-16)>4||
               Math.abs(player.x-x)>half+1||!walkable(player.x,player.y,z))
              failures.push('door '+[f.id,player.x,player.y,x,y]);
          }
          doors++;
        }
      }
      running=false;joy=null;
      return {gates,doors,failures:failures.slice(0,20),failed:failures.length};
    }""")
    print(results)
    assert results["failed"]==0 and results["doors"]==165 and results["gates"]==166
    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        page.wait_for_function("Math.abs(cv.height-400*cv.clientHeight/cv.clientWidth)<1")
        run("placeHero(0,160,120);draw()")
        destination = run("links[0][0]")
        box=page.locator("#cv").bounding_box()
        x,y=box["x"]+box["width"]*.5,box["y"]+box["height"]*.5
        # Real pointer hold across the zone boundary.
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x,y-65)
        run("running=true")
        page.wait_for_function("area===links[0][0]",timeout=3000)
        page.wait_for_timeout(300)
        assert run("area")==destination
        page.mouse.up()
        run("running=false")
        # The opposite gate may face another direction. Tap it to return.
        def touch(world):
            point=run("onScreen(...("+world+"))")
            page.touchscreen.tap(point["clientX"],point["clientY"])
        touch("gatePoint(area,0)")
        assert run("player.targetZone===0")
        run("running=true")
        page.wait_for_function("area===0",timeout=3000)
        run("running=false;placeHero(SCHOOL,520,384);draw()")
        touch("[491,266]")
        assert run("player.endpoint && player.endpoint[1]===316")
        run("running=true")
        page.wait_for_function("!player.path.length",timeout=3000)
        assert run("player.zone===SCHOOL && Math.abs(player.y-316)<=4")
        run("running=false")
        print("Tap and hold",w,h)
    # A resident obstructs the exact center of the north gate. The player must
    # use a free lane in that same gate and never walk through that resident.
    assert run("""()=>{
      placeHero(0,160,120);
      const other=people[1];
      Object.assign(other,{zone:0,inside:false,x:160,y:20,remaining:10000,action:'交流'});
      tapMove(onScreen(160,20));
      running=true;
      for(let k=0;k<300&&area===0;k++){
        advance(.02);
        if(area===0&&Math.hypot(player.x-other.x,player.y-other.y)<11.99)return false;
      }
      running=false;
      return area===links[0][0] && player.zone===area && other.zone===0 &&
             other.x===160 && other.y===20;
    }""")
    assert not errors, errors
    browser.close()
    print("PASS")
