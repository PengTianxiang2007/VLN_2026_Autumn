'use strict';
const cases=JSON.parse($('payload').textContent);
$('payload').remove();
const labels={
 ok:['通过','Verified'],no:['缺少有效出口','Missing exit'],repeat:['重复记录','Duplicate'],
 early:['过早确认','Premature choice'],uncertain:['存疑','Uncertain'],wrong:['方向或地标错误','Wrong direction or landmark']
};
const actions={S:['起点','Start'],F:['前进','Forward'],L:['左转','Left turn'],R:['右转','Right turn'],X:['停止','Stop']};
const filters=[
 ['全部轨迹','All trajectories'],['全部通过','All verified'],['部分通过','Some verified'],['均未通过','None verified']
];
const passed=q=>q.events.filter(e=>e.status==='ok').length;
const category=q=>passed(q)===q.events.length?1:passed(q)?2:3;
let lang=0,c,frame=0,selected=0,filter=0,timer=null,imageToken=0;
const tr=(zh,en)=>lang?en:zh;
const statusLabel=s=>labels[s][lang];
const safe=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const two=v=>String(v).padStart(2,'0');
const windowLabel=w=>'F'+w[0]+'–'+w[1];
const subset=()=>cases.filter(q=>!filter||category(q)===filter);
const jumpButton=(f,label)=>'<button class="jump" data-frame="'+f+'">'+label+'</button>';
function buttonLabels(){
 $('play').textContent=timer?tr('Ⅱ  暂停','Ⅱ  Pause'):tr('▶  播放','▶  Play');
}
function localize(){
 document.documentElement.lang=lang?'en':'zh-CN';
 document.title=tr('岔路记忆回放','Fork memory replay')+' · OpenNav';
 $('zh').classList.toggle('on',lang===0);$('en').classList.toggle('on',lang===1);
 for(const [id,label] of Object.entries({
  title:['岔路记忆回放','Fork memory replay'],subtitle:['OpenNav  /  Q4 · T 版  /  每 10 步监督','OpenNav  /  Q4 · T  /  10-step checks'],
  instLabel:['任务指令','Instruction'],rgbLabel:['第一视角','Camera view'],planLabel:['俯视地图','Top-down map'],
  startLabel:['起点','Start'],goalLabel:['目标','Goal'],pathLabel:['轨迹','Path'],refLabel:['参考路径','Reference'],
  checkLabel:['监督点','Checks'],stepLabel:['帧','Frame'],eventLabel:['岔路','Fork'],detailLabel:['岔路存档','Saved forks'],
  rawLabel:['查看原始存档 JSON','View original JSON'],evidenceLabel:['存档窗口的输入帧','Input frames at storage'],
  thumbInfo:['点击缩略图查看原始视角','Select a thumbnail to inspect the view'],
  hint:['点击地图编号跳到观察帧。引线末端标出当时的相机位置，岔路中心没有单独的坐标。','Select a map number to jump to its observation. Each line ends at the camera position. The junction center has no recorded coordinates.'],
  aboutLabel:['查看标记、复核和回读的判定方法','Map key, review criteria and readback'],
  footer:['左右键逐帧查看  ·  空格播放或暂停  ·  滚轮缩放地图，拖动平移','Arrow keys step through frames  ·  Space plays or pauses  ·  Scroll to zoom and drag to pan']
 }))$(id).textContent=label[lang];
 for(const [id,label] of Object.entries({
  cases:['选择轨迹','Select trajectory'],filter:['按复核结果筛选','Filter by review'],prevCase:['上一条轨迹','Previous trajectory'],nextCase:['下一条轨迹','Next trajectory'],
  back:['上一帧','Previous frame'],forward:['下一帧','Next frame'],speed:['播放速度','Playback speed'],plus:['放大地图','Zoom in'],minus:['缩小地图','Zoom out'],
  reset:['恢复地图视野','Reset map'],level:['切换跟随、下层或上层','Switch between auto, lower and upper levels'],
  map:['导航网格与逐帧位姿','Navigation mesh and recorded poses']
 })){
  $(id).title=label[lang];$(id).setAttribute('aria-label',label[lang])
 }
 $('summary').innerHTML=[
  ['22/24',tr('有存档的轨迹','With records'),''],['59',tr('已存记录','Saved'),''],
  ['20',tr('复核通过','Verified'),'pass'],['39',tr('原样回读','Read back'),'read']
 ].map(([v,name,cls])=>'<div class="stat '+cls+'"><b>'+v+'</b>'+name+'</div>').join('');
 $('about').innerHTML=[
  tr('导出开发组 24 条轨迹中有存档的 22 条。相同轨迹、相同观察帧只保留最终版本。59 条记录中有 20 条通过，分布在 16 条轨迹上。不同编号可能记录了同一地点。','This export covers the 22 of 24 development trajectories that saved forks. Each observation frame retains its final record per trajectory. Of 59 entries, 20 passed review across 16 trajectories. Different numbers may refer to the same location.'),
  tr('地图默认显示整条轨迹的全部存档。蓝色编号为当前项，绿色为通过，其余为灰色。蓝色箭头表示相机朝向。实线为已走轨迹，虚线为后续轨迹。淡色标记在另一层。监督点中红色为报警，橙色为未报警。','The map initially shows all saved forks for the entire trajectory. Blue marks the selection, green marks verified entries and gray marks other entries. The blue arrow shows camera heading. The solid line is the traversed path and the dashed line is the remaining path. Faded markers are on the other level. Red check points mark alarms and orange ones mark checks without an alarm.'),
  tr('复核依据是当时的第一视角和动作。两个出口可区分时，未选路也可以通过。已选路还要有后续位移支持。地图、参考路径和复核意见仅供事后查看，未用于模型判断。','Review used the original camera views and actions. Two distinguishable exits can pass without a recorded choice. A chosen exit also requires subsequent movement to support it. The map, reference route and review notes are for retrospective inspection only and were excluded from model decisions.'),
  tr('观察帧对应 at，选路证据帧对应 via。choice 为 0 表示未选路。后续请求里的 at、exits、choice 和 via 全都匹配，才计为原样回读。39 条被回读的记录中有 14 条通过了复核。回读无法证明模型采纳了这条信息。','The observation frame is at and the choice evidence frame is via. A choice of 0 means unresolved. A readback requires an exact match on at, exits, choice and via in a later request. Of 39 entries read back, 14 passed review. A readback alone cannot show whether the model used the information.'),
  tr('本页 22 条中，原版和 T 版的导航成功率均为 17/22（77.27%），含失败的平均 SPL 均为 0.718280。完整 24 条中两版均为 18/24（75%），平均 SPL 为 0.694415。两版复用相同的离线轨迹，未接管导航。','On these 22 trajectories, the baseline and T both have an SR of 17/22 (77.27%) and a mean SPL of 0.718280 including failures. Across all 24, both have an SR of 18/24 (75%) and a mean SPL of 0.694415. They replayed identical recorded trajectories without taking control.')
 ].map(x=>'<p>'+x+'</p>').join('');
 $('filter').replaceChildren(...filters.map((s,i)=>new Option(s[lang]+' · '+cases.filter(q=>!i||category(q)===i).length,String(i))));
 $('filter').value=filter;
 buttonLabels();
 if(c){renderCase();renderDetail();syncView()}
}
function renderCase(){
 const group=subset();
 $('cases').replaceChildren(...group.map((q,i)=>new Option(two(i+1)+' / '+two(group.length)+'   ·   '+q.expert+'  #'+q.eid+'   ·   '+passed(q)+'/'+q.events.length+tr(' 通过',' verified'),q.id)));
 $('cases').value=c.id;
 $('scene').textContent=tr('场景 ','Scene ')+c.scene;
 $('results').innerHTML='<span class="badge '+(c.success?'ok':'no')+'">'+(c.success?tr('导航成功','Success'):tr('导航失败','Failure'))+'</span><span>SPL '+c.spl.toFixed(3)+'</span>';
 $('instruction').textContent=c.instruction[lang];
 $('toggleLabel').textContent=tr('显示已存岔路口','Show saved forks')+' ('+c.events.length+')';
 $('verified').textContent=tr('本轨迹通过 ','Verified ')+passed(c)+' / '+c.events.length;
 $('seek').max=c.rgb.length-1;
 $('eventSeek').max=c.events.length-1;
 $('eventSeek').disabled=c.events.length===1;
 $('prevCase').disabled=$('nextCase').disabled=group.length===1;
}
function renderDetail(){
 const e=c.events[selected];
 $('tabs').innerHTML=c.events.map((f,i)=>'<button data-select="'+i+'" aria-pressed="'+(i===selected)+'" class="'+(i===selected?'on':'')+'" title="'+statusLabel(f.status)+'"><b><i class="'+f.status+'"></i>#'+(i+1)+'</b><small>F'+f.at+'</small></button>').join('');
 $('entry').innerHTML=jumpButton(e.at,tr('观察帧 ','Observed ')+'F'+e.at)+(e.choice?jumpButton(e.via,tr('选路证据 ','Evidence ')+'F'+e.via):'<span class="dim">'+tr('模型未选路','No choice recorded')+'</span>');
 $('exits').innerHTML=e.exits[lang].map((v,i)=>{
  const choice=e.choice===i+1;
  return '<div class="exit'+(choice?' chosen':'')+'"><b>'+(i+1)+'</b><span>'+safe(v)+'</span>'+(choice?'<em>✓ '+tr('模型选择','Chosen')+'</em>':'')+'</div>';
 }).join('');
 $('review').innerHTML='<div class="row"><strong>'+tr('画面复核','Visual review')+'</strong><span class="badge '+e.status+'">'+statusLabel(e.status)+'</span></div><p>'+safe(e.note[lang])+'</p>';
 $('reads').innerHTML='<div class="row"><strong>'+tr('后续原样回读','Exact readback')+'</strong>'+(e.reads.length?e.reads.map(w=>jumpButton(w[1],windowLabel(w))).join(''):'<span class="dim">'+tr('无','None')+'</span>')+'</div>';
 $('json').textContent=JSON.stringify({at:e.at,exits:e.exits[1],choice:e.choice,via:e.via},null,2);
 $('evidenceWindow').textContent='#'+(selected+1)+' · '+windowLabel(e.window);
 $('thumbs').style.setProperty('--count',e.views.length);
 $('thumbs').innerHTML=e.views.map(v=>'<button data-frame="'+v+'"><img alt="F'+v+'" src="'+c.rgb[v]+'">'+(v===e.at?'<em>'+tr('观察','Seen')+'</em>':v===e.via&&e.via?'<em class="via">'+tr('选路','Choice')+'</em>':'')+'<span>F'+v+'</span></button>').join('');
}
function showFrame(){
 const rgb=$('rgb'),target=c.id+'/'+frame,uri=c.rgb[frame];
 rgb.alt=tr('第一视角 ','Camera view ')+c.expert+' #'+c.eid+' · F'+frame;
 if(rgb.dataset.frame===target&&rgb.complete&&rgb.naturalWidth)return;
 const token=++imageToken;
 rgb.style.visibility='hidden';rgb.dataset.frame='';
 $('loading').textContent=tr('读取画面…','Loading…');$('loading').hidden=false;
 rgb.onload=()=>{
  if(token!==imageToken)return;
  rgb.dataset.frame=target;rgb.style.visibility='visible';$('loading').hidden=true;
  if(timer&&frame+1<c.rgb.length){const preload=new Image();preload.src=c.rgb[frame+1]}
 };
 rgb.onerror=()=>{
  if(token!==imageToken)return;
  stop();$('loading').textContent=tr('画面读取失败，点击重试','Image unavailable. Select to retry.');$('loading').onclick=showFrame;
 };
 rgb.src=uri;
}
function syncView(){
 const p=c.map.path[frame],last=c.rgb.length-1;
 $('seek').value=frame;$('eventSeek').value=selected;
 $('frameN').textContent=frame+' / '+last;$('eventN').textContent=(selected+1)+' / '+c.events.length;
 $('frameInfo').textContent='F'+two(frame)+' / '+last+'  ·  '+p[6].toFixed(2)+' m';
 $('action').textContent=actions[p[4]][lang]+(p[5]?tr(' · 碰撞',' · Collision'):'');
 const event=c.events[selected];
 const q=c.checks.find(v=>v.start===event.window[0]&&v.end===event.window[1]&&frame>=v.start&&frame<=v.end)||c.checks.find(v=>v.end>=frame);
 $('window').textContent=q?((q.stop?tr('拟停复核','STOP review'):tr('监督窗口','Check'))+' · '+windowLabel([q.start,q.end])+(q.alarm?tr(' · 报警',' · Alarm'):'')):tr('任务结束','Finished');
 $('back').disabled=frame===0;$('forward').disabled=frame===last;
 for(const b of document.querySelectorAll('[data-frame]'))if(b!==$('rgb'))b.classList.toggle('now',Number(b.dataset.frame)===frame);
 drawMap();showFrame();
}
function stop(){
 if(timer)clearInterval(timer);timer=null;buttonLabels();
}
function seek(f,follow=true){
 frame=clamp(f,0,c.rgb.length-1);
 if(follow){
  let next=0;
  c.events.forEach((e,i)=>{if(e.at<=frame)next=i});
  if(selected!==next){selected=next;renderDetail()}
 }
 syncView();
}
function selectEvent(i){
 stop();selected=clamp(i,0,c.events.length-1);
 manual=-1;renderDetail();seek(c.events[selected].at,false);
}
function pick(id){
 stop();c=cases.find(q=>q.id===id);
 if(!c)throw Error('Unknown trajectory');
 selected=0;frame=c.events[0].at;
 initMap();renderCase();renderDetail();syncView();
}
function cycle(delta){
 const rows=subset();pick(rows[(rows.indexOf(c)+delta+rows.length)%rows.length].id);
}
function play(){
 if(timer){stop();return}
 if(frame===c.rgb.length-1)seek(0);
 timer=setInterval(()=>{
  if(!$('rgb').dataset.frame)return;
  seek(frame+1);
  if(frame===c.rgb.length-1)stop();
 },460/Number($('speed').value));buttonLabels();
}
$('zh').onclick=()=>{lang=0;localize()};
$('en').onclick=()=>{lang=1;localize()};
$('filter').onchange=e=>{
 filter=Number(e.target.value);
 if(subset().includes(c))renderCase();else pick(subset()[0].id);
};
$('cases').onchange=e=>pick(e.target.value);
$('prevCase').onclick=()=>cycle(-1);$('nextCase').onclick=()=>cycle(1);
$('seek').oninput=e=>{stop();seek(Number(e.target.value))};
$('eventSeek').oninput=e=>selectEvent(Number(e.target.value));
$('back').onclick=()=>{stop();seek(frame-1)};
$('forward').onclick=()=>{stop();seek(frame+1)};
$('play').onclick=play;$('speed').onchange=()=>{if(timer){stop();play()}};
$('tabs').onclick=e=>{const b=e.target.closest('[data-select]');if(b)selectEvent(Number(b.dataset.select))};
for(const id of ['entry','reads','thumbs'])$(id).onclick=e=>{
 const b=e.target.closest('button[data-frame]');if(b){stop();seek(Number(b.dataset.frame),false)}
};
document.addEventListener('keydown',e=>{
 if(e.altKey||e.metaKey||e.ctrlKey||e.target.matches('input,select,textarea'))return;
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();stop();seek(frame+(e.key==='ArrowLeft'?-1:1))}
 if(e.code==='Space'&&!e.target.matches('button,summary')){e.preventDefault();play()}
});
localize();pick('open_asena-1139');
