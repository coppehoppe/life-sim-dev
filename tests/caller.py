"""Run python tests/caller.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    def layout():
        assert run("""()=>{
          for(const id of ['talk','caller','drink','work','pause']){
            const node=$(id),r=node.getBoundingClientRect();
            if(r.left<0||r.right>innerWidth||r.top<0||r.bottom>innerHeight||
              r.width<=0||r.height<=0||!node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))
              throw Error('Layout '+id+' '+JSON.stringify(r));
          }
          return document.body.scrollWidth<=innerWidth;
        }""")

    def wait_for_call():
        page.wait_for_function("caller!==null && !$('caller').hidden")
        assert run("running && caller===guest && !conversation.open && !relation(player,guest)")
        assert run("!guest.lastTalk && !(guest.chatCooldown>elapsed) && !(player.chatCooldown>elapsed)")
        assert run("guest.name") in page.inner_text("#caller")
        t=run("elapsed")
        page.wait_for_function("elapsed>"+str(t+.15))
        assert run("caller===guest && !relation(player,guest) && !conversation.open")
        layout()

    load("")
    run("for(let i=0;i<250;i++)advance(.02);draw()")
    assert not page.is_visible("#caller") and not run("caller || relation(player,guest)")
    print("Standard mode PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load()
        wait_for_call()
        if output:
            page.screenshot(path=output/f"{w}-caller.png")
        # A second resident becomes closer. Replying must still address the caller.
        run("""()=>{
          Object.assign(bystander,{x:player.x-34,y:player.y});
          draw();
        }""")
        assert run("nearestResident(people)===bystander && caller===guest")
        page.tap("#talk" if w==320 else "#caller")
        assert run("conversation.open && conversationState.n===guest && !relation(player,guest)")
        assert page.inner_text("#conversationName")==run("guest.name")
        page.tap("[data-topic=greeting]")
        page.tap("#conversationClose")
        assert run("""!caller && running && !relation(player,bystander) &&
            relation(player,guest).meetings===1 && relation(player,guest).affinity===2""")
        assert not page.is_visible("#caller")
        print(w,h,"Reply PASS")

    load()
    wait_for_call()
    page.tap("#talk")
    page.tap("#conversationClose")
    assert run("running && !caller && !relation(player,guest) && !guest.lastTalk")
    print("Cancel PASS")
    load()
    wait_for_call()
    box=page.locator("#talk").bounding_box()
    page.mouse.move(box["x"]+box["width"]/2,box["y"]+box["height"]/2)
    page.mouse.down()
    run("guest.x=player.x+100;bystander.x=player.x-33;bystander.y=player.y;draw()")
    page.wait_for_function("!caller && $('caller').hidden")
    page.mouse.up()
    assert run("running && !conversation.open && !relation(player,guest) && !guest.lastTalk")
    print("Out of reach PASS")
    load()
    assert run("""()=>{
      rate=8;elapsed=sim=3.1;draw();
      return caller===guest && callEnd-elapsed===24;
    }""")
    page.tap("#call")
    assert run("!caller && !conversation.open && +watch.value===guest.id && !relation(player,guest)")
    print("Fast-forward and manual call PASS")

    load()
    run("""()=>{
      running=false;
      elapsed=sim=2.99;
      for(const n of people)if(n!==player&&n!==guest)Object.assign(n,{inside:true,remaining:1000,queued:false,path:[]});
      draw();
    }""")
    assert not run("caller")
    assert run("""()=>{
      running=true;
      elapsed=sim=3.1;
      const check=label=>{
        if(canCallHero(guest))throw Error('Unexpected eligibility '+label);
        draw();
        if(caller)throw Error('Unexpected call '+label);
      };
      const savedPlayer={...player},savedGuest={...guest};
      for(const actor of [guest,player]){
        actor.inside=true;check('indoors');actor.inside=false;
        actor.walking=true;actor.path=[[actor.x+40,actor.y]];check('walking');
        Object.assign(actor,actor===guest?savedGuest:savedPlayer);
      }
      for(const dx of [23,63]){
        guest.x=player.x+dx;check('range '+dx);
      }
      for(const to of links[area]){
        const [x,y]=gatePoint(area,to);
        Object.assign(player,{x,y});
        Object.assign(guest,{x:x+(x===MW-20?-40:40),y});
        check('gate '+to);
      }
      const plaza=area;
      area=player.home;
      const door=MAPS[area].facilities[0];
      Object.assign(player,{x:door.x+door.w/2,y:door.y+door.h+16,zone:area});
      Object.assign(guest,{x:player.x,y:player.y+47,zone:area});
      check('residential door');
      area=plaza;
      Object.assign(player,savedPlayer);Object.assign(guest,savedGuest);
      for(const dx of [24,62]){
        guest.x=player.x+dx;
        if(!canCallHero(guest))throw Error('Expected eligible '+dx);
      }
      Object.assign(guest,savedGuest);
      elapsed=sim=3.6;
      draw();
      return caller===guest;
    }""")
    print("Eligibility PASS")
    assert run("""()=>{
      for(let i=0;i<420;i++)advance(.02);
      draw();
      if(caller||relation(player,guest)||guest.lastTalk||conversation.open)throw Error("Timeout");
      if(guest.remaining>=24||guest.action!=="交流")throw Error("Schedule "+guest.action);
      const at=t=>{elapsed=sim=t;draw();return caller};
      if(at(47))throw Error("Global cooldown");
      Object.assign(bystander,{x:player.x-36,y:player.y,inside:false,action:'交流',
        remaining:20,social:90,walking:false,path:[],chatCooldown:0});
      if(at(60)!==bystander)throw Error("Bystander "+JSON.stringify(bystander));
      bystander.inside=true;
      if(at(70)||at(160))throw Error("Individual cooldown");
      return at(200)===guest;
    }""")
    print("Timeout and cooldown PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
