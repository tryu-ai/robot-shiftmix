'use strict';
const Audit=(()=>{
// A rate is [numerator,denominator]. All decisions are evaluated with integers.
const F=(n,d=1)=>{let x=BigInt(n),y=BigInt(d);if(y<=0n)throw Error('bad denominator');
 let a=x<0n?-x:x,b=y;while(b){[a,b]=[b,a%b]}return [x/a,y/a]};
const add=([a,b],[c,d])=>F(a*d+b*c,b*d),diff=([a,b],[c,d])=>F(a*d-b*c,b*d);
const mul=([a,b],[c,d])=>F(a*c,b*d),cmp=([a,b],[c,d])=>a*d>=b*c;
const percent=(q,d=2)=>{if(q===null)return '—';let [a,b]=q;const k=10n**BigInt(d);
 const z=((a<0n?-a:a)*200n*k+b)/(2n*b);return (a<0n&&z>0n?'−':'')+(z/k).toString()+(d?'.'+(z%k).toString().padStart(d,'0'):'')};
const same=(q,r)=>q[0]===r[0]&&q[1]===r[1];
const header='task,weight,base_pass,base_fail,base_unknown,new_pass,new_fail,new_unknown';
const specimen=header+'\n1,1,36,14,0,40,10,0\n2,1,36,14,0,40,10,0\n';
const incomplete=header+'\n1,1,36,14,0,40,10,0\n2,1,36,14,0,39,9,2\n';
function parse(raw){
 if(typeof raw!=='string'||raw.length>80000)return {error:'size'};
 const s=raw.replace(/^\uFEFF/,'').replaceAll('\r\n','\n').replace(/\n$/,'').split('\n');
 if(s.shift()!==header)return {error:'header'};
 if(s.length<1||s.length>300)return {error:'size'};
 const seen=new Set(),rows=[];
 for(let i=0;i<s.length;i++){
  const line=i+2,v=s[i].split(',');
  if(v.length!==8||v.some(x=>!/^(?:0|[1-9]\d{0,5}|1000000)$/.test(x)))return {error:'fields',line};
  const a=v.map(Number);
  if(!a[0]||!a[1]||seen.has(a[0]))return {error:'id',line};
  if(a[2]+a[3]+a[4]===0||a[5]+a[6]+a[7]===0)return {error:'missing',line};
  seen.add(a[0]);rows.push(a);
 }
 return {rows}
}
function rates(rows,which){
 if(!rows.length||!['weighted','equal','pooled'].includes(which))throw Error('empty table or invalid aggregation');
 const side=index=>{
  let w=0,lo=F(0),hi=F(0),valid=0,unknown=0;
  for(const r of rows){
   const seen=r[index]+r[index+1],u=r[index+2],n=seen+u;
   if(!n||!r[1])throw Error('no denominator');
   const weight=which==='pooled'?n:which==='equal'?1:r[1];
   w+=weight;valid+=seen;unknown+=u;
   lo=add(lo,F(r[index]*weight,n));hi=add(hi,F((r[index]+u)*weight,n));
  }
  return {lo:mul(lo,F(1,w)),hi:mul(hi,F(1,w)),valid,unknown}
 };
 return {a:side(2),b:side(5)};
}
function threshold(x){
 if(typeof x!=='string'||!/^(?:0|[1-9]\d?|100)(?:\.\d\d?)?$/.test(x))return null;
 const [whole,part='']=x.split('.'),v=Number(whole)*100+Number(part.padEnd(2,'0'));
 return v>10000?null:F(v,10000);
}
function relative(b,a){return a[0]===0n?null:mul(diff(b,a),[a[1],a[0]])}
function rule(rates,unit,increase,floor){
 const {a,b}=rates;
 if(!['relative','points'].includes(unit)||!increase||!floor)throw Error('Incomplete rule');
 const rel=unit==='relative';
 const required=a=>rel?mul(a,add(F(1),increase)):add(a,increase);
 const needMin=required(a.lo),needMax=required(a.hi);
 const lower=rel?relative(b.lo,a.hi):diff(b.lo,a.hi);
 const upper=rel?relative(b.hi,a.lo):diff(b.hi,a.lo);
 const worst=cmp(b.lo,needMax)&&cmp(b.lo,floor);
 const best=cmp(b.hi,needMin)&&cmp(b.hi,floor);
 const status=rel&&!a.lo[0]?'undefined':worst?'met':!best?'miss':'uncertain';
 return {lower,upper,needMin,needMax,status}
}
function evaluate(rows,method,inc,floor,minimum,count){
 const v=rates(rows,method);
 const lacking=rows.filter(r=>r[2]+r[3]<minimum||r[5]+r[6]<minimum);
 const unknown=v.a.unknown+v.b.unknown;
 const coverage=count!==rows.length;
 const hold=coverage||lacking.length>0||unknown>0;
 const relative=rule(v,'relative',inc,floor),points=rule(v,'points',inc,floor);
 return {v,relative,points,lacking,unknown,coverage,hold}
}
return {F,add,diff,mul,cmp,same,percent,parse,threshold,evaluate,rule,rates,relative,header,specimen,incomplete};
})();
if(typeof module!=='undefined')module.exports=Audit;
