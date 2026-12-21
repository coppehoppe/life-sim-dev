"""Compare selected NPC commute routes to the actual street canvas, both ways."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=which('chromium'))
    page=browser.new_page(viewport={'width':320,'height':568})
    html=(Path(__file__).resolve().parents[1]/'life-v12.html').read_text()
    page.route('**/life-v12.html*',lambda r:r.fulfill(content_type='text/html',body=html))
    page.goto('http://127.0.0.1/life-v12.html?art=town')
    page.wait_for_function('elapsed>0')
    result=page.evaluate("""()=>{
      running=false;
      let routes=0;
      const misses=[];
      for(const n of people.slice(1))n.inside=true;
      for(const id of ['NWH1','NWR','NWW','F1']){
        const z=lookup(id),fs=MAPS[z].facilities;
        visit(z); draw();
        const pixels=streetLayer.getContext('2d').getImageData(0,0,MW,MH).data;
        const gate=code=>gatePoint(z,lookup(code));
        const pairs=id==='NWH1'?fs.filter(f=>f.type==='建物').map(f=>[point(f),gate('NWR')]):
          id==='NWR'?[[gate('NWH1'),gate('NWW')]]:
          id==='NWW'?[[gate('NWR'),gate('F1')],[gate('F1'),point(fs[0])]]:
          farmSlots.map(slot=>[gate('NWW'),slot]);
        for(const pair of pairs)for(const reverse of [false,true]){
          const [start,end]=reverse?[...pair].reverse():pair;
          const n=people[61];
          Object.assign(n,{zone:z,x:start[0],y:start[1],waterTarget:end,
            targetZone:z,nextAction:'飲水',queued:false,inside:false});
          // A fixed destination avoids the allocator choosing a different free bed.
          route(n,nearest(...end));
          if(!n.path.length)throw Error('no route '+id);
          let [x,y]=start;
          for(const [a,b] of n.path){
            if(!clearSegment(x,y,a,b))throw Error('blocked '+id);
            const len=Math.max(1,Math.ceil(Math.hypot(a-x,b-y)/6));
            for(let j=0;j<len;j++){
              const u=Math.round(x+(a-x)*j/len),v=Math.round(y+(b-y)*j/len);
              if(id==='F1'&&v<=470)continue;
              if(!pixels[(v*MW+u)*4+3])misses.push([id,u,v]);
            }
            x=a;y=b;
          }
          if(x!==end[0]||y!==end[1])throw Error('incomplete '+id);
          routes++;
        }
      }
      return {routes,misses:misses.slice(0,10)};
    }""")
    print(result)
    assert result=={'routes':36,'misses':[]}
