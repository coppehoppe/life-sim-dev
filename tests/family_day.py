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
    for query in ["","?art=town"]:
        page.set_viewport_size(dict(width=320,height=568))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("""()=>{
          running=false;
          window.seenActivities=new Map();
          window.facilityNames={'学校':'校舎','実習':'実習棟','菜園の手入れ':'菜園',
            'ひと休み':'ベンチ','遊び':'校庭','中庭で交流':'中庭'};
          window.observeDay=seconds=>{
            running=true;
            for(let i=0;i<50*seconds;i++){
              advance(.02);
              if(i%10)continue;
              for(const n of people){
                if(n.player||n.queued)continue;
                if((n.child&&n.zone===SCHOOL&&facilityNames[n.action])||
                   (!n.child&&n.action==='仕事'&&n.zone===workZones[n.job])){
                  seenActivities.set(n.id,[n.action,n.zone]);
                  if(townArt){
                    const s=n.lastActivity;
                    if(!s||s.action!==n.action||s.zone!==n.zone||s.day!==0)
                      throw Error('Missing activity '+n.name+' '+n.action);
                  }else if(n.lastActivity)throw Error('Normal mode changed');
                }
              }
            }
            running=false;draw();
            return [elapsed,seenActivities.size];
          };
        }""")
        assert run("people.every(n=>!n.lastActivity)")
        print(query or "normal",run("observeDay(60)"))
        assert run("seenActivities.size>20")
        if not query:
            assert run("people.every(n=>!n.lastActivity)")
            continue
        assert run("""()=>{
          const n=people.find(o=>o.child);
          const probe={...n,zone:n.home,queued:false,lastActivity:{day:0,action:'菜園の手入れ',zone:SCHOOL}};
          return conversationReply(probe,'work').includes('実習菜園を手入れした');
        }""")
        print("End of day",run("observeDay(460)"))
        totals=run("""()=>{
          window.returned=[];
          const counts=[0,0];
          for(const n of people){
            const activity=seenActivities.get(n.id);
            if(!activity||n.zone!==n.home||n.queued){
              if(homeActivity(n))throw Error('unexpected story '+n.name);
              continue;
            }
            const [action,z]=activity,place=n.child?facilityNames[action]:zones[z];
            const source=people.find(o=>n.child?n.parentIds.includes(o.id):o.parentIds.includes(n.id));
            if(!source)continue;
            const lines=[familyStory(source,n.id).text,heardReply(source,n),conversationReply(n,'work')];
            if(lines.some(t=>!t.includes('今日')||!t.includes(place)||t.includes('家に帰')))
              throw Error(n.name+' '+place+' '+JSON.stringify(lines));
            if(!lines[0].includes(n.name)||!lines[1].includes(source.name))throw Error('identity');
            counts[Number(n.child)]++;
            returned.push({n,source,place});
          }
          return counts
        }""")
        print("Parents and children at home",totals)
        assert min(totals)>0
        # Isolate the return conditions using the residents' own observed data.
        for child in [True,False]:
            place=run("""child=>{
              const {n,source,place}=returned.find(r=>r.n.child===child);
              window.actor=n; window.speaker=source;
              const {zone,lastActivity}=n;
              for(const state of [{queued:true},{zone:0},{lastActivity:null}]){
                Object.assign(n,state);
                if(homeActivity(n))throw Error('unexpected return '+JSON.stringify(state));
                Object.assign(n,{queued:false,zone,lastActivity});
              }
              return place;
            }""",child)
            # For UI interactions, place both people outside without changing the area of the return.
            assert run("""()=>{
              visit(actor.home);
              Object.assign(actor,{inside:false,x:player.x+38,y:player.y,chatCooldown:0});
              Object.assign(speaker,{inside:false,zone:area,x:player.x-38,y:player.y,chatCooldown:0});
              speaker.lastFamilyId=familyMembers(speaker).find(o=>o!==actor)?.id;
              player.chatCooldown=0;
              draw();
              return startConversation(speaker);
            }""")
            tap("#familyTalk")
            reported=page.inner_text("#conversationReply")
            assert place in reported and run("actor.name") in reported,reported
            tap("#conversationClose")
            assert run("player.chatCooldown=0;startConversation(actor)")
            tap("#familyHeard")
            heard=page.inner_text("#conversationReply")
            assert place in heard and run("speaker.name") in heard,heard
            tap("[data-topic=work]")
            direct=page.inner_text("#conversationReply")
            assert place in direct,direct
            print(reported,heard,direct)
            if output:
                page.screenshot(path=output/("child.png" if child else "parent.png"))
            tap("#conversationClose")
        assert run("""()=>{
          elapsed=600;
          return returned.every(({n,source})=>!homeActivity(n)&&
            !conversationReply(n,'work').startsWith('今日は')&&
            !familyStory(source,n.id).text.includes('今日は')&&
            !heardReply(source,n).includes('今日は'));
        }""")
    assert not errors,errors
    browser.close()
    print("PASS")
