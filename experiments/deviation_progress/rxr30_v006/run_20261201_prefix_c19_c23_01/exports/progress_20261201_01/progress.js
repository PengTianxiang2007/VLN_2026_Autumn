const progressJump=byId('progressJump');
let menuKey='';
function renderProgress(){
  const turns=version==='earlier'?progressAtNodes[item.tag]:null;
  const latest=turns?.filter(t=>t.node<=step).at(-1);
  const key=item.tag+'/'+version+'/'+lang;
  if(key!==menuKey){
    menuKey=key;
    progressJump.hidden=!turns;
    progressJump.replaceChildren(new Option(L('跳到评审节点','Jump to reviewed node'),''),
      ...(turns||[]).map(t=>new Option((t.terminal?L('终止节点','Terminal node'):L('节点','Node'))+' F'+t.node,t.node)));
  }
  progressJump.value=latest?String(latest.node):'';
  const current=L('当前帧','Current frame')+' F'+step;
  if(!latest){
    set('progressMeta',current);
    set('progressText',turns?L('尚未到达首个评审节点。','No reviewed node reached yet.'):
      L('此案例在当前版本中尚未评审语义进度。','No semantic progress review for this case and version.'));
    return;
  }
  const node=(latest.terminal?L('终止节点','Terminal node'):L('最近评审节点','Latest reviewed node'))+' F'+latest.node;
  const verdict=latest.deviated?L('偏航','Deviated'):L('未偏航','On track');
  const available=latest.available>latest.node?L('结果可用于','Result available at ')+' F'+latest.available:null;
  set('progressMeta',[current,node,available,verdict,latest.seconds.toFixed(2)+' s'].filter(Boolean).join(' · '));
  set('progressText',latest.text[lang] || L('尚未确认完成任何指令。','No instruction steps confirmed yet.'));
}
progressJump.onchange=()=>{if(progressJump.value!=='')jump(Number(progressJump.value))};
const params=new URLSearchParams(location.search);
const initial=CASES.find(c=>c.tag===(params.get('case')||'C19'))||CASES[0];
const requested=params.get('frame');
const startFrame=requested!==null && /^\d+$/.test(requested)?Number(requested):progressAtNodes[initial.tag]?.[0]?.node||0;
select(initial,startFrame);
