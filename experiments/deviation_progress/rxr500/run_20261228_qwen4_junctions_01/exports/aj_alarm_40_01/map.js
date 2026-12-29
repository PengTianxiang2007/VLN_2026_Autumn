'use strict';
const $=id=>document.getElementById(id), clamp=(x,a,b)=>Math.max(a,Math.min(x,b));
const canvas=$('map'), ctx=canvas.getContext('2d');
let paper=[],zoom=1,panX=0,panY=0,manual=-1,drag=null,anchors=[];
function initMap(){
 const m=c.map;
 paper=m.grid.map(s=>{
   const a=new Uint16Array(Uint8Array.from(atob(s),ch=>ch.charCodeAt(0)).buffer);
   const el=document.createElement('canvas');el.width=m.w;el.height=m.h;
   const g=el.getContext('2d');g.fillStyle='#fffef9';
   for(let j=0;j<a.length;j+=3)g.fillRect(a[j+1],a[j],a[j+2]-a[j+1],1);
   return el;
 });
 $('level').hidden=paper.length===1;
 $('markers').replaceChildren(...c.events.map((e,i)=>{
  const b=document.createElement('button');
  b.textContent=i+1;b.onclick=()=>selectEvent(i);return b
 }));
 zoom=1;panX=panY=0;manual=-1;
}
function drawMap(){
 if(!paper.length)return;
 const w=canvas.clientWidth,h=canvas.clientHeight,d=Math.min(3,window.devicePixelRatio||1);
 if(w<125||h<120)return;
 if(canvas.width!==Math.round(w*d)||canvas.height!==Math.round(h*d)){
  canvas.width=Math.round(w*d);canvas.height=Math.round(h*d);
 }
 const g=ctx,m=c.map,t=m.path,here=t[frame],level=manual<0?here[2]:manual;
 $('level').textContent=(manual<0?tr('跟随','Auto'):tr('固定','Locked'))+' · '+(level?tr('上层','Upper'):tr('下层','Lower'))+' ▾';
 const [x0,y0,x1,y1]=m.bounds,k=Math.min((w-112)/Math.max(1,x1-x0),(h-106)/Math.max(1,y1-y0))*zoom;
 const dx=w/2+panX-(x0+x1)*k/2,dy=h/2+panY-(y0+y1)*k/2;
 const X=p=>p[0]*k+dx,Y=p=>p[1]*k+dy;
 g.setTransform(d,0,0,d,0,0);g.fillStyle='#dce5e5';g.fillRect(0,0,w,h);
 g.save();g.translate(dx,dy);g.scale(k,k);g.shadowColor='#284a533d';g.shadowBlur=3*d;g.shadowOffsetY=1.5*d;
 g.drawImage(paper[level],0,0);g.restore();
 const spacing=Math.max(6,k/m.scale*(k/m.scale<20?2:1));
 g.fillStyle='#21383d27';
 for(let x=dx%spacing;x<w;x+=spacing)for(let y=dy%spacing;y<h;y+=spacing)g.fillRect(x,y,1.2,1.2);
 g.lineJoin='round';g.lineCap='round';
 function line(path,a,b,color,width,dash=[],alpha=1){
  g.save();g.strokeStyle=color;g.lineWidth=width;g.setLineDash(dash);
  for(let other=0;other<paper.length;other++){
   g.beginPath();let down=false;
   for(let j=a+1;j<=b;j++){
    const p=path[j-1],q=path[j];
    if(Number(q[2]!==level)!==other){down=false;continue}
    if(!down)g.moveTo(X(p),Y(p));g.lineTo(X(q),Y(q));down=true
   }
   g.globalAlpha=(other?.28:1)*alpha;g.stroke();
  }
  g.restore();
 }
 function dot(p,r,fill,stroke='#fff',wid=1.6){
  g.save();g.globalAlpha=p[2]===level?1:.4;g.beginPath();g.arc(X(p),Y(p),r,0,Math.PI*2);
  g.fillStyle=fill;g.fill();g.lineWidth=wid;g.strokeStyle=stroke;g.stroke();g.restore();
 }
 if($('reference').checked)line(m.reference,0,m.reference.length-1,'#915bb5',2.8,[3,5]);
 if($('path').checked){
  line(t,frame,t.length-1,'#18877c',3,[4,6],.72);
  line(t,0,frame,'#09695a',4);
 }
 if($('checks').checked)for(const q of c.checks)dot(t[q.end],4.5,q.alarm?'#cb3c42':'#cb822a');
 dot(t[0],5.6,'white','#24444d',2.5);dot(m.goal,7.5,'white','#c13a50',2.6);dot(m.goal,2.5,'#c13a50','#c13a50',1);
 const alarm=t[c.first];
 g.save();g.globalAlpha=alarm[2]===level?1:.46;g.strokeStyle='#d04b31';g.lineWidth=2.8;
 g.setLineDash([5,3]);g.beginPath();g.arc(X(alarm),Y(alarm),17.5,0,Math.PI*2);g.stroke();g.restore();
 const show=$('forks').checked;
 $('markers').hidden=!show;anchors=[];
 if(show){
  const occupied=[],protectedPoints=[t[0],m.goal,alarm,...c.events.map(e=>t[e.at])];
  // The small anchors stay at the recorded pose even for coincident observations.
  // Only the numbered buttons move, with a leader line back to each anchor.
  c.events.forEach((e,i)=>{
   const p=t[e.at],x=X(p),y=Y(p),button=$('markers').children[i];
   const active=i===selected,color=active?'#275acd':({pre:'#087967',now:'#b76614',post:'#566b78'})[e.status];
   const base=i%2===0?-1:1;
   let best=null;
   for(const radius of [33,46,62,78,96,115,138])for(const angle of [0,.7,-.7,1.25,-1.25,1.95,-1.95,2.55,-2.55,Math.PI]){
    const nx=x+Math.sin(angle)*radius,ny=y+base*Math.cos(angle)*radius;
    let cost=radius+Math.abs(angle)*4;
    if(nx<18||ny<18||nx>w-18||ny>h-18||nx>w-57&&ny<116||nx<106&&ny>h-53||paper.length>1&&nx<126&&ny<58)cost+=3000;
    if(occupied.some(([a,b])=>Math.hypot(nx-a,ny-b)<35))cost+=2000;
    if(protectedPoints.some(v=>Math.hypot(nx-X(v),ny-Y(v))<27))cost+=500;
    if(t.some(v=>Math.hypot(nx-X(v),ny-Y(v))<17))cost+=50;
    if(!best||cost<best.cost)best={nx,ny,cost};
    if(cost<40)break;
   }
   const {nx,ny}=best;
   occupied.push([nx,ny]);anchors.push({x,y,nx,ny,at:e.at});
   g.save();g.globalAlpha=p[2]===level?1:.46;
   g.beginPath();g.moveTo(x,y);g.lineTo(nx,ny);g.strokeStyle='white';g.lineWidth=3;g.stroke();
   g.strokeStyle=color;g.lineWidth=1.6;g.stroke();g.restore();
   dot(p,active?5.5:4.3,color);
   button.className='marker'+(active?' selected':'')+' '+e.status;
   button.style.left=(nx-13.5)+'px';button.style.top=(ny-13.5)+'px';
   button.style.opacity=p[2]===level?'1':'.53';
   button.title=tr('存档 ','Record ')+(i+1)+' · F'+e.at+' · '+statusLabel(e.status);
   button.setAttribute('aria-label',button.title);button.setAttribute('aria-pressed',String(active));
  });
 }
 g.save();g.translate(X(here),Y(here));g.rotate(here[3]);g.globalAlpha=here[2]===level?1:.4;
 const beam=g.createRadialGradient(0,0,0,0,0,63);beam.addColorStop(0,'#275acdb0');beam.addColorStop(1,'#275acd00');
 g.fillStyle=beam;g.beginPath();g.moveTo(0,0);g.arc(0,0,63,-.63,.63);g.fill();
 g.beginPath();g.moveTo(15,0);g.lineTo(-9,9);g.lineTo(-5,0);g.lineTo(-9,-9);g.closePath();
 g.fillStyle='#2354c1';g.shadowColor='#162f6066';g.shadowBlur=4;g.strokeStyle='white';g.lineWidth=2.8;g.stroke();g.fill();g.restore();
 const meters=[.05,.1,.25,.5,1,2,5,10].filter(v=>v*k/m.scale<=70).pop()||.05,len=meters*k/m.scale;
 g.fillStyle='#ffffffdc';g.fillRect(9,h-37,Math.max(len+16,51),28);g.fillStyle='#28434b';g.font='bold 11px Arial';g.fillText(meters+' m',16,h-21);g.fillRect(16,h-17,len,2);
}
function magnify(factor,x=0,y=0){
 const old=zoom;zoom=clamp(old*factor,.55,8);panX=x+(panX-x)*zoom/old;panY=y+(panY-y)*zoom/old;drawMap()
}
$('plus').onclick=()=>magnify(1.35);$('minus').onclick=()=>magnify(1/1.35);
$('reset').onclick=()=>{zoom=1;panX=panY=0;manual=-1;drawMap()};
$('level').onclick=()=>{manual=manual===1?-1:manual+1;drawMap()};
for(const id of ['forks','checks','path','reference'])$(id).onchange=drawMap;
canvas.addEventListener('wheel',e=>{
 e.preventDefault();magnify(e.deltaY<0?1.15:1/1.15,e.offsetX-canvas.clientWidth/2,e.offsetY-canvas.clientHeight/2)
},{passive:false});
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,panX,panY]};
canvas.onpointermove=e=>{
 if(!drag)return;
 panX=drag[2]+e.clientX-drag[0];panY=drag[3]+e.clientY-drag[1];drawMap()
};
canvas.onlostpointercapture=()=>{drag=null};
new ResizeObserver(drawMap).observe(canvas);
