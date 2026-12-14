"""Run python tests/meeting_memory.py with Playwright and Chromium. Supply a directory for screenshots."""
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
          running=false;
          window.opening=people.filter(n=>!n.player&&n.zone===0&&!n.inside);
          window.lina=nearestResident(people);
          window.social=(a,b)=>{
            const r=relation(a,b);
            return [r?.meetings||0,r?.affinity||0];
          };
          window.tickUntil=(condition,seconds)=>{
            running=true;
            for(let i=0;i<seconds*50&&!condition();i++)advance(.02);
            draw();
            running=false;
            return !!condition();
          };
        }""")
        assert run("opening.length===4 && lina.name.startsWith('リーナ')")


    def memory():
        return run("relation(a,b)?.lastMeeting||null")

    def profile(place):
        page.tap("[data-view=residents]")
        for who,other in [("a","b"),("b","a"),("lina",None)]:
            page.select_option("#watch",str(run(who+".id")))
            run("draw()")
            if not other:
                assert not page.is_visible("#meetingMemory")
                continue
            assert page.is_visible("#meetingMemory")
            page.locator("#meetingMemory").scroll_into_view_if_needed()
            text=page.inner_text("#memoryText")
            print(w,who,text)
            assert place in text and run(other+".name") in text
            assert page.inner_text("#memoryDate")==f"128年 {memory()['day']+1}日"
            assert run("document.body.scrollWidth<=innerWidth && $('memoryText').scrollWidth<=$('memoryText').clientWidth")
            if output and who=="a":
                page.screenshot(path=output/f"{w}-{place}-memory.png")
        page.tap("[data-view=home]")

    def chat(place):
        # Choose walking-free ground, so the actual standing-chat guards still apply.
        result=run("""()=>{
          const stand=(one,two)=>{
            for(let x=260;x<=760;x+=20)for(let y=240;y<=900;y+=20){
              if([x,x+44].some(u=>road(u,y)||!walkable(u,y,0)||nearEntrance({zone:0,x:u,y})))continue;
              Object.assign(one,{zone:0,x,y,inside:false,path:[]});
              Object.assign(two,{zone:0,x:x+44,y,inside:false,path:[]});
              return;
            }
            throw Error('No standing place');
          };
          const speak=(one,two)=>{
            elapsed=sim=elapsed+20;
            stand(one,two);
            if(!chatPair(one,two))throw Error('Chat not accepted');
            return [one.bubble,two.bubble];
          };
          const other=speak(a,lina),recall=speak(b,a),normal=speak(a,b);
          return [other,recall,normal];
        }""")
        print(w,"Standing chat",result)
        assert result[1]==["また"+place+"へ？","うん！"]
        assert result[0]==result[2]==["こんにちは！","♪"]
        assert not run("relation(a,lina)?.lastMeeting")
        assert memory()["place"]==place

    def arrange(when,site):
        # Put the same pair back in their free time after cooldown, preserving relationships.
        run("""([time,site])=>{
          elapsed=sim=time;nextMeeting=time;
          const poses=site==='噴水'?[[387,559],[639,516]]:[[700,463],[879,537]];
          for(const n of people){
            if(n===player)continue;
            Object.assign(n,{inside:true,path:[],remaining:10000,queued:false,nextAction:null,routeRetry:null});
          }
          [a,b].forEach((n,i)=>Object.assign(n,{zone:0,inside:false,action:'交流',
            remaining:20,hunger:10,fatigue:10,stamina:100,x:poses[i][0],y:poses[i][1]}));
        }""",[when,site])
        assert run("tickUntil(()=>meeting?.phase==='invite',2)")
        assert run("meeting.pair.includes(a) && meeting.pair.includes(b)")
        assert run("meeting.f.name")==site

    load("")
    run("tickUntil(()=>false,8)")
    assert not page.is_visible("#meetingMemory") and not run("[...relations.values()].some(r=>r.lastMeeting)")
    print("Normal mode PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load()
        assert run("tickUntil(()=>meeting?.phase==='invite',2)")
        run("window.a=meeting.a;window.b=meeting.b;watch.value=a.id;draw()")
        assert not memory() and not page.is_visible("#meetingMemory")
        before=run("social(a,b)")
        assert run("tickUntil(()=>meeting?.phase==='talk',8)")
        assert run("social(a,b)")==[before[0]+1,before[1]+2]
        assert memory()["place"]=="噴水" and memory()["day"]==0
        assert run("relation(a,b)===relation(b,a)")
        assert run("tickUntil(()=>!meeting,4)")
        profile("噴水")
        chat("噴水")
        old,stats=memory(),run("social(a,b)")
        arrange(230,"ベンチ")
        assert run("tickUntil(()=>meeting?.phase==='walk',2)")
        run("meeting.deadline=elapsed+.01")
        assert run("tickUntil(()=>!meeting,.5)")
        assert memory()==old and run("social(a,b)")==stats
        profile("噴水")

        for when,site in [(610,"ベンチ"),(1220,"噴水")]:
            old,stats=memory(),run("social(a,b)")
            arrange(when,site)
            assert memory()==old
            assert run("tickUntil(()=>meeting?.phase==='talk',9)")
            lines=run("meeting.pair.map(n=>n.bubble)")
            assert run("!conversationReply(a,'day').includes(b.name)")
            print(w,"Reunion",lines)
            assert old["place"] in lines[0]
            assert memory()["place"]==site and memory()["day"]==when//600
            assert run("social(a,b)")==[stats[0]+1,stats[1]+2]
            if output:
                if site=="ベンチ":
                    run("Object.assign(player,{x:825,y:520});draw()")
                page.screenshot(path=output/f"{w}-{site}-reunion.png")
                run("Object.assign(player,{x:520,y:660});draw()")
            profile(site)
            assert run("tickUntil(()=>!meeting,4)")
            chat(site)
        # Ask the same resident about today through the actual conversation dialog.
        run("""()=>{
          Object.assign(a,{x:player.x+42,y:player.y,hunger:15,fatigue:15,chatCooldown:0,chatUntil:0});
          draw();
        }""")
        for offset,prefix in [(0,"今日は"),(1,"昨日は"),(2,None)]:
            run("offset=>{elapsed=sim=1300+offset*600;day=3+offset;draw()}",offset)
            page.tap("#talk")
            assert run("conversationState.n===a")
            page.tap("[data-topic=day]")
            reply=page.inner_text("#conversationReply")
            print(w,offset,reply)
            if prefix:
                assert reply.startswith(prefix+run("b.name")+"と噴水")
                if output:
                    page.screenshot(path=output/f"{w}-day{offset}.png")
            else:
                assert run("b.name") not in reply and "噴水" not in reply
            page.tap("#conversationClose")
            if not offset:
                assert run("""()=>{
                  const reply=patch=>conversationReply({...a,...patch},'day');
                  return reply({hunger:65}).includes('おなか') &&
                    reply({fatigue:65}).includes('疲れ') &&
                    reply({targetZone:MARKET}).includes(zones[MARKET]) &&
                    !conversationReply(lina,'day').includes(a.name);
                }""")
        assert memory()["day"]==2
        # A newer low-affinity encounter must take precedence over the older, stronger bond.
        run("""()=>{
          const recent=meet(a,lina,2);
          recent.lastMeeting={place:'ベンチ',day:4,at:elapsed};
          watch.value=a.id;draw();
        }""")
        assert run("relation(a,lina).affinity<relation(a,b).affinity")
        assert run("$('memoryText').textContent.includes(lina.name+'とベンチ')")
        assert run("conversationReply(a,'day').includes(lina.name+'とベンチ')")
        assert memory()["place"]=="噴水"
        print(w,h,"PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
