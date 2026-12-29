let fileTab=1;
const tr=(z,e)=>lang?e:z;
const esc=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
function drawMemory(){
 const flow=[
 ['compass',tr('每次导航 · ASENA 和 Qwen','Navigation · ASENA and Qwen'),tr('从原始起点按指令走。Qwen 每 6 帧选取路口候选，去重后检查相邻节点间的画面。没有报警就由 ASENA 走到结束。','ASENA starts from the original pose. Qwen selects junction candidates in six-frame windows, removes duplicates and reviews the path between checkpoints. Without an alert, ASENA finishes alone.')],
 ['route',tr('报警后 · Sol 读取本轮记忆','On alert · Sol reads memory'),tr('Sol 核对历史画面与现场。误报可原地交还，走错就实际走回正确分支。交还后继续监督。最多接管 3 次，报警后共用 300 步。','Sol checks earlier and current views. It can hand back immediately on a false alarm or physically retrace a wrong turn. Supervision resumes. Up to three takeovers share a 300-move budget with navigation after the alert.')],
 ['repeat',tr('整轮结束 · Astra 更新记忆','Round end · Astra revises memory'),tr('Astra 复制旧版文件，结合成败和轨迹修改内容，再发布新版。同一轮各任务用独立副本，下一轮从头走，接管时才读新版。','Astra copies the old files, reviews outcomes and trajectories, and publishes a revision. Tasks work on private copies. The next round restarts from the beginning and uses the revision at takeover.')]
 ];
 $('#cycle').innerHTML=flow.map(([ic,title,body])=>'<div><strong>'+icon(ic)+title+'</strong><p>'+body+'</p></div>').join('');
 const defs=[
 ['notes',tr('通用笔记','Shared notes'),'Notes','notes/shared.md',tr('给所有任务看的文字建议。每次接管，系统自动把共享笔记放入 Sol 的提示词。','Written advice for all tasks. The system includes the shared note in every recovery prompt.'),tr('判断该不该动。例如先核对两个地标，再决定是否掉头。','Decide whether to move. For example, check two landmarks before turning back.')],
 ['cards',tr('案例卡','Case card'),'Cases','cases/episode-70.md',tr('按任务编号保存的文字档案。接管时自动附上本题的成功经历、失败经历和待验证的猜想。','A text record keyed by task ID. Sol receives the current case’s success, failure and untested proposal.'),tr('记住这道题的易错点。例如穿过门厅后，别再越过对面的地垫。','Remember a specific pitfall, such as crossing the opposite mat after reaching the foyer.')],
 ['skills',tr('可执行技能','Executable skill'),'Skills','skills/gap_probe.js',tr('JavaScript 函数，输入当前状态和参数，返回一串工具调用。系统推荐至多 3 项，Sol 自己选用。','JavaScript functions turn state and arguments into tool calls. Sol chooses whether to run up to three suggested skills or look up others.'),tr('把重复操作写成程序。例如最多前进 3 步，再取出前后画面供比较。','Automate a small operation, such as advancing up to three steps and comparing views.')]
 ];
 $('#memList').innerHTML=defs.map(([ico,title,en,path,what,use],i)=>'<article class="panel"><div class="memHead">'+icon(ico)+'<h3>'+title+'</h3>'+(lang?'':'<small>'+en+'</small>')+'</div><code>'+path+'</code><p>'+what+'</p><p><b>'+tr('用来做什么','Purpose')+'</b>'+use+'</p><button class="inspect">'+[tr('看实际笔记','See note'),tr('看版本变化','Compare versions'),tr('看代码和执行过程','See code and actions')][i]+'</button></article>').join('');
 buttons('.inspect',i=>{stop();openFile(i);$('#files').scrollIntoView()});
 $('#fileTabs').innerHTML=[tr('笔记怎么读','Reading notes'),tr('案例怎么改','Updating a case'),tr('技能怎么跑','Running a skill'),tr('串起来看','Full episode')].map(n=>'<button>'+n+'</button>').join('');
 buttons('#fileTabs button',openFile);openFile(fileTab)
}
function openFile(i){
 fileTab=i;press('#fileTabs button',i);press('.inspect',i);
 const f=data.files;
 const box=(label,content)=>'<div class="entry"><b>'+label+'</b><div>'+esc(content)+'</div></div>';
 const fold=(label,content)=>'<details><summary>'+label+'</summary>'+content+'</details>';
 const pictures=rows=>'<div class="strip">'+rows.map(([n,title])=>'<figure><img src="'+data.views[n]+'" alt="'+title+'"><figcaption>F'+n+' · '+title+'</figcaption></figure>').join('')+'</div>';
 const title=(h,desc)=>'<div class="eyebrow">'+tr('真实记录 · 任务 70','Recorded example · Episode 70')+'</div><h3>'+h+'</h3><p>'+desc+'</p>';
 const actual=tr('略向左走，沿浅色岛台与深色吧台之间的黄色长地毯前行，穿过拱门。穿过餐厅，在小桌旁左转，前往室外门厅。刚经过敞开的门后，在有顶棚的花纹地砖上停下，不要走到对面的地垫。走到室外之前停下。',f.actual);
 const before=tr('略向左走，沿浅色岛台与深色吧台之间的黄色长地毯前行，穿过拱门。穿过餐厅，在小桌旁左转，前往室外门厅。刚经过敞开的门后，在有顶棚的花纹地砖上停下。走到室外之前停下。',f.prev);
 let html;
 if(i===0){
 html=title(tr('收到报警，为什么不马上掉头？','Why check before turning back?'),tr('通用笔记给的是判断依据。下面两段分别来自初始版本和第 5 轮复盘后的同一个文件。','Shared notes give decision criteria. These excerpts come from the same file at initialization and after round 5.'))+
 box('W0 · notes/shared.md',tr('根据当前指令、前视画面和经历过的画面纠正偏航。机器人走上正确分支时，附上剩余指令交还控制权。',f.initial))+
 box('W5 · notes/shared.md · '+tr('节选','excerpt'),tr('核对两个地标及其左右关系（返回时左右对调）。已经对准路线？无需纠正移动。走错分支？原路回到岔口。看到门不等于已经穿过门，要检查地面的接缝和门框。方向不明确的转弯由你亲自完成。',f.note))+
 '<p>'+tr('第 6 轮，Sol 调用 leg_compare.js 取回下面三帧。核对来路后，它分两次向左各转 6 步。笔记提供判断方法，实际动作由 Sol 选择。','In round 6, Sol called leg_compare.js for these three views. After checking the approach, it turned left in two sets of six turns. The note guides judgment. Sol chooses the action.')+'</p>'+
 pictures([[58,tr('来路','Approach')],[66,tr('转弯','Turn')],[77,tr('接管时','Takeover')]]);
 }else if(i===1){
 html=title(tr('“在地垫前停下”是怎么写进指令的？','How did “before the opposite mat” enter the instruction?'),tr('第 2 轮走过头，任务失败。W4 已把地垫写进待验证建议。第 5 轮成功后，Astra 把新指令存入 W5 的成功栏，同时保留第 2 轮的失败记录。','Round 2 overshot and failed. W4 already mentioned the mat as a proposal. After round 5 succeeded, Astra saved the revised instruction in W5 and kept the round 2 failure.'))+
 '<div class="diff">'+box(tr('W4 · 第 4 轮成功指令节选','W4 · Round 4 success excerpt'),tr('刚经过敞开的门后，在有顶棚的花纹地砖上停下。',f.prev.split('. ')[2]+'.'))+box(tr('W5 · 第 5 轮成功指令节选','W5 · Round 5 success excerpt'),tr('刚经过敞开的门后，在有顶棚的花纹地砖上停下，不要走到对面的地垫。',f.actual.split('. ')[2]+'.')).replace(tr('不要走到对面的地垫','before the opposite mat'),'<mark>'+tr('不要走到对面的地垫','before the opposite mat')+'</mark>')+'</div>'+
 '<p>'+tr('第 6 轮，Sol 读到这张卡，核对当前画面后沿用了第 5 轮的整条交还指令。ASENA 最终在门厅停下。整题成功只能说明这次走到了目标，无法单独证明某句话起了作用。','In round 6, Sol received the card, checked the scene and reused the entire round 5 handback. ASENA stopped in the foyer. Episode success alone cannot isolate the effect of the wording.')+'</p>'+
 fold(tr('展开 W5 案例卡全文 · 成功、失败、下次尝试','Full W5 card · Success, failure and proposal'),
 '<p>'+tr('F 表示前进，L 左转，R 右转，数字表示次数。小写 f 是帧号。动作记录描述过去的经历，下一轮仍要核对现场。','F means forward, L left and R right. Numbers count actions. Lowercase f denotes frames. Past movements still require live checks.')+'</p>'+
 box(tr('成功 · 第 5 轮','Success · Round 5'),tr('经过烤箱，左转进入拱顶走廊（f76）。L12 F6 R2 F3 L1 R1 F3，到达黄色长地毯（f104）。“'+actual+'” 头顶有顶棚，右侧有日光（f136）。',f.card[0]))+
 box(tr('失败 · 第 2 轮','Failure · Round 2'),tr('再次进入拱顶走廊（f76）。L12 F8 R6 F6 L6 F3 到达黄色长地毯。沿地毯和拱门提示走，在餐厅小桌旁左转（f137–145），踏上有顶棚的花纹地砖（f147）。尽管两次交还时都说了“停在这里”，仍执行 L2 F9 R1 F1，接着 F3 L1 F3，越过对面地垫，最终进入另一间餐厅内部（雕花大椅、木地板、壁炉）。',f.card[1]))+
 box(tr('建议 · 第 5 轮提出，尚待验证','Proposal · Round 5, untested'),tr('在烤箱旁，检查岛台尽头右侧，避开左侧的拱顶走廊。从走廊返回时，如果浅色岛台在前，就朝它右边走。确认长地毯左边是岛台、右边是吧台，穿过拱门可到窗边餐桌。在桌前向左转向地垫，别一直走到窗前。如果花纹地板上方有顶棚且侧面有日光，试着只说“就在这块花纹砖上等候”。如果看到壁炉和雕花大椅，就回头看地垫。',f.card[2])))+
 fold(tr('对照 W4 和第 6 轮实际交还指令全文','Compare W4 with the complete round 6 handback'),box('W4',before)+box(tr('第 6 轮 · 第 105 帧','Round 6 · Frame 105'),actual));
 }else if(i===2){
 html=title(tr('一行技能调用，实际做了什么？','What did one skill call do?'),tr('第 6 轮第 89 帧，Sol 判断前方通畅。下面按执行记录还原参数。脚本只检查参数、帧号和剩余步数，通道是否安全由 Sol 看图判断。','At frame 89 in round 6, Sol judged the aisle clear. The arguments below are reconstructed from the execution log. Sol checks the view. The script checks the arguments, frame ID and remaining budget.'))+
 box('skills/gap_probe.js','{"live_frame":89, "clear":true, "steps":3}')+
 '<p>'+tr('脚本只接受 1 至 3 步。条件不符就返回空列表。本次返回了 5 个调用，依次前进三次、取回第 89 帧、查看第 92 帧。','The script accepts one to three steps. Invalid input yields no calls. Here it returned five calls, three forward steps, a lookup of frame 89 and a fresh view at frame 92.')+'</p>'+
 pictures([[89,tr('执行前','Before')],[92,tr('前进三步后','After three steps')]])+
 fold(tr('查看 W5 中的完整 JavaScript 脚本','Read the full W5 JavaScript function'),'<pre>'+esc(f.skill)+'</pre>')+
 '<p>'+tr('系统分别记录技能推荐和实际执行。相同版本在同一任务至少两个成功轮次中执行过，才会标为“有成功记录”。这仍不能证明成功由技能造成。','Recommendations and executions are logged separately. A skill version is marked Supported after execution in at least two successful rounds on that case. That does not establish causality.')+'</p>';
 }else{
 html=title(tr('第 6 轮，三种记忆怎样一起用？','How did the three types work together in round 6?'),tr('任务 70 从原始起点重新出发。ASENA 先自己走，Qwen 负责检查。Sol 在第 77 帧接管后才得到 W5。','Episode 70 starts over. ASENA moves and Qwen monitors. Sol gets W5 at takeover on frame 77.'))+
 pictures([[77,tr('走进岔路','Wrong branch')],[105,tr('交还控制','Handback')],[137,tr('任务成功','Success')]])+
 box(tr('第 77 帧 · 先读文字','Frame 77 · Read'),tr('共享笔记提醒核对地标。任务 70 的案例卡给出具体线索，黄色地毯左侧应是浅色岛台，右侧应是深色吧台。','The note advises checking landmarks. The case card gives specifics for task 70, a pale island to the left of the yellow runner and a dark bar to the right.'))+
 box(tr('第 77 至 105 帧 · 选择技能','Frames 77–105 · Act'),tr('Sol 调用 leg_compare.js 看来路，用 turn_check.js 转身，再调用 gap_probe.js 短步前进。前进和转向合计 28 步。','Sol used leg_compare.js to check the approach, turn_check.js to turn around and gap_probe.js to advance in short bursts. The intervention took 28 movements including turns.'))+
 box(tr('第 105 帧 · ASENA 实际收到的指令','Frame 105 · What ASENA received'),actual)+
 '<p>'+tr('第 137 帧，ASENA 停下并获得成功标签。若交还后再次报警，Sol 还能看到本次尝试的交还记录。这份临时记录只在本次任务内使用，跨轮保留的内容由 Astra 另行整理。','At frame 137 ASENA stopped successfully. A repeat alarm would let Sol see earlier handoffs in this attempt. Those temporary notes stay within the attempt. Astra separately selects what to carry across rounds.')+'</p>'
 }
 $('#example').innerHTML=html
}
