"""Run python tests/resident_offer.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    def load(query="?art=town"):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("""()=>{
          window.guest=nearestResident(people);
          window.bystander=people.find(n=>n!==guest&&!n.player&&!n.inside&&n.zone===area);
        }""")

    tap=page.tap
    visible=page.is_visible

    def layout():
        assert run("""()=>{
          for(const id of ['acceptOffer','declineOffer','inviteWalk','conversationClose','conversationTopics']){
            if(id==='inviteWalk'&&area===MARKET)continue;
            const node=$(id),r=node.getBoundingClientRect();
            if(r.top<0||r.bottom>innerHeight||r.left<0||r.right>innerWidth||
               r.width<=0||r.height<=0||!node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))
               throw Error(id+' '+JSON.stringify(r));
          }
          return conversation.scrollHeight<=conversation.clientHeight && document.body.scrollWidth<=innerWidth;
        }""")

    def event(hunger):
        # Reach the first opportunity to call with an exact hunger value.
        run("""h=>{
          while(elapsed<3)advance(.02);
          guest.hunger=h;
          draw();
          running=false;
        }""",hunger)
        assert run("caller===guest && !outing && !conversation.open")

    def open_offer(place):
        tap("#caller")
        assert run("conversation.open && conversationState.n===guest && !relation(player,guest)")
        layout()
        if run("area===MARKET"):
            assert not visible("#inviteWalk")
        else:
            assert page.inner_text("#inviteWalk")=="別の提案"
        assert place in page.inner_text("#conversation"),page.inner_text("#conversation")
        before=run("[elapsed,guest.remaining,guest.hunger,player.money,guest.money]")
        run("advance(.02)")
        assert run("[elapsed,guest.remaining,guest.hunger,player.money,guest.money]")==before

    def arrive(place):
        tap("#acceptOffer")
        result=run("""()=>{
          if(conversation.open||caller||outing?.n!==guest)throw Error('Offer not accepted');
          const f=outing.f.name;
          running=true;
          for(let i=0;i<2500&&outing&&!outing.arrived;i++)advance(.02);
          running=false;draw();
          return [f,!!outing?.arrived,guest.lastOuting?.place,
            relation(player,guest).meetings,relation(player,guest).affinity];
        }""")
        assert result==[place,True,place,1,2],result

    load("")
    run("for(let i=0;i<180;i++)advance(.02);draw()")
    assert not visible("#caller")
    tap("#talk")
    assert not visible("#acceptOffer") and not visible("#declineOffer")
    tap("#conversationClose")
    print("Standard mode PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load()
        page.wait_for_function("caller===guest && !$('caller').hidden")
        assert run("running && elapsed>=3 && !relation(player,guest)")
        if output:
            page.screenshot(path=output/f"{w}-caller.png")
        open_offer("噴水")
        if output:
            page.screenshot(path=output/f"{w}-offer.png")
        arrive("噴水")
        assert run("player.action==='交流' && guest.action==='交流' && area===0")
        print(w,h,"Fountain PASS")

        load()
        event(55)
        open_offer("食堂")
        if output:
            page.screenshot(path=output/f"{w}-meal-offer.png")
        arrive("食堂")
        assert run("""area===MARKET && $('mealRoom').open && guest.money===97 &&
                    player.money===97 && guest.action==='食事' && player.action==='食事'""")
        tap("#leaveMeal")
        assert run("!outing && !guest.inside && !player.inside")
        print(w,h,"Meal PASS")

    load()
    event(54.99)
    run("running=true;for(let i=0;i<10;i++)advance(.02);draw();running=false")
    assert run("guest.hunger>55")
    open_offer("噴水")
    before=run("[guest.action,guest.remaining,guest.path,player.money,guest.money]")
    tap("#declineOffer")
    assert run("!conversation.open && !caller && !outing && !relation(player,guest) && !guest.lastTalk")
    assert run("[guest.action,guest.remaining,guest.path,player.money,guest.money]")==before
    print("Decline PASS")
    load()
    event(55)
    run("running=true;for(let i=0;i<450;i++)advance(.02);draw();running=false")
    assert run("""!conversation.open && !caller && !outing && !relation(player,guest) &&
                !guest.lastTalk && !guest.lastOuting && guest.money===100 && player.money===100""")
    print("Ignore PASS")

    load()
    event(20)
    open_offer("噴水")
    tap("[data-topic=greeting]")
    assert run("conversation.open && guest.lastTalk.topic==='greeting' && !outing")
    tap("#inviteWalk")
    tap("#toBench")
    assert run("""outing?.f.name==='ベンチ' && relation(player,guest).affinity===2 &&
                relation(player,guest).meetings===1""")
    tap("#endWalk")
    print("Normal topic and counter-invitation PASS")

    load()
    run("guest.remaining=9-elapsed")
    event(20)
    assert run("offeredPlace==='噴水'")
    run("running=true;for(let i=0;i<60;i++)advance(.02);draw();running=false")
    assert not run("caller || outing || relation(player,guest)")
    print("Withdraw when schedule changes PASS")

    load()
    run("""()=>{
      const bond=meet(player,guest,2);
      guest.lastAnswer={tired:true,meeting:bond.meetings};
      guest.lastVisit=elapsed;
    }""")
    event(70)
    assert "休めた" in page.inner_text("#caller")
    tap("#caller")
    assert visible("#answerWell") and not visible("#acceptOffer")
    tap("#conversationClose")
    print("Concern takes priority PASS")

    load()
    run("""()=>{
      visit(MARKET);
      Object.assign(player,{x:747,y:1120});
      Object.assign(guest,{zone:MARKET,x:803,y:1120});
    }""")
    event(55)
    open_offer("食堂")
    arrive("食堂")
    tap("#leaveMeal")
    print("Market invitation PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
