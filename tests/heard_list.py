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
    rows="#heardList button[data-resident]"

    def pending(*expected):
        ids=page.locator(rows).evaluate_all("list=>list.map(b=>+b.dataset.resident)")
        assert ids==list(expected),(ids,expected)
        assert visible("#heardTalks")==bool(expected)
        if expected:
            hint=run("getComputedStyle(document.querySelector('#heardTalks h3 span'),'::before').content")
            assert ('スクロール' in hint)==(len(expected)>3)

    def hear(i,parent=0):
        assert run("""([i,k])=>{
          const n=kids[i],o=people[n.parentIds[k]];
          Object.assign(o,{inside:false,zone:area,x:player.x+38,y:player.y,
            chatCooldown:0,lastFamilyId:o.spouseId});
          player.chatCooldown=0;
          draw();
          return startConversation(o)
        }""",[i,parent])
        tap("#familyTalk")
        assert run("i=>kids[i].name",i) in page.inner_text("#conversationReply")
        tap("#conversationClose")

    for w,h,query in [(320,568,""),(320,568,"?art=town"),(390,844,"?art=town")]:
        page.set_viewport_size(dict(width=w,height=h))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        a,b,c,d=run("""()=>{
          running=false;
          window.kids=people.filter(n=>n.parentIds.length===2).slice(0,4);
          return kids.map(n=>n.id)
        }""")
        pending()
        tap("#talk")
        tap("[data-topic=greeting]")
        tap("#conversationClose")
        pending()
        if not query:
            print("Normal mode PASS")
            continue
        for i in range(4):
            hear(i)
        pending(d,c,b,a)
        assert run("()=>{const list=$('heardList');list.scrollTop=list.scrollHeight;return list.scrollTop>0}")
        hear(0,1)
        pending(a,d,c,b)
        assert run("$('heardList').scrollTop===0")
        row=page.locator(rows).first
        for status,inside,queued,z in [("屋内",True,False,1),("移動待ち",True,True,2),("屋外",False,False,29)]:
            place=run("""([inside,queued,z])=>{
              const n=kids[0];
              Object.assign(n,{inside,queued,zone:z});
              [n.x,n.y]=spawn(z);
              draw();
              return zones[z]
            }""",[inside,queued,z])
            assert row.locator(".where").inner_text()==place+"・"+status
        page.locator("#heardTalks").evaluate("el=>el.scrollIntoView({block:'center'})")
        assert run("""()=>document.body.scrollWidth<=innerWidth&&
          [...$('heardList').children].every(b=>{
            const r=b.getBoundingClientRect();
            return r.height>=44&&r.left>=0&&r.right<=innerWidth&&
              b.querySelector('.person').textContent.includes(people[+b.dataset.resident].name);
          })""")
        if output:
            page.screenshot(path=output/f"{w}-pending.png")
        before=page.inner_text("#recentList")
        state=run("JSON.stringify(kids[0])")
        row.tap()
        assert run("[+watch.value,area,player.zone]")==[a,29,29]
        assert run("JSON.stringify(kids[0])")==state
        assert page.inner_text("#recentList")==before
        pending(a,d,c,b)
        run("player.chatCooldown=kids[0].chatCooldown=0;draw()")
        tap("#talk")
        assert page.inner_text("#conversationName")==run("kids[0].name") and visible("#familyHeard")
        tap("#conversationClose")
        pending(a,d,c,b)
        tap("#talk")
        tap("#familyHeard")
        assert run("people[kids[0].parentIds[1]].name") in page.inner_text("#conversationReply")
        tap("#conversationClose")
        pending(d,c,b)
        assert run("+$('recentList').firstChild.dataset.resident===kids[0].id")
        run("elapsed=599.99;draw()")
        pending(d,c,b)
        run("elapsed=600;draw()")
        pending()
        hear(1)
        pending(b)
        run("player.chatCooldown=kids[1].chatCooldown=0;Object.assign(kids[1],{inside:false,zone:area,x:player.x+38,y:player.y});draw()")
        assert run("startConversation(kids[1])")
        tap("#familyHeard")
        tap("#conversationClose")
        pending()
        print(w,h,"newest first, deduplication, visit, cancellation, question and expiry PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
