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
      for(const id of ['NWH1','NWH2','NWH3','NWH4','NWR','C0','NWW','F1']){
        const z=lookup(id),fs=MAPS[z].facilities;
        visit(z); draw();
        const pixels=streetLayer.getContext('2d').getImageData(0,0,MW,MH).data;
        const gate=code=>gatePoint(z,lookup(code));
        const branches=()=>{
          const gates=links[z];
          const [x,y]=roadsideWell(z).drink;
          const water=[x-28,x,x+28].map(u=>[u,y]);
          return [-1,-.8,0,.8,1].flatMap(fraction=>{
            const lanes=gates.map(to=>{
              const [u,v]=gatePoint(z,to),offset=fraction*gateHalf(z,to);
              return v===20||v===MH-20?[u+offset,v]:[u,v+offset];
            });
            const near=id==='C0'&&fraction===0?water.flatMap(([a,b])=>[[a-3,b-2],[a+3,b+2]]):[];
            return lanes.flatMap((start,i)=>[...lanes.slice(i+1),...water,...near].map(end=>[start,end]));
          });
        };
        const residential=()=>{
          const doors=fs.filter(f=>f.type==='建物').map(point);
          const [x,y]=roadsideWell(z).drink;
          const water=[x-28,x,x+28].map(a=>[a,y]);
          const pairs=branches();
          for(const fraction of [-1,0,1]){
            const homes=doors.map(([a,b])=>[a+fraction*24,b]);
            const gates=links[z].map(to=>gateLane(z,to,people[61],fraction*gateHalf(z,to)));
            homes.forEach((start,i)=>{
              for(const end of [...homes.slice(i+1),...water,...gates])pairs.push([start,end]);
            });
          }
          return pairs;
        };
        const pairs=northHomes(id)?residential():
          (id==='NWR'||id==='C0')?branches():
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
          if(northHomes(id)){
            const [u,v]=end;
            if(u!==MW-20&&v!==20&&v!==MH-20){
              [player.x,player.y]=start;
              // Every tested trip is long enough to use the residential streets.
              if(JSON.stringify(playerFacilityPath(end))!==JSON.stringify(n.path))
                throw Error('tap route differs '+[start,end]);
            }
            if((start[0]===MW-20&&end[1]===1071&&end[0]>520)||
               (end[0]===MW-20&&start[1]===1071&&start[0]>520)){
              if(n.path.some(([a,b])=>a<700))throw Error('backtracking from east gate');
            }
          }
          let [x,y]=start,miss=null;
          for(const [a,b] of n.path){
            if(!clearSegment(x,y,a,b))throw Error('blocked '+id);
            const len=Math.max(1,Math.ceil(Math.hypot(a-x,b-y)/6));
            for(let j=0;j<len;j++){
              const u=Math.round(x+(a-x)*j/len),v=Math.round(y+(b-y)*j/len);
              if(id==='F1'&&v<=470)continue;
              if(!pixels[(v*MW+u)*4+3])miss??=[id,start,end,u,v];
            }
            x=a;y=b;
          }
          if(x!==end[0]||y!==end[1])throw Error('incomplete '+id);
          if(miss)misses.push(miss);
          routes++;
        }
      }
      return {routes,misses};
    }""")
    print(result)
    assert result=={'routes':3718,'misses':[]}
