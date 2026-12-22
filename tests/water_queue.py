"""Exercise shared NPC and player drinking places, interruptions and capacity."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(viewport={"width": 320, "height": 568})
    html = (Path(__file__).resolve().parents[1]/'life-v12.html').read_text()
    page.route('**/life-v12.html*', lambda route: route.fulfill(content_type='text/html',body=html))
    page.goto('http://127.0.0.1/life-v12.html?art=town')
    page.wait_for_function("elapsed>0")
    page.evaluate("window.sounds=[];playKingdomEffect=k=>sounds.push(k)")
    for code in ['C0','NWH1','NWH2','NWH3','NWH4','NWR','NWW','F1']:
        assert page.evaluate("""id=>{
          running=false;
          const z=lookup(id);
          visit(z);sounds.length=0;
          const [x,y]=roadsideWell(z).drink;
          for(const n of people)if(n!==player)Object.assign(n,{inside:true,nextAction:null});
          player.x=x;player.y=y+90;
          const group=people.filter(n=>n!==player).slice(0,4);
          for(const n of group){
            Object.assign(n,{x,y:y+60,zone:z,inside:false,queued:false,path:[],action:'仕事',stamina:25});
            choose(n);
          }
          const slots=group.slice(0,3).map(n=>n.waterTarget);
          if(new Set(slots.map(String)).size!==3||group[3].action!=='休憩')return false;
          $('drink').click();
          if(player.nextAction==='飲水'||!waitingWater)return false;
          clearMove();
          if(waitingWater)return false;
          $('drink').click();
          group[1].nextAction=null;
          elapsed+=.5;checkWaterQueue();
          if(waitingWater)return false;
          if(String(player.endpoint)!==String(slots[1]))return false;
          clearMove();
          choose(group[3]);
          if(String(group[3].waterTarget)!==String(slots[1]))return false;
          const n=group[0];
          [n.x,n.y]=slots[0];n.path=[];arrive(n);
          if(n.action!=='飲水'||waterSpot(player))return false;
          n.y+=60;n.action='散策';
          if(String(waterSpot(player))!==String(slots[0])||sounds.length)return false;
          $('drink').click();
          if(sounds.length)return false;
          [player.x,player.y]=player.endpoint;player.path=[];arrive(player);
          return sounds.join()==='water';
        }""",code), code
    print('PASS 8 districts, capacity, cancellation and reuse')
