"""Check inherited world data and basic rendering with Chromium and Playwright."""
import json
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
areas = json.loads((root / "design/areas-v2.json").read_text())
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page()
    page.evaluate("window.requestAnimationFrame=()=>0")
    page.set_content((root / "life-v12.html").read_text())
    run = page.evaluate
    assert run("""()=>homes.length===112 && homes.filter(h=>!h.members.length).length===16 &&
      new Set(homes.flatMap(h=>h.members)).size===240 &&
      people.every(n=>{
        const h=homes[n.houseId-1],s=people[n.spouseId];
        return h.zone===n.home && h.members.includes(n.id) &&
          (n.spouseId===null || (s.spouseId===n.id && h.members.includes(s.id))) &&
          (n.child ? n.age<6 && n.parentIds.length===2 &&
            n.parentIds.every(id=>h.members.includes(id)&&people[id].age>=n.age+6)
            : n.age>=6 && !!jobs[n.job] && !!battles[n.battle]);
      })""")
    assert run("""areas=>MAPS.length===60 && areas.every(a=>{
      const z=lookup(a.id),m=MAPS[z];
      if(!m||m.name!==a.name||a.facilities.length!==m.facilities.length)return false;
      const gates=links[z].map(to=>gatePoint(z,to));
      if(new Set(gates.map(String)).size!==gates.length)return false;
      if(!a.exits.every(e=>!e.placed||String(gatePoint(z,lookup(e.to)))===String([e.x,e.y])))return false;
      const well=roadsideWell(z);
      if(well&&!m.facilities.every((f,i)=>['id','x','y','w','h'].every(k=>a.facilities[i][k]===f[k])))return false;
      navZone=z;
      if(well&&!a.facilities.some(f=>['id','name','x','y','w','h'].every(k=>f[k]===well[k])))return false;
      const start=spawn(z);
      return wellsFor(z).length>0 && walkable(...start) &&
        MAPS.every((_,i)=>zonePath(z,i).length>0) &&
        links[z].every(i=>links[i].includes(z)&&safePath(...start,...gatePoint(z,i)).length) &&
        m.facilities.every(f=>safePath(...start,...point(f)).length);
    })""", areas)
    assert run("""()=>{
      navZone=area;
      for(let g of [0,1])for(let b of [0,1])for(let h of [0,1])
        for(let dir of ['up','down','left','right'])for(let phase=0;phase<3;phase++){
          c.clearRect(0,0,400,580);
          sprite({...player,g,b,h,dir,phase,x:200,y:300,hc:2,sc:1,path:[[0,0]],walking:true});
          if(c.getImageData(180,255,40,42).data.filter((v,i)=>i%4===3&&v>80).length<30)return false;
        }
      sim=elapsed=17999.99;advance(.02);draw();
      return day===1&&year===129;
    }""")
    # Directed route pairs from each spawn, gate, facility and water stop.
    paths = run("""()=>{
      let count=0;
      for(let i=0;i<MAPS.length;i++){
        navZone=i;
        const points=[spawn(i),...links[i].map(j=>gatePoint(i,j)),
                      ...MAPS[i].facilities.map(point),...wellsFor(i)];
        for(const [x,y] of points) for(const [a,b] of points){
          let u=x,v=y;
          const path=safePath(x,y,a,b);
          if(!path.length)throw Error('No path in '+MAPS[i].id);
          for(const [s,t] of path){
            if((u!==s && v!==t)||!clearSegment(u,v,s,t))
              throw Error('Invalid segment '+[i,u,v,s,t]);
            u=s;v=t;
          }
          if(u!==a||v!==b)throw Error('Wrong endpoint in '+MAPS[i].id);
          count++;
        }
      }
      navZone=area;
      return count;
    }""")
    print("Axis-aligned routes",paths)
    browser.close()
    print("PASS")
