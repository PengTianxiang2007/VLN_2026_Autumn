'use strict';
const {cases,chunk}=window.REPLAY;
let c,lang=0,mode=0,f=0,frames=[0,0],playing=false,timer,sequence=0,lastSelected=-1,hashTimer;
const tr=(zh,en)=>lang?en:zh, nameOf=i=>i?tr('原版','Baseline'):'T2';
const esc=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const outcome=c=>c.outcome[0]?c.outcome[1]?'pass':'rescue':c.outcome[1]?'harm':'fail';
const outcomeText=k=>({pass:tr('保持成功','Both passed'),fail:tr('仍失败','Both failed'),rescue:tr('救回','Rescued'),harm:tr('误伤','Lost')})[k];
const pill=c=>'<span class="pill '+outcome(c)+'">'+outcomeText(outcome(c))+'</span>';
const score=(r,i)=>nameOf(i)+' '+(r.outcome[i]?tr('成功','✓'):tr('失败','×'));
const casesSorted=[...cases].sort((a,b)=>(b.id==='308')-(a.id==='308')||!!b.motion-!!a.motion||b.outcome[0]-a.outcome[0]||+a.id- +b.id);
function listing(){
 const query=$('search').value.replace('#','').trim(),type=$('type').value,res=$('result').value;
 const rows=casesSorted.filter(r=>r.id.includes(query)&&(!type||(type==='EC')===!!r.motion)&&(!res||res===outcome(r)));
 $('total').textContent=rows.length+' / '+cases.length;
 $('list').innerHTML=rows.map(r=>'<button class="item '+(r===c?'on':'')+'" data-id="'+r.id+'"><div><b>#'+r.id+'</b>'+pill(r)+'</div><div><small>'+score(r,1)+' → '+score(r,0)+'</small><small class="'+(r.motion?'hot':'')+'">'+(r.motion?tr('纠偏 ','Move ')+r.motion:tr('改写 ×','Edit ×')+r.events.length)+'</small></div></button>').join('')||'<center>'+tr('没有符合条件的案例','No matching cases')+'</center>'
}
function translate(){
 document.documentElement.lang=lang?'en':'zh-CN';
 document.title='StreamVLN T2 · '+tr('接管回放','Recovery replay');
 document.querySelectorAll('[data-t]').forEach(el=>el.textContent=el.dataset.t.split('|')[lang]);
 $('zh').className=lang?'':'on';$('en').className=lang?'on':'';
 $('search').placeholder=tr('搜索任务编号','Search episode ID');
 for(const [id,opts] of [['type',[['',tr('全部方式','All modes')],['EC',tr('物理纠偏','Physical')+' 9'],['C',tr('仅改写','Edit only')+' 27']]],['result',[['',tr('全部结果','All results')],...['rescue','harm','pass','fail'].map(k=>[k,outcomeText(k)+' '+cases.filter(x=>outcome(x)===k).length])]]]){
  const val=$(id).value;$(id).innerHTML=opts.map(([key,label])=>'<option value="'+key+'">'+label+'</option>').join('');$(id).value=val;
 }
 for(const [id,zh,en] of [['seek','拖动逐帧查看','Seek to frame'],['start','回到起点','Start'],['end','最后一帧','End'],['prev','上一帧','Previous frame'],['next','下一帧','Next frame'],['type','接管方式','Recovery mode'],['result','配对结果','Outcome']]){$(id).title=tr(zh,en);$(id).setAttribute('aria-label',tr(zh,en))}
 listing();refresh()
}
const cache=new Map(),inflight=new Map();let requestTimer,prefetchTimer;
window.framePack=(key,ar)=>{cache.set(key,ar);if(cache.size>52)cache.delete(cache.keys().next().value)};
function loadBlock(key){
 if(cache.has(key)){const a=cache.get(key);cache.delete(key);cache.set(key,a);return Promise.resolve(a)}
 if(!inflight.has(key)){
  const p=new Promise((ok,bad)=>{
   const tag=document.createElement('script');tag.src='frames/'+key+'.js';tag.async=true;
   tag.onerror=tag.onload=()=>{tag.remove();inflight.delete(key);cache.has(key)?ok(cache.get(key)):bad(new Error(key))};
   document.head.append(tag)
  });inflight.set(key,p)
 }
 return inflight.get(key)
}
function block(i){return c.id+'-'+Math.floor(c.media[mode][i]/chunk)}
function photo(sliding=false){
 const seq=++sequence,key=block(f),offset=c.media[mode][f]%chunk,id=c.id+'/'+mode+'/'+f;
 clearTimeout(requestTimer);clearTimeout(prefetchTimer);
 $('loading').textContent=tr('载入画面','Loading')+' · F'+f;
 $('loading').hidden=cache.has(key);$('loading').onclick=null;
 async function render(){
  try{
   const images=await loadBlock(key);if(seq!==sequence)return;
   const img=new Image();img.src='data:image/webp;base64,'+images[offset];await img.decode();if(seq!==sequence)return;
   $('rgb').src=img.src;$('rgb').dataset.frame=id;$('loading').hidden=true;
   prefetchTimer=setTimeout(()=>{
    const end=c.steps[mode];for(const n of new Set([Math.min(f+6,end),Math.min(f+13,end),Math.max(0,f-5)]))if(inflight.size<4)loadBlock(block(n)).catch(()=>{})
   },sliding?170:25);
   if(playing){if(f>=c.steps[mode])pause();else timer=setTimeout(()=>{if(seq===sequence&&playing)seek(f+1)},1000/+$('speed').value)}
  }catch(err){
   if(seq!==sequence)return;pause();$('loading').hidden=false;$('loading').textContent=tr('画面载入失败，点击重试','Frame unavailable · Click to retry');$('loading').onclick=()=>photo()
  }
 }
 if(!cache.has(key)&&sliding)requestTimer=setTimeout(render,34);else render()
}
const act=letter=>({S:tr('初始观测','Initial view'),F:tr('前进','Forward'),L:tr('左转','Left'),R:tr('右转','Right'),X:tr('停止','Stop')})[letter];
function actions(s){
 return (s.match(/(.)\1*/g)||[]).map(a=>act(a[0])+(a.length>1?' ×'+a.length:'')).join(' → ')
}
function goButton(n,label){return '<button data-frame="'+n+'">'+label+' F'+n+'</button>'}
const desc=e=>e.moves?tr('物理纠偏 + 改写','Move + edit'):tr('原地改写','Edit in place');
function detail(j){
 if(j===lastSelected)return;lastSelected=j;
 const e=c.events[j],d=lang?c.eng:c.zh;
 $('events').innerHTML='<b>'+tr('接管记录','Interventions')+'</b>'+c.events.map((r,k)=>'<button data-frame="'+r.a+'" class="'+r.kind+(j===k&&!mode?' on':'')+'">'+(k+1)+' · '+desc(r)+' &nbsp; F'+r.a+(r.moves?'–'+r.b:'')+'</button>').join('');
 if(mode){
  $('detail').innerHTML='<b>'+tr('原版 StreamVLN · 独立轨迹','Baseline StreamVLN · Independent run')+'</b><p>'+tr('两版共用相同的起点与任务，至首次接管 F','Both runs have the same start and instruction. Their observations and actions match through F')+c.events[0].a+tr(' 的观测和动作一致。之后两版各自计步。点击上方记录可返回 T2。','. Each run then has its own timeline. Select an event to return to T2.')+'</p>';return
 }
 const references=[...new Set([...e.support,...[...c.eng[e.id+'r'].matchAll(/frames? (\d+)(?: and (\d+))?/gi)].flatMap(r=>[r[1],r[2]].filter(Boolean).map(Number))])].filter(n=>n<=e.b);
 $('detail').innerHTML='<div class="row"><b>'+tr('第 '+(j+1)+' 次接管','Intervention '+(j+1))+'</b>'+goButton(e.span,tr('复核起点','Review from'))+goButton(e.a,e.moves?tr('接管','Take over'):tr('改写并交还','Edit & return'))+(e.moves?goButton(e.b,tr('交还','Hand back')):'')+'<span class="grow"></span><small>Codex · '+e.moves.length+tr(' 步',' steps')+'</small></div>'+
 '<p><b>'+tr('交还指令','Instruction at handback')+'</b>'+esc(d[e.id])+'</p><p class="reason"><b>'+tr('Codex 记录的理由','Recorded rationale')+'</b>'+esc(d[e.id+'r'])+'</p>'+
 '<div class="meta">'+tr('取消的动作','Discarded')+' &nbsp; '+actions(e.before)+(e.moves?'<br>Codex &nbsp; '+actions(e.moves):'')+'<br>'+tr('交还后专家的预览动作','Expert preview')+' &nbsp; '+actions(e.after)+'</div><div class="row meta">'+tr('相关画面','Related views')+references.map(n=>goButton(n,'')).join('')+'</div>'
}
function seek(n,sliding=false){
 clearTimeout(timer);
 const end=c.steps[mode];f=frames[mode]=limit(n,0,end);
 const p=c.map.tracks[mode][f],active=!mode&&c.events.find(e=>e.a<=f&&f<e.b),hand=!mode&&c.events.find(e=>e.b===f),node=!mode&&c.checks.find(r=>r[1]===f);
 $('timeline').style.setProperty('--pct',100*f/end+'%');$('seek').value=f;
 $('count').textContent='F'+f+' / '+end;$('prev').disabled=$('start').disabled=f===0;$('next').disabled=$('end').disabled=f===end;
 $('action').textContent=act(p[5])+(p[7]?tr(' · 遇阻',' · Contact'):'')+'　'+p[8].toFixed(2)+' m';
 $('dist').textContent=tr('距目标 ','To goal ')+p[4].toFixed(2)+' m';
 $('actor').textContent=p[6]?tr('Codex 执行','Codex action'):mode?tr('原版 StreamVLN','Baseline StreamVLN'):'StreamVLN';
 $('actor').className=p[6]?'hot':'';
 const label=f===end?(c.stop[mode]==='budget'?tr('预算耗尽','Step limit'):score(c,mode)):hand?(hand.moves?tr('交还专家','Handback'):tr('原地改写并交还','Edit & return')):active?(f===active.a?tr('物理接管','Takeover'):tr('纠偏中 ','Moving ')+(f-active.a)+'/'+active.moves.length):node?(node[2]?tr('评审报警','Alarm'):tr('通过评审','Review clear')):tr('专家导航','Expert');
 $('state').textContent=label;$('state').className=active?'hot':'';
 let j=0;c.events.forEach((e,i)=>{if(e.a<=f)j=i});detail(j);draw();photo(sliding);
 clearTimeout(hashTimer);hashTimer=setTimeout(()=>{try{history.replaceState(null,'','#'+c.id+'/'+(mode?'r2':'t2')+'/'+f)}catch{}},120)
}
function refresh(){
 const max=c.steps[mode];lastSelected=-1;
 $('episode').textContent=tr('任务 #','Episode #')+c.id;$('scene').textContent=c.scene;$('out').innerHTML=pill(c);
 $('original').textContent=(lang?c.eng:c.zh)[c.id];
 ['t2','native'].forEach((id,i)=>{$(id).className=mode===i?'on':'';$(id).textContent=score(c,i)+' · '+c.steps[i]+tr(' 步',' steps')});
 $('seek').max=max;$('max').textContent=max;
 $('marks').innerHTML=mode?'':c.checks.map(r=>'<i class="review '+(r[2]?'alarm':'')+'" style="left:'+100*r[1]/max+'%"></i>').join('')+c.events.map(e=>'<i class="'+e.kind+'" style="left:'+100*e.a/max+'%;width:'+100*(e.b-e.a)/max+'%"></i>').join('');
 $('hint').innerHTML=mode?tr('原版轨迹 · 拖动查看','Baseline · Drag to seek'):'<span style="color:#2374c4">▮ '+tr('原地改写','Edit')+'</span>　<span style="color:#b54805">▬ '+tr('物理纠偏','Correction')+'</span>　'+tr('拖动逐帧查看','Drag to seek');
 $('foot').textContent=tr('空格播放或暂停，方向键逐帧查看。点击地图编号定位接管，滚轮缩放，拖动平移。地图依据实际动作与导航网格离线重建，箭头表示当前朝向。虚线表示原版或当前版本的后续路线。评审刻度红色表示报警。编号对应 T2 的实际接管，空心橙点表示交还。距离和参考路径仅供离线分析。','Space plays or pauses. Use arrow keys to step, click a numbered intervention to seek, scroll to zoom, and drag to pan. Paths were reconstructed from executed actions on the navigation mesh. The arrow shows heading. Dashed lines show baseline or remaining steps. Red review ticks mark alarms. Numbers mark T2 interventions and hollow orange circles mark handbacks. Distances and the reference route are for offline analysis.');
 mapLabels();seek(frames[mode])
}
function pick(id,version=0,at){
 pause();c=cases.find(v=>v.id===id)||casesSorted[0];mode=version;
 const open=c.events.find(e=>e.moves)||c.events[0];frames=[open.a,c.events[0].a];
 if(Number.isInteger(at))frames[mode]=at;
 document.body.classList.remove('open');initMap();listing();refresh();window.scrollTo(0,0)
}
function jump(n,i=mode){pause();if(i!==mode){mode=i;frames[mode]=n;refresh()}else seek(n)}
function pause(){playing=false;clearTimeout(timer);$('play').textContent='▶';$('play').title=tr('播放','Play');$('play').setAttribute('aria-label',$('play').title)}
function play(){if(playing){pause();return}playing=true;$('play').textContent='Ⅱ';$('play').title=tr('暂停','Pause');$('play').setAttribute('aria-label',$('play').title);seek(f>=c.steps[mode]?0:f)}
$('play').onclick=play;$('start').onclick=()=>jump(0);$('end').onclick=()=>jump(c.steps[mode]);$('prev').onclick=()=>jump(f-1);$('next').onclick=()=>jump(f+1);
$('t2').onclick=()=>jump(frames[0],0);$('native').onclick=()=>jump(frames[1],1);
$('zh').onclick=()=>{lang=0;pause();translate()};$('en').onclick=()=>{lang=1;pause();translate()};
$('menu').onclick=()=>document.body.classList.toggle('open');$('close').onclick=$('shade').onclick=()=>document.body.classList.remove('open');
$('result').onchange=$('type').onchange=$('search').oninput=listing;
$('list').onclick=e=>{const item=e.target.closest('[data-id]');if(item)pick(item.dataset.id)};
$('events').onclick=$('detail').onclick=e=>{const el=e.target.closest('[data-frame]');if(el){jump(+el.dataset.frame,0);if($('photo').getBoundingClientRect().top<0)document.querySelector('.stage').scrollIntoView({block:'center'})}};
$('seek').oninput=e=>{pause();seek(+e.target.value,true)};
$('seek').onchange=e=>jump(+e.target.value);
$('seek').onpointermove=e=>{let x=limit((e.offsetX-9)/(e.target.clientWidth-18),0,1);$('hover').hidden=false;$('hover').style.left=limit(x*100,4,96)+'%';$('hover').textContent='F'+Math.round(x*c.steps[mode])};
$('seek').onpointerleave=$('seek').onpointercancel=$('seek').onpointerup=()=>$('hover').hidden=true;
window.onkeydown=e=>{
 if(e.key==='Escape'){$('options').hidden=true;document.body.classList.remove('open');return}
 if(e.target.matches('input:not([type=range]), select,textarea')||e.ctrlKey||e.altKey||e.metaKey)return;
 if(e.code==='Space'){e.preventDefault();play()}
 if(['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();jump(f+(e.key==='ArrowRight'?1:-1)*(e.shiftKey?10:1))}
};
$('download').hidden=location.protocol==='file:';
function fromHash(){const [id,v,frame]=location.hash.slice(1).split('/');pick(id,v==='r2'?1:0,Number(frame))}
fromHash();translate();window.onhashchange=fromHash;new ResizeObserver(draw).observe(canvas);
