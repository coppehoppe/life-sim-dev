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
    tab='[data-view=residents]'

    def state(person,zone,inside=False,queued=False):
        run("""([id,zone,inside,queued])=>{
          const n=people[id];
          Object.assign(n,{zone,inside,queued});
          [n.x,n.y]=spawn(zone);
          draw()
        }""",[person,zone,inside,queued])

    def follow(person):
        page.select_option("#watch",str(person))
        tap("#follow")

    def check(person=None,status=None):
        assert visible("#visitWatch")==bool(status)
        available=status=="屋外"
        assert visible("#outsideMark")==available and visible("#revisit")==available
        if status:
            text=page.inner_text("#visitStatus")
            assert all(t in text for t in [status,*run("id=>[people[id].name,zones[people[id].zone]]",person)]),text
            assert visible("#cancelWatch")

    def layout(label):
        tap(tab)
        assert run("""()=>{
          if(document.body.scrollWidth>innerWidth)return false;
          for(const b of document.querySelectorAll('#shortcuts button,#visitWatch button')){
            if(!b.getClientRects().length)continue;
            const r=b.getBoundingClientRect();
            if(r.top<0||r.bottom>innerHeight||r.left<0||r.right>innerWidth||
              !b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))
              throw Error('Inaccessible '+b.outerHTML);
          }
          return true;
        }""")
        if output:
            page.screenshot(path=output/f"{w}-{label}.png")

    for w,h,query in [(320,568,""),(320,568,"?art=town"),(390,844,"?art=town")]:
        page.set_viewport_size(dict(width=w,height=h))
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        a,b=run("running=false;people.filter(n=>n.child).slice(0,2).map(n=>n.id)")
        check()
        state(a,1,True)
        follow(a)
        if not query:
            check()
            state(a,29)
            check()
            print("Normal mode PASS")
            continue
        check(a,"屋内")
        assert "訪問時は屋内" in page.inner_text("#neighbors")
        layout("inside")
        before=run("[area,player.x,player.y,player.money,player.action,caller,elapsed]")
        state(a,2,True,True)
        check(a,"移動待ち")
        state(a,29)
        check(a,"屋外")
        assert "訪問時は屋内" in page.inner_text("#neighbors")
        assert "屋外" in page.inner_text("#followNote")
        state(a,29,True)
        check(a,"屋内")
        state(a,29,False,True)
        check(a,"移動待ち")
        state(a,29)
        check(a,"屋外")
        assert run("[area,player.x,player.y,player.money,player.action,caller,elapsed]")==before
        page.select_option("#watch",str(b))
        check(a,"屋外")
        layout("outside")
        snapshot=run("id=>JSON.stringify(people[id])",a)
        tap("#revisit")
        check()
        assert run("[area,player.zone,+watch.value]")==[29,29,a]
        assert run("id=>JSON.stringify(people[id])",a)==snapshot
        tap("#talk")
        assert page.inner_text("#conversationName")==run("id=>people[id].name",a)
        tap("#conversationClose")
        state(a,1,True)
        follow(a)
        check(a,"屋内")
        state(b,2,False,True)
        follow(b)
        check(b,"移動待ち")
        assert "訪問時は移動待ち" in page.inner_text("#neighbors")
        state(a,29)
        check(b,"移動待ち")
        assert "訪問時は移動待ち" in page.inner_text("#neighbors")
        state(b,2)
        check(b,"屋外")
        tap("#cancelWatch")
        check()
        assert not page.inner_text("#followNote")
        state(b,2,True)
        state(b,2)
        check()
        state(a,1,True)
        follow(a)
        check(a,"屋内")
        follow(b)
        check()
        state(a,29)
        check()
        print(w,h,"indoor, queue, reentry, revisit, replacement, dismissal PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
