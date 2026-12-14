// node tests/square_days.cjs [baseline|short|long] — 3 days in the watercolor plaza, idle hero.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname,'../life-v12.html'),'utf8');
let script = html.split('<script>')[1].split('Promise.all(Object.entries(assets)')[0];
assert(!script.includes('</script>') && script.includes('function advance('));
const elements = new Map();
function element(id){
  if(!elements.has(id))elements.set(id,{
    open:false,tBodies:[{insertRow:()=>({insertCell:()=>({})})}],style:{},dataset:{},clientWidth:400,clientHeight:580,
    getContext(){return {}},add(){},addEventListener(){},append(){},
    classList:{toggle(){},add(){},remove(){}}
  });
  return elements.get(id);
}
const document = {getElementById:element,querySelector:element,createElement:element};
const variant=process.argv[2]||'current';
if(variant!=='current'){
  const lengths={baseline:3,short:10,long:14};
  assert(Object.hasOwn(lengths,variant)&&script.includes('linger?12:3'));
  script=script.replace('linger?12:3','linger?'+lengths[variant]+':3');
}
const results=new Function('document','Option','ResizeObserver','location','window',script+`
const days=Array.from({length:3},()=>({work:new Set(),school:new Set(),maxOutside:0,calls:0,offers:0,bench:0,fountain:0,met:0,missed:0,repeat:0,chatAgain:0}));
let d;
const originalEnd=endMeeting,originalChat=chatPair;
endMeeting=ok=>{
  if(ok)d.met++;else d.missed++;
  originalEnd(ok);
};
chatPair=(a,b)=>{
  const memory=relation(a,b)?.lastMeeting;
  const ok=originalChat(a,b);
  if(ok&&memory)d.chatAgain++;
  return ok;
};
for(let i=0;i<90000;i++){
  d=days[Math.floor(i/30000)];
  const prior=meeting;
  advance(.02);
  if(meeting&&!prior&&relation(meeting.a,meeting.b)?.lastMeeting)d.repeat++;
  const local=people.filter(n=>n.zone===0&&!n.inside);
  const prev=caller;
  updateCaller(local);
  if(caller&&caller!==prev){
    d.calls++;
    if(offeredPlace)d.offers++;
    if(offeredPlace==='ベンチ')d.bench++;
    if(offeredPlace==='噴水')d.fountain++;
  }
  if(i%50!==0)continue;
  d.maxOutside=Math.max(d.maxOutside,local.length);
  for(const n of people){
    if(n.action==='仕事')d.work.add(n.id);
    if(n.schoolDay===Math.floor(i/30000))d.school.add(n.id);
  }
}
return days.map(d=>({...d,work:d.work.size,school:d.school.size}));
`)(document,class {},class {observe(){}},{search:'?art=town'},{scrollY:0});
console.log(variant,JSON.stringify(results));
if(variant==='current'){
  // A stationary hero can hear a resident on each day, including after the opening.
  assert(results.every(d=>d.calls>0));
  assert(results.some(d=>d.calls&&d.offers));
  assert(results.some(d=>d.bench>0)&&results.some(d=>d.fountain>0));
  assert(results.every(d=>d.work>=160&&d.school===60&&d.missed===0));
  assert(results.some(d=>d.repeat>0));
  assert(results.slice(1).every(d=>d.met>=2));
}
