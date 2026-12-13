"""Run with python tests/residents.py (requires playwright and Chromium)."""
import hashlib
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width":320,"height":740},
                            is_mobile=True, has_touch=True)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_content((Path(__file__).resolve().parents[1] / "life-v12.html").read_text())
    page.wait_for_function("elapsed>0")
    run = page.evaluate
    run("running=false")
    # Identity, households and memberships sampled from 4be5d5a.
    identity = run("""JSON.stringify(people.map(n=>[n.id,n.name,n.home,n.houseId,
                       n.familyId,n.parentIds,n.spouseId,n.job,n.battle]))""")
    assert hashlib.sha256(identity.encode()).hexdigest() == (
        "88fefdc9d7159702e737dfd13935d2f5d0589ff80c24697c150fd71354083e6e")
    # Inspect the canvas body pixels with and without the resident, excluding labels.
    guests = run("""()=>{
      window.bodyPixels=n=>{
        draw();
        const x=Math.round(n.x-camX),y=Math.round(n.y-camY);
        if(n.inside||n.zone!==area||x<0||x>=400||y<0||y>=cv.height)return 0;
        const pixels=()=>c.getImageData(x-15,y-37,30,36).data;
        const before=pixels();
        n.inside=true;draw();const after=pixels();n.inside=false;draw();
        let changed=0;
        for(let i=0;i<before.length;i+=4)
          if([0,1,2].some(k=>before[i+k]!==after[i+k]))changed++;
        return changed;
      };
      window.guests=people.filter(n=>!n.player&&!n.inside&&n.zone===area)
        .sort((a,b)=>Math.hypot(a.x-player.x,a.y-player.y)-Math.hypot(b.x-player.x,b.y-player.y));
      return guests.map(n=>[n.name,n.job,bodyPixels(n)]);
    }""")
    print("Opening sprites",guests)
    assert sorted(row[1] for row in guests)==[0,1,2,3]
    assert all(row[2]>100 for row in guests)
    assert run("document.body.scrollWidth<=innerWidth && $('neighbors').textContent.length>0")
    before = run("relation(player,guests[0])?.meetings||0")
    page.locator("#talk").tap()
    page.locator("#conversationTopics [data-topic=greeting]").tap()
    page.locator("#conversationClose").tap()
    assert run("relation(player,guests[0])?.meetings")==before+1
    assert run("guests[0].bubble && guests[0].until>elapsed && +watch.value===guests[0].id")
    page.locator("#talk").tap()
    assert run("relation(player,guests[0]).meetings")==before+1
    page.locator("#call").tap()
    assert run("guests[0].until>elapsed && +watch.value===guests[0].id")
    # Only advance the game clock. Never assign a new action to these residents.
    resumed = run("""()=>{
      running=true;
      for(let i=0;i<3000;i++)advance(.02);
      running=false;draw();
      return guests.map(n=>[n.name,n.zone,n.action,n.work,n.skill]);
    }""")
    print("After 60 s",resumed)
    assert all(row[1]!=0 or row[3]>0 or row[4]>0 for row in resumed)
    assert run("relation(player,guests[0]).meetings")==before+1

    # Select someone who would be off screen at the old default spawn.
    target = run("""()=>people.find(n=>!n.player&&!n.inside && n.zone!==area &&
      Math.hypot(n.x-spawn(n.zone)[0],n.y-spawn(n.zone)[1])>450 &&
      !people.some(o=>n!==o&&!o.inside&&o.zone===n.zone&&Math.hypot(o.x-n.x,o.y-n.y)<60)).id""")
    for resident in (target,run("people.find(n=>n.inside&&!n.queued).id")):
        page.select_option("#watch",str(resident))
        state = "()=>{let n=people[+watch.value];return [n.x,n.y,n.zone,n.inside,n.action,n.path]}"
        original = run(state)
        page.locator("#follow").tap()
        run("draw()")
        assert run(state)==original
        if original[3]:
            assert "屋内" in page.locator("#followNote").inner_text()
        else:
            assert run("bodyPixels(people[+watch.value])")>60
            assert run("walkable(player.x,player.y,area)")

    # Exercise the appearance controls and all 96 pose combinations.
    look = run("[player.g,player.h,player.b]")
    for button in ("gender","hair","cloth"):
        page.locator("#"+button).tap()
    page.select_option("#hc","4")
    page.select_option("#sc","2")
    page.select_option("#size","68")
    assert run("[player.g,player.h,player.b,player.hc,player.sc,sz]")==[1-v for v in look]+[4,2,68]
    assert run("""()=>{
      sz=52;
      for(let g=0;g<2;g++)for(let b=0;b<2;b++)for(let h=0;h<2;h++)
        for(let dir of ['up','down','left','right'])for(let phase=0;phase<3;phase++){
          const n={...player,g,b,h,dir,phase,x:200,y:300,path:[[0,0]],walking:true,bubble:null};
          c.clearRect(0,0,400,580);sprite(n);
          if(c.getImageData(180,255,40,42).data.filter((v,i)=>i%4===3&&v>80).length<30)
            return false;
        }
      draw();return true;
    }""")
    # Approach the school from behind a building. Do not cut its corner.
    assert run("""()=>{
      for(const n of people)if(!n.player)
        Object.assign(n,{inside:true,queued:false,remaining:10000,path:[],routeRetry:null});
      visit(0);
      const pupil=people[19];
      Object.assign(pupil,{zone:29,x:760,y:275,inside:false,chatUntil:0});
      destination(pupil,29,0,'学校');
      running=true;
      for(let i=0;i<200;i++){
        advance(.02);
        if(!walkable(pupil.x,pupil.y,29))return false;
        if(pupil.action==='学校')return true;
      }
      return false;
    }""")
    assert not errors,errors
    browser.close()
    print("PASS")
