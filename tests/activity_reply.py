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
    visible=page.is_visible
    work='[data-topic=work]'
    choices="#activityChoices"

    def start(i=0,action="学校",kind="normal"):
        assert run("""([i,action,kind])=>{
          window.actor=i===0?pupil:people.find(n=>!n.child&&!n.player&&n.job===i-1);
          if(kind==='invite')actor.home=0;
          visit(kind==='away'?0:actor.home);
          Object.assign(actor,{inside:false,queued:kind==='queued',zone:area,x:player.x+38,y:player.y,
            chatCooldown:0,lastActivity:kind==='none'?null:{action,zone:i?workZones[i-1]:SCHOOL,
            day:kind==='expired'?-1:0}});
          player.chatCooldown=0;
          draw();
          return startConversation(actor);
        }""",[i,action,kind])
        assert not visible(choices)

    def close():
        tap("#conversationClose")
        assert not visible("#conversation") and not visible(choices)

    def layout():
        assert run("""()=>{
          const dlg=$('conversation');
          for(const b of dlg.querySelectorAll('button')){
            if(!b.getClientRects().length)continue;
            const r=b.getBoundingClientRect();
            if(r.top<0||r.bottom>innerHeight||r.left<0||r.right>innerWidth||
               !b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))
              throw Error('Inaccessible '+b.id);
          }
          return dlg.scrollHeight<=dlg.clientHeight&&dlg.scrollWidth<=dlg.clientWidth;
        }""")

    for w,h,query in [(320,568,""),(320,568,"?art=town"),(390,844,"?art=town")]:
        page.set_viewport_size(dict(width=w,height=h))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("""()=>{
          running=false;
          window.pupil=people.find(n=>n.parentIds.length===2);
          window.score=()=>[relation(player,actor)?.meetings||0,relation(player,actor)?.affinity||0];
          window.memory=()=>[actor.lastTalk,actor.lastAnswer,actor.lastActivity,actor.money,player.money,elapsed];
        }""")
        if not query:
            start()
            tap(work)
            assert not visible(choices)
            close()
            print("Normal mode PASS")
            continue
        for kind in ("none","expired","queued","away"):
            start(kind=kind)
            tap(work)
            assert not visible(choices),kind
            close()
        # Work topic after a health answer, then switch topics and cancel.
        start()
        tap("[data-topic=day]")
        tap("#answerTired")
        close()
        start()
        assert visible("#answerWell")
        tap(work)
        assert visible(choices) and not visible("#answerWell")
        tap("[data-topic=day]")
        assert not visible(choices) and visible("#answerTired")
        tap("#answerWell")
        close()
        start()
        tap(work)
        assert visible(choices)
        close()
        start()
        assert visible("#recallTalk")
        tap("#recallTalk")
        assert not visible(choices)
        close()
        run("""()=>{
          pupil.lastFamilyId=pupil.parentIds[0];
          pupil.familyHeard={day:0,reply:'学校で遊んだよ。'};
        }""")
        scenes=[(0,a) for a in ["学校","実習","菜園の手入れ","遊び","中庭で交流","ひと休み"]]
        scenes.extend((i,"仕事") for i in range(1,5))
        details=set()
        for i,action in scenes:
            replies=[]
            for button in ["#activityAsk","#activityCare"]:
                start(i,action)
                if not i:
                    assert visible("#familyFollow") and visible("#familyHeard")
                before=run("score()")
                tap(work)
                assert visible(choices)
                layout()
                assert page.inner_text("#activityCare")==("おつかれさま" if i else "ゆっくりできた？" if action=="ひと休み" else "楽しかった？")
                original=page.inner_text("#conversationReply")
                assert original.startswith("今日は"),original
                memory=run("memory()")
                assert memory[0]["topic"]=="work"
                if output and action=="ひと休み" and button=="#activityCare":
                    page.screenshot(path=output/f"{w}-bench-{int(visible(choices))}.png")
                if output and action=="学校" and button=="#activityAsk":
                    page.screenshot(path=output/f"{w}-choices.png")
                tap(button)
                assert not visible(choices) and not visible("#answerChoices")
                layout()
                reply=page.inner_text("#conversationReply")
                assert reply and reply!=original
                replies.append(reply)
                assert run("memory()")==memory
                assert run("score()")==[before[0]+1,before[1]+2]
                if output and action=="ひと休み" and button=="#activityCare":
                    page.screenshot(path=output/f"{w}-bench-{int(visible(choices))}.png")
                if output and action=="学校" and button=="#activityAsk":
                    page.screenshot(path=output/f"{w}-reply.png")
                close()
            print(i,action,replies)
            assert replies[0]!=replies[1]
            if i:
                assert run("zones[actor.lastActivity.zone]") in replies[0]
                assert ["畑","森","工房","釣り糸"][i-1] in replies[0]
                assert "ありがとう" in replies[1]
            else:
                assert {"学校":"授業","実習":"実習棟","菜園の手入れ":"菜園","遊び":"校庭","中庭で交流":"中庭","ひと休み":"ベンチ"}[action] in replies[0]
                assert "うん" in replies[1]
                if action=="ひと休み":
                    assert "風" in replies[1]
            details.add(replies[0])
        assert len(details)==len(scenes)
        for fatigue in (44,45):
            start(1,"仕事")
            run("f=>actor.fatigue=f",fatigue)
            tap(work)
            tap("#activityCare")
            reply=page.inner_text("#conversationReply")
            assert ("休" in reply)==(fatigue>=45),reply
            close()
        # Invitations are available in the plaza only. Mimic that location at home.
        start(kind="invite")
        tap(work)
        assert visible(choices)
        tap("#inviteWalk")
        assert visible("#walkChoices") and not visible(choices)
        close()
        print(w,h,"return, choice, topic switch, score and memory PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
