"""Run python tests/pair_walk.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    tap=page.tap

    def load(query="?art=town"):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        tap("#pause")
        run("window.guest=nearestResident(people)")
        assert run("!running && guest.name.startsWith('リーナ') && !relation(player,guest)")

    def visible(*ids):
        for id in ids:
            assert run("""id=>{
              const node=$(id),r=node.getBoundingClientRect();
              return r.width>0 && r.height>0 && r.left>=0 && r.top>=0 &&
                r.right<=innerWidth && r.bottom<=innerHeight &&
                node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
            }""",id),id

    def offer():
        tap("#talk")
        assert run("conversation.open && conversationState.n===guest")
        visible("inviteWalk","conversationClose")
        tap("#inviteWalk")
        visible("toFountain","toBench","conversationClose")
        assert run("!outing && !relation(player,guest)")

    def accept(place):
        t=run("elapsed")
        offer()
        if output:
            page.screenshot(path=output/f"{w}-invite.png")
        tap("#toFountain" if place=="噴水" else "#toBench")
        assert run("!conversation.open && outing?.n===guest && !running && !caller")
        assert run("outing.f.name")==place
        assert run("elapsed")==t
        assert run("player.action==='同行中' && guest.action==='同行中' && !outing.arrived")
        visible("endWalk","pause","drink")
        assert run("relation(player,guest).meetings===1 && relation(player,guest).affinity===2")

    def advance(seconds):
        run("""s=>{
          running=true;
          for(let i=0;i<s*50;i++)advance(.02);
          running=false;draw();
        }""",seconds)

    load("")
    tap("#talk")
    assert not page.is_visible("#inviteWalk")
    tap("#conversationClose")
    assert run("!outing && !relation(player,guest)")
    print("Normal mode PASS")

    for w,h,place in [(320,568,"噴水"),(390,844,"ベンチ")]:
        page.set_viewport_size({"width":w,"height":h})
        load()
        accept(place)
        result=run("""()=>{
          const start=elapsed,pair=[player,guest],dist=[0,0];
          running=true;
          for(let i=0;i<1000&&outing&&!outing.arrived;i++){
            const prev=pair.map(n=>[n.x,n.y]);
            advance(.02);
            if(distanceToHero(guest)<16||distanceToHero(guest)>75)
              throw Error('Pair separation '+distanceToHero(guest));
            pair.forEach((n,k)=>{
              const d=Math.hypot(n.x-prev[k][0],n.y-prev[k][1]);
              dist[k]+=d;
              if(n.zone!==0||n.inside||!walkable(n.x,n.y,0)||d>10)
                throw Error('Invalid walk '+[n.id,n.x,n.y,d]);
            });
          }
          running=false;draw();
          if(!outing?.arrived)throw Error('No arrival '+[player.action,guest.action]);
          const f=outing.f;
          for(const n of pair){
            const dx=Math.max(f.x-n.x,n.x-f.x-f.w,0),dy=Math.max(f.y-n.y,n.y-f.y-f.h,0);
            if(n.action!=='交流'||Math.hypot(dx,dy)>75)throw Error('Wrong arrival '+n.id);
          }
          return [elapsed-start,...dist,distanceToHero(guest)];
        }""")
        print(w,place,"seconds, distances, spacing",result)
        assert run("guest.lastOuting.place")==place
        assert min(result[1:3])>25 and 15<=result[3]<=62
        if output:
            page.screenshot(path=output/f"{w}-arrived.png")
        advance(3.8)
        assert run("outing?.arrived && !caller")
        advance(.5)
        assert run("""!outing && player.action==='自由行動' && guest.action==='交流' &&
                    !player.path.length && !guest.path.length &&
                    relation(player,guest).meetings===1 && relation(player,guest).affinity===2""")
        assert not page.is_visible("#endWalk")
        advance(7)
        tap("#talk")
        assert page.inner_text("#conversationName")==run("guest.name")
        assert place in page.inner_text("#conversationReply")
        tap("#conversationClose")
        advance(30)
        assert run("guest.action!=='同行中' && (guest.zone!==0 || guest.action!=='交流' || guest.path.length>0)")
        print(w,h,"Arrival and return PASS")

    load()
    accept("ベンチ")
    advance(.4)
    assert run("outing && !outing.arrived")
    tap("#endWalk")
    assert run("!outing && player.action==='自由行動' && guest.action==='交流' && !player.path.length && !guest.path.length")
    assert not run("guest.lastOuting")
    assert run("relation(player,guest).meetings===1 && relation(player,guest).affinity===2")
    tap("#work")
    assert run("player.nextAction==='仕事' && player.path.length>0")
    print("Cancellation PASS")

    load()
    run("destination(guest,workZones[guest.job],4,'仕事')")
    route=run("[guest.path,guest.action,guest.targetZone,guest.nextAction,guest.remaining]")
    offer()
    tap("#toBench")
    assert run("!outing && conversation.open && !relation(player,guest)")
    assert "用事" in page.inner_text("#conversationReply")
    tap("#conversationClose")
    assert route==run("[guest.path,guest.action,guest.targetZone,guest.nextAction,guest.remaining]")
    assert run("!relation(player,guest)")
    print("Refusal PASS")
    load()
    for patch,text in [({"hunger":65},"ご飯"),({"hunger":10,"fatigue":65},"休み"),
                       ({"fatigue":10,"remaining":5},"出かける")]:
        run("patch=>Object.assign(guest,patch).id",patch)
        offer()
        tap("#toBench")
        assert run("conversation.open && !outing && !relation(player,guest)")
        assert text in page.inner_text("#conversationReply")
        tap("#conversationClose")
    print("Needs and schedule PASS")
    run("elapsed=sim=445;guest.remaining=25;draw()")
    offer()
    tap("#toBench")
    assert run("conversation.open && !outing && !relation(player,guest)")
    tap("#conversationClose")
    print("Dusk PASS")

    load()
    advance(3.5)
    # A greeting, then an invitation, must count as just one conversation.
    run("running=true;draw();running=false;draw()")
    assert run("caller===guest")
    tap("#caller")
    tap("#inviteWalk")
    tap("[data-topic=greeting]")
    assert not page.is_visible("#walkChoices") and page.is_visible("#inviteWalk")
    tap("#inviteWalk")
    tap("#toBench")
    assert run("outing?.n===guest && !caller && !conversation.open")
    assert run("relation(player,guest).meetings===1 && relation(player,guest).affinity===2")
    advance(.5)
    tap("#work")
    assert run("!outing && guest.action==='交流' && player.nextAction==='仕事' && player.path.length>0")
    print("Caller, shared conversation and new destination PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
