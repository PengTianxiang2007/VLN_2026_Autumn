function codexPanel(r, turn) {
  const answer = turn.answer;
  const k = lang ? "en" : "zh";
  const parts = [L("模型判定","Model verdict")+" · "+verdicts[answer.verdict][lang]+" ("+answer.verdict+")"];
  function add(title, body) {if(body) parts.push(title+"\n"+body);}
  add(L("区间经过","Segment"),answer.segment_summary[k]);
  add(L("判定理由","Reason"),answer.reason[k]);
  add(L("指令证据","Instruction evidence"),answer.instruction_evidence.map(q=>q["quote_"+k]).join("\n"));
  add(L("视觉证据","Visual evidence"),answer.visual_evidence.map(v=>v.frames.map(f=>"F"+f).join(", ")+" · "+v.description[k]).join("\n"));
  add(L("累计进度","Cumulative progress"),answer.semantic_progress?.[k] ?? "null");
  add(L("未决事项","Uncertainties"),answer.uncertainties.map(u=>u[k]).join("\n"));
  add(L("本轮调用耗时","Review call duration"),turn.seconds.toFixed(2)+" s");
  set("reviewText",parts.join("\n\n"));
  byId("evidenceFrames").replaceChildren(...turn.images.map(f=>frameButton(
    turn.attached.includes(f)?L("补图","Added"):L("会话已有","In context"),f)));
  set("caseTiming",L("Codex 各轮调用累计（含节点评审）","Cumulative Codex call time (including checkpoint screening)")+" · "+r.seconds.toFixed(1)+" s");
  set("nodeNote",L("最终有效节点（含协议终止节点）","Final effective checkpoints, including protocol end nodes")+" "+r.nodes.length+" · "+L("历史偏航评审轮次","Historical deviation reviews")+" "+r.turns.length);
  const labels={
    reject_current:L("排除当前候选","Reject current candidate"),
    append_current:L("保留当前候选","Retain current candidate"),
    replace_previous:L("重复，删旧留新","Duplicate, replace the previous candidate")
  };
  byId("dedupList").replaceChildren(...r.decisions.map(d=>{
    const line=document.createElement("div");
    line.append(frameButton(d.a===null?"":"F"+d.a+" →",d.b),document.createTextNode(" "+labels[d.action]));
    return line;
  }));
}
