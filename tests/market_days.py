"""Observe five full days with the normal 20 ms simulation step, without rendering."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page()
    page.evaluate("window.requestAnimationFrame = () => 0")
    page.set_content((Path(__file__).resolve().parents[1] / "life-v12.html").read_text())
    page.evaluate("""()=>{
        window.snapshot = () => ({
            day, population: people.length, ...market,
            total: people.reduce((sum,n)=>sum+n.money,market.fund),
            points: people.reduce((sum,n)=>sum+n.workPoints,0)
        });
    }""")
    start = page.evaluate("snapshot()")
    for days in range(1, 6):
        state = page.evaluate("""()=>{
            for(let i=0;i<30000;i++) advance(.02);
            // Roundoff can leave the clock a fraction of a tick before midnight.
            if(Math.abs(sim - Math.round(sim/600)*600)<1e-6 && sim%600>599) advance(.02);
            return snapshot();
        }""")
        print(days, state, flush=True)
        assert state["day"] == start["day"] + days
        assert state["population"] == 240 and state["total"] == start["total"]
        assert state["points"] == sum(state["delivered"])
        for i, quantity in enumerate(state["stock"]):
            assert quantity >= 0
            assert quantity == start["stock"][i]+state["delivered"][i]-state["sold"][i]
    browser.close()
