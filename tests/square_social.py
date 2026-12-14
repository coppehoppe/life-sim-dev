"""Run python tests/square_social.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    page.add_init_script("window.requestAnimationFrame = () => 0")

    def load(query):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        assert run("elapsed===0 && people.length===240")

    for query in ("","?art=market","?market=trial","?art=town"):
        load(query)
        checks=run("""town=>{
          let count=0;
          const npc=people.find(n=>!n.player&&!n.child);
          const child=people.find(n=>n.child);
          const probe=(sample,z,t,longer)=>{
            elapsed=sim=t;
            const seen=new Set(),offset=longer?12:3;
            for(let i=0;i<64;i++){
              const n={...sample,zone:z,nextAction:'交流',path:[],endpoint:null,
                       targetZone:z,lock:null,inside:false,detour:null};
              arrive(n);
              if(n.remaining<offset||n.remaining>offset+3||!Number.isInteger(n.remaining)||
                 n.action!=='交流'||n.lastSocial!==t)
                throw Error('Duration '+[z,t,sample.id,n.remaining,offset]);
              seen.add(n.remaining);
            }
            if(seen.size!==4)throw Error('Missing duration '+[z,t,...seen]);
            count++;
          };
          for(const d of [0,1,30])for(const t of [0,149.99,150,150.01,419.99,420,420.01,599.99]){
            for(const n of [npc,child,player])
              probe(n,0,d*600+t,town&&!n.player&&t>=150&&t<420);
          }
          for(let z=1;z<MAPS.length;z++)probe(npc,z,200,false);
          return count;
        }""",query=="?art=town")
        print(query or "standard",checks,"arrival cases PASS")

    # Put a passer-by directly in front of a speaking resident. Verify real sprite order.
    load("?art=town")
    page.wait_for_function("Object.keys(imgs).length===Object.keys(assets).length",polling=100)
    assert run("""()=>{
      for(let i=0;i<500&&meeting?.phase!=='talk';i++)advance(.02);
      if(meeting?.phase!=='talk')return false;
      const {a,b}=meeting;
      const nearby=people.find(n=>!n.player&&!isMeeting(n)&&n.zone===0&&!n.inside);
      nearby.x=a.x; nearby.y=a.y+4;
      const layers=[],render=sprite,labels=[],text=c.fillText;
      sprite=(n,...args)=>{layers.push(n);return render(n,...args)};
      c.fillText=function(label,...args){
        labels.push(label);
        return text.call(this,label,...args);
      };
      draw();
      sprite=render;
      c.fillText=text;
      return [a.name,b.name,a.bubble,b.bubble,player.name].every(label=>labels.includes(label)) &&
             layers.includes(nearby) && layers.indexOf(nearby)<layers.indexOf(a) &&
             layers.indexOf(nearby)<layers.indexOf(b) &&
             layers.indexOf(player)>Math.max(layers.indexOf(a),layers.indexOf(b));
    }""")
    if output:
        page.screenshot(path=output/"320-crowd.png")
    page.set_viewport_size({"width":390,"height":844})
    run("fitField();draw()")
    if output:
        page.screenshot(path=output/"390-crowd.png")
    print("Passer-by, speaker labels, dialogue and sprite order PASS")

    # Fresh page, no edits to schedules or positions. Follow two days in 20 ms steps.
    load("?art=town")
    run("""()=>{
      window.durationCounts=[0,0,0,0];
      const duration=socialDuration;
      socialDuration=n=>{
        const result=duration(n),t=elapsed%600;
        if(n.zone===0&&!n.player&&t>=150&&t<420){
          if(result<12||result>15)throw Error('Short stay');
          durationCounts[result-12]++;
        }else if(result<3||result>6)throw Error('Unexpected long stay');
        return result;
      };
    }""")
    for d,(w,h) in enumerate([(320,568),(390,844)]):
        page.set_viewport_size({"width":w,"height":h})
        records=run("""()=>{
          fitField();
          const records=[];
          for(let i=0;i<30000;i++){
            const prev=meeting?.phase;
            advance(.02);
            if(!meeting||meeting.phase!=='talk'||prev==='talk')continue;
            const t=elapsed%600;
            if(t<150||t>=450)continue;
            const {a,b,f}=meeting;
            if(a.zone!==0||b.zone!==0||a.inside||b.inside||a.player||b.player||
               relation(a,b).lastMeeting.place!==f.name||
               Math.hypot(a.x-b.x,a.y-b.y)>62)throw Error('Meeting '+[a.id,b.id]);
            records.push([Math.round(t),a.name,b.name,f.name]);
            if(records.length===1){
              draw();
              window.note=$('meetingNote').textContent;
            }
          }
          draw();
          return records;
        }""")
        print("day",d+1,"noon meetings",len(records),records[:5])
        assert records and run("note.includes('おしゃべり')")
        assert run("document.body.scrollWidth<=innerWidth && $('drink').getBoundingClientRect().bottom<=innerHeight")
        if output:
            run("document.querySelector('#meetingNote').scrollIntoView({block:'center'})")
            page.screenshot(path=output/f"{w}-social.png")
            run("scrollTo(0,0)")
    print("Durations 12 to 15 s",run("durationCounts"))
    assert run("durationCounts.every(n=>n>0)")
    assert not errors,errors
    browser.close()
    print("PASS")
