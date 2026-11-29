const reviewLabel = c => c.review.target ? L("偏航报警", "Alarm") : L("未报警", "No alarm");
const verdicts = {consistent:["一致","Consistent"], uncertain:["不确定","Uncertain"], deviated:["偏航","Deviated"]};
let reviewIndex = 0;

function frameButton(name, frame) {
  const button = document.createElement("button");
  button.textContent = (name ? name+" " : "")+"F"+frame;
  button.onclick = () => jump(frame);
  return button;
}

function reviewPanel() {
  const r = item.review, turn = r.turns[reviewIndex], answer = turn.answer;
  set("reviewStatus", r.target
    ? L("首次报警","First alarm")+" F"+r.ready+" · "+L("评审区间","Reviewed interval")+" F"+r.from+" → F"+r.to
    : L("评完最后一个有效节点，全程未报警。","No alarm through the last retained checkpoint."));
  byId("alarmJumps").replaceChildren(...(r.target ? [
    frameButton(L("回退目标","Rollback target"),r.from),
    frameButton(L("区间终点","Interval end"),r.to),
    frameButton(L("报警可用","Alarm available"),r.ready)
  ] : [frameButton(L("最后受评节点","Last reviewed checkpoint"),r.to)]));
  byId("reviewTurn").replaceChildren(...r.turns.map((t,i) => new Option(
    t.id+" · F"+t.previous_frame+" → F"+t.current_frame+" · "+
    (t.initial ? L("初始化","Initialization") : verdicts[t.answer.verdict][lang]),i)));
  byId("reviewTurn").value=String(reviewIndex);
  const progress=answer.semantic_progress;
  set("reviewText",[
    L("模型判定","Model verdict")+" · "+verdicts[answer.verdict][lang]+" ("+answer.verdict+")",
    L("累计进度","Cumulative progress")+" · "+(progress ? progress[lang] : "null"),
    L("评审后保存的锚点","Anchor after review")+" · "+turn.anchor.id+" F"+turn.anchor.frame,
    L("调用耗时","Call duration")+" · "+turn.seconds.toFixed(2)+" s"
  ].join("\n"));
  byId("evidenceFrames").replaceChildren(...turn.images.map(f=>frameButton("",f)));
  set("caseTiming",L("整例评审耗时","Episode review time")+" · "+r.seconds.toFixed(1)+" s");
  set("nodeNote",L("实际评审节点","Reviewed checkpoints")+" "+r.nodes.length+" / "+
    L("去重后有效节点","retained checkpoints")+" "+r.retained);
  const relations={same:L("重复","Same"),different:L("不同","Different"),uncertain:L("不确定","Uncertain")};
  byId("dedupList").replaceChildren(...r.decisions.map(d=>{
    const line = document.createElement("div");
    const frames = d.a===null ? "" : "F"+d.a+" → ";
    const result = d.relation==="not_compared"
      ? (d.a===null ? L("首个候选，直接保留","First candidate, retain") : L("间隔超过 8 步，直接保留","Gap over 8 steps, retain"))
      : relations[d.relation]+" · "+(d.relation==="same" ? L("删旧留新","Replace earlier candidate") : L("均保留","Retain both"));
    const button=frameButton(frames,d.b);
    line.append(button,document.createTextNode(" "+result));
    return line;
  }));
}
