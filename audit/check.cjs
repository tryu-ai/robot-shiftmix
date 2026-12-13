'use strict';
const A=require('node:assert/strict'),C=require('./rules.js'),read=f=>require('node:fs').readFileSync(require('node:path').join(__dirname,f),'utf8');
const fixture=JSON.parse(read('index.html').match(/const FIXTURE=(.*);\n/)[1]);
const rows=read('pairs.csv').trim().split('\n').map(line=>line.split(','));
const cols=rows.shift(),zero=C.F(0);
const toFraction=s=>C.F(...s.split('/'));
let comparisons=0;
for(const line of rows){
 const r=Object.fromEntries(cols.map((c,i)=>[c,line[i]]));
 const table=Object.keys(fixture.counts[r.base]).map((name,i)=>{
  const arm=who=>{
   const [c,p,f]=fixture.counts[who][name];return [c+Number(r.partial)*p,f+(1-Number(r.partial))*p,0]
  };return [i+1,1,...arm(r.base),...arm(r.candidate)];
 });
 for(const method of ['equal','pooled'])for(const target of ['5','10']){
  const v=C.evaluate(table,method,C.threshold(target),zero,1,12),k=method==='equal'?'equal':'pool';
  A.equal(v.hold,false);
  A.deepEqual(v.v.a.lo,toFraction(r[k+'_base']));
  A.deepEqual(v.v.b.lo,toFraction(r[k+'_candidate']));
  for(const unit of ['relative','points']){
   const actual=({yes:'met',no:'miss',undefined:'undefined'})[r[k+'_'+target+'_'+unit]];
   A.equal(v[unit].status,actual);comparisons++
  }
 }
}
A.equal(comparisons,672);
const trial=csv=>C.parse(csv).rows;
const judge=(s,n=1,m=2)=>C.evaluate(trial(s),'weighted',C.threshold('10'),C.threshold('80'),n,m);
const a=judge(C.specimen,50,2),b=judge(C.incomplete,50,2);
A.equal(a.hold,false);A.equal(a.relative.status,'met');A.equal(a.points.status,'miss');
A.equal(b.relative.status,'uncertain');A.equal(b.points.status,'miss');A.equal(b.unknown,2);A.equal(b.lacking.length,1);
A.deepEqual([b.v.b.lo,b.v.b.hi],[C.F(79,100),C.F(81,100)]);
A.equal(judge(C.specimen,50,3).hold,true);
A.equal(judge(C.specimen,51,2).hold,true);
for(const invalid of ['',' 10','10.000','NaN','10.','100.01','1e2','-1','+1','0x10','１０','101'])A.equal(C.threshold(invalid),null);
for(const [key,txt] of [['size',''],['fields','=11,1,2,5,0,4,2,0'],['fields','1,10,2,3,0,4,20,1,4'],['fields','1,10,2,3,0,4,20,'],['fields','1,1,2,4,0,-1,4,0'],['fields','1,1,2,4,1,1000001,3,0'],['fields','1,10,2.1,3,0,4,20,1'],['id','0,1,3,4,0,5,2,0'],['id','1,0,2,5,0,4,2,0'],['id','1,1,2,5,0,4,2,0\n1,1,1,1,0,1,1,0'],['missing','1,1,2,5,0,0,0,0'],['missing','1,1,0,0,0,2,3,0']]){
 A.equal(C.parse(C.header+'\n'+txt).error,key)
}
A.equal(C.parse(' '.repeat(80001)).error,'size');
A.equal(C.parse('name,invalid').error,'header');
A.deepEqual(trial('\ufeff'+C.incomplete.replaceAll('\n','\r\n')),trial(C.incomplete));
A.equal(judge(C.header+'\n1,1,0,5,0,2,3,0',1,1).relative.status,'undefined');
const near=C.evaluate([[1,1,7,3,0,799999,200001,0]],'equal',C.threshold('10'),zero,1,1);
A.equal(C.percent(near.v.b.lo),'80.00');A.equal(near.points.status,'miss');
A.equal(C.evaluate([[1,1,7,3,0,8,2,0]],'equal',C.threshold('10'),zero,1,1).points.status,'met');
A.equal(C.evaluate([[1,1,50,50,0,55,45,0]],'equal',C.threshold('10'),zero,1,1).relative.status,'met');
// Independent exhaustive completion of unknowns, small integer tasks.
let checked=0;
for(let w=1;w<=3;w++)for(let u=0;u<=3;u++)for(let v=0;v<=3;v++)for(let task=1;task<=7;task++)
for(const method of ['weighted','equal','pooled']){
 const cnts=[[1,w,task,8-task,u,3,4,v],[2,1,2,4,1,5,3,1]];
 const z=C.evaluate(cnts,method,C.F(1,10),C.F(1,2),1,2);
 A.equal(z.hold,true);
 const truth=[[],[]];
 for(let x=0;x<=u;x++)for(let y=0;y<=v;y++)for(let p=0;p<=1;p++)for(let q=0;q<=1;q++){
  const f=method==='weighted'?w:1;
  function numerator(n1,d1,n2,d2){
   return method==='pooled'?[n1+n2,d1+d2]:[n1*f*d2+n2*d1,(1+f)*d1*d2];
  }
  const [n,d]=numerator(task+x,8+u,2+p,7),[m,e]=numerator(3+y,7+v,5+q,9);
  truth[0].push(2*m>=e&&10*m*d>=11*n*e);
  truth[1].push(2*m>=e&&10*(m*d-n*e)>=d*e)
 }
 for(const [i,k] of ['relative','points'].entries()){
  const exp=truth[i].every(Boolean)?'met':truth[i].some(Boolean)?'uncertain':'miss';
  A.equal(z[k].status,exp);checked++
 }
}
const max=Array.from({length:300},(_,i)=>[i+1,1000000,999990,3+i,1,999999,2*i+1,0].join(','));
const stress=judge(C.header+'\n'+max.join('\n'),1,300);
A.equal(C.parse(C.header+'\n'+[...max,max[0]].join('\n')).error,'size');
A.equal(stress.unknown,300);
A.ok(Number.isFinite(Number(C.percent(stress.v.a.lo))));
console.log('Exact comparison checks',comparisons,'independently enumerated verdicts',checked,'CSV, ties and 300 task stress passed.');
