'use strict';
const $=id=>document.getElementById(id), limit=(v,a,b)=>Math.max(a,Math.min(b,v));
const colors=['#008579','#8056c0','#e67822','#1677a5','#c93450','#445d6b'];
const layers=[
 ['V3-B 轨迹','V3-B path'],['原版轨迹','Baseline path'],['接管位移','Intervention path'],['接管与交还位置','Control changes'],
 ['报警区间','Alarm windows'],['参考路线','Reference'],['有效评审节点','Review nodes'],['记忆分叉点','Recorded forks'],
 ['报警至同段下次评审','Alarm to next review in segment'],['历史分叉锚点','Selected fork anchors'],['显示后续轨迹','Show future path']
];
const visible=[true,true,true,true,false,true,false,false,false,false,true];
let zoom=1,tx=0,ty=0,manual=-1,rasters=[],targets=[];
const canvas=$('map'),ctx=canvas.getContext('2d'),pointers=new Map();
function initMap(){
 zoom=1;tx=ty=0;manual=-1;
 const m=c.map;
 rasters=m.grid.map(s=>{
  const ar=new Uint16Array(Uint8Array.from(atob(s),v=>v.charCodeAt(0)).buffer);
  const base=document.createElement('canvas');base.width=m.w;base.height=m.h;
  const b=base.getContext('2d');b.fillStyle='#fdfefd';
  for(let j=0;j<ar.length;j+=3)b.fillRect(ar[j+1],ar[j],ar[j+2]-ar[j+1],1);
  const paper=document.createElement('canvas');paper.width=m.w;paper.height=m.h;
  const g=paper.getContext('2d');
  g.shadowColor='#607b8790';g.shadowBlur=4;g.shadowOffsetY=2;g.drawImage(base,0,0);
  g.shadowBlur=0;g.shadowColor='transparent';g.drawImage(base,0,0);return paper
 });
 $('level').hidden=rasters.length===1;
}
function mapLabels(){
 const toggle=i=>'<input type="checkbox" data-l="'+i+'" '+(visible[i]?'checked':'')+'>';
 $('options').innerHTML=layers.map((l,i)=>'<label>'+toggle(i)+l[lang]+'</label>').join('');
 $('legend').innerHTML=[0,1,2,5].map(i=>'<label class="legend">'+toggle(i)+'<i class="key '+([1,5].includes(i)?'dash':'')+'" style="--color:'+colors[i]+'"></i>'+layers[i][lang]+'</label>').join('')+
 '<span class="legend"><i class="start"></i>'+tr('起点','Start')+'</span><span class="legend"><i class="goal"></i>'+tr('目标','Goal')+'</span>';
}
function draw(){
 if(!c||!rasters.length)return;
 const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(devicePixelRatio||1,2.5);
 if(!w||!h)return;
 if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
  canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr)
 }
 const g=ctx,m=c.map,paths=m.tracks,pt=paths[mode][f],level=manual<0?pt[2]:manual;
 $('level').textContent=(manual<0?tr('跟随','Auto'):tr('固定','Lock'))+' · '+[tr('下层','Lower'),tr('上层','Upper')][level]+' ↕';
 const [x0,y0,x1,y1]=m.bounds,k=Math.min((w-Math.min(w*.24,175))/Math.max(x1-x0,80),(h-Math.min(h*.24,114))/Math.max(y1-y0,80))*zoom;
 const dx=w/2+tx-(x0+x1)*k/2,dy=h/2+ty-(y0+y1)*k/2;
 const X=p=>p[0]*k+dx,Y=p=>p[1]*k+dy;
 g.setTransform(dpr,0,0,dpr,0,0);g.fillStyle='#dfe7ea';g.fillRect(0,0,w,h);
 g.drawImage(rasters[level],dx,dy,m.w*k,m.h*k);
 let spacing=k/m.scale;
 while(spacing<18)spacing*=2;while(spacing>68)spacing/=2;
 g.fillStyle='#36586b29';
 for(let x=dx%spacing;x<w;x+=spacing)for(let y=dy%spacing;y<h;y+=spacing)g.fillRect(x,y,1.25,1.25);
 g.lineJoin='round';g.lineCap='round';
 function line(path,a,b,color,width,dash=[],opacity=1){
  g.strokeStyle=color;g.lineWidth=width;g.setLineDash(dash);
  for(let back=0;back<rasters.length;back++){
   g.beginPath();let down=false;
   for(let i=a+1;i<=b;i++){
    const p=path[i-1],q=path[i];
    if((q[2]===level?0:1)!==back){down=false;continue}
    if(!down)g.moveTo(X(p),Y(p));g.lineTo(X(q),Y(q));down=true
   }
   g.globalAlpha=opacity*(back?.22:1);g.stroke()
  }
  g.globalAlpha=1;g.setLineDash([]);
 }
 function dot(p,r,fill,stroke='#fff',width=1.7){
  g.globalAlpha=p[2]===level?1:.34;g.beginPath();g.arc(X(p),Y(p),r,0,Math.PI*2);g.fillStyle=fill;g.fill();g.lineWidth=width;g.strokeStyle=stroke;g.stroke();g.globalAlpha=1;
 }
 const p=paths[0],max=mode||visible[10]?p.length-1:f;
 targets=[];
 if(visible[5])line(m.reference,0,m.reference.length-1,colors[5],2.5,[2,5],.87);
 for(const i of [1-mode,mode]){
  if(!visible[i])continue;
  const path=paths[i],end=path.length-1,b=i===mode?f:end;
  if(b<end&&visible[10])line(path,b,end,colors[i],3.6,i?[7,6]:[],.52);
  line(path,0,b,colors[i],i===mode?4:3.6,i?[7,6]:[],i===mode?1:.87);
  if(i!==mode||visible[10])dot(path[end],4.5,colors[i])
 }
 // Bring the dashed baseline into view even when both routes overlap exactly.
 if(visible[0]&&visible[1]&&mode===0)line(paths[1],0,paths[1].length-1,colors[1],2,[5,6],.88);
 c.checks.forEach(([a,b,alarm],j)=>{
  if(alarm&&visible[4]&&a<=max)line(p,a,Math.min(b,max),colors[4],5,[6,4],.9);
  const n=c.checks[j+1];
  if(visible[8]&&alarm&&n&&n[0]===b&&b<=max&&!c.events.some(e=>e.a>=b&&e.a<n[1]))line(p,b,Math.min(n[1],max),'#ce4378',5,[4,5]);
  if(visible[6]&&b<=max){dot(p[b],4,alarm?colors[4]:'#516976');targets.push([X(p[b]),Y(p[b]),b])}
 });
 if(visible[7])for(const j of c.forks)if(j<=max){dot(p[j],5,'#d9a020');targets.push([X(p[j]),Y(p[j]),j])}
 if(visible[2])for(const e of c.events)if(e.a<max)line(p,e.a,Math.min(e.b,max),colors[2],5.7,[],.95);
 dot(p[0],6,'white','#293c48',2.5);dot(m.goal,8,'#fff','#c63e52',2.5);dot(m.goal,3,'#c63e52','#c63e52',1);
 const pins=[];
 c.events.forEach((e,j)=>{
  if(e.a>max)return;
  if(visible[9]&&e.fork>=0){
   const a=p[e.fork];dot(a,7,'#fff','#994195',2.3);dot(a,2.5,'#994195');
   targets.push([X(a),Y(a),e.fork])
  }
  if(!visible[3])return;
  const q=p[e.a],color='#cf641b';
  if(e.b<=max){dot(p[e.b],5,'white',color,2.5);targets.push([X(p[e.b]),Y(p[e.b]),e.b])}
  const x=X(q),y=Y(q);let sx,sy;
  for(let i=0;i<16;i++){
   const a=Math.PI*(i/4+.25),r=i<8?29:53;
   sx=x+Math.cos(a)*r;sy=y+Math.sin(a)*r;
   if(!pins.some(t=>Math.hypot(sx-t[0],sy-t[1])<24)&&sx>13&&sx<w-13&&sy>13&&sy<h-13)break
  }
  pins.push([sx,sy]);g.globalAlpha=q[2]===level?1:.43;
  g.beginPath();g.moveTo(x,y);g.lineTo(sx,sy);g.strokeStyle=color;g.lineWidth=1.5;g.stroke();
  g.fillStyle=color;g.beginPath();g.arc(sx,sy,11,0,2*Math.PI);g.fill();g.lineWidth=1.8;g.strokeStyle='white';g.stroke();
  g.textAlign='center';g.fillStyle='#fff';g.font='bold 12px Arial';g.fillText(j+1,sx,sy+4);
  g.globalAlpha=1;targets.push([sx,sy,e.a]);dot(q,4,color)
 });
 g.save();g.translate(X(pt),Y(pt));g.rotate(pt[3]);g.globalAlpha=pt[2]===level?1:.5;
 const accent=mode?colors[1]:c.events.some(e=>e.a<=f&&f<e.b)?colors[2]:colors[0];
 const sector=g.createRadialGradient(0,0,0,0,0,56);sector.addColorStop(0,accent+'88');sector.addColorStop(1,accent+'00');
 g.fillStyle=sector;g.beginPath();g.moveTo(0,0);g.arc(0,0,56,-.67,.67);g.fill();
 g.beginPath();g.moveTo(15,0);g.lineTo(-9,9);g.lineTo(-5,0);g.lineTo(-9,-9);g.closePath();
 g.fillStyle=accent;g.shadowColor='#233c44aa';g.shadowBlur=4;g.lineWidth=3;g.strokeStyle='white';g.stroke();g.fill();g.restore();
 const meters=[.01,.025,.05,.1,.25,.5,1,2,5,10,20].filter(s=>s*k/m.scale<=78).pop()||.01,len=meters*k/m.scale;
 g.fillStyle='#ffffffde';g.fillRect(12,h-40,Math.max(len+18,55),29);g.fillStyle='#344a4b';g.textAlign='left';g.font='bold 11px Arial';g.fillText(meters+' m',21,h-25);
 g.fillRect(21,h-20,len,2);g.fillRect(21,h-23,1.5,4);g.fillRect(21+len-1.5,h-23,1.5,4)
}
function magnify(factor,x=0,y=0){
 const old=zoom;zoom=limit(old*factor,.55,10);tx=x+(tx-x)*zoom/old;ty=y+(ty-y)*zoom/old;draw()
}
$('plus').onclick=()=>magnify(1.3);$('minus').onclick=()=>magnify(1/1.3);
$('reset').onclick=()=>{zoom=1;tx=ty=0;manual=-1;draw()};
$('level').onclick=()=>{manual=manual===1?-1:manual+1;draw()};
canvas.onwheel=e=>{e.preventDefault();magnify(e.deltaY<0?1.14:1/1.14,e.offsetX-canvas.clientWidth/2,e.offsetY-canvas.clientHeight/2)};
let tap=null;
canvas.onpointerdown=e=>{
 canvas.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.offsetX,e.offsetY]);
 tap=pointers.size===1?[e.offsetX,e.offsetY]:null
};
canvas.onpointermove=e=>{
 const prev=pointers.get(e.pointerId);if(!prev)return;
 const x=e.offsetX,y=e.offsetY;
 if(pointers.size===1){tx+=x-prev[0];ty+=y-prev[1];draw()}
 if(pointers.size===2){
  const [a,b]=Array.from(pointers.values()).find(p=>p!==prev);
  magnify(Math.hypot(a-x,b-y)/Math.max(1,Math.hypot(a-prev[0],b-prev[1])),a-canvas.clientWidth/2,b-canvas.clientHeight/2)
 }
 pointers.set(e.pointerId,[x,y])
};
canvas.onpointerup=e=>{
 if(tap&&Math.hypot(e.offsetX-tap[0],e.offsetY-tap[1])<5){
  const hit=targets.slice().reverse().find(([x,y])=>Math.hypot(x-e.offsetX,y-e.offsetY)<12);if(hit)jump(hit[2],0)
 }
 pointers.delete(e.pointerId);tap=null
};
canvas.onpointercancel=e=>{pointers.delete(e.pointerId);tap=null};
$('layers').onclick=()=>$('options').hidden=!$('options').hidden;
$('options').onchange=$('legend').onchange=e=>{visible[+e.target.dataset.l]=e.target.checked;mapLabels();draw()};
document.addEventListener('click',e=>{if(!e.target.closest('#options,#layers'))$('options').hidden=true});
new ResizeObserver(draw).observe(canvas);
