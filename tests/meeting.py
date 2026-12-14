"""Run python tests/meeting.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    def snapshot(label):
        assert page.is_visible("#meetingNote")
        assert run("document.body.scrollWidth<=innerWidth && $('drink').getBoundingClientRect().bottom<=innerHeight")
        if output:
            page.screenshot(path=output/f"{w}-{label}.png")
        page.tap("[data-view=residents]")
        page.locator("#meetingNote").scroll_into_view_if_needed()
        assert run("""()=>{
          const r=$('meetingNote').getBoundingClientRect();
          return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight;
        }""")
        print(w,label,page.inner_text("#meetingNote"))
        if output:
            page.screenshot(path=output/f"{w}-{label}-note.png")
        page.tap("[data-view=home]")

    def invite():
        assert run("tickUntil(()=>meeting?.phase==='invite',2)")
        assert run("""()=>{
          window.pair=[meeting.a,meeting.b];
          window.bond=()=>social(...pair);
          return pair.every(n=>opening.includes(n)&&n!==lina)&&
            pair.map(n=>n.name).sort().join()==='エリシア・15,ノア・17'&&
            ['噴水','ベンチ'].includes(meeting.f.name)&&elapsed>=1;
        }""")
        return run("bond()")

    def start_walk():
        assert run("tickUntil(()=>meeting?.phase==='walk',2)")
        assert run("elapsed>=2.49 && pair.every(n=>n.path.length&&n.zone===0&&!n.inside)")

    load("")
    run("tickUntil(()=>false,6)")
    assert not run("meeting") and not page.is_visible("#meetingNote")
    print("Normal mode PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load()
        before=invite()
        snapshot("invite")
        start_walk()
        assert run("bond()")==before
        assert run("tickUntil(()=>caller===lina,1.5)")
        assert run("offeredPlace==='噴水' && !relation(player,lina)")
        snapshot("walk")
        assert run("""()=>{
          const waiting=()=>pair.some(n=>n.action==='待ち合わせ中');
          running=true;
          for(let i=0;i<500&&!waiting()&&meeting?.phase==='walk';i++){
            const prev=pair.map(n=>[n.x,n.y]);
            advance(.02);
            for(const [k,n] of pair.entries()){
              if(n.zone!==0||n.inside||!walkable(n.x,n.y,0)||
                 Math.hypot(n.x-prev[k][0],n.y-prev[k][1])>10)
                throw Error('Invalid step '+n.name);
            }
          }
          running=false;draw();
          return waiting()&&meeting?.phase==='walk';
        }""")
        assert run("bond()")==before
        snapshot("waiting")
        assert run("tickUntil(()=>meeting?.phase==='talk',5)")
        after=[before[0]+1,before[1]+2]
        assert run("bond()")==after
        assert run("""()=>{
          const [a,b]=pair,f=meeting.f;
          return Math.hypot(a.x-b.x,a.y-b.y)<=75&&pair.every(n=>
            Math.hypot(Math.max(f.x-n.x,n.x-f.x-f.w,0),Math.max(f.y-n.y,n.y-f.y-f.h,0))<=80);
        }""")
        snapshot("talk")
        run("tickUntil(()=>false,2.8)")
        assert run("meeting?.phase==='talk' && !conversation.open")
        assert run("tickUntil(()=>!meeting,.6)")
        assert run("bond()")==after
        assert "おしゃべりしました" in page.inner_text("#meetingNote")
        snapshot("complete")
        print(w,h,"Schedule",run("pair.map(n=>[n.name,n.action,n.remaining])"))
        run("tickUntil(()=>false,24)")
        assert run("pair.every(n=>!n.action.includes('待ち合わせ') && (n.zone!==0 || n.path.length || n.action!=='交流'))")
        print(w,h,"Rendezvous PASS")

    for reason in ("timeout","fatigue"):
        load()
        before=invite()
        start_walk()
        if reason=="timeout":
            assert run("tickUntil(()=>pair.some(n=>n.action==='待ち合わせ中'),6)")
            run("meeting.deadline=elapsed+.03")
        else:
            run("meeting.a.fatigue=66")
        assert run("tickUntil(()=>!meeting,.5)")
        assert run("bond()")==before
        assert run("pair.every(n=>!n.path.length&&!n.action.includes('待ち合わせ'))")
        assert "見送りました" in page.inner_text("#meetingNote")
        print(reason,"PASS")

    load()
    run("""()=>{
      const noah=opening.find(n=>n.name==='ノア・17');
      const elicia=opening.find(n=>n.name==='エリシア・15');
      Object.assign(noah,{x:700,y:463});
      Object.assign(elicia,{x:879,y:537});
    }""")
    before=invite()
    assert run("meeting.f.name==='ベンチ' && tickUntil(()=>meeting?.phase==='talk',8)")
    assert run("bond()")==[before[0]+1,before[1]+2]
    assert run("tickUntil(()=>!meeting,4)")
    assert "ベンチ" in page.inner_text("#meetingNote")
    print("Bench PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
