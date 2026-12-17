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
    for query in ["","?art=town"]:
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        result=run("""()=>{
          running=false;
          const ctx=document.createElement('canvas').getContext('2d');
          const original=tinted;
          let key;
          tinted=(k,n)=>{key=k;return original(k,n)};
          const frame=n=>{
            key=null;sprite(n,ctx);
            return Number(key.match(/(?:f|_)([012])(?:_body|_head)?$/)[1]);
          };
          const npc=people.find(n=>!n.player&&!n.child);
          let checks=0;
          for(const person of [player,npc,people.find(n=>n.child)]){
            for(const dir of ['up','down','right','left']){
              const n={...person,dir,path:[[400,200]],walking:true};
              for(let p=0;p<20;p+=.125){
                n.phase=p;
                if(frame(n)!==[0,1,2,1][Math.floor(p*.8)%4])throw Error('frame '+p);
                checks++;
              }
              n.phase=0;n.walking=false;
              if(frame(n)!==1)throw Error('rest');
              n.walking=true;n.chatMode='stand';n.chatUntil=elapsed+3;
              if(frame(n)!==1)throw Error('chat');
            }
          }
          const results={checks};
          const near=(value,expected)=>{if(Math.abs(value-expected)>.001)throw Error(value+' != '+expected)};
          navZone=area;
          let x=60,y=60;
          while(!clearSegment(x,y,x+300,y)||!walkable(x,y)){
            y+=20;if(y>1200)throw Error('lane');
          }
          for(const sprint of [false,true]){
            Object.assign(player,{x,y,phase:0,stamina:100,walking:false,path:[]});
            joy={dx:sprint?60:30,dy:0,drag:true};
            const frames=[];
            for(let i=0;i<50;i++){
              drivePlayer(.02,[player]);frames.push(frame(player));
              near(player.x-x,(i+1)*.02*136*(sprint?1.8:1));
            }
            joy=null;
            near(player.phase,sprint?20:12.5);
            results[sprint?'run':'walk']=[player.x-x,new Set(frames).size];
            if(new Set(frames).size!==3)throw Error('poses');
          }
          Object.assign(indoorHero,{x:60,y:220,phase:0,goal:{x:320,y:220}});
          for(let i=0;i<50;i++)roomStep(.02);
          near(indoorHero.x-60,136);near(indoorHero.phase,9);
          results.room=indoorHero.x-60;
          // Observe full, unobstructed NPC steps in both movement modes.
          const modes=new Set();
          running=true;
          for(let i=0;i<1000&&modes.size<2;i++){
            const before=people.map(n=>[n.x,n.y,n.zone,n.phase]);
            advance(.02);
            for(const n of people){
              const [left,top,z,phase]=before[n.id];
              if(n.player||n.zone!==z||!n.walking||!n.path.length||n.inside||n.queued)continue;
              const delta=Math.hypot(n.x-left,n.y-top);
              const mode=n.sprinting?'npcRun':'npcWalk',expected=78*(n.sprinting?1.8:1);
              if(Math.abs(delta/.02-expected)>.001)continue;
              near(n.phase-phase,.02/(n.sprinting?.05:.08));
              results[mode]=delta/.02;modes.add(mode);
            }
          }
          running=false;
          if(modes.size!==2)throw Error('missing movement mode '+JSON.stringify(results));
          tinted=original;
          return results;
        }""")
        print(query or "normal",result)
    assert not errors,errors
    browser.close()
    print("PASS")
