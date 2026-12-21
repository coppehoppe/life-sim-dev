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
      running=true;
      for(let i=0;i<12000;i++){
        advance(.05);
        if(i%10)continue;
        const jobs=new Set(),water=new Set();
        for(const n of people){
          if(n.player||n.inside||n.queued)continue;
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
      return {workers:worked.size,fields:[...fields],peak,duplicates,drank:drank.size,waterDuplicates};
    }""")
    print(data)
    assert data['workers'] and len(data['fields'])==2 and data['peak']>=2
    assert not data['duplicates'] and not data['waterDuplicates']
