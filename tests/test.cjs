const assert=require('node:assert/strict'),m=require('../source/metrics.js'),data=require('../data/sample.json'),{readFileSync}=require('node:fs'),{join}=require('node:path');
const csv=readFileSync(join(__dirname,'../data/armnet.csv'),'utf8');
const cfg={partial:false,wage:50,manual:35,rescue:60,reset:5,hourly:10};
const weights=Object.fromEntries(Object.keys(data.tasks).map(t=>[t,10]));
const metric=(d=data,w=weights,c=cfg)=>m.evaluate(d,w,c);
const check=(x,y)=>assert(Math.abs(x-y)<1e-8,[x,y].join(' vs '));
assert.deepEqual(m.parse(csv),m.parse(m.csv(data)));
assert.equal(data.rows.reduce((n,r)=>n+m.count(r),0),3118);
assert.equal(data.rows.filter(r=>r.variants>1).length,14);
let result=metric();check(result.best,(14+13+16+4+21+20+0+21+7+0+21+9+30*25/29)/360);
assert.equal(result.top[0].policy,'π0.5');check(result.best,.47739463601532545);
let demo=m.parse(csv);check(metric(demo).best,result.best);check(metric({...demo,rows:demo.rows.slice().reverse()}).best,result.best);
let pair=m.bestPair(result.comparison,weights);assert.equal(pair.first,"π0.5");assert.equal(pair.second,"Diffusion Policy");assert.equal(pair.count,1);check(pair.p,0.5607279693486589);
assert.deepEqual(pair.groups[1],['remove','door']);check(result.ideal,0.5795019157088123);
let single=t=>Object.fromEntries(Object.keys(weights).map(k=>[k,+(t===k)]));
assert.equal(metric(data,single("clip")).top.length,7);
assert.equal(metric(data,single("door")).top[0].policy,'Diffusion Policy');
assert.equal(metric(data,single("transfer")).top[0].policy,'π0.5');
check(metric(data,single("door")).best,22/30);check(metric(data,single("transfer")).best,25/29);
const header=csv.split('\n')[0]+"\n",minimal="Box,A,6,2,2,100\nBox,B,8,1,1,200\n";
let ex=m.parse(header+minimal);
const val=metric(ex,{Box:100});check(val.best,.8);
let a=val.comparison.find(r=>r.policy==='A');check(a.miss,40);check(a.sec,3900);check(a.base,50*3500/3600);check(a.ceiling,50*1100/3900);
check(metric(ex,{Box:100},{...cfg,partial:true}).best,.9);
check(metric(ex,{Box:100},{...cfg,hourly:a.ceiling}).comparison.find(r=>r.policy==='A').save,0);
check(metric(m.parse(header+minimal.replaceAll('Box','__proto__')),JSON.parse('{"__proto__":2}')).best,.8);
let interval=m.wilson(0,30);check(interval[0],0);assert.ok(interval[1]>.11&&interval[1]<.12);
for(const bad of ['','\n',minimal+minimal,minimal.replace('10','-10'),minimal.replace('2,2','-2,2'),minimal.replace('6,2,2','0,0,0'),minimal.replace('A','<tag>'),minimal.replace('A','=1+1'),minimal.replace('100','0'),minimal.substring(0,15),minimal.replace('Box,A','Two,A'),minimal.replace('6','6e9')]){
 assert.throws(()=>m.parse(header+bad))
}
assert.throws(()=>metric(data,single("missing")));
assert.throws(()=>metric(data,weights,{...cfg,manual:NaN}));
console.log('OK · counts / weighting / pair / ties / inputs / interval / break-even');
