"""Names, household ties and conversation portraits across reloads."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1]/'life-v12.html').read_text()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=which('chromium'))
    page=browser.new_page(is_mobile=True,has_touch=True)
    page.route('**/life-v12.html*',lambda r:r.fulfill(content_type='text/html',body=html))
    page.set_default_timeout(12000)
    previous=None
    for width,height in [(320,568),(390,844)]:
        page.set_viewport_size(dict(width=width,height=height))
        page.goto('http://127.0.0.1/life-v12.html?art=town')
        page.wait_for_function('elapsed>0')
        names=page.evaluate("""()=>{
          running=false;
          for(const n of people){
            if(n.name!==n.givenName+'・'+n.surname||/[0-9]/.test(n.name))throw Error(n.name);
            const family=n.spouseId==null?n.parentIds:[n.spouseId];
            if(family.some(i=>people[i].surname!==n.surname))throw Error(n.name);
          }
          if(people[217].surname===people[62].surname)throw Error('unrelated housemate');
          if(nearestResident(people).id!==66)throw Error('first encounter');
          return people.map(n=>n.name);
        }""")
        assert len(set(names))==240 and (not previous or names==previous)
        previous=names
        residents=page.evaluate("people.filter(n=>!n.player&&[lookup('NWH1'),lookup('NWH2'),lookup('NWH3'),lookup('NWH4')].includes(n.home)).map(n=>n.id)")
        assert len(residents)==92
        for ident in [*residents,24,66]:
            page.evaluate("""id=>{
              const n=people[id];
              for(const other of people)if(other!==player&&other!==n)other.inside=true;
              Object.assign(n,{inside:false,zone:player.zone,x:player.x+38,y:player.y,chatCooldown:0});
              player.chatCooldown=0;
              startConversation(n);
            }""",ident)
            page.wait_for_function("$('conversation').open")
            if ident!=24:
                page.wait_for_function("$('portrait').classList.contains('painted')")
            assert page.inner_text('#conversationName')==names[ident]
            assert page.evaluate("""id=>{
              const p=$('portrait'),d=$('conversation'),r=p.getBoundingClientRect();
              if(d.scrollWidth>d.clientWidth||d.scrollHeight>d.clientHeight)return false;
              if(id===24)return p.width===112&&!p.classList.contains('painted');
              const c=document.createElement('canvas');
              c.width=c.height=320;
              c.getContext('2d').drawImage(paintings.get(id),0,0,320,320);
              return r.width>=80&&p.toDataURL()===c.toDataURL();
            }""",ident),(width,ident)
            page.screenshot(path=f'/tmp/eldia-{width}-{ident}.png')
            page.tap('#conversationClose')
        print(width,'240 names and portraits PASS')
