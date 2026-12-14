"""Run python tests/afternoon_offer.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    def load():
        page.goto("http://127.0.0.1/life-v12.html?art=town")
        page.wait_for_function("elapsed>0")
        run("""()=>{
          running=false;
          window.guest=nearestResident(people);
          Object.assign(guest,{social:65,hunger:20,fatigue:10,remaining:24});
          window.showOffer=(t,remaining)=>{
            elapsed=sim=t;guest.remaining=remaining;
            running=true;draw();running=false;draw();
          };
        }""")

    load()
    assert run("""()=>{
      for(const day of [0,1,30]){
        for(const [time,bench] of [[299.99,false],[300,true],[449.99,true],[450,false]]){
          elapsed=sim=day*600+time;
          if(afternoonBench(guest)!==bench)throw Error('Boundary '+elapsed);
          if(time>=449.99&&currentOffer(guest)!=='')throw Error('Too late');
        }
      }
      elapsed=sim=300;
      guest.social=64;
      if(currentOffer(guest)!=='噴水')return false;
      guest.social=65;
      if(currentOffer(guest)!=='ベンチ')return false;
      guest.hunger=55;
      if(currentOffer(guest)!=='食堂')return false;
      guest.hunger=20;
      guest.lastOuting={place:'ベンチ'};
      if(currentOffer(guest)!=='噴水')return false;
      guest.lastOuting={place:'噴水'};
      if(currentOffer(guest)!=='ベンチ')return false;
      delete guest.lastOuting;
      const route=pairRoute;
      try{
        pairRoute=(n,f)=>f.name==='ベンチ'?null:route(n,f);
        if(currentOffer(guest)!=='噴水')return false;
        pairRoute=()=>null;
        if(currentOffer(guest)!=='')return false;
      }finally{pairRoute=route}
      guest.lastAnswer={tired:true,meeting:meet(player,guest).meetings};
      return currentOffer(guest)===''&&invitation(guest).includes('休めた');
    }""")
    print("Time, personality, meals, prior outings, unavailable paths and concern PASS")

    for w,h,t,remaining,place in [(320,568,300,24,'ベンチ'),(390,844,442,8,'噴水')]:
        page.set_viewport_size({"width":w,"height":h})
        load()
        run("([t,left])=>showOffer(t,left)",[t,remaining])
        assert run("caller===guest && !relation(player,guest)")
        assert run("offeredPlace")==place
        assert place in page.inner_text("#caller")
        page.tap("#caller")
        assert place in page.inner_text("#conversationReply")
        if output:
            page.screenshot(path=output/f"{w}-accept.png")
        page.tap("#acceptOffer")
        result=run("""()=>{
          if(!outing||outing.n!==guest)throw Error('No outing');
          running=true;
          for(let i=0;i<1000&&outing&&!outing.arrived;i++){
            advance(.02);
            if(![guest,player].every(n=>n.zone===0&&walkable(n.x,n.y,0)))
              throw Error('Invalid path');
          }
          running=false;draw();
          return [outing?.arrived,guest.lastOuting?.place,player.action,guest.action,
             relation(player,guest).meetings,relation(player,guest).affinity];
        }""")
        assert result==[True,place,"交流","交流",1,2],result
        if output:
            page.screenshot(path=output/f"{w}-arrival.png")
        assert run("""()=>{
          running=true;
          for(let i=0;i<220&&outing;i++)advance(.02);
          running=false;
          return !outing&&elapsed<450&&relation(player,guest).meetings===1;
        }""")
        print(w,place,"Arrival PASS")

    load()
    run("showOffer(300,24)")
    page.tap("#caller")
    page.tap("#declineOffer")
    assert run("!conversation.open && !outing && !relation(player,guest) && !guest.lastOuting && guest.remaining===24")
    print("Decline PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load()
        # Keep all offsets clear of the fountain entrance exclusion zone.
        run("guest.y=player.y=735;showOffer(330,24)")
        assert run("caller===guest")
        result=run("""()=>{
          const fill=c.fillText,rect=c.fillRect;
          let recent,labels,count=0;
          c.fillRect=function(x,y,w,h){recent=[x,y,w,h];return rect.apply(this,arguments)};
          c.fillText=function(str){labels.set(str,recent);return fill.apply(this,arguments)};
          try{
            for(const side of [-1,1])for(const dx of [12,18,24,30,36])for(const dy of [-25,-36,-46]){
              guest.x=player.x+side*dx;guest.y=player.y+dy;
              labels=new Map();
              draw();
              if(caller!==guest)throw Error('Invalid call position '+[side,dx,dy]);
              for(const label of [player.name,guest.name,callLine]){
                if(!labels.has(label))throw Error('Missing '+[label,side,dx,dy]);
              }
              const [x,y,width,height]=labels.get(player.name);
              if(x+width>guest.x-15&&x<guest.x+15&&y<guest.y&&y+height>guest.y-sz)
                throw Error('Face overlap '+[side,dx,dy,x,y,width,height]);
              count++;
            }
          }finally{c.fillText=fill;c.fillRect=rect}
          return count;
        }""")
        assert result==30
        if output:
            run("guest.x=player.x+16;guest.y=player.y-36;draw()")
            page.screenshot(path=output/f"{w}-diagonal.png")
        print(w,result,"diagonal positions PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
