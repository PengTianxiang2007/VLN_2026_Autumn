const icons={
 globe:'<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4.4" ry="9.5"/><path d="M3 12h18"/>',
 play:'<path d="m5 3 15 9-15 9z" fill="currentColor"/>',
 pause:'<path d="M8 4v16m8-16v16" stroke-width="4"/>',
 compass:'<circle cx="12" cy="12" r="9.4"/><path d="m16 8-2.7 5.3L8 16l2.7-5.3z"/>',
 scan:'<path d="M3 8V5q0-2 2-2h3M16 3h3q2 0 2 2v3M3 16v3q0 2 2 2h3m8 0h3q2 0 2-2v-3M3 12h18"/><circle cx="12" cy="12" r="4"/>',
 route:'<circle cx="5" cy="18" r="2.4"/><circle cx="19" cy="6" r="2.4"/><path d="M7.5 18H16a3 3 0 0 0 0-6H8a3 3 0 0 1 0-6h4l-2.4-2.5M12 6 9.6 8.5"/>',
 pass:'<path d="M3 7h17l-4-4m4 4-4 4M21 17H4l4-4m-4 4 4 4"/>',
 repeat:'<path d="M3 11a9 9 0 0 1 15.6-5.3L21 8M21 3v5h-5m5 5a9 9 0 0 1-15.6 5.3L3 16m0 5v-5h5"/>',
 layers:'<path d="m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5"/>',
 reset:'<path d="M3 3v6h6M3 9a9 9 0 1 1 .8 8"/>',
 camera:'<rect x="2" y="5.5" width="14" height="13" rx="2.5"/><path d="m16 10 6-3v10l-6-3Z"/>',
 maximize:'<path d="M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5"/>',
 left:'<path d="m15 6-6 6 6 6"/>',right:'<path d="m9 6 6 6-6 6"/>',
 close:'<path d="m6 6 12 12M6 18 18 6"/>',
 notes:'<path d="M5 3h14v18H5zM9 8h6M9 12h6m-6 4h3"/>',
 cards:'<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M6 4h12M7 11h9m-9 4h5"/>',
 skills:'<path d="m8 7-5 5 5 5m8-10 5 5-5 5M14 4l-4 16"/>',
 lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v3"/>'
};
const icon=name=>'<svg class="icon" aria-hidden="true" viewBox="0 0 24 24">'+icons[name]+'</svg>';
const texts={
 reviewBadge:['成功 · W4 → W5','Success · W4 → W5'],
 nav1:['运行机制','How it works'],nav2:['跨轮记忆','Memory'],nav3:['实验结果','Results'],
 headline:['<em>RSI</em> 如何让机器人学会纠错？','How does <em>RSI</em> improve navigation?'],
 lead:['RSI v2 在机器人偏航时让外部模型接管。每轮用任务成败更新经验库，模型权重保持不变。','In RSI v2, an agent corrects wrong turns. Each round updates its memory from task outcomes. Model weights stay fixed.'],
 case:['任务 70　/　第 5 轮','Episode 70　/　Round 5'],camera:['第一视角','Front view'],
 normal:['自主导航','Navigation'],off:['偏航区间','Deviation'],correct:['接管纠错','Recovery'],
 schematic:['实测轨迹 · 布局示意','Recorded path · Schematic layout'],
 memTitle:['跨轮记忆是什么？','What is cross-round memory?'],
 memLead:['记忆是存放在模型外部的一组文件。W0 是初始版本，只有基础说明。第 5 轮结束后，Astra 把旧版 W4 更新为 W5，供第 6 轮使用。','Memory is a collection of files outside the model. W0 contains only basic instructions. After round 5, Astra updates W4 to W5 for use in round 6.'],
 memEnd:['交还控制权时，ASENA 只收到 Sol 改写的剩余指令。案例卡和脚本留在接管端，ASENA 的权重不变。','When control returns to ASENA, it receives only the remaining instruction rewritten by Sol. The cards and scripts stay with the recovery agent. ASENA’s weights stay fixed.'],
 boundary:['复盘能看指令、前视画面、动作和监督记录。唯一的评分反馈是整条任务成功或失败，目标位置、参考路线和 SPL 均不可见。','Astra sees instructions, front views, actions and supervision records. Its only score feedback is success or failure for the whole episode. Goal coordinates, reference paths and SPL remain hidden.'],
 resultTitle:['六轮下来，导航有什么变化？','What changed over six rounds?'],
 resultLead:['OpenNav100 同一批 100 个任务，每轮从原始起点出发。选择轮次，查看成功率和路径效率。','The same 100 OpenNav100 tasks restart from their original poses. Select a round to see success and path efficiency.'],
 sr:['任务成功率','Success rate'],ref:['ASENA 原版 76%','ASENA baseline 76%'],
 limit:['固定种子 100，首轮混用两套 Sol 配置。平均 SPL 计入失败任务。结果仅反映同批任务的跨轮学习，尚未验证新任务上的泛化。','All rounds used seed 100 and the same 100 tasks. Round 1 mixed two Sol configurations. Mean SPL includes failures. The results measure learning on these tasks. Transfer to new tasks remains untested.'],
 top:['回到演示','Back to demo'],play:['播放演示','Play demo'],pause:['暂停演示','Pause'],replay:['重新播放','Replay'],
 prev:['上一步','Previous step'],next:['下一步','Next step'],close:['关闭','Close'],reset:['回到第一步','Reset demonstration'],enlarge:['查看完整画面','View full frame'],
 steps:['导航与复盘流程','Navigation and review stages'],group:['三类记忆','Memory types'],
 role:['自主导航','Navigate'],alert:['偏航检测','Detect'],fix:['接管纠错','Correct'],give:['交还控制','Hand back'],review:['跨轮复盘','Review'],
 start:['起点','Start'],alarm:['报警','Alert'],handoff:['交还','Handback'],end:['停点','Stop'],
 first:['任务原始指令','Original instruction'],last:['交还给 ASENA 的剩余指令','Remaining instruction for ASENA'],
 firstText:['穿过客厅，走过右边的门，穿过起居室，再穿过餐厅，前往室外门厅。走到室外之前停下。',data.original],
 lastText:['略向左走，沿浅色岛台与深色吧台之间的黄色长地毯前行，穿过拱门。穿过餐厅，在小桌旁左转，前往室外门厅。刚经过敞开的门后，在有顶棚的花纹地砖上停下，不要走到对面的地垫。走到室外之前停下。',data.handoff],
 info1:['机器人从原始位置和朝向出发。ASENA 只接收前视 RGB 图像和任务指令。首段最多 500 步。','The robot starts at its original position and heading. ASENA sees only the front RGB images and the instruction. The first leg allows up to 500 steps.'],
 info2:['Qwen 每 6 帧最多选出一个原始候选，去重后保留有效节点。它在相邻节点间均匀采样最多 8 帧，检查指令进度。本次判定第 58 至 66 帧偏航，机器人在第 76 帧交出控制权。','Qwen selects at most one candidate per six frames and removes duplicates. It samples up to eight views between retained checkpoints to assess progress. It flagged frames 58–66. The robot yielded control at frame 76.'],
 info3:['Sol 比对实时画面和历史帧，判断是否需要移动。误报可以零步交还。本例中，Sol 先向左转了 12 次，再走回岔口，确认左边是浅色岛台、右边是深色吧台。前进与转向合计 28 步。','Sol compares current and past views. On a false alarm it can hand back immediately. Here it turned left 12 times, retraced to the junction and confirmed a pale island on the left and a dark bar on the right. It used 28 moves, including turns.'],
 info4:['交还时，ASENA 清空历史画面和动作队列，从当前位置继续。Qwen 继续监督。第一次报警后，所有导航和纠错共用 300 次移动，每个任务最多接管 3 次。','ASENA clears its visual history and action queue, then continues from the current pose under Qwen supervision. After the first alert, all navigation and recovery share 300 moves. Each episode allows up to three interventions.'],
 info5:['Astra 等全轮 100 个任务完成后，读取每条任务的成功或失败标签以及实际经历。第 5 轮的记录和 W4 一起生成 W5。第 6 轮仍从原始起点开始，Sol 接管时才读到这份经验。','After all 100 episodes finish, Astra reviews the observed experience and one success or failure label per episode. The round 5 records and W4 produce W5. Round 6 starts from the original pose. Sol gets W5 when it takes control.'],
 before:['第 58 帧 · 上一有效节点','Frame 58 · Last checkpoint'],after:['第 66 帧 · 判定偏航','Frame 66 · Off route'],
 turned:['第 76 帧 · 拱顶走廊','Frame 76 · Vaulted hall'],back:['第 104 帧 · 黄色长地毯','Frame 104 · Yellow runner']
};
const stages=[
 ['compass','role','ASENA-VLN-4B',12,['按指令穿过客厅','Through the living room'],['ASENA 根据前方画面和任务指令行动。它要穿过客厅和餐厅，在走到室外之前停下。','ASENA follows the instruction using front views. It must cross the living and dining rooms and stop before going outside.'],['查看原始指令','View instruction']],
 ['scan','alert','Qwen 27B',76,['发现走错的路口','A wrong turn'],['Qwen 对照指令检查沿途画面，发现机器人拐进了拱顶走廊。它发出偏航报警，请求外部模型核查。','Qwen checks the views against the instruction. It flags a turn into a vaulted hall and asks for a review.'],['对比判断画面','Compare views']],
 ['route','fix','Sol 6.2',104,['掉头，找回黄色长地毯','Back to the yellow runner'],['Sol 读取 W4 的经验，核对路口后实际掉头走回。它用了 28 步，重新进入岛台与吧台之间的通道。','Sol checks W4 against the live scene, turns around and retraces its path. In 28 moves it enters the aisle between the island and the bar.'],['对比纠错前后','See the correction']],
 ['pass','give','ASENA-VLN-4B',136,['从正确通道继续走','Back on course'],['Sol 把剩余路线写成新指令交还给 ASENA。ASENA 清空旧的视觉历史，从当前位置穿过餐厅，停在有顶棚的门厅。','Sol hands ASENA a new instruction for the remaining route. ASENA resets its visual history, crosses the dining room and stops in the covered foyer.'],['查看交还指令','View handback']],
 ['repeat','review','Astra 6.3',136,['把这次纠错写入 W5','Save the lesson in W5'],['任务成功。Astra 在整轮结束后复盘，记下了地标和停止条件。第 6 轮接管时，Sol 会读到这张更新后的案例卡。','Success. After the round, Astra records the landmarks and stopping cues. Sol gets the revised case card when it takes over in round 6.'],['查看跨轮记忆','Explore memory']]
];
const cycle=[
 ['notes',['第 5 轮 · 收集经历','Round 5 · Collect'],['100 个任务各有一个成败标签，保留实际画面、动作和交还指令。','Keep the views, actions and handbacks, plus one outcome for each of 100 tasks.']],
 ['repeat',['轮末 · Astra 复盘','Astra · Review'],['对照成功和失败的经历，修改笔记、案例卡和技能，保存为 W5。','Compare successes and failures, revise notes, case cards and skills, then save W5.']],
 ['route',['第 6 轮 · Sol 接管','Round 6 · Recover'],['从原始起点重跑。只有触发接管后，Sol 才使用 W5 核对现场、决定动作。','Restart at the original pose. Sol consults W5 only after an alert triggers a takeover.']]
];
const memories=[
 ['notes',['通用笔记','Shared notes'],'Notes','notes/shared.md',
 ['所有任务共用的文字规则。接管时，系统自动把这份笔记放进 Sol 的提示词。','Written guidance shared across tasks. The system includes these notes in Sol’s prompt at takeover.'],
 ['帮助 Sol 判断报警是否可信，减少不必要的移动。','Help Sol check whether an alert is justified and avoid unnecessary moves.'],
 ['先核对来路，再决定是否掉头','Check the approach before turning back'],
 ['W5 提醒 Sol 先确认刚刚经过的地标。第 6 轮第 77 帧，Sol 调出两张历史画面和当前画面，核对后才开始转身。','W5 advises checking the last landmark passed. At frame 77 of round 6, Sol retrieved two earlier views and the current view before turning.'],77],
 ['cards',['案例卡','Case cards'],'Cases','cases/episode-70.md',
 ['按任务编号保存的文字记录，分为成功经历、失败经历和下次要验证的猜想。','A record for one task ID, with a success, a failure and a hypothesis to test next time.'],
 ['重跑同一任务时，Sol 自动读到这张卡，能避开上次犯过的具体错误。','When the same task recurs, Sol receives its card to help avoid repeating a specific mistake.'],
 ['门厅里，应该在哪儿停？','Where should the robot stop?'],
 ['第 2 轮越过地垫，误入另一间餐厅。第 5 轮停在有顶棚的花纹地砖上，任务成功。第 6 轮，Sol 在交还指令里明确要求在对面地垫前停下。','In round 2 the robot crossed the mat into another dining room. In round 5 it succeeded on covered patterned tile. In round 6 Sol explicitly told ASENA to stop before the opposite mat.'],137],
 ['skills',['可执行技能','Executable skills'],'Skills','skills/gap_probe.js',
 ['把一小段操作写成可调用的 JavaScript 脚本。系统最多推荐 3 个技能，由 Sol 决定是否调用。','A JavaScript function for a short operation. The system suggests up to three skills. Sol chooses whether to run them.'],
 ['把检查、移动、再观察组合起来，每次按现场情况执行。','Combine checks, movement and observation into a repeatable operation guided by the current view.'],
 ['先走三步，再看画面','Take three steps and look again'],
 ['第 6 轮第 89 帧，Sol 确认前方通畅，调用 gap_probe.js。脚本前进 3 步，返回第 89 和 92 帧的画面，供 Sol 比较。','At frame 89 of round 6, Sol confirmed a clear path and called gap_probe.js. It advanced three steps and returned views from frames 89 and 92 for comparison.'],92]
];
function drawMemory(){
 $('#cycle').innerHTML=cycle.map(([ico,title,body])=>'<div><strong>'+icon(ico)+title[lang]+'</strong><p>'+body[lang]+'</p></div>').join('');
 $('#memList').innerHTML=memories.map(([ico,title,en,path,what,use,example,copy,f],i)=>
  '<article class="panel"><div class="memHead">'+icon(ico)+'<h3>'+title[lang]+'</h3>'+(lang?'':'<small>'+en+'</small>')+'</div><code>'+path+'</code><p><b>'+(lang?'What it is':'是什么')+'</b>'+what[lang]+'</p><p><b>'+(lang?'How it helps':'有什么用')+'</b>'+use[lang]+'</p><div class="sample"><img src="'+data.views[f]+'" alt="'+(lang?'Round 6, frame ':'第 6 轮，第 ')+f+(lang?'':' 帧')+'"><span>'+(lang?'Episode 70 · Round 6':'任务 70 · 第 6 轮')+' · F'+f+'</span></div><h4>'+example[lang]+'</h4><p>'+copy[lang]+'</p></article>').join('');
}
let lang=0,index=0,round=5,playing=false,timer=0,shot=12;
const t=k=>texts[k][lang];
const buttons=(sel,fn)=>document.querySelectorAll(sel).forEach((el,i)=>el.onclick=()=>fn(i));
function translate(){
  document.documentElement.lang=lang?'en':'zh-CN';
  document.title=(lang?'RSI navigation recovery':'RSI 导航纠错机制')+' · VLN Lab';
  document.querySelectorAll('[data-k]').forEach(el=>el.innerHTML=t(el.dataset.k));
  for (const key of ['reset','next','prev','close']){
    $('#'+key).title=t(key);$('#'+key).setAttribute('aria-label',t(key))
  }
  $('#camera').setAttribute('aria-label',t('enlarge'));
  $('#zh').setAttribute('aria-pressed',!lang);$('#en').setAttribute('aria-pressed',!!lang);
  $('#steps').setAttribute('aria-label',t('steps'));
  $('#steps').innerHTML=stages.map(([ico,name,agent],i)=>(i?'<div class="connector"></div>':'')+'<button><span class="stepIcon">'+icon(ico)+'</span><span>'+t(name)+'<small>'+agent+'</small></span></button>').join('');
  buttons('#steps button',select);
  $('#labels').innerHTML=[[0,'start',B,0,-45,-14],[76,'alarm',O,1,19,-20],[104,'handoff',G,2,60,19],[136,'end',B,3,38,54]].map(([i,k,c,n,dx,dy])=>{
    const [x,y]=at(i);
    return '<button class="mapPin" style="--pin:'+c+';left:'+((x+dx)/7.2)+'%;top:'+((y+dy)/4.3)+'%">'+t(k)+'</button>'
  }).join('');
  buttons('.mapPin',i=>select(i,i===0?0:stages[i][3]));
  drawMemory();
  const y=v=>120-(v-76)*8, points=data.rounds.map((s,i)=>(i*100+50)+','+y(s.successes)).join(' ');
  $('#chart').innerHTML='<svg aria-hidden="true" viewBox="0 0 600 164" preserveAspectRatio="none"><defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#3960ec" stop-opacity=".14"/><stop offset="1" stop-color="#3960ec" stop-opacity=".015"/></linearGradient></defs><polygon points="50,134 '+points+' 550,134" fill="url(#area)"/><path d="M0 120H600" stroke="#97a8c6" stroke-dasharray="6 4" stroke-width="1.5"/><polyline points="'+points+'" fill="none" stroke="#365ced" stroke-width="3" stroke-linejoin="round"/></svg>'+data.rounds.map((s,i)=>'<button style="--y:'+y(s.successes)+'px" aria-label="R'+(i+1)+' · '+s.successes+'%"><span>'+s.successes+'%</span><i></i>R'+(i+1)+'</button>').join('');
  buttons('#chart button',chooseRound);
  chooseRound(round);setStage(index);showFrame(shot);playButton();alignLabels()
}
function press(sel,i){document.querySelectorAll(sel).forEach((el,n)=>el.setAttribute('aria-pressed',i===n))}
function chooseRound(i){
  round=i;press('#chart button',i);
  const s=data.rounds[i],base=data.baseline;
  $('#round').textContent='ASENA + Sol　/　R'+(i+1)+' · W'+i;
  $('#score').innerHTML=s.successes+'%<small>'+s.successes+' / 100 '+(lang?'successes':'成功')+'</small>';
  $('#spl').textContent=(lang?'Mean SPL ':'平均 SPL ')+s.mean_spl.toFixed(4);
  $('#baseline').textContent=(lang?'ASENA baseline':'ASENA 原版')+'　'+base.successes+'/100 (76%) · SPL '+base.mean_spl.toFixed(4)
}
function setStage(i){
  index=i;$('#reviewBadge').hidden=i!==4;
  press('#steps button',i);
  document.querySelectorAll('.connector').forEach((c,j)=>c.classList.toggle('done',j<i));
  document.querySelectorAll('.mapPin').forEach((c,j)=>c.classList.toggle('active',j===i));
  const s=stages[i];
  $('#who').textContent=s[2]+'   /   '+t(s[1]);
  $('#who').style.color=i===1?'#bd4c19':i===2?'#007961':B;
  $('#what').textContent=s[4][lang];$('#why').textContent=s[5][lang];
  $('#detail').innerHTML=icon(['notes','scan','route','notes','layers'][i])+s[6][lang];
  $('#prev').disabled=i===0;$('#next').disabled=i===4;
  $('#counter').textContent=(i+1)+' / 5'
}
function showFrame(i){
  shot=i;$('#frame').textContent='F'+String(i).padStart(3,'0');
  $('#photo').src=data.shots[i];$('#photo').alt=(lang?'Episode 70, frame ':'任务 70，第 ')+i+(lang?'':' 帧');
  move(i);
}
function select(i,frame){
  stop();paused=null;setStage(i);showFrame(frame??stages[i][3]);playButton()
}
function playButton(){
  const key=playing?'pause':index===4?'replay':'play';
  $('#play').innerHTML=icon(playing?'pause':'play')+t(key);
  $('#play').setAttribute('aria-pressed',playing)
}
function stop(){
  playing=false;clearTimeout(timer);playButton()
}
const sequence=[[0,5,12,21,28,41,51,58],[58,62,66,71,76],[76,82,88,94,99,104],[104,110,116,121,126,131,136],[136]];
let paused=null;
function run(i,k){
  playing=true;if(index!==i)setStage(i);playButton();
  const frame=sequence[i][k];showFrame(frame);
  const last=k===sequence[i].length-1;
  paused=last?[i+1,0]:[i,k+1];
  if(i<4){
    const next=sequence[paused[0]][paused[1]];
    const preload=new Image();preload.src=data.shots[next];
    timer=setTimeout(()=>run(...paused),last?2200:700)
  } else{stop();paused=null}
}
function modal(photo){
  stop();
  $('#dialogTitle').textContent=photo?$('#photo').alt:stages[index][6][lang];
  const pair=(a,b,k1,k2)=>'<div class="compare">'+[[a,k1],[b,k2]].map(([f,k])=>'<figure><img alt="" src="'+data.shots[f]+'"><figcaption>'+t(k)+'</figcaption></figure>').join('')+'</div>';
  const quote=(label,value)=>'<h3>'+t(label)+'</h3><p>'+t(value)+'</p>';
  const content=photo?'<img src="'+data.shots[shot]+'" alt="'+$('#photo').alt+'">':
    [quote('first','firstText'),pair(58,66,'before','after'),pair(76,104,'turned','back'),quote('last','lastText'),''][index]+'<p style="margin-top:14px">'+t('info'+(index+1))+'</p>';
  $('#dialogBody').innerHTML=content;$('#more').showModal();
}
document.querySelectorAll('[data-ico]').forEach(el=>el.innerHTML=icon(el.dataset.ico));
const mobile=matchMedia('(max-width:760px)');
function placePlay(){(mobile.matches?$('.board'):$('.intro')).append($('#play'))}
placePlay();mobile.addEventListener('change',placePlay);
buildMap();translate();
new ResizeObserver(alignLabels).observe($('#map'));
$('#en').onclick=()=>{lang=1;translate()};
$('#zh').onclick=()=>{lang=0;translate()};
$('#play').onclick=()=>{
  if(playing){stop();return}
  if(paused&&paused[0]<=4&&sequence[paused[0]][paused[1]]!==undefined){run(...paused);return}
  run(index===4?0:index,0)
};
$('#reset').onclick=()=>select(0,0);
$('#prev').onclick=()=>select(index-1);
$('#next').onclick=()=>select(index+1);
$('#detail').onclick=()=>{
  if(index!==4)return modal(false);
  stop();$('#memory').scrollIntoView()
};
$('#camera').onclick=()=>modal(true);
$('#close').onclick=()=>$('#more').close();
$('#more').onclick=e=>{if(e.target===$('#more'))$('#more').close()};

document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
document.querySelectorAll('nav a').forEach(a=>a.onclick=()=>stop());
const updateNav=()=>{
 const nearEnd=scrollY+innerHeight>=document.documentElement.scrollHeight-30;
 const n=nearEnd?2:$('#memory').getBoundingClientRect().top<=innerHeight*.42?1:0;
 document.querySelectorAll('nav a').forEach((a,i)=>a.classList.toggle('chosen',i===n))
};
addEventListener('scroll',updateNav,{passive:true});updateNav();
