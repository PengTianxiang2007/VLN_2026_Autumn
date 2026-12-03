const progressJump=byId('progressJump');
let menuKey='';
function renderProgress(){
  const rows=progressAtNodes[item.tag];
  const latest=rows.filter(r=>r.node<=step).at(-1);
  const key=item.tag+'/'+lang;
  if(menuKey!==key){
    menuKey=key;
    progressJump.replaceChildren(new Option(L('跳到评审节点','Jump to reviewed node'),''),
      ...rows.map(r=>new Option('F'+r.start+' → F'+r.node+' · '+(r.deviated?L('偏航','Off route'):L('未偏航','On route')),r.node)));
  }
  progressJump.value=latest?String(latest.node):'';
  set('judgePrompt',JUDGE_PROMPT[lang]);
  const status=latest?.deviated && step>latest.node?L('报警后，本帧未经评审','After the alarm · this frame was not reviewed'):null;
  const meta=['F'+step,status];
  if(latest)meta.push('F'+latest.start+' → F'+latest.node,latest.deviated?L('偏航','Off route'):L('未偏航','On route'),
                      latest.seconds.toFixed(2)+' s');
  if(latest && latest.available>latest.node)meta.push(L('结果可用于 F','Available at F')+latest.available);
  set('progressMeta',meta.filter(Boolean).join(' · '));
  set('progressText',latest?(latest.deviated?L('报警前最后确认的进度：','Last progress before the alarm: '):'')+
    (latest.text[lang]||L('尚未确认完成任何指令。','No instruction steps confirmed yet.')):
    L('尚未到达首个评审节点。','No reviewed node reached yet.'));
  byId('resultBox').hidden=!latest;
  if(latest){
    set('answerText',lang?latest.answer:latest.deviated?'偏航':'未偏航\n'+latest.text[0]);
    jumps('judgeFrames',latest.frames);
  }
}
progressJump.onchange=()=>{if(progressJump.value!=='')jump(Number(progressJump.value))};
byId('showJudgeAlarm').onchange=map;
const params=new URLSearchParams(location.search);
const initial=CASES.find(c=>c.tag===params.get('case'))||CASES[0];
const frame=params.get('frame');
select(initial,frame!==null && /^\d+$/.test(frame)?Number(frame):progressAtNodes[initial.tag][0].node);