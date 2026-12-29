// True top-down navmesh raster and recorded poses, available only in this viewer.
let raster=null,pan=[0,0],zoom=1,drag=null,base=1,mouseFork=null,visiblePins=[];
function resetMap(){raster=null;zoom=1;pan=[0,0];mouseFork=null;drag=null}
function checkBox(id,checked,name,cls='',disabled=false){
 return `<label class="${cls}"><input id="${id}" type="checkbox" ${checked?'checked':''} ${disabled?'disabled':''}>${name}</label>`
}
function mapHead(){
 const d=c.map.track[frame][3];
 put('mapHead',title('map',X('俯视地图','Top-down map'))+`<span class="toGoal" title="${X('仿真器最短可行走距离，不提供给模型','Shortest navigable distance, hidden from the model')}">${X('距目标','To goal')} <b>${d.toFixed(2)} m</b></span>`)
}
function mapBar(){
 put('maptools',icon('plus','plus',X('放大地图','Zoom in'))+icon('minus','minus',X('缩小地图','Zoom out'))+icon('fit','fit',X('重置视图','Fit route')));
 put('mapbar',`<div class="legend"><span><i class="start"></i>${X('起点','Start')}</span><span><i class="goal"></i>${X('目标','Goal')}</span><span><i class="line"></i>${X('已走','Traveled')}</span><span><i class="line ref"></i>${X('参考路线','Reference')}</span></div>
 <div class="layertoggles">${checkBox('forkcheck',showForks,X('标记岔口','Forks'),'forkToggle')}${checkBox('allcheck',inspectAll,X('含后续岔口','Future forks'),'',!showForks)}${checkBox('refcheck',showPath,X('参考线','Reference'))}${checkBox('futurecheck',showRest,X('后续轨迹','Future track'))}</div>`)
}
function navRaster(m){
 const cv=document.createElement('canvas');cv.width=m.w;cv.height=m.h;
 const g=cv.getContext('2d'),bmp=g.createImageData(m.w,m.h),out=bmp.data;
 const bits=atob(m.grid),walk=i=>(bits.charCodeAt(i>>3)>>(7-(i&7)))&1;
 for(let i=0;i<m.w*m.h;i++){
  if(!walk(i))continue;
  const edge=!walk(i-1)||!walk(i+1)||!walk(i-m.w)||!walk(i+m.w);
  out[i*4]=edge?173:253;out[i*4+1]=edge?194:254;out[i*4+2]=edge?204:252;out[i*4+3]=255
 }
 g.putImageData(bmp,0,0);return cv
}
function zoomMap(factor,px=0,py=0){
 const old=zoom;zoom=Math.min(6,Math.max(0.7,zoom*factor));const k=zoom/old;
 pan=[pan[0]*k+px*(1-k),pan[1]*k+py*(1-k)];drawMap()
}
function drawMap(){
 const m=c.map,cv=$('map'),w=cv.clientWidth,h=cv.clientHeight;if(!w||!h)return;
 const r=Math.min(devicePixelRatio||1,2.5);cv.width=Math.round(w*r);cv.height=Math.round(h*r);
 const g=cv.getContext('2d');g.scale(r,r);
 base=Math.min((w-38)/(m.w-92),(h-40)/(m.h-92));
 const k=base*zoom;
 const dx=(w-m.w*k)/2+pan[0],dy=(h-m.h*k)/2+pan[1],pt=([x,y])=>[dx+x*k,dy+y*k];
 if(!raster)raster=navRaster(m);
 g.fillStyle='#e2e9ed';g.fillRect(0,0,w,h);
 g.imageSmoothingEnabled=true;g.imageSmoothingQuality='high';g.drawImage(raster,dx,dy,m.w*k,m.h*k);
 const unit=k/m.scale;
 g.fillStyle='rgba(58,92,109,.15)';
 for(let x=dx%unit;x<w;x+=unit)for(let y=dy%unit;y<h;y+=unit)g.fillRect(x,y,1.3,1.3);
 const scale=unit>130?.5:unit>42?1:2;
 put('scale',scale+' m<span style="width:'+Math.round(unit*scale)+'px"></span>');
 function line(a,color,width,dash=[]){
   if(a.length<2)return;
   g.beginPath();g.lineJoin='round';g.lineCap='round';g.strokeStyle=color;g.lineWidth=width;g.setLineDash(dash);
   a.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.stroke();g.setLineDash([])
 }
 function circle(x,y,rad,fill,stroke,width=2){
   g.beginPath();g.arc(x,y,rad,0,2*Math.PI);g.fillStyle=fill;g.fill();if(stroke){g.lineWidth=width;g.strokeStyle=stroke;g.stroke()}
 }
 const moves=m.track.map(pt),reference=m.ref.map(pt),arr=moves.slice(0,frame+1),me=moves[frame],start=moves[0],goal=pt(m.goal);
 if(showRest)line(moves.slice(frame),'#82949e',2.3,[3,4]);
 if(showPath){line(reference,'#ffffffd4',5.5);line(reference,'#7250bb',2.8,[6,5])}
 line(arr,'#ffffffd9',6.6);line(arr,'#00877a',4.1);
 for(let i=5;i<frame;i+=5)if(Math.hypot(arr[i][0]-arr[i-1][0],arr[i][1]-arr[i-1][1])>3)circle(...arr[i],1.55,'#e8ffff');
 const [x,y]=me,angle=m.track[frame][2];
 const rad=Math.max(42,Math.min(80,unit*1.7));
 const beam=g.createRadialGradient(x,y,5,x,y,rad);
 beam.addColorStop(0,'rgba(1,139,129,.38)');beam.addColorStop(1,'rgba(1,139,129,.04)');
 g.fillStyle=beam;g.beginPath();g.moveTo(x,y);g.arc(x,y,rad,angle-.63,angle+.63);g.closePath();g.fill();
 circle(...start,6.5,'white','#254764',2.6);circle(...start,2.3,'#254764');
 g.save();g.translate(...goal);g.rotate(Math.PI/4);
 g.fillStyle='#c83954';g.fillRect(-6.5,-6.5,13,13);g.lineWidth=2;g.strokeStyle='white';g.strokeRect(-6.5,-6.5,13,13);g.restore();
 g.save();g.translate(x,y);g.rotate(angle);
 g.shadowColor='#0c364144';g.shadowBlur=5;g.shadowOffsetY=2;g.lineJoin='round';
 g.beginPath();g.moveTo(14,0);g.lineTo(-10,9);g.lineTo(-6,0);g.lineTo(-10,-9);g.closePath();
 g.fillStyle='#006f67';g.fill();g.strokeStyle='white';g.lineWidth=2.5;g.stroke();g.restore();
 const occup=[{x,y,r:32},{x:start[0],y:start[1],r:25},{x:goal[0],y:goal[1],r:26}];
 visiblePins=showForks?(inspectAll?records(c,last()).map(f=>forks.find(v=>v.at===f.at)||f):forks):[];
 const buttons=[];
 for(let i=0;i<visiblePins.length;i++){
   const f=visiblePins[i],a=moves[f.at];if(a[0]<-1||a[1]<-1||a[0]>w+1||a[1]>h+1)continue;
   let best=null;
   for(const d of [0,25,36,47,64,80]){
    for(let j=0;j<12;j++){
      const b=j*Math.PI/6-Math.PI/2,tx=a[0]+d*Math.cos(b),ty=a[1]+d*Math.sin(b);
      if(tx<15||ty<15||tx>w-15||ty>h-15||tx>w-56&&ty<120||tx<95&&ty>h-32)continue;
      if(occup.some(o=>Math.hypot(o.x-tx,o.y-ty)<o.r))continue;
      const score=d+(arr.some(b=>Math.hypot(b[0]-tx,b[1]-ty)<13)?30:0);
      if(!best||score<best.score)best={tx,ty,score};
    }
   }
   if(!best)continue;
   const {tx,ty}=best, future=f.when>frame;
   occup.push({x:tx,y:ty,r:31});
   if(Math.hypot(a[0]-tx,a[1]-ty)>3){line([a,[tx,ty]],'#b4691e',1.5,future?[3,2]:[]);circle(...a,3.5,'#e87a1e','#fff',1.2)}
   const label=X('岔口 ','Fork ')+(i+1)+' · F'+f.at+' · '+X('写于 ','Written at ')+'F'+f.when;
   buttons.push(btn('fork:'+f.at,String(i+1),'pin'+(future?' pending':'')+(f.at===mouseFork?' lit':''),label,'style="left:'+tx+'px;top:'+ty+'px"'))
 }
 put('pins',buttons.join(''))
}
function bindMap(){
 const cv=$('map');
 cv.addEventListener('pointerdown',e=>{pause();drag=[e.clientX,e.clientY,...pan];cv.setPointerCapture(e.pointerId)});
 cv.addEventListener('pointermove',e=>{
  if(!drag)return;
  pan=[drag[2]+e.clientX-drag[0],drag[3]+e.clientY-drag[1]];drawMap()
 });
 cv.addEventListener('lostpointercapture',()=>drag=null);
 cv.addEventListener('wheel',e=>{
  if(!(e.ctrlKey||e.shiftKey))return;e.preventDefault();
  const b=cv.getBoundingClientRect();zoomMap(e.deltaY<0?1.16:.86,e.clientX-b.left-b.width/2,e.clientY-b.top-b.height/2)
 },{passive:false});
 cv.addEventListener('dblclick',()=>{resetMap();drawMap()});
 $('spatial').addEventListener('mouseover',e=>{
  const a=e.target.closest('[data-at]'),cur=a?+a.dataset.at:null;
  if(mouseFork!==cur){mouseFork=cur;drawMap()}
 });
 $('spatial').addEventListener('mouseleave',()=>{mouseFork=null;drawMap()});
 new ResizeObserver(()=>drawMap()).observe(cv)
}

