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
    rows = "#searchResults button[data-resident]"
    field = page.locator("#residentQuery")

    def check(query, ids, empty=False):
        field.fill(query)
        actual=page.locator(rows).evaluate_all("rows=>rows.map(b=>+b.dataset.resident)")
        assert actual==ids,(query,actual,ids)
        assert page.inner_text("#searchCount")==("" if empty else f"{len(ids)}人" if ids else "該当なし")

    def cleared():
        assert field.input_value()=="" and not page.inner_text("#searchCount")
        assert not page.locator(rows).count()

    for w,h,query in [(320,568,""),(320,568,"?art=town"),(390,844,"?art=town")]:
        page.set_viewport_size(dict(width=w,height=h))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("running=false")
        assert run("watch.options.length===people.length&&people.length===240")
        if not query:
            assert not page.is_visible("#residentSearch") and not field.is_visible()
            print("Normal mode PASS")
            continue
        assert page.is_visible("#residentSearch") and field.is_visible()
        cleared()
        tap("#talk")
        tap('[data-topic="greeting"]')
        tap("#conversationClose")
        watched=run("+watch.value")
        recent=run("()=>[...$('recentList').children].map(b=>+b.dataset.resident)")
        assert recent==[watched]
        # Exercise every real name via the input listener, including exact/prefix collisions.
        assert run("""()=>{
          const q=$('residentQuery'),r=$('searchResults');
          let checked=0;
          for(const n of people){
            if(n.player)continue;
            q.value=n.name;
            q.dispatchEvent(new Event('input'));
            if(!r.firstChild||+r.firstChild.dataset.resident!==n.id||
              r.firstChild.querySelector('.person').textContent!==n.name||
              r.querySelector('[data-resident="'+player.id+'"]'))throw Error(n.name);
            checked++;
          }
          return checked;
        }""")==239
        check("　・ ･ ",[],True)
        check("存在しない住民",[])
        check(run("player.name"),[])
        lina=run("""()=>people.filter(n=>!n.player&&n.name.startsWith("リーナ・"))
                          .map(n=>[n.id,n.name])""")
        assert len(lina)>1
        ids=[i for i,name in lina]
        matches=[i for i,name in lina if name=="リーナ・1"]+[i for i,name in lina if name.startswith("リーナ・1") and name!="リーナ・1"]
        assert len(matches)>1
        check("１",run("people.filter(n=>!n.player&&n.name.includes('1')).map(n=>n.id)"))
        assert run("()=>{const list=$('searchResults');list.scrollTop=list.scrollHeight;return list.scrollTop>0}")
        check("りーな",ids)
        assert run("$('searchResults').scrollTop===0")
        check("ﾘｰﾅ･１",matches)
        check(" り　ー ナ· 1",matches)
        check("ーナ",run("people.filter(n=>!n.player&&n.name.includes('ーナ')).map(n=>n.id)"))
        tap("#clearSearch")
        cleared()
        assert run("+watch.value")==watched
        # Ignore partial input until the Japanese input method commits.
        field.dispatch_event("compositionstart")
        field.fill("りーな１")
        assert page.locator(rows).count()==0
        field.dispatch_event("compositionend")
        assert page.locator(rows).count()==len(matches)
        assert run("+watch.value")==watched
        target=matches[0]
        assert target!=watched
        first=page.locator(rows).first
        assert first.locator("span.person").inner_text()=="リーナ・1"
        assert first.locator("span.go").inner_text()=="場所へ"
        for status,inside,queued,z in [("屋内",True,False,1),("移動待ち",True,True,2),("屋外",False,False,29)]:
            location=run("""([id,inside,queued,z])=>{
              const n=people[id];
              Object.assign(n,{inside,queued,zone:z});
              [n.x,n.y]=spawn(z);
              draw();
              return zones[z];
            }""",[target,inside,queued,z])
            assert first.locator("span.where").inner_text()==location+"・"+status
        page.locator("#residentSearch").evaluate("el=>el.scrollIntoView({block:'center'})")
        assert run("""()=>document.body.scrollWidth<=innerWidth&&
          [...$('searchResults').children].every(b=>{
            const r=b.getBoundingClientRect();
            return r.height>=40&&r.left>=0&&r.right<=innerWidth;
          })""")
        if output:
            page.screenshot(path=output/f"{w}-search.png")
        state=run("id=>JSON.stringify(people[id])",target)
        first.tap()
        cleared()
        assert run("[+watch.value,area,player.zone]")==[target,29,29]
        assert run("id=>JSON.stringify(people[id])",target)==state
        assert run("()=>[...$('recentList').children].map(b=>+b.dataset.resident)")==recent
        run("player.chatCooldown=0;draw()")
        tap("#talk")
        assert page.inner_text("#conversationName")=="リーナ・1"
        tap("#conversationClose")
        assert run("()=>[...$('recentList').children].map(b=>+b.dataset.resident)")==recent
        print(w,h,"239 residents, search, visit, history PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
