// Only the case view reads recordings. This view is a diagram of the frozen rules.
let focusBank=1, phaseIndex=0, routeBranch=0, cycleClock=null
const methodIds=new Set(['','overview','structure','cycle','logic'])
function switchPage(redraw=false){
 const id=location.hash.slice(1)
 const isMethod=methodIds.has(id)||!$(id)
 const changed=$('overview').hidden===isMethod
 $('overview').hidden=!isMethod
 $('examples').hidden=isMethod
 if(changed||redraw){
  halt()
  stopCycle()
  if(isMethod)renderMethod()
  else{schedule();metrics();sync()}
 }
 if(isMethod)requestAnimationFrame(wire)
 if(changed||!redraw||!$('overview').dataset.ready){
  if(!id||id==='overview'||id==='hero')window.scrollTo({top:0,behavior:'instant'})
  else $(id)?.scrollIntoView({behavior:changed||redraw?'instant':'smooth'})
 }
 $('overview').dataset.ready='1'
 mark()
}
window.addEventListener('hashchange',()=>switchPage())
function sketch(i){
 const seq=(n,draw)=>Array.from({length:n},(_,j)=>draw(j)).join('')
 const box=(x,y,w,h,shade,edge='none',extra='')=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3" fill="${shade}" stroke="${edge}" ${extra}/>`
 const dark='var(--paint)',mid='var(--tint)',line='#c4d4d5'
 const dot=(cx,cy,r,fill,stroke='none')=>`<circle cx="${cx}" cy="${cy}" r="${r}" fill="${fill}" stroke="${stroke}" stroke-width="1.7"/>`
 let art
 if(i===0)art=seq(4,j=>`<g transform="translate(${j*31+4},6)">
 ${box(0,0,27,21,j===3?mid:'#f6f9fb',j===3?dark:line)}
 ${dot(19,6,2.3,j===3?dark:'#92acbf')}<path d="M2 18l7-9 6 6 3-3 6 6" fill="none" stroke="${j===3?dark:'#89a5b9'}" stroke-width="1.5"/></g>`)+`<path d="M134 17h13m-5-5 5 5-5 5" fill="none" stroke="${dark}" stroke-width="1.8" stroke-linecap="round"/>`
 if(i===1)art=seq(4,j=>`<g transform="translate(${j*36+5},5)">
 ${box(0,0,29,24,!j?'none':j===3?dark:mid,!j?line:dark,!j?'stroke-dasharray="3 2"':'')}
 <path d="M6 7h16M6 12h10M6 17h14" stroke="${!j?line:j===3?'#fff':dark}" stroke-width="1.6" stroke-linecap="round"/></g>`)
 if(i===2)art=seq(7,j=>box(4+j*21,12,18,11,j<3?dark:'#e8edf1'))+`<path d="M65 5v24" stroke="${dark}" stroke-width="2"/>${dot(65,5,3.2,dark)}`
 if(i===3)art=seq(50,j=>box(6+(j%10)*10,3+Math.floor(j/10)*6,8,4.4,j===49||j===12?dark:'#e8dec9'))+`<path d="M112 17h13m-4-4 4 4-4 4" stroke="${dark}" fill="none" stroke-width="1.6"/>${box(130,8,18,18,mid,dark)}<path d="M134 18l3 3 7-8" stroke="${dark}" fill="none" stroke-width="1.7"/>`
 if(i===4)art=`<path d="M7 18h133" stroke="${line}" stroke-dasharray="4 3" stroke-width="2"/>${seq(5,j=>dot(10+j*32,18,j<3?4:6,j<3?'white':j===3?mid:dark,j<3?'#8fa7b1':dark))}<path d="M106 8V5h32v3" stroke="${dark}" stroke-width="1.4" fill="none"/>`
 return `<svg class="spark" aria-hidden="true" viewBox="0 0 154 34">${art}</svg>`
}
const sourceEdges=[[0],[1],[1],[2],[1,2]],useEdges=[[0,1],[0,1,2],[1,2],[2],[2]]
function bankData(){
 return [
 [t('动作与画面','Actions & views'),t('按时间追加 · 每次最多取 8 帧','Append in order · up to 8 views per call'),
 t('把观察和真正执行的动作对齐','Align observations with executed actions'),
 t('动作按执行顺序追加。窗口记录起止帧、选帧索引，原始 RGB 可按索引回查。','Append each executed action. Save window bounds and indices into the RGB recording.'),
 t('帧号 t 对应已执行的 t 个动作。拟 STOP 单独标记，不计入已走动作。','Frame t follows t actions. A proposed STOP is a flag, outside the executed sequence.'),
 t('主读优先选起点、窗首尾与前进前后。分段和路线复核可另选不超过 8 帧。','Prioritize the start, window boundaries and forward transitions. Other checks can select up to eight views of their own.'),
 'actions · start · end · views',
 t('动作与画面覆盖本条路线。主读若有空位，先补窗内均匀取样，再从窗前一帧起每隔三帧向前补，去重后按时序排列。','The episode remains addressable. Fill the primary view set evenly inside the window, then every third frame backward starting just before it. Deduplicate and sort.')],
 [t('短期观察','Window history'),t('逐窗记录 · 主读回看最近 3 窗','Append every window · read last 3'),
 t('保留所有窗口，下一窗只带最近三条摘要','Keep all windows and pass the last three summaries'),
 t('每窗第一次调用称为主读。Qwen 返回画面描述、下一项要求、路线状态和停止状态。','The first call in each window is the primary read. Qwen returns an observation, next requirement, route status and stop status.'),
 t('本窗先读旧记录，再写入新结果。新摘要进入最近三窗后，更早的摘要仍留在完整历史里。','Read past records before writing this result. As the context slides, older entries stay in the full history.'),
 t('下一窗从历史中取出最近三窗的帧号、描述和下一项要求。两种状态另供程序计算风险。','The next read uses up to three prior frame IDs, observations and next requirements. Status fields feed the rules separately.'),
 'history[] · prior = history[-3:]',
 t('每条摘要取自 observed 与 next_requirement，作为 prior 里的 location 与 next。route 和 stop 是枚举判断。模型可能误判，导航原文始终保留。','Each summary maps observed and next_requirement to location and next in prior. The route and stop fields are categorical. The original instruction remains available even if a reading is wrong.')],
 [t('进度锚点','Progress anchor'),t('已接受的指令前缀与对应帧','Accepted prefix and anchor frame'),
 t('同时记住“读到哪”和“从哪帧再看”','Keep a text boundary and a visual starting point'),
 t('分段复核从上个锚点取图，判断是否按指令行进，并提出已完成的原文开头。','A segment check looks back to the anchor, judges alignment and proposes a completed instruction prefix.'),
 t('仅在判为仍在路线上、前缀逐词匹配原文开头且未缩短时接受。文字进度不变时，帧锚点也可以前移。','Accept only an on-route verdict with a matching prefix that has not shrunk. The frame may advance even if text progress stays fixed.'),
 t('下一次分段复核从此帧起看。连续偏离的次数为报警提供证据，未复核的窗口不改变计数。','Start the next segment check here. The alarm uses the streak of conflicts. Skipped windows leave that count intact.'),
 'segment_prefix · segment_start · n_seg',
 t('初始为空前缀和第 0 帧。通常从上次检查起前进 10 次会复核。若为首次、已隔至少 15 步或上次有冲突，则前进 5 次即可复核。拟停止或当前及先前窗口已有路线等级 2 时跳过。OFF_ROUTE 时连续冲突数加 1，锚点与旧前缀保持。ON_ROUTE 时冲突归零，前缀仍需通过校验才更新。','Start with an empty prefix at frame 0. Review after ten forward attempts, or after five for a first check, a gap of at least fifteen actions or a previous conflict. Skip STOP and windows with current or prior route level 2. OFF_ROUTE increments the streak and keeps the anchor and prefix. ON_ROUTE clears the streak. Updating still requires a valid prefix.')],
 [t('视觉重复','Visual repetition'),t('最近 50 张缩略图 · 近 3 次命中情况','50 thumbnails · 3 recent checks'),
 t('前进之后，画面真的变了吗？','Did the view change after moving forward?'),
 t('只要窗口有前进，就记录最后一次前进后的 48 × 36 RGB 缩略图，并与前进前的画面比较。','For windows with forward attempts, compare the views just before and after the last attempt. Save the latter at 48 × 36 RGB.'),
 t('最多存最近 50 张。另在累计前进次数相差至少 10 的旧图中，找出与当前最相似的一张。','Keep up to 50 thumbnails. Search for the closest older view separated by at least ten forward attempts.'),
 t('取两种平均像素差的较小值。当前命中且最近三次至少命中两次，就按停滞直接报警。','Use the smaller mean absolute RGB difference. A current hit with at least two hits in the last three samples triggers a stall alarm.'),
 'visits[-50:] · delta · revisit · stalled',
 t('差值 ≤ 2.55 计一次命中。当前后视图很像，或与相隔较远的历史视图很像时都可能命中。它只提供视觉线索，不能确定物理位置。','A difference ≤ 2.55 counts as a hit, either across a step or against a distant past view. This is visual evidence only and cannot establish exact position.')],
 [t('路线检查点','Route checkpoints'),t('先登记帧号 · 按需回查最近 2 点','Register first · query last 2 on demand'),
 t('先记住何时经过，再决定是否回看','Register a boundary now and review it when needed'),
 t('在行进窗末，距上个登记点累计 8 次前进或 18 个动作就存帧号。单纯登记不调用模型。','At a motion boundary, register a frame after eight forward attempts or 18 actions since the last point. This needs no call.'),
 t('有基础风险且未判停滞时，补查最近两点的路线一致性，必要时再问是否已走错。已算结果可复用。','With positive base and no stall, check alignment at the two latest points. Ask about departures if needed and reuse stored answers.'),
 t('最新两点评分按 3∶1 合成路线分 R。StreamVLN 行进时要用，ASENA 可在拟停止时使用。','Mix the two latest scores 3 to 1 for R. StreamVLN uses R in motion. ASENA may use it at STOP.'),
 'lazy.ends · trail · route_check · prior_checks',
 t('只有一个已评分点时用该点，尚无评分时 R = −9。ASENA 若拟停在门外或错误地点、全程分 G ≥ −1，且 18 步内有登记点，也能补查旧点。回查只影响当前及后续判断。','With one scored point, use it. With none, R = −9. ASENA can also check recent points at STOP when outside or misplaced, G ≥ −1 and the latest point is within 18 steps. A late check cannot revise the past.')]
 ]
}
function terminalNodes(left){
 const entries=left?[
 ['camera',t('导航记录','Navigation'),t('指令、画面、动作与拟停止','Instruction, RGB, actions and proposed STOP')],
 ['eye',t('Qwen 读图','Qwen readings'),t('每窗初读与按需复核','Window reads and follow-up answers')],
 ['list',t('程序计算','Program state'),t('动作计数、图像差、帧号','Move counts, image changes and indices')]
 ]:[
 ['eye',t('下一窗主读','Next window'),t('当前选帧、动作与历史摘要','Views, actions and recent summaries')],
 ['route',t('按需复核','Follow-up checks'),t('核对进度、路线和停止位置','Progress, path and arrival checks')],
 ['signal',t('报警判定','Alarm rules'),t('融合证据，区分行进与拟停止','Combine evidence for motion or STOP')]
 ]
 return `<div class="sideway" id="${left?'writers':'readers'}">${entries.map(([icon,name,sub])=>`<div class="terminal"><b>${I(icon,19)}${name}</b><small>${sub}</small></div>`).join('')}</div>`
}
function bankMap(){
 return `<article id="structure" class="panel"><div class="diagram-top"><h2><span class="figure-num">01</span>${t('单条路线的记忆结构','Memory within one route')}</h2><span class="subtle">${t('点选中间的记忆，查看读写路径','Select a memory to trace reads and writes')}</span>${B('selectBank(-1)',I('route',16)+t('全部路径','All paths'),'link')}</div>
 <div class="board" id="board"><svg class="wiring" id="connections" aria-hidden="true"></svg>
 <div class="board-keys"><span>${t('写入来源','Sources')} <b>WRITE</b></span><span>${t('五组记忆','Memory groups')} <b>MEMORY BANK</b></span><span>${t('读取用途','Consumers')} <b>READ</b></span></div>
 <div class="graph-layout">${terminalNodes(true)}<div class="banks">${bankData().map(([title,desc],i)=>B('selectBank('+i+')',`<span class="key">0${i+1}</span><span><b>${title}</b><small>${desc}</small></span>${sketch(i)}${I('right',15)}`,'bank-node cap-'+i,'aria-controls="bankreason"')).join('')}</div>${terminalNodes(false)}</div>
 </div><div id="bankreason" class="explanation" aria-live="polite"></div></article>`
}
function selectBank(i){
 focusBank=i
 const showAll=i===-1
 const data=showAll?[
 '','',t('同一条路线里，记忆按不同节奏更新','Different memories update on different schedules'),
 t('每次执行动作就追加轨迹。每个窗口都调用一次主读，写入一条结构化记录。','Append the trajectory on every action. Write one structured primary reading per window.'),
 t('前进后比较画面。到达分段或检查点条件时，再更新进度或登记帧号。','Compare views after forward motion. Check progress or nominate a boundary when due.'),
 t('Qwen 只读取当前问题所需的材料。程序汇合不同时间跨度的证据，决定是否报警。','Qwen gets the material for each question. The program combines evidence over multiple time spans for the alarm.'),
 'episode · window · checkpoint',
 t('这是按用途整理的五组状态。实际记录分布在读取器、Monitor 和 Frontier 等对象中，随单条路线初始化。监督器无跨任务经验写回。','These five groups describe state distributed across the reader, Monitor and Frontier. Each route starts fresh and no cross-task experience is written.')
 ]:bankData()[i]
 document.querySelectorAll('.bank-node').forEach((el,j)=>el.setAttribute('aria-pressed',i===j))
 for(const [edge,id] of [[sourceEdges,'writers'],[useEdges,'readers']])
  Array.from($(id).children).forEach((el,j)=>el.classList.toggle('lit',!showAll&&edge[i].includes(j)))
 const why=$('bankreason')
 why.className='explanation cap-'+(showAll?1:i)
 const labels=showAll?[t('持续记录','Append'),t('条件更新','Update'),t('按需读取','Read')]:[t('写入','Write'),t('维护','Maintain'),t('读取','Read')]
 why.innerHTML=`<div class="expl-head"><h3><span class="codechip">${showAll?t('全图','All'):data[0]}</span>${data[2]}</h3><div class="controls">${icon('selectBank('+((i<0?5:i)+4)%5+')','left',t('上一组记忆','Previous memory'))}${icon('selectBank('+((i+1)%5)+')','right',t('下一组记忆','Next memory'))}</div></div>
 <div class="expl-steps">${labels.map((label,j)=>`<div><b>${label}</b><p>${data[j+3]}</p></div>`).join('')}</div>
 <details class="fields"><summary>${t('字段与边界','Fields and limits')} <code>${data[6]}</code></summary><p>${data[7]}</p></details>`
 wire()
}
function wire(){
 const board=$('board')
 if(!board||$('overview').hidden||window.innerWidth<=720)return
 const origin=board.getBoundingClientRect()
 const svg=$('connections')
 const inputs=Array.from($('writers').children), outputs=Array.from($('readers').children)
 const point=(el,start)=>{const r=el.getBoundingClientRect();return [(start?r.right:r.left)-origin.left,(r.top+r.bottom)/2-origin.top]}
 const paths=[]
 function connect(start,end,hit){
  const [x,y]=point(start,true),[a,b]=point(end,false),d=(a-x)*.55
  const curve=`M ${x} ${y} C ${x+d} ${y}, ${a-d} ${b}, ${a-5} ${b}`
  paths.push([hit,`<path class="wire ${hit?'hit':''}" d="${curve}"/>${hit&&focusBank>=0?`<path class="wire pulse" d="${curve}"/>`:''}<path d="M${a-8} ${b-4} L${a-1} ${b} L${a-8} ${b+4}Z" fill="${hit?'#00786d':'#b5cbcd'}"/>`])
 }
 document.querySelectorAll('.bank-node').forEach((node,i)=>{
  const hit=i===focusBank||focusBank===-1
  sourceEdges[i].forEach(j=>connect(inputs[j],node,hit))
  useEdges[i].forEach(j=>connect(node,outputs[j],hit))
 })
 svg.innerHTML=paths.sort((a,b)=>Number(a[0])-Number(b[0])).map(p=>p[1]).join('')
}
window.addEventListener('resize',wire,{passive:true})
document.fonts.ready.then(wire)

function cycleDiagram(i){
 const line=(x,y,a,b,stroke='#7aa099',width=2,props='')=>`<path d="M${x} ${y}L${a} ${b}" stroke="${stroke}" stroke-width="${width}" fill="none" ${props}/>`
 const arrow=(x,y,to)=>line(x,y,to-5,y,'#5c8881',2)+`<path d="M${to-7} ${y-5}l7 5-7 5" fill="none" stroke="#5c8881" stroke-width="2"/>`
 const label=(x,y,s,color='#1c4144',size=16,weight=550)=>`<text x="${x}" y="${y}" text-anchor="middle" dominant-baseline="central" font-size="${size}" fill="${color}" font-weight="${weight}">${s}</text>`
 const rect=(x,y,w,h,fill='#fff',edge='#d3e0df',r=8)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" stroke="${edge}" stroke-width="1.4" rx="${r}"/>`
 const box=(x,y,w,h,text,focus=0,size=16)=>rect(x,y,w,h,['white','#daf3ec','#00786d','#e9eff9'][focus],['#c6d9d8','#87c2b2','#00786d','#bdcde8'][focus])+label(x+w/2,y+h/2,text,['#23444a','#00675b','#fff','#385883'][focus],size)
 const join=(x,y,X,Y)=>`<path d="M${x} ${y} C${(x+X)/2} ${y} ${(x+X)/2} ${Y} ${X} ${Y}" fill="none" stroke="#7aa8a0" stroke-width="1.8"/>`
 const repeat=(n,func)=>Array.from({length:n},(_,j)=>func(j)).join('')
 const slate='#567078',green='#00786d'
 let fig=''
 if(i===0){
  fig=label(267,22,t('从上个窗口结束后重新计数','Counters reset after a window'),slate,16)
  const times=[5,12,18]
  fig+=repeat(3,j=>label(95,65+47*j,[t('前进尝试','Forwards'),t('动作中含前进','With forward'),t('任意动作','Any actions')][j])+repeat(times[j],k=>rect(175+15*k,53+47*j,11,24,k==times[j]-1?green:'#c4e3da','none',3))+label(185+15*times[j],65+47*j,String(times[j]),green,18,700))
  fig+=box(22,188,481,35,t('拟 STOP 优先，立即检查','Proposed STOP takes priority'),3)
 }
 if(i===1){
  fig=label(263,19,t('完整历史持续追加','The full record grows'),slate,16)
  fig+=label(39,63,'…',slate,21)+line(66,63,479,63,'#c2d6d4')
  fig+=repeat(5,j=>box(66+j*80,42,70,42,['k − 4','k − 3','k − 2','k − 1','k'][j],j===4?2:0))
  fig+=label(483,62,t('新','new'),green,15)
  fig+=label(75,126,t('本窗读入','Read at k'),slate,15)
  fig+=repeat(3,j=>box(146+j*80,107,70,38,['k − 3','k − 2','k − 1'][j],1))
  fig+=arrow(382,126,409)+label(462,126,t('写入 k','Write k'),green,15)
  fig+=label(119,190,t('下一窗读入','Read at k + 1'),slate,15)
  fig+=repeat(3,j=>box(226+j*80,171,70,38,['k − 2','k − 1','k'][j],j===2?2:1))
  fig+=`<path d="M146 152H213l13 11h63M306 152h67l13 11h64" fill="none" stroke="#58ac98" stroke-dasharray="4 3" stroke-width="1.6"/>`
 }
 if(i===2){
  fig=repeat(4,j=>join(137,117,193,36+54*j))
  fig+=box(14,80,125,74,'Qwen',2,21)
  fig+=repeat(4,j=>box(193,16+54*j,147,40,['observed','next_requirement','route','stop'][j],j<2?1:3,14)+arrow(346,36+54*j,373))
  fig+=box(383,16,130,94,t('下窗摘要','Summary'),1)+box(383,124,130,94,t('程序判据','Rules'),3)
 }
 if(i===3){
  fig=box(9,88,110,58,t('窗口结束','Boundary'),2,16)
  fig+=repeat(3,j=>join(119,117,175,43+74*j)+box(175,19+74*j,137,48,[t('满足分段条件','Segment due'),t('基础风险','Base risk'),t('拟 STOP','STOP')][j],0,15)+arrow(320,43+74*j,341)+box(351,19+74*j,164,48,[t('核对指令前缀','Check prefix'),t('按需回查路线','Review path'),t('判断是否到达','Check arrival')][j],1,15))
 }
 if(i===4){
  fig=box(15,33,139,44,t('主读与复核','Qwen checks'),1,15)+box(15,97,139,44,t('历史状态','History'),1,15)+box(15,161,139,44,t('视觉重复','Repetition'),1,15)
  fig+=repeat(3,j=>join(154,55+64*j,200,119))
  fig+=box(200,90,124,58,t('冻结规则','Fixed rules'),2,16)
  fig+=repeat(2,j=>join(324,119,369,65+108*j)+box(369,38+108*j,143,54,[t('严格报警','Strict alarm'),t('宽口径标记','Wide flag')][j],j===0?3:0,15))
 }
 return `<svg viewBox="0 0 525 236" role="img" aria-label="${cycleLabels()[i]}">${fig}</svg>`
}
function cycleLabels(){
 return [t('触发检查','Trigger'),t('读取历史','Read'),t('写入回答','Write'),t('条件复核','Review'),t('形成判断','Decide')]
}
function stageDescriptions(){
 return [
 [t('动作决定何时检查','Actions set the cadence'),
 t('满足任一条件就开始检查。累计前进 5 次，或累计 12 步且含前进，或累计 18 步。每个窗口先发一次主读请求。','Start at five forward attempts, twelve actions including a forward attempt, or eighteen actions of any type. Each window starts with one primary call.'),
 t('拟停止优先于普通窗口。预算耗尽不会自动变成停止提案。','A proposed STOP takes priority. Exhausting the budget does not create a STOP.')],
 [t('主读只带最近三窗的文字摘要','Pass only the last three text summaries'),
 t('图中的 k 表示窗口序号。Qwen 读入过去最多三窗的摘要，另看原始指令、本窗实际动作、拟停止标记和最多 8 张选帧。','Here k is the window index. Qwen sees up to three past summaries, the original instruction, current actions, the STOP flag and up to eight selected views.'),
 t('三个窗口是文字上下文的长度。八张图是单次视觉请求的上限，两者单独计算。','The three-window limit applies to text context. The eight-frame limit applies to images per call.')],
 [t('一次回答分成两种用途','One answer serves two purposes'),
 t('画面描述和下一项要求构成下一窗可读的摘要。路线状态分正常、风险、错误。停止状态分已满足、仍差一段、在别处和不明确。','The observation and next requirement form a summary. Route status is ok, risk or wrong. STOP status is met, short, elsewhere or unknown.'),
 t('这四项来自同一个模型请求。路线状态只是初步判断，最终报警由程序决定。','All four fields come from the same request. The route status is preliminary. Code makes the alarm decision.')],
 [t('有需要才追加问题','Ask follow-up questions selectively'),
 t('分段复核核对指令前缀。基础等级大于 0 且未停滞时，程序按需回查路线检查点。拟停止时另查终点和全程证据。','Segment checks test progress. A positive base without a stall can trigger checkpoint reads. A proposed STOP adds endpoint and global checks.'),
 t('回查旧点时，只用该点及以前的信息。回查结论从发起复核的窗口生效，不回填旧报警。','A late query sees only the prefix up to its checkpoint. It influences the active window without backdating an alarm.')],
 [t('程序输出两个标记','Produce two flags'),
 t('根据导航专家与窗口类型选择规则，判断是否严格报警。宽口径还包含基础等级大于等于 1 的所有窗口。','Choose rules for the expert and window type. The wide flag covers every strict alarm and all windows with base level at least 1.'),
 t('v106 只记录报警。下一窗继续读本路线的历史。换任务时重新初始化，模型权重和规则保持冻结。','v106 logs decisions only. The next window uses this history. A new task resets memory. Model weights and rules stay fixed.')]
 ]
}
function renderCycle(){
 $('cycle').innerHTML=header('02','READ / WRITE',t('一个窗口里，先读什么、再写什么？','How does a window update memory?'),t('从上次检查到本次检查，构成一个窗口。可以逐步点选，也可以自动播放。','Each window spans the actions between two checks. Select a step or play the sequence.'),B('toggleCycle()','','run','id="run-steps"'))+
 `<div class="panel"><div class="phases">${cycleLabels().map((txt,i)=>B('advanceCycle('+i+')',`<span>${i+1}</span>${txt}${I('arrow',16)}`,'phase','aria-controls="phase-body"')).join('')}</div>
 <div class="stage-box" id="phase-body"></div></div>`
 displayCycle()
}
function displayCycle(){
 const i=phaseIndex
 const [heading,body,note]=stageDescriptions()[i]
 $('run-steps').innerHTML=I(cycleClock?'pause':'play',15)+(cycleClock?t('暂停演示','Pause'):t('自动演示','Play steps'))
 document.querySelectorAll('.phase').forEach((e,j)=>e.setAttribute('aria-pressed',i===j))
 $('phase-body').innerHTML=`<div class="stage-figure">${cycleDiagram(i)}</div>
 <div class="stage-text"><span class="num">0${i+1} / 05</span><h3>${heading}</h3><p>${body}</p><p class="note">${note}</p>
 <div class="stepnav">${B('advanceCycle('+((i+4)%5)+')',I('left',14)+t('上一步','Previous'),'link')}${B('advanceCycle('+((i+1)%5)+')',(i===4?t('重新演示','Start over'):t('下一步','Next'))+I('right',14),'link')}</div></div>`
}
function advanceCycle(i){stopCycle();phaseIndex=i;displayCycle()}
function stopCycle(){clearInterval(cycleClock);cycleClock=null}
function toggleCycle(){
 if(cycleClock)stopCycle()
 else{
  phaseIndex=0
  cycleClock=setInterval(()=>{phaseIndex+=1;if(phaseIndex===4)stopCycle();displayCycle()},5200)
 }
 displayCycle()
}
function changeBranch(i){routeBranch=i;logicDiagram()}
function logicDiagram(){
 const isStop=routeBranch===1
 const heading=t('从记忆到报警','From memory to an alarm')
 const gate=isStop?`<h3>${t('用整段画面判断是否到达','Assess arrival using the full prefix')}</h3><p>${t('G 越大，越不支持已经到达。b 表示当前窗口的基础风险等级。','Larger G argues against arrival. The current base risk is b.')}</p>
 <div class="bool-group"><div class="bool-box">${t('全程到达复核','Arrival check')}<b>0.4 × G</b></div><span class="op">+</span><div class="bool-box dim">${t('基础等级修正','Base adjustment')}<b>1.5 × (b − 1)</b></div><span class="op">=</span><div class="bool-box">${t('停止分','STOP score')}<b>U</b></div></div>`:
 `<h3>${t('什么是双重证据？','What counts as dual evidence?')}</h3>
 <p>${t('基础等级达到 2，还要有分段冲突或最近的主读分数支持。','Base level 2 needs support from segment conflicts or recent primary scores.')}</p>
 <div class="bool-group"><div class="bool-box">${t('基础等级','Base level')}<b>b = 2</b></div><span class="op">${t('且','AND')}</span><div class="either"><div class="bool-box dim">${t('连续分段冲突','Segment conflicts')}<b>≥ 2</b></div><span class="op">${t('或','OR')}</span><div class="bool-box dim">${t('近三窗原始分之和','3-window sum')}<b>≥ 2</b></div></div></div>`
 const branches=isStop?[
  [t('门口规则触发，或 U + S ≥ 1.5','Doorway alarm or U + S ≥ 1.5'),t('门口规则结合 U、当前位置判断、近期路线分与历史提示。S 额外比较“已到达”和其余三个路线阶段。','The doorway rule combines U, endpoint, route score and earlier hints. S contrasts arrival against three other stages.')],
  ['U ≥ 1.5',t('直接比较停止分和阈值。即使行进时没有报警，拟停止时也会独立判断。','Compare U directly to the threshold. STOP is assessed even after a clear motion history.')]
 ]:[
  [t('双重证据成立即报警','Dual evidence is sufficient'),t('行进判断不要求路线分 R 再确认。检查点结果仍会保留，可用于后续停止复核。','Motion does not require confirmation from R. Checkpoint results remain available for later STOP checks.')],
  [t('双重证据成立时，R ≥ 0.5 才报警','With dual evidence, require R ≥ 0.5'),t('缺少双重证据时，需要基础等级 b ≥ 1 且路线分 R ≥ 2.5，才会报警。','Without dual evidence, require both a base level b ≥ 1 and a route score R ≥ 2.5.')]
 ]
 const extra=isStop?detail(t('G 和 S 分别比较什么？','What do G and S compare?'),t('G 是不接受到达与接受到达的对数概率差。ASENA 另看四个阶段，分别为还有超过 3 米、已到或在 3 米内、走错或停滞、错过转弯或走过头。S 是其余三类合计概率与已到一类概率之比的对数。距离来自画面判断。','G is the log probability of rejecting arrival minus that of accepting it. ASENA also considers four stages. More than three metres left, arrived or within three metres, wrong branch or stall, and missed turn or overshoot. S is the log ratio of the combined probability of the three non-arrival states to arrival. Distance is estimated visually.')):detail(t('基础等级 b 与原始分有什么区别？','How do base and raw scores differ?'),t('原始分来自本窗主读，有前进时正常、风险、错误分别记为 0、1、2，纯转向记 0。程序还会参考附近窗口、房间和分段等复核，形成基础等级 b。单次风险可被压低，连续分段冲突也能在主读正常时抬高等级。','For forward motion the primary statuses ok, risk and wrong map to raw scores 0, 1 and 2. Turns alone get 0. The base b also considers nearby windows, room and segment checks. An isolated warning may be suppressed. Repeated segment conflicts can raise b even after a clear primary reading.'))
 $('logic').innerHTML=header('03','ALARM RULES',heading,t('共用记忆结构，分别按专家和决策类型选择规则。','The same memory supports different rules for each expert and decision type.'),seg([t('行进中','Motion'),t('拟 STOP','Proposed STOP')],routeBranch,'changeBranch'))+
 `<div class="panel"><div class="rulechart">
 <div class="rule-start">${I('signal')}<strong>${t('先查视觉重复','First check repetition')}</strong><span>${t('本次画面重复，且最近 3 次采样中至少 2 次重复，直接报警。否则继续向下判断。','A current hit and at least two hits in three trigger both experts. Otherwise proceed below.')}</span></div>
 <div class="gate-center">${gate}</div>
 <svg class="fork" viewBox="0 0 1000 43" preserveAspectRatio="none" aria-hidden="true"><path d="M500 0v11q0 7-7 7H255q-10 0-10 10v11M500 8v3q0 7 7 7h238q10 0 10 10v11M240 34l5 7 5-7m500 0 5 7 5-7" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>
 <div class="rule-branches">${branches.map(([f,p],j)=>`<div class="branch"><h3>${j?'StreamVLN':'ASENA-VLN-4B'} <span class="mono">${isStop?(j?'global':'staged'):(j?'v82':'v62')}</span></h3><span class="formula">${f}</span><p>${p}</p></div>`).join('')}</div>
 ${extra}
 ${detail(t('进度锚点和路线检查点有什么区别？','How do anchors differ from checkpoints?'),t('进度锚点回答“上次认可的指令进度在哪”，它决定下次分段复核从哪里开始。路线检查点回答“走到某帧时，路径和原指令是否一致”。它先保存多个帧号，按需从起点回看，已评分的最近两点按 75% 和 25% 合成 R，最新点权重更大。','The progress anchor marks the last accepted instruction progress and starts the next segment review. Checkpoints record multiple boundaries and allow a later review from the start up to a boundary. The most recent scored point contributes 75% of R, the preceding one 25%.'))}
 </div>
 <div class="legend-row"><span><i class="dot bad"></i>${t('严格报警取上述判据','Strict alarms use the rules above')}</span><span><i class="dot warn"></i>${t('宽口径包含严格报警和所有 b ≥ 1 的窗口','Wide flags include strict alarms and all windows with b ≥ 1')}</span></div></div>`
}
function renderMethod(){
 $('overview').innerHTML=`<div class="method-title"><div><div class="kicker">METHOD &nbsp; / &nbsp; MEMORY BANK</div>
 <h1>${t('偏航监控怎样使用<em>记忆</em>？','How does the monitor use <em>memory</em>?')}</h1><p>${t('Qwen3.8-27B 读图，程序保存并筛选证据。每条路线独立维护记忆，换任务时清空。','Qwen3.8-27B reads the views. Code stores and selects evidence for each route. A new task starts with empty memory.')}</p></div>
 <div class="jump-links">${[['structure',t('记忆结构','Structure')],['cycle',t('读写过程','Read and write')],['logic',t('报警判据','Alarm rules')]].map(([id,name],j)=>`<a href="#${id}"><code>0${j+1}</code>${name}${I('arrow',15)}</a>`).join('')}</div></div>
 ${bankMap()}<section id="cycle"></section><section id="logic"></section>
 <div class="over-end"><div><b>${t('v106 只做离线监督','v106 monitors offline')}</b><p>${t('五组记忆按用途归纳。监督器只看已发生的动作与可见画面、原始指令和拟停止标记，不读取真值位姿或成绩，不接管、不跨路线更新。','Memory is grouped by function. The monitor uses executed actions, visible views, instruction and proposed STOP. It receives no true pose or outcome, takes no control and writes nothing across routes.')}</p></div>
 <a href="#replay">${t('进入真实轨迹回放','Explore real trajectories')} ${I('arrow',17)}</a></div>`
 selectBank(focusBank)
 renderCycle()
 logicDiagram()
}

