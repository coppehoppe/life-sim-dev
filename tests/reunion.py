"""Run python tests/reunion.py with Playwright and Chromium. Supply a directory for screenshots."""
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
    visible=page.is_visible
    reply=lambda: page.inner_text("#conversationReply")

    def load(query):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        tap("#pause")
        run("""()=>{
          window.guest=nearestResident(people);
          window.other=people.find(n=>n!==guest&&!n.player&&!n.inside&&n.zone===area);
          Object.assign(other,{x:player.x-47,y:player.y});
        }""")

    def layout():
        assert run("""()=>{
          const dlg=$('conversation');
          const buttons=dlg.querySelectorAll('button');
          for(const node of [dlg,...buttons]){
            if(!node.getClientRects().length)continue;
            const r=node.getBoundingClientRect();
            if(r.left<0||r.right>innerWidth||r.top<0||r.bottom>innerHeight||
                !node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))
              throw Error('Overflow '+node.id+': '+JSON.stringify(r));
          }
          return dlg.scrollHeight<=dlg.clientHeight && dlg.scrollWidth<=dlg.clientWidth;
        }""")

    def start(who,when,answer=False):
        assert run("""([name,when])=>{
          const n=window[name];
          elapsed=sim=when;day=1+Math.floor(when/600);
          player.chatCooldown=n.chatCooldown=0;
          return startConversation(n);
        }""",[who,when])
        assert page.inner_text("#conversationName")==run(who+".name")
        assert visible("#answerWell")==answer and visible("#answerTired")==answer
        layout()
        return reply()

    def topic(name):
        tap("#conversationTopics [data-topic="+name+"]")
        layout()
        return reply()

    def state():
        return run("""[elapsed,player.action,player.remaining,player.money,guest.action,
          guest.remaining,other.action,other.remaining,player.chatCooldown||0,guest.chatCooldown||0,
          relation(player,guest),guest.lastTalk,other.lastTalk]""")

    load("")
    start("guest",1)
    topic("day")
    assert not visible("#answerWell") and not visible("#answerTired")
    tap("#conversationClose")
    assert not run("guest.lastTalk")
    start("guest",30)
    assert not visible("#recallTalk")
    print("Standard dialogue PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load("?art=town")
        initial=state()
        morning=start("guest",initial[0])
        assert not visible("#recallTalk")
        page.keyboard.press("Escape")
        page.wait_for_function("!conversation.open")
        assert initial==state()
        noon=start("guest",150)
        tap("#conversationClose")
        night=start("guest",450)
        tap("#conversationClose")
        print(w,"openings",morning,noon,night)
        assert morning.startswith("おはよう") and noon.startswith("こんにちは") and night.startswith("こんばんは")
        assert not run("guest.lastTalk || relation(player,guest)")
        start("guest",10)
        run("guest.hunger=80;running=true")
        before=state()
        assert "おはよう" in topic("greeting")
        assert run("guest.lastTalk.topic==='greeting'")
        topic("work")
        day_reply=topic("day")
        assert visible("#answerWell") and visible("#answerTired")
        if output:
            page.screenshot(path=output/f"{w}-answers.png")
        tap("#answerTired")
        assert reply()!=day_reply
        layout()
        page.wait_for_timeout(180)
        assert state()[:8]==before[:8]
        assert run("running && relation(player,guest).meetings===1 && relation(player,guest).affinity===2")
        first=run("guest.lastTalk")
        tap("#conversationClose")
        page.wait_for_function("elapsed>10")
        tap("#pause")
        tap("#talk")
        assert not visible("#conversation")
        start("other",60)
        assert not visible("#recallTalk")
        topic("day")
        tap("#answerWell")
        tap("#conversationClose")
        assert first==run("guest.lastTalk") and first!=run("other.lastTalk")
        assert run("relation(player,other).meetings===1 && relation(player,other).affinity===2")
        run("guest.hunger=10")
        same_day=start("guest",120,True)
        assert visible("#recallTalk")
        assert "休めた" in same_day
        tap("#conversationClose")
        assert run("guest.lastTalk")==first
        next_day=start("guest",720,True)
        assert visible("#recallTalk") and "昨日" in next_day
        assert page.inner_text("#answerWell")=="もう元気だよ"
        assert page.inner_text("#answerTired")=="まだ疲れてる"
        print(w,"reunion",same_day,next_day)
        if output:
            page.screenshot(path=output/f"{w}-reunion.png")
        tap("#answerWell")
        assert "よかった" in reply()
        assert run("!guest.lastAnswer.tired && guest.lastAnswer.meeting===2")
        tap("#recallTalk")
        layout()
        assert "平気" in reply()
        topic("day")
        assert not visible("#answerTired") and not visible("#answerWell")
        topic("work")
        tap("#conversationClose")
        assert run("relation(player,guest).meetings===2 && relation(player,guest).affinity===4")
        run("guest.workPoints+=3")
        assert "元気" in start("guest",760,True)
        assert "3個" in topic("recall")
        topic("greeting")
        assert run("guest.lastTalk.topic==='work'")
        tap("#conversationClose")
        later=start("guest",800)
        tap("#conversationClose")
        assert "昨日" in start("guest",1200) and "昨日" not in later
        tap("#conversationClose")
        assert "元気" in start("other",1230,True)
        tap("#answerTired")
        tap("#conversationClose")
        assert run("relation(player,other).meetings===2 && relation(player,other).affinity===4")
        print(w,h,"PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
