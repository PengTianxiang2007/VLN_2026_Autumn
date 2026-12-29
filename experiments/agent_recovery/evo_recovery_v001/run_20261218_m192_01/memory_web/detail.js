function openDialog(name,id){
 dialogState={name,id};renderDialog();$('dialog').scrollTop=0;
 if(!$('dialog').open)$('dialog').showModal()
}
function closeDialog(){dialogState=null;if($('dialog').open)$('dialog').close()}
const issueName=k=>({
 all:X('全部','All'),tn:X('成功未报','Success · quiet'),fp:X('成功报警','Success · alarm'),tp:X('失败报警','Failure · alarm'),fn:X('失败漏报','Failure · quiet'),stop:X('停止判断不符','STOP mismatch')
})[k];
const matches=(a,k)=>k==='all'||kind(a)===k||k==='stop'&&(a.rows.at(-1).verdict==='ok')!==a.success;
function caseList(){
 let s='';
 cases.forEach((a,i)=>{
  if(!matches(a,drawerFilter)||!(expertFilter==='all'||a.expert===expertFilter)||!a.id.includes(search.trim().replace('#','')))return;
  const reviewCount=Object.keys(labels).filter(k=>k.startsWith(a.key+'|')).length;
  s+=btn('case:'+i,`<span class="no">${String(i+1).padStart(2,'0')}</span><span class="grow">
  <span class="spread"><b>${a.expert} #${a.id}</b><span class="small ${reviewCount?'marked':'muted'}">${reviewCount?I('mark',13)+' '+reviewCount+' · ':''}${last(a)} ${X('步','steps')}</span></span>
  <span class="sub">${a.issue[+en]} · ${records(a,last(a)).length} ${X('处岔口','forks')}</span>
  <span class="meta">${tag(a.success?X('成功','Success'):X('失败','Failure'),a.success?'good':'bad')}${tag(a.first===null?X('未报警','No alarm'):X('首报 ','Alarm ')+'F'+a.first,a.first==null?'quiet':a.success?'warn':'bad')}${matches(a,'stop')?'<small class="muted">'+X('停止不符','STOP mismatch')+'</small>':''}</span>
  </span>`,i===ix?'active':'')
 });return s||`<p class="empty">${X('未找到匹配案例。','No matching cases.')}</p>`
}
function drawer(){
 const keys=['all','tn','fp','tp','fn','stop'];
 return `<p>${X('ASENA、StreamVLN 各 10 条，来自 20 个不同任务。每条从建议核对帧打开。','10 ASENA and 10 StreamVLN runs from 20 different tasks. Each opens at a suggested review frame.')}</p>
 <div class="filters">${keys.map(k=>btn('filter:'+k,issueName(k)+' '+cases.filter(a=>matches(a,k)).length,'btn'+(drawerFilter===k?' selected':''))).join('')}</div>
 <div class="filters">${['all','ASENA','StreamVLN'].map(k=>btn('expert:'+k,k==='all'?X('两位专家','Both experts'):k,'btn'+(expertFilter===k?' selected':''))).join('')}
 <input type="search" id="find" autocomplete="off" inputmode="numeric" aria-label="ID" value="${esc(search)}" placeholder="${X('查找任务编号','Task ID')}"></div>
 <div class="cases" id="caseGrid">${caseList()}</div>`
}
const ratio=(n,d)=>d?n+'/'+d+' · '+(100*n/d).toFixed(1)+'%':'—';
const metric=(title,b,foot)=>`<div><span>${title}</span><b>${b}</b><small class="sub">${foot}</small></div>`;
function stats(){
 const all=DATA.totals, [N,spl,failed,won]=all[2];
 const rr=cases.flatMap(a=>a.rows),fs=cases.flatMap(a=>records(a,last(a))),sum=ns=>ns.reduce((a,b)=>a+b,0);
 return `<h3>OpenNav-100 · ${X('完整 200 条纯监督轨迹','All 200 passive runs')}</h3>
 <p>${X('同一批 100 个任务，每个专家各跑一次。每条至少一次报警就记为报警。','Both experts ran the same 100 tasks. Each trajectory counts once if any alarm fired.')}</p>
 <div class="statcards">${metric(X('失败检出率','Failure detection'),'73.3%',X('55 / 75 条失败轨迹报警','55 of 75 failures flagged'))}${metric(X('成功报警率','Alarms on successes'),'18.4%',X('23 / 125 条成功轨迹报警','23 of 125 successes flagged'))}${metric(X('专家原始成功率','Expert success'),'62.5%','125 / 200 · SPL '+spl.toFixed(3))}</div>
 <div class="tablewrap"><table><thead><tr>${[X('专家','Expert'),X('失败检出','Failures flagged'),X('成功报警','Successes flagged'),X('仅途中 · 失败','Before STOP · fail'),X('仅途中 · 成功','Before STOP · success')].map(t=>'<th>'+t+'</th>').join('')}</tr></thead><tbody>
 ${all.map(([n,s,fail,success],i)=>`<tr><td><b>${['ASENA','StreamVLN',X('合计','Total')][i]}</b><small class="sub">n = ${n}</small></td>${[fail,success,fail,success].map((a,j)=>'<td class="nowrap">'+ratio(a[j>1?2:1],a[0])+'</td>').join('')}</tr>`).join('')}</tbody></table></div>
 <p>${X('前两列包含拟停止时的报警。后两列只数停止前的报警，分母保持不变。纯监督没有改变原始 SR 或 SPL。成功轨迹也可能曾短暂偏航，失败轨迹也可能只差最后一步，终局成败不能当成每条记忆的人工标签。','The first two columns include alarms on a STOP proposal. The last two count only earlier alarms, with unchanged denominators. Passive monitoring does not change SR or SPL. Successful runs may have deviated temporarily, and failures may have stopped just short. Outcomes cannot label individual memories.')}</p>
 <h3>${X('当前 20 条案例 · 记忆记录情况','20 selected cases · recorded memory')}</h3>
 <p>${X('从本轮恢复开发任务对应的旧录制中挑选，覆盖四种报警结果，优先选择可清楚投影到同一楼层的路线。以下数字描述案例，不作泛化估计。','These examples were drawn from earlier recordings that match recovery development IDs. They cover all four outcome groups and are easy to project onto one floor. Counts below describe the examples only.')}</p>
 <div class="statcards">${metric(X('有完成证据的子任务','Tasks with proof'),sum(cases.map(a=>a.rows.at(-1).proof.length))+' / '+sum(cases.map(a=>a.tasks.length)),X('按最后一次进度记录','Final progress records'))}${metric(X('选择有记录的岔口','Forks with a choice'),fs.filter(f=>f.choice).length+' / '+fs.length,X('同一观察帧只算一次','Count each observation frame once'))}${metric(X('停止判断与评分一致','STOP matches scoring'),(20-cases.filter(a=>matches(a,'stop')).length)+' / 20',X('只比较最终停止判断','Final STOP judgement only'))}</div>
 <div class="flexline">${['tn','fp','tp','fn'].map(k=>tag(issueName(k)+' '+cases.filter(a=>matches(a,k)).length,'quiet')).join('')}</div>
 <p>${X('共 ','The selection contains ')}${rr.length} ${X('次监督，','reviews, ')}${sum(cases.map(a=>a.calls))} ${X('次模型请求，','model requests, ')}${sum(cases.map(a=>last(a)+1))} ${X('帧真实观测。前两项是记录覆盖量，判断正确与否需要核对画面。','recorded views. The first two counts measure coverage. Inspect images to judge correctness.')}</p>
 <div class="note">${X('下列 6 条停止判断与评分不符。点编号看停止帧。','These six STOP judgements disagree with scoring. Select a task to inspect its final view.')}<div class="meta">${cases.map((a,i)=>matches(a,'stop')?btn('case:'+i+':'+last(a),a.expert+' #'+a.id,'btn'):'').join('')}</div></div>
 <div class="meta">${btn('cases',X('浏览全部案例','Browse cases'),'btn primary')}${btn('ratings',X('查看我的核对','My reviews'),'btn')}</div>`
}
function help(){
 return `<div class="info"><h3>${X('如何判断这条记忆是否可信','Checking a memory')}</h3>
 <p>${X('先读指令，再用时间轴逐帧浏览。主图显示真实前视画面，青色线是专家走过的轨迹，箭头表示当前朝向，扇形仅示意朝向。白色区域是当前楼层可通行的地面。紫色虚线来自数据集的参考路线，走法可以有多种。','Read the instruction and scrub through the real front views. Teal traces the agent’s motion. The arrow is its heading and the sector is illustrative. White shows navigable space on this floor. The dashed purple reference is one possible route.')}</p>
 <p>${X('点子任务旁的帧号，检查它证明的是看见、经过还是进入。编号岔口标在模型引用那一帧的相机位置，只有文字备选项，没有精确的岔口坐标。点橙色编号并排比较分岔帧和选路证据。几乎相同的朝向或位置可能对应重复记忆。','Select a task frame to distinguish sighting, passing and entering. Fork pins locate the camera when the model saw a choice. The alternatives are descriptions without precise coordinates. Select a pin to compare the fork and chosen exit. Similar positions or views may reveal duplicate memories.')}</p>
 <p>${X('默认只标记已经写入的岔口。勾选“含后续岔口”时，虚线编号是未来写入的记录，仅用于复盘。编号重合时，细线连接到真实帧位置。地图可拖动和缩放。目标距离用场景导航网格算最短可行走距离，成功半径为 3 米。地图、距离、整体路线和最终评分对监督器不可见。','By default only recorded forks appear. “Future forks” adds dashed pins for later records. A leader line points to the exact pose for overlapping pins. Drag or zoom the map. Distances use the shortest path on the scene navmesh with a 3 m success radius. Map, distances, the full track and scores were hidden from the monitor.')}</p>
 <h3>${X('M192 在什么时候更新','When M192 writes memory')}</h3>
 <p>${X('F0 为起点。每次转向或前进记一帧，最后一帧显示提交 STOP 之前的画面。先按动作取候选边界，满足前进 5 次、走满 12 步且有前进、或满 18 步任一项即可。从上次监督累计前进达到 8 次或满 18 步，在候选边界调用模型。拟停止优先复核。','F0 is the initial view. Each turn or forward attempt adds a frame. The last frame precedes STOP. Candidate boundaries occur after five forward attempts, twelve steps with some forward motion, or eighteen steps. At a boundary the model is called after eight cumulative forward attempts or eighteen steps since the last review. Proposed STOP takes priority.')}</p>
 <p>${X('首次监督拆分指令。普通段一次请求同时写入事实、进度证明、岔口和偏航判断。下一段读取固定子任务、上段事实、最近岔口、进度证据帧号和本段动作。进度只能按顺序确认，蓝色项是尚未确认的第一项。帧号记录证据发生的时刻，监督帧记录写入时刻。','The first review segments the instruction. Each transit call writes a fact, progress proof, forks and a verdict. The next segment reads the fixed tasks, last note, latest fork, proof IDs and current actions. Only a leading sequence can be credited. Blue marks the first uncredited task. A proof frame can precede the review that records it.')}</p>
 <p>${X('途中连续两次判断偏离才报警。STOP 单独检查是否到达、仍在路上、走错或越过。若判断在正确路线上但还较远，会再看一组近段图。拒绝停止立即报警。这里只重放监督，报警后仍由原专家行动。','Two consecutive off-route reviews raise a transit alarm. STOP separately checks arrival, remaining travel, a wrong route or overshoot. An apparent shortfall on the correct route prompts one recent-view check. Rejecting STOP raises an immediate alarm. In this passive replay the expert continues after an alarm.')}</p>
 <h3>${X('操作与数据','Controls and data')}</h3><p>${X('方向键逐帧，Shift 加方向键跳到相邻监督，空格播放或暂停。链接保留案例和当前帧。任务、模型原话与备选分支可切换英文。图像仅作传输压缩，未插帧。人工核对保存在当前浏览器，可导出。','Use arrows for frames, Shift + arrows for reviews and Space for playback. The link keeps the case and frame. English shows the original instruction, model text and exits. Views are compressed for delivery with no interpolation. Your reviews stay in the browser and can be exported.')}</p>
 <div class="meta">${btn('stats',X('查看完整表现','Results'),'btn')}${EMBED?'':'<a class="btn" href="'+ARCHIVE+'" download>'+I('download')+X('下载离线 HTML 压缩包','Download HTML ZIP')+'</a>'}</div></div>`
}
function reviewRows(){
 return Object.entries(labels).map(([k,rating])=>{
  const [key,type,fields]=k.split('|'),[field,when]=fields.split('.').map(Number),i=cases.findIndex(a=>a.key===key);
  if(i<0||!['progress','verdict','fork'].includes(type)||!['yes','no','unsure'].includes(rating))return null;
  const a=cases[i],end=when??field,r=a.rows.find(r=>r.end===end);
  if(!r)return null;
  return {caseIndex:i,expert:a.expert,episode:a.id,type,review_frame:end,fork_frame:type==='fork'?field:null,rating,
          evidence:type==='fork'?r.forks.find(f=>f.at===field):type==='progress'?r.proof:{verdict:r.verdict,alarm:r.alarm,evidence:r.evidence}}
 }).filter(Boolean)
}
function ratings(){
 const rows=reviewRows();
 const pool={verdict:cases.reduce((n,a)=>n+a.rows.length,0),progress:cases.reduce((n,a)=>n+a.rows.filter(r=>!r.stop).length,0),fork:cases.reduce((n,a)=>n+a.rows.reduce((s,r)=>s+r.forks.length,0),0)};
 return `<p>${X('对照观测后，在各面板勾选准确、有误或看不清。再次点击取消。每次途中监督可核对一份进度快照，岔口按每次写入分别核对，判断按监督次数核对。','Rate a snapshot, fork write or verdict after inspecting its evidence. Select the same rating to clear it. Progress is counted per transit review, forks per write, and verdicts per review.')}</p>
 <div class="tablewrap"><table><thead><tr>${[X('类型','Type'),X('已核对','Reviewed'),X('准确','Correct'),X('有误','Wrong'),X('看不清','Unsure'),X('可判断项准确率','Accuracy on clear ratings')].map(t=>'<th>'+t+'</th>').join('')}</tr></thead>
 <tbody>${['progress','fork','verdict'].map(type=>{
 const group=rows.filter(v=>v.type===type),[yes,no,unsure]=['yes','no','unsure'].map(v=>group.filter(r=>r.rating===v).length);
 return `<tr><td>${typeText(type)}</td><td>${group.length}/${pool[type]}</td><td>${yes}</td><td>${no}</td><td>${unsure}</td><td class="nowrap">${ratio(yes,yes+no)}</td></tr>`
 }).join('')}</tbody></table></div>
 <p class="small">${X('准确率仅在已核对且看得清的项目中计算。重复引用在本次快照内评价，不能作为独立样本统计。','The ratio excludes unrated and unsure items. Reused evidence is judged within each snapshot. The entries are dependent.')}</p>
 <div class="note ${persistent?'popnote':''}">${persistent?X('核对记录仅保存在本浏览器，不会上传。离线文件和网页各自保存，清理浏览器数据前请导出。','Reviews stay in this browser. No uploads. Web and offline copies store reviews separately. Export before clearing browser data.'):X('此浏览器无法保存标记，关闭前请先导出。','Storage unavailable. Export before closing.')}</div>
 <div class="bar" style="margin-top:16px"><b>${X('核对记录','Review log')} · ${rows.length}</b>${btn('export',I('download')+X('导出 JSON','Export JSON'),'btn primary','',rows.length?'':'disabled')}</div>
 ${!rows.length?'':`<div class="tablewrap"><table><tbody>${rows.slice().reverse().map(v=>`<tr><td>${v.expert} #${v.episode}</td><td>${typeText(v.type)} ${v.type==='fork'?'F'+v.fork_frame:''}</td><td>${rateText(v.rating)}</td><td>${btn('case:'+v.caseIndex+':'+v.review_frame,'F'+v.review_frame+I('go',14),'textlink')}</td></tr>`).join('')}</tbody></table></div>`}`
}
function exportLog(){
 const blob=new Blob([JSON.stringify({version:'M192',source:'OpenNav-100 · 20 selected passive recordings',reviews:reviewRows()},null,2)],{type:'application/json'});
 const a=document.createElement('a');a.download='M192_memory_review.json';a.href=URL.createObjectURL(blob);a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)
}
function comparison(items){
 return `<div class="compare ${items.length===1?'single':''}">${items.map(([id,desc])=>`<figure><figcaption><b>${desc} · F${id}</b>${btn('frame:'+id,X('跳到这里','Go here')+I('go',15),'textlink')}</figcaption>${still(id)}<span class="sub">${X('距目标 ','To goal ')}${c.map.track[id][3].toFixed(2)} m　·　${action(c.map.track[id][4])}</span></figure>`).join('')}</div>`
}
function photos(name,id){
 const isTask=name.startsWith('task'),t=isTask?Number(name.slice(4)):null;
 let from=isTask?Math.max(0,id-3):id,to=isTask?id:row?.end;
 if(to==null||to===from)to=null;
 if(name==='photo')to=null;
 const a=c.map.track[id];
 let res=`<div class="phead"><b>${c.expert} #${c.id}</b><small class="muted">${X('当前回放','Replay')} · F${frame}</small></div>`;
 if(isTask){
  const seen=c.rows.slice(0,ri+1).find(r=>r.proof[t]===id);
  res+=`<h3>${t+1} · ${txt(c.tasks[t])}</h3><p>${X('证据帧 ','Evidence ')}F${id} · ${X('首次按此帧确认于 ','First credited with this frame at ')}F${seen.end}${X('。','. ')}${X('前图取证据前最多 3 步，供核对动作，未必是模型输入。','The context up to three steps earlier was not necessarily a model input.')}</p>`
 }else if(name!=='photo'&&row){
  res+=`<p>${txt(row.fact)||stageLabel(c.arrival.stage)} · ${judgement(row)}</p>`
 }
 const items=[[from,name==='photo'?X('当前观测','Current view'):isTask&&to!=null?X('之前的画面','Context'):X('引用帧','Selected view')]];
 if(to!==null)items.push([to,isTask?X('完成证据','Task evidence'):X('监督时画面','Review frame')]);
 res+=comparison(items);
 if(to!==null&&to>from)res+=moves(from,to);
 if(isTask){const pr=c.rows.slice(0,ri+1).filter(r=>!r.stop).at(-1);res+=check('progress',pr.end)}
 return res
}
function forkInfo(at){
 const cur=forks.find(f=>f.at===at),f=cur||records(c,last()).find(x=>x.at===at);
 const after=f.via||f.when;
 const [x,y]=c.map.track[at],[nx,ny]=c.map.track[after];
 const position=(Math.hypot(x-nx,y-ny)*c.map.scale).toFixed(2);
 return `<div class="phead"><b>${c.expert} #${c.id}</b><span class="muted small">${X('首次写入 ','First written ')}F${f.first}${f.when===f.first?'':' · '+X('更新 ','Updated ')+'F'+f.when}</span></div>
 ${!cur?'<p class="note">'+X('这条记录晚于当前帧，仅用于事后比较。','This future record is shown for offline comparison only.')+'</p>':''}
 <p>${txt(c.instruction)}</p>
 ${comparison(after===at?[[at,X('分岔观察','Junction view')]]:[[at,X('分岔观察','Junction view')],[after,f.via?X('选路证据','Exit evidence'):X('写入时仍待定','Unresolved at review')]])}
 ${alternatives(f)}
 ${after!==at?moves(at,after)+`<p class="small">${X('两帧水平位移 ','Horizontal displacement ')}${position} m · ${X('离线位置只用于辅助查看，不能单凭位移判定进入了哪一扇门。','Offline displacement alone cannot identify a doorway.')}</p>`:''}
 <div class="meta">${btn('frame:'+f.when,X('回到写入时刻 ','Go to write ')+'F'+f.when,'btn')}</div>
 ${check('fork',at+'.'+f.when)}`
}
function renderDialog(){
 if(!dialogState)return;
 const {name,id}=dialogState;
 let heading,body;
 switch(name){
 case 'stats':heading=X('偏航识别与记忆表现','Deviation and memory results');body=stats();break;
 case 'ratings':heading=X('我的核对','My reviews');body=ratings();break;
 case 'cases':heading=X('选择案例','Choose a case');body=drawer();break;
 case 'help':heading=X('阅读指南','Guide');body=help();break;
 case 'fork':heading=X('核对岔口与选择','Inspect fork and exit');body=forkInfo(id);break;
 default:heading=name==='photo'?X('第一人称观测','First-person view'):name.startsWith('task')?X('核对子任务证据','Inspect task evidence'):X('检查监督画面','Review input views');body=photos(name,id);
 }
 $('dialog').classList.toggle('wide',!['stats','ratings','help'].includes(name));
 put('dlgInner',`<div class="dialoghead"><h2 id="dlgTitle">${heading}</h2><div class="tools">${words()}${icon('close','close',X('关闭','Close'))}</div></div><div class="modalbody">${body}</div>`);loadImages()
}

