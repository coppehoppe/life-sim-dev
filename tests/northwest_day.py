"""Observe an unforced workday with the full population active."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which('chromium'))
    page = browser.new_page(viewport={'width':390,'height':844})
    html = (Path(__file__).resolve().parents[1]/'life-v12.html').read_text()
    page.route('**/life-v12.html*',lambda r:r.fulfill(content_type='text/html',body=html))
    page.goto('http://127.0.0.1/life-v12.html?art=town')
    page.wait_for_function('elapsed>0')
    data = page.evaluate("""()=>{
      const worked=new Set(),fields=new Set(),drank=new Set();
      let peak=0,duplicates=0,waterDuplicates=0;
      const streets=new Map(),trips=new Map(),misses=[];
      let samples=0,passing=0,homeSamples=0,homePassing=0,secondSamples=0,secondPassing=0,thirdSamples=0,thirdPassing=0,fourthSamples=0,fourthPassing=0;
      for(const code of ['NWR','C0','NWH1','NWH2','NWH3','NWH4']){
        const z=lookup(code);
        drawStreets(z);
        streets.set(z,streetLayer.getContext('2d').getImageData(0,0,MW,MH).data);
      }
      const originalRoute=route;
      route=function(n,k){
        originalRoute(n,k);
        trips.delete(n);
        if(!n.player&&northHomes(MAPS[n.zone].id)&&n.endpoint){
          const entry=n.y===20||n.x===MW-20||n.y===MH-20;
          const front=MAPS[n.zone].facilities.some(f=>{
            if(!f.block)return false;
            const [x,y]=point(f);
            return Math.abs(n.x-x)<=34&&Math.abs(n.y-y)<=6;
          });
          if(entry||front)trips.set(n,n.zone);
        }
        if(!n.player&&streets.has(n.zone)&&n.targetZone!=null&&n.targetZone!==n.zone&&n.endpoint&&
           (n.x===20||n.y===20||n.x===MW-20||n.y===MH-20))trips.set(n,n.zone);
      };
      running=true;
      for(let i=0;i<12000;i++){
        advance(.05);
        if(i%10)continue;
        const jobs=new Set(),water=new Set();
        for(const n of people){
          if(n.player||n.inside||n.queued)continue;
          if(n.walking&&trips.get(n)===n.zone){
            samples++;
            const x=Math.round(n.x),y=Math.round(n.y);
            const near=people.some(o=>o!==n&&!o.inside&&o.zone===n.zone&&Math.hypot(n.x-o.x,n.y-o.y)<35);
            if(near)passing++;
            if(MAPS[n.zone].id==='NWH1'){
              homeSamples++;
              if(near)homePassing++;
            }
            if(MAPS[n.zone].id==='NWH2'){
              secondSamples++;
              if(near)secondPassing++;
            }
            if(MAPS[n.zone].id==='NWH4'){
              fourthSamples++;
              if(near)fourthPassing++;
            }
            if(MAPS[n.zone].id==='NWH3'){
              thirdSamples++;
              if(near)thirdPassing++;
            }
            if(!streets.get(n.zone)[(y*MW+x)*4+3]&&misses.length<10)
              misses.push([MAPS[n.zone].id,n.id,x,y,n.path[0]]);
          }
          if(n.zone===FARM&&n.action==='仕事'){
            worked.add(n.id);
            fields.add(facility(n).name);
            if(jobs.has(String(n.farmSpot)))duplicates++;
            jobs.add(String(n.farmSpot));
          }
          if(n.action==='飲水'&&roadsideBasin(n.zone)){
            drank.add(n.id);
            const key=[n.zone,Math.round(n.x/10),Math.round(n.y/10)].join();
            if(water.has(key))waterDuplicates++;
            water.add(key);
          }
        }
        peak=Math.max(peak,jobs.size);
      }
      running=false;
      return {samples,passing,homeSamples,homePassing,secondSamples,secondPassing,thirdSamples,thirdPassing,fourthSamples,fourthPassing,misses,workers:worked.size,fields:[...fields],peak,duplicates,drank:drank.size,waterDuplicates};
    }""")
    print(data)
    assert data['workers'] and len(data['fields'])==2 and data['peak']>=2
    assert not data['duplicates'] and not data['waterDuplicates']
    assert data['fourthSamples'] and data['thirdSamples'] and data['secondSamples'] and data['homePassing'] and data['passing'] and not data['misses'],data
