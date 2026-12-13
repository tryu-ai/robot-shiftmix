'use strict';
const $=k=>document.getElementById(k),put=(k,v)=>$(k).textContent=v;
const C=Audit,policies=Object.keys(FIXTURE.counts),tasks=Object.keys(FIXTURE.counts[policies[0]]);
const node=(tag,value='',cls='')=>{const e=document.createElement(tag);e.textContent=value;e.className=cls;return e};
let zh=location.hash==='#zh'||location.hash!=='#en'&&navigator.language.startsWith('zh');
let source='real',epoch=0,file=null,fault=null,latest=null;
const say=(a,b)=>zh?b:a;
const num=n=>n.toLocaleString('en-US');
const states={met:['Meets both','两项均满足'],miss:['Below a limit','未达到门槛'],undefined:['Zero baseline','基线可能为零'],uncertain:['Depends on missing results','取决于缺测'],hold:['Hold','待补齐']};
const info={
 size:['Use 1–300 rows, up to 80 kB.','1 至 300 行，最多 80 kB。'],header:['Use the sample header.','表头请与样例一致。'],fields:['Eight integer fields per row. No names, signs or blanks.','每行 8 个非负整数，不含名称、符号或空值。'],
 id:['Use unique positive task codes and positive weights.','任务代号不可重复，代号与权重必须大于零。'],
 missing:['Each arm needs at least one recorded or unresolved trial.','每一边至少需要一次有记录或待确认的尝试。'],
 read:['Check file encoding.','请使用 UTF-8。']
};
function label(code){return say(...states[code])}
function range(a,b,unit='%',places=2){
 if(!a||!b)return '—';
 return C.percent(a,places)+(C.same(a,b)?'':('–'+C.percent(b,places)))+unit
}
function pick(k){return $(k).selectedOptions[0].textContent}
function arm(task,p,partial){
 const [ok,mid,fail]=FIXTURE.counts[p][task];
 return [ok+(partial?mid:0),fail+(partial?0:mid),0]
}
function taskRows(a,b,partial=false){return tasks.map((task,i)=>[i+1,1,...arm(task,a,partial),...arm(task,b,partial)])}
function getRows(){
 if(source==='real')return taskRows($('base').value,$('next').value,$('condition').value==='1');
 if(source==='own')return file;
 return C.parse(source==='clean'?C.specimen:C.incomplete).rows
}
function resetCriteria(){
 $('custom').disabled=source!=='own';$('method').value=source==='own'?'weighted':'equal';$('unit').value='review';
 $('lift').value='10';$('floor').value=source==='clean'||source==='unclear'?'80':'0';
 $('expected').value=source==='own'?'':String(getRows()?.length||'');
 $('minimum').value=source==='clean'||source==='unclear'?'50':'1'
}
function choose(which,match){
 source=which;epoch++;file=null;fault=null;$('file').value='';
 if(which==='real'){
  const [a,b]=match||FIXTURE.first;
  $('base').value=a;$('next').value=b;$('condition').value='0'
 }
 resetCriteria();translate()
}
function translate(){
 document.documentElement.lang=say('en','zh-Hans');document.title=say('Did it improve by 10%?','提升了 10% 吗？')+' · ShiftMix';
 document.querySelectorAll('[data-zh]').forEach(n=>n.textContent=zh?n.dataset.zh:n.dataset.en);
 $('home').href='../index.html'+say('#en','#zh');put('lang',say('中文','English'));
 for(const n of $('sources').children)n.setAttribute('aria-pressed',String(n.id===source));
 $('importer').hidden=source!=='own';$('family').hidden=$('explore').hidden=source!=='real';
 put('title',say('Did it improve by 10%?','成功率，提升了 10% 吗？'));
 put('lead',source==='real'?say('Same numbers, two different decisions. Compare seven policy families across 12 tasks from ArmnetBench, or bring your own counts.','同一批数字，换个单位就可能改变结论。用 ArmnetBench 的七个策略家族、十二项任务试算，或带入自己的统计。'):source==='own'?say('Set the planned task count independently. Check missing outcomes, the denominator and the unit before signing off.','独立填写计划任务数，再检查缺测、分母与提升单位。'):say('Fictional counts. Both tasks started at 72%. Try an 80% floor and a minimum of 50 known outcomes per side.','以下是虚构数字。两项任务的基线均为 72%。试试要求新版本至少 80%，每项每版至少 50 次已知结果。'));
 put('nPairs',say('7 comparisons change their verdict','7 组比较会改判'));
 put('whyPairs',say('Of 42 directions, 14 clear both 10% relative and 10 percentage points. 21 clear neither. These seven clear only the relative target. Two different units are valid for different questions. Set yours before running the tests.','42 个方向中，14 组同时满足相对提升 10% 和增加 10 个百分点，21 组两者都达不到。以下 7 组只满足相对提升。两种单位适用的场景不同，测试前就应写清楚。'));
 put('warning',source==='real'?say('Families pool checkpoints and sessions. A numerical difference is not proof of an upgrade.','同一策略家族可能包含不同版本和场次。指标差异不能证明升级效果。'):say('The export contains aggregate counts and settings only. Print and save privately.','导出只有汇总数字和条件。请妥善保存打印件和文件。'));
 render()
}
function clearReport(){
 latest=null;$('work').hidden=true;
 for(const k of ['raw','decision','score','mix','reports','change','printRules','why','pool','scheme','stamp','rawLabel'])$(k).replaceChildren()
}
function inputInt(id,max){
 const t=$(id).value;
 if(!/^[1-9]\d{0,6}$/.test(t)||Number(t)>max)return null;
 return Number(t)
}
function reportsRow(name,r,minimum,hold,measured){
 const block=node('div','','item'),head=node('div','','row');
 head.append(node('b',name),node('small',label(r.status),r.status));
 const floors=[r.needMin,r.needMax].map(x=>C.cmp(x,minimum)?x:minimum);
 const text=r.status==='undefined'?say('A percentage change needs a nonzero baseline.','相对提升要求旧版本的成功率不为零。'):
 say('Candidate needs '+range(...floors)+' including the floor.','计入绝对下限后，比较对象需达到 '+range(...floors)+'。');
 block.append(head,node('p',text+(hold?say(' Diagnostic only.',' 仅供排查。'):'')));
 const edges=[[measured.lo,floors[1]],[measured.hi,floors[0]]];
 const edge=edges.find(([v,t])=>!C.same(v,t)&&C.percent(v)===C.percent(t));
 if(edge){
  let places=4;
  while(places<10&&C.percent(edge[0],places)===C.percent(edge[1],places))places+=2;
  const sign=C.cmp(edge[0],edge[1])?' > ':' < ';
  const read=(q)=>C.percent(q,places)+'%';
  const detail=read(edge[0])!==read(edge[1])?read(edge[0])+sign+read(edge[1]):say('exact value','精确值')+sign+say('threshold','门槛');
  block.append(node('p',say('Rounding hides this difference. ','四舍五入会隐藏差异。')+detail,'precision'))
 }
 return block
}
function table(rows,minimum){
 const raw=$('raw');raw.replaceChildren();
 const unknown=rows.filter(r=>r[4]+r[7]).map(r=>r[0]);
 const col=(x,a)=>x[a]+' / '+(x[a]+x[a+1])+(x[a+2]?say(' · '+x[a+2]+' pending',' · 未知 '+x[a+2]):'');
 for(const r of rows){
  const title=source==='real'?tasks[r[0]-1]:String(r[0]);
  const low=r[4]+r[7]||r[2]+r[3]<minimum||r[5]+r[6]<minimum;
  const line=node('tr','',low?'low':'');
  const w=$('method').value==='pooled'?say('By attempts','按次数'):$('method').value==='equal'?1:r[1];
  for(const text of [title,col(r,2),col(r,5),w])line.append(node('td',text));
  raw.append(line)
 }
 put('rawLabel',say('Inspect all '+rows.length+' tasks','查看 '+rows.length+' 项任务的分母')+(unknown.length?say(' · '+unknown.length+' unresolved',' · '+unknown.length+' 项待确认'):''))
}
function render(){
 const rows=getRows();
 if(source==='own'){
  $('status').className=fault?'':'ok';
  put('status',fault?((fault.line?say('Row '+fault.line+'. ','第 '+fault.line+' 行。'):'')+say(...info[fault.error])+say(' Nothing loaded.',' 未载入任何数据。')):file?say('Read '+file.length+' task rows. Set the planned number separately.','已读 '+file.length+' 行。请独立填写计划任务数。'):'')
 }
 if(!rows){clearReport();return}
 $('work').hidden=false;
 const method=$('method').value,increase=C.threshold($('lift').value),floor=C.threshold($('floor').value);
 const minimum=inputInt('minimum',1000000),count=inputInt('expected',300);
 const same=source==='real'&&$('base').value===$('next').value;
 const complete=increase&&floor&&minimum&&count&&!same;
 const zero=C.F(0);
 const r=C.evaluate(rows,method,increase||zero,floor||zero,minimum||1,count||rows.length);
 const {a,b}=r.v;
 const name=source==='real'?$('base').value+' → '+$('next').value+' · '+pick('condition'):source==='own'?say('Local CSV','本地 CSV'):say('Fictional example','虚构样例');
 put('scheme',name+' · '+pick('method'));
 const bounded=!C.same(a.lo,a.hi)||!C.same(b.lo,b.hi);
 $('score').className=bounded?'range':'';
 const shown=q=>range(q.lo,q.hi,'%',!C.same(q.lo,q.hi)&&C.percent(q.lo)===C.percent(q.hi)?5:2);
 put('score',shown(a)+' → '+shown(b));
 put('mix',say(rows.length+' tasks · '+num(a.valid)+' and '+num(b.valid)+' resolved · '+num(r.unknown)+' unresolved',rows.length+' 项任务 · 两边已知结果 '+num(a.valid)+' 和 '+num(b.valid)+' 次 · 未知 '+num(r.unknown)+' 次'));
 const change=$('change');change.replaceChildren();
 for(const [tag,m,unit] of [[say('Relative lift','相对提升'),r.relative,'%'],[say('Change in points','增加百分点'),r.points,say(' pp','')]]){
  const value=m.status==='undefined'?'—':range(m.lower,m.upper,unit);
  const row=node('div','','figure');row.append(node('span',tag),node('b',value,value.length>10?'compact':''));change.append(row)
 }
 table(rows,minimum||0);
 $('save').disabled=$('print').disabled=!complete;
 const reports=$('reports');reports.replaceChildren();latest=null;put('pool','');put('printRules','');
 if(!complete){
  put('stamp',say('Check settings','待补充条件'));
  put('decision',same?say('Choose different families','选择两个不同的家族'):say('Confirm the plan','先核对试验计划'));
  put('why',same?say('The two selected families are identical.','当前两侧选的是同一个策略家族。'):say('Enter the planned task count (1–300), minimum resolved per task per side (1–1,000,000), rate and increase limits.','填写计划任务数（1 至 300）、每侧每项已知结果最低次数（1 至 1,000,000）以及有效的提升和下限。'));
  return
 }
 const unit=$('unit').value,diff=r.relative.status!==r.points.status;
 put('stamp',say('Numerical check · ','数字核对 · ')+pick('unit'));
 let check='',note='';
 if(r.hold){
  check=say('Hold for evidence','资料未齐，暂缓判断');
  const parts=[];
  if(r.coverage)parts.push(say('Planned '+count+' tasks, found '+rows.length+'.','计划 '+count+' 项，实际 '+rows.length+' 项。'));
  if(r.lacking.length)parts.push(say('Below minimum on '+r.lacking.length+' tasks.','有 '+r.lacking.length+' 项未满最低次数。'));
  if(r.unknown)parts.push(say('Resolve '+r.unknown+' outcomes. Bounds include them all.','还有 '+r.unknown+' 次结果待确认。上下界均已计入。'));
  note=parts.join(' ')+say(' Check the task table below.',' 可展开下方分母表复核。')
 }else if(unit==='review'){
  check=diff?say('The unit changes the answer','换一个单位，结论就变了'):say('Both rules agree here','当前两种规则结论一致');
  if(r.relative.status==='undefined')check=say('Relative lift is undefined','相对提升无法定义');
  note=say('The relative rule scales the baseline. The point rule adds a fixed change. Both also check the minimum final rate.','相对门槛按基线比例增加。百分点门槛直接加到旧值。两者都检查新版本下限。')
 }else{
  check=label(r[unit].status);
  note=say('Only the selected unit and the final floor determine this result. The other line is a sensitivity check.','只按选定单位和绝对下限核对。另一个单位供对照。')
 }
 put('decision',check);put('why',note);
 reports.append(reportsRow(say('Relative','相对提升')+' ≥ '+$('lift').value+'%',r.relative,floor,r.hold,b),reportsRow(say('Points','百分点')+' ≥ '+$('lift').value,r.points,floor,r.hold,b));
 const contrast=method==='pooled'?'equal':'pooled',alt=C.evaluate(rows,contrast,increase,floor,minimum,count);
 const flip=['relative','points'].filter(k=>alt[k].status!==r[k].status);
 const detail=flip.map(k=>k==='relative'?say('relative','相对'):say('points','百分点')).join(say(' & ','、'));
 put('pool',say(contrast==='pooled'?'Pooling each side':'Equal task weight',contrast==='pooled'?'改按各自次数汇总':'改成任务等权')+' · '+range(alt.v.a.lo,alt.v.a.hi)+' → '+range(alt.v.b.lo,alt.v.b.hi)+(flip.length?say(' · Different under '+detail+'.',' · '+detail+'判断有变化。'):say(' · Same numerical verdicts.',' · 数字结论一致。')));
 put('printRules',say('Minimum final rate ','绝对下限 ')+$('floor').value+'% · '+say('Tasks ','计划任务 ')+count+' · '+say('Minimum per side per task ','每版每项至少 ')+minimum+' · '+pick('unit'));
 latest={r,method,unit,count,minimum,rows:rows.length};
}

function download(name,text){
 const a=node('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/csv;charset=utf-8'}));a.download=name+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
$('save').onclick=()=>{
 if(!latest)return;
 const {r,method,unit,count,minimum,rows}=latest;
 const dec=q=>C.percent(q,6);
 const h='source,baseline,candidate,success,aggregation,unit,lift,floor_pct,expected,observed_tasks,min_known,undersampled_tasks,base_known,new_known,pending,base_min_pct,base_max_pct,new_min_pct,new_max_pct,relative_check,points_check,coverage';
 const lab=source==='real';
 const x=[source,lab?$('base').value:'A',lab?$('next').value:'B',lab?($('condition').value==='1'?'with_partial':'strict'):'as_given',method,unit,$('lift').value,$('floor').value,count,rows,minimum,r.lacking.length,r.v.a.valid,r.v.b.valid,r.unknown,dec(r.v.a.lo),dec(r.v.a.hi),dec(r.v.b.lo),dec(r.v.b.hi),r.relative.status,r.points.status,r.hold?'hold':'counts_complete'];
 download('comparison',h+'\n'+x.join(',')+'\n')
};
$('print').onclick=()=>{if(latest)window.print()};
for(const p of policies)for(const sel of ['base','next'])$(sel).add(new Option(p,p));
const delta=C.threshold('10'),none=C.F(0);
for(const a of policies)for(const b of policies)if(a!==b){
 const s=C.evaluate(taskRows(a,b),'equal',delta,none,1,12);
 if(s.relative.status===s.points.status)continue;
 const key=node('button',a+' → '+b);
 key.onclick=()=>{choose('real',[a,b]);$('family').scrollIntoView({block:'start'})};$('options').append(key)
}
for(const k of ['base','next','condition','unit','lift','floor','method','expected','minimum'])$(k).addEventListener('input',render);
$('swap').onclick=()=>{const a=$('base').value;$('base').value=$('next').value;$('next').value=a;render()};
$('reset').onclick=()=>{resetCriteria();render()};
$('sample').onclick=()=>download('two-versions',C.incomplete);
$('forget').onclick=()=>choose('own');
$('pick').onclick=()=>$('file').click();
$('file').onchange=async()=>{
 const f=$('file').files[0];if(!f)return;
 const token=++epoch;file=fault=null;$('file').value='';clearReport();put('status','');
 let out;
 try{out=f.size>80000?{error:'size'}:C.parse(new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer()))}
 catch{out={error:'read'}}
 if(token!==epoch||source!=='own')return;
 if(out.error)fault=out;else file=out.rows;
 resetCriteria();render()
};
for(const button of $('sources').children)button.onclick=()=>{if(source!==button.id)choose(button.id)};
$('lang').onclick=()=>{zh=!zh;location.hash=say('en','zh');translate()};
window.onhashchange=()=>{if(['#zh','#en'].includes(location.hash)){zh=location.hash==='#zh';translate()}};
choose('real');
