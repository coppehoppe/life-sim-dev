"""Run python tests/family_follow.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    def load(query):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("""()=>{
          running=false;
          window.kin=n=>people.filter(o=>o.parentIds.includes(n.id)||
            n.parentIds.includes(o.id)||(n.spouseId===o.id&&o.spouseId===n.id));
          window.lodger=people.find(n=>!n.player&&!kin(n).length&&homes[n.houseId-1].members.length>1);
          window.pupil=people.find(n=>n.child&&n.parentIds.length===2);
          window.guardian=people[pupil.parentIds[0]];
          window.partner=people[guardian.spouseId];
          window.pose=n=>{
            Object.assign(n,{zone:area,inside:false,x:player.x+36,y:player.y,chatCooldown:0});
            player.chatCooldown=0;
            draw();
            return startConversation(n);
          };
        }""")

    def talk(who):
        assert run("pose("+who+")")
        assert page.inner_text("#conversationName")==run(who+".name")

    def layout():
        assert run("""()=>{
          const dlg=$('conversation');
          for(const button of dlg.querySelectorAll('button')){
            if(!button.getClientRects().length)continue;
            const r=button.getBoundingClientRect();
            if(r.top<0||r.left<0||r.right>innerWidth||r.bottom>innerHeight||
               !button.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))
              throw Error('Inaccessible '+button.id);
          }
          return dlg.scrollHeight<=dlg.clientHeight && dlg.scrollWidth<=dlg.clientWidth;
        }""")

    def select(id):
        tap("#"+id)
        assert page.is_disabled("#"+id)
        layout()
        return page.inner_text("#conversationReply")

    def close():
        tap("#conversationClose")
        assert not visible("#conversation")

    load("")
    run("guardian.lastFamilyId=pupil.id")
    talk("guardian")
    assert not visible("#familyFollow") and not visible("#familyTalk")
    close()
    print("Normal mode PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load("?art=town")
        talk("guardian")
        assert visible("#familyTalk") and not visible("#familyFollow")
        close()
        assert run("guardian.lastFamilyId==null && !relation(player,guardian)")

        # Keep the actual family ties and change activities between conversations.
        run("""()=>{
          Object.assign(pupil,{zone:SCHOOL,schoolDay:0,action:'学校'});
          Object.assign(partner,{zone:partner.home,action:'休息'});
        }""")
        talk("guardian")
        first=select("familyTalk")
        assert not visible("#familyFollow")
        close()
        # The first relative in a household may be the spouse or the child.
        if run("guardian.lastFamilyId===partner.id"):
            talk("guardian")
            assert visible("#familyFollow")
            first=select("familyTalk")
            close()
        assert "校舎" in first and run("pupil.name") in first
        assert run("guardian.lastFamilyId===pupil.id")
        talk("partner")
        assert not visible("#familyFollow")
        close()
        talk("guardian")
        assert visible("#familyFollow") and not visible("#recallTalk")
        layout()
        close()
        assert run("guardian.lastFamilyId===pupil.id")
        talk("guardian")
        thanks=select("familyFollow")
        assert "覚えてくれてたんだね" in thanks and "ありがとう！" in thanks and run("pupil.name") in thanks
        assert run("guardian.lastFamilyNews")==first
        assert run("guardian.lastFamilyId===pupil.id && !guardian.lastTalk")
        if output:
            page.screenshot(path=output/f"{w}-unchanged.png")
        close()

        run("""()=>{
          pupil.action='遊び';
          Object.assign(partner,{zone:workZones[partner.job],action:'仕事'});
        }""")
        before=run("[relation(player,guardian).meetings,relation(player,guardian).affinity]")
        frozen=run("[elapsed,partner.action,pupil.action,guardian.money,player.money]")
        talk("guardian")
        # The previous relative is fixed when the conversation opens.
        job=select("familyTalk")
        assert run("partner.name") in job and "仕事" in job
        school=select("familyFollow")
        assert run("pupil.name") in school and "校庭" in school and "校舎" not in school
        assert run("guardian.lastFamilyId===partner.id && !guardian.lastTalk")
        assert run("guardian.lastFamilyNews")==job
        if output:
            page.screenshot(path=output/f"{w}-school.png")
        tap("[data-topic=day]")
        tap("#answerWell")
        close()
        assert run("[elapsed,partner.action,pupil.action,guardian.money,player.money]")==frozen
        assert run("[relation(player,guardian).meetings,relation(player,guardian).affinity]")==[before[0]+1,before[1]+2]
        remembered=run("guardian.lastTalk")
        run("Object.assign(partner,{zone:partner.home,action:'休息'}).id")
        talk("guardian")
        assert visible("#recallTalk") and visible("#answerWell")
        layout()
        if output:
            page.screenshot(path=output/f"{w}-choices.png")
        rest=select("familyFollow")
        assert run("partner.name") in rest and "休" in rest and "仕事中" not in rest
        assert run("guardian.lastTalk")==remembered and run("guardian.lastFamilyId===partner.id")
        assert run("guardian.lastFamilyNews")==job
        select("familyTalk")
        assert run("guardian.lastFamilyId===pupil.id")
        close()
        # A former relation, a housemate, and an invalid id cannot be followed.
        run("pupil.parentIds=pupil.parentIds.filter(id=>id!==guardian.id)")
        talk("guardian")
        assert not visible("#familyFollow") and visible("#familyTalk")
        close()
        run("guardian.lastFamilyId=partner.id;partner.spouseId=null")
        talk("guardian")
        assert not visible("#familyFollow") and not visible("#familyTalk")
        close()
        run("lodger.lastFamilyId=homes[lodger.houseId-1].members.find(id=>id!==lodger.id)")
        talk("lodger")
        assert not visible("#familyFollow")
        close()
        run("pupil.lastFamilyId=9999")
        talk("pupil")
        assert not visible("#familyFollow") and visible("#familyTalk")
        close()
        print(w,h,"Follow-up, order, eligibility and single award PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
