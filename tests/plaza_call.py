"""Run python tests/plaza_call.py with Playwright and Chromium. Supply a directory for screenshots."""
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
        run("running=false")
        assert run("area===0 && people.length===240 && nodes[4].join()==='520,660'")

    # Use actual residents: the old placement also depends on their index in people.
    def spots(time=180):
        return run("""time=>{
          elapsed=sim=time;
          const results={};
          for(const n of people.slice(1,5)){
            const old={zone:n.zone,social:n.social};
            for(const z of [0,MARKET,SCHOOL])for(let k=0;k<9;k++)for(const score of [74,75,100]){
              n.zone=navZone=z;n.social=score;
              const p=socialSpot(n,k);
              results[[n.id,z,k,score]]=p;
            }
            Object.assign(n,old);
          }
          navZone=area;
          return results;
        }""",time)

    load("")
    baseline=spots()
    for query in ["?market=trial","?art=market"]:
        load(query)
        assert spots()==baseline
    load("?art=town")
    town=spots()
    changed={k for k in town if town[k]!=baseline[k]}
    assert changed=={f"{i},0,4,{s}" for i in range(1,5) for s in (75,100)},changed
    assert {tuple(town[k]) for k in changed}=={(520+x,660+y) for x in (-48,48) for y in (-30,30)}
    run("player.x=700;player.y=600")
    assert spots()==town
    for d in (0,1,30):
        for t in (0,149.99,150,419.99,420,599.99):
            assert spots(600*d+t)==(town if 150<=t<420 else baseline),(d,t)
    assert run("""()=>{
      elapsed=sim=180;
      for(const n of people.slice(1).filter(p=>p.social>=75)){
        const old=n.zone;n.zone=0;
        const [x,y]=socialSpot(n,4);n.zone=old;
        if(!walkable(x,y,0)||Math.abs(x-520)!==48||Math.abs(y-660)!==30)return false;
      }
      return true;
    }""")
    print("Spot boundaries, four directions and hero independence PASS")

    # Isolate one eligible resident on day two. Exercise the real decision, route,
    # arrival, invitation, and cancellation paths, without changing their social trait.
    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load("?art=town")
        info=run("""()=>{
          elapsed=sim=760;day=2;
          for(const n of people)if(!n.player)
            Object.assign(n,{inside:true,path:[],queued:false,remaining:10000});
          window.guest=people.find(n=>!n.child&&!n.player&&n.id%9===4&&n.social>=75);
          Object.assign(guest,{zone:0,inside:false,hunger:15,fatigue:10,stamina:100,
            remaining:0,nextAction:null,cargo:0,diligence:30,ambition:30});
          const [x,y]=socialSpot(guest,4);
          guest.x=x+(x>520?96:-96);guest.y=y;
          window.target=[x,y];
          choose(guest);
          return [guest.name,guest.social,guest.nextAction,guest.path.at(-1),target];
        }""")
        print(w,info)
        assert info[2]=="交流" and info[3]==info[4]
        assert run("""()=>{
          running=true;
          for(let i=0;i<500&&!caller;i++){
            advance(.02);draw();
            if(guest.path.length&&caller)throw Error('Call during movement');
            if(!walkable(guest.x,guest.y,0))throw Error('Obstacle');
          }
          running=false;draw();
          if(!(caller===guest && guest.action==='交流' && !conversation.open &&
            Math.hypot(guest.x-target[0],guest.y-target[1])<=30 &&
            distanceToHero(guest)>=24 && distanceToHero(guest)<=62 &&
            !relation(player,guest) && offeredPlace))
            throw Error(JSON.stringify([caller?.name,guest.action,guest.remaining,
               guest.x,guest.y,guest.path,guest.queued,guest.chatUntil,
               distanceToHero(guest),offeredPlace,canCallHero(guest)]));
          return true;
        }""")
        assert page.is_visible("#caller") and run("guest.name") in page.inner_text("#caller")
        assert run("guest.dir===(guest.x>player.x?'left':'right')")
        assert run("document.body.scrollWidth<=innerWidth && $('drink').getBoundingClientRect().bottom<=innerHeight")
        if output:
            page.screenshot(path=output/f"{w}-call.png")
        before=run("[guest.x,guest.y,guest.money,player.money]")
        if w==320:
            page.tap("#caller")
            page.tap("#declineOffer")
        else:
            # Walk away through a real touch event. No attraction to the hero.
            tap=run("""()=>{
              const r=cv.getBoundingClientRect(),x=player.x+(guest.x>player.x?-124:124);
              return [r.left+(x-camX)*r.width/cv.width,r.top+(player.y-camY)*r.height/cv.height];
            }""")
            page.touchscreen.tap(*tap)
            assert run("player.path.length>0")
        run("running=true;for(let i=0;i<150;i++){advance(.02);draw()}running=false")
        assert run("!caller && !conversation.open && !outing && !relation(player,guest) && guest.action==='交流'")
        assert run("[guest.x,guest.y,guest.money,player.money]")==before
        if w==390:
            assert run("distanceToHero(guest)>100")
        # A sociable resident may elect to socialize again. Observe their next
        # independent decision rather than assuming a different destination.
        assert run("""()=>{
          const original=choose;let resumed=false;
          choose=n=>{if(n===guest)resumed=true;return original(n)};
          running=true;
          for(let i=0;i<800&&!resumed;i++)advance(.02);
          running=false;choose=original;
          return resumed&&!relation(player,guest)&&!outing;
        }""")
        print(w,h,"Decline or walk away PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
