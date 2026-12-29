// Axonometric schematic. The route and the view direction use the recorded X/Z poses.
const $ = s=>document.querySelector(s);
const pt = (x,z,h=0)=>[334+36*x+14*z,177-9.2*x+24*z-32*h];
const xy = p=>p.map(n=>+n.toFixed(2)).join(',');
const at = i=>pt(...data.xz[i].slice(0,2),.13);
const B='#305ce8', O='#f06c36', G='#069a7b';
function buildMap(){
  let art='';
  const line=(a,b,col,w=.75)=>{art+='<path d="M'+xy(a)+'L'+xy(b)+'" stroke="'+col+'" stroke-width="'+w+'"/>'};
  const poly=(points,c,stroke='none',w=.65)=>{art+='<polygon points="'+points.map(xy).join(' ')+'" fill="'+c+'" stroke="'+stroke+'" stroke-width="'+w+'" stroke-linejoin="round"/>'};
  const rect=(x,z,w,d,h)=>[pt(x,z,h),pt(x+w,z,h),pt(x+w,z+d,h),pt(x,z+d,h)];
  const flat=(x,z,w,d,h,c,stroke)=>poly(rect(x,z,w,d,h),c,stroke);
  function block(x,z,w,d,h,c='#fff',left='#c1cfe2',front='#d8e2f2',base=0,border='#afc0d9'){
    const t=rect(x,z,w,d,h+base), b=rect(x,z,w,d,base);
    poly([t[0],t[3],b[3],b[0]],left,border);
    poly([t[3],t[2],b[2],b[3]],front,border);
    poly(t,c,border)
  }
  function oval(x,z,h,rx,ry,c,a=0){
    const [u,v]=pt(x,z,h);
    art+='<ellipse cx="'+u+'" cy="'+v+'" rx="'+rx+'" ry="'+ry+'" fill="'+c+'" transform="rotate('+a+' '+u+' '+v+')"/>'
  }
  const shadow=(x,z,w,d)=>flat(x-.13,z+.1,w+.06,d,.01,'#647fa42b');
  function wall(x,z,w,d,h=.74){
    shadow(x,z,w,d);
    block(x,z,w,d,h,'#fff','#91a6c5','#bed0e6',0,'#9eafc9');
  }
  function base(x,z,w,d,col,tiled=true){
    block(x,z,w,d,.21,col,'#a5b7d0','#b3c5da',-.22);
    if(tiled){
      for(let i=1;i<w;i++)line(pt(x+i,z),pt(x+i,z+d),'#d6e0f080');
      for(let i=1;i<d;i++)line(pt(x,z+i),pt(x+w,z+i),'#d6e0f080')
    }
  }
  function plant(x,z,r=1){
    oval(x-.07,z+.06,0,12*r,6*r,'#718bae44');
    block(x-.16*r,z-.16*r,.32*r,.32*r,.38*r);
    for(let i=0;i<9;i++){
      let a=i*2.4,dx=Math.cos(a)*r*.23,dz=Math.sin(a)*r*.2;
      oval(x+dx,z+dz,(.54+(i%3)*.11)*r,r*8,r*3.5,['#76a7a1','#55958e','#9ac4af','#418d87'][i%4],-30+Math.sin(a)*70)
    }
  }
  function cabinet(x,z,w,d,h=.49){
    shadow(x,z,w,d);
    block(x,z,w,d,h,'#f7fbff','#afbed4','#c7d4e7');
    for(let i=1;i<w-.1;i+=.8)line(pt(x+i,z+d,h),pt(x+i,z+d,.03),'#9faec9');
    for(let i=.75;i<d-.1;i+=.75)line(pt(x,z+i,h),pt(x,z+i,.03),'#9faec9');
    block(x-.04,z-.04,w+.08,d+.08,.075,'#fff','#c7d5e6','#f5faff',h)
  }
  function rug(x,z,w,d,c){
    flat(x,z,w,d,.015,c,'#c3d2e6');
    flat(x+.12,z+.12,w-.24,d-.24,.025,'none','#ffffffb0')
  }
  function couch(x,z,n){
    shadow(x,z,n*.76,.85);
    block(x,z,n*.76,.85,.23,'#d9e4f5','#96accc','#b4c5dd');
    for(let i=0;i<n;i++){
      const t=x+.76*i;
      block(t+.02,z+.15,.73,.67,.12,'#f0f5ff','#bccce2','#d2daed',.23);
      block(t+.01,z,.74,.18,.32,'#f8fbff','#acbedb','#d4e1f2',.28)
    }
    for(const dx of [0,.76*n-.15])block(x+dx,z,.15,.88,.28,'#f5f9ff','#b4c4d9','#c1cfe1',.23)
  }
  // Open cutaway edges keep the travel path visible.
  art+='<g filter="url(#houseShadow)">';
  base(-9,-.25,9.25,6.12,'#f7faff');base(.25,-.25,6.75,6.12,'#f4f8ff');
  base(3.3,-2.85,2.36,2.6,'#f2f6ff');base(.25,5.87,6.75,2.55,'#f7fbff');
  art+='</g>';
  wall(3.3,-2.85,2.36,.16);wall(5.5,-2.84,.16,2.95);wall(3.3,-2.85,.16,2.7,.43);
  for(let z=-2.6;z<-.6;z+=.6)line(pt(3.6,z,.02),pt(5.36,z,.02),'#d6deec');
  wall(-9,-.25,12.44,.18);wall(5.53,-.25,1.47,.18);wall(6.82,-.25,.18,8.65);
  wall(-9,-.25,.18,6.12,.46);
  for(let x of [-8,-6.9,-2.8,-1.75,.9,2.05,5.91]){
    poly([pt(x,-.055,.18),pt(x+.82,-.055,.18),pt(x+.82,-.055,.65),pt(x,-.055,.65)],'#b3cef3','#fff',1.8);
    line(pt(x+.41,-.055,.18),pt(x+.41,-.055,.65),'#fff',1.4);
  }
  // Lounge and den
  rug(-8.05,1.1,2.8,2.96,'#dfe8fa');couch(-7.86,.24,3);plant(-8.36,.48);
  cabinet(-8.61,2.14,.41,1.96,.42);
  wall(-4.25,-.25,.18,.81);wall(-4.25,2.48,.18,3.38);
  wall(-9,5.7,4.9,.17,.28);
  plant(-4.72,5.09,1.18);
  cabinet(-6.64,5.13,1.23,.4,.37);
  rug(-3.65,2.53,3.16,2.69,'#dbe5f7');couch(-3.14,2.15,3);
  cabinet(-2.85,3.65,1.64,.71,.24);
  flat(-2.22,3.8,.4,.29,.335,'#83a2ca');
  plant(-3.64,2.54,.81);wall(-4.23,5.7,4.58,.17,.25);
  wall(.22,-.25,.18,.71);wall(.22,1.82,.18,3.94);
  // Kitchen, runner, dining room and covered threshold
  rug(2.08,1.8,1.85,3.87,'#efe3ca');
  cabinet(5.93,.24,.84,4.69,.53);cabinet(4.65,1.83,.66,2.66,.48);
  for(let z=2;z<4.2;z+=.85)oval(4.48,z,.1,6.5,4.5,'#92aaca');
  cabinet(.72,2.02,1.13,2.42,.52);
  flat(1,2.36,.57,.77,.607,'#bdcee0','#9cacc5');
  for(let z of [2.15,2.55,3.45,3.85])oval(6.32,z,.62,5,3.5,'#a1b3d0');
  plant(6.26,5.44,.86);
  wall(.26,5.7,1.7,.17);wall(3.55,5.7,1.21,.17);wall(.26,5.71,.17,2.7,.34);
  wall(3.67,7.39,.17,.95,.4);
  for(let z of [6.05,7.51])for(let x of [.79,1.51])block(x,z,.42,.4,.21,'#f4f8ff');
  cabinet(.61,6.57,1.55,.85,.43);plant(1.39,6.98,.53);
  for(let x=4.12;x<6.6;x+=.61)for(let z=6.17;z<8.24;z+=.61){
    poly([[x-.18,z],[x,z-.18],[x+.18,z],[x,z+.18]].map(p=>pt(...p,.02)),'#d9e6f8')
  }
  plant(6.26,7.84,1.04);wall(.26,8.26,6.74,.16,.24);
  wall(5.55,5.7,1.44,.17,.56);
  const defs='<defs><filter id="houseShadow" x="-20%" y="-20%" width="145%" height="143%"><feDropShadow dx="-3" dy="10" stdDeviation="9" flood-color="#2d4b7f" flood-opacity=".19"/></filter><filter id="pointerShadow" x="-60%" y="-60%" width="225%" height="225%"><feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#143c75" flood-opacity=".35"/></filter></defs>';
  const leg=(i,j,dx,dy,col,dashed=false)=>{
    const coords=[];
    for(let k=i;k<=j;k++){
      let [x,y]=at(k),weight=Math.min(1,(k-i)/4,(j-k)/5);
      coords.push(xy([x+dx*weight,y+dy*weight]));
    }
    const path='M'+coords.join('L');
    art+='<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path stroke="white" stroke-width="8.4" d="'+path+'"/><path stroke="'+col+'" stroke-width="5.2" '+(dashed?'stroke-dasharray="6 7"':'')+' d="'+path+'"/></g>';
  };
  leg(0,58,0,0,B);leg(58,76,5,-1,O,true);leg(76,104,-4,1,G);leg(104,136,0,0,B);
  function dot(i,r,c,ring=2){
    const [x,y]=at(i);art+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="#fff" stroke-width="'+ring+'"/>'
  }
  for(const i of [12,21,41])dot(i,4.4,B,1.9);
  for(const [i,c] of [[0,B],[76,O],[104,G],[136,B]]){
    dot(i,8.6,c,2.6);dot(i,2.8,'white',0)
  }
  art+='<g id="robot"><circle r="29" fill="currentColor" opacity=".11"/><circle r="21" fill="currentColor" opacity=".16"/><g filter="url(#pointerShadow)"><circle r="15" fill="currentColor" stroke="white" stroke-width="3"/><path d="M0 -10L8 8L0 4L-8 8Z" fill="white"/></g></g>';
  $('#map').innerHTML='<svg viewBox="0 0 720 430" aria-hidden="true">'+defs+art+'</svg>'
}
function move(i){
  const [x,y]=at(i), [, , dx,dz]=data.xz[i];
  const angle=Math.atan2(36*dx+14*dz,9.2*dx-24*dz)*180/Math.PI;
  const marker=$('#robot');
  marker.setAttribute('transform','translate('+x+','+y+') rotate('+angle+')');
  marker.style.color=i<=58||i>104?B:i<=76?O:G
}
function alignLabels(){
  const w=$('#map').clientWidth,h=$('#map').clientHeight,scale=Math.min(w/720,h/430);
  Object.assign($('#labels').style,{width:(720*scale)+'px',height:(430*scale)+'px',left:(w-720*scale)/2+$('#map').offsetLeft+'px',top:(h-430*scale)/2+$('#map').offsetTop+'px'})
}
