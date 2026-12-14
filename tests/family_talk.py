"""Run python tests/family_talk.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    def reply():
        tap("#familyTalk")
        assert page.is_disabled("#familyTalk")
        assert run("conversationState.n.lastFamilyId===conversationState.family.id")
        assert run("conversation.scrollHeight<=conversation.clientHeight && document.body.scrollWidth<=innerWidth")
        return page.inner_text("#conversationReply")

    load("")
    talk("guardian")
    assert not visible("#familyTalk")
    tap("#conversationClose")
    print("Normal mode PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load("?art=town")
        counts=run("""()=>{
          let eligible=0,alone=0;
          for(const n of people){
            const relatives=kin(n);
            const story=familyStory(n);
            if(!relatives.length){
              if(story!==null)throw Error('False relation '+n.id);
              alone++;
              continue;
            }
            eligible++;
            if(!relatives.some(o=>o.id===story.id&&story.text.includes(o.name)))
              throw Error('Wrong relative '+n.id);
            if(relatives.length>1){
              n.lastFamilyId=story.id;
              if(familyStory(n).id===story.id)throw Error('Repeated relative '+n.id);
              delete n.lastFamilyId;
            }
          }
          const actual=lodger.spouseId;
          lodger.spouseId=guardian.id;
          if(familyStory(lodger)!==null)throw Error('One-sided spouse');
          lodger.spouseId=actual;
          return [eligible,alone];
        }""")
        print(w,"Eligible / no relatives",counts)
        assert counts==[180,60]
        assert run("""()=>{
          const saved={...pupil};
          guardian.lastFamilyId=partner.id;
          try {
            Object.assign(pupil,{schoolDay:0,zone:SCHOOL});
            for(const [action,word] of Object.entries({
                '学校':'校舎','実習':'実習棟','菜園の手入れ':'菜園',
                '遊び':'校庭','中庭で交流':'中庭','ひと休み':'ベンチ'})){
              pupil.action=action;
              const story=familyStory(guardian);
              if(story.id!==pupil.id||!story.text.includes(word))throw Error(action);
            }
            pupil.schoolDay=-1;
            pupil.targetZone=undefined;
            return familyStory(guardian).text.includes(pupil.age+'歳');
          }finally{
            Object.assign(pupil,saved);
            delete guardian.lastFamilyId;
          }
        }""")
        talk("lodger")
        assert not visible("#familyTalk")
        tap("#conversationClose")
        talk("guardian")
        assert visible("#familyTalk")
        tap("#conversationClose")
        assert run("guardian.lastFamilyId==null && !relation(player,guardian)")

        # Observe actual school and work actions before moving the speaker for an interview.
        info=run("""()=>{
          running=true;
          for(let i=0;i<7000;i++){
            advance(.02);
            const child=people.find(n=>n.child&&n.zone===SCHOOL&&schoolActivities[n.action]&&
              n.schoolDay===0&&n.parentIds.some(id=>people[id].action==='仕事'));
            if(!child)continue;
            window.pupil=child;
            window.worker=people[pupil.parentIds.find(id=>people[id].action==='仕事')];
            window.guardian=people[worker.spouseId];
            running=false;
            return [pupil.name,schoolActivities[pupil.action].name,worker.name,zones[worker.zone]];
          }
          throw Error('No simultaneous school and work');
        }""")
        print(w,"Observed",info)
        run("guardian.lastFamilyId=worker.id")
        talk("guardian")
        before=run("[elapsed,guardian.money,player.money,worker.remaining,pupil.remaining]")
        tap("[data-topic=day]")
        last=run("guardian.lastTalk")
        assert visible("#answerTired")
        school=reply()
        assert info[0] in school and info[1] in school,school
        assert not visible("#answerTired") and run("guardian.lastTalk")==last
        assert before==run("[elapsed,guardian.money,player.money,worker.remaining,pupil.remaining]")
        if output:
            page.screenshot(path=output/f"{w}-school.png")
        tap("#conversationClose")
        assert run("relation(player,guardian).meetings===1 && relation(player,guardian).affinity===2")
        talk("guardian")
        assert visible("#recallTalk")
        work=reply()
        assert info[2] in work and info[3] in work and "仕事" in work,work
        assert run("guardian.lastTalk")==last
        if output:
            page.screenshot(path=output/f"{w}-spouse.png")
        tap("[data-topic=work]")
        assert run("guardian.lastTalk.topic==='work'")
        tap("#conversationClose")
        assert run("relation(player,guardian).meetings===2 && relation(player,guardian).affinity===4")
        run("pupil.lastFamilyId=guardian.id")
        talk("pupil")
        parent=reply()
        assert info[2] in parent and info[3] in parent and ("父" in parent or "母" in parent)
        tap("#conversationClose")
        print(w,h,"Family rotation, school, spouse and parent PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
