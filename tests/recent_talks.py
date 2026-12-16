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
    buttons = "#recentList button[data-resident]"

    def history(*expected):
        assert page.is_visible("#recentTalks")==bool(expected)
        ids=page.locator(buttons).evaluate_all("rows=>rows.map(b=>+b.dataset.resident)")
        assert ids==list(expected),ids
        assert run("watch.options.length===people.length")

    def chat(index, cancel=False):
        assert run("""i=>{
          const n=guests[i];
          player.chatCooldown=n.chatCooldown=0;
          n.x=player.x+42;n.y=player.y;
          return startConversation(n);
        }""",index)
        if not cancel:
            tap('[data-topic="greeting"]')
            tap('[data-topic="day"]')
        tap("#conversationClose")

    for width,height,query in [(320,568,""),(320,568,"?art=town"),(390,844,"?art=town")]:
        page.set_viewport_size(dict(width=width,height=height))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        a,b,c,d=run("""()=>{
          running=false;
          window.guests=people.filter(n=>!n.player&&n.zone===area&&!n.inside);
          return guests.map(n=>n.id)
        }""")
        history()
        chat(0,True)
        history()
        chat(0)
        if not query:
            history()
            print("Normal mode PASS")
            continue
        history(a)
        chat(1)
        chat(2)
        history(c,b,a)
        chat(0,True)
        history(c,b,a)
        chat(0)
        history(a,c,b)
        chat(3)
        history(d,a,c)
        assert run("relation(player,guests[0]).meetings===2")
        # Use deterministic map states for indoor, queue and outdoor checks.
        run("""()=>{
          for (const [i,z] of [[0,29],[2,2],[3,1]]) {
            const n=guests[i];
            n.zone=z;[n.x,n.y]=spawn(z);
            n.queued=i===2;n.inside=i!==0;
          }
          const target=guests[0];
          Object.assign(guests[1],{zone:target.zone,x:target.x+48,y:target.y+30});
          draw()
        }""")
        page.locator("#recentTalks").evaluate("n=>n.scrollIntoView({block:'center'})")
        assert run("""()=>document.body.scrollWidth<=innerWidth&&
          [...$('recentList').querySelectorAll('button')].every(b=>{
            const r=b.getBoundingClientRect();
            return r.left>=0&&r.right<=innerWidth&&r.height>=40&&
              [...b.children].every(s=>s.scrollWidth<=s.clientWidth+1);
          })""")
        if output:
            page.screenshot(path=output/f"{width}-recent.png")
        for person,status in [(d,"屋内"),(c,"移動待ち"),(a,"屋外")]:
            row=page.locator(f'{buttons}[data-resident="{person}"]')
            name,zone,location,state=run("""id=>{
              const n=people[id];
              return [n.name,n.zone,zones[n.zone],JSON.stringify(n)]
            }""",person)
            assert row.locator(".person").inner_text()==name
            where=row.locator("span.where").inner_text()
            assert status in where and location in where,where
            row.tap()
            assert run("[+watch.value,area,player.zone]")==[person,zone,zone]
            note=page.inner_text("#followNote")
            assert name in note and (status if person!=a else "近く") in note,note
            assert run("id=>JSON.stringify(people[id])",person)==state
            history(d,a,c)
        run("player.chatCooldown=guests[0].chatCooldown=0;draw()")
        # The old first candidate really is a valid tile but would target the bystander.
        assert run("""()=>{
          const n=guests[0],x=n.x+48,y=n.y;
          return clearSegment(n.x,n.y,x,y)
            && freeSpot(player,x,y,people.filter(o=>o.zone===area&&!o.inside),22);
        }""")
        assert run("distanceToHero(guests[0])<distanceToHero(guests[1])")
        tap("#talk")
        assert page.inner_text("#conversationName")==run("guests[0].name")
        tap('[data-topic="greeting"]')
        tap("#conversationClose")
        history(a,d,c)
        assert run("relation(player,guests[0]).meetings===3")
        page.select_option("#watch",str(b))
        tap("#follow")
        assert run("+watch.value===guests[1].id&&area===guests[1].zone")
        history(a,d,c)
        # Overlapping residents leave no spot where d is uniquely closest.
        for mode in ["stationary","moved","returned","expired","out of range"]:
            run("""()=>{
              const [other,,,target]=guests;
              [other.x,other.y]=spawn(other.zone);
              Object.assign(target,{zone:other.zone,x:other.x,y:other.y,inside:false});
              player.chatCooldown=target.chatCooldown=other.chatCooldown=0;
              draw()
            }""")
            page.locator(f'{buttons}[data-resident="{d}"]').tap()
            assert run("visitFocus?.target===guests[3] && distanceToHero(guests[3])<=62")
            run("""mode=>{
              const [other,,,target]=guests;
              other.x=(target.x+player.x)/2;other.y=(target.y+player.y)/2;
              if(mode==='moved')player.x+=1;
              if(mode==='returned'){player.x+=1;draw();player.x-=1;}
              if(mode==='expired')elapsed=noticeUntil;
              if(mode==='out of range')target.x=player.x+63;
              draw();
            }""",mode)
            assert run("distanceToHero(guests[0])<distanceToHero(guests[3])")
            tap("#talk")
            expected=d if mode=="stationary" else a
            assert page.inner_text("#conversationName")==run("id=>people[id].name",expected),mode
            tap("#conversationClose")
            history(a,d,c)
        print(width,height,"Recent talks, follow and reunion PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
