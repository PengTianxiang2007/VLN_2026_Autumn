'use strict';
const $=id=>document.getElementById(id);
const arms=['deepseek','xhigh','low'];
const names={original:'StreamVLN',deepseek:'DeepSeek Flash max',xhigh:'Astra xhigh',low:'Astra low'};
const colors={original:'#375e85',deepseek:'#096b70',xhigh:'#844192',low:'#bd6419',reference:'#77856b',nodes:'#54664a',deviation:'#bd3546',rollback:'#6e58b1'};
const actionText={handoff:['接管','Handoff'],start:['起点','Start'],stop:['停止','STOP'],observe:['观察','Observe'],forward:['前进','Forward'],turn_left:['左转','Turn left'],turn_right:['右转','Turn right'],finish_return:['声明到达并停止','Declare arrival and STOP']};
const keys={reference:['参考路线','Reference route'],original:['原版轨迹','Original trajectory'],deviation:['报警节点至下一有效节点','Alarm node to next retained node'],nodes:['有效节点','Retained nodes'],rollback:['物理回退跳转（0）','Physical rollback jumps (0)'],deepseek:[names.deepseek,names.deepseek],xhigh:[names.xhigh,names.xhigh],low:[names.low,names.low]};
let lang=0,item=null,step=0,manual={},timer=null,requested=null,views={};
const casesCache=new Map(),images=new Map();
const tr=(zh,en)=>lang?en:zh;
const text=(id,value)=>$(id).textContent=value;
const score=v=>(v?tr('成功','Success'):tr('失败','Failure'));
const short=v=>v? '✓':'×';
function imageFor(src,callback){
 let im=images.get(src);
 if(!im){im=new Image();im.src=src;images.set(src,im);if(images.size>48)images.delete(images.keys().next().value)}
 if(im.complete&&im.naturalWidth)callback(im);else{
  im.addEventListener('load',()=>callback(im),{once:true});
  im.addEventListener('error',()=>{text('err',tr('素材加载失败：','Could not load asset: ')+src)},{once:true});
 }
}
function drawFrame(canvas,track,index){
 const src=track.sheets[Math.floor(index/12)],key=src+'#'+index;
 if(canvas.dataset.request===key)return;
 canvas.dataset.request=key;const ctx=canvas.getContext('2d');ctx.clearRect(0,0,320,240);
 imageFor(src,im=>{if(canvas.dataset.request!==key)return;const cell=index%12;ctx.drawImage(im,(cell%4)*320,Math.floor(cell/4)*240,320,240,0,0,320,240);canvas.dataset.drawn=key});
}
function stop(){if(timer!==null){clearInterval(timer);timer=null}text('play',tr('播放','Play'))}
function setStep(n){if(!item)return;step=Math.max(0,Math.min(Number($('master').max),n));manual={};$('master').value=step;render()}
function optionLabel(c){return c.case+' · '+tr('原版','Original')+short(c.original.success)+'  /  DeepSeek'+short(c.scores.deepseek.success)+'  /  xhigh'+short(c.scores.xhigh.success)+'  /  low'+short(c.scores.low.success)}
function populate(){
 $('cases').replaceChildren(...window.sampleCases.map(c=>new Option(optionLabel(c),c.case)));
 if(requested)$('cases').value=requested;
 const table=document.createElement('table');table.className='stats';
 const header=table.insertRow();for(const h of [tr('版本','Version'),'SR',tr('平均 SPL','Mean SPL')]){const th=document.createElement('th');th.textContent=h;header.append(th)}
 for(const a of ['original',...arms]){
  const scores=window.sampleCases.map(c=>a==='original'?c.original:c.scores[a]);
  const n=scores.length,w=scores.reduce((s,r)=>s+r.success,0),spl=scores.reduce((s,r)=>s+r.spl,0)/n;
  const row=table.insertRow();for(const v of [names[a],w+'/'+n+' ('+(w/n*100).toFixed(2)+'%)',spl.toFixed(4)])row.insertCell().textContent=v;
 }
 $('sampleStats').replaceChildren(table);
}
function localize(){
 document.documentElement.lang=lang?'en':'zh-CN';document.title=tr('RxR · 三版恢复回放','RxR · Recovery replay comparison');
 for(const e of document.querySelectorAll('[data-zh]'))e.textContent=lang?e.dataset.en:e.dataset.zh;
 text('language',tr('English','中文'));text('play',timer?tr('暂停','Pause'):tr('播放','Play'));
 populate();
 for(const [k,labels] of Object.entries(keys))text('label-'+k,labels[lang]);
 for(const a of arms)text('finalLabel-'+a,tr('模型最终报告','Final model report'));
 if(item)render();
}
function createCards(){
 for(const a of arms){
  const card=document.createElement('article');card.className='card';card.style.setProperty('--arm',colors[a]);
  card.innerHTML='<div class="cardhead"><h3></h3><span class="score"></span></div><canvas class="rgb" width="320" height="240"></canvas><div class="imageinfo"></div><input type="range" min="0"><div class="muted"></div><details><summary></summary><p></p></details>';
  card.querySelector('h3').textContent=names[a];
  const [scoreBox,canvas,info,range,meta,summary,detail]=['.score','canvas','.imageinfo','input','.muted','summary','p'].map(x=>card.querySelector(x));
  canvas.id='rgb-'+a;range.id='range-'+a;summary.id='finalLabel-'+a;detail.id='final-'+a;range.setAttribute('aria-label',names[a]+' 工具回执 / Tool receipt');
  range.oninput=()=>{stop();manual[a]=Number(range.value);render()};
  views[a]={scoreBox,canvas,info,range,meta,detail};$('cards').append(card);
 }
 for(const k of Object.keys(keys)){
  const label=document.createElement('label'),box=document.createElement('input'),swatch=document.createElement('i'),name=document.createElement('span');
  box.type='checkbox';box.checked=k!=='rollback';box.id='show-'+k;box.onchange=drawMap;swatch.style.borderColor=colors[k];name.id='label-'+k;label.append(box,swatch,name);$('layers').append(label)
 }
}
function loadCase(key){
 requested=key;stop();text('err','');item=null;
 if(casesCache.has(key)){activate(casesCache.get(key));return}
 const script=document.createElement('script');script.src='assets/'+key+'/case.js';script.onerror=()=>text('err',tr('无法载入案例 ','Could not load case ')+key);document.head.append(script);
}
window.receiveReplay=data=>{casesCache.set(data.case,data);if(requested===data.case)activate(data)};
function activate(data){
 item=data;manual={};const h=item.alarm.available_at;
 $('master').max=Math.max(item.terminal,...arms.map(a=>h+item.scores[a].moves));$('originalRange').max=item.terminal;
 for(const a of arms){views[a].range.max=item.tracks[a].actions.length-1;views[a].detail.parentElement.open=false}
 setStep(h);
}
function receiptAt(track,movement){
 let lo=0,hi=track.moves.length-1;
 if(movement<=0)return 0;
 if(movement>=track.moves[hi])return hi;
 while(lo<hi){const mid=(lo+hi)>>1;if(track.moves[mid]<movement)lo=mid+1;else hi=mid}return lo;
}
function viewOf(a){
 const base=item.tracks.original,h=item.alarm.available_at,t=item.tracks[a];
 if(manual[a]!==undefined)return {track:t,i:manual[a],prefix:false};
 if(step<h)return {track:base,i:step,prefix:true};
 return {track:t,i:receiptAt(t,step-h),prefix:false};
}
function render(){
 if(!item)return;
 const h=item.alarm.available_at,base=item.tracks.original,baseIndex=manual.original??Math.min(item.terminal,step);
 text('position',step<h?tr('原版历史 F','Original prefix F')+step:tr('接管后第 ','After handoff: ')+(step-h)+tr(' 步',' moves'));
 text('metadata','Episode '+item.eid+' · '+tr('场景 ','Scene ')+item.scene+' · '+tr('接管 F','Handoff F')+h);
 text('instruction',item.texts.instruction[lang]);
 text('originalScore',score(item.original.success)+' · SPL '+item.original.spl.toFixed(3));
 drawFrame($('originalImage'),base,baseIndex);$('originalRange').value=baseIndex;
 text('originalInfo','F'+baseIndex+' / '+item.terminal+' · '+actionText[base.actions[baseIndex]][lang]);
 text('nodeInfo',tr('报警区间 ','Alarm interval ')+'F'+item.alarm.A+' → F'+item.alarm.B+tr('；结果返回 F',' · Received F')+h+tr('；下一有效节点 ',' · Next retained node ')+(item.nextNode===null?tr('无','None'):'F'+item.nextNode));
 for(const a of arms){
  const ui=views[a],s=item.scores[a],v=viewOf(a);drawFrame(ui.canvas,v.track,v.i);
  ui.range.value=v.prefix?0:v.i;ui.scoreBox.textContent=score(s.success)+' · SPL '+s.spl.toFixed(3);
  const action=actionText[v.track.actions[v.i]][lang];
  ui.info.textContent=v.prefix?tr('共同历史 F','Shared prefix F')+v.i+' · '+action:tr('第 ','Move ')+v.track.moves[v.i]+' / '+s.moves+tr(' 步 · ',' · ')+action+tr(' · 回执 ',' · Receipt ')+v.i;
  const reason=({finish_return:[ '主动停止','Declared STOP'],budget:['动作预算耗尽','Movement budget exhausted'],model_ended:['模型结束','Model ended']})[s.stop_reason];
  ui.meta.textContent=tr('最终距目标 ','Final goal distance ')+s.distance.toFixed(2)+' m · '+(reason?reason[lang]:s.stop_reason);
  ui.detail.textContent=item.texts[a][lang]||tr('该次无最终文字报告。','No final text was recorded.');
 }
 text('mapfloor',tr('接管楼层高度 ','Floor slice at handoff ')+item.floor.floor.toFixed(1)+' m');
 text('mapnote',tr('圆点为有效节点，菱形为报警返回位姿，星号为目标。彩色箭头随画面移动。三版均以实际动作纠正，物理回退跳转为 0。','Dots mark retained nodes, the diamond marks the handoff pose, and the star marks the goal. Colored arrows follow each view. All corrections used physical actions; recorded teleport jumps: 0.'));
 drawMap();
}
let generation=0;
function drawMap(){
 if(!item)return;
 const seq=++generation,data=item;
 imageFor(data.map,im=>{
  if(seq!==generation||data!==item)return;
  const cv=$('map'),w=cv.width,h=cv.height,ctx=cv.getContext('2d'),geo=item.floor;
  ctx.clearRect(0,0,w,h);const scale=Math.min((w-22)/geo.width,(h-22)/geo.height);
  const left=(w-geo.width*scale)/2,top=(h-geo.height*scale)/2;
  ctx.drawImage(im,left,top,geo.width*scale,geo.height*scale);
  const pt=p=>[left+(p[0]-geo.x)*scale,top+(p[2]-geo.z)*scale];
  const checked=k=>$('show-'+k).checked;
  function line(arr,color,width,dash=[]){if(arr.length<2)return;ctx.beginPath();ctx.setLineDash(dash);ctx.lineWidth=width;ctx.lineJoin='round';ctx.lineCap='round';ctx.strokeStyle=color;arr.forEach((p,i)=>{const [x,y]=pt(p);if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y)});ctx.stroke();ctx.setLineDash([])}
  function dot(p,c,r){const [x,y]=pt(p);ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=c;ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=1;ctx.stroke()}
  function marker(p,shape,color){const [x,y]=pt(p);ctx.save();ctx.translate(x,y);ctx.fillStyle=color;ctx.strokeStyle='white';ctx.lineWidth=1.6;ctx.beginPath();if(shape==='diamond'){ctx.moveTo(0,-7);ctx.lineTo(7,0);ctx.lineTo(0,7);ctx.lineTo(-7,0)}else{for(let i=0;i<10;i++){const t=-Math.PI/2+i*Math.PI/5,r=i%2?4:9;const x=r*Math.cos(t),y=r*Math.sin(t);if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y)}}ctx.closePath();ctx.fill();ctx.stroke();ctx.restore()}
  function arrow(p,c){const [x,y]=pt(p);ctx.save();ctx.translate(x,y);ctx.rotate(-p[3]*Math.PI/180);ctx.beginPath();ctx.moveTo(0,-10);ctx.lineTo(6,6);ctx.lineTo(0,3);ctx.lineTo(-6,6);ctx.closePath();ctx.fillStyle=c;ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=1.5;ctx.stroke();ctx.restore()}
  const original=item.tracks.original.poses;
  if(checked('reference'))line(item.reference,colors.reference,2,[6,4]);
  if(checked('original'))line(original,colors.original,2.3);
  if(checked('deviation')&&item.nextNode!==null)line(original.slice(item.alarm.B,item.nextNode+1),colors.deviation,4,[6,3]);
  for(const [i,a] of arms.entries())if(checked(a))line(item.tracks[a].poses,colors[a],2.4,[[8,3],[],[3,3]][i]);
  if(checked('nodes'))for(const n of item.nodes)dot(original[n],colors.nodes,3.6);
  marker(original[item.alarm.available_at],'diamond','#823e27');marker(item.goal,'star','#242b2b');
  if(checked('original'))arrow(original[manual.original??Math.min(step,item.terminal)],colors.original);
  for(const a of arms)if(checked(a)){const v=viewOf(a);arrow(v.track.poses[v.i],colors[a])}
  ctx.strokeStyle='#273833';ctx.fillStyle='#273833';ctx.lineWidth=2;const bar=Math.min(2,Math.max(.5,Math.floor(geo.width/5)));ctx.beginPath();ctx.moveTo(14,h-15);ctx.lineTo(14+scale*bar,h-15);ctx.stroke();ctx.font='13px sans-serif';ctx.fillText(bar+' m',14,h-20);
 });
}
createCards();localize();$('cases').onchange=e=>loadCase(e.target.value);
$('language').onclick=()=>{lang=1-lang;localize()};
$('master').oninput=e=>{stop();setStep(Number(e.target.value))};
$('prev').onclick=()=>{stop();setStep(step-1)};$('next').onclick=()=>{stop();setStep(step+1)};
$('jump').onclick=()=>{if(item){stop();setStep(item.alarm.available_at)}};
$('end').onclick=()=>{stop();setStep(Number($('master').max));if(item){for(const a of arms)manual[a]=item.tracks[a].moves.length-1;render()}};
$('play').onclick=()=>{if(!item)return;if(timer!==null){stop();return}if(step>=Number($('master').max))setStep(item.alarm.available_at);timer=setInterval(()=>{if(step>=Number($('master').max))stop();else setStep(step+1)},260);text('play',tr('暂停','Pause'))};
$('originalRange').oninput=e=>{stop();manual.original=Number(e.target.value);render()};
document.addEventListener('keydown',e=>{if(['SELECT','INPUT','BUTTON','SUMMARY'].includes(document.activeElement.tagName))return;if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();stop();setStep(step+(e.key==='ArrowRight'?1:-1))}});
loadCase(window.sampleCases[0].case);

