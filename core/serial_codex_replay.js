'use strict';
const $ = id => document.getElementById(id);
const esc = text => String(text ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const colors = {current:'#147861',original:'#416da4',reference:'#7e7066',checkpoint:'#92551d',
  flagged:'#c53e39',reviewed:'#bb790b',local:'#8529a6',jump:'#8a584b',target:'#9a4e15',originalNodes:'#416da4'};
const layers = {original:true,current:true,reference:true,checkpoint:true,target:true,originalNodes:false,flagged:true,local:true,jump:true,reviewed:false};
const arms=['current','original'];
let mapView=null,mapInitial=null,drag=null,suppressMapClick=false;
let lang='zh', selected=0, filter='all', eventFilter='important', chosenEvent=null;
const frame={current:0,original:0}, timer={}, cache=new Map();
const t=(zh,en)=>lang==='zh'?zh:en;
const cc=()=>DATA.cases[selected];
const role=a=>a==='current'?t('当前版本','Current'):t('原版','Original');
const sign=n=>n>0?'+':'';
const option=(v,s,active)=>'<option value="'+esc(v)+'"'+(v===active?' selected':'')+'>'+esc(s)+'</option>';
function change(c){
  if(c.current.sr!==c.original.sr) return c.current.sr?'gain':'loss';
  return c.current.sr?'bothSuccess':'bothFail';
}
function filterName(x){
  return {all:t('全部任务','All cases'),gain:t('失败转成功','Failure → success'),loss:t('成功转失败','Success → failure'),
    bothSuccess:t('均成功','Both succeeded'),bothFail:t('均失败','Both failed'),rollback:t('GPT 实际接管','GPT takeover')}[x];
}
function matching(){
  return DATA.cases.map((c,i)=>({c,i})).filter(({c})=>filter==='all'||(filter==='rollback'?c.rollbacks>0:change(c)===filter));
}
function drawNavigation(){
  const rows=matching(), at=rows.findIndex(x=>x.i===selected);
  $('filter').innerHTML=['all','gain','loss','bothSuccess','bothFail','rollback'].map(k=>option(k,filterName(k),filter)).join('');
  $('case').innerHTML=rows.map(({c,i})=>option(i,[c.id,role('original')+' '+outcome(c.original.sr),role('current')+' '+outcome(c.current.sr)].join(' · '),selected)).join('');
  $('prev-case').disabled=at<=0;$('next-case').disabled=at<0||at===rows.length-1;
  $('matches').textContent=(at+1)+' / '+rows.length;
}
function drawHeader(){
  document.documentElement.lang=lang==='zh'?'zh-CN':'en';
  $('title').textContent=document.title=t('Codex 全程恢复 · 配对回放','Codex goal recovery · paired replay');
  $('stamp').textContent='StreamVLN · VLNVerse fine val_unseen · seed 2  /  '+new Date(DATA.at).toLocaleString(lang==='zh'?'zh-CN':'en-GB',{timeZone:'Asia/Shanghai',hour12:false})+' UTC+8';
  $('zh').setAttribute('aria-pressed',lang==='zh');$('en').setAttribute('aria-pressed',lang==='en');
  $('csv').textContent=t('下载逐条成绩（CSV 压缩包）','Download scores (CSV in ZIP)');
  $('offline').textContent=t('下载离线回放','Download offline replay');
  $('offline').style.display=location.protocol==='file:'?'none':'';
  const n=DATA.cases.length,s=DATA.summary,deltaSR=(s.current.success-s.original.success)*100/n,deltaSPL=s.current.spl-s.original.spl;
  $('metric-head').innerHTML='<tr><th>'+t('配对成绩','Paired scores')+'</th><th>SR</th><th>'+t('平均 SPL','Mean SPL')+'</th></tr>';
  $('summary-table').innerHTML=arms.map(a=>'<tr><td>'+role(a)+'</td><td>'+s[a].success+'/'+n+' ('+(s[a].success*100/n).toFixed(2)+'%)</td><td>'+s[a].spl.toFixed(4)+'</td></tr>').join('')+
    '<tr><td>'+t('当前 − 原版','Current − original')+'</td><td>'+sign(deltaSR)+deltaSR.toFixed(2)+t(' 个百分点',' pp')+'</td><td>'+sign(deltaSPL)+deltaSPL.toFixed(4)+'</td></tr>';
  $('coverage').textContent=n+' / '+DATA.total+' '+t('条已评分','cases scored');
  $('changes').textContent=t('原版失败转成功 '+s.gains+' 条，成功转失败 '+s.losses+' 条。',s.gains+' failures became successes; '+s.losses+' successes became failures.');
  $('recovery-totals').textContent=t(s.rollbackCases+' 条由 GPT 实际接管，预算 180 步；正式评分含失败任务。',s.rollbackCases+' cases with GPT takeover, with a 180-move budget. Formal scores include failures.');
  $('map-reset').textContent=t('地图复位','Reset map');
  $('map-gesture').textContent=t('拖动平移 · 滚轮以鼠标位置为中心缩放 · 双击复位','Drag to pan · wheel to zoom at cursor · double-click to reset');
  $('scope-note').textContent=t('本页为 '+DATA.cases.length+' 条正式评分的固定快照。其余 '+(DATA.total-DATA.cases.length)+' 条未评分任务不计入成绩；先前因接口余额不足中断、后已接续的尝试不重复计数。两版逐条匹配 episode ID 和 seed 2；SPL 为全部已评分任务的算术平均，包含失败。模型发言按原文展示，不代表独立核验。','Frozen snapshot of '+DATA.cases.length+' formally scored episodes. The remaining '+(DATA.total-DATA.cases.length)+' unscored episodes are excluded; earlier balance-related interruptions that were resumed are not double-counted. Paired by episode ID and seed 2; mean SPL includes all failures. Model statements are preserved and are not independent verification.');
  $('filter-label').textContent=t('筛选','Filter');$('case-label').textContent=t('任务','Case');
  $('prev-case').title=t('上一条','Previous case');$('next-case').title=t('下一条','Next case');
  $('map-title').textContent=t('轨迹与有效节点','Trajectories and retained nodes');
  drawLayerControls();
  $('map-seek-label').textContent=t('当前版本帧','Current frame');
  $('map').setAttribute('aria-label',$('map-title').textContent);
  $('wave-title').textContent=t('JEV 波形','JEV signal');
  $('wave-hint').textContent=t('原始概率 · 短线为最终有效节点','Raw probability · ticks are final retained nodes');
  $('event-title').textContent=t('在线事件','Online events');
  $('independent').textContent=t('两侧分别按各自的观测帧播放。点击事件可定位当前版本；地图圆点跟随两侧各自的进度。','Each run has its own observation timeline. Select an event to seek the current run. Map cursors follow the two timelines independently.');

}
function outcome(sr){return sr?t('成功','Success'):t('失败','Failure')}
function termination(key){return ({success:t('成功','Success'),fall:t('跌倒','Fall'),stuck:t('卡住','Stuck'),not_reach_goal:t('未到达目标','Goal not reached'),timeout:t('超时','Timeout'),max_steps:t('步数耗尽','Step limit')})[key]||key}
function drawArms(){
  $('players').innerHTML=arms.map(a=>'<article class="arm '+a+'"><h3>'+role(a)+'</h3><p class="metrics" id="metrics-'+a+'"></p><canvas class="frame" id="img-'+a+'" width="480" height="360" aria-label="'+role(a)+' RGB"></canvas><div class="controls"><button data-play="'+a+'"></button><button data-step="-1" data-arm="'+a+'" title="'+t('上一帧','Previous frame')+'">‹</button><input id="seek-'+a+'" type="range" min="0" step="1" aria-label="'+role(a)+'"><button data-step="1" data-arm="'+a+'" title="'+t('下一帧','Next frame')+'">›</button><span class="stamp" id="num-'+a+'"></span></div></article>').join('');
  for(const a of arms){
    const z=cc()[a];
    $('metrics-'+a).textContent=outcome(z.sr)+' · SPL '+z.spl.toFixed(3)+' · NE '+z.ne.toFixed(2)+' m · TL '+z.tl.toFixed(2)+' m · '+termination(z.end);
    $('seek-'+a).max=z.count-1;
    $('seek-'+a).oninput=e=>{pause(a);seek(a,Number(e.target.value))};
    document.querySelector('[data-play="'+a+'"]').onclick=()=>toggle(a);
    seek(a,frame[a]);
  }
  document.querySelectorAll('[data-step]').forEach(b=>b.onclick=()=>{const a=b.dataset.arm;pause(a);seek(a,frame[a]+Number(b.dataset.step))});
}
function pause(a){clearInterval(timer[a]);timer[a]=null;const b=document.querySelector('[data-play="'+a+'"]');if(b)b.textContent=t('播放','Play')}
function toggle(a){
  if(timer[a])return pause(a);
  if(frame[a]>=cc()[a].count-1)seek(a,0);
  timer[a]=setInterval(()=>{if(frame[a]>=cc()[a].count-1)return pause(a);seek(a,frame[a]+1)},220);
  document.querySelector('[data-play="'+a+'"]').textContent=t('暂停','Pause');
}
function rgb(a){
  const c=cc(), z=c[a], i=frame[a], slot=i%16;
  const src='media/'+c.id+'/'+z.sheets[Math.floor(i/16)];
  let image=cache.get(src);
  if(!image){
    image=new Image();cache.set(src,image);
    if(cache.size>12)cache.delete(cache.keys().next().value);
    image.src=src;
  }
  const canvas=$('img-'+a),ctx=canvas.getContext('2d');
  const paint=()=>{if(c!==cc()||i!==frame[a]||!canvas.isConnected)return;ctx.drawImage(image,(slot%4)*480,Math.floor(slot/4)*360,480,360,0,0,480,360)};
  if(image.complete&&image.naturalWidth)paint();else{ctx.clearRect(0,0,480,360);image.addEventListener('load',paint,{once:true})}
}
function frameLabel(i){
  const f=cc().current.frames[i];
  if(!f)return '—';
  return 'F'+f.step+(f.kind==='recovery'?' · R'+f.move+' · #'+f.call:f.kind==='terminal'?' · '+t('终止','terminal'):'');
}
function operation(x){return ({observe:t('观察','Observe'),forward:t('前进','Forward'),turn_left:t('左转','Turn left'),turn_right:t('右转','Turn right'),finish_return:t('声明完成','Declare completion')})[x]||''}
function seek(a,i){
  const z=cc()[a];frame[a]=Math.max(0,Math.min(i,z.count-1));
  $('seek-'+a).value=frame[a];
  $('num-'+a).textContent=(a==='current'?frameLabel(frame[a])+' '+operation(z.frames[frame[a]].action):'F'+frame[a])+' · '+(frame[a]+1)+'/'+z.count;
  if(a==='current'){$('map-seek').max=z.count-1;$('map-seek').value=frame[a];$('map-frame').textContent=frameLabel(frame[a])}
  if(!timer[a])pause(a);rgb(a);drawMap();drawWave();
}
function drawLayerControls(){
  const names={original:t('原版轨迹','Original path'),current:t('当前版本轨迹','Current path'),
    reference:t('参考路线','Reference route'),checkpoint:t('当前有效节点','Current retained nodes'),target:t('实际回退目标','Actual rollback target'),originalNodes:t('原版节点（未评审）','Original nodes (not reviewed)'),
    flagged:t('偏航节点 → 下一节点','Flagged node → next node'),local:t('GPT 实际纠错及续走','Actual GPT recovery and continuation'),
    jump:t('回退跳转','Rollback jump'),reviewed:t('被判偏航的评审区间','Segment judged off-route')};
  $('layers').innerHTML='<legend>'+t('地图图层','Map layers')+'</legend>'+Object.keys(layers).map(k=>{
    const sample=k==='checkpoint'?'circle':['reference','jump','reviewed'].includes(k)?'dashed':'';
    return '<label><input type="checkbox" data-layer="'+k+'" '+(layers[k]?'checked':'')+(k==='originalNodes'?' disabled':'')+'><i class="'+sample+'" style="--ink:'+colors[k]+'"></i>'+names[k]+'</label>';
  }).join('');
  $('map-note').textContent=t('○ 去重后有效节点，◆ 实际接管选用的回退目标，□ 评审终止节点，★ 目标。红色从偏航节点画到同段下一有效节点或接管起点；紫色为 GPT 实际运动，包括回退与继续导航。本轮为实走恢复，无物理跳转。原版未运行节点评审，因此没有原版节点。','○ Retained node, ◆ selected rollback target, □ reviewed terminal node, ★ goal. Red runs from a flagged node to the next retained node or takeover boundary; purple shows actual GPT motion including return and continuation. Recovery is physical walking, with no teleportation. The original run has no checkpoint reviews or node annotations.');
}
const tracks=DATA.cases.map(c=>({jumps:[],targets:new Set(c.target===null?[]:[c.target]),
  intervals:c.intervals.map(r=>({...r,from:r.fromSeq,to:r.toSeq})),
  corrections:c.corrections.map(r=>({...r,from:r.fromSeq,to:r.toSeq}))}));
function drawMap(){
  const c=cc(),g=DATA.maps[c.scene],svg=$('map'),track=tracks[selected];
  const xy=p=>[(p[0]-g.low[0])/g.resolution,(g.high[1]-p[1])/g.resolution];
  const project=p=>xy(p).map(v=>v.toFixed(2)).join(',');
  const path=(points,color,width,dash='')=>'<polyline points="'+points.map(project).join(' ')+'" fill="none" stroke="'+color+'" stroke-width="'+width+'" '+(dash?'stroke-dasharray="'+dash+'"':'')+'/>';
  const dot=(p,r,fill,stroke)=>{const [x,y]=xy(p);return '<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="1.5"/>'};
  const all=c.reference.concat(c.current.points,c.original.points).map(xy);
  let xs=all.map(p=>p[0]),ys=all.map(p=>p[1]),x=Math.min(...xs)-20,y=Math.min(...ys)-20;
  mapInitial=[x,y,Math.max(50,Math.max(...xs)-x+20),Math.max(50,Math.max(...ys)-y+20)];
  if(!mapView)mapView=[...mapInitial];applyMapView();
  let html='<image href="maps/'+c.scene+'.png" width="'+g.width+'" height="'+g.height+'" opacity=".68"/>';
  const group=(k,body)=>'<g data-map-layer="'+k+'">'+body+'</g>';
  if(layers.reference)html+=group('reference',path(c.reference,colors.reference,2,'4 3'));
  if(layers.original)html+=group('original',path(c.original.points,colors.original,2.4));
  if(layers.current){
    let start=0,body='';
    for(const e of track.jumps){
      body+=path(c.current.points.slice(start,e.seq+1),colors.current,2.5);
      start=e.after;
    }
    html+=group('current',body+path(c.current.points.slice(start),colors.current,2.5));
  }
  if(layers.jump)html+=group('jump',track.jumps.map(e=>path([c.current.points[e.seq],c.current.points[e.after]],colors.jump,2,'3 3')).join(''));
  function highlight(from,to,eventIndex,label,color,width,dash=''){
    const target=c.current.points[from], frames=frameLabel(from)+' → '+frameLabel(to);
    return '<g class="annotation" data-map-event="'+eventIndex+'" data-from="'+from+'" data-to="'+to+'"><title>'+esc(label+' · '+frames)+'</title>'+
      path(c.current.points.slice(from,to+1),color,width,dash)+dot(target,4.2,'none',color)+'</g>';
  }
  if(layers.reviewed)html+=group('reviewed',track.intervals.map(r=>highlight(r.previous,r.from,r.eventIndex,t('被判偏航的评审区间','Reviewed segment'),colors.reviewed,5,'5 2')).join(''));
  if(layers.flagged)html+=group('flagged',track.intervals.map(r=>{
    const end=r.endKind==='node'?t('下一有效节点','Next retained node'):r.endKind==='takeover'?t('接管起点','Takeover boundary'):t('本段结束','End of leg');
    return highlight(r.from,r.to,r.eventIndex,t('偏航节点','Flagged node')+' → '+end,colors.flagged,3.8);
  }).join(''));
  if(layers.local)html+=group('local',track.corrections.map(r=>highlight(r.from,r.to,r.eventIndex,t('GPT 恢复与续走','GPT recovery and continuation'),colors.local,3.2)).join(''));
  if(layers.checkpoint||layers.target){
    html+=group('checkpoint',c.nodes.map(n=>{
      const [x,y]=xy(c.current.points[n[0]]),used=track.targets.has(n[0])&&layers.target;
      if(!layers.checkpoint&&!used)return '';
      let symbol=dot(c.current.points[n[0]],2.5,'white',colors.checkpoint);
      if(used)symbol='<path d="M'+x+' '+(y-4)+'l4 4 -4 4 -4 -4z" fill="'+colors.checkpoint+'" stroke="white"/>';
      else if(n[4])symbol='<rect x="'+(x-2.5)+'" y="'+(y-2.5)+'" width="5" height="5" fill="white" stroke="'+colors.checkpoint+'"/>';
      const label=used?t('实际回退点','Rollback target'):n[4]?t('终止节点','Terminal node'):t('有效节点','Retained node');
      return '<g data-node="'+n[0]+'" class="annotation"><title>'+esc(label+' · '+n[3]+' · '+frameLabel(n[0]))+'</title>'+symbol+'</g>';
    }).join(''));
  }
  const [gx,gy]=xy(c.reference[c.reference.length-1]);
  html+='<text x="'+gx+'" y="'+(gy+4)+'" text-anchor="middle" font-size="14" fill="#991d35">★</text>';
  for(const a of ['original','current'])if(layers[a])html+='<g pointer-events="none">'+dot(c[a].points[frame[a]],a==='current'?3.8:5.2,colors[a],'white')+'</g>';
  svg.innerHTML=html;
}
function drawWave(){
  const c=cc(),x=f=>f*598/Math.max(1,c.current.count-1)+1,y=v=>65-60*v;
  let h='<path d="M0 65H600 M0 35H600" stroke="#d8e0d6" fill="none"/>';
  for(const [column,color] of [[1,'#9aa999'],[2,colors.current]]){
    let prev=-2,pts=[];
    function flush(){if(pts.length)h+='<polyline points="'+pts.join(' ')+'" fill="none" stroke="'+color+'" stroke-width="1.7"/>';pts=[]}
    for(const row of c.jev){if(row[0]!==prev+1||row[column]==null)flush();if(row[column]!=null)pts.push(x(row[0])+','+y(row[column]));prev=row[0]}
    flush();
  }
  for(const n of c.nodes)h+='<path d="M'+x(n[0])+' 57v10" stroke="'+colors.checkpoint+'" stroke-width="2"/>';
  $('wave').innerHTML=h+'<path d="M'+x(frame.current)+' 0v70" stroke="#253e39" stroke-width="2"/>';
}
function eventName(e){
  if(e.type==='takeover')return t('GPT 接管与实走恢复','GPT takeover and physical recovery');
  if(e.type==='message')return t('恢复发言','Recovery statement')+' #'+e.call;
  const verdict=e.answer?.verdict==='deviated'?t('偏航','Deviation'):t('一致','Consistent');
  return (e.initialization?t('初始化','Initialization'):e.terminal?t('终止评审','Terminal review'):e.node)+' · '+verdict;
}
function drawEvents(){
  const c=cc(),list=$('events');
  $('event-filter').innerHTML=[['important',t('报警与恢复','Alarms and recovery')],['all',t('全部偏航评审与恢复','All deviation reviews and recovery')]].map(([v,label])=>option(v,label,eventFilter)).join('');
  list.innerHTML=c.events.map((e,i)=>{
    if(eventFilter==='important'&&e.type==='deviation'&&e.answer?.verdict!=='deviated')return '';
    return '<button data-event="'+i+'" class="'+(i===chosenEvent?'selected':'')+'">'+esc(frameLabel(e.seq)+' · '+eventName(e))+'</button>';
  }).join('');
  if(!list.children.length)list.textContent=t('本条没有报警或恢复事件。切换“全部”可查看评审。','No alarms or recovery. Switch to all events to inspect reviews.');
  const e=c.events[chosenEvent];
  if(!e){$('detail').textContent=t('选择事件查看判断、实际提示词或恢复发言，并定位到对应画面。','Select an event to inspect its decision, actual prompt or recovery statement and seek its image.');return}
  let html='<b>'+esc(eventName(e)+' · '+frameLabel(e.seq))+'</b>';
  const paragraph=(title,body)=>body?'<p><strong>'+title+'</strong> '+esc(body)+'</p>':'';
  const button=(seq,label)=>'<button data-frame="'+seq+'">'+esc(label+' · '+frameLabel(seq))+'</button>';
  if(e.type==='message')html+=paragraph(t('模型原话（非独立核验）','Model statement (not independently verified)'),e.text[lang]);
  else if(e.type==='takeover'){
    html+=paragraph(t('目标与动作','Target and moves'),e.targetId+' · '+e.movements+'/180');
    html+=paragraph(t('模型是否声明完成','Model declared completion'),e.declared?t('是','Yes'):t('否','No'));
    const stops={model_declared_complete:t('模型调用完成动作','Model called completion action'),physical_terminal:t('仿真物理终止','Physical simulation terminal'),movement_budget:t('移动预算耗尽','Movement budget exhausted'),movement_limit:t('移动预算耗尽','Movement budget exhausted'),budget_exhausted:t('移动预算耗尽','Movement budget exhausted')};
    html+=paragraph(t('接管结束原因','Takeover stop reason'),stops[e.stop]||e.stop);
    html+='<div class="line">'+button(e.target,t('回退目标观测','Target observation'))+button(e.seq,t('接管起点','Takeover boundary'))+button(c.current.count-1,t('最终观测','Final observation'))+'</div>';
    html+='<details><summary>'+t('实际发送的恢复提示词（完整）','Actual recovery prompt (complete)')+'</summary><p class="prompt">'+esc(e.prompt[lang])+'</p></details>';
  }else if(e.answer){
    const a=e.answer;
    html+=paragraph(t('区间','Segment'),a.previous_id+' → '+a.current_id)+paragraph(t('模型描述','Model description'),a.segment_summary?.[lang])+paragraph(t('判断理由','Rationale'),a.reason?.[lang])+paragraph(t('任务进度','Task progress'),a.semantic_progress?.[lang]);
    html+='<div class="line">'+button(e.fromSeq,t('区间起点','Segment start'))+button(e.nodeSeq,t('区间终点','Segment end'))+'</div>';
    for(const [title,rows] of [[t('指令证据','Instruction evidence'),(a.instruction_evidence||[]).map(v=>v['quote_'+lang])],[t('观测证据','Visual evidence'),(a.visual_evidence||[]).map(v=>'F'+v.frames.join(', F')+' · '+v.description[lang])],[t('不确定性','Uncertainties'),(a.uncertainties||[]).map(v=>v[lang])]]){
      if(rows.length)html+='<details><summary>'+title+'</summary><ul>'+rows.map(v=>'<li>'+esc(v)+'</li>').join('')+'</ul></details>';
    }
    html+='<details><summary>'+t('本轮可见观测帧','Available observation frames')+'</summary><div class="line">'+e.inputFrames.map(f=>button(e.frameLinks[f],'F'+f)).join('')+'</div></details>';
  }
  $('detail').innerHTML=html;
}
function duration(s){const n=Math.round(s),m=Math.floor(n/60),sec=n%60;return t(m+' 分 '+sec+' 秒',m+'m '+sec+'s')}
function render(){
  drawHeader();drawNavigation();const c=cc();
  $('case-title').textContent=c.id;$('case-outcome').textContent=filterName(change(c))+' · '+(c.rollbacks?t('已由 GPT 接管','GPT took over'):t('未接管','No takeover'));
  $('timing').textContent=t('任务耗时：当前 ','Episode duration: current ')+duration(c.current.elapsed)+' / '+t('原版 ','original ')+duration(c.original.elapsed)+t('；当前评审等待 ','; current review waiting ')+duration(c.current.review)+t('，GPT 恢复 ','; GPT recovery ')+duration(c.current.recovery)+t('。不含模型和场景加载；运行日期/服务器不同。','. Excludes model/scene loading; runs used different dates/servers.');
  $('instruction').textContent=c.instruction[lang];drawArms();drawEvents();
}
function choose(i){
  arms.forEach(pause);mapView=null;selected=i;frame.current=frame.original=0;chosenEvent=null;render();
}
$('case').onchange=e=>choose(Number(e.target.value));
$('filter').onchange=e=>{filter=e.target.value;const rows=matching();if(rows.length)choose(rows[0].i)};
for(const [id,step] of [['prev-case',-1],['next-case',1]])$(id).onclick=()=>{const m=matching();choose(m[m.findIndex(x=>x.i===selected)+step].i)};
for(const l of ['zh','en'])$(l).onclick=()=>{arms.forEach(pause);lang=l;render()};
$('events').onclick=e=>{const b=e.target.closest('[data-event]');if(!b)return;chosenEvent=Number(b.dataset.event);pause('current');seek('current',cc().events[chosenEvent].seq);drawEvents()};
$('detail').onclick=e=>{const b=e.target.closest('[data-frame]');if(b){pause('current');seek('current',Number(b.dataset.frame))}};
$('layers').onchange=e=>{const k=e.target.dataset.layer;if(k in layers){layers[k]=e.target.checked;drawMap()}};
$('map-seek').oninput=e=>{pause('current');seek('current',Number(e.target.value))};
$('map').onclick=e=>{
  if(suppressMapClick){suppressMapClick=false;return}
  const g=e.target.closest('[data-node],[data-map-event]');if(!g)return;
  pause('current');
  if(g.dataset.node!==undefined){seek('current',Number(g.dataset.node));return}
  chosenEvent=Number(g.dataset.mapEvent);seek('current',Number(g.dataset.from));drawEvents();
};
$('event-filter').onchange=e=>{eventFilter=e.target.value;chosenEvent=null;drawEvents()};
document.addEventListener('visibilitychange',()=>{if(document.hidden)arms.forEach(pause)});
function applyMapView(){$('map').setAttribute('viewBox',mapView.join(' '))}
function mapPoint(event){const p=$('map').createSVGPoint();p.x=event.clientX;p.y=event.clientY;return p.matrixTransform($('map').getScreenCTM().inverse())}
function resetMap(){mapView=[...mapInitial];applyMapView()}
$('map-reset').onclick=resetMap;
$('map').ondblclick=e=>{e.preventDefault();resetMap()};
$('map').addEventListener('wheel',e=>{
  e.preventDefault();const p=mapPoint(e),factor=Math.exp(Math.max(-1,Math.min(1,e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?430:1)*.0015)));
  const scale=Math.max(.04,Math.min(8,mapView[2]/mapInitial[2]*factor)),f=scale*mapInitial[2]/mapView[2];
  mapView=[p.x+(mapView[0]-p.x)*f,p.y+(mapView[1]-p.y)*f,mapView[2]*f,mapView[3]*f];applyMapView();
},{passive:false});
$('map').addEventListener('pointerdown',e=>{
  if(e.button!==0)return;arms.forEach(pause);suppressMapClick=false;
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,start:mapPoint(e),view:[...mapView],inverse:$('map').getScreenCTM().inverse()};
  $('map').setPointerCapture(e.pointerId);$('map').classList.add('dragging');
});
$('map').addEventListener('pointermove',e=>{
  if(!drag||drag.id!==e.pointerId)return;
  const p=$('map').createSVGPoint();p.x=e.clientX;p.y=e.clientY;const q=p.matrixTransform(drag.inverse);
  if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>3)suppressMapClick=true;
  mapView=[drag.view[0]+drag.start.x-q.x,drag.view[1]+drag.start.y-q.y,...drag.view.slice(2)];applyMapView();
});
for(const type of ['pointerup','pointercancel','lostpointercapture'])$('map').addEventListener(type,e=>{if(drag?.id===e.pointerId){drag=null;$('map').classList.remove('dragging')}});
render();

