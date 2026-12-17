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

    def talk(name):
        assert run("""name=>{
          const n=window[name];
          player.chatCooldown=n.chatCooldown=0;
          Object.assign(n,{inside:false,zone:area,x:player.x+38,y:player.y});
          draw();
          return startConversation(n)
        }""",name)
        assert page.inner_text("#conversationName")==run(name+".name")

    def close():
        tap("#conversationClose")
        assert not visible("#conversation")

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
          window.guardian=people[pupil.parentIds[0]];
          window.partner=people[guardian.spouseId];
        }""")
        talk("pupil")
        assert not visible("#familyHeard")
        if not query:
            assert not visible("#familyTalk")
            close()
            print("Normal mode PASS")
            continue
        close()
        talk("guardian")
        close()
        talk("pupil")
        assert not visible("#familyHeard")
        close()
        # Establish a previous topic and answer for the busiest possible dialog.
        talk("pupil")
        tap("#familyTalk")
        tap("[data-topic=day]")
        tap("#answerWell")
        close()
        run("""()=>{
          Object.assign(pupil,{zone:SCHOOL,action:'遊び',schoolDay:0});
          guardian.lastFamilyId=partner.id;
        }""")
        talk("guardian")
        tap("#familyTalk")
        assert "校庭" in page.inner_text("#conversationReply")
        assert run("guardian.lastFamilyId===pupil.id")
        close()
        talk("partner")
        assert not visible("#familyHeard")
        close()
        # Visit the child through the family panel. Closing without asking keeps the question.
        run("player.chatCooldown=pupil.chatCooldown=0;[pupil.x,pupil.y]=spawn(SCHOOL);draw()")
        page.locator('#familyList button[data-resident="%d"]'%run("pupil.id")).tap()
        tap("#talk")
        assert page.inner_text("#conversationName")==run("pupil.name")
        assert visible("#familyHeard")
        close()
        run("visit(0);pupil.action='休息';draw()")
        talk("pupil")
        for selector in ["#familyTalk","#familyFollow","#familyHeard","#recallTalk","#answerWell","#inviteWalk"]:
            assert visible(selector),selector
        layout()
        if output:
            page.screenshot(path=output/f"{w}-choices.png")
        before=run("[relation(player,pupil).meetings,relation(player,pupil).affinity]")
        memory=run("[pupil.lastTalk,pupil.lastFamilyId,pupil.lastFamilyNews]")
        tap("#familyHeard")
        reply=page.inner_text("#conversationReply")
        assert "校庭" in reply and run("guardian.name") in reply,reply
        assert not visible("#familyHeard")
        layout()
        if output:
            page.screenshot(path=output/f"{w}-reply.png")
        assert run("[pupil.lastTalk,pupil.lastFamilyId,pupil.lastFamilyNews]")==memory
        tap("#familyFollow")
        close()
        assert run("[relation(player,pupil).meetings,relation(player,pupil).affinity]")==[before[0]+1,before[1]+2]
        talk("pupil")
        assert not visible("#familyHeard")
        close()
        place=run("""()=>{
          Object.assign(partner,{action:'仕事',zone:workZones[partner.job]});
          return zones[partner.zone]
        }""")
        talk("guardian")
        tap("#familyTalk")
        assert run("guardian.lastFamilyId===partner.id")
        close()
        run("partner.action='休息'")
        talk("partner")
        tap("#familyHeard")
        reply=page.inner_text("#conversationReply")
        assert run("guardian.name") in reply and place in reply and "仕事" in reply,reply
        close()
        run("elapsed=599.99")
        talk("guardian")
        tap("#familyTalk")
        assert run("guardian.lastFamilyId===pupil.id")
        close()
        talk("pupil")
        assert visible("#familyHeard")
        close()
        run("elapsed=600")
        talk("pupil")
        assert not visible("#familyHeard")
        close()
        print(w,h,"family visit, source, snapshot, one use, one award, midnight PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
