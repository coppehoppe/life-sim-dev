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

    def start(person):
        assert run("""name=>{
          window.actor=window[name];
          visit(actor.home);
          Object.assign(actor,{inside:false,queued:false,zone:area,
            x:player.x+38,y:player.y,chatCooldown:0});
          player.chatCooldown=0;
          draw();
          return startConversation(actor)
        }""",person)
        assert page.inner_text("#conversationName")==run("actor.name")

    def close():
        tap("#conversationClose")
        assert not visible("#conversation")

    def answer(person,action,button):
        start(person)
        run("action=>actor.lastActivity={day:0,action,zone:actor.child?SCHOOL:workZones[actor.job]}",action)
        before=run("score()")
        tap(work)
        assert visible(choices)
        tap(button)
        assert run("score()")==[before[0]+1,before[1]+2]
        close()

    def recall(person,place,button,shot=None):
        start(person)
        assert visible("#recallTalk")
        before=run("score()")
        prior=run("actor.lastTalk")
        tap("#recallTalk")
        reply=page.inner_text("#conversationReply")
        assert place in reply and button in reply,reply
        assert not visible(choices) and page.is_disabled("#recallTalk")
        assert run("actor.lastTalk")==prior
        assert run("score()")==[before[0]+1,before[1]+2]
        assert run("""()=>{
          const d=$('conversation');
          return d.scrollHeight<=d.clientHeight&&d.scrollWidth<=d.clientWidth&&
            d.getBoundingClientRect().bottom<=innerHeight&&d.getBoundingClientRect().top>=0;
        }""")
        if output and shot:
            page.screenshot(path=output/f"{w}-{shot}.png")
        close()
        return reply

    for w,h,query in [(320,568,""),(320,568,"?art=town"),(390,844,"?art=town")]:
        page.set_viewport_size(dict(width=w,height=h))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("""()=>{
          running=false;
          window.pupil=people.find(n=>n.child&&n.parentIds.length===2);
          window.adult=people.find(n=>!n.player&&!n.child&&n.job===1);
          window.other=people.find(n=>n!==pupil&&n.child);
          window.score=()=>[relation(player,actor)?.meetings||0,relation(player,actor)?.affinity||0];
        }""")
        if not query:
            start("pupil")
            tap(work)
            assert not visible(choices)
            close()
            start("pupil")
            assert not visible("#recallTalk")
            close()
            print("Normal mode PASS")
            continue
        answer("pupil","ひと休み","#activityCare")
        answer("adult","仕事","#activityAsk")
        start("other")
        assert not visible("#recallTalk")
        close()
        start("pupil")
        close()
        school=recall("pupil","ベンチ","ゆっくりできた","bench")
        place=run("zones[workZones[adult.job]]")
        job=recall("adult",place,"もっと聞かせて","work")
        assert "ベンチ" not in job and place not in school
        # Existing progress must win over the response memory.
        assert run("""()=>{
          const checks=[
            [pupil,{schoolVisits:pupil.lastTalk.schoolVisits+1},'学校で過ごした'],
            [pupil,{targetZone:SCHOOL},'今から行く'],
            [pupil,{zone:SCHOOL,action:'遊び'},'校庭'],
            [adult,{cargo:adult.lastTalk.cargo+2},'増えた'],
            [adult,{workPoints:adult.lastTalk.workPoints+3},'3個納めた'],
            [adult,{job:0},jobs[adult.job]]
          ];
          for(const [n,props,message] of checks){
            const text=recallTalk({...n,...props});
            if(!text.includes(message)||/ゆっくりできた|もっと聞かせて/.test(text))throw Error(text);
          }
          return true;
        }""")
        answer("adult","仕事","#activityCare")
        recall("adult",place,"おつかれさま")
        answer("pupil","遊び","#activityCare")
        recall("pupil","校庭","楽しかった")
        # A greeting preserves the old work topic even after today's activity has changed.
        run("pupil.lastActivity.action='実習'")
        start("pupil")
        tap("[data-topic=greeting]")
        close()
        recall("pupil","校庭","楽しかった")
        # A new work conversation without a response cannot reuse the last answer.
        start("pupil")
        tap(work)
        assert visible(choices)
        close()
        start("pupil")
        tap("#recallTalk")
        assert "楽しかった" not in page.inner_text("#conversationReply")
        close()
        answer("pupil","実習","#activityAsk")
        recall("pupil","実習棟","もっと聞かせて")
        start("pupil")
        tap("[data-topic=day]")
        tap("#answerTired")
        close()
        start("pupil")
        assert visible("#answerWell")
        tap("#recallTalk")
        assert "もっと聞かせて" not in page.inner_text("#conversationReply")
        close()
        print(w,h,"choices, cancellation, progress and isolation PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
