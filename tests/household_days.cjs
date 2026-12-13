// node tests/household_days.cjs [days] [--standard]
// Run the actual inline script except image loading and animation startup.
// The idle protagonist stays in the economy, but is excluded from NPC counts.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const days = Number(process.argv.slice(2).find(a=>a!=='--standard') || 10);
assert(Number.isInteger(days) && days>0);
const trial = !process.argv.includes('--standard');
const html = fs.readFileSync(path.join(__dirname,'../life-v12.html'),'utf8');
const script = html.split('<script>')[1].split('Promise.all(Object.entries(assets)')[0];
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
const game = new Function('document','Option','ResizeObserver','location',script+`
return {market,people,homes,marketTrial,advance,
  observe(meal,rest){
    const originalMeal=buyMeal,originalArrival=arrive;
    buyMeal=n=>{
      const aid=market.aid, money=n.money;
      const result=originalMeal(n);
      meal(n,market.aid>aid,n.money===money);
      return result;
    };
    arrive=(n,adjacent)=>{
      originalArrival(n,adjacent);
      if(n.action==='休息'&&n.zone===n.home&&n.inside)rest(n);
    };
  }
};`)(document,class {},class {observe(){}},{search:trial?'?market=trial':''});
const {market,people,homes}=game;
assert.equal(game.marketTrial,trial);
const sum=values=>values.reduce((a,b)=>a+b,0);
const npcs=people.filter(n=>!n.player);
const inhabited=homes.filter(h=>h.members.length);
const balance=h=>sum(h.members.map(id=>people[id].money));
const initialStock=market.stock.slice(),initialMoney=inhabited.map(balance);
const initialTotal=market.fund+sum(initialMoney);
const everFed=new Set(),everRested=new Set();
let fed,rested,meals,family,assistance;
game.observe((n,aided,uncharged)=>{
  fed.add(n.id);everFed.add(n.id);meals++;
  if(aided)assistance++;
  else if(uncharged)family++;
},n=>{rested.add(n.id);everRested.add(n.id)});
const started=Date.now();
for(let i=1;i<=days;i++){
  fed=new Set();rested=new Set();meals=family=assistance=0;
  const before=sum(inhabited.map(h=>h.meals)),aidBefore=market.aid;
  // Fixed-length 600 s windows avoid adding or dropping ticks at midnight.
  for(let step=0;step<30000;step++)game.advance(.02);
  const cash=inhabited.map(balance);
  const sorted=npcs.map(n=>n.money).sort((a,b)=>a-b);
  assert.equal(people.length,240);
  assert.equal(npcs.length,239);
  assert.equal(market.fund+sum(cash),initialTotal);
  assert.equal(sum(inhabited.map(h=>h.meals))-before,meals);
  assert.equal(market.aid-aidBefore,assistance);
  assert.equal(sum(market.delivered),sum(people.map(n=>n.workPoints)));
  assert(sorted[0]>=0 && (!trial||market.fund>=0));
  market.stock.forEach((s,j)=>assert(s>=0 && s===initialStock[j]+market.delivered[j]-market.sold[j]));
  inhabited.forEach((h,j)=>assert.equal(cash[j],initialMoney[j]+h.cashIn-h.cashOut-h.supplies));
  console.log(JSON.stringify({
    trial,days:i,seconds:Math.round((Date.now()-started)/1000),fund:market.fund,
    stock:market.stock,meals,fed:fed.size,family,assistance,rested:rested.size,
    neverFed:npcs.length-everFed.size,neverRested:npcs.length-everRested.size,
    belowOneMeal:sorted.filter(v=>v<3).length,belowSixMeals:sorted.filter(v=>v<18).length,
    poorHomes:cash.filter(v=>v<3).length,perNpc:[sorted[0],sorted[119],sorted[238]],
    income:sum(inhabited.map(h=>h.cashIn)),food:sum(inhabited.map(h=>h.cashOut)),
    supplies:sum(inhabited.map(h=>h.supplies))
  }));
}
