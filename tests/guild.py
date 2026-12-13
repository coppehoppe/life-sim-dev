"""Run with python tests/guild.py (requires playwright and Chromium)."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width": 320, "height": 700},
                            is_mobile=True, has_touch=True)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_content((Path(__file__).resolve().parents[1] / "life-v12.html").read_text())
    page.wait_for_function("elapsed > 0")
    page.locator("#pause").tap()
    run = page.evaluate
    summary = page.locator("#guildScores summary")
    summary.tap()
    rows = page.locator("#guildRows tr")
    rows.first.wait_for(state="visible")
    assert run("!running && $('guildJob').value===String(player.job)")
    assert page.locator("#guildJob option").count()==4

    def verify(job):
        members = run("j=>people.filter(n=>n.age>=6 && n.job===j).map(n=>[n.id,n.name,n.workPoints])", job)
        table = rows.evaluate_all("rs=>rs.map(r=>[+r.dataset.id,...Array.from(r.cells,c=>c.textContent)])")
        assert len(table)==len(members)>0
        assert sorted(row[0] for row in table)==sorted(m[0] for m in members)
        assert [int(r[3]) for r in table]==sorted((m[2] for m in members),reverse=True)
        for person,rank,label,points in table:
            _,name,score = next(m for m in members if m[0]==person)
            assert name in label and int(points)==score
            assert int(rank)==1+sum(m[2]>score for m in members)
        assert run("""document.body.scrollWidth<=innerWidth &&
                       $('guildList').scrollWidth<=$('guildList').clientWidth""")
        return len(table)

    before = run("[people.map(n=>[n.id,n.money,n.workPoints]),market,year,day]")
    counts = []
    for job in range(4):
        page.select_option("#guildJob", str(job))
        counts.append(verify(job))
    print("Adult rows by guild",counts)
    assert sum(counts)==run("people.filter(n=>n.age>=6).length")
    assert before==run("[people.map(n=>[n.id,n.money,n.workPoints]),market,year,day]")

    page.select_option("#guildJob", "0")
    run("""()=>{
        const others=people.filter(n=>!n.player && n.job===player.job);
        for(const [n,q] of [[others[0],5],[others[1],2],[player,5]]) {
          n.cargo=q;deliverGoods(n);
        }
        draw();
    }""")
    verify(0)
    assert [int(r) for r in page.locator("#guildRows tr td:first-child").all_text_contents()[:4]]==[1,1,3,4]
    assert run("player.money===115 && player.workPoints===5")
    assert "あなた 1位／5点" in page.locator("#guildSummary").inner_text()
    run("""()=>{
      const n=people.find(n=>!n.player && n.job===player.job && n.workPoints===5);
      n.cargo=1; deliverGoods(n); draw();
    }""")
    verify(0)
    assert "あなた 2位／5点" in page.locator("#guildSummary").inner_text()
    summary.tap()
    run("player.cargo=2; deliverGoods(player); draw()")
    summary.tap()
    page.wait_for_function("$('guildSummary').textContent.includes('あなた 1位／7点')")
    verify(0)
    assert not errors, errors
    browser.close()
    print("PASS")
