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
        window.traffic = () => ({
            square: new Set(), school: new Set(), market: new Set(), visible: 0
        });
        window.snapshot = () => ({
            day, population: people.length, ...market,
            total: people.reduce((sum,n)=>sum+n.money,market.fund),
            points: people.reduce((sum,n)=>sum+n.workPoints,0)
        });
    }""")
    start = page.evaluate("snapshot()")
    for days in range(1, 6):
        state = page.evaluate("""()=>{
            const seen=window.traffic();
            for(let i=0;i<30000;i++){
                advance(.02);
                if(i%50)continue;
                let visible=false;
                for(const n of people){
                    if(n.player||n.inside)continue;
                    if(n.zone===0){
                        seen.square.add(n.id);
                        if(Math.abs(n.x-player.x)<200&&Math.abs(n.y-player.y)<290)visible=true;
                    }
                    if(n.zone===SCHOOL)seen.school.add(n.id);
                    if(n.zone===MARKET)seen.market.add(n.id);
                }
                if(visible)seen.visible++;
            }
            // Roundoff can leave the clock a fraction of a tick before midnight.
            if(Math.abs(sim - Math.round(sim/600)*600)<1e-6 && sim%600>599) advance(.02);
            return {...snapshot(),square:seen.square.size,school:seen.school.size,
                    marketVisitors:seen.market.size,visibleSeconds:seen.visible};
        }""")
        print(days, state, flush=True)
        assert state["day"] == start["day"] + days
        assert state["population"] == 240 and state["total"] == start["total"]
        assert state["points"] == sum(state["delivered"])
        for i, quantity in enumerate(state["stock"]):
            assert quantity >= 0
            assert quantity == start["stock"][i]+state["delivered"][i]-state["sold"][i]
    browser.close()
