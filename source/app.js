const $=id=>document.getElementById(id);
let data=sample, en=location.hash==="#en"||(!location.hash&&!navigator.language.toLowerCase().startsWith('zh')),weights={},preset='all',activeTask='door',activePolicy="Diffusion Policy";
let result=null;
const lang=(a,b)=>en?b:a;
const pct=p=>(p*100).toFixed(1)+"%";
const num=(v,n=1)=>v.toLocaleString(en?"en-US":"zh-CN",{maximumFractionDigits:n,minimumFractionDigits:n});
const tname=t=>data.tasks[t][en?1:0];
const ids=()=>Object.keys(data.tasks);
const set=(id,s)=>$(id).textContent=s;
const node=(tag,txt="",cl="")=>{const n=document.createElement(tag);n.textContent=txt;if(cl)n.className=cl;return n};
function button(txt,callback,cl="plain"){
 const b=node("button",txt,cl);b.type="button";b.onclick=callback;return b;
}
const fields=[
 ["wage","人工每小时","Labor / hour",50],["manual","全人工每件秒数","Manual sec / unit",35],
 ["rescue","每次接手秒数","Rescue sec / miss",60],["reset","每次复位秒数","Reset sec / try",5],
 ["hourly","设备每小时","Machine / hour",10]];
function settings(){
 const entries=fields.map(([id])=>[id,$(id).value.trim()!==""&&$(id).validity.valid?$(id).valueAsNumber:NaN]);
 return {partial:$("partial").checked,...Object.fromEntries(entries)};
}
function initFields(reset){
 const vals=fields.map(([k,z,e,v])=>[k,lang(z,e),!reset&&$(k)?$(k).value:v]);
 $("fields").replaceChildren();
 for(const [k,s,v] of vals){
  const label=node("label",s),input=node("input");
  input.id=k;input.type="number";input.inputMode="decimal";input.value=v;input.min="0";input.max="1000000";input.step="any";input.required=true;
  input.oninput=()=>draw();label.append(input);$("fields").append(label);
 }
}
function presets(){
 const options=[
 ["all",lang("12 项均分","All 12")],
 ["single",lang("仅单臂","Single arm")],
 ["double",lang("仅双臂","Dual arm")],
 ["door",lang("开灯门","Lamp door")],
 ["removal",lang("开门＋取工具","Door + tools")],
 ["transfer",lang("传递方块","Pass cube")],
 ["clip",lang("线缆入夹","Clip cable")]];
 const box=$("presets");box.hidden=data!==sample;box.replaceChildren(node("em",lang("试换班次","Try a mix")));
 for(const [key,label] of options){
  const b=button(label,()=>applyPreset(key),"plain"+(key===preset?" active":""));
  b.setAttribute("aria-pressed",key===preset);b.dataset.key=key;box.append(b);
 }
}
function applyPreset(key){
 preset=key;
 const isolated=ids().includes(key);
 weights=Object.fromEntries(ids().map((k,i)=>[k,
   key==="all"?10:key==="single"?(i<8?15:0):key==="double"?(i>=8?30:0):
   key==="removal"?((k==="door"||k==="remove")?60:0):
   isolated&&k===key?120:0]));
 if(isolated)activeTask=key;
 else if(!weights[activeTask])activeTask=ids().find(t=>weights[t]>0);
 if(data===sample)activePolicy=(key==="transfer"||key==="double")?"π0.5":"Diffusion Policy";
 controls();draw();
}
function controls(){
 presets();
 const box=$("tasks");box.replaceChildren();
 ids().forEach((task,i)=>{
  if(data===sample&&(i===0||i===8))box.append(node("div",i===0?lang("单臂 · SO-101","SO-101 / SINGLE ARM"):lang("双臂 · SO-101","SO-101 / TWO ARMS"),"group-title"));
  const row=node("div","","workline");
  const title=button(tname(task),()=>{weights=Object.fromEntries(ids().map(k=>[k,k===task?120:0]));activeTask=task;preset=task;controls();draw()},"name");
  title.setAttribute("aria-label",lang("只看","Only ")+tname(task));
  const a=node("input"),b=node("input");
  for(const n of [a,b]){
   n.type=n===a?"range":"number";n.max=n===a?Math.max(120,weights[task]):99999;n.min=0;n.step=1;n.value=weights[task];n.required=true;
   n.setAttribute("aria-label",tname(task)+(n===a?lang("滑块"," slider"):lang("数量"," count")));n.dataset.k=i;
  }
  function update(n){
   const value=n.valueAsNumber;
   const ok=Number.isInteger(value)&&value>=0&&value<=99999;
   weights[task]=ok?value:NaN;
   if(ok&&n===b){a.max=Math.max(120,value);a.value=value}
   if(n===a)b.value=value;
   preset="custom";activeTask=task;presets();draw();
  }
  a.oninput=()=>update(a);b.oninput=()=>update(b);
  row.append(title,a,b);box.append(row);
 });
}
function paint(){
 $("pushTape").href=en?"sideways/index.html":"sideways/zh/index.html";
 $("clock").href=en?"clock/index.html":"clock/zh/index.html";
 $("clock").hidden=data!==sample;
 $("trialPairs").href=en?"starts/pairs/index.html":"starts/pairs/zh/index.html";
 $("stampClip").href=en?"minute/index.html":"minute/zh/index.html";
 $("playRuns").href=en?"starts/pairs/replay/index.html":"starts/pairs/replay/zh/index.html";
 $("starts").href=en?"starts/index.html":"starts/zh/index.html";
 $("starts").hidden=data!==sample;
 $("tries").href=en?"tries/index.html":"tries/zh/index.html";
 $("tries").hidden=data!==sample;
 $("audit").href="audit/index.html"+(en?"#en":"#zh");
 $("audit").hidden=data!==sample;
 document.documentElement.lang=en?"en":"zh-CN";
 document.title=lang("ShiftMix · 换一批任务，第一名会换吗？","ShiftMix · Does the winner change with the job?");
 document.querySelectorAll("[data-cn]").forEach(el=>el.textContent=lang(el.dataset.cn,el.dataset.en));
 set("lang",en?"中文":"English");
 set("stamp",data===sample?"ARMNETBENCH V0.1    /    SO-101    /    2026":lang("自有汇总 · 仅本机","PRIVATE DATA / ON DEVICE"));
 set("trialCount",num(data.rows.reduce((a,r)=>a+SM.count(r),0),0));
 if(data!==sample)set("trialLabel",lang("表内尝试 · 来源未核验","input attempts · unverified"));
 if(data===sample)set("dek",lang("七类策略，3,118 次真实机械臂试验。试试只做开门，或换成双臂传递方块。","Seven policy families. 3,118 real robot trials. Try opening a lamp door, then passing a cube."));
 else set("dek",lang("正在使用你的汇总数据。只在当前页面内存中计算，刷新后清除。","Your summary stays in this tab. Reloading clears it."));
 set("warning",lang("区间为单格成功率的 95% Wilson 参考区间。不同试次可能相关，重复比较会放大偶然差异。区间不覆盖换设备或换场景带来的误差。","95% Wilson intervals for individual cells. Trials may be dependent. Repeated comparisons and domain shifts are not covered."));
 const m=$("methodBody");m.replaceChildren();
 const para=(z,e)=>m.append(node("p",lang(z,e)));
 para("每项先用达标次数除以尝试次数，再按你输入的任务量加权。初始示例对各任务等权。各策略可能在不同任务使用不同训练权重，排名用于缩小下一轮测试范围。","Compute accepted attempts divided by trials in each task, then weight by your workload. The demo starts with equal task weights. Policies can be trained separately per task. This screen is for shortlisting.");
 para("公开示例由 Armnet 的 Praveen Selvaraj、Lorenzo Uttini、Ville Kuosmanen 等发布。按 2026 年 11 月数据说明的数据范围，从 SO-101 单臂和双臂的逐次元数据聚合。600 次人工示范全部剔除，余下严格达标 724、质量欠佳 106、失败 2,288。作者手动复位和判定停止。失败时间包含操作员判断，并非统一的生产节拍。","Public example derived from Armnet's two SO-101 episode metadata exports described by Praveen Selvaraj, Lorenzo Uttini and Ville Kuosmanen in November 2026. Excludes 600 demonstrations. 724 clean, 106 imperfect and 2,288 failed trials remain. Resets and stop times were manual. Recorded duration is not production cycle time.");
 para("每项按策略家族合并，包含重复试验和早期版本，未挑最好一次。14 个任务与策略组合含多个权重仓库，其他组合也可能重复试验。不能拿来比较单一检查点、评估安全或直接下采购决定。","The demo pools sessions and checkpoints by family within each task. Fourteen cells have multiple checkpoint repository IDs. Others can also include repeated sessions. Do not use it for checkpoint claims, safety or purchase approval.");
 const refs=node("p");for(const [txt,link] of [["Paper ↗","https://arxiv.org/abs/2611.03168"],["SO-101 ↗","https://huggingface.co/datasets/armnet/armnetbench_v01_lerobot_so101/tree/1db69c82b589c7172ee31a6b8f7ef58d1fc2c663"],["Bimanual ↗","https://huggingface.co/datasets/armnet/armnetbench_v01_lerobot_bimanual_so101/tree/c4841758bd3fd8a7144105930c16c9aa2b4e6920"],["Apache 2.0 ↗","https://www.apache.org/licenses/LICENSE-2.0"]]){
  const a=node("a",txt);a.href=link;a.target="_blank";a.rel="noreferrer";refs.append(a,"   ");
 }m.append(refs);
 initFields(false);controls();draw();
}
function draw(){
 const cfg=settings(),costBad=Object.values(cfg).some(Number.isNaN);
 if(costBad)for(const k of fields)cfg[k[0]]=0;
 let v;
 try{v=SM.evaluate(data,weights,cfg)}catch{
  result=null;$("pairbox").hidden=true;set("sum",lang("至少保留一次尝试，输入 0 至 99,999 的整数。","Enter whole counts from 0 to 99,999. Keep at least one attempt."));
  set("heroTag",lang("等待数量","Waiting for counts"));set("winner","—");set("note",$("sum").textContent);
  for(const i of ["winRate","impact","barTitle","bars","grid","detail","costs","costSummary","benchNote","costNote"])set(i,"");
  $("dump").disabled=true;return;
 }
 result=v;$("dump").disabled=costBad;
 const isGroup=v.top.length>1,lead=v.comparison[0],nTasks=ids().filter(t=>weights[t]>0).length;
 const sole=nTasks===1;
 set("sum",lang("合计 "+num(v.N,0)+" 次尝试，涉及 "+nTasks+" 项任务。",num(v.N,0)+" attempts over "+nTasks+(sole?" task.":" tasks.")));
 set("heroTag",lang("本班次 · "+(cfg.partial?"宽松":"严格")+"验收 · 样本最高","HIGHEST OBSERVED   /   "+(cfg.partial?"WITH IMPERFECT":"CLEAN ONLY")));
 set("winner",isGroup?lang(v.top.length+" 种策略并列",v.top.length+" policies tied"):lead.policy);
 set("winRate",pct(v.best));
 let text=lang("按这组比例重算，每 100 次约有 "+num(100*v.best)+" 次达标，另有 "+num(100*(1-v.best))+" 次需要处理。","Per 100 attempts at this mix, about "+num(100*v.best)+" meet the bar and "+num(100*(1-v.best))+" need follow-up.");
 if(isGroup)text=v.best===0?lang("样本中没有一次达标。先复查任务和夹具，暂时无法从成绩挑出候选。","No accepted attempts in this sample. Revisit the setup before choosing a candidate."):v.top.map(v=>v.policy).join(" · ");
 else if(sole){
  const t=ids().find(t=>weights[t]>0),cell=r=>r.entries.find(a=>a.task===t);
  const vs=data===sample&&lead.policy!=="π0.5"?v.comparison.find(a=>a.policy==="π0.5"):v.comparison[1];
  text=tname(t)+" · "+lead.policy+" "+cell(lead).accepted+"/"+cell(lead).n+"  vs  "+vs.policy+" "+cell(vs).accepted+"/"+cell(vs).n+lang("。换场景需复测。",". Retest before transferring.");
 }
 set("note",text);
 set("barTitle",lang("按达标率重排","Rank by acceptance"));
 $("bars").replaceChildren();
 for(const row of v.comparison){
  const b=button("",()=>{activePolicy=row.policy;if(!weights[activeTask])activeTask=ids().find(k=>weights[k]);showCell();$("detail").scrollIntoView({block:"nearest"})},"score"+(v.top.includes(row)?" best":"")+(activePolicy===row.policy?" selected":""));
  const track=node("span","","track"),fill=node("i");fill.style.width=(row.p*100)+"%";track.append(fill);
  b.append(node("span",row.policy,"name"),track,node("b",pct(row.p)));$("bars").append(b);
 }
 const gap=Math.max(0,100*(v.ideal-v.best));
 if(!sole)set("impact",lang("按事后各任务最高分拼起来为 "+pct(v.ideal)+"，比单一策略家族高 "+num(gap)+" 个百分点。这个差距含挑选偏差，实际换模型还要付切换成本。","Picking each task’s best observed score gives "+pct(v.ideal)+", a "+num(gap)+" point gap. This uses hindsight and omits switching costs."));
 else set("impact",lang("重复拖动数量不会增加实测样本量。下表显示真实分母，切换任务可看到排序变化。","Changing workload does not create new evidence. Select a cell below for the actual sample size."));
 set("benchNote",data===sample?lang("示例为按任务单独训练的策略家族，合并了不同试验批次和版本。只用于确定复测顺序。","Families trained by task, pooling sessions and versions. Shortlist for retesting only."):lang("自有数据。确保观察标准、地区、工序和停止条件可比。","Your own data. Check that tasks, environments and stop criteria are comparable."));
 matrix(v);money(v,cfg,costBad);showPair(true);
}
function matrix(v){
 const table=node("table"),head=node("tr");head.append(node("th",lang("任务 / 次数","Task / mix")));
 table.setAttribute("aria-label",lang("逐任务达标率","Task acceptance rates"));
 for(const row of v.comparison)head.append(node("th",row.policy));
 table.append(head);
 for(const [i,t] of ids().entries()){
  const tr=node("tr"),tag=node("th",tname(t)+" · "+weights[t]);tag.scope="row";tr.append(tag);
  for(const [j,r] of v.comparison.entries()){
   const c=r.entries[i].task===t?r.entries[i]:r.entries.find(y=>y.task===t);
   const isTop=v.leaders[t].some(a=>a.policy===r.policy)&&c.p>0;
   const td=node("td","","hot");td.id="c-"+i+"-"+j;
   td.style.background="hsl(203 64% "+(96-66*c.p)+"%)";td.style.color=c.p>=.65?"#fff":"#0a2836";
   const b=button((isTop?"◆ ":"")+pct(c.p),()=>{activeTask=t;activePolicy=c.policy;showCell()},"");
   b.setAttribute("aria-label",tname(t)+" "+c.policy+" "+c.accepted+"/"+c.n);b.title=c.accepted+" / "+c.n;
   td.append(b);tr.append(td);
  }
  table.append(tr);
 }
 const scroll=$("grid"),left=scroll.scrollLeft;scroll.replaceChildren(table);scroll.scrollLeft=left;showCell();
}
function showCell(){
 const list=result.comparison;const j=list.findIndex(r=>r.policy===activePolicy),i=ids().indexOf(activeTask);
 document.querySelectorAll(".chosen").forEach(td=>td.classList.remove("chosen"));
 $("c-"+i+"-"+j).classList.add("chosen");
 document.querySelectorAll(".score").forEach((el,k)=>el.classList.toggle("selected",k===j));
 const c=list[j].entries.find(x=>x.task===activeTask);
 const cap=node("div");cap.append(node("b",tname(c.task)+" / "+c.policy));
 const stats=lang("达标 "+c.clean+" · 质量欠佳 "+c.partial+" · 失败 "+c.failed+" · 每次平均记录 "+num(c.t)+" 秒",c.clean+" clean · "+c.partial+" imperfect · "+c.failed+" failed · "+num(c.t)+" s recorded per attempt");
 cap.append(node("p",stats));
 if(c.variants>1)cap.append(node("p",lang("本格包含 "+c.variants+" 个权重仓库。","This cell pools "+c.variants+" checkpoint repositories."),"risk"));
 const interval=node("div");interval.append(node("div",c.accepted+"/"+c.n+" · "+pct(c.p),"mono"),node("p","95%  "+c.range.map(pct).join(" – ")));
 $("detail").replaceChildren(cap,interval);
}
function money(v,c,invalid){
 const box=$("costs");box.replaceChildren();
 if(invalid){set("costSummary",lang("请把五项参数填为 0 至 1,000,000 的非负数。","Enter all five values between 0 and 1,000,000."));set("costNote","");return}
 const sorted=[...v.comparison].sort((a,b)=>a.cost-b.cost);
 const low=sorted[0];
 set("costSummary",lang("纯人工费用 "+num(low.base,2)+"。假设成立时，试用成本最低的是 "+low.policy+"，"+(low.save>=0?"比人工少 ":"比人工多 ")+num(Math.abs(low.save),2)+"。","Manual cost "+num(low.base,2)+". Lowest modeled cost with "+low.policy+", "+num(Math.abs(low.save),2)+(low.save>=0?" below":" above")+" manual."));
 const table=node("table"),h=node("tr");
 const cols=en?["Policy","Rescues","Occupied h","Backup labor","Equipment","Combined","Max hourly rate"]:["策略","接管次数","占用小时","补救人工","设备费","合计","打平时设备时价"];
 for(const title of cols)h.append(node("th",title));table.append(h);
 for(const a of sorted){
  const tr=node("tr");
  const line=[a.policy,num(a.miss),num(a.sec/3600,3),num(a.backup,2),num(a.rent,2),num(a.cost,2),a.ceiling<0?lang("免费也亏","Below zero"):num(a.ceiling,2)];
  line.forEach((x,i)=>tr.append(node("td",x,i===5?"num":"")));table.append(tr);
 }
 box.append(table);
 const note=lang("假设每次尝试都占用设备，含复位和人工接管。打平时设备时价 =（纯人工总成本 − 补救人工成本）÷ 设备占用小时。用记录帧数 ÷ 20 估算公开样本时长，成功时截断，失败由操作者叫停，较早放弃可能会显得更便宜。","The machine stays occupied through resets and rescue. Break-even machine rate = (all-manual cost − rescue labor) / occupied hours. Public duration uses recorded frames / 20. Truncation on completion and manual stops mean giving up early can appear cheaper.");
 const limits=lang("假设设备费已含算力、机器及常规运转，复位不占人工，每次接手必能完成。待机、集成、人员值守、报废、工序容量和停线损失未另计。有常驻人员时会高估节省额。","The machine rate includes compute, equipment and operations. Resets need no labor. A human can always recover. Idle time, integration, oversight, scrap, capacity and line stops are excluded. Continuous staffing overstates modeled savings.");
 $("costNote").replaceChildren(node("p",note),node("p",limits));
}
function save(name,body,type="text/plain;charset=utf-8"){
 const link=node("a");link.href=URL.createObjectURL(new Blob([body],{type}));link.download=name;
 document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(link.href),4000);
}
function report(){
 if(!result||$("dump").disabled)return;
 const c=settings(),v=result;
 const lines=["ShiftMix / 01",data===sample?"ArmnetBench v0.1 • 3,118 policy rollouts • pooled by family • https://arxiv.org/abs/2611.03168":lang("用户自有汇总","User supplied aggregates"),"",
 lang("按任务加权 · ","Workload-weighted · ")+(c.partial?lang("接受质量欠佳","including imperfect finishes"):lang("严格达标","clean only"))];
 for(const t of ids())if(weights[t])lines.push(tname(t)+"  ×  "+weights[t]);
 lines.push("",lang("成本参数（同一币种）","Cost assumptions (same currency)"));
 for(const [id,z,e] of fields)lines.push(lang(z,e)+"  "+c[id]);
 lines.push(lang("人工基准 ","Manual total ")+num(v.comparison[0].base,2),"",lang("策略 | 加权达标率 | 预期接管次数 | 假设费用合计","Policy | weighted acceptance | expected rescues | modeled variable cost"));
 for(const r of v.comparison)lines.push([r.policy,pct(r.p),num(r.miss),num(r.cost,2)].join(" | "));
 lines.push("",lang("本次选中任务原始计数","Observed counts for active tasks"),lang("任务 | 策略 | 达标 | 质量欠佳 | 失败 | 总秒数","Task | policy | clean | imperfect | failed | total seconds"));
 for(const r of data.rows)if(weights[r.task])lines.push([tname(r.task),r.policy,r.clean,r.partial,r.failed,r.total_seconds].join(" | "));
 lines.push("",$("benchNote").textContent,$("warning").textContent,...[...$("costNote").children].map(p=>p.textContent));
 save("shiftmix-report.txt",lines.join("\n")+"\n");
}
$("enter").onclick=()=>{set("msg","");$("file").value="";$("modal").showModal()};
$("close").onclick=()=>$("modal").close();
$("file").onchange=async e=>{
 const f=e.target.files[0];if(!f)return;
 try{
  if(f.size>350000)throw Error("size");
  const d=SM.parse(new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer()));
  if(!$("modal").open||e.target.files[0]!==f)return;
  data=d;activePolicy=data.rows[0].policy;activeTask=data.rows[0].task;
  $("partial").checked=false;$("modal").close();
  weights=Object.fromEntries(ids().map(t=>[t,10]));preset="all";paint();
 }catch(err){
  const explain={size:lang("文件过大","File too large"),header:lang("首行必须与示例完全一致","Match sample header exactly"),grid:lang("至少两种策略，每种策略必须覆盖同样的任务，不能用缺行代表零分。","Use at least two policies with identical task coverage. Missing cells cannot count as zero.")};
  set("msg",explain[err.message]||(err.message.startsWith("row ")?lang("请检查第 "+err.message.slice(4)+" 行，不能重复，次数和时长都需有效。","Check "+err.message+" for duplicates, numbers and duration."):lang("文件内容无法读取","Could not read this file.")));e.target.value="";
 }
};
$("lang").onclick=()=>{en=!en;paint()};
$("partial").onchange=()=>draw();
$("resetCost").onclick=()=>{initFields(true);draw()};
$("equal").onclick=()=>applyPreset("all");
$("example2").onclick=$("example").onclick=()=>save("shiftmix-sample.csv",SM.csv(sample),"text/csv;charset=utf-8");
$("dump").onclick=report;$("print").onclick=()=>window.print();
function restore(){
 data=sample;activeTask="door";activePolicy="Diffusion Policy";$("partial").checked=false;
 weights=Object.fromEntries(ids().map(t=>[t,10]));preset="all";initFields(true);paint();
}
$("restore").onclick=restore;
function showPair(optimize=false){
 if(!result)return;
 $("pairbox").hidden=false;
 const rows=result.comparison;
 let best=SM.bestPair(rows,weights);
 if(optimize){
  for(const key of ["left","right"]){
   const pick=$(key);pick.replaceChildren();
   for(const row of rows)pick.append(node("option",row.policy));
   pick.value=key==="left"?best.first:best.second;
  }
 }
 const pair=SM.selectPair(rows,weights,$("left").value,$("right").value);
 set("pairjobs","");set("combo","—");
 if(!pair){set("pairtag",lang("请选择两个不同的候选项。","Select two different options."));return}
 const gap=100*(pair.p-result.best),same=Math.abs(pair.p-best.p)<1e-10&&best.count>1;
 set("combo",pct(pair.p));
 const sign=gap>1e-9?"+":"";
 set("pairtag",lang("逐项取两者样本较高值，和全表最高的单类策略相比，达标率相差 "+sign+num(gap)+" 个百分点。"+(same?best.count+" 组并列。":"")+"这里只生成复测名单，未扣切换成本。","Keeping the higher observed rate on each task gives "+sign+num(gap)+" points vs the top single family. "+(same?best.count+" pairs tied. ":"")+"Retest the shortlist. Switching costs are excluded."));
 set("pairjobs",pair.groups.map((ts,i)=>ts.length?[pair.first,pair.second,lang("相同","Ties")][i]+" → "+ts.map(tname).join(lang("、",", ")):"").filter(Boolean).join("    /    "));
 $("evidence").hidden=data!==sample;
 if(data!==sample)return;
 const inclusive=$("partial").checked,record=simulation[inclusive?"inclusive":"clean"];
 set("splitNote",lang("固定用公开示例的 12 项均分，不随上方数量改变。每格随机留出一部分做选择，以剩余试验打分。每行重分 10,000 次。组合在每次选择阶段重新挑，两类都允许按任务单独训练。","Fixed demo, 12 tasks equally weighted regardless of the sliders. Split each cell into selection and scoring trials. Re-select options for every split. Average over 10,000 splits per row. Each family can have task-specific training."));
 const table=node("table"),h=node("tr");
 for(const txt of (en?["Per cell","Trials to choose","One family","Best pair","Per task","Pair − one (pp)"]:["每格先试","用于选择","只选一类","先选两类","逐任务选","两类 − 一类（百分点）"]))h.append(node("th",txt));
 table.append(h);
 for(const rec of record){
  const r=rec.results,tr=node("tr");
  for(const val of [rec.calibration_attempts_per_cell,rec.trials_for_selection,...[r.shared,r.pair,r.task].map(x=>num(x.held_pct,2)+"%"),num(r.pair.diff_pp,2)])tr.append(node("td",val,rec.calibration_attempts_per_cell===15?"num":""));
  table.append(tr);
 }
 $("splitTable").replaceChildren(table);
 set("splitWarn",lang("同一批试验反复拆分，并非上万次新实测。跨场次可能相关，方法选择也能产生偏差。这里的两类会随每次重分改变，与上方手选的两类不同。","These are repeated partitions of existing data. Sessions may be correlated. Comparing rules adds selection bias. The pairs are reselected within each split, independent of the two dropdowns."));
}
$("optPair").onclick=()=>showPair(true);$("left").onchange=$("right").onchange=()=>showPair(false);
restore();
