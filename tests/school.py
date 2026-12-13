"""Run python tests/school.py with Playwright and Chromium. Follow one normal school day."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1] / "life-v12.html").read_text()
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width":320, "height":568},is_mobile=True,has_touch=True)
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror",lambda err:errors.append(str(err)))
    page.set_content(html)
    page.wait_for_function("elapsed>0")
    run = page.evaluate
    page.tap("#pause")
    # An intermediate waypoint on this route previously rounded below y=20.
    assert run("""()=>{
      navZone=8;
      const clear=clearSegment(84,244.11549948890251,84,20);
      navZone=area;return clear;
    }""")
    # Use normal physics and autonomous decisions; no assignments to residents or clocks.
    run("""()=>{
      const activities = {'学校':'校舎','遊び':'校庭','中庭で交流':'中庭','実習':'実習棟',
                          '菜園の手入れ':'実習菜園','ひと休み':'ベンチ'};
      const pupils=people.filter(n=>n.child), seen=new Set(),home=new Set(), walked=new Set();
      const visits={}, spread={}, peak={}, violations=new Set();
      for(const name of Object.values(activities)){
        visits[name]=new Set();spread[name]=0;peak[name]=0;
      }
      function sample(){
        const spots={};
        for(const n of pupils){
          if(n.zone===n.home && n.inside && !n.queued && n.action==='休息' &&
             seen.has(n.id) && elapsed>=450)home.add(n.id);
          if(n.zone!==SCHOOL)continue;
          if(n.walking && n.path.length && !n.inside)walked.add(n.id);
          const name=activities[n.action];
          if(!name||n.queued||n.path.length||n.remaining<=0)continue;
          const f=MAPS[SCHOOL].facilities.find(f=>f.name===name);
          const indoors=f.type==='建物';
          if(indoors!==n.inside||!walkable(n.x,n.y,SCHOOL))
            violations.add('inside/walkability '+n.id+' '+name);
          // Distance to the full entrance segment, including its two ends.
          const side=Math.max(0,Math.abs(n.x-f.x-f.w/2)-(f.w>=220?32:24));
          const dist=Math.hypot(side,n.y-f.y-f.h-16);
          if(indoors?dist>16:n.x<f.x||n.x>f.x+f.w||n.y<f.y||n.y>f.y+f.h)
            violations.add('location '+n.id+' '+name+' '+Math.round(n.x)+','+Math.round(n.y));
          visits[name].add(n.id);seen.add(n.id);
          (spots[name]??=[]).push(n);
        }
        for(const [name,nodes] of Object.entries(spots)){
          peak[name]=Math.max(peak[name],nodes.length);
          const separated=[];
          for(const n of nodes)if(separated.every(o=>Math.hypot(o.x-n.x,o.y-n.y)>=20))separated.push(n);
          spread[name]=Math.max(spread[name],separated.length);
        }
      }
      window.schoolRun=seconds=>{
        running=true;
        for(let s=0;s<seconds;s++){
          for(let i=0;i<50;i++)advance(.02);
          sample();
        }
        running=false;draw();
        return {elapsed,seen:seen.size,walked:walked.size,home:home.size,spread,peak,
                visits:Object.fromEntries(Object.entries(visits).map(([k,v])=>[k,v.size])),
                violations:[...violations].slice(0,8)};
      };
    }""")
    page.tap("[data-view=routes]")
    page.tap("#walkSchool")
    assert run("player.targetZone===SCHOOL && player.path.length>0")
    print("Morning",run("schoolRun(105)"))
    assert run("player.zone===SCHOOL && area===SCHOOL && !player.path.length")
    assert run("$('place').textContent==='学校'")
    print("Afternoon",run("schoolRun(140)"))
    count = run("people.filter(n=>n.child && n.zone===SCHOOL && !n.queued).length")
    assert str(count) in page.inner_text("#schoolLife")
    # Follow a real outdoor participant while paused and use the existing talk button.
    target = run("""()=>{
        for(const n of people){
          if(!n.child||n.zone!==SCHOOL||n.inside||n.queued||n.chatCooldown>elapsed||
             !['遊び','中庭で交流','ひと休み','菜園の手入れ'].includes(n.action))continue;
          watch.value=n.id;$('follow').click();draw();
          if(nearestResident(people)===n && distanceToHero(n)<=62)return [n.id,n.name,n.action];
        }
        throw Error('No reachable pupil');
    }""")
    page.tap("#talk")
    assert page.inner_text("#conversationName")==target[1]
    page.tap("#conversationTopics [data-topic=work]")
    reply = page.inner_text("#conversationReply")
    print("Pupil",target,reply)
    assert {"遊び":"校庭", "中庭で交流":"中庭", "ひと休み":"ベンチ",
            "菜園の手入れ":"菜園"}[target[2]] in reply
    page.tap("#conversationClose")
    assert run("!running && relation(player,people[+watch.value]).meetings===1")
    final = run("schoolRun(354)")
    print("Night",final)
    assert not final["violations"]
    assert all(count>0 for count in final["visits"].values())
    assert all(final["spread"][name]>=2 for name in ["校庭","実習菜園","中庭","ベンチ"])
    assert final["peak"]["ベンチ"]<=8
    assert final["home"]>0 and final["walked"]==final["seen"]==60
    assert not errors,errors
    browser.close()
    print("PASS")
