"""Publish aggregate test tables from completed score files. No development input."""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_table(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def rate(n,d):
    return f"{n}/{d}（{int(n)/int(d):.1%}）" if int(d) else "—"


def display(group):
    data=read_table(HERE/(group+"_scores.csv"))
    intervals=read_table(HERE/(group+"_intervals.csv"))
    cost=read_table(HERE/(group+"_timing.csv"))[0]
    rows=[]
    def line(*cells):
        rows.append("| "+" | ".join(str(x) for x in cells)+" |")
    def header(*cells):
        line(*cells)
        rows.append("|---|"+"---:|"*(len(cells)-1))
    name={"C":"OpenNav100 同组复测","RxR":"RxR 英语跨任务测试"}[group]
    names={"asena":"ASENA","streamvln":"StreamVLN","all":"合计"}
    modes={"strict":"严格","broad":"宽松"}
    full=[r for r in data if r["expert"]=="all"]
    rows.append(f"## {name}\n")
    if group=="C":
        rows.append("原来 200 条轨迹中的 150 条只用于开发。本表为另外 50 条，包含 25 条路线各自的两位专家轨迹。v31 已在同一批路线上公布过汇总。此次先锁定 v38，随后重新运行 50 条，未复用旧回答。\n")
    else:
        rows.append("这一批为预先抽取的 100 条其他英语路线，仅含 StreamVLN。测试前未在这些轨迹上优化 v38。原项目有其他监督器的历史结果。跨任务成绩单独报告。\n")
    header("口径","失败组报警","失败组途中报警","成功组报警","成功组途中报警","拟 STOP 时才首报（失败 / 成功）")
    for r in full:
        line(modes[r["mode"]],rate(r["fail_alarm"],r["failures"]),rate(r["fail_early"],r["failures"]),
             rate(r["success_alarm"],r["success"]),rate(r["success_early"],r["success"]),
             r["fail_at_stop"]+" / "+r["success_at_stop"])
    rows.append("\n### 按专家统计\n")
    header("专家","原版与仅监督 SR","含失败平均 SPL","严格失败组","严格成功组","宽松失败组","宽松成功组")
    for s in data:
        if s["mode"]!="strict" or (group=="RxR" and s["expert"]=="all"):
            continue
        b=next(x for x in data if x["mode"]=="broad" and x["expert"]==s["expert"])
        line(names[s["expert"]],rate(s["success"],s["n"]),f'{float(s["spl"]):.4f}',
             rate(s["fail_alarm"],s["failures"]),rate(s["success_alarm"],s["success"]),
             rate(b["fail_alarm"],b["failures"]),rate(b["success_alarm"],b["success"]))
    s,b=full
    if int(s["unscored"]):
        rows.append(f'\n另有 {s["unscored"]} 条缺少原导航正式评分，严格和宽松分别报警 {s["unscored_alerts"]}、{b["unscored_alerts"]} 条。保留原始记录，未计入成败比例、SR 或平均 SPL。')
    if group=="C":
        rows.append("\n### 与上次同组结果比较\n")
        base=read_table(HERE.parent/"run_20261216_evo_waves_01"/"C_v11_v30_v31_diagnostic.csv")
        header("版本与口径","失败组报警","失败组途中报警","成功组报警","成功组途中报警","完整请求")
        for mode in modes:
            p=next(r for r in base if r["set"]=="C" and r["expert"]=="all" and r["version"]=="v31" and r["mode"]==mode)
            q=next(r for r in full if r["mode"]==mode)
            assert all(p[f]==q[f] for f in ("success","failures","spl","windows","has_stop") if f in q)
            for r in (p,q):
                line(r["version"]+" "+modes[mode],r["fail_alarm"]+"/"+r["failures"],
                     r["fail_early"]+"/"+r["failures"],r["success_alarm"]+"/"+r["success"],
                     r["success_early"]+"/"+r["success"],r["calls"])
    rows.append("\n### 单条处理时间与批量吞吐\n")
    costs=read_table(HERE/(group+"_means.csv"))
    header("专家","完整轨迹","总请求","每条平均请求","单请求平均秒数","单条平均秒数","单条耗时中位数（秒）")
    for item in costs:
        if group=="RxR" and item["expert"]=="all":
            continue
        line(names[item["expert"]],item["n"],item["requests"],item["calls_per_trajectory"],
             item["seconds_per_request"],item["mean_trajectory_seconds"],item["median_trajectory_seconds"])
    batch=costs[0]
    mm,ss=divmod(int(float(batch["batch_seconds"])),60)
    rows.append(f'\n两张 GPU 各常驻一份 Qwen，每张卡最多同时处理三条轨迹。整批耗时 {mm} 分 {ss} 秒，平均每 {batch["batch_seconds_per_trajectory"]} 秒完成一条。单条耗时从回放开始算到最后一个窗口完成，包括模型等待及本地读图、记录开销。没有计入加载模型和生成原始导航轨迹的时间。[均值统计]({group}_means.csv)')
    rows.append("\n### 统计范围和时点\n")
    header("口径","失败组比例的 95% 重抽样范围","成功组比例的 95% 重抽样范围","途中首报时已超 2 米 / 途中首报","途中越界时有报警 / 存在越界窗口")
    for r in full:
        bands=[next(band for band in intervals if band["original"]==label and
                    band["mode"]==r["mode"] and band["when"]=="any") for label in ("failure","success")]
        line(modes[r["mode"]],*[band["low"]+"% ～ "+band["high"]+"%" for band in bands],
             r["early_at_over"]+"/"+r["early"],r["any_early_over"]+"/"+r["observable"])
    rows.append("\n比例范围按指令成组重抽样，未校正同一场景内不同指令的相关性。超过 2 米指当前点到最近参考路径点的最短可走距离，只做事后核查。若同一轨迹报警后继续前进，最后一列也计入后续窗口与越界同时发生的报警。")
    rows.append(f'\n{cost["complete"]} 条共发出 {cost["calls"]} 次模型请求，包含 {cost["retries"]} 次失败后重试，复用 {cost["reused"]} 次。平均每条 {cost["calls_per_route"]} 次。单次请求耗时中位数 {cost["request_p50"]} 秒，第 95 百分位 {cost["request_p95"]} 秒。按窗口末帧评价首报，未验证在线延迟。')
    rows.append(f'\n[汇总]({group}_scores.csv) · [每条轨迹的记录]({group}_cases.csv) · [重抽样]({group}_intervals.csv) · [请求类型]({group}_requests.csv) · [计时]({group}_timing.csv)')
    return "\n".join(rows)+"\n"


if __name__=="__main__":
    cohort=sys.argv[1]
    assert cohort in ("C","RxR")
    (HERE/(cohort+"_report.md")).write_text(display(cohort))

