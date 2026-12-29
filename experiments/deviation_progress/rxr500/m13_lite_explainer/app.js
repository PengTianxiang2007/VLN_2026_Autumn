/* M13-lite · archive viewer. No live model, external assets or controls. */
'use strict';
const $=id=>document.getElementById(id);
const archive=JSON.parse($('archive').textContent);
$('archive').remove();
const recordings=archive.cases;
const S={en:false,mem:0,actions:'FFFF',judge:'move',expert:'streamvln',compare:1,
  sample:0,index:5,source:-1,panel:'memory',group:'F',split:'both',playing:false,focus:null};
const tr=(cn,en)=>S.en?en:cn;
const show=(x)=>tr(...x);
const esc=x=>String(x).replace(/[<>&'"]/g,m=>({'<':'&lt;','>':'&gt;','&':'&amp;',"'":'&#39;','"':'&quot;'}[m]));
const pad=n=>String(n).padStart(2,'0');
const fr=t=>tr(`第 ${t} 帧`,`Frame ${t}`);
const labelExpert=x=>x==='asena'?'ASENA':x==='streamvln'?'StreamVLN':tr('两位专家合计','Both experts');
const bool=b=>b?'true':'false';
const icons={
  play:'<path d="M7 4.8a1 1 0 0 1 1.5-.85l11 7.2a1 1 0 0 1 0 1.7l-11 7.2a1 1 0 0 1-1.5-.85Z" fill="currentColor" stroke="none"/>',
  pause:'<path d="M7 5v14m10-14v14" stroke-width="4"/>',
  time:'<circle cx="12" cy="12" r="9.2"/><path d="M12 6.7v5.6l3.8 2.3"/>',
  map:'<path d="m3 5 5.5-2 7 2.5L21 3v16l-5.5 2-7-2.5L3 21ZM8.5 3v15.5m7-13V21"/>',
  text:'<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6m-6 4h6m-6 4h3"/>',
  eye:'<path d="M2 12S6 5 12 5s10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  check:'<path d="m4.5 12.5 5 5 10-11"/>',
  rules:'<path d="M4 6h3m4 0h9M4 12h10m4 0h2M4 18h2m4 0h10"/><circle cx="9" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>',
  bot:'<rect x="3" y="6" width="18" height="14" rx="4"/><path d="M9 12v2m6-2v2m-3-8V3m-1 0h2M1 12h2m18 0h2"/>',
  hand:'<path d="M9 12V4a2 2 0 1 1 4 0v7-2a2 2 0 0 1 4 0v2a2 2 0 0 1 4 0v4a7 7 0 0 1-7 7c-3.5 0-4.6-.8-7-3L3 14a2 2 0 0 1 3-2l3 3Z"/>',
  arrow:'<path d="M4 12h16m-7-7 7 7-7 7"/>', down:'<path d="M12 4v16m-6-6 6 6 6-6"/>',
  prev:'<path d="M15 6l-6 6 6 6"/>', next:'<path d="m9 6 6 6-6 6"/>',
  caret:'<path d="m6 9 6 6 6-6"/>',close:'<path d="m5 5 14 14M5 19 19 5"/>',
  frame:'<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8" cy="10" r="1.5"/><path d="m5 19 9-8 7 6"/>',
  pin:'<path d="M20 10q0 5-8 12-8-7-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="2.6"/>',
  alert:'<path d="M9 20q3 4 6 0M5 11a7 7 0 0 1 14 0v3l2 3H3l2-3Zm7-9v2"/>',
  forward:'<path d="M12 20V4m-6 6 6-6 6 6"/>',left:'<path d="M19 19v-6a5 5 0 0 0-5-5H4m5-5L4 8l5 5"/>',
  right:'<path d="M5 19v-6a5 5 0 0 1 5-5h10m-5-5 5 5-5 5"/>',stop:'<rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor" stroke="none"/>',
  replay:'<path d="M4 10a8.5 8.5 0 1 1 0 5m0-11v6h6"/>', undo:'<path d="M4 9h10a6 6 0 0 1 0 12h-3M9 4 4 9l5 5"/>',
  zoom:'<path d="M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.2"/>',
  flag:'<path d="M5 21V4c6-5 8 4 15-1v11c-7 5-9-4-15 1"/>',
  layers:'<path d="m2 7 10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5"/>',
  lock:'<rect x="4" y="10" width="16" height="11" rx="3"/><path d="M7 10V7a5 5 0 0 1 10 0v3m-5 5v2"/>',
  plus:'<path d="M4 12h16M12 4v16"/>',dot:'<circle cx="12" cy="12" r="5" fill="currentColor" stroke="none"/>'
};
function ic(name,size=20){return `<svg class="ic" aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icons[name]}</svg>`}
const logo=`<svg aria-hidden="true" width="32" height="32" viewBox="0 0 34 34"><rect width="34" height="34" rx="10" fill="#087e77"/><path d="M8.5 23.7h7q3.2 0 3.2-3.3v-3q0-3 3-3h2" stroke="white" fill="none" stroke-width="2.1" stroke-linecap="round"/><path d="M17 10 27 6l-3.5 11-2.1-4.6Z" fill="white"/><circle cx="8.4" cy="23.7" r="3" stroke="#bff5e6" stroke-width="2" fill="#087e77"/></svg>`;
const bar=(key,values,selected,cl='')=>`<div class="choice ${cl}">${values.map(([v,l])=>`<button data-do="${key}" data-v="${v}" aria-pressed="${bool(v===selected)}">${l}</button>`).join('')}</div>`;
const sectionTitle=(n,t,p)=>`<div class="section-heading"><div class="chapter">${pad(n)}</div><div><h2>${t}</h2><p>${p}</p></div></div>`;
const extra=(id,summary,body)=>`<details id="${id}"><summary>${summary}${ic('caret',16)}</summary>${body}</details>`;
const note=(t,icon='info')=>`<div class="note">${ic(icon,17)}<span>${t}</span></div>`;
const dot=(txt,tone='slate')=>`<span class="dot ${tone}">${txt}</span>`;
const tag=(txt,tone='slate')=>`<span class="tag ${tone}">${txt}</span>`;
const goTo=(i,j,text)=>`<button data-do="jump" data-v="${i}-${j}" class="link">${text} ${ic('arrow',16)}</button>`;
const labels=[
  ['architecture','记忆架构','Memory'],['trigger','模型调用','Checkpoints'],['rules','偏航判定','Decisions'],
  ['replay','轨迹回放','Replay'],['results','实验结果','Results']
];
function mast(){
 const title=tr('导航记忆与偏航识别','Navigation memory & deviation detection');
 document.title=title+' · EvoRecoveryNav M13-lite';
 document.documentElement.lang=tr('zh-CN','en');
 $('skip').textContent=tr('跳到正文','Skip to content');
 $('mast').innerHTML=`<div class="wrap topbar"><a href="#architecture" class="brand">${logo}<span>EvoRecoveryNav</span><small>M13-lite</small></a>
 <nav aria-label="${tr('页面章节','Sections')}">${labels.map(([k,z,e])=>`<a href="#${k}" data-anchor="${k}">${tr(z,e)}</a>`).join('')}</nav>
 ${bar('lang',[['zh','中文'],['en','English']],tr('zh','en'),'lang')}</div>`;
 $('intro').innerHTML=`<div><h1>${title}</h1><p>${tr('每条路线从一份空白记忆开始。系统沿途记录动作、地点和指令进度，在检查点核对三者能否对上。','Each route starts with fresh memory. At checkpoints, the monitor compares what the agent did, where it went and what the instruction requires.')}</p></div>
 <a class="primary" href="#replay">${ic('play',18)}${tr('查看真实回放','View recordings')}</a>`;
}
const mems=[
 ['time','时间记忆','Temporal memory','刚才执行了什么？','What just happened?','teal'],
 ['map','空间记忆','Spatial memory','在哪里，来过吗？','Where am I? Have I been here?','blue'],
 ['text','指令记忆','Instruction memory','哪一步还没完成？','What is still required?','violet']
];
function connectors(right=false){
 const paths=right?['M0 46H16Q32 46 32 62V136Q32 150 47 150H68','M0 150H68','M0 254H16Q32 254 32 238V164Q32 150 47 150H68']:['M0 150H17Q33 150 33 134V62Q33 46 49 46H68','M0 150H68','M0 150H17Q33 150 33 166V238Q33 254 49 254H68'];
 return `<svg aria-hidden="true" class="wires" viewBox="0 0 72 300" preserveAspectRatio="none" fill="none">${[0,1,2,S.mem].map((i,j)=>`<path d="${paths[i]}" stroke="${j===3?'var(--mc)':'#c2cfd9'}" stroke-width="${j===3?1.9:1.5}" vector-effect="non-scaling-stroke"/>`).join('')}${(right?[150]:[46,150,254]).map((y,i)=>`<path d="M64 ${y-4}l7 4-7 4Z" fill="${right||S.mem===i?'var(--mc)':'#b5c2ce'}"/>`).join('')}</svg>`;
}
function mini(i){
 const shape=[`<path d="M7 28h96M10 20v17m18-12v7m18-12v17m18-12v7m18-12v17m18-12v7"/><g fill="white"><circle cx="10" cy="28" r="4"/><circle cx="46" cy="28" r="4"/><circle cx="82" cy="28" r="4" fill="currentColor"/></g><path d="M10 11h15m21 0h22M82 11h12" opacity=".45" stroke-width="4"/>`,
 `<path d="M8 33 34 15 64 34 94 13"/><path d="m34 15 33-8m-3 27 34 8" stroke-dasharray="3 4"/><g fill="white"><circle cx="8" cy="33" r="4"/><circle cx="34" cy="15" r="5"/><circle cx="64" cy="34" r="5" fill="currentColor"/><circle cx="94" cy="13" r="4"/></g><circle cx="64" cy="34" r="10" opacity=".16" fill="currentColor"/>`,
 `<path d="m12 10 3 3 6-7m-9 19 3 3 6-7" stroke-width="2.4"/><rect x="12" y="36" width="9" height="9" rx="2"/><path d="M34 10h56m-56 15h42m-42 15h61" opacity=".5" stroke-width="4"/>`][i];
 return `<svg class="mini" aria-hidden="true" viewBox="0 0 108 52" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${shape}</svg>`;
}
function architecture(){
 const selected=mems[S.mem];
 const h=(num,t)=>`<h3 class="phase"><span>${pad(num)}</span>${t}</h3>`;
 $('diagram').className='diagram '+selected[5];
 $('diagram').innerHTML=`<div class="inputcol">${h(1,tr('沿途输入','Step inputs'))}
 <div class="framebox">${$('model-room').innerHTML}<div class="room-caption">${tr('前视图 · 动作 · 原指令','Front view · Executed actions · Instruction')}</div></div></div>
 ${connectors()}<div class="bankcol">
 <div class="bankhead">${h(2,tr('任务内 Memory Bank','Memory bank'))}<span>${ic('hand',15)}${tr('点击查看结构','Select a layer')}</span></div>
 <div class="bankstack">${mems.map(([icon,n,e,z,q,color],i)=>`<button class="layer ${color}" data-do="memory" data-v="${i}" aria-pressed="${bool(i===S.mem)}" aria-controls="detail"><span class="symbol">${ic(icon,24)}</span><span class="layertext"><strong>${tr(n,e)}</strong><small>${tr(z,q)}</small></span>${mini(i)}${ic('next',17)}</button>`).join('')}</div></div>
 ${connectors(true)}<div class="outcol">${h(3,tr('检查点判定','Checkpoint review'))}
 <div class="outstack"><div class="engine">${ic('bot',23)}<div><b>Qwen3.8 · 27B</b><small>${tr('读图，判断路线和进度','Read views and assess progress')}</small></div></div>
 <div class="into">${ic('down',18)}<span>${tr('模型回答 + 记忆证据','Answers + memory evidence')}</span></div>
 <div class="rulebox"><b>${ic('rules',19)}${tr('固定规则核对','Fixed decision rules')}</b><span>${tr('途中检查 / 拟停检查','In motion / Proposed STOP')}</span>
 <div class="outcomes">${dot(tr('放行','Clear'),'teal')}${dot(tr('存疑','Watch'),'amber')}${dot(tr('报警','Alert'),'red')}</div></div></div></div>`;
 memoryDetails();
}

const motions={
 advanced:['前移','Advanced'],static:['静止','Static'],rotation:['旋转','Rotated'],unknown:['不确定','Unclear']
};
const moves={F:['forward','前进','Forward'],L:['left','左转','Left'],R:['right','右转','Right'],S:['stop','拟停','STOP']};
const statusStyles={pending:['待判','Pending','slate'],tentative:['暂定','Tentative','blue'],confirmed:['确认','Confirmed','teal'],disputed:['争议','Disputed','red']};
function motionIcon(action,size){return ic(moves[action][0],size)}
function wordMove(x){return tr(moves[x][1],moves[x][2])}
function stateLabel(id){let [z,e,c]=statusStyles[id];return tag(tr(z,e),c)}
function visualMemory(){
 if(S.mem===0){
  const seq=[['F','advanced'],['L','rotation'],['F','static'],['F','advanced']];
  return `<div class="time-diagram">${seq.map(([a,m],i)=>`<div class="instant ${m==='static'?'amber':''}"><span class="mono">t + ${i+1}</span><div>${motionIcon(a,20)}${wordMove(a)}</div><small>${show(motions[m])}</small></div>`).join('')}</div>
  <div class="demo-cap">${tr('3 次前进指令，只观察到 2 次前移。','Three forward commands produced two observed advances.')}</div>`;
 }
 if(S.mem===1){
  let pair=archive.returnPair;
  return `<div class="place-tree"><b>P${pair.place}</b><div><span>${tr('到访','Visit')} V${pair.stays[0]}</span><span>${tr('到访','Visit')} V${pair.stays[2]}</span></div></div><div class="pair">${pair.frames.map((t,i)=>`<button class="photo" data-do="pair" data-v="${i}" aria-label="${fr(t)}"><img alt="${fr(t)}" src="${pair.pics[i]}" loading="lazy"><span>${fr(t)}</span>${ic('zoom',14)}</button>`).join('')}</div><div class="demo-cap">${tr('OpenNav 191 · 第 46 帧左转，只增加视图。第 118 帧返回同一地点，新增一次到访。','OpenNav 191 · Turning left at frame 46 adds a view. Returning at frame 118 adds a visit to the same place.')}</div>`;
 }
 const steps=[['沿走廊前进','Follow the hall','confirmed'],['走进卧室','Enter the bedroom','disputed'],['在床边停下','Stop by the bed','pending']];
 return `<div class="little-list">${steps.map(([z,e,s],i)=>`<div><span class="mono">0${i+1}</span><b>${tr(z,e)}</b>${stateLabel(s)}</div>`).join('')}</div><div class="demo-cap">${tr('门口能看见床，仍需核对是否已进入卧室。','A visible bed alone cannot verify that the agent entered the room.')}</div>`;
}
function memoryDetails(){
 const [,n,e,,,color]=mems[S.mem];
 const info=[
 [[tr('写入','Record'),tr('每个实际动作对应一帧，记录执行者、前视图、动作与剩余预算。尚未执行的拟停单独保存。','Each executed action adds a frame, actor, view reference, action and budget. A proposed STOP is stored separately.')],
 [tr('核实','Verify'),tr('比较相邻画面的稀疏光流，区分前移、静止、旋转和不确定。连续转向可以合成一段。','Sparse optical flow distinguishes advance, no motion, rotation and uncertainty. Consecutive turns form a sequence.')],
 [tr('判定','Decide'),tr('遇到持续的指令冲突，检查冲突后是否真的又走了几步。连续在原处转向不会增加前移计数。','When a conflict persists, check actual advances since it began. Turning in place adds no forward travel.')]],
 [[tr('写入','Record'),tr('按地点、到访、关键视图分层记录。原地转身可以增加视图，离开后再回来才是新的一次到访。','A place can have multiple visits and a visit can have multiple key views. A turn changes the view. Leaving and returning creates another visit.')],
 [tr('核实','Verify'),tr('起点、窗口末帧、转向与前进切换处保留视图。出口分为看见、走过、受阻、存疑。来向可以未知。','Keep key views at the start, checkpoints and turn–move boundaries. Exits are seen, traversed, blocked or uncertain. Heading may be unknown.')],
 [tr('判定','Decide'),tr('对照有冲突的窗口是否跨过多个地点，或是否意外回到旧地。局部拓扑只记录相对关系，没有精确坐标。','Check whether conflicting windows span distinct places or show an unexpected return. This local graph records relative links without metric coordinates.')]],
 [[tr('写入','Record'),tr('按规则把原文拆成有顺序的要求，保留前置条件、转向、序数和回指。每条要求都能追溯支持帧和反证帧。','Split the original text into ordered requirements, with dependencies, turns, ordinals and references. Track supporting and contradictory frames for each.')],
 [tr('修订','Revise'),tr('初始待判，看见地标可暂定。分段核对确认了更长的原文前缀，才确认完整覆盖的非停止要求。冲突可将当前要求改为争议。','An item starts pending. Landmark cues can make it tentative. A validated longer prefix confirms fully covered non-stop clauses. A conflict can mark the current item disputed.')],
 [tr('判定','Decide'),tr('重访和反证可以重开已确认的要求，并将依赖项重置为待判。完成路线文字后，仍要独立检查拟停位置。','A conflicting return can reopen a confirmed item and reset its dependents to pending. STOP is reviewed separately even after textual progress.')]]
 ][S.mem];
 const more=[
 [tr('查看时间记录字段','See the timeline fields'),tr('初始画面记为第 0 帧。每次检查按顺序补入新动作和图像，保留观察截止帧、判定帧和证据帧。离线判定没有接管生效帧。','Frame 0 is the initial view. At review, new actions and images are ingested in order. The log keeps observation, decision and evidence frames. There is no control transfer in offline review.'),'frame · actor · executed · observation_ref · motion · motion_evidence · budget'],
 [tr('怎样确认重访？','How is a return checked?'),tr('将灰度画面缩到 20 × 15 并归一化。历史视图至少相隔 8 个动作、5 次确认前移，且中间画面有明显变化。相似度达到 0.925 后最多提名 3 个候选。再用 ORB 局部匹配、RANSAC 几何核验和来路证据排除歧义。还有多个地点符合时，不合并。','Normalize a 20 × 15 grayscale thumbnail. Require at least 8 actions, 5 observed advances and a change of view in between. A similarity of 0.925 or more nominates up to three candidates. Check ORB matches, RANSAC geometry and predecessor evidence. Leave ambiguous places separate.'),'place_id · stay_id · view_id · enter_heading · exits · evidence_frames'],
 [tr('查看指令记录字段','See the instruction fields'),tr('活动要求是第一条尚未确认的要求。模型描述的下一步、已经确认的进度和当前争议可以不同。修订记录保留修改时间、原因和依据。','The active requirement is the first unconfirmed one. The model’s proposed next step, verified progress and disputed item can differ. Each revision preserves its time, reason and evidence.'),'span · prerequisites · relation · reference_visit · status · support · contradict']
 ][S.mem];
 $('detail').className=color;
 $('detail').innerHTML=`<div class="inspector"><div class="concept">
 <div class="concept-top"><h3>${ic(mems[S.mem][0],20)}${tr(n,e)}</h3><span>${S.mem===1?tr('真实重访','Recorded return'):tr('结构示意','Illustration')}</span></div>
 ${visualMemory()}</div>
 <div class="notes-list">${info.map(([key,t])=>`<div><b>${key}</b><p>${t}</p></div>`).join('')}
 ${extra('memMore',more[0],`<p>${more[1]}</p><code>${more[2]}</code>`)}</div></div>
 <div class="legend-line">${ic('layers',17)}${tr('三类记忆用帧号、关键视图和指令片段互相引用。只读取当前与过去的记录，下一条路线重新开始。','Frames, key views and instruction spans link the layers. Only past and present evidence is available. Memory resets on the next route.')}</div>`;
}


const reasons={
 forward:['累计 5 次尝试前进','5 attempted forward moves'],
 mixed:['累计 12 个动作且有前进','12 actions with a forward move'],
 turn:['累计 18 个动作','18 actions'],
 stop:['专家提出 STOP','The expert proposed STOP']
};
function schedule(text){
 const stopping=text.endsWith('S'), performed=text.replace('S','');
 let start=0,f=0,history=[];
 for(let t=0;t<=performed.length;t++){
  if(t>0&&performed[t-1]==='F')f++;
  const count=t-start;
  const type=t===performed.length&&stopping?'stop':f>=5?'forward':count>=12&&f>=1?'mixed':count>=18?'turn':null;
  if(type){
   history.push({start,t,f,type});
   if(t===performed.length)return {start,t,f,type,history};
   start=t; f=0;
  }
 }
 return {start,t:performed.length,f,type:null,history};
}
function triggers(){
 const s=schedule(S.actions);
 const lim=s.type==='stop'||s.t>=500;
 const headings=[
  ['forward','5',tr('尝试前进 5 次','Forward 5 times'),tr('累计尝试次数，无需连续。','Count attempts, even if separated by turns.'),'FFLRFFF'],
  ['mixed','12',tr('动作达到 12 次','At least 12 actions'),tr('其中至少有一次尝试前进。','Include at least one forward attempt.'),'LRRLLLFRRRLR'],
  ['turn','18',tr('动作达到 18 次','18 actions in total'),tr('即使一直在转向也要检查。','Check even if every action was a turn.'),'LLLRRRLLLRRRLLLRRR'],
  ['stop','■',tr('专家提出停止','Proposed STOP'),tr('优先检查，不执行、不加帧。','Takes priority. No action or new frame.'),'FFLFS']
 ];
 let stops=new Set(s.history.map(h=>h.t));
 const lastActions=S.actions.replace('S','').split('').map((action,i)=>`<div class="action ${i+1<=s.start?'done':''} ${stops.has(i+1)?'ends':''}" aria-label="${i+1} ${wordMove(action)}"><div>${motionIcon(action,17)}</div><small>${i+1}</small></div>`);
 const history=lastActions.slice(-18).join('');
 let msg=s.type?tr(`${fr(s.t)}触发检查`,`Review at frame ${s.t}`):tr(`${fr(s.t)}，还没到检查点`,`Frame ${s.t} · Waiting for a checkpoint`);
 let hint=s.type?show(reasons[s.type])+(s.type==='stop'?tr('。本帧只检查一次。','. One review on this frame.'):tr('。下一步从零计数。','. Counting restarts on the next action.')):tr('再试试前进，或直接提出停止。','Try another move or propose STOP.');
 $('trigger').innerHTML=sectionTitle(2,tr('什么时候调用 Qwen？','When does Qwen run?'),tr('检查时机取决于动作和拟停信号。任一条件满足就检查一次，同一帧以拟停为先。','Checkpoints depend on actions. The first condition met triggers a review. STOP takes priority on a shared frame.'))+
 `<div class="card trigger-card"><div class="triggers">
 ${headings.map(([k,n,t,hint,example])=>`<button class="trigger-item" data-do="preset" data-v="${example}" aria-pressed="${bool(s.type===k)}"><span>${k==='stop'?ic('stop',22):n}</span><span><b>${t}</b><small>${hint}</small></span>${ic('next',16)}</button>`).join('')}
 </div><div class="sandbox">
 <div class="row spaced"><h3>${tr('试走一个窗口','Simulate a window')}</h3><small>${tr('教学演示 · 不发请求','Simulation · No live requests')}</small></div>
 <div class="controls"><div>${['F','L','R','S'].map(a=>`<button data-do="action" data-v="${a}" ${(lim&&a!=='S')||s.type==='stop'?'disabled':''}>${motionIcon(a,17)}${wordMove(a)}</button>`).join('')}</div>
 <div>${['undo','replay'].map((k,i)=>`<button data-do="${k}" class="plain" ${!S.actions?'disabled':''} title="${i?tr('清空','Clear'):tr('撤销','Undo')}" aria-label="${i?tr('清空','Clear'):tr('撤销','Undo')}">${ic(k,17)}</button>`).join('')}</div></div>
 <div class="step-ribbon" aria-label="${tr('最近 18 个已执行动作','Last 18 executed actions')}">${history}${s.type==='stop'?`<div class="proposed">${ic('stop',16)}<small>STOP</small></div>`:''}${!S.actions?`<em>${tr('选择上方动作，或点击一个触发条件载入示例。','Choose an action or select a condition to load an example.')}</em>`:''}</div>
 <div class="counts">${[[tr('本窗尝试前进','Forward attempts'),s.f],[tr('本窗动作','Actions in window'),s.t-s.start],[tr('累计检查','Total checkpoints'),s.history.length]].map(([a,b])=>`<div><span>${a}</span><strong>${b}</strong></div>`).join('')}</div>
 <div class="notice ${s.type?'teal':'slate'}" role="status">${ic(s.type?'check':'time',19)}<div><b>${msg}</b><p>${hint}</p></div></div>
 <small>${tr('点击任一条件载入示例。录制提前结束时，不会补一个虚构的 STOP。','Select a condition to load an example. An early recording cutoff never creates a STOP.')}</small></div></div>
 <div class="card requests">
 <div class="request-head"><h3>${tr('一个检查点，会问几次？','How many requests per checkpoint?')}</h3><span>${tr('RxR F · 两位专家合计','RxR F · Both experts')}</span></div>
 <div class="request-track">
 <div class="call-block"><b>${ic('eye',20)}${tr('1 次基础读图','1 base reading')}</b><p>${tr('画面发生了什么？下一项要求是什么？路线和停止条件看起来如何？','What happened? What comes next? How do the route and stopping conditions look?')}</p></div>
 ${ic('plus',20)}
 <div class="call-block"><b>${ic('layers',20)}${tr('按需追加核对','Conditional checks')}</b><p>${tr('分段进度、路线趋势、出口或终点。ASENA 拟停时还会核查所处阶段。','Check segment progress, route trends, exits or the endpoint. ASENA also checks stage at STOP.')}</p></div>
 ${ic('arrow',20)}
 <div class="req-numbers"><div><strong>2.47</strong>${tr('次请求 / 窗','requests / window')}</div>
 <small>${tr('每条轨迹平均 13.07 窗，32.34 次请求。','13.07 windows and 32.34 requests per trajectory on average.')}</small></div>
 </div>
 ${note(tr('Qwen3.8-27B-FP8 是唯一的外挂模型。光流、重访检索和最终报警规则都在本地计算，M13-lite 没有额外的记忆问答。','Qwen3.8-27B-FP8 is the sole external model. Optical flow, revisit checks and alert rules run locally. M13-lite adds no separate memory query.'))}
 </div>`;
}


function result(w){
 return w.decision.alarm?[tr('正式报警','Alert'),'red','alert']:w.decision.wide?[tr('仅存疑','Watch only'),'amber','eye']:[tr('放行','Clear'),'teal','check'];
}
function resultTag(w){let [z,c,icon]=result(w);return tag(ic(icon,15)+z,c)}
function kv(rows,cls=''){
 return `<dl class="kv ${cls}">${rows.map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
}
function ruleText(stop,stream){
 const shared=stop?
 [tr('先看还差什么','Check the last requirement'),tr('比较原指令的终点条件、最后的前进、目标线索和当前所在区域。走到门前与已经过门是两件事。','Compare the endpoint requirement, final advances, goal cues and current area. Approaching a doorway and crossing it are different events.')]:
 [tr('先查是否卡住','Check for a stall'),tr('逐窗比较最后一次前进前后的画面。最近三个可判窗口里至少两次变化很小，且本次也很小，可直接报警。','Compare images around the final forward attempt of each usable window. Very little change in at least two of the last three, including this one, can trigger an alert.')];
 const rest=stop?(stream?[
 [tr('终点冲突要有佐证','Corroborate a STOP conflict'),tr('终点核验有疑点时，还要有基础规则报警或明确未完成的要求、位置在外等证据。单独一次全局质疑很难升级。','An endpoint conflict also needs an earlier-rule alert or evidence of an unfinished transition at an inconsistent location. Global dissent alone is insufficient.')],
 [tr('保护已经到达的情况','Protect a plausible arrival'),tr('若目标词再次出现、位置被判在附近，也没有明确的未完成证据，弱质疑可以被压下。','If the goal label reappears nearby without clear evidence of an unfinished step, a weak challenge can be suppressed.')]
 ]:[
 [tr('检查是否还在接近','Check for continued approach'),tr('即使基础判定没有报警，若重复看到了目标，仍向它前进，且区域和阶段判断都说还没到，也能升级。','Even with no base alert, recurring goal cues and continued travel may trigger an alert if position and stage both indicate the agent is still approaching.')],
 [tr('排除单一线索','Guard against one weak cue'),tr('目标词无法区分两个相似的入口。已在目标附近、无明确缺失步骤时，规则会保护部分正常拟停。','A goal word may fit several similar doors. Proximity can protect a plausible STOP when no specific step is missing.')]
 ]):(stream?[
 [tr('同一项争议是否持续','Check the same disputed step'),tr('沿途走过不同地点，同一条要求仍反复冲突，且确实继续前移时，规则可将疑点升级。意外重访也要有分段冲突佐证。','A repeated conflict can escalate as the agent advances across places. An unexpected return also needs conflicting segment evidence.')],
 [tr('过滤一次性误判','Filter isolated mistakes'),tr('没有分段冲突、路线支持弱、连续性检查也未通过时，即使基础判断很强，也可能仅保留存疑。','Without segment conflict, strong route support or continuity, even a strong base concern can remain a watch flag.')]
 ]:[
 [tr('争议是否跨过新地点','Check for conflict across places'),tr('同一要求连续有争议、跨过多个地点且继续前移时，可以升级。反复前进却没有进展，或冲突中重访，也有独立检查。','A continuing dispute across places with observed motion can escalate. Repeated attempts without progress and conflicting returns have separate checks.')],
 [tr('保留原路线判断','Keep the base route test'),tr('新增的记忆条件不成立时，仍保留原有路线报警。一次看见与原文相关的地标，无法确认已经完成该要求。','When the memory conditions do not apply, any base route alert still stands. A matching landmark does not establish completion.')]
 ]);
 return [shared,...rest];
}
function moreRules(stop,stream){
 if(!stop&&stream)return tr('以“沿争议路线继续走”为例。当前有基础疑点、活动要求有争议、分段冲突计数至少 2。本窗确认前移至少 2 次，最近连续存疑的窗口覆盖至少 2 个地点。同一要求累计至少 3 个争议窗口，首个冲突后新通行边上至少有 10 帧前移证据。还须指令未要求折返、路线核对分 ≥ 0，且本窗轨迹核对分 ≥ 1 或连续性检查通过。重访冲突、无进展和原路线判断另有分支。','For the continued-travel branch, require a base concern, disputed item, segment conflict count ≥ 2, at least 2 confirmed advances now, 2 places in a continuous run of concerns, 3 dispute windows for that item and 10 advance frames on fresh traversals after the first conflict. The instruction must not request a return. Require a route score ≥ 0 and either a fresh track score ≥ 1 or the continuity test. Returns, no progress and base alerts have separate branches.');
 if(!stop)return tr('以“跨地点持续冲突”为例。当前有基础疑点、要求有争议、分段冲突计数至少 2。本窗确认前移至少 2 次，最近连续有疑点的窗口覆盖至少 2 个地点，首次冲突后至少 5 帧新通行证据。路线核对分 ≥ 0 且指令未要求折返。','For the cross-place branch, require a base concern, disputed item, segment conflict count ≥ 2, at least 2 observed advances now, at least 2 places across consecutive concerns, and at least 5 fresh travel frames after the first conflict. The route score must be ≥ 0, with no requested return.');
 if(!stream)return tr('“仍在接近”只在基础终点规则未报警时补充。要求拟停被判过早、目标仍在前方，位置在目标区域外或错误区域。先前出现的目标词再次出现，其间至少一次确认前移，阶段分 ≥ 0.5，全局分 ≥ −1。阶段分和全局分都是模型比较分，不能当作米数。','The continued-approach branch supplements a clear base endpoint decision. STOP must look short, with the target ahead and the agent outside or misplaced. A goal label must reappear after observed travel. Stage score ≥ 0.5 and global score ≥ −1 are model comparison scores, not distances in meters.');
 return tr('终点核验通过近处保护之后，若原判定已报警，可保留报警。否则须有走错、未完成或较大差距，位置在外或错误，且有前方目标、分段冲突或全局分 ≥ 1 等证据。若核验分支未通过，仍有一条更严格的补充检查，要求基础强疑点、路线与终点证据同时支持。','After the proximity guard, a verified endpoint contradiction can retain a base alarm. Otherwise it needs a wrong or unfinished step or large gap, an incompatible position, and a goal ahead, segment conflict or global score ≥ 1. A fallback when verification fails requires a strong base concern with both route and endpoint evidence.');
}
function decisionDemo(stop,stream){
 const [c,j]=stop?(stream?[2,8]:[1,8]):stream?[0,4+S.compare]:[1,7];
 const rec=recordings[c],w=rec.windows[j],h=w.evidence;
 let text,items;
 if(stop){
  items=[[tr('当前区域','Current area'),stream?tr('目标附近','Near target'):tr('目标仍在前方','Target ahead')],
   [tr('上次目标线索','Last goal cue'),fr(h.goal_candidate)],
   [tr('其后确认前移','Advances since cue'),h.advanced_since_goal],
   [stream?tr('全局分','Global score'):tr('阶段分','Stage score'),stream?w.signals.g.toFixed(2):w.signals.stage.toFixed(2)+' ≥ 0.50']];
  text=stream?tr('尽管基础读图觉得停得偏早，近处判断与目标词都支持已接近泳池。没有足够证据挑战这次拟停。','The base read suggests a short stop, but proximity and goal cues support being near the pool. The challenge lacks corroboration.'):tr('前一窗已经提到门口。继续前移后，模型仍把门判在前方，位置在目标区域外，阶段核对支持“仍在接近”。','The doorway was mentioned in the previous window. After another advance it still looks ahead, the agent is classified as outside, and the stage check supports continued approach.');
 }else{
  items=[[tr('本窗确认前移','Current advances'),w.ok],[tr('同一要求的争议窗口','Disputed windows'),h.conflict_windows],[tr('连续存疑涉及的地点','Places in concern streak'),h.distinct_places],[tr('冲突后新增前移证据','Travel frames since conflict'),h.conflict_travel]];
  text=stream?(S.compare?tr('连续存疑的记录已覆盖两个地点，连续性检查通过。即使本窗基础读图说路线正常，也会正式报警。','The concern now spans two places and passes the continuity test. An alert is issued even though the current local read says the route looks fine.'):tr('已经有四个争议窗口，但带有基础疑点的连续记录只覆盖一个地点，连续性检查也未通过。','Four windows dispute this item, but the continuous run with a base concern covers only one place. Continuity also fails.')):tr('虽然模型看见了目标门口，尚无路线冲突。继续观察，等专家提出停止时再核对终点。','The doorway is visible with no route conflict. The endpoint will be evaluated when the expert proposes STOP.');
 }
 return `<div class="casehead"><div>OpenNav · ${rec.id} <b>${fr(w.t)}</b></div>${resultTag(w)}</div>
 <div class="proof"><button class="photo" data-do="proof" data-v="${c}-${j}" aria-label="${fr(w.t)}"><img alt="${fr(w.t)}" loading="lazy" src="${rec.pics[w.t]}">${ic('zoom')}</button>
 ${kv(items)}</div>
 <p>${text}</p><div class="case-controls">${!stop&&stream?bar('compare',[[0,fr(50)],[1,fr(55)]],S.compare):''}${goTo(c,j,tr('对照原始窗口','Inspect window'))}</div>`;
}
function rules(){
 const stop=S.judge==='stop',stream=S.expert==='streamvln';
 $('rules').innerHTML=sectionTitle(3,tr('什么情况下算偏航？','When does a concern become an alert?'),tr('Qwen 提供当下的观察和判断。固定规则结合三类记忆，分别检查行进中的冲突和停止位置。','Qwen supplies observations and judgments. Fixed rules combine these with the three memory layers to review travel and proposed stops separately.'))+
 `<div class="card judge"><div class="rule-controls">
 ${bar('judge',[['move',ic('forward',16)+tr('途中检查','In motion')],['stop',ic('stop',15)+tr('拟停检查','Proposed STOP')]],S.judge)}
 ${bar('expert',[['streamvln','StreamVLN'],['asena','ASENA']],S.expert)}</div>
 <div class="rule-section"><div class="rule-steps">
 ${ruleText(stop,stream).map(([k,v],i)=>`<div><span>${i+1}</span><div><h4>${k}</h4><p>${v}</p></div></div>`).join('')}
 ${extra('specific',tr('展开这条规则的技术条件','See the branch conditions'),`<p>${moreRules(stop,stream)}</p>`)}
 </div><div class="proofbox">${decisionDemo(stop,stream)}</div></div>
 <div class="decision-key">${[[tr('放行','Clear'),'teal',tr('本窗没有触发标记。','No flag in this window.')],[tr('仅存疑','Watch only'),'amber',tr('保留复核线索，只计入宽口径。','Retained only in the broader metric.')],[tr('正式报警','Alert'),'red',tr('计入严格口径，保存证据。','Counts in the strict metric. Evidence is logged.')]].map(([name,color,desc])=>`<div>${dot(name,color)}<p>${desc}</p></div>`).join('')}</div></div>`;
}

const caseNames=[['途中持续冲突','Persistent conflict'],['拟停过早','Early STOP'],['一次疑点后放行','Isolated concern'],['成功轨迹也报警','Alert on a success']];
const highlights=[5,8,2,7];
const jobNames={
 movement:['基础读图','Movement'],segment_progress:['分段进度','Segment progress'],track:['轨迹核对','Track'],exit:['出口核对','Exit'],
 stage:['阶段判断','Stage'],trace_event:['事件回看','Trace event'],endpoint:['终点位置','Endpoint'],local_area:['当前区域','Local area'],hypothesis:['路线假设','Hypothesis'],
 final_review:['最终核对','Final review'],global:['全程判断','Global'],spatial:['空间关系','Spatial relation'],proximity:['目标远近','Proximity'],trend:['路线趋势','Trend']
};
const reads={ok:['正常','OK','teal'],wrong:['走错','Wrong','red'],risk:['有风险','Risk','amber'],short:['还没到','Short','amber'],unknown:['不确定','Unknown','slate'],none:['本窗未核对','No check','slate'],ON_ROUTE:['符合路线','On route','teal'],OFF_ROUTE:['偏离路线','Off route','red']};
function readable(type){const [z,e,c]=reads[type];return tag(tr(z,e),c)}
function explanation(c,w){
 if(w.decision.reason==='continuing_on_disputed_route')return tr(`同一要求已有 ${w.evidence.conflict_windows} 个争议窗口，连续存疑跨过 ${w.evidence.distinct_places} 个地点。冲突后仍在前移，连续性条件也成立。`,`The item has been disputed in ${w.evidence.conflict_windows} windows. Consecutive concerns span ${w.evidence.distinct_places} places. The agent kept moving and the continuity check passed.`);
 if(w.decision.reason==='continued_approach')return tr(`第 ${w.evidence.goal_candidate} 帧已有目标线索，又前移 ${w.evidence.advanced_since_goal} 次。目标仍在前方，位置被判在外，阶段分 ${w.signals.stage.toFixed(2)} 达到 0.50 的门槛。`,`A goal cue appeared at frame ${w.evidence.goal_candidate}, followed by ${w.evidence.advanced_since_goal} observed advance(s). The goal still appears ahead, the agent is judged outside and the stage score ${w.signals.stage.toFixed(2)} passes 0.50.`);
 if(c===2&&w.t===29)return tr('基础读图说走错，但分段冲突计数为 0，路线核对分 0.56 低于 1，连续性检查未通过。保留疑点。','The local read says “wrong”. With zero segment conflicts, a route score of 0.56 below 1 and no continuity, keep a watch flag.');
 if(c===0&&w.t===50)return tr('已有 4 个争议窗口。连续出现基础疑点的窗口仅覆盖 1 个地点，缺少新的轨迹核对支持，暂不升级。','Four windows dispute the same item. The streak of base concerns covers just one place and lacks fresh track support.');
 if(w.stop)return c===2?tr('目标位置被判在附近，全局分较低。基础读图虽认为还没到，其他证据不足以支持报警。','The target appears nearby and the global score is low. Other readings do not corroborate the base short-stop concern.'):tr('基础判断对终点存疑，但缺少具体的终点冲突和分段佐证。本窗只记存疑，早先的报警仍保留。','A base concern remains, with no specific missing transition or segment support. This window is watch-only. The earlier alert stays on record.');
 if(w.decision.wide)return tr('分段冲突仍在，路线核对分降到 −0.11，低于这条升级规则要求的 0。本窗只记存疑。','The segment still conflicts, but the route score has dropped to −0.11, below the required 0. Only a watch flag remains.');
 if(w.segment==='OFF_ROUTE')return tr('分段核对认为偏离，当前要求被标记为争议。基础疑点尚未出现，单凭分段冲突不报警。','The segment check disputes the active item. Without a base concern, this segment finding alone does not trigger an alert.');
 if(w.changes.some(([,state])=>state==='confirmed'))return tr('分段核对支持更长的原文前缀。指令记忆更新已确认的要求，本窗没有足够的偏航证据。','A segment check supports a longer prefix. Memory confirms the covered requirements. The window lacks sufficient evidence for an alert.');
 if(w.read.route==='risk')return tr('基础读图提示风险，但其他判断尚未形成足够的偏航证据。保留原始观察。','The local reading suggests risk without enough corroboration for a flag. The observation remains available.');
 return tr('本窗没有足够的偏航证据。保留当前要求和观察，等待后续核对。','Insufficient evidence of a deviation. Retain the current requirement and observations for further checks.');
}
function peekMove(w){
 const seq=w.moves.split('').map((m,i)=>`<span class="mv ${w.motions[i]==='advanced'?'teal':w.motions[i]==='rotation'?'blue':'slate'}" title="${fr(w.s+i+1)} · ${wordMove(m)} · ${show(motions[w.motions[i]])}">${motionIcon(m,15)}</span>`).join('');
 return `<div class="action-line">${seq}${w.stop?tag(tr('拟停','STOP'),'slate'):''}</div>`;
}
function memoryPanel(rec,w){
 let clauses=S.en?rec.clauses:rec.clauseszh;
 const lastPlaces=w.places.slice(-6);
 const placeDots=lastPlaces.map(([id,v,start,end],i)=>`<span class="node" title="${tr('到访','Visit')} V${v} · ${start}–${end}">P${id}</span>`).join(ic('arrow',13));
 return `<div class="mem-lines">
 <div class="teal"><h4>${ic('time',17)}${tr('时间','Time')}</h4><div>${tr(`本窗 ${w.moves.length} 个动作，确认前移 ${w.ok} 次，累计 ${w.travel} 次。`,`${w.moves.length} actions, ${w.ok} observed advances now, ${w.travel} in total.`)}${peekMove(w)}</div></div>
 <div class="blue"><h4>${ic('map',17)}${tr('空间','Space')}</h4><div>${tr(`地点 P${w.place} · 到访 V${w.visit} · 视图 #${w.view}`,`Place P${w.place} · Visit V${w.visit} · View #${w.view}`)}<div class="place-line">${w.places.length>6?'…':''}${placeDots}</div></div></div>
 <div class="violet"><h4>${ic('text',17)}${tr('指令','Task')}</h4><div class="clause-list">${clauses.map((cl,i)=>`<div class="${w.active===i?'active-clause':''}"><span>${pad(i+1)}</span><span>${esc(cl)}</span>${stateLabel(w.states[i])}</div>`).join('')}</div></div></div>
 <small>${tr('高亮第一条尚未确认的要求。P 是局部地点编号，一个房间可能有多个编号。','The first unconfirmed requirement is highlighted. P indexes local places, possibly several per room.')}</small>`;
}
function readPanel(w){
 return `<div class="readings"><h4>${tr('Qwen 看到了什么？','What did Qwen observe?')}</h4><p>${esc(tr(w.zh[0],w.read.observed))}</p>
 <h4>${tr('它认为下一项要求是什么？','What does it think comes next?')}</h4><p>${esc(tr(w.zh[1],w.read.next_requirement))}</p>
 ${kv([[tr('基础读图 · 路线','Base read · route'),readable(w.read.route)],[tr('基础读图 · 若现在停止','Base read · if stopping now'),readable(w.read.stop)],[tr('独立分段核对','Separate segment check'),readable(w.segment)]])}
 ${note(tr('按当窗回答展示，包括可能的方向错误。分段核对和基础读图可能给出不同意见。','Readings are preserved, including potential directional mistakes. Segment and local readings can disagree.'))}</div>`;
}
function requestPanel(w){
 return `<div class="request-list">${w.requests.map((q,j)=>`<button data-do="req" data-v="${j}" aria-pressed="${bool(S.source===j)}"><span class="mono">${pad(j+1)}</span><span>${show(jobNames[q.type])}</span><small>${tr(`${q.ids.length} 帧`,`${q.ids.length} frames`)}</small><b>${q.seconds.toFixed(2)} s</b>${ic('next',14)}</button>`).join('')}</div>
 <p class="billing">${tr(`截至此帧共 ${w.reqtotal} 次请求，累计 ${w.sec.toFixed(2)} 秒。`,`Through this frame, ${w.reqtotal} requests took ${w.sec.toFixed(2)} seconds in total.`)}</p>
 ${note(tr('选择一行，下方会显示这一次请求实际使用的图片和帧号。耗时含排队与重试。','Choose a row to see the exact images and frame IDs sent in that request below. Timings include queueing and retries.'))}`;
}
function framesPanel(rec,w){
 const model=S.source>=0,call=w.requests[S.source],ids=model?call.ids:w.evidence.frames;
 const title=model?tr('实际发送给 Qwen 的画面','Frames sent to Qwen')+' · '+show(jobNames[call.type]):tr('记忆检索出的证据帧','Frames retrieved from memory');
 return `<div class="frame-title"><h4>${title}</h4>${model?`<button class="link" data-do="req" data-v="-1">${tr('查看记忆取帧','Show memory frames')}${ic('replay',15)}</button>`:`<button class="link" data-do="req" data-v="0">${tr('对照基础读图','Compare base inputs')}${ic('arrow',15)}</button>`}</div>
 <div class="gallery">${ids.map((t,i)=>`<button data-do="thumb" data-v="${i}" aria-label="${fr(t)}" class="photo"><img src="${rec.pics[t]}" loading="lazy" alt="${fr(t)}"><span>${fr(t)}</span></button>`).join('')}</div>
 <small>${model?tr('按请求中的原始顺序列出。不同问题各自选帧，可以和记忆快照不同。','Shown in the order sent. Different questions may use different views from the memory snapshot.'):tr('优先保留当前、进度锚点、转向、冲突和重访等线索，去重后最多 8 帧。各次模型请求另有自己的取帧记录。','Up to eight distinct frames prioritize the current view, progress anchor, turns, conflicts and returns. Each model request has its own frame list.')}</small>`;
}


function logDetails(rec,w){
 const counts=tr(`${w.nplace} 个地点 / ${w.nvisit} 次到访 / ${w.nview} 个视图`,`${w.nplace} places / ${w.nvisit} visits / ${w.nview} views`);
 const fields=[
 [tr('判定帧 / 观察截止帧','Decision / observation frame'),w.t+' / '+w.t],
 [tr('控制生效帧','Control change'),tr('无接管','None')],
 [tr('进度锚点','Progress anchor'),fr(w.anchor)],
 [tr('累计空间记录','Map so far'),counts],
 [tr('看见 / 走过 / 受阻 / 存疑的边','Seen / traversed / blocked / uncertain edges'),['seen','traversed','blocked','uncertain'].map(k=>w.edges[k]||0).join(' / ')],
 [tr('活动要求的支持帧','Active item · support frames'),w.support.join(', ')||'—'],
 [tr('活动要求的反证帧','Active item · counterevidence'),w.against.join(', ')||'—'],
 [tr('活动要求发生争议的窗口','Disputed windows for the active item'),w.evidence.conflict_windows],
 [tr('冲突后新增的前移证据帧','Fresh advance frames after conflict'),w.evidence.conflict_travel],
 [tr('当前报警分支','Current alert branch'),w.decision.reason?`<code>${w.decision.reason}</code>`:'—']
 ];
 return extra('recordDetail',tr('展开本窗的证据索引','Expand this window’s evidence index'),kv(fields,'trace-details'));
}
function replay(){
 const rec=recordings[S.sample],w=rec.windows[S.index];
 if(S.source>=w.requests.length)S.source=0;
 const [r,c,icon]=result(w);
 const choices=recordings.map((a,i)=>`<button data-do="case" data-v="${i}" aria-pressed="${bool(i===S.sample)}"><small>${labelExpert(a.expert)} · ${a.id}</small><b>${show(caseNames[i])}</b></button>`).join('');
 const js=highlights[S.sample],highlight=rec.first==null?tr('查看疑点','Jump to watch'):tr('跳到首报','First alert');
 const steps=rec.windows.map((p,i)=>`<button class="mark ${result(p)[1]}" data-do="at" data-v="${i}" aria-label="${fr(p.t)+' · '+result(p)[0]}" title="${fr(p.t)+' · '+result(p)[0]}" aria-pressed="${bool(i===S.index)}"><span></span><small>${p.t}</small></button>`).join('');
 const verdict=rec.success?tr('原任务成功','Original success'):tr('原任务失败','Original failure');
 const caveat=[tr('首报后沿原轨迹继续观察。即使后续窗口放行，本条仍计入失败检出。','The recording continues beyond the first alert. Later clear windows do not erase this failure detection.'),tr('正式报警只发生在专家提出停止时，计入总检出，未计入拟停前检出。','The only alert is at proposed STOP. It counts toward total detections, but not pre-STOP detections.'),tr('第 29 帧的疑点没有升级。这条成功轨迹只在宽口径下计入。','The concern at frame 29 never escalates. This success is flagged only under the broad definition.'),tr('专家按任务计分已成功，规则仍认为它正在进入房间。该例计入成功报警，提示终点语义与任务得分可能有差异。','The expert succeeded by the task metric, while the rule still sees an approach. This counts as an alert on a success. Endpoint semantics and the task metric may differ.')][S.sample];
 $('replay').innerHTML=sectionTitle(4,tr('逐窗回放真实轨迹','Replay the actual checkpoints'),tr('选择一条 OpenNav-100 开发轨迹。默认定位到关键窗口，可从头播放，也可点击下方帧号跳转。','Select an OpenNav-100 development recording. Start at the key window, play from the beginning or select a frame number.'))+
 `<div class="card replay-card"><div class="case-tabs">${choices}</div>
 <div class="instruction">${ic('text',19)}<div><b>${tr('原始指令','Original instruction')}</b><p>${esc(tr(rec.zh,rec.instruction))}</p></div></div>
 <div class="replay-grid"><div class="stage">
   <div class="view-title"><b>${fr(w.t)} · ${w.stop?tr('拟停检查','Proposed STOP'):tr('途中检查','In motion')}</b>
   <span>${tr('检查窗口','Window')} ${S.index+1} / ${rec.windows.length}</span></div>
   <button class="photo current-view" data-do="mainpic" aria-label="${tr('放大当前画面','Expand current view')}"><img src="${rec.pics[w.t]}" alt="${fr(w.t)}">${ic('zoom',18)}</button>
   <div class="caption">${ic('time',15)}${show(reasons[w.trigger])} · ${tr(`本窗 ${w.requests.length} 次请求`,`${w.requests.length} requests`)}</div>
   <div class="scrub">${steps}</div>
   <div class="player"><div class="player-actions"><button class="outline" data-do="delta" data-v="-1" aria-label="${tr('上一窗','Previous window')}" ${!S.index?'disabled':''}>${ic('prev',19)}</button>
   <button class="primary" data-do="play">${ic(S.playing?'pause':'play',17)}${S.playing?tr('暂停','Pause'):S.index===rec.windows.length-1?tr('重播','Replay'):tr('播放','Play')}</button>
   <button class="outline" data-do="delta" data-v="1" aria-label="${tr('下一窗','Next window')}" ${S.index===rec.windows.length-1?'disabled':''}>${ic('next',19)}</button></div>
   <div><button class="link" data-do="fromstart">${ic('replay',15)}${tr('从头播放','Play all')}</button><button class="link" data-do="at" data-v="${js}">${highlight}</button></div></div>
 </div><div class="window-data">
 <div class="verdict ${c}" role="status"><div>${ic(icon,18)}<b>${r}</b>${w.t===rec.first?tag(tr('首次','First alert'),c):''}</div>
 <p>${explanation(S.sample,w)}</p></div>
 ${bar('panel',[['memory',tr('记忆快照','Memory')],['read',tr('Qwen 读图','Qwen read')],['calls',tr('请求明细','Requests')+' · '+w.requests.length]],S.panel,'subtabs')}
 <div id="read-panel">${S.panel==='memory'?memoryPanel(rec,w):S.panel==='read'?readPanel(w):requestPanel(w)}</div></div></div>
 <div id="evidence">${framesPanel(rec,w)}</div>
 <div class="more-log">${logDetails(rec,w)}</div>
 <div class="post-result">${ic('flag',19)}<div><b>${tr('事后计分','Post-run evaluation')} · ${verdict}</b><span>${tr('未输入检测器','Hidden from detector')}</span><p>${caveat}</p></div></div></div>
 ${note(tr('回放取自既有录制和问答。中文为逐条译文，切换 English 可以核对原文。首报后仍按原轨迹播放，没有执行恢复动作。','Recordings and answers come from the archive. Chinese translations align with each English response. The original trajectory continues after an alert without recovery actions.'))}`;
}
function openPhoto(collection,idx,label){
 S.focus={collection,idx,label};drawPhoto();
 if(!$('lightbox').open)$('lightbox').showModal();
}
function drawPhoto(){
 const {collection,idx,label}=S.focus, item=collection[idx],more=collection.length>1;
 $('lightbox').innerHTML=`<div class="light-top"><b>${label} · ${fr(item.t)}</b><button data-do="close" aria-label="${tr('关闭','Close')}">${ic('close',22)}</button></div>
 <img alt="${fr(item.t)}" src="${item.pic}">
 ${more?`<div class="light-tools"><button data-do="larger" data-v="-1" ${idx===0?'disabled':''}>${ic('prev',17)}${tr('上一张','Previous')}</button><span>${idx+1} / ${collection.length}</span><button data-do="larger" data-v="1" ${idx+1===collection.length?'disabled':''}>${tr('下一张','Next')}${ic('next',17)}</button></div>`:''}`;
}


function metricBox(name,early,total,broad,n,tone){
 const pct=x=>(100*x/n).toFixed(2);
 const count=x=>`<span>${x} / ${n}</span>`;
 const meter=(x,sty)=>`<span class="meter"><i class="${sty}" style="width:${pct(x)}%"></i></span>`;
 return `<div class="metric ${tone}"><div class="metric-head"><div><h3>${name}</h3><span>${tr('严格口径','Strict')} · ${total} / ${n}</span></div><b>${pct(total)}<small>%</small></b></div>
 <div class="bigmeter" role="img" aria-label="${name} ${pct(total)}%"><i style="width:${pct(early)}%"></i><i style="width:${pct(total-early)}%"></i></div>
 <div class="legend"><div><i></i>${tr('拟停前','Before STOP')} <b>${early}</b></div><div><i></i>${tr('仅拟停','STOP only')} <b>${total-early}</b></div><div><i></i>${tr('无报警','No alert')} <b>${n-total}</b></div></div>
 <div class="smallmeter"><span>${tr('拟停前','Before STOP')}</span>${meter(early,'solid')}${count(early)}<b>${pct(early)}%</b></div>
 <div class="smallmeter"><span>${tr('宽口径','Broad')}</span>${meter(broad,'light')}${count(broad)}<b>${pct(broad)}%</b></div></div>`;
}
function stats(){
 const m=archive.stats.find(r=>r.group===S.group&&r.expert===S.split),both=S.split==='both';
 const role=S.group==='F'?tr('留出检验','Held out'):S.group==='open'?tr('开发集','Development'):tr('回顾集','Retrospective');
 const expl=S.group==='F'?tr('F 在锁定各版本后才计分，选定 M13-lite 时已看过结果。它检验本轮规则向新路线迁移的表现，部分房屋仍有重叠。','F was scored after versions were frozen. M13-lite was selected after the scores were visible. This tests transfer to new routes for this round, with some overlapping houses.'):S.group==='open'?tr('OpenNav-100 用于开发和复盘。页面上方的四条回放取自这一批。','OpenNav-100 was used for development and case review. The four recordings come from this group.'):tr('RxR D 和 E 各有 150 条路线。此前的汇总结果影响过规则设计，只用于回顾。','RxR D and E have 150 routes each. Earlier aggregate results informed rule design, so these groups are retrospective.');
 const cost=[
  [tr('检查窗口 / 条','Windows per run'),(+m.nwindows/m.trajectories).toFixed(2)],
  [tr('Qwen 请求 / 条','Requests per run'),(+m.calls).toFixed(2)],
  [tr('累计请求耗时 / 条','Service time per run'),(+m.mean_service_s).toFixed(2)+' s'],
  [tr('原任务成功率','Original SR'),m.sr_pct+'%'],
  [tr('原任务 SPL','Original SPL'),(+m.mean_spl).toFixed(4)]
 ];
 $('results').innerHTML=sectionTitle(5,tr('报警落在哪些轨迹上？','Which trajectories are flagged?'),tr('每条轨迹最多计一次。严格口径统计正式报警，宽口径还纳入仅存疑的轨迹。','Count a trajectory once. The strict metric counts alerts. The broad metric includes watch-only recordings.'))+
 `<div class="card stats-card"><div class="rule-controls">${bar('group',[['open','OpenNav-100'],['D','RxR D'],['E','RxR E'],['F','RxR F']],S.group)}
 ${bar('split',[['both',tr('合计','Both')],['streamvln','StreamVLN'],['asena','ASENA']],S.split)}</div>
 <div class="scope">${tag(role,S.group==='F'?'teal':'slate')}<span>${tr(`${m.scenes} 个场景 · ${m.routes} 条路线 × ${both?2:1} 位专家 = ${m.trajectories} 条轨迹`,`${m.scenes} scenes · ${m.routes} routes × ${both?'2 experts':'1 expert'} = ${m.trajectories} trajectories`)}</span></div>
 <div class="meters">${metricBox(tr('失败检出率','Failed runs flagged'),+m.early_hits,+m.hits,+m.wide_hits,+m.failures,'teal')}
 ${metricBox(tr('成功轨迹报警率','Successful runs flagged'),+m.early_alerts,+m.alerts,+m.wide_alerts,+m.sr_n,'amber')}</div>
 <div class="costs">${cost.map(([t,v])=>`<div><small>${t}</small><b>${v}</b></div>`).join('')}</div>
 <div class="metric-notes">${note(expl)}
 ${extra('metricHelp',tr('怎样理解分母和耗时？','How are rates and times defined?'),`<p>${tr(`分别用 ${m.failures} 条原生失败轨迹、${m.sr_n} 条原生成功轨迹作分母。拟停前与仅拟停两部分相加得到严格口径的报警总数。失败可能源于停止不准，成功轨迹也可能有短暂偏离。这些比例衡量轨迹级关联，无法替代逐事件的人工偏航标注。`,`The denominators are ${m.failures} original failures and ${m.sr_n} original successes. Pre-STOP and STOP-only alerts sum to the strict count. Failure may reflect a poor stop, and a successful run may include a temporary deviation. These trajectory statistics cannot establish event-level precision or recall.`)}</p>
 <p>${tr(`该组共 ${m.nwindows} 个检查窗口。每条轨迹累计请求耗时的中位数为 ${(+m.p50_service_s).toFixed(2)} 秒，P90 为 ${(+m.p90_service_s).toFixed(2)} 秒。包含排队和重试，不含冷启动、仿真和本地计算。SR 是任务成功率，SPL 是按路径效率加权的成功率。全程只做监督，原始导航成绩保持不变。`,`This selection has ${m.nwindows} checkpoints. Median cumulative service time is ${(+m.p50_service_s).toFixed(2)} s per trajectory, with a 90th percentile of ${(+m.p90_service_s).toFixed(2)} s. It includes queues and retries, excluding cold starts, simulation and local processing. SR is the task success rate. SPL weights success by path efficiency. Offline monitoring leaves navigation scores unchanged.`)}</p>`)}</div></div>
 <div class="card takeaway"><div>${ic('map',21)}<div><h4>${tr('空间记忆的作用有多大？','How much do place associations help?')}</h4>
 <p>${tr('四批共 1,100 条轨迹。单独关闭跨到访关联后，每条轨迹是否报警、首次报警帧都没有改变。局部地点和通行证据仍用于判断冲突，现有结果无法证明关联旧地点本身提升了检出率。','Across 1,100 trajectories, disabling cross-visit linking alone left alert decisions and first-alert frames unchanged. Local places and travel evidence still inform conflicts. A gain from matching old places alone remains unproven.')}</p></div></div>
 <div>${ic('lock',21)}<div><h4>${tr('报警之后会做什么？','What happens after an alert?')}</h4><p>${tr('首次报警时保存一份只读快照，包含进度锚点、争议要求、地点、到访、出口和证据帧。它可供未来的恢复模块查询。当前版本不接管、不回退、不执行 RSI。','The first alert saves a read-only snapshot with the progress anchor, disputed requirements, places, visits, exits and evidence frames. A future recovery module can query it. There is no takeover, backtracking or RSI in this version.')}</p></div></div></div>`;
 $('foot').innerHTML=`<div>${logo}<div><strong>EvoRecoveryNav · M13-lite</strong><small>${tr('固定版 · 2026-12-17 · 离线监督 · 原生种子 100','Frozen 2026-12-17 · Offline monitoring · Native seed 100')}</small></div></div><a href="#architecture" class="link">${tr('回到架构图','Back to diagram')}${ic('forward',16)}</a>`;
}

let timer=null,activeSection='architecture';
function styleNav(){
 let current='architecture';
 for(const [key] of labels){
  if($(key).getBoundingClientRect().top<=$('mast').offsetHeight+60)current=key;
 }
 if(innerHeight+scrollY>=document.documentElement.scrollHeight-2)current='results';
 activeSection=current;
 for(const a of document.querySelectorAll('[data-anchor]')){
  if(a.dataset.anchor===current)a.setAttribute('aria-current','location');
  else a.removeAttribute('aria-current');
 }
}
function redraw(){mast();architecture();triggers();rules();replay();stats();styleNav()}

function stopPlay(){
 clearInterval(timer);
 timer=null;
 S.playing=false;
}
function play(fromBeginning){
 if(S.playing&&!fromBeginning){stopPlay();replay();return}
 stopPlay();
 if(fromBeginning||S.index===recordings[S.sample].windows.length-1)S.index=0;
 S.playing=true;
 S.source=S.panel==='calls'?0:-1;
 replay();
 timer=setInterval(()=>{
  const open=$('recordDetail').open;
  S.index++;
  if(S.index>=recordings[S.sample].windows.length-1)stopPlay();
  replay();
  $('recordDetail').open=open;
 },2500);
}
function setRecording(n,j){
 stopPlay();S.sample=n;S.index=j;S.source=-1;S.panel='memory';
 replay();
}
function restoreFocus(k,v){
 if(k==='play'||k==='fromstart'){document.querySelector('[data-do="play"]')?.focus({preventScroll:true});return}
 const b=Array.from(document.querySelectorAll('[data-do="'+k+'"]')).find(el=>el.dataset.v===v&&!el.disabled);
 if(b)b.focus({preventScroll:true});
}
function handle(e){
 const btn=e.target.closest('button[data-do]');
 if(!btn||btn.disabled)return;
 const {do:k,v}=btn.dataset,n=Number(v);
 const opens=[...document.querySelectorAll('details[open]')].map(d=>d.id);
 const old=recordings[S.sample],win=old.windows[S.index];
 const keyboard=e.detail===0;
 if(['at','delta','panel','mainpic','req','thumb','proof','pair','lang','case'].includes(k)&&S.playing){
  stopPlay();replay();
 }
 if(k==='lang'){
  if((v==='en')===S.en)return;
  let anchor=activeSection;
  const off=$(anchor).getBoundingClientRect().top;
  S.en=v==='en';redraw();
  for(let id of opens)if($(id))$(id).open=true;
  window.scrollBy({top:$(anchor).getBoundingClientRect().top-off,behavior:'instant'});
 }else if(k==='memory'){
  S.mem=n;architecture();
  if(innerWidth<800&&$('detail').getBoundingClientRect().top>innerHeight*.66)document.querySelector('.bankcol').scrollIntoView({block:'start'});
 }else if(['action','undo','preset','replay'].includes(k)){
  S.actions=k==='action'?S.actions+v:k==='undo'?S.actions.slice(0,-1):k==='preset'?v:'';
  triggers();
 }else if(['judge','compare','expert'].includes(k)){
  S[k]=k==='compare'?n:v;rules();
 }else if(k==='jump'){
  setRecording(...v.split('-').map(Number));$('replay').scrollIntoView({block:'start'});return;
 }else if(k==='case'){setRecording(n,highlights[n])}
 else if(k==='at'||k==='delta'){
  S.index=Math.min(old.windows.length-1,Math.max(0,k==='at'?n:S.index+n));
  S.source=S.panel==='calls'?0:-1;replay();
 }else if(k==='panel'){S.panel=v;S.source=v==='calls'?0:-1;replay()}
 else if(k==='req'){
  S.source=n;
  if(n>=0)S.panel='calls';
  replay();
  if(n>=0){
   const list=document.querySelector('.request-list'),sel=list.children[n];
   list.scrollTop=Math.max(0,sel.offsetTop-list.offsetTop-list.clientHeight*.35);
  }
 }else if(k==='play'||k==='fromstart')play(k==='fromstart');
 else if(k==='split'||k==='group'){S[k]=v;stats()}
 else if(k==='proof'||k==='mainpic'||k==='thumb'){
  const [sample,j]=k==='proof'?v.split('-').map(Number):[S.sample,S.index],rec=recordings[sample],w=rec.windows[j];
  const ids=k==='thumb'?(S.source<0?w.evidence.frames:w.requests[S.source].ids):[w.t];
  openPhoto(ids.map(t=>({t,pic:rec.pics[t]})),k==='thumb'?n:0,'OpenNav '+rec.id);return;
 }else if(k==='pair'){
  const p=archive.returnPair;
  openPhoto(p.frames.map((t,j)=>({t,pic:p.pics[j]})),n,'OpenNav 191');return;
 }else if(k==='close'){$('lightbox').close();return}
 else if(k==='larger'){S.focus.idx+=n;drawPhoto();if(keyboard)restoreFocus(k,v);return}
 for(let id of opens)if($(id)&&!(k==='memory'&&id==='memMore')&&!(k==='case'&&id==='recordDetail'))$(id).open=true;
 if(keyboard)restoreFocus(k,v);
 styleNav();
}
document.addEventListener('click',handle);
$('lightbox').addEventListener('click',e=>{
 if(e.target!==$('lightbox'))return;
 const box=e.target.getBoundingClientRect();
 if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)$('lightbox').close();
});
$('lightbox').addEventListener('close',()=>{S.focus=null;$('lightbox').replaceChildren()});
document.addEventListener('keydown',e=>{
 if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
 const by=e.key==='ArrowLeft'?-1:1;
 if($('lightbox').open){
  e.preventDefault();S.focus.idx=Math.max(0,Math.min(S.focus.collection.length-1,S.focus.idx+by));drawPhoto();return;
 }
 if(activeSection==='replay'&&e.target.closest('.stage')){
  e.preventDefault();document.querySelector('[data-do="delta"][data-v="'+by+'"]').click();
  document.querySelector('.mark[aria-pressed=true]').focus({preventScroll:true});
 }
});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&S.playing){stopPlay();replay()}});
window.addEventListener('scroll',styleNav,{passive:true});
window.addEventListener('resize',styleNav);
redraw();
if(labels.some(([id])=>location.hash==='#'+id))$(location.hash.slice(1)).scrollIntoView({behavior:'instant'});

