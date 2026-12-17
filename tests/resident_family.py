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
    rows = "#familyList button[data-resident]"

    def choose(person):
        page.select_option("#watch",str(person))
        run("draw()")

    for w,h,query in [(320,568,""),(320,568,"?art=town"),(390,844,"?art=town")]:
        page.set_viewport_size(dict(width=w,height=h))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("running=false")
        child,parent,partner=run("""()=>{
          window.pupil=people.find(n=>n.parentIds.length===2);
          window.guardian=people[pupil.parentIds[0]];
          window.partner=people[guardian.spouseId];
          return [pupil.id,guardian.id,partner.id];
        }""")
        choose(child)
        if not query:
            assert not page.is_visible("#residentFamily") and page.locator(rows).count()==0
            print("Normal mode PASS")
            continue
        # Compare the rendered panel for every selection against the raw ties.
        counts=run("""()=>{
          const totals=[0,0];
          for(const n of people){
            watch.value=n.id;
            watch.dispatchEvent(new Event('change'));
            draw();
            const expected=new Map();
            for(const o of people){
              if(n===o)continue;
              const role=n.parentIds.includes(o.id)?(o.g?'母':'父'):
                o.parentIds.includes(n.id)?'子':
                n.spouseId===o.id&&o.spouseId===n.id?(o.g?'妻':'夫'):'';
              if(role)expected.set(o.id,role+'　'+o.name);
            }
            const rows=[...$('familyList').querySelectorAll('button[data-resident]')];
            if($('residentFamily').hidden!==!expected.size||rows.length!==expected.size)
              throw Error(n.name+' family size '+rows.length+' expected '+expected.size);
            totals[Number(!!expected.size)]++;
            if(expected.size&&$('familyTitle').textContent!==n.name+'の家族')throw Error(n.name);
            for(const b of rows){
              const id=+b.dataset.resident,o=people[id];
              if(b.querySelector('.person').textContent!==expected.get(id))throw Error(n.name+' '+b.textContent);
              if(b.querySelector('.where').textContent!==zones[o.zone]+'・'+(o.queued?'移動待ち':o.inside?'屋内':'屋外'))
                throw Error('location '+o.name);
              expected.delete(id);
            }
          }
          return totals;
        }""")
        assert counts==[60,180],counts
        tap("#talk")
        tap('[data-topic="greeting"]')
        tap("#conversationClose")
        recent=page.inner_text("#recentList")
        assert recent
        page.fill("#residentQuery",run("guardian.name"))
        page.locator("#searchResults button").first.tap()
        assert run("+watch.value===guardian.id")
        page.wait_for_function("$('familyTitle').textContent===guardian.name+'の家族'")
        row=page.locator(f'{rows}[data-resident="{child}"]')
        for status,inside,queued,z in [("屋内",True,False,1),("移動待ち",True,True,2),("屋外",False,False,29)]:
            location=run("""([inside,queued,z])=>{
              Object.assign(pupil,{inside,queued,zone:z});
              [pupil.x,pupil.y]=spawn(z);
              draw();
              return zones[z];
            }""",[inside,queued,z])
            assert row.locator(".where").inner_text()==location+"・"+status
        page.locator("#residentFamily").evaluate("el=>el.scrollIntoView({block:'center'})")
        assert run("""()=>document.body.scrollWidth<=innerWidth&&
          [...$('familyList').children].every(b=>{
            const r=b.getBoundingClientRect();
            return r.height>=44&&r.left>=0&&r.right<=innerWidth&&
              b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
          })""")
        if output:
            page.screenshot(path=output/f"{w}-family.png")
        state=run("JSON.stringify([pupil,guardian,partner])")
        row.tap()
        assert run("[+watch.value,area,player.zone]")==[child,29,29]
        page.wait_for_function("$('familyTitle').textContent===pupil.name+'の家族'")
        assert run("JSON.stringify([pupil,guardian,partner])")==state
        assert page.inner_text("#recentList")==recent
        run("player.chatCooldown=pupil.chatCooldown=0;draw()")
        tap("#talk")
        assert page.inner_text("#conversationName")==run("pupil.name")
        tap("#familyTalk")
        tap("#conversationClose")
        assert run("+$('recentList').firstChild.dataset.resident===pupil.id")
        page.locator(f'{rows}[data-resident="{parent}"]').tap()
        assert run("+watch.value===guardian.id&&area===guardian.zone")
        page.wait_for_function("$('familyTitle').textContent===guardian.name+'の家族'")
        page.locator(f'{rows}[data-resident="{partner}"]').tap()
        assert run("+watch.value===partner.id&&area===partner.zone")
        choose(run("player.id"))
        assert not page.is_visible("#residentFamily")
        print(w,h,"240 selections, location updates, family visits and conversation PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
