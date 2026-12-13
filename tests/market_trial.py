"""Run with python tests/market_trial.py. Playwright intercepts the document locally."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1]/"life-v12.html").read_text()
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width":320,"height":568},is_mobile=True,has_touch=True)
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror",lambda err:errors.append(str(err)))
    page.route("**/life-v12.html*", lambda route: route.fulfill(content_type="text/html",body=html))
    run = page.evaluate

    def load(query):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        page.tap("#pause")
        assert run("!running && people.length===240 && people.every(n=>n.money===100)")
        assert run("[market.stock,market.prices,market.fund]")==[[160,100,90,160],[3,3,3,3],10000]

    # In the baseline, delivery pays in full even when the market is underfunded.
    for query in ("","?market=standard","?other=trial","?art=market"):
        load(query)
        assert run("""()=>{
          market.fund=2;
          player.cargo=4;
          const h=homes[player.houseId-1];
          const pay=deliverGoods(player);
          if(pay!==12||market.fund!==-10||player.money!==112||player.workPoints!==4||
            player.cargo!==0||h.cashIn!==12||market.stock[0]!==164)return false;
          market.stock.fill(200);
          buyMeal(player);
          return player.money===109&&market.fund===-7&&h.cashOut===3&&h.meals===1&&
            market.stock.join()==='199,200,200,200'&&market.sold.join()==='1,0,0,0';
        }"""),query
    print("Baseline mode PASS")

    load("?market=trial")
    # Check the remainder on both sides of every delivery threshold for each occupation.
    assert run("""()=>{
      const workers=[player,...[0,1,2,3].map(j=>adults.find(n=>n.job===j))];
      for(const n of workers)for(const fund of [0,1,2,3,4,5,6,8,9,11,12,13]){
        const j=n.job,h=homes[n.houseId-1],q=Math.min(4,Math.floor(fund/3));
        const stock=market.stock[j],delivered=market.delivered[j],cash=h.cashIn;
        Object.assign(n,{cargo:4,money:100,workPoints:0,retryDeliveryAt:0});
        market.fund=fund;
        if(deliverGoods(n)!==q*3||n.workPoints!==q||n.cargo!==4-q||
           n.money!==100+q*3||market.fund!==fund-q*3||market.stock[j]!==stock+q||
           market.delivered[j]!==delivered+q||h.cashIn!==cash+q*3)
           throw Error('Delivery '+[n.id,j,fund]);
        if(q<4&&n.retryDeliveryAt!==elapsed+60)throw Error('Missing retry delay');
      }
      const n=workers[1];
      Object.assign(n,{cargo:6,hunger:0,fatigue:0,stamina:100});
      market.fund=2;
      choose(n);
      if(n.nextAction==='納品')return false;
      deliverGoods(n);
      market.fund=100;
      elapsed=n.retryDeliveryAt-.01;
      choose(n);
      if(n.nextAction==='納品')return false;
      elapsed=n.retryDeliveryAt;
      choose(n);
      return n.nextAction==='納品' && n.cargo===6;
    }""")
    print("Player and NPC partial payments and retry PASS")

    load("?market=trial")
    # Verify household cash, the personal food buffer and per-item caps at actual meals.
    assert run("""()=>{
      const h=homes[player.houseId-1];
      for(const money of [18,20,21,23,24,26,27,30,31,47,48,100]){
        market.stock=[171,110,100,170];market.sold.fill(0);
        player.money=money;
        player.lastSupplyDay=null;
        const fund=market.fund,spent=h.cashOut,goods=h.supplies;
        const q=Math.min(9,Math.max(0,Math.floor((money-21)/3)));
        buyMeal(player);
        if(player.money!==money-3-q*3||market.fund!==fund+3+q*3||h.cashOut!==spent+3||
           h.supplies!==goods+q*3||market.sold.reduce((a,b)=>a+b)!==1+q||
           market.sold.some((s,j)=>s>(j===0?4:3)))throw Error('Allowance '+money);
        if(q&&(!h.log[0].includes('購入')||player.money<18))return false;
      }
      const goods=h.supplies;
      buyMeal(player);
      if(h.supplies!==goods)return false;
      day++;
      buyMeal(player);
      if(h.supplies!==goods+27)return false;
      // A single excess unit should be the only extra purchase.
      day++;player.money=100;market.stock=[160,101,90,158];
      buyMeal(player);
      return market.stock.join()==='159,100,90,158'&&h.supplies===goods+30;
    }""")

    load("?market=trial")
    assert run("""()=>{
      const n=children[0],h=homes[n.houseId-1],family=h.members.map(i=>people[i]);
      market.stock=[1,120,120,2];
      buyMeal(n);
      if(n.money!==97||market.stock[3]!==1||h.supplies!==0)return false;
      const payer=family.find(o=>!o.child);
      n.money=0;
      buyMeal(n);
      if(market.stock[0]!==0||payer.money!==97||h.cashOut!==6||
         !h.log[0].includes('家族負担'))return false;
      for(const o of family)o.money=0;
      buyMeal(n);
      if(market.aid!==1||market.stock[3]!==0||market.sold[3]!==2)return false;
      buyMeal(n);
      return market.aid===2&&h.meals===4&&h.cashOut===6&&h.supplies===0&&
             market.fund===10006&&market.stock.join()==='0,120,120,0';
    }""")
    assert not errors,errors
    print("Spending caps, meals, family support and reserves PASS")
    for query in ("","?art=market","?market=trial"):
        load(query)
        trial=query=="?market=trial"
        assert run("marketTrial")==trial
        page.tap("[data-view=routes]")
        page.locator("#marketLife").wait_for(state="visible")
        assert page.locator("#marketBadge").is_visible()==bool(query)
        assert ("買い物" in page.inner_text("#eat"))==trial
        page.tap("#walkMarket")
        assert run("player.targetZone===MARKET && player.path.length>0")
        assert run("""()=>{
          running=true;
          for(let i=0;i<4500&&player.zone!==MARKET;i++)advance(.02);
          running=false;draw();
          return player.zone===MARKET&&area===MARKET;
        }""")
        page.tap("[data-view=residents]")
        page.locator("details:has(#marketStatus)>summary").tap()
        assert page.locator("#trialNotice").is_visible()==trial
        assert page.locator("#marketTable").is_visible()
        assert run("productNames.every(p=>$('marketTable').textContent.includes(p))")
        assert run("document.body.scrollWidth<=innerWidth")
        assert run("marketArtEnabled")==bool(query)
        if query:
            page.tap("[data-view=home]")
            run("""()=>{
              for(const n of people)if(!n.player)n.inside=true;
              clearMove();draw();
            }""")
            for x,y in [(800,260),(245,1020),(775,1020)]:
                point=run("""([x,y])=>{
                  player.x=x;player.y=y+72;draw();
                  const r=cv.getBoundingClientRect();
                  return [r.left+(x-camX)*r.width/cv.width,r.top+(y-21-camY)*r.height/cv.height];
                }""",[x,y])
                page.touchscreen.tap(*point)
                assert run("([x,y])=>player.endpoint && Math.hypot(player.endpoint[0]-x,player.endpoint[1]-y-16)<2",[x,y])
                assert run("""([x,y])=>{
                   running=true;
                   for(let i=0;i<100&&player.path.length;i++)advance(.02);
                   running=false;draw();
                   return Math.hypot(player.x-x,player.y-y-16)<=5 && !player.inside;
                }""",[x,y])
        print("Market guide and ledger PASS",query or "normal")
    assert not errors,errors
    browser.close()
    print("PASS")
