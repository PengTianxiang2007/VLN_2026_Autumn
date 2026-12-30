'use strict';
let c=null,mode=0,f=0,lang=0,filtered=catalog,timer=0,loading='',ticket=0;
const tr=(zh,en)=>lang?en:zh;
const expertName=r=>r.uid[0]==='s'?'StreamVLN':'ASENA', datasetName=r=>r.uid[1]==='o'?'R2R':'RxR F';
const group=r=>expertName(r)+' · '+datasetName(r);
const method=k=>k==='rewrite'?tr('原地改写','Rewrite'):tr('物理接管','Physical control');
const badge=win=>'<span class="badge '+(win?'yes':'no')+'">'+(win?tr('成功','Success'):tr('失败','Fail'))+'</span>';
const icons={
 menu:'M3 5h18 M3 12h18 M3 19h18',info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 11v6 M12 7h.01',
 download:'M12 3v12 M6 9l6 6 6-6 M4 15v5h16v-5',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
 close:'M5 5l14 14 M19 5L5 19',up:'M6 15l6-6 6 6',down:'M6 9l6 6 6-6',
 layers:'M2 7l10-5 10 5-10 5Z M2 12l10 5 10-5 M2 17l10 5 10-5',
 plus:'M5 12h14 M12 5v14',minus:'M5 12h14',fit:'M9 4H4v5 M15 4h5v5 M4 15v5h5 M20 15v5h-5 M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 play:'M7 4l12 8-12 8Z',pause:'M6 5h4v14H6Z M14 5h4v14h-4Z',back:'M6 5v14 M18 5L9 12l9 7Z',forward:'M18 5v14 M6 5l9 7-9 7Z'
};
function icon(k){return '<svg width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" fill="'+(['play','pause','forward','back'].includes(k)?'currentColor':'none')+'" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85" aria-hidden="true"><path d="'+icons[k]+'"/></svg>'}
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)));
const labels={
 menu:['任务列表','Episodes'],close:['关闭','Close'],done:['关闭','Close'],about:['样本说明','About the sample'],download:['离线下载','Offline ZIP'],
 search:['搜索编号或场景','Search ID or scene'],prev:['上一个任务','Previous episode'],next:['下一个任务','Next episode'],
 layers:['切换图层','Toggle layers'],level:['切换高度层','Switch height'],plus:['放大','Zoom in'],minus:['缩小','Zoom out'],reset:['恢复全图','Fit map'],
 back:['上一步','Previous step'],forward:['下一步','Next step'],seek:['回放进度','Replay position'],speed:['播放速度','Speed'],map:['导航俯视图','Navigation map']
};
function label(id,value){$(id).title=value;$(id).setAttribute('aria-label',value)}
function selectOptions(id,choices){
 const el=$(id),old=el.value;
 el.innerHTML=Object.entries(choices).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('');
 el.value=old||'all';label(id,choices.all)
}
function translate(){
 document.documentElement.lang=lang?'en':'zh-CN';
 document.title=tr('Recovery · 俯视轨迹回放','Recovery · Overhead replay');
 document.querySelectorAll('[data-t]').forEach(el=>el.textContent=el.dataset.t.split('|')[lang]);
 for(const [id,v] of Object.entries(labels))label(id,v[lang]);
 $('search').placeholder=labels.search[lang];
 $('en').classList.toggle('active',!!lang);$('zh').classList.toggle('active',!lang);
 selectOptions('expert',{all:tr('全部专家','All experts'),s:'StreamVLN',a:'ASENA'});
 selectOptions('dataset',{all:tr('全部数据集','All datasets'),o:'R2R · OpenNav',r:'RxR F'});
 selectOptions('type',{all:tr('全部方式','All methods'),any:tr('有接管','Intervention'),rewrite:method('rewrite'),takeover:method('takeover'),both:tr('两种均有','Both methods'),none:tr('未接管','No intervention'),release:tr('仅放行','Cleared only'),quiet:tr('无报警','No alarm')});
 selectOptions('result',{all:tr('全部结果','All outcomes'),win:tr('V3-B 成功','V3-B success'),loss:tr('V3-B 失败','V3-B failure'),gain:tr('失败 → 成功','Fail → Success'),drop:tr('成功 → 失败','Success → Fail'),both:tr('均成功','Both succeed'),neither:tr('均失败','Both fail')});
 mapLabels();refreshList();if(c){header();render();highlight(true)}playLabel();
}
function refreshList(){
 const q=$('search').value.trim().replace(/^#/,'').toLowerCase(),t=$('type').value,o=$('result').value;
 filtered=catalog.filter(r=>{
  const [v,b]=r.outcome,k=r.methods;
  return ($('expert').value==='all'||r.uid[0]===$('expert').value)&&($('dataset').value==='all'||r.uid[1]===$('dataset').value)
   &&(!q||(r.uid+' '+r.scene+' '+group(r)).toLowerCase().includes(q))
   &&(t==='all'||k.includes(t)||t==='any'&&k.length||t==='both'&&new Set(k).size>1||t==='none'&&!k.length||t==='release'&&!k.length&&r.releases||t==='quiet'&&!k.length&&!r.releases)
   &&(o==='all'||o==='win'&&v||o==='loss'&&!v||o==='gain'&&v&&!b||o==='drop'&&!v&&b||o==='both'&&v&&b||o==='neither'&&!v&&!b)
 });
 $('total').textContent=filtered.length+' / '+catalog.length;
 $('list').innerHTML=filtered.map(r=>'<button class="case" id="case-'+r.uid+'" data-uid="'+r.uid+'"><div><b>#'+r.id+'</b><small>'+group(r)+'</small></div>'+badge(r.outcome[1])+badge(r.outcome[0])+'</button>').join('')||'<div class="empty">'+tr('没有匹配的任务','No matching episodes')+'</div>';
 highlight(false)
}
function highlight(scroll){
 const uid=loading||c?.uid,item=$('case-'+uid),old=$('list').querySelector('.active');
 if(old)old.classList.remove('active');
 if(item){item.classList.add('active');if(scroll)item.scrollIntoView({block:'nearest'})}
 const pos=filtered.findIndex(r=>r.uid===uid);
 $('prev').disabled=pos<=0;$('next').disabled=pos===filtered.length-1||!filtered.length
}
function filter(){
 refreshList();$('list').scrollTop=0;
 if(filtered.length&&!filtered.some(r=>r.uid===(loading||c?.uid)))openCase(filtered[0].uid)
}
function browse(delta){
 const pos=filtered.findIndex(r=>r.uid===(loading||c?.uid));
 if(filtered[pos+delta])openCase(filtered[pos+delta].uid)
}
function header(){
 $('group').textContent=group(c);$('scene').textContent=c.scene;
 $('episode').textContent='#'+c.id;
 $('kind').textContent=c.events.length?tr('接管 '+c.events.length+' 次',c.events.length===1?'1 intervention':c.events.length+' interventions'):c.releases.length?tr('仅复核放行','Cleared only'):tr('无报警','No alarm');
 $('metrics').innerHTML=[1,0].map(i=>'<div class="metric"><b style="--dot:'+colors[i]+'">'+(i?tr('原版','Baseline'):'V3-B')+'</b>'+badge(c.outcome[i])+'<small>SPL '+c.spl[i].toFixed(3)+' · '+c.steps[i]+tr(' 步',' steps')+'</small></div>').join('');
 const items=c.events.map((e,i)=>[e.a,'<button data-k="'+i+'" data-j="'+e.a+'"><i>'+(i+1)+'</i><b>'+method(e.kind)+'</b><span>'+e.a+'–'+e.b+'</span></button>']);
 c.releases.forEach(([seen,a])=>items.push([a,'<button data-j="'+a+'">'+tr('放行','Cleared')+' · '+a+'</button>']));
 $('events').innerHTML='<strong>'+tr('关键时刻','Events')+'</strong>'+ (items.length?items.sort((a,b)=>a[0]-b[0]).map(i=>i[1]).join(''):'<span>'+tr('全程由专家模型导航，未触发报警','Expert navigation without alarms')+'</span>')+
 '<span class="spacer"></span><button data-edge="start">'+tr('起点','Start')+'</button><button data-edge="end">'+tr('末帧','End')+'</button>';
 $('events').scrollLeft=0
}
function render(){
 if(!c)return;
 const path=c.map.tracks[mode],n=path.length-1,p=path[f];
 $('native').classList.toggle('active',!!mode);$('v3b').classList.toggle('active',!mode);
 $('seek').max=n;$('seek').value=f;$('seek').style.setProperty('--pos',(100*f/(n||1))+'%');$('seek').style.setProperty('--active',colors[mode]);
 $('time').textContent=f+' / '+n;
 $('back').disabled=f===0;$('forward').disabled=f===n;
 const active=mode?-1:c.events.findIndex(e=>e.a<=f&&f<=e.b);
 const ev=c.events[active],stage=ev&&(f===ev.b?tr('交还专家','Handback'):f<ev.choice?tr('转向确认','Checking direction'):method(ev.kind));
 $('hint').textContent=ev?tr('第 '+(active+1)+' 次接管','Intervention '+(active+1))+' · '+stage:'';
 $('events').querySelectorAll('[data-j]').forEach(el=>el.classList.toggle('active',!mode&&(el.hasAttribute('data-k')?+el.dataset.k===active:+el.dataset.j===f)));
 $('ticks').innerHTML=mode?'':c.events.map(e=>'<i style="left:'+(100*e.a/(n||1))+'%;width:'+(100*(e.b-e.a)/(n||1))+'%"></i>').join('');
 const action=({S:['起点','Start'],X:['停止','Stop'],F:['前进','Forward'],L:['左转','Left'],R:['右转','Right']})[p[5]][lang];
 const actor=!mode&&ev&&f<ev.b?'Recovery':expertName(c);
 const tag=actor==='Recovery'?colors[2]:colors[mode];
 $('status').innerHTML='<strong class="puck" style="--dot:'+tag+'">'+actor+' · '+action+'</strong><span>'+tr('已行进 ','Traveled ')+'<strong>'+p[8].toFixed(2)+' m</strong></span><span>'+tr('距目标 ','To goal ')+'<strong>'+p[4].toFixed(2)+' m</strong></span>'+
 (p[7]?'<span>'+tr('触碰障碍','Collision')+'</span>':'')+'<span class="help">'+tr('空格 播放 / 暂停　·　← → 逐步　·　↑ ↓ 切换任务','Space Play / pause　·　← → Step　·　↑ ↓ Episodes')+'</span>';
 draw();
 if(timer&&f!==n&&f%Number($('speed').value)!==0)return;
 const hash='#'+c.uid+'/'+(mode?'base':'v3b')+'/'+f;
 if(location.hash!==hash){try{history.replaceState(null,'',hash)}catch{}}
}
function jump(step,m=mode){stop();if(!c)return;mode=m;f=limit(Math.round(step),0,c.steps[mode]);render()}
function playLabel(){
 $('play').innerHTML=icon(timer?'pause':'play');
 label('play',timer?tr('暂停','Pause'):tr('播放','Play'))
}
function stop(){const was=!!timer;if(timer)clearInterval(timer);timer=0;playLabel();if(was&&c)render()}
function play(){
 if(!c||loading)return;if(timer){stop();return}
 if(f===c.steps[mode]){f=0;render()}
 timer=setInterval(()=>{if(f<c.steps[mode]){f++;render()}if(f>=c.steps[mode])stop()},1000/Number($('speed').value));
 playLabel()
}
const cache=new Map(),inflight=new Map();
window.putRoute=data=>cache.set(data.uid,data);
function fetchRoute(uid){
 if(cache.has(uid))return Promise.resolve(cache.get(uid));
 if(inflight.has(uid))return inflight.get(uid);
 const pending=new Promise((resolve,reject)=>{
  const el=document.createElement('script');el.src='cases/'+uid+'.js';
  el.onload=()=>{el.remove();inflight.delete(uid);if(cache.has(uid))resolve(cache.get(uid));else reject(Error(uid))};
  el.onerror=()=>{el.remove();inflight.delete(uid);reject(Error(uid))};document.body.appendChild(el)
 });
 inflight.set(uid,pending);return pending
}
async function openCase(uid,m=0,step=null){
 if(!catalog.some(r=>r.uid===uid))return;
 stop();const req=++ticket;loading=uid;highlight(true);
 $('busy').hidden=false;$('busy').textContent=tr('载入地图…','Loading map…');
 try{
  const data=await fetchRoute(uid);if(req!==ticket)return;
  c=data;mode=m;f=limit(step??(m?0:c.events[0]?.a??c.releases[0]?.[1]??0),0,c.steps[mode]);
  loading='';initMap();header();render();highlight(true);$('busy').hidden=true
 }catch(err){
  if(req!==ticket)return;loading='';console.error(err);
  $('busy').textContent=tr('地图加载失败，点击重试','Unable to load map. Click to retry.');
  $('busy').onclick=()=>openCase(uid,m,step)
 }
}
function direct(){
 const [uid,m,step]=location.hash.slice(1).split('/');
 openCase(catalog.some(r=>r.uid===uid)?uid:catalog[0].uid,m==='base'?1:0,/^\d+$/.test(step)?+step:null)
}
$('list').onclick=e=>{const item=e.target.closest('[data-uid]');if(item){openCase(item.dataset.uid);document.body.classList.remove('open')}};
$('search').oninput=filter;
for(const id of ['expert','dataset','type','result'])$(id).onchange=filter;
$('clear').onclick=()=>{for(const id of ['expert','dataset','type','result'])$(id).value='all';$('search').value='';filter();highlight(true)};
$('menu').onclick=()=>document.body.classList.add('open');$('close').onclick=$('shade').onclick=()=>document.body.classList.remove('open');
$('about').onclick=()=>{stop();$('note').showModal()};$('done').onclick=()=>$('note').close();
$('en').onclick=()=>{lang=1;translate()};$('zh').onclick=()=>{lang=0;translate()};
$('prev').onclick=()=>browse(-1);$('next').onclick=()=>browse(1);
$('play').onclick=play;$('back').onclick=()=>jump(f-1);$('forward').onclick=()=>jump(f+1);
$('seek').oninput=e=>jump(+e.target.value);
$('speed').onchange=()=>{if(timer){stop();play()}};
$('native').onclick=()=>jump(f,1);$('v3b').onclick=()=>jump(f,0);
$('events').onclick=e=>{const item=e.target.closest('[data-j],[data-edge]');if(!item)return;if(item.dataset.edge)jump(item.dataset.edge==='end'?c.steps[mode]:0);else jump(+item.dataset.j,0)};
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){document.body.classList.remove('open');$('options').hidden=true;return}
 if(e.altKey||e.ctrlKey||e.metaKey||$('note').open||e.target.matches('input,select,textarea')||document.body.classList.contains('open'))return;
 const action={' ':play,ArrowLeft:()=>jump(f-1),ArrowRight:()=>jump(f+1),ArrowUp:()=>browse(-1),ArrowDown:()=>browse(1)}[e.key];
 if(action){e.preventDefault();action()}
});
if(location.protocol==='file:')$('download').hidden=true;
window.addEventListener('hashchange',direct);
translate();direct();
