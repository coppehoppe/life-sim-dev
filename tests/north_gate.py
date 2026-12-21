"""Playwright Chromium test. Optional first argument is a screenshot directory."""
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
    page = browser.new_page(is_mobile=True,has_touch=True)
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror",lambda err:errors.append(str(err)))
    page.route("**/life-v12.html*",lambda route:route.fulfill(content_type="text/html",body=html))
    run, tap = page.evaluate,page.tap
    for w,h,query in [(320,568,""),(320,568,"?art=town"),(390,844,"?art=town")]:
        page.set_viewport_size(dict(width=w,height=h))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("""()=>{
          running=false;
          for(const n of people)if(!n.player)
            Object.assign(n,{inside:true,queued:false,path:[],routeRetry:null,action:'休息',remaining:10000});
          window.north=[];
          for(let z=0;z<MAPS.length;z++)for(const to of links[z]){
            const [x,y]=gatePoint(z,to);
            if(y===20)north.push({z,to,x});
          }
          window.g=north.find(o=>o.z===0)||north[0];
          window.setup=(gate,y)=>{
            visit(gate.z);player.x=gate.x;player.y=y;draw();
          };
          setup(g,20);
        }""")
        if not query:
            assert run("camY===0")
            print("Normal mode PASS")
            continue
        assert run("camY===-64")
        result=run("""()=>{
          const failures=[];
          for(const gate of (innerWidth===320?north:[g])){
            setup(gate,20);
            if(camY!==-64||player.y-camY<sz)failures.push('camera '+gate.z);
            const data=c.getImageData(0,0,cv.width,64).data;
            for(let i=3;i<data.length;i+=4)if(data[i]!==255){
              failures.push('unpainted '+gate.z);break;
            }
          }
          setup(g,20);
          window.guest=people.find(n=>!n.player&&!n.child);
          Object.assign(guest,{zone:g.z,x:g.x+48,y:20,inside:false});
          for(const size of [40,52,68]){
            sz=size;
            const original=sprite;
            let seen=[],alpha;
            sprite=(n,...args)=>{seen.push(n);if(n===guest)alpha=c.globalAlpha;return original(n,...args)};
            draw();
            if(!seen.includes(guest)||!seen.includes(player)||guest.y-camY<size)
              failures.push('missing body '+size);
            player.y=650;draw();
            for(const offset of [4,10,size*.75,size*.875,size+5]){
              guest.y=camY+offset;seen=[];draw();
              if(seen.includes(guest)!==(offset>size*.75))failures.push('edge '+[size,offset]);
              if(offset===size*.875&&Math.abs(alpha-.5)>.001)failures.push("fade "+size);
            }
            sprite=original;
            guest.y=20;setup(g,20);
          }
          sz=52;draw();
          return {gates:north.length,failures};
        }""")
        print(w,result)
        if output:
            page.screenshot(path=output/f"{w}-north.png")
        assert result["gates"] and not result["failures"]
        # The real touch location must map back to the north portal at y=30.
        x,y=run("""()=>{
          guest.inside=true;setup(g,89);
          const r=cv.getBoundingClientRect();
          return [r.left+(g.x-camX)*r.width/cv.width,r.top+(30-camY)*r.height/cv.height]
        }""")
        page.touchscreen.tap(x,y)
        assert run("""()=>{
          running=true;
          for(let i=0;i<120&&area===g.z;i++)advance(.02);
          running=false;draw();return area===g.to&&player.zone===g.to;
        }""")
        for code in ["C0","NWH1","NWR","NWW","F1"]:
            x,y=run("""id=>{
              const z=MAPS.findIndex(m=>m.id===id);
              visit(z);
              const f=roadsideWell(z),[u,v]=f.drink;
              if(!walkable(u,v,z)||wellsFor(z).length!==1||wellsFor(z)[0].join()!==f.drink.join())
                throw Error(id+' drinking point');
              if(u>f.x&&u<f.x+f.w&&v>f.y&&v<f.y+f.h)throw Error('inside basin '+id);
              const start=[[u,v+42],[u-42,v],[u+42,v],[u,v-42]].find(p=>clearSegment(...p,u,v));
              [player.x,player.y]=start;player.stamina=30;draw();
              const r=cv.getBoundingClientRect();
              return [r.left+(f.x+f.w/2-camX)*r.width/cv.width,r.top+(f.y+f.h/2-camY)*r.height/cv.height];
            }""",code)
            if output and w==320:
                page.screenshot(path=output/f"{code}-water.png")
            page.touchscreen.tap(x,y)
            assert run("""()=>{
              const [x,y]=roadsideWell(area).drink;
              if(player.endpoint?.join()!==[x,y].join())return false;
              running=true;
              for(let i=0;i<120;i++)advance(.02);
              running=false;
              return player.action==='飲水'&&player.stamina>=50&&Math.hypot(player.x-x,player.y-y)<=4;
            }"""),code
        print(w,"Five roadside drinking points PASS")
        if w==320:
            routes=run("""()=>{
              let count=0;
              for(const {z,to,x} of north){
                const [a,b]=spawn(z);
                for(const n of people.slice(1,6)){
                  const [gx,gy]=gateLane(z,to,n);
                  for(const entering of [false,true]){
                    Object.assign(n,{zone:z,x:entering?gx:a,y:entering?gy:b,
                      targetZone:entering?z:to,inside:false,queued:false,
                      nextAction:'飲水',waterTarget:[a,b]});
                    route(n,4);
                    if(!n.path.length)throw Error('no route '+[z,to,n.id]);
                    const coords=[[n.x,n.y],...n.path];
                    if(!entering)coords.reverse();
                    const [sx,sy]=coords[0];
                    if(sx!==gx||sy!==20)throw Error('wrong portal '+[z,to,n.id]);
                    for(let i=1;i<coords.length;i++){
                      const [px,py]=coords[i-1],[qx,qy]=coords[i];
                      if(!clearSegment(px,py,qx,qy)||(Math.min(py,qy)<60&&px!==qx))
                        throw Error('crossing '+JSON.stringify([z,to,n.id,coords]));
                    }
                    count++;
                  }
                }
              }
              return count;
            }""")
            assert routes==result["gates"]*10
            print("NPC routes",routes)
    assert not errors,errors
    browser.close()
    print("PASS")
