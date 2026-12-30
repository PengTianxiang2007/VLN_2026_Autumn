'use strict';
const $=id=>document.getElementById(id),limit=(v,a,b)=>Math.max(a,Math.min(b,v));
const colors=['#008375','#8356bd','#e46713','#2374c4','#bf3b50','#364c58'];
const layers=[
 ['V3-B 轨迹','V3-B path'],['原版轨迹','Baseline path'],['接管动作','Recovery actions'],['接管与交还','Takeovers and handbacks'],
 ['报警窗口','Alarm windows'],['参考路径','Reference route'],['实际评审节点','Review frames'],['记忆分叉点','Recorded forks'],['报警至下次同段评审','Alarm to next review in segment'],['选定的回退分叉点','Selected fork anchors']
];
const visible=[true,true,true,true,false,false,false,false,false,false];
let zoom=1,tx=0,ty=0,manual=-1,rasters=[],drag=null,targets=[];
const canvas=$('map'),ctx=canvas.getContext('2d');
function initMap(){
 zoom=1;tx=ty=0;manual=-1;
 const m=c.map;
 rasters=m.grid.map(s=>{
  const ar=new Uint16Array(Uint8Array.from(atob(s),v=>v.charCodeAt(0)).buffer);
  const paper=document.createElement('canvas');paper.width=m.w;paper.height=m.h;
  const g=paper.getContext('2d');g.fillStyle='#fdfdf9';
  for(let j=0;j<ar.length;j+=3)g.fillRect(ar[j+1],ar[j],ar[j+2]-ar[j+1],1);
  return paper
 });
 $('level').hidden=rasters.length===1;
}
function mapLabels(){
 $('options').innerHTML=layers.map((l,i)=>'<label><input type="checkbox" data-l="'+i+'" '+(visible[i]?'checked':'')+'> '+l[lang]+'</label>').join('');
 $('legend').innerHTML=layers.map((l,i)=>!visible[i]||i===3||i>5||i===2&&!c.motion?'':'<span><i class="key" style="--color:'+colors[i]+';border-top-style:'+(i===1||i===5?'dashed':'solid')+'"></i>'+l[lang]+'</span>').join('')+'<span>○ '+tr('起点','Start')+'</span><span><b style="color:#b9364b">◎</b> '+tr('目标','Goal')+'</span>';
 $('reset').title=tr('重置视图','Reset map');$('plus').title=tr('放大','Zoom in');$('minus').title=tr('缩小','Zoom out')
}
function draw(){
 if(!c||!rasters.length)return;
 const w=canvas.clientWidth,h=canvas.clientHeight-$('legend').offsetHeight,dpr=Math.min(devicePixelRatio||1,3);
 if(!w||h<=0)return;
 if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(canvas.clientHeight*dpr)){
  canvas.width=Math.round(w*dpr);canvas.height=Math.round(canvas.clientHeight*dpr)
 }
 const g=ctx,m=c.map,paths=m.tracks,t=paths[mode],pt=t[f],level=manual<0?pt[2]:manual;
 $('level').textContent=(manual<0?tr('跟随','Auto'):tr('固定','Lock'))+' · '+[tr('下层','Lower'),tr('上层','Upper')][level]+' ▾';
 const [x0,y0,x1,y1]=m.bounds,k=Math.min((w-90)/(x1-x0),(h-60)/(y1-y0))*zoom,dx=w/2+tx-(x0+x1)*k/2,dy=h/2+ty-(y0+y1)*k/2;
 const X=p=>p[0]*k+dx,Y=p=>p[1]*k+dy;
 g.setTransform(dpr,0,0,dpr,0,0);g.fillStyle='#d9e2df';g.fillRect(0,0,w,h);
 g.save();g.translate(dx,dy);g.scale(k,k);g.shadowColor='#66847e85';g.shadowBlur=3*dpr;g.shadowOffsetY=1.3*dpr;
 g.drawImage(rasters[level],0,0);g.restore();
 const spacing=(k/m.scale)*(k/m.scale<22?2:1);
 g.fillStyle='#30484522';
 for(let x=dx%spacing;x<w;x+=spacing)for(let y=dy%spacing;y<h;y+=spacing)g.fillRect(x,y,1.3,1.3);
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
 if(visible[5])line(m.reference,0,m.reference.length-1,colors[5],2,[2,5]);
 for(const i of [1-mode,mode])if(visible[i]){
  const p=paths[i],end=p.length-1,b=i===mode?f:end;
  if(b<end)line(p,b,end,colors[i],3,[3,5],.48);
  line(p,0,b,colors[i],i===mode?3.8:3,i?[6,5]:[],i===mode?1:.68);
  if(i!==mode)dot(p[end],4,colors[i])
 }
 if(visible[0]&&visible[1]&&mode===0)line(paths[1],0,Math.min(c.events[0].a,mode?f:paths[1].length-1),colors[1],1.6,[3,6],.82);
 const p=paths[0];targets=[];
 c.checks.forEach(([a,b,alarm],j)=>{
  if(alarm&&visible[4])line(p,a,b,colors[4],4,[5,4],.85);
  const n=c.checks[j+1];
  if(alarm&&visible[8]&&n&&n[0]===b&&!c.events.some(e=>e.a>=b&&e.a<n[1]))line(p,b,n[1],'#ce4378',4,[4,5]);
  if(visible[6]){dot(p[b],3.8,alarm?colors[4]:'#596a77');targets.push([X(p[b]),Y(p[b]),b])}
 });
 if(visible[7])for(const j of c.forks){dot(p[j],5,'#dfae00');targets.push([X(p[j]),Y(p[j]),j])}
 dot(p[0],5.5,'white','#293c48',2.6);dot(m.goal,7.3,'#fff','#bc354a',2.6);dot(m.goal,2.5,'#bc354a','#bc354a',1);
 c.events.forEach((e,j)=>{
  if(visible[2]&&e.a!==e.b)line(p,e.a,e.b,colors[2],5.5,[],.96);
  if(visible[9]&&e.fork>=0){
   const a=p[e.fork];dot(a,7,'#fff','#994195',2.3);dot(a,2.5,'#994195');
   targets.push([X(a),Y(a),e.fork])
  }
  if(!visible[3])return;
  const q=p[e.a],color=colors[e.kind==='EC'?2:3];
  if(e.moves){dot(p[e.b],5,'white',color,2.7);targets.push([X(p[e.b]),Y(p[e.b]),e.b])}
  const x=X(q),y=Y(q),sx=x+(x<w/2?-18:18),sy=y+(y<h/2?-18:18);
  g.beginPath();g.moveTo(x,y);g.lineTo(sx,sy);g.strokeStyle=color;g.lineWidth=1.5;g.stroke();dot(q,4,color);
  g.fillStyle=color;g.beginPath();g.arc(sx,sy,10,0,2*Math.PI);g.fill();g.strokeStyle='white';g.stroke();
  g.textAlign='center';g.fillStyle='#fff';g.font='bold 12px Arial';g.fillText(j+1,sx,sy+4);targets.push([sx,sy,e.a]);
 });
 g.save();g.translate(X(pt),Y(pt));g.rotate(pt[3]);g.globalAlpha=pt[2]===level?1:.5;
 const accent=mode?colors[1]:c.events.some(e=>e.a<=f&&f<e.b)?colors[2]:colors[0];
 let sector=g.createRadialGradient(0,0,0,0,0,63);sector.addColorStop(0,accent+'aa');sector.addColorStop(1,accent+'00');g.fillStyle=sector;g.beginPath();g.moveTo(0,0);g.arc(0,0,63,-.69,.69);g.fill();
 g.beginPath();g.moveTo(15,0);g.lineTo(-9,9);g.lineTo(-5,0);g.lineTo(-9,-9);g.closePath();g.fillStyle=accent;g.shadowColor='#233c44aa';g.shadowBlur=4;g.lineWidth=2.6;g.strokeStyle='white';g.stroke();g.fill();g.restore();
 const meters=[.05,.1,.25,.5,1,2,5,10].filter(s=>s*k/m.scale<=76).pop()||.05,len=meters*k/m.scale;
 g.fillStyle='#ffffffcc';g.fillRect(8,h-34,Math.max(len+14,49),28);g.fillStyle='#344a4b';g.textAlign='left';g.font='bold 11px Arial';g.fillText(meters+' m',14,h-19);g.fillRect(14,h-14,len,2);
}
function magnify(factor,x=0,y=0){
 const old=zoom;zoom=limit(old*factor,.6,8);tx=x+(tx-x)*zoom/old;ty=y+(ty-y)*zoom/old;draw()
}
$('plus').onclick=()=>magnify(1.3);$('minus').onclick=()=>magnify(1/1.3);
$('reset').onclick=()=>{zoom=1;tx=ty=0;manual=-1;draw()};
$('level').onclick=()=>{manual=manual===1?-1:manual+1;draw()};
canvas.onwheel=e=>{e.preventDefault();magnify(e.deltaY<0?1.15:1/1.15,e.offsetX-canvas.clientWidth/2,e.offsetY-(canvas.clientHeight-$('legend').offsetHeight)/2)};
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,tx,ty]};canvas.onpointermove=e=>{
 if(!drag)return;tx=drag[2]+e.clientX-drag[0];ty=drag[3]+e.clientY-drag[1];draw()
};
canvas.onpointerup=e=>{
 if(drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<4){
  const hit=targets.slice().reverse().find(([x,y])=>Math.hypot(x-e.offsetX,y-e.offsetY)<11);if(hit)jump(hit[2],0)
 }drag=null
};canvas.onpointercancel=()=>drag=null;
$('layers').onclick=()=>$('options').hidden=!$('options').hidden;
$('options').onchange=e=>{visible[+e.target.dataset.l]=e.target.checked;mapLabels();draw()};
document.addEventListener('click',e=>{if(!e.target.closest('#options,#layers'))$('options').hidden=true});
