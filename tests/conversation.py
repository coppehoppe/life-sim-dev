"""Run with python tests/conversation.py (requires playwright and Chromium)."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1] / "life-v12.html").read_text()
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    errors = []
    for width, height in [(320,568),(390,844),(430,932)]:
        page = browser.new_page(viewport={"width":width,"height":height},
                                is_mobile=True,has_touch=True)
        page.set_default_timeout(4000)
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.set_content(html)
        page.wait_for_function("elapsed>0")
        run = page.evaluate
        tap = page.tap
        run("window.neighbor=nearestResident(people)")

        def layout():
            return run("""()=>{
              const ids=['cv','talk','call','work','deliver','eat','train','rest','drink','speed','pause'];
              return ids.map(id=>{
                const node=$(id),r=node.getBoundingClientRect();
                const top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
                if(r.left<0||r.right>innerWidth||r.top<0||r.bottom>innerHeight||
                   r.width<=0||r.height<=0||!node.contains(top))throw Error(id+' '+JSON.stringify(r));
                return Math.round(r.bottom);
              })
            }""")

        def topic(name):
            tap("#conversationTopics [data-topic="+name+"]")
            selected=page.locator("#conversationTopics .current")
            assert selected.count()==1 and selected.get_attribute("data-topic")==name
            return page.inner_text("#conversationReply")

        def state():
            return run("""[elapsed,rate,player.action,player.path,player.remaining,player.nextAction,
                neighbor.action,neighbor.remaining,neighbor.path,player.money,neighbor.money]""")

        def social():
            return run("""[relation(player,neighbor),player.chatCooldown,neighbor.chatCooldown]""")

        print(width,height,layout())
        assert page.inner_text("header #place")=="中央広場"
        tap("#pause")
        tap("#speed")
        tap("#work")
        assert run("!running && rate===2 && player.nextAction==='仕事'")
        initial, earlier = state(), social()
        # Tap the actual resident sprite, accounting for mobile canvas scaling.
        x,y = run("""()=>{const r=cv.getBoundingClientRect();
           return [r.left+(neighbor.x-camX)*r.width/cv.width,
                   r.top+(neighbor.y-camY-25)*r.height/cv.height]}""")
        page.touchscreen.tap(x,y)
        assert run("$('conversation').open && player.dir==='right' && neighbor.dir==='left'")
        assert run("$('conversationName').textContent.includes(neighbor.name)")
        assert page.locator("#conversationTopics button").count()>=3
        assert run("""()=>{
          const panel=$('portrait');
          const pixels=panel.getContext('2d').getImageData(0,0,panel.width,panel.height).data;
          return panel.clientWidth>0 && new Set(new Uint32Array(pixels.buffer)).size>12;
        }""")
        page.keyboard.press("Escape")
        page.wait_for_function("!$('conversation').open")
        assert state()==initial and social()==earlier and run("!running")
        tap("#talk")
        replies = [topic(t) for t in ("greeting","day","work")]
        assert len(set(replies))==3 and all(replies)
        assert "農耕" in replies[2]
        assert page.locator("#conversationTopics button:disabled").count()==3
        assert run("$('conversation').scrollHeight<=$('conversation').clientHeight")
        tap("#conversationClose")
        assert state()==initial and run("!running")
        assert run("relation(player,neighbor).meetings===1 && relation(player,neighbor).affinity===2")
        tap("#talk")
        assert run("!$('conversation').open && scrollY===0")
        layout()

        # Reopen while running. Restore prior speed, let the clock continue after closing.
        run("""()=>{clearMove();player.chatCooldown=neighbor.chatCooldown=0;
          relation(player,neighbor).affinity=45;neighbor.hunger=90;running=true}""")
        tap("#talk")
        assert run("$('conversation').open")
        frozen = state()
        assert page.locator("#conversationTopics .current").count()==0
        assert topic("greeting")!=replies[0]
        assert "おなか" in topic("day")
        page.wait_for_timeout(150)
        assert state()==frozen
        tap("#conversationClose")
        page.wait_for_function("running && rate===2 && elapsed>"+str(frozen[0]))
        assert run("relation(player,neighbor).meetings===2 && relation(player,neighbor).affinity===47")
        assert run("scrollY===0 && document.body.scrollWidth<=innerWidth")
        for selector in ["#watch","#follow","#guildScores","#gender","#cloth","#hair"]:
            assert page.locator(selector).count()==1
        # A child discusses school instead of an adult profession.
        run("""()=>{
          running=false;
          player.chatCooldown=0;
          window.childGuest=people.find(n=>n.child);
          Object.assign(childGuest,{zone:area,inside:false,x:player.x+38,y:player.y,chatCooldown:0});
        }""")
        tap("#talk")
        assert page.inner_text("[data-topic=work]")=="学校の話"
        assert page.inner_text("#conversationName")==run("childGuest.name")
        assert "ギルド" not in topic("work")
        tap("#conversationClose")
        assert run("relation(player,childGuest).meetings===1")
        for shortcut in ["residents","options","routes","guildScores"]:
            tap("[data-view="+shortcut+"]")
            assert run("scrollY>0")
            tap("[data-view=home]")
            assert run("scrollY===0")
        page.close()
    assert not errors, errors
    browser.close()
    print("PASS")
