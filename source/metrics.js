"use strict";
// Rates are reweighted by workload, never by the number of benchmark repeats.
const SM = (()=>{
const header="task,policy,clean,partial,failed,total_seconds";
const keys=["clean","partial","failed"];
const sum=a=>a.reduce((x,y)=>x+y,0);
const count=r=>sum(keys.map(k=>r[k]));
function parse(text){
 if(typeof text!=="string"||text.length>350000)throw new Error("size");
 const lines=text.replace(/^\uFEFF/,"").trim().split(/\r\n|\r|\n/);
 if(lines.shift()!==header||!lines.length)throw new Error("header");
 const seen=new Set(),tasks=new Set(),policies=new Set();
 const rows=lines.map((line,i)=>{
  const fail=()=>{throw new Error("row "+(i+2))};
  const fields=line.split(",").map(s=>s.trim());
  const [task,policy,...nums]=fields;
  if(fields.length!==6||[task,policy].some(s=>!s||s.length>48||/^[=+@-]|[\u0000-\u001f"<>\u007f\u202a-\u202e\u2066-\u2069]/u.test(s)))fail();
  const key=JSON.stringify([task,policy]);
  if(seen.has(key))fail();seen.add(key);tasks.add(task);policies.add(policy);
  if(nums.some((s,i)=>!(i===3?/^\d{1,11}(\.\d{1,4})?$/:/^\d{1,7}$/).test(s)))fail();
  const [clean,partial,failed,total_seconds]=nums.map(Number);
  if(clean+partial+failed<1||total_seconds<=0)fail();
  return {task,policy,clean,partial,failed,total_seconds,variants:0};
 });
 if(policies.size<2||policies.size>16||tasks.size>32||tasks.size*policies.size!==rows.length)throw new Error("grid");
 return {tasks:Object.fromEntries([...tasks].map(t=>[t,[t,t]])),rows};
}
function csv(d){return [header,...d.rows.map(r=>[r.task,r.policy,r.clean,r.partial,r.failed,r.total_seconds].join(","))].join("\n")+"\n"}
function wilson(x,n){
 if(!(n>0&&x>=0&&x<=n))throw Error("count");
 const p=x/n,z=1.959963985,den=1+z*z/n;
 const half=z/den*Math.sqrt(p*(1-p)/n+z*z/(4*n*n)),mid=(p+z*z/(2*n))/den;
 return [Math.max(0,mid-half),Math.min(1,mid+half)];
}
function cell(r,credit=false){
 const n=count(r),accepted=r.clean+(credit?r.partial:0);
 return {...r,n,accepted,p:accepted/n,t:r.total_seconds/n,range:wilson(accepted,n)};
}
function evaluate(data,weights,cfg){
 const {partial,wage,manual,rescue,reset,hourly}=cfg;
 const rows=data.rows.map(r=>cell(r,partial));
 const policies=[...new Set(rows.map(r=>r.policy))];
 const tasks=Object.keys(data.tasks),N=sum(tasks.map(t=>weights[t]));
 if(!Number.isFinite(N)||N<=0||tasks.some(t=>!Number.isInteger(weights[t])||weights[t]<0))throw Error("workload");
 if([wage,manual,rescue,reset,hourly].some(x=>!Number.isFinite(x)||x<0))throw Error("inputs");
 const comparison=policies.map(policy=>{
  const entries=rows.filter(r=>r.policy===policy);
  const take=f=>sum(entries.map(r=>f(r)*weights[r.task]));
  const accepted=take(r=>r.p),miss=Math.max(0,N-accepted),human=miss*rescue,sec=take(r=>r.t)+N*reset+human;
  const base=wage*manual*N/3600,backup=human*wage/3600,rent=hourly*sec/3600;
  return {policy,entries,accepted,miss,N,p:accepted/N,sec,human,base,backup,rent,cost:backup+rent,save:base-backup-rent,ceiling:(base-backup)*3600/sec};
 });
 const best=Math.max(...comparison.map(v=>v.p)),tied=rows=>rows.filter(r=>Math.abs(r.p-Math.max(...rows.map(a=>a.p)))<1e-10);
 const leaders=Object.fromEntries(tasks.map(k=>[k,tied(rows.filter(r=>r.task===k))]));
 const ideal=sum(tasks.map(t=>leaders[t][0].p*weights[t]))/N;
 comparison.sort((a,b)=>b.p-a.p||a.policy.localeCompare(b.policy,"en"));
 return {comparison,N,best,ideal,leaders,top:tied(comparison)};
}

function selectPair(comparison,weights,first,second){
 const one=comparison.find(r=>r.policy===first),two=comparison.find(r=>r.policy===second);
 if(!one||!two||first===second)return null;
 const right=new Map(two.entries.map(e=>[e.task,e.p])),groups=[[],[],[]];let total=0;
 for(const a of one.entries){
  const b=right.get(a.task);
  total+=weights[a.task]*Math.max(a.p,b);
  if(weights[a.task])groups[a.p===b?2:(a.p>b?0:1)].push(a.task);
 }
 return {first,second,p:total/one.N,groups};
}
function bestPair(comparison,weights){
 let winner=null, count=0;
 for(const [i,row] of comparison.entries())for(const other of comparison.slice(i+1)){
  const pair=selectPair(comparison,weights,row.policy,other.policy);
  if(!winner||pair.p>winner.p+1e-10){winner=pair;count=1}
  else if(Math.abs(winner.p-pair.p)<=1e-10)count++;
 }
 return {...winner,count};
}
return {parse,csv,cell,count,wilson,evaluate,selectPair,bestPair};
})();
if(typeof module!=="undefined")module.exports=SM;
