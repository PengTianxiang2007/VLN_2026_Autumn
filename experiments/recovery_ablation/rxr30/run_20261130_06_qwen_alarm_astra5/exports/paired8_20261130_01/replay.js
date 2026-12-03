"use strict";
const originalMedia = "assets/";
const byId = id=>document.getElementById(id);
const set = (id,value)=>{byId(id).textContent=value};
let lang=0, item=CASES[0], arm="current", step=0, turn=0, local=false, timer=null, floor=null, loadedRGB=false;
let positions={}, extent;
const cache=new Map();
const L=(zh,en)=>lang?en:zh;
const verdicts={consistent:["一致","Consistent"],uncertain:["不确定","Uncertain"],deviated:["偏航","Deviated"]};
const actions={handoff:["接手观测","Handoff observation"],observe:["观察","Observe"],forward:["前进","Move forward"],turn_left:["左转","Turn left"],turn_right:["右转","Turn right"],finish_return:["主动结束","Finish"],start:["初始观测","Initial observation"],stop:["停止","Stop"]};
const baseActions=["stop","forward","turn_left","turn_right"];
const layers=[
 ["ref","#18844f","参考路线 G","Reference route G"],
 ["original","#205da5","原版轨迹","Original path"],
 ["current","#209198","恢复版全程","Recovery run · full path"],
 ["alarm","#c92335","Qwen 判偏区间","Qwen flagged interval"],
 ["adjacent","#e59c00","所选评审节点至同段下一有效节点","Selected checkpoint to the next in the flagged segment"],
 ["correction","#8e399a","Astra 实际纠错轨迹","Executed Astra recovery path"],
 ["nodes","#006568","已评审有效节点","Reviewed checkpoints"],
 ["suggested","#ad1956","Qwen 建议回退点 R","Suggested rollback R"],
 ["actualRollback","#584735","实际回退点（未单独标记）","Actual rollback point (unmarked)"],
 ["jump","#6b4343","物理回退跳转（0 次）","Physical rollback jumps (0)"]
];
for(const [id,color,zh,en] of layers){
 const label=document.createElement("label"),input=document.createElement("input"),legend=document.createElement("i"),name=document.createElement("span");
 input.type="checkbox";input.id=id;input.disabled=["actualRollback","jump"].includes(id);
 input.checked=!input.disabled && id!=="adjacent";input.onchange=map;
 legend.className="legend";legend.style.background=color;name.dataset.zh=zh;name.dataset.en=en;
 label.append(input,legend,name);byId("layers").append(label);
}
const enabled=id=>byId(id).checked;
const maxStep=()=>arm==="original"?item.pose.length-1:item.review.ready+item.path.length-1;
const inRecovery=()=>arm==="current" && step>=item.review.ready;
const position=()=>inRecovery()?item.path[step-item.review.ready]:item.pose[step];
const status=n=>n?L("成功","Success"):L("失败","Failure");
function map(){
 const ctx=byId("map").getContext("2d"), w=800,h=600,g=item.floor,pos=position();
 const span=local?9:Math.max(extent.x1-extent.x0,(extent.z1-extent.z0)*w/h);
 const scale=w/span,cx=local?pos[0]:(extent.x0+extent.x1)/2,cz=local?pos[2]:(extent.z0+extent.z1)/2;
 const px=x=>(x-cx)*scale+w/2,pz=z=>(z-cz)*scale+h/2;
 ctx.fillStyle="#bababa";ctx.fillRect(0,0,w,h);ctx.imageSmoothingEnabled=false;
 if(floor && floor.complete && floor.naturalWidth)ctx.drawImage(floor,px(g.x),pz(g.z),g.width*scale,g.height*scale);
 /* MAP_SHAPES */
 const r=item.review;
 if(enabled("ref")){line(item.ref,"#18844f",7);marker(item.goal,"G","#146f41",7)}
 if(enabled("original"))line(item.pose,"#205da5",5);
 if(enabled("current")){line(item.pose.slice(0,r.ready+1),"#209198",3);line(item.path,"#209198",5)}
 if(enabled("alarm"))line(item.pose.slice(r.from,r.to+1),"#c92335",5);
 if(enabled("correction"))line(item.path,"#8e399a",3);
 const here=r.nodes[turn], next=r.nodes[turn+1];
 if(enabled("adjacent") && here && next && here.frame>=r.from && next.frame<=r.to)
   line(item.pose.slice(here.frame,next.frame+1),"#e59c00",6);
 if(enabled("nodes"))for(const n of r.nodes)marker(item.pose[n.frame],n.id,"#006568",7);
 if(enabled("suggested"))marker(item.pose[r.from],"R","#ad1956",-19);
 marker(item.pose[r.ready],"A","#322746",-20);
 /* MAP_ARROW */
}
function frameSource(){
 const recovery=inRecovery(), i=recovery?step-item.review.ready:step;
 return [(recovery?"recovery/":originalMedia)+item.id+"/"+Math.floor(i/9)+".jpg",i%9];
}
function rgb(){
 const ctx=byId("rgb").getContext("2d"),[url,cell]=frameSource();
 let im=cache.get(url);
 if(!im){
   im=new Image();cache.set(url,im);
   if(cache.size>6)cache.delete(cache.keys().next().value);
   im.onload=()=>{if(url===frameSource()[0])rgb()};
   im.onerror=()=>{if(url===frameSource()[0]){stop();rgb()}};
   im.src=url;
 }
 loadedRGB=im.complete && im.naturalWidth>0;
 if(loadedRGB)ctx.drawImage(im,(cell%3)*640,Math.floor(cell/3)*480,640,480,0,0,640,480);
 else{ctx.fillStyle="#172527";ctx.fillRect(0,0,640,480);ctx.fillStyle="white";ctx.font="18px sans-serif";ctx.fillText(im.complete?L("图像读取失败","Image unavailable"):L("正在载入画面…","Loading frame…"),20,36)}
}
function render(){
 const r=item.review,n=maxStep();
 for(const id of ["mapStep","imageStep"]){byId(id).max=n;byId(id).value=step}
 if(inRecovery()){
   const seq=step-r.ready,[action,moves]=item.actions[seq];
   set("action",actions[action][lang]+" · "+(seq?"Q"+seq:"F"+r.ready+" / Q0"));
   set("readout",L("恢复移动 ","Recovery movements ")+moves+" / "+item.cap+" · "+L("工具调用 ","Tool call ")+seq+" / "+(item.actions.length-1));
 }else{
   set("action",actions[baseActions[item.pose[step][4]]||"start"][lang]+" · F"+step);
   set("readout",arm==="current"?L("接手前 · 共用原版前缀","Before handoff · shared original prefix"):L("原版全程 · 终点 ","Original route · final frame ")+"F"+(item.pose.length-1));
 }
 set("play",timer?L("暂停","Pause"):L("播放","Play"));
 set("zoom",local?L("查看全程","Show full route"):L("放大当前位置","Zoom to current pose"));
 rgb();map();
}
function stop(){if(timer!==null){clearInterval(timer);timer=null}set("play",L("播放","Play"))}
function seek(f){stop();step=Math.max(0,Math.min(maxStep(),f));positions[arm]=step;render()}
function button(parent,text,handler){
 const b=document.createElement("button");b.textContent=text;b.onclick=handler;parent.append(b);
}
function refreshTurn(){
 const t=item.review.turns[turn], a=t.answer;
 byId("turn").value=String(turn);
 set("progress",a.semantic_progress?a.semantic_progress[lang]:L("该轮只返回判定，没有附进度说明。","This turn returned a verdict without a progress description."));
 const box=byId("evidence");box.replaceChildren();
 const label=document.createElement("span");label.className="small";label.textContent=L("本轮输入帧","Frames reviewed");box.append(label);
 for(const f of t.images)button(box,"F"+f,()=>seek(f));
}
function totals(original){
 const scores=CASES.map(c=>original?c.scores.original:c.scores);
 const n=scores.length,s=scores.filter(x=>x.success).length;
 const spl=scores.reduce((sum,x)=>sum+x.spl,0)/n;
 return "SR "+s+"/"+n+" ("+Number((100*s/n).toFixed(1))+"%) · "+L("平均 SPL ","Mean SPL ")+spl.toFixed(4);
}
function updateLanguage(){
 document.documentElement.lang=lang?"en":"zh-CN";
 document.title=L("RxR-CE · 偏航恢复回放","RxR-CE · Deviation recovery replay");
 document.querySelectorAll("[data-zh]").forEach(el=>el.textContent=el.dataset[lang?"en":"zh"]);
 for(const [id,v] of [["zh",!lang],["en",!!lang]])byId(id).setAttribute("aria-pressed",String(v));
 byId("task").replaceChildren(...CASES.map(c=>new Option(c.number+" · ep "+c.id+" · "+L("原版 ","Original ")+status(c.scores.original.success)+" / "+L("恢复 ","Recovery ")+status(c.scores.success),c.id)));
 byId("task").value=item.id;
 byId("arm").replaceChildren(new Option(L("恢复版 RGB","Recovery RGB"),"current"),new Option(L("原版 RGB","Original RGB"),"original"));byId("arm").value=arm;
 set("meta",L("场景 ","Scene ")+item.scene+" · Habitat seed 100");
 const r=item.review,s=item.scores;
 set("instruction",item.instruction[lang]);set("final",item.final[lang]);
 set("currentScore",status(s.success)+" · SPL "+s.spl.toFixed(4)+" · "+L("终点距离 ","Goal distance ")+s.distance.toFixed(2)+" m · "+s.moves+L(" 次移动"," movements")+" · "+(s.stop_reason==="budget"?L("动作额度用尽","Movement budget exhausted"):L("主动结束","Agent finished")));
 set("baselineScore",status(s.original.success)+" · SPL "+s.original.spl.toFixed(4));
 set("currentTotal",totals(false));set("baselineTotal",totals(true));
 set("handoffText",L("Qwen 将 F","Qwen flagged F")+r.from+"–F"+r.to+L(" 判为偏航。报警在 F"," as deviated. The alarm became available at F")+r.ready+L(" 生效，Astra 从该帧原位接手。建议回退位置为 ",". Astra took control at that pose. Qwen suggested ")+r.target+" (F"+r.from+")"+L("，由 Astra 自行决定如何恢复。",". Astra chose how to recover."));
 byId("turn").replaceChildren(...r.turns.map((t,i)=>new Option(t.id+" · F"+t.current_frame+" · "+verdicts[t.answer.verdict][lang],i)));refreshTurn();
 const jumps=byId("jumps");jumps.replaceChildren();
 button(jumps,L("建议点 ","Suggested ")+"F"+r.from,()=>seek(r.from));
 button(jumps,L("判偏节点 ","Flagged node ")+"F"+r.to,()=>seek(r.to));
 button(jumps,L("报警接手 ","Handoff ")+"F"+r.ready,()=>seek(r.ready));
 button(jumps,L("当前版本终点","End of selected run"),()=>seek(maxStep()));
 set("mapNote",L("A 是报警时的接手位置，箭头是当前画面的位姿。虚线表示轨迹处在底图的其他高度。两版在 A 之前共用轨迹，可单独勾选查看。","A marks the handoff. The arrow is the displayed camera pose. Dashed paths are at other elevations than the floor map. The two runs share the path up to A. Toggle either layer to inspect it."));
 set("foot",L("F 为原版帧，Q 为 Astra 调用序号。Q0 是接手实拍；观察和结束调用不增加移动数。紫线包含接手至结束的全部实际动作。日志未单独标记回到某一节点或完成局部纠错的时刻，8 条均无物理回退跳转。","F is an original frame; Q is an Astra tool-call index. Q0 is the handoff capture. Observation and finish calls do not increase the movement count. The purple path covers the actual actions from handoff to termination. The logs do not separately mark reaching a rollback checkpoint or ending a local correction. None of the eight runs used a physical rollback jump."));
 render();
}
function select(c){
 stop();item=c;arm="current";step=c.review.ready;positions={current:step,original:step};turn=c.review.turns.length-1;cache.clear();
 const g=c.floor;extent={x0:g.x,x1:g.x+g.width,z0:g.z,z1:g.z+g.height};
 for(const p of c.path){extent.x0=Math.min(extent.x0,p[0]-.7);extent.x1=Math.max(extent.x1,p[0]+.7);extent.z0=Math.min(extent.z0,p[2]-.7);extent.z1=Math.max(extent.z1,p[2]+.7)}
 floor=new Image();floor.onload=map;floor.src=originalMedia+c.id+"/floor.png";updateLanguage();
}
byId("task").onchange=e=>select(CASES.find(c=>c.id===e.target.value));
byId("arm").onchange=e=>{
 stop();positions[arm]=step;arm=e.target.value;step=step<=item.review.ready?step:positions[arm];render();
};
byId("turn").onchange=e=>{turn=Number(e.target.value);refreshTurn();seek(item.review.turns[turn].current_frame)};
for(const [id,d] of [["prev",-1],["next",1]])byId(id).onclick=()=>select(CASES[(CASES.indexOf(item)+d+CASES.length)%CASES.length]);
for(const [id,d] of [["back",-1],["forward",1]])byId(id).onclick=()=>seek(step+d);
for(const id of ["mapStep","imageStep"])byId(id).oninput=e=>seek(Number(e.target.value));
byId("zoom").onclick=()=>{local=!local;render()};
byId("play").onclick=()=>{
 if(timer!==null){stop();return}if(step===maxStep())step=0;
 timer=setInterval(()=>{if(!loadedRGB)return;if(step===maxStep()){stop();return}step++;positions[arm]=step;render()},230);render();
};
byId("zh").onclick=()=>{lang=0;updateLanguage()};byId("en").onclick=()=>{lang=1;updateLanguage()};
select(CASES[0]);
