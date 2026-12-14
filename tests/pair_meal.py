"""Run python tests/pair_meal.py with Playwright and Chromium. Supply a directory for screenshots."""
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

    tap=page.tap

    def load(query="?art=town"):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        tap("#pause")
        run("window.guest=nearestResident(people)")
        assert run("!running && guest.name.startsWith('リーナ') && !relation(player,guest)")

    def visible(*ids):
        for id in ids:
            assert run("""id=>{
              const node=$(id),r=node.getBoundingClientRect();
              return r.width>0 && r.height>0 && r.left>=0 && r.top>=0 &&
                r.right<=innerWidth && r.bottom<=innerHeight &&
                node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
            }""",id),id

    def offer():
        tap("#talk")
        assert run("conversation.open && conversationState.n===guest")
        visible("inviteWalk","conversationClose")
        tap("#inviteWalk")
        visible("toMeal","conversationClose")
        assert run("!outing && !relation(player,guest)")

    def advance(seconds):
        run("""s=>{
          running=true;
          for(let i=0;i<s*50;i++)advance(.02);
          running=false;draw();
        }""",seconds)

    def track():
        # Isolate each transaction while allowing other households to keep trading.
        run("""()=>{
          const original=buyMeal;
          window.receipts=[];
          buyMeal=n=>{
            if(n!==guest&&n!==player)return original(n);
            const h=homes[n.houseId-1];
            const total=items=>items.reduce((a,b)=>a+b,0);
            const ledger=()=>[n.money,h.cashOut,h.meals,market.fund,
                               total(market.stock),total(market.sold)];
            const before=ledger(),value=original(n);
            receipts.push([n.id,...ledger().map((x,i)=>x-before[i]),elapsed]);
            return value;
          };
        }""")

    def accept():
        offer()
        if output and run("area===0"):
            page.screenshot(path=output/f"{w}-offer.png")
        tap("#toMeal")
        assert run("!conversation.open && !running && outing?.n===guest && !outing.arrived")
        assert not run("receipts.length || guest.lastOuting")
        visible("endWalk","pause")
        assert run("relation(player,guest).meetings===1 && relation(player,guest).affinity===2")

    def travel():
        result=run("""()=>{
          const pair=[player,guest],distance=[0,0],zones=new Set([area]);
          running=true;
          for(let i=0;i<2500&&outing&&!outing.arrived;i++){
            const prev=pair.map(n=>[n.x,n.y,n.zone]);
            advance(.02);
            if(receipts.length&&!outing?.arrived)throw Error('Early payment');
            if(player.zone!==guest.zone||player.zone!==area)throw Error('Separated at gate');
            zones.add(area);
            pair.forEach((n,k)=>{
              const [x,y,z]=prev[k];
              if(z!==n.zone||outing?.arrived)return;
              const d=Math.hypot(n.x-x,n.y-y);
              distance[k]+=d;
              if(!walkable(n.x,n.y,n.zone)||d>10)
                throw Error('Invalid walk '+[n.id,n.zone,n.x,n.y,d]);
            });
          }
          running=false;draw();
          if(!outing?.arrived)throw Error('No arrival '+[player.zone,player.x,player.y,guest.x,guest.y,elapsed]);
          return [[...zones].map(z=>MAPS[z].id),distance,elapsed,receipts];
        }""")
        print(w,"Route, distance, time and receipts",result)
        assert result[0]==["C0","C1"] and min(result[1])>700
        assert run("player.action==='食事' && guest.action==='食事' && player.zone===MARKET")
        assert run("guest.lastOuting.place==='食堂' && guest.lastOuting.meeting===1")
        assert sorted(r[0] for r in result[3])==sorted(run("[player.id,guest.id]"))
        assert all(r[1:-1]==[-3,3,1,3,-1,1] and r[-1]==result[2] for r in result[3])
        visible("leaveMeal")
        assert run("$('mealRoom').open && $('mealRoom').scrollHeight<=$('mealRoom').clientHeight")
        if output:
            page.screenshot(path=output/f"{w}-meal.png")

    load("")
    tap("#talk")
    assert not page.is_visible("#toMeal") and not page.is_visible("#inviteWalk")
    tap("#conversationClose")
    print("Standard mode PASS")

    for w,h in [(320,568),(390,844)]:
        page.set_viewport_size({"width":w,"height":h})
        load()
        track()
        if w==390:
            run("player.hunger=guest.hunger=75")
        accept()
        travel()
        assert "いただきます" in page.inner_text("#mealLine")
        before=run("[player.hunger,guest.hunger]")
        advance(2)
        after=run("[player.hunger,guest.hunger]")
        assert all(abs(max(0,a-10)-b)<.2 for a,b in zip(before,after)),(before,after)
        if w==320:
            tap("#leaveMeal")
        else:
            advance(4)
            assert "スープ" in page.inner_text("#mealLine")
            advance(5.8)
            assert "ごちそうさま" in page.inner_text("#mealLine")
            assert run("outing?.arrived && $('mealRoom').open")
            advance(.4)
        assert run("""!outing && !$('mealRoom').open && !player.inside && !guest.inside &&
             player.action==='自由行動' && guest.action!=='食事' && receipts.length===2""")
        assert run("relation(player,guest).meetings===1 && relation(player,guest).affinity===2")
        assert run("walkable(player.x,player.y,area) && walkable(guest.x,guest.y,area)")
        assert run("startConversation(guest)")
        assert "食堂" in page.inner_text("#conversationReply")
        tap("#conversationClose")
        advance(20)
        assert run("!outing && guest.action!=='同行中'")
        print(w,"Meal, exit and memory PASS")

    load()
    track()
    accept()
    advance(1)
    tap("#endWalk")
    assert run("!outing && !receipts.length && !guest.lastOuting && !player.path.length && !guest.path.length")
    print("Cancellation PASS")

    load()
    track()
    accept()
    assert run("""()=>{
      running=true;
      for(let i=0;i<1800&&area!==MARKET;i++)advance(.02);
      running=false;draw();
      return area===MARKET && outing && !outing.arrived && guest.zone===area;
    }""")
    tap("#endWalk")
    assert run("!outing && !receipts.length && !guest.lastOuting && player.money===100 && guest.money===100")
    print("Cancellation in market PASS")

    # Start in the market and let the existing public meal reserve feed the pair.
    load()
    track()
    run("""()=>{
      visit(MARKET);
      Object.assign(player,{x:747,y:1120});
      Object.assign(guest,{zone:MARKET,x:803,y:1120});
      market.stock[0]=market.stock[3]=0;
      draw();
    }""")
    accept()
    advance(3)
    assert run("outing?.arrived && player.inside && guest.inside && receipts.length===2")
    assert run("receipts.every(row=>row.slice(1,-1).join()==='0,0,1,0,0,0')")
    assert page.inner_text("#mealBill").count("備蓄")==2
    run("""()=>{
      const shoppers=people.filter(n=>n!==player&&n!==guest);
      for(const p of [player,guest])
        Object.assign(shoppers.pop(),{zone:MARKET,inside:false,x:p.x,y:p.y});
    }""")
    page.keyboard.press("Escape")
    assert run("!outing && !$('mealRoom').open && receipts.length===2 && !player.inside && !guest.inside")
    assert run("""[player,guest].every(p=>people.every(o=>o===p||o.zone!==MARKET||o.inside||
                       Math.hypot(p.x-o.x,p.y-o.y)>=16))""")
    print("Local invitation, food reserve and Escape PASS")

    load()
    track()
    for patch in ("guest.action='仕事'","guest.action='交流';guest.fatigue=90",
                  "guest.fatigue=5;elapsed=sim=450"):
        run(patch)
        offer()
        tap("#toMeal")
        assert run("!outing && conversation.open && !relation(player,guest) && !receipts.length")
        tap("#conversationClose")
    print("Refusals PASS")
    assert not errors,errors
    browser.close()
    print("PASS")
