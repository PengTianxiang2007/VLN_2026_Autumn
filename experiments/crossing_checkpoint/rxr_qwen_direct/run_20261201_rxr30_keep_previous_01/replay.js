let version='earlier';
const chosen=()=>item.variants[version] || item.variants.earlier;
const words=a=>a==='same'?L('相同','same'):a==='different'?L('不同','different'):a==='NONE'?L('无','NONE'):a;
function jumps(id,frames){
  byId(id).replaceChildren(...frames.map(f=>{
    const b=document.createElement('button');b.textContent='F'+f;
    b.onclick=()=>jump(f);return b;
  }));
}
function noteKey(){return 'rxr30-keep-earlier-v1/'+item.id+'/'+version+'/'+step}
function checkpointPanel(){
  if(!item.variants[version])version='earlier';
  const v=chosen(), w=item.windows[Math.floor(step/6)], f=w.selected;
  const pair=v.pairs.find(p=>p.current===f);
  const decided=item.windows.filter(x=>x.frames.at(-1)<=step).map(x=>x.selected).filter(x=>x!==null);
  const known=[];
  for(const current of decided){
    const p=v.pairs.find(x=>x.current===current);
    if(p?.answer==='same'){
      if(version==='later')known[known.length-1]=current;
    }else known.push(current);
  }
  const modelAnswer=words(w.answer)+(f===null?'':' · F'+f);
  byId('version').replaceChildren(new Option(L('本版 · 保留前帧','Current · keep earlier'),'earlier'));
  if(item.variants.later)byId('version').add(new Option(L('11 月 30 日暂定版 · 保留后帧','Nov 30 provisional · keep later'),'later'));
  byId('version').value=version;
  set('nodeCount',item.tag+' · '+item.windows.length+L(' 个窗口',' windows')+' · '+item.rawCount+L(' 个原始候选',' raw candidates')+' · '+v.nodes.length+L(' 个有效节点',' retained checkpoints'));
  jumps('nodeList',v.nodes);
  set('windowDetail','F'+w.frames[0]+'–F'+w.frames.at(-1)+' · '+L('窗口结束时输出','Output at window end')+' '+modelAnswer+' · '+w.seconds.toFixed(2)+' s');
  jumps('windowInputs',w.frames);
  set('pairDetail',pair?'F'+pair.previous+' → F'+pair.current+' · '+words(pair.answer)+' · '+pair.seconds.toFixed(2)+' s':f===null?L('本窗无候选，跳过去重。','No candidate in this window.'):L('本条轨迹的首个候选，直接保留。','First candidate on this trajectory, retained directly.'));
  jumps('pairInputs',pair?[pair.previous,pair.current]:[]);
  set('stateAtFrame',known.length?known.map(n=>'F'+n).join(' · '):L('无','None'));
  set('nodeHere',v.nodes.includes(step)?L('当前帧为有效节点','Retained checkpoint at this frame'):'');
  set('firstPrompt',PROMPTS[0][lang]);set('secondPrompt',PROMPTS[1][lang]);
  try{byId('reviewNote').value=localStorage.getItem(noteKey())||''}catch(e){byId('reviewNote').value=''}
}
byId('version').onchange=e=>{version=e.target.value;render()};
byId('drawCheckpoints').onchange=map;
byId('reviewNote').oninput=e=>{try{localStorage.setItem(noteKey(),e.target.value)}catch(err){}};
byId('exportNotes').onclick=()=>{
  const notes={};
  for(const k of Object.keys(localStorage))if(k.startsWith('rxr30-keep-earlier-v1/')&&localStorage[k])notes[k]=localStorage[k];
  const url=URL.createObjectURL(new Blob([JSON.stringify(notes,null,2)],{type:'application/json'}));
  const a=document.createElement('a');a.download='rxr30_checkpoint_notes.json';a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
