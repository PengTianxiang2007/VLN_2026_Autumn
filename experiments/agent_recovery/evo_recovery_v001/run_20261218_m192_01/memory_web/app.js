"use strict";
const $=q=>document.getElementById(q), cases=DATA.cases, X=(a,b)=>en?b:a, esc=v=>String(v??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch])), txt=s=>s?esc(en?s:DATA.zh[s]):'';
const paths={
  cam:'M4 7h3l2-3h6l2 3h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2ZM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z',
  grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  map:'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15',
  check:'M4 12l5 5L20 6', prev:'M15 5l-7 7 7 7',next:'M9 5l7 7-7 7', down:'M5 9l7 7 7-7',close:'M5 5l14 14M5 19L19 5',
  plus:'M5 12h14M12 5v14',minus:'M5 12h14',fit:'M4 9V4h5M15 4h5v5M4 15v5h5M20 15v5h-5',
  full:'M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6M3 3l6 6m6 0 6-6M3 21l6-6m6 0 6 6',
  download:'M4 15v5h16v-5M12 3v12m-5-5 5 5 5-5',
  stats:'M3 20h18M6 16V9m6 7V4m6 12v-5',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 5 2c-1 1-2 1-2 3M12 17h.01',
  list:'M9 5h12M9 12h12M9 19h12M3 5l1 1 2-3M3 12l1 1 2-3M3 19h3',
  fork:'M12 21v-6c0-5 8-5 8-10m-4 3 4-4 3 4M12 16c0-6-8-6-8-11M1 8l3-4 4 4',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 6v6l4 2',
  pulse:'M1 12h5l3-7 5 14 3-7h6',
  eye:'M2 12C7 2 17 2 22 12 17 22 7 22 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
  segments:'M3 8V6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v2M3 16v2a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-2M1 12h22M8 4v16M16 4v16',
  flag:'M5 21V4c6-4 9 4 15 0v10c-6 4-9-4-15 0',back:'M19 5l-10 7 10 7zM5 5v14',forward:'M5 5l10 7-10 7zM19 5v14',up:'M5 14l7-7 7 7',play:'M7 4l13 8-13 8z',pause:'M7 5h3v14H7zM15 5h3v14h-3z',
  mark:'M19 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V5M7 12l3 3 10-10',
  bell:'M4 17h16c-3-3-2-5-2-8a6 6 0 0 0-12 0c0 3 1 5-2 8zM10 20a2 2 0 0 0 4 0',
  go:'M4 12h16m-6-6 6 6-6 6',reload:'M4 11a8 8 0 1 1 1 6M4 5v6h6'
};
const I=(k,s=17)=>`<svg aria-hidden="true" width="${s}" height="${s}" viewBox="0 0 24 24" fill="${['pause','play'].includes(k)?'currentColor':'none'}" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`;
const logo='<svg class="mark" width="30" height="30" viewBox="0 0 32 32" fill="none" aria-hidden="true"><path d="M7 24L12 11 17.5 18 24 8" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6.5" cy="24" r="3.7" stroke="white" fill="#102638" stroke-width="2.3"/><path d="M18 8L28 2 26 14 23 9Z" fill="white"/></svg>';
const put=(id,html)=>$(id).innerHTML=html;
const btn=(go,body,cls='',title='',extra='')=>`<button data-go="${go}" class="${cls}" ${title?'title="'+esc(title)+'" aria-label="'+esc(title)+'"':''} ${extra}>${body}</button>`;
const icon=(go,k,t,other='',cls='icon')=>btn(go,I(k),cls,t,other);
const tag=(s,cls,ico)=>`<span class="tag ${cls}">${ico?I(ico,14):'<i class="dot"></i>'}${s}</span>`;
const frameLink=(f,g='frame',more='',title='')=>btn(g+':'+f,'F'+f+more,'chip'+(f===frame&&g==='frame'?' on':''),title||X('跳到帧 ','Go to frame ')+f);
const media=EMBED||{},loading=new Set();
const STORE='EvoRecoveryNav-M192-Memory20-v1';
let ix=0,c=cases[0],frame=0,row=null,ri=-1,forks=[],en=false,rate=2,timer=null,dialogState=null,labels={},persistent=true;
let showForks=true,showPath=true,showRest=false,inspectAll=false;
let drawerFilter='all',expertFilter='all',search='',transient='';
const last=(a=c)=>a.map.track.length-1;
function records(a=c,t=frame){
 const found=new Map();
 for(const r of a.rows)if(r.end<=t)for(const f of r.forks)found.set(f.at,{...f,when:r.end,first:found.get(f.at)?.first??r.end});
 return Array.from(found.values());
}
function syncMemory(){
 ri=-1;c.rows.forEach((r,i)=>{if(r.end<=frame)ri=i});row=c.rows[ri];forks=records();
}
const stageLabel=stage=>({
 A:X('仍在正确路线上，离终点还超过 3 米','On route, more than 3 m to go'),
 B:X('已到达或距目标不超过 3 米','At the destination or within 3 m'),
 C:X('走错分支、进错房间、错误折返或受阻','Wrong branch or room, wrong reversal or stuck'),
 D:X('错过转向或目标，且正在远离','Missed a turn or goal and moving away')
})[stage];
const judgement=r=>r.verdict==='ok'?(r.stop?X('接受停止','Accept STOP'):X('符合路线','On route')):r.verdict==='off'?(r.stop?X('停止有误','Reject STOP'):X('偏离路线','Off route')):X('证据不足','Unclear');
const status=r=>r.alarm?'alarm':r.verdict;
const alarmName=r=>r.alarm?(r.stop?X('停止报警','STOP alarm'):X('途中报警','Route alarm')):X('未报警','No alarm');
const action=id=>[X('停止','Stop'),X('前进','Forward'),X('左转','Turn left'),X('右转','Turn right')][id]||X('起点','Start');
const title=(i,t)=>`<h3 class="title">${I(i,18)}${t}</h3>`;
const kind=a=>a.success?a.first==null?'tn':'fp':a.first==null?'fn':'tp';
function summaryTags(a){
 return tag(a.success?X('导航成功','Success'):X('导航失败','Failure'),a.success?'good':'bad')+
 (a.first==null?tag(X('全程未报警','No alarms'),a.success?'quiet':'warn'):btn('frame:'+a.first,I('bell',14)+X('首次报警 ','First alarm ')+'F'+a.first,'tag '+(a.success?'warn':'bad')));
}
function words(){return `<div class="lang"><button data-go="zh" class="${en?'':'active'}">中文</button><button data-go="en" class="${en?'active':''}">English</button></div>`}
function topbar(){
 document.documentElement.lang=en?'en':'zh-CN';document.title=X('M192 · 导航记忆回放','M192 · Navigation memory replay')+' | EvoRecoveryNav';
 const offline=X('下载单文件 HTML 压缩包','Download single-file HTML in a ZIP');
 put('mast',`<div class="brand">${logo}<strong>EvoRecoveryNav</strong><i class="vline"></i><h1>${X('导航记忆回放','Memory replay')}</h1><span class="version">M192</span></div>
 <div class="tools">${btn('stats',I('stats')+'<span class="hide-sm">'+X('全量表现','Results')+'</span>','',X('完整 200 条轨迹表现','All 200 trajectories'))}
 ${btn('ratings',I('mark')+'<span class="hide-sm">'+X('我的核对','My reviews')+'</span><i class="tinycount">'+Object.keys(labels).length+'</i>','',X('核对记录与导出','Review log and export'))}
 ${EMBED?'':'<a href="'+ARCHIVE+'" download title="'+offline+'" aria-label="'+offline+'">'+I('download')+'<span class="hide-md">'+X('离线版','Offline')+'</span></a>'}
 ${icon('help','help',X('阅读指南','How to read'),'','helpIcon')} <i class="vline"></i>${words()}</div>`)
}
function overview(){
 put('overview',`<div class="casebar"><div class="casepick">
 ${icon('caseprev','prev',X('上一个案例','Previous case'))}${btn('cases',I('grid',15)+X('案例','Case')+' <b>'+String(ix+1).padStart(2,'0')+' <span>/ 20</span></b>'+I('down',13),'pick',X('打开全部 20 个案例','Browse all 20 cases'))}${icon('casenext','next',X('下一个案例','Next case'))}</div>
 <h2>${c.expert} <span class="key">#${c.id}</span></h2>
 <div class="meta">${summaryTags(c)} <span class="small muted">${last()} ${X('步','steps')} · ${c.rows.length} ${X('次监督','reviews')}</span></div>
 <div class="grow"></div><div class="scope"><b>OpenNav-100</b> <span>· ${X('纯监督','Monitor only')}</span><span class="part">· ${X('无恢复','No recovery')}</span></div></div>
 <div class="overviewtext"><strong>${X('原始指令','Instruction')}</strong><p>${txt(c.instruction)}</p></div>
 <div class="hint"><span class="topic">${I('eye',16)} ${c.issue[+en]}</span><span class="explain">${c.hint[+en]}</span><div class="focuslinks">${c.inspect.map(f=>frameLink(f)).join('')}</div></div>`)
}
function supply(key,arr){
 media[key]=arr;loading.delete(key);if(key===c.key){loadImages();photoStatus()}
}
function photoStatus(){
 put('mediaStatus',media[c.key]?'':(loading.has(c.key)?X('正在加载本条路线…','Loading this route…'):X('未载入，点击重试','Could not load · retry')))
}
function ensureMedia(){
 const k=c.key;
 if(media[k]||loading.has(k))return;
 loading.add(k);const s=document.createElement('script');s.src=k+'.js';
 s.onload=()=>s.remove();s.onerror=()=>{loading.delete(k);s.remove();if(k===c.key)photoStatus()};document.head.append(s)
}
function loadImages(){
 const list=media[c.key];document.querySelectorAll('[data-img]').forEach(img=>{
  const id=+img.dataset.img, ref=list?.[id]||(id===c.focus?c.cover:null);
  if(ref){if(img.dataset.loaded!==c.key+'/'+id){img.src=ref;img.dataset.loaded=c.key+'/'+id}}
  else {img.removeAttribute('src');delete img.dataset.loaded}
 });
}
function still(f){return `<img data-img="${f}" alt="${c.expert} #${c.id} · F${f}">`}
function camera(){
 put('camHead',title('cam',X('第一人称观测','First-person view'))+`<span class="mono">F${frame} <span class="muted">/ ${last()}</span></span>`);
 $('viewer').setAttribute('aria-label',X('放大当前画面','Enlarge view'));$('front').dataset.img=frame;$('front').alt=c.expert+' #'+c.id+' · F'+frame;
 const t=c.map.track[frame];put('action',frame===0?X('起点','Start'):(X('上一步 · ','Last · ')+action(t[4])+(t[5]?X(' · 碰撞',' · Collision'):'')+(frame===last()?X('　拟停止',' · STOP proposed'):'')));
 put('zoomPic',I('full',15));photoStatus()
}
function controls(){
 const sliderTitle=X('按帧回放','Replay frame');
 put('playback',`<div class="seek"><div class="rail"><i id="barFill"></i></div>${c.rows.map(r=>'<i class="markat '+status(r)+'" style="left:'+r.end/last()*100+'%"></i>').join('')}<input type="range" min="0" max="${last()}" value="${frame}" step="1" id="scrub" aria-label="${sliderTitle}"></div>
 <div class="transport"><div class="controls">
 ${icon('play','play',X('播放或暂停','Play / pause'),'id="play"','primary play')}
 ${icon('previous','back',X('上次监督','Previous review'))}${icon('back','prev',X('上一帧','Previous frame'))}
 <span class="framecount" id="counter"></span>
 ${icon('step','next',X('下一帧','Next frame'))}${icon('following','forward',X('下次监督','Next review'))}
 <select id="speed" aria-label="${X('每秒帧数','Frames per second')}">${[1,2,4,8].map(n=>'<option value="'+n+'" '+(n===rate?'selected':'')+'>'+n+' '+X('帧/秒','fps')+'</option>').join('')}</select></div>
 <div class="jump">${btn('frame:0',X('起点','Start'))}${btn('frame:'+c.focus,I('eye',14)+X('核对点','Focus'),'focus')}${c.first==null?'':btn('frame:'+c.first,X('首次报警','Alarm'),'alertjump')}${btn('frame:'+last(),'STOP')}</div></div>`)
}
function counter(){
 $('scrub').value=frame;$('barFill').style.width=100*frame/last()+'%';
 put('counter',`<b>F${frame}</b> / ${last()}`);
 for(const [g,b] of [['back',!frame],['step',frame===last()],['previous',!frame],['following',frame===last()]])document.querySelector('#playback [data-go="'+g+'"]').disabled=b;
 put('play',I(timer?'pause':frame===last()?'reload':'play',16))
}
function labelId(type,f){return [c.key,type,f].join('|')}
const typeText=type=>({verdict:X('偏航判断','Verdict'),progress:X('语义进度','Progress'),fork:X('岔口记录','Fork record')})[type];
const rateText=r=>({yes:X('准确','Correct'),no:X('有误','Incorrect'),unsure:X('看不清','Unsure')})[r];
function check(type,f){
 const k=labelId(type,f);
 return `<div class="check"><span>${typeText(type)}${X('准确吗？',' accurate?')}</span><div class="rate">${['yes','no','unsure'].map(value=>btn('mark:'+type+':'+f,rateText(value),labels[k]===value?'chosen':'',X('再次点击可取消','Click again to clear'),'data-rate="'+value+'" aria-pressed="'+(labels[k]===value)+'"')).join('')}</div></div>`
}
function renderDecision(){
 let t=title('pulse',X('偏航判断','Deviation verdict'));
 if(!row){put('decision',t+'<div class="empty">'+X('尚未开始监督。第一次写入发生在 ','No review yet. The first write is at ')+frameLink(c.rows[0].end)+'</div>');return}
 const r=row, a=c.arrival;
 const explanation=r.stop?(r.alarm?X('拟停止时判错，立即报警。','A rejected STOP raises an immediate alarm.'):X('本次只复核终点，沿用上次的进度和岔口。','This STOP review preserves prior progress and forks.')):r.alarm?X('连续两次判断偏离，触发途中报警。','Two consecutive off-route judgements raise an alarm.'):r.verdict==='off'?X('第一次出现偏离，暂不报警，等待下一次监督。','First conflict. The next review can confirm it.'):r.verdict==='unclear'?X('证据不足时不报警。','An unclear verdict does not raise an alarm.'):X('本段通过。单次偏离不会延续到下一段。','This segment passes. Any prior conflict is cleared.');
 let body=`<div class="phead">${t}<span class="small muted">${frame===r.end?X('本次监督','Review'):X('最近监督','Last review')} ${frameLink(r.end)}</span></div>
 <div class="verdictLine"><span class="title">${tag(judgement(r),r.verdict)} ${r.stop?'STOP':'F'+r.start+' – F'+r.end}</span>${tag(alarmName(r),r.alarm?'bad':'quiet',r.alarm?'bell':null)}</div>`;
 if(r.stop){
  body+=`<p class="statement"><b>${X('模型判断','Model')} ${a.stage}</b> · ${stageLabel(a.stage)}</p>`;
  if(a.assessment)body+=`<p class="expl">${X('加看近段后认为还有明显距离。停止条件为“','Recent views suggest substantial distance left. Goal cue “')}${txt(a.goal)}”</p>`;
 }
 if(r.fact)body+=`<p class="statement">${txt(r.fact)} ${frameLink(r.evidence,'evidence',I('eye',13),X('看判断依据','See evidence'))}</p>`;
 body+=`<p class="expl">${explanation}</p>`;
 if(r.stop){
  const d=c.map.track[r.end][3],match=(r.verdict==='ok')===c.success;
  body+=`<div class="note ${match?'popnote':''}">${X('离线核对','Offline check')} · ${X('可行走距离','Path distance')} <b>${d.toFixed(2)} m</b> · ${match?X('停止判断与评分一致','Matches scoring'):X('停止判断和评分不一致','Disagrees with scoring')}</div>`;
 } else if(c.first!=null && r.end>c.first&&!r.alarm)body+=`<p class="expl">${X('本次未报警，全程首次报警在 ','First alarm earlier at ')}${frameLink(c.first)}</p>`;
 put('decision',body+check('verdict',r.end))
}

function renderProgress(){
 const n=row?.proof.length??0,total=c.tasks.length;
 let body=`<div class="phead">${title('list',X('语义进度','Task progress'))}${row?'<span class="count">'+X('模型已确认 ','Credited ')+'<b>'+n+'</b> / '+total+'</span>':''}</div>`;
 if(!row)return put('progress',body+'<p class="empty">'+X('首次监督时才拆分子任务。','The first review will split the instruction.')+'</p>');
 const taskState=i=>i<n?'done':i===n?'now':'wait';
 const prev=c.rows[ri-1]?.proof??[];
 body+=`<div class="progressbar">${c.tasks.map((t,i)=>'<i class="'+taskState(i)+'"></i>').join('')}</div><div>${c.tasks.map((t,i)=>`<div class="task ${taskState(i)}"><span class="ordinal">${i<n?I('check',14):i+1}</span><span class="tasktxt">${txt(t)}</span>${i<n?frameLink(row.proof[i],'task'+i,I('eye',12),X('查看子任务的证据帧','Inspect supporting frame')):i===n?'<span class="mini blue">'+X('当前','Next')+'</span>':''}</div>`).join('')}</div>`;
 const delta=n-prev.length;
 body+=`<p class="expl">${row.stop?X('STOP 沿用已有进度，不补写完成项。','STOP keeps existing proof without adding tasks.'):delta>0?X('这次新增 ','Newly credited ')+delta+X(' 项。',' tasks.'):delta<0?X('这次撤回 ','Retracted ')+(-delta)+X(' 项。',' tasks.'):X('本次确认的项数不变。','The count is unchanged.')} ${X('点帧号核实证据。','Select a frame to verify.')}</p>`;
 if(row.errors.includes('invalid_proof'))body+=`<p class="note">${X('这次返回了无效的进度帧号，系统保留了之前的进度。','The returned frame reference was invalid. Prior progress was kept.')}</p>`;
 const pr=c.rows.slice(0,ri+1).filter(r=>!r.stop).at(-1);
 put('progress',body+(pr?check('progress',pr.end):''))
}
function alternatives(f){
 return `<div class="exits">${f.exits.map((t,i)=>`<div class="exit ${f.choice===i+1?'chosen':''}"><b>${String.fromCharCode(65+i)}</b><span>${txt(t)}</span>${f.choice===i+1?'<span class="mini good">'+X('记录选择','Recorded')+'</span>':''}</div>`).join('')}${!f.choice?'<span><span class="mini warn">'+X('选择未定','Unresolved')+'</span></span>':''}</div>`
}
function renderForks(){
 let head=`<div class="phead">${title('fork',X('空间记忆','Spatial memory'))}<span class="count">${X('已记岔口 ','Forks ')}<b>${forks.length}</b></span></div>`;
 if(!forks.length)return put('spatial',head+`<div class="empty">${X('截至当前帧还没有写入岔口。可对照轨迹和画面，检查是否有漏记。','No forks recorded yet. Check the track and images for missed junctions.')}</div>`);
 head+=`<p class="expl">${X('编号与地图对应。点击图片并排看分岔与选择证据。','Numbers match the map. Select a photo to compare the fork with its exit evidence.')}</p>`;
 put('spatial',head+forks.map((f,i)=>{
  const filter=c.rows.find(r=>r.end===f.when).errors.includes('unverified_choice')&&!f.choice;
  return `<article class="fork" data-at="${f.at}"><div class="forkhead"><div class="flex tight"><i class="fid">${i+1}</i>${btn('fork:'+f.at,'F'+f.at+(f.via?' → F'+f.via:'')+I('eye',14),'textlink')}</div><span class="small muted">${f.first!==f.when?X('更新于 ','Updated '):X('写入于 ','Written ')}${frameLink(f.when)}</span></div>
 <div class="forkcard">${btn('fork:'+f.at,still(f.at)+'<i>F'+f.at+'</i>','forkimg',X('对照岔口和选择','Compare fork and choice'))}${alternatives(f)}</div>
 ${filter?'<p class="note">'+X('本次有选择缺少有效的后续帧或动作支持，程序将其保留为待定。','A choice in this review lacked valid support and was kept unresolved.')+'</p>':''}
 ${check('fork',f.at+'.'+f.when)}</article>`
 }).join(''))
}
function film(frames){
 return `<div class="frames">${frames.map(n=>btn('evidence:'+n,still(n)+'<i>F'+n+'</i>','thumb'+(n===frame?' focus':''),X('放大核对 ','Inspect ')+'F'+n)).join('')}</div>`
}
function moves(start,end){
 const runs=[];
 for(let t=start+1;t<=end;t++){
  const id=c.map.track[t][4];
  if(runs.at(-1)?.id===id)runs.at(-1).end=t;
  else runs.push({start:t,end:t,id})
 }
 return `<div class="actions"><span>${X('执行动作','Actions')}</span>${runs.map((r,i)=>(i?'<i class="sep muted">›</i>':'')+btn('frame:'+r.end,action(r.id)+' ×'+(r.end-r.start+1),frame>=r.start&&frame<=r.end?'at':'','F'+r.start+' – F'+r.end)).join('')||'—'}</div>`
}
function renderTime(){
 const intro=title('clock',X('时间记忆','Temporal memory'));
 if(!row)return put('timeline',intro+`<div class="empty">${X('真实观测和动作正在累积，尚无监督记录。','Observations and actions are accumulating. No reviews yet.')}</div>${moves(0,frame)}`);
 const r=row;
 const desc=r.stop?X('STOP 先看从起点抽取的画面。','STOP initially uses views sampled from the route.'):ri===0?X('首次监督从起点抽帧，同时拆分指令、记录证据、判断是否偏离。','The first review samples the prefix, splits the instruction, records evidence and judges the route.'):X('本段图像配合原指令、固定子任务、动作和上次的文字记忆一起输入。','The model receives segment views, the instruction, fixed tasks, actions and notes from memory.');
 let html=`<div class="phead">${intro}<span class="small muted">${X('第 ','Review ')}${ri+1} / ${c.rows.length} ${X('次监督','')} · ${r.requests||1} ${X('次调用',r.requests===2?'calls':'call')}</span></div>
 <p class="expl">${X('动作区间 ','Action interval ')}F${r.start} – F${r.end} · ${desc}</p>${film(r.views)}
 ${r.approach_views?'<p class="expl">'+X('第二次调用，复核最后一段是否仍有明显距离。','Second call checks how much travel remains.')+'</p>'+film(r.approach_views):''}
 ${moves(r.start,r.end)}`;
 if(frame>r.end)html+=`<p class="expl">${X('从上次监督到当前帧，还未提交给监督器。','Since that review, these steps have not yet been reviewed.')}</p>${moves(r.end,frame)}`;
 put('timeline',html)
}
function renderHistory(){
 const s=`<div class="phead">${title('segments',X('监督时间线','Review timeline'))}<span class="muted small">${X('回放索引 · 点击任意节点跳转','Replay index · Select any review')}</span></div>
 <div class="sliderow">${c.rows.map(r=>btn('frame:'+r.end,(r.alarm?I('bell',13):'<i class="dot"></i>')+(r.stop?'STOP · ':'')+'F'+r.end,status(r)+(r===row?' active':''),judgement(r)+' · '+alarmName(r))).join('')}</div>
 <div class="tablewrap"><table><thead><tr>${[X('写入','Frame'),X('判断','Verdict'),X('记下的事实或停止判断','Observation or STOP judgement'),X('进度','Tasks'),X('岔口','Forks')].map(h=>'<th>'+h+'</th>').join('')}</tr></thead>
 <tbody>${c.rows.map((r,i)=>`<tr data-go="frame:${r.end}" class="trow ${r===row?'selected':r.end>frame?'later':''}"><td>${frameLink(r.end)}<small class="sub">${r.stop?'STOP':i===0?X('首次','Initial'):X('途中','Transit')}</small></td><td>${tag(judgement(r),status(r))}${r.alarm?'<span class="sub" style="color:var(--red)">'+alarmName(r)+'</span>':''}</td><td>${r.stop?stageLabel(c.arrival.stage):txt(r.fact)}${r.errors.length?'<span class="sub">'+X('字段校验回退','Filtered fields')+'</span>':''}</td><td class="mono">${r.proof.length}/${c.tasks.length}</td><td class="mono">${records(c,r.end).length}</td></tr>`).join('')}</tbody></table></div>
 <p class="expl">${X('此表展示全轨迹，统计每次写入后的累计值。记忆面板只显示截至当前帧已写入的记录。','The table shows the entire run and cumulative counts. The memory panels show only reviews written by the selected frame.')}</p>`;
 put('history',s);
 put('foot',`<div>OpenNav-100 · ${c.expert} #${c.id} · ${c.scene} · ${X('冻结 M192 纯监督录制，未执行恢复。地图、参考路径和目标距离仅供离线核对。','Frozen M192, monitor only. The map, reference and distances are for offline inspection only.')}</div><div class="flex">${btn('help',I('help',14)+X('阅读指南','Guide'))}${btn('stats',X('全量表现','Results'))}</div>`)
}
function drawAll(){
 syncMemory();overview();camera();counter();mapHead();drawMap();renderDecision();renderProgress();renderForks();renderTime();renderHistory();loadImages();
 try{history.replaceState(null,'','#'+c.key+'/'+frame)}catch{}
}
function layout(){
 topbar();controls();mapBar();drawAll()
}
function setCase(i,f=null){
 pause();ix=(i+cases.length)%cases.length;c=cases[ix];frame=f==null?c.focus:Math.max(0,Math.min(last(),+f));resetMap();ensureMedia();layout()
}
function seek(t){
 frame=Math.max(0,Math.min(last(),t));if(frame===last())pause();drawAll();
}
function pause(){
 if(timer)clearInterval(timer);timer=null;if($('play'))counter()
}
function play(){
 if(timer){pause();return}
 if(frame===last())seek(0);
 timer=setInterval(()=>seek(frame+1),1000/rate);counter()
}
function jump(dir){
 seek(dir<0?c.rows.filter(r=>r.end<frame).at(-1)?.end??0:c.rows.find(r=>r.end>frame)?.end??last())
}
function toggleLabel(type,f,value){
 const key=labelId(type,f);
 if(labels[key]===value)delete labels[key];else labels[key]=value;
 try{localStorage.setItem(STORE,JSON.stringify(labels))}catch{persistent=false}
 topbar();renderDecision();renderProgress();renderForks();if(dialogState)renderDialog();loadImages()
}
function route(go,el){
 const [g,num,extra]=go.split(':'),v=Number(num);
 if(g!=='play')pause();
 if(g==='mark'){toggleLabel(num,extra,el.dataset.rate);return}
 if(g==='zh'||g==='en'){en=g==='en';layout();if(dialogState)renderDialog();return}
 if(g==='caseprev'||g==='casenext'||g==='case'){closeDialog();setCase(g==='case'?v:ix+(g==='caseprev'?-1:1),extra==null?null:+extra);window.scrollTo(0,0);return}
 if(g==='frame'){closeDialog();seek(v);if(!el.closest('#playback,#overview')&&($('viewer').getBoundingClientRect().top<-10||$('viewer').getBoundingClientRect().bottom>innerHeight))$('overview').scrollIntoView();return}
 switch(g){
  case 'previous':jump(-1);break;case 'following':jump(1);break;case 'step':seek(frame+1);break;case 'back':seek(frame-1);break;
  case 'play':play();break;case 'close':closeDialog();break;
  case 'photo':if(!media[c.key]&&!loading.has(c.key)){ensureMedia();photoStatus()}else openDialog('photo',frame);break;
  case 'plus':zoomMap(1.35);break;case 'minus':zoomMap(1/1.35);break;case 'fit':resetMap();drawMap();break;
  case 'cases':drawerFilter='all';expertFilter='all';search='';openDialog(g);break;
  case 'filter':drawerFilter=num;renderDialog();break;case 'expert':expertFilter=num;renderDialog();break;
  case 'export':exportLog();break;
  default:openDialog(g,v);
 }
}
function boot(){
 try{labels=JSON.parse(localStorage.getItem(STORE)||'{}')}catch{persistent=false;labels={}}
 document.addEventListener('click',e=>{const target=e.target.closest('[data-go]');if(target)route(target.dataset.go,target)});
 document.addEventListener('input',e=>{
  if(e.target.id==='scrub'){pause();seek(+e.target.value)}
  if(e.target.id==='find'){search=e.target.value;put('caseGrid',caseList())}
 });
 document.addEventListener('change',e=>{
  switch(e.target.id){
    case 'forkcheck':showForks=e.target.checked;break;
    case 'refcheck':showPath=e.target.checked;break;
    case 'futurecheck':showRest=e.target.checked;break;
    case 'allcheck':inspectAll=e.target.checked;break;
    case 'speed':rate=+e.target.value;if(timer){pause();play()}return;default:return;
  }mapBar();drawMap()
 });
 document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||dialogState||['SELECT','INPUT','TEXTAREA'].includes(e.target.tagName))return;
  if(e.code==='Space'&&!e.target.closest('button,a')){e.preventDefault();play();return}
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();pause();let dir=e.key==='ArrowLeft'?-1:1;if(e.shiftKey)jump(dir);else seek(frame+dir)}
 });
 $('dialog').addEventListener('close',()=>{if(!$('dialog').open){dialogState=null;put('dlgInner','')}});
 $('dialog').addEventListener('click',e=>{if(e.target===$('dialog')){const r=$('dialog').getBoundingClientRect();if(e.clientY<r.top||e.clientY>r.bottom||e.clientX<r.left||e.clientX>r.right)closeDialog()}});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
 bindMap();const [pick,f]=location.hash.slice(1).split('/');
 const n=cases.findIndex(a=>a.key===pick);
 setCase(n<0?0:n,n>=0&&f&&/^\d+$/.test(f)?Number(f):null);
}

