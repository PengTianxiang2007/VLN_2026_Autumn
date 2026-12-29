"""Render the live cohort and paired per-case results without invoking a model."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import time

from prepare import HERE, OUT, ROUNDS, read
from rounds import interventions, metrics, timing


def duration(seconds):
    minutes, seconds = divmod(round(seconds), 60)
    return f"{minutes}:{seconds:02d}"


def result(row):
    return ("成功" if row["success"] else "失败") + f" / {row['spl']:.3f}"


def render():
    state = read(OUT/"status.json")
    plan = read(HERE/"cohort_plan.json")
    scores = [[read(p) for p in sorted((OUT/f"round_{i}").glob("R*/score.json"))] for i in range(1, ROUNDS+1)]
    ts = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    lines = ["# 20 个 W0 失败案例的十轮 RSI", "", f"北京时间 {ts}。正式评分 {sum(map(len,scores))}/200，其中新增 {sum(map(len,scores[6:]))}/80。", ""]
    screen = [read(p) for p in sorted((OUT/"screen").glob("R*/score.json"))]
    failed = [s["case"] for s in screen if not s["success"]]
    lines += [f"既有 W0 失败 {len(plan['historical_failures'])} 条，新补筛已评分 {len(screen)} 条，其中 {len(failed)} 条失败。",
              "", "历史失败："+"、".join(plan["historical_failures"])+"。", ""]
    if failed:
        lines += ["补筛失败："+"、".join(failed)+"。", ""]
    for i,batch in enumerate(scores):
        if not batch:continue
        lines += [f"## 第 {i+1} 轮 W{i}（{len(batch)}/20）", "", "| 同批对照 | SR | 平均 SPL |", "|---|---:|---:|"]
        prior = []
        for j in range(i+1):
            ix = {(s["episode_id"],s["seed"]):s for s in scores[j]}
            prior.append((f"第 {j+1} 轮 W{j}",[ix[(s["episode_id"],s["seed"])] for s in batch]))
        comparators = prior + [("历史 Sol 全程接管",[s["full_control"] for s in batch]),
                               ("原始 StreamVLN",[s["original"] for s in batch])]
        for label,ss in comparators:
            m=metrics(ss)
            lines.append(f"| {label} | {m['successes']}/{m['scored']}（{m['sr']:.1%}）| {m['mean_spl']:.3f} |")
        labels = [label+" 结果 / SPL" for label,_ in comparators]
        labels += ["接管次数","各次移动","累计移动","墙钟耗时","分次运行耗时","全程接管移动 / 耗时"]
        lines+=["","| 样本 | "+" | ".join(labels)+" |","|---"+"|---"*len(labels)+"|"]
        for k,s in enumerate(batch):
            hs=s["interventions"];h=s["full_control"];c=s["case"]
            cells=[result(ss[k]) for _,ss in comparators]
            cells += [str(len(hs)), " + ".join(str(x["moves"]) for x in hs), str(s["total_agent_moves"]),
                      duration(s["elapsed_including_interruptions_s"]), " + ".join(duration(a["seconds"]) for a in s["attempt_times"]),
                      f"{h['moves']} / {duration(h['timing']['recovery_s'])}"]
            lines.append(f"| [{c}](round_{i+1}/{c}/score.json) | "+" | ".join(cells)+" |")
        lines+=[""]
    active=state.get("active") or {}
    if active:
        lines+=["## 在途","","| 阶段 | GPU | 样本 | 接管次数 | 各次移动 | 累计移动 | 已用墙钟时间 |",
                "|---|---:|---|---:|---|---:|---:|"]
        for gpu,a in active.items():
            d=OUT/a["stage"]/a["case"]
            if (d/"score.json").exists():continue
            hs=interventions(d/a["attempt"]) if a.get("attempt") else []
            times=[t for p in sorted(d.glob("attempt_*")) if (t:=timing(p))]
            elapsed=duration(times[-1]["end"]-times[0]["start"]) if times else "等待放置"
            lines.append(f"| {a['stage']} | {gpu} | {a['case']} | {len(hs)} | "+" + ".join(str(x['moves']) for x in hs)
                         +f" | {sum(x['moves'] for x in hs)} | {elapsed} |")
        lines+=[""]
    lines+=["SR 和含失败的平均 SPL 均匹配当前轮已评分的 episode ID 与 seed。耗时以分:秒显示，墙钟时间包含重试间隔。",""]
    tmp=OUT/"progress.render.tmp"
    tmp.write_text("\n".join(lines))
    tmp.replace(OUT/"progress.md")


if __name__=="__main__":
    while True:
        render()
        if sys.argv[1:]!=["watch"] or read(OUT/"status.json").get("phase") in ("completed","paused_by_user"):
            break
        time.sleep(60)
