'use strict';
const cases=JSON.parse($('payload').textContent),media=[];
for(const chunk of document.querySelectorAll('script.media')){
 media.push(...JSON.parse(chunk.textContent));chunk.remove()
}
$('payload').remove();
let c,frame=0,wi=0,selected=-1,lang=0,filter=0,timer=null,imageToken=0,expanded=false;
const tr=(zh,en)=>lang?en:zh, two=x=>String(x).padStart(2,'0');
const actions={S:['起点','Start'],F:['前进','Forward'],L:['左转','Turn left'],R:['右转','Turn right'],X:['停止','Stop']};
const labels={pre:['报警前','Before'],now:['报警当轮','At alarm'],post:['报警后','After']};
const statusLabel=s=>labels[s][lang];
const filters=[
 ['全部轨迹','All trajectories',()=>true],
 ['全程有记录','With records',q=>q.events.length>0],
 ['全程无记录','No records',q=>!q.events.length],
 ['仅报警后有记录','First saved later',q=>q.events.length&&!q.through],
 ['行进中首次报警','First alarm en route',q=>!q.stop],
 ['拟停时首次报警','First alarm at STOP',q=>q.stop]
];
const subset=()=>cases.filter(filters[filter][2]);
const range=w=>'F'+w.start+'–'+w.end;
const jump=(f,label)=>'<button class="jump" data-frame="'+f+'">'+label+'</button>';
function buttonLabels(){
 $('play').textContent=timer?tr('Ⅱ  暂停','Ⅱ  Pause'):tr('▶  播放','▶  Play');
}
function localize(){
 document.documentElement.lang=lang?'en':'zh-CN';
 $('zh').classList.toggle('on',!lang);$('en').classList.toggle('on',!!lang);
 for(const [id,label] of Object.entries({
  title:['岔路口回放','Junction replay'],subtitle:['AJ · fork 精简版  /  每 10 步监督','AJ · Frame only  /  10-step checks'],
  instLabel:['任务指令','Instruction'],rgbLabel:['第一视角','Camera view'],planLabel:['俯视地图','Top-down map'],
  startLabel:['起点','Start'],goalLabel:['目标','Goal'],pathLabel:['轨迹','Path'],refLabel:['参考路径','Reference'],
  checkLabel:['监督点','Checks'],alarmKey:['首次报警','First alarm'],stepLabel:['逐帧','Frame'],eventLabel:['监督轮次','Check'],
  detailLabel:['AJ 保存的岔路口','Saved by AJ'],alarmTitle:['首次报警','First alarm'],
  evidenceLabel:['本轮输入帧','Check inputs'],nearLabel:['拟停复核的补充画面','Additional STOP review frames'],
  hint:['点击地图编号或右侧帧号，查看 AJ 记录的画面。引线指向当时的相机位置，多个编号可能对应同一地点。','Select a number on the map or a saved frame to inspect it. The line points to the camera position at that frame. Multiple records may show the same location.'],
  aboutLabel:['抽样方法、时间口径与地图图例','Sampling, timing and map key'],
  footer:['左右键逐帧查看  ·  空格播放或暂停  ·  滚轮缩放地图，拖动平移','Arrow keys step through frames  ·  Space plays or pauses  ·  Scroll to zoom and drag to pan']
 }))$(id).textContent=label[lang];
 document.title=$('title').textContent+' · AJ';
 for(const [id,label] of Object.entries({
  cases:['选择轨迹','Choose trajectory'],filter:['筛选轨迹','Filter trajectories'],prevCase:['上一条轨迹','Previous trajectory'],nextCase:['下一条轨迹','Next trajectory'],
  back:['上一帧','Previous frame'],forward:['下一帧','Next frame'],speed:['播放速度','Playback speed'],plus:['放大地图','Zoom in'],minus:['缩小地图','Zoom out'],
  reset:['恢复地图视野','Reset map'],level:['切换跟随、下层或上层','Switch between auto, lower and upper levels'],
  map:['导航网格与逐帧位姿','Navigation mesh and recorded poses'],lastCheck:['上一轮','Previous check'],nextCheck:['下一轮','Next check']
 })){
  $(id).title=label[lang];$(id).setAttribute('aria-label',label[lang])
 }
 $('summary').innerHTML=[['40',tr('抽样轨迹','Sampled'),''],['30',tr('有记录','With records'),'pass'],['10',tr('全程无记录','No records'),'']].map(([v,name,cls])=>'<div class="stat '+cls+'"><b>'+v+'</b>'+name+'</div>').join('');
 $('about').replaceChildren(...[
  tr('从导航失败且 AJ 报过警的 153 条轨迹中分层随机抽取。01–30 来自全程有记录的 130 条，31–40 来自全程无记录的 23 条。抽样种子为 20261228。所选 40 条在原版和 AJ 的导航成功率均为 0/40，平均 SPL 均为 0。','We drew a stratified random sample of 40 from 153 failed trajectories with AJ alarms. Cases 01–30 come from 130 with records and 31–40 from 23 without records. The sampling seed was 20261228. Both the original and AJ have 0/40 navigation successes and mean SPL 0 on this selection.'),
  tr('编号按观察帧排序。绿色表示首次报警之前写入，橙色表示首次报警当轮写入，灰色表示之后写入，蓝色表示当前选中。AJ 只存帧号，不回读。记录数按轨迹内不同帧号统计，未经人工判定。','Numbers follow observation frame order. Green, orange and gray indicate writes before, during and after the first alarm. Blue marks the selection. AJ saves only frame numbers and does not read them back. Counts use distinct frames per trajectory, without human validation.'),
  tr('蓝色箭头为相机朝向，红色虚线圈为首次报警。实线表示已走轨迹，虚线表示后续轨迹。浅色部分在另一高度层。开启监督点后，红点表示报警，橙点表示未报警。地图、参考路径和目标仅用于回放。','The blue arrow shows camera heading. The red dashed ring marks the first alarm. Solid and dashed paths show past and future motion. Faded features belong to the other height layer. Check points are red for alarms and orange otherwise. The map, reference and goal are only used in this viewer.'),
  tr('普通轮显示本段输入帧。拟停时会回看全程抽帧，若触发补充复核则另列接近终点的画面。点击缩略图时保留当前监督轮次。','Regular checks show the sampled frames of that segment. STOP reviews sample the full trajectory and may also examine approach frames, shown separately. Selecting a thumbnail keeps its check open.')
 ].map(t=>{const p=document.createElement('p');p.textContent=t;return p}));
 $('filter').replaceChildren(...filters.map((a,i)=>new Option(a[lang]+' · '+cases.filter(a[2]).length,i)));
 $('filter').value=filter;
 buttonLabels();
 if(c){renderCase();renderWindow();syncView()}
}
function fold(){
 const text=$('instruction');
 text.classList.add('fold');
 const long=text.scrollHeight>text.clientHeight+2;
 text.classList.toggle('fold',!expanded);
 $('expand').hidden=!long;
 $('expand').textContent=expanded?tr('收起','Show less'):tr('展开完整指令','Read full instruction');
 $('expand').setAttribute('aria-expanded',String(expanded));
}
function renderCase(){
 $('cases').replaceChildren(...subset().map(q=>new Option(two(q.n)+'/40   ·   '+q.expert+'   '+q.dataset+' #'+q.eid+'   ·   '+q.events.length+tr(' 条记录',' saved'),q.id)));
 $('cases').value=c.id;
 $('scene').textContent=c.scene+'   /   '+c.id;
 $('instruction').textContent=lang?c.instruction:c.instructionZh;
 fold();
 $('alarmJump').textContent=tr('回到首次报警','First alarm')+'  F'+c.first;
 $('results').textContent=(c.stop?tr('拟停报警','STOP alarm'):tr('行进中报警','En route'))+'  ·  '+tr('导航失败','Navigation failed');
 $('seek').max=c.rgb.length-1;$('eventSeek').max=c.checks.length-1;
 const n=c.events.length;
 $('toggleLabel').textContent=tr('显示已存岔路口','Show records')+' ('+n+')';
 $('verified').textContent=n?tr('全程 '+n+' 条记录',n+' saved'):tr('全程无记录','No records');
 $('verified').classList.toggle('none',!n);
 $('totals').innerHTML=['pre','now','post'].map((s,i)=>'<div class="total '+s+'"><b>'+[c.prior,c.through-c.prior,n-c.through][i]+'</b>'+statusLabel(s)+'</div>').join('');
 $('timing').textContent=!n?tr('全部 '+c.checks.length+' 轮均未保存岔路口。','No records in any of the '+c.checks.length+' checks.'):
  !c.through?tr('首次报警时为 0，直到 F'+c.events[0].saved+' 才写入。','None at first alarm. First saved at F'+c.events[0].saved+'.'):
  tr('首次报警当轮结束时，已存 '+c.through+' 条。',''+c.through+' saved by the end of the first alarm check.');
 $('tabs').replaceChildren(...c.events.map((e,i)=>{
  const el=document.createElement('button');
  el.innerHTML='<b>'+(i+1)+'</b> F'+e.at;
  el.className=e.status;el.onclick=()=>selectEvent(i);
  el.title=statusLabel(e.status)+' · '+tr('写入于 ','Saved at ')+'F'+e.saved;
  return el
 }));
 $('first').textContent='F'+c.first;
 $('kind').textContent=c.stop?tr('拟停复核','STOP review')+' · '+c.stage:tr('行进中','En route');
 $('fact').textContent=c.fact?(lang?c.fact:c.factZh):tr('模型在拟停复核中判为 C，本轮没有输出文字说明。','The model returned C during the STOP review and gave no written description.');
 $('proof').innerHTML=c.evidence===null?'':jump(c.evidence,tr('查看模型引用帧','Cited frame')+'  F'+c.evidence);
 renderEntry();
}
function renderEntry(){
 [...$('tabs').children].forEach((el,i)=>{el.classList.toggle('on',i===selected);el.setAttribute('aria-pressed',String(i===selected))});
 const e=c.events[selected];
 if(e){
  $('entry').innerHTML='<strong>#'+(selected+1)+' · '+tr('观察帧','Observed')+' F'+e.at+' · '+statusLabel(e.status)+'</strong><div class="row">'+tr('第 '+(e.check+1)+' 轮写入','Saved in check '+(e.check+1))+' '+jump(e.saved,tr('写入帧','Write frame')+' F'+e.saved)+'<code>{"at":'+e.at+'}</code></div>';
 }else if(c.events.length){
  $('entry').textContent=tr('点击编号查看原图和写入时间。编号按帧排列，未经人工筛选。','Select a record to view its frame and write time. Records are ordered by frame, without manual filtering.');
 }else{
  $('entry').innerHTML='<div class="empty">'+tr('可从起点回放，或切换下方监督轮次，检查沿途有没有漏记的岔路口。','Replay from the start or browse check inputs to look for missed junctions.')+'<div class="row">'+jump(0,tr('查看起点','Go to start'))+'</div></div>';
 }
}
function thumbnails(id,views,w){
 const box=$(id);
 box.style.setProperty('--count',Math.max(1,views.length));
 box.replaceChildren(...views.map(f=>{
  const b=document.createElement('button'),img=document.createElement('img');
  b.dataset.frame=f;img.src=media[c.rgb[f]];img.alt='F'+f;b.append(img);
  const labels=[];
  if(w.marks.includes(f))labels.push(tr('已存','Saved'));
  if(f===c.first)labels.push(tr('首报','Alarm'));
  if(w===c.checks[c.fi]&&f===c.evidence)labels.push(tr('引用','Cited'));
  if(labels.length){
   const label=document.createElement('em');label.textContent=labels.join(' · ');
   label.className=f===c.first?'alarmFrame':w.marks.includes(f)?'via':'';
   b.append(label)
  }
  const span=document.createElement('span');span.textContent='F'+f;b.append(span);
  b.onclick=()=>{stop();seek(f,wi)};
  return b;
 }));
}
function renderWindow(){
 const w=c.checks[wi];
 $('evidenceWindow').textContent=(wi+1)+' / '+c.checks.length+'  ·  '+(w.stop?'STOP':range(w));
 $('thumbInfo').textContent=(w.alarm?tr('报警','Alarm'):tr('未报警','No alarm'))+' · '+tr('本轮记录 '+w.marks.length+' 条',w.marks.length+' saved');
 $('thumbInfo').classList.toggle('alarm',w.alarm);
 $('lastCheck').disabled=!wi;$('nextCheck').disabled=wi===c.checks.length-1;
 thumbnails('thumbs',w.views,w);
 $('nearby').hidden=!w.approach.length;
 thumbnails('extras',w.approach,w)
}
function showFrame(){
 const rgb=$('rgb'),target=c.id+'/'+frame,uri=media[c.rgb[frame]];
 rgb.alt=tr('第一视角 ','Camera view ')+c.expert+' #'+c.eid+' · F'+frame;
 if(rgb.dataset.frame===target&&rgb.complete&&rgb.naturalWidth)return;
 const token=++imageToken;
 rgb.style.visibility='hidden';rgb.dataset.frame='';
 $('loading').textContent=tr('读取画面…','Loading…');$('loading').hidden=false;
 rgb.onload=()=>{
  if(token!==imageToken)return;
  rgb.dataset.frame=target;rgb.style.visibility='visible';$('loading').hidden=true;
  if(timer&&frame+1<c.rgb.length){const preload=new Image();preload.src=media[c.rgb[frame+1]]}
 };
 rgb.onerror=()=>{
  if(token!==imageToken)return;
  stop();$('loading').textContent=tr('画面读取失败，点击重试','Image unavailable. Select to retry.');$('loading').onclick=showFrame;
 };
 rgb.src=uri;
}
function syncView(){
 const p=c.map.path[frame],last=c.rgb.length-1,w=c.checks[wi];
 $('seek').value=frame;$('eventSeek').value=wi;
 $('frameN').textContent=frame+' / '+last;$('eventN').textContent=(wi+1)+' / '+c.checks.length;
 $('frameInfo').textContent='F'+frame+' / '+last+'  ·  '+p[5].toFixed(2)+' m';
 $('action').textContent=actions[p[4]][lang];
 $('window').textContent=frame===c.first?tr('首次报警','First alarm'):frame>w.end?tr('任务结束','Finished'):(w.stop?tr('拟停复核','STOP review'):tr('监督','Check'))+' · '+range(w);
 $('back').disabled=!frame;$('forward').disabled=frame===last;
 for(const b of document.querySelectorAll('button[data-frame]'))b.classList.toggle('now',Number(b.dataset.frame)===frame);
 drawMap();showFrame()
}
function stop(){
 if(timer)clearInterval(timer);timer=null;buttonLabels();
}
function seek(f,check){
 frame=clamp(f,0,c.rgb.length-1);
 const i=c.events.findIndex(e=>e.at===frame);
 if(selected!==i){selected=i;renderEntry()}
 const j=check??(i>=0?c.events[i].check:c.checks.findIndex(w=>w.end>=frame));
 const next=j<0?c.checks.length-1:j;
 if(wi!==next){wi=next;renderWindow()}
 syncView()
}
function selectEvent(i){stop();manual=-1;seek(c.events[i].at,c.events[i].check)}
function showCheck(j){
 stop();manual=-1;
 j=clamp(j,0,c.checks.length-1);seek(c.checks[j].end,j)
}
function pick(q){
 stop();c=q;frame=c.first;wi=c.fi;expanded=false;
 selected=c.events.findIndex(e=>e.at===frame);
 initMap();renderCase();renderWindow();syncView();
 if(location.protocol!=='file:')history.replaceState(null,'','#'+two(c.n));
}
function cycle(delta){
 const rows=subset();pick(rows[(rows.indexOf(c)+delta+rows.length)%rows.length]);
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
$('expand').onclick=()=>{expanded=!expanded;fold()};
window.addEventListener('resize',fold);
$('filter').onchange=e=>{
 filter=Number(e.target.value);
 if(subset().includes(c))renderCase();else pick(subset()[0]);
};
$('cases').onchange=e=>pick(cases.find(q=>q.id===e.target.value));
$('prevCase').onclick=()=>cycle(-1);$('nextCase').onclick=()=>cycle(1);
$('lastCheck').onclick=()=>showCheck(wi-1);$('nextCheck').onclick=()=>showCheck(wi+1);
$('seek').oninput=e=>{stop();seek(Number(e.target.value))};
$('eventSeek').oninput=e=>showCheck(Number(e.target.value));
$('back').onclick=()=>{stop();seek(frame-1)};
$('forward').onclick=()=>{stop();seek(frame+1)};
$('first').onclick=$('alarmJump').onclick=()=>{showCheck(c.fi);$('reset').click()};
$('play').onclick=play;$('speed').onchange=()=>{if(timer){stop();play()}};
for(const id of ['entry','proof'])$(id).onclick=e=>{
 const b=e.target.closest('button[data-frame]');
 if(b){stop();seek(Number(b.dataset.frame),id==='proof'?c.fi:selected>=0?c.events[selected].check:0)}
};
document.addEventListener('keydown',e=>{
 if(e.altKey||e.metaKey||e.ctrlKey||e.target.matches('input,select,textarea'))return;
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();stop();seek(frame+(e.key==='ArrowLeft'?-1:1))}
 if(e.code==='Space'&&!e.target.matches('button,summary')){e.preventDefault();play()}
});
function openCase(){
 filter=0;$('filter').value=0;
 pick(cases.find(q=>q.n===Number(location.hash.slice(1)))||cases[0])
}
window.addEventListener('hashchange',openCase);
localize();openCase();
