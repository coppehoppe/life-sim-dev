"""Run python tests/sleep.py with Playwright and Chromium."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1] / "life-v12.html").read_text()
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width": 320, "height": 568},
                            is_mobile=True, has_touch=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/life-v12.html*", lambda route: route.fulfill(
        content_type="text/html", body=html))
    run = page.evaluate
    page.goto("http://127.0.0.1/life-v12.html?art=town")
    page.wait_for_function("elapsed>0")
    page.tap("#pause")
    page.tap("#rest")
    assert run("""()=>{
      running=true;
      for(let i=0;i<4500&&!room.open;i++)advance(.02);
      running=false;draw();
      return room.open&&player.inside&&player.zone===player.home;
    }""")
    page.tap("#roomWake")
    # Set only the starting clock. From bedtime onward run the real tick and
    # advance loops. Suppress scheduling extra animation loops while stepping.
    run("""()=>{
      window.setTime=t=>{
        sim=elapsed=t;
        day=Math.floor(t/600)%30+1;year=128+Math.floor(t/18000);
        draw();
      };
      window.frame=()=>{
        const original=window.requestAnimationFrame;
        try{
          window.requestAnimationFrame=()=>0;
          tick(last+20);
        }finally{window.requestAnimationFrame=original}
      };
      window.startNight=()=>{
        $('roomSleep').click();
        if(!running)$('roomPause').click();
        for(let i=0;i<300&&!sleepUntil;i++)frame();
        return [player.action,sleepUntil,player.inside];
      };
      setTime(449.98);
    }""")
    assert not page.is_visible("#roomSleep")
    assert run("sleepUntil===0")
    run("setTime(450)")
    for width, height in ((320, 568), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        box = page.locator("#roomSleep").bounding_box()
        assert box and box["x"] >= 0 and box["y"] >= 0
        assert box["x"]+box["width"] <= width and box["y"]+box["height"] <= height
    page.tap("#roomSpeed")
    assert run("rate===2")
    # Verify an interrupted night, including at least one advancing NPC.
    result = run("""()=>{
      const start=startNight();
      const before=elapsed,initial=people.map(n=>[n.zone,n.x,n.y,n.remaining]);
      let frames=0;
      while(elapsed-before<4 && frames<100){frame();frames++}
      const dt=elapsed-before;
      const moved=people.filter((n,i)=>!n.player&&
        [n.zone,n.x,n.y,n.remaining].some((value,j)=>value!==initial[i][j])).length;
      $('roomPause').click();
      const frozen=elapsed,remaining=player.remaining;
      frame();frame();
      return {start,dt,frames,moved,paused:!running&&elapsed===frozen&&
              player.remaining===remaining&&sleepUntil===600};
    }""")
    print("Night",result)
    assert result["start"] == ["休息", 600, True]
    assert result["dt"] > result["frames"] * .02 * 2 + 1e-6
    assert result["moved"] > 0 and result["paused"]
    page.tap("#roomWake")
    assert run("sleepUntil===0&&player.action==='自宅'&&room.open&&player.inside")
    assert run("""()=>{
      $('roomPause').click();
      const before=elapsed;
      frame();
      $('roomPause').click();
      return Math.abs(elapsed-before-.04)<1e-6&&rate===2;
    }""")
    # A short night at the end of day 30 must stop fast-forward at dawn.
    result = run("""()=>{
      setTime(17985);
      const start=startNight();
      for(let i=0;i<1000&&sleepUntil;i++)frame();
      const atDawn=elapsed;
      const awake=running&&room.open&&player.inside&&player.action==='自宅'&&
        sleepUntil===0&&player.remaining<=0&&$('roomSleep').hidden;
      frame();
      const normalStep=elapsed-atDawn;
      $('roomPause').click();
      return {start,atDawn,year,day,awake,normalStep,rate};
    }""")
    print("Dawn",result)
    assert result["start"] == ["休息", 18000, True]
    assert result["awake"] and result["year"] == 129 and result["day"] == 1
    assert 18000 <= result["atDawn"] <= 18000.02
    assert result["rate"] == 2 and abs(result["normalStep"]-.04)<1e-6
    assert not errors,errors
    browser.close()
    print("PASS")
