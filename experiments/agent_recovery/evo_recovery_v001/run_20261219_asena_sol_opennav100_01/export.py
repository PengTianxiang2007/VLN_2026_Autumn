"""Publish only scores, counters, IDs and numeric timing markers. No instructions, images or session logs."""
from collections import Counter
import json
from statistics import mean, median
from zipfile import ZipFile, ZIP_DEFLATED
from score import HERE, ROOT, OUT, DEV, read, write_csv
from breakdown import PREVIOUS, csv_rows

NAME='evorecoverynav_asena_opennav100_v2_20261219_01'
SITE=ROOT/'outputs/visualization_publishing'/NAME
BASE='http://134.175.18.101/vln/'+NAME
DOC='EvoRecoveryNav_ASENA_V2_OpenNav100.md'
EXPERTS={'asenavln':'ASENA-VLN-4B','streamvln':'StreamVLN'}
RUNS={'asenavln':OUT,'streamvln':PREVIOUS}
COLS=('expert episode seed before after base_spl spl prefix_match first_alarm alerts decisions interventions '
      'external_each external external_forward external_turns first_control_to_score_s zero_moves probes '
      'steps baseline_steps requests total_s native_s sol_full_success sol_full_spl sol_full_steps '
      'sol_full_seconds checks_after_handback codex_errors').split()
EVENTS=('reviews first_alarm_kind raw_alarm_count controller_reviews alarms_while_external alarms_after_limit timeline').split()


def rate(k,n):
    return f'{k}/{n}（{k/n:.1%}）' if n else '无适用任务'


def metric(x):
    return rate(x['success'],x['n'])+f" · {x['spl']:.4f}"


def values(a,key):
    return metric(dict(**a[key],n=a['n']))


def timings(s):
    total=int(s['elapsed_s'])
    return f"{total//3600} 小时 {total%3600//60} 分 {total%60} 秒"


def read_run(expert):
    path=RUNS[expert]
    s=read(path/'summary.json')
    split=set((DEV/'confirm.txt').read_text().split())
    development=set((DEV/'development.txt').read_text().split())
    assert not development&split and len(split)==len(development)==50
    logs={r['episode']:r for r in csv_rows(OUT/(expert+'_timeline.csv'))}
    rows=csv_rows(path/'paired.csv')
    assert len(rows)==len(logs)==s['n']==100 and len({r['episode'] for r in rows})==100
    assert set(logs)==set((HERE/'episodes.txt').read_text().split())==split|development
    public=[]
    data=[]
    for r in rows:
        i=r['episode']
        assert i.isdigit() and r['seed']=='100' and r['expert']==expert
        trace=logs[i]
        assert not trace['issues'] and trace['controller_reviews']==r['alerts']
        assert not set(trace['timeline'])-set('0123456789 !STH')
        group='reserved' if i in split else 'development'
        public.append({**{k:r[k] for k in COLS},'split':group,**{k:trace[k] for k in EVENTS}})
        data.append(dict(id=i,groups=[0,1 if i in split else 2],
              b=int(r['before']),v=int(r['after']),bs=float(r['base_spl']),vs=float(r['spl']),
              a=int(r['alerts']),n=int(r['interventions']),m=int(r['external']),
              moves=r['external_each'].replace(' ',' + '),steps=int(r['steps']),s=float(r['total_s']),
              trace=trace['timeline'],**{'from':float(r['first_control_to_score_s']) if r['first_control_to_score_s'] else None}))
    return s,public,data


def expert_report(expert,s,rows,t):
    label=EXPERTS[expert]
    a=t['alarm']
    f=t['intervention']
    net=s['v2']['success']-s['native']['success']
    lines=[f'## {label}', '',
           f"原版 {values(s,'native')}，V2 {values(s,'v2')}。成功率变化 {net:+d} 个百分点，平均 SPL 变化 {s['v2']['spl']-s['native']['spl']:+.4f}。"
           f"救回 {len(s['recovered'])} 条，误伤 {len(s['lost'])} 条。",'',
           f"**报警的 {a['n']} 条里，原版失败 {a['native_failed']} 条，最终救回 {rate(a['rescued'],a['native_failed'])}。** "
           f"报警后最终成功 {rate(a['online_succeeded'],a['n'])}，其中 {a['both_succeeded']} 条原版已成功。"
           f"实际接管且原版失败的任务中，救回 {rate(f['rescued'],f['native_failed'])}。",'',
           '| 范围 | 原版 SR · SPL | V2 SR · SPL | 救回 | 误伤 | 报警任务 | 接管任务 |',
           '|---|---|---|---:|---:|---:|---:|']
    for scope,obj in [('全部',s),('原开发',s['groups']['development_50']),('原留出',s['groups']['reserved_50'])]:
        lines.append(f"| {scope} | {values(obj,'native')} | {values(obj,'v2')} | {len(obj['recovered'])} | {len(obj['lost'])} | {obj['with_alert']} | {obj['with_intervention']} |")
    lines+=['','### 按报警和接管方式拆分','',
            '| 独立任务 | 条数 | 原版 SR · SPL | V2 SR · SPL | 救回 | 误伤 | 两版成功 | 两版失败 |',
            '|---|---:|---|---|---:|---:|---:|---:|']
    for name,key in [('从未报警','no_alarm'),('报警后只放行','alarm_continue_only'),
                     ('只在原地接管','stationary_only'),('有外部动作','motion')]:
        v=t[key]
        n=v['n']
        if n:
            lines.append(f"| {name} | {n} | {rate(v['native_succeeded'],n)} · {v['native_spl']:.4f} | {rate(v['online_succeeded'],n)} · {v['v2_spl']:.4f} | {v['rescued']} | {v['regressed']} | {v['both_succeeded']} | {v['both_failed']} |")
    lines+=['',f"原版失败的任务中，有 {rate(a['native_failed'],t['all']['native_failed'])} 触发报警。"
            f"原版成功的任务中，有 {rate(a['native_succeeded'],t['all']['native_succeeded'])} 触发报警。"
            f"V2 最终失败 {t['all']['online_failed']} 条。其中 {t['no_alarm']['both_failed']} 条始终未报警，"
            f"{t['alarm_continue_only']['both_failed']} 条报警后始终放行，{f['both_failed']} 条接管后仍然失败，"
            f"{t['all']['regressed']} 条由原版成功变为失败。",'',
            '| 首次报警时机 | 条数 | 原版失败 | 救回 | 误伤 | V2 最终成功 |',
            '|---|---:|---:|---:|---:|---:|']
    for name,key in [('行进中','first_navigation'),('专家提出 STOP 时','first_stop')]:
        v=t[key]
        lines.append(f"| {name} | {v['n']} | {v['native_failed']} | {v['rescued']} | {v['regressed']} | {v['online_succeeded']} |")
    lines+=['','### 接管次数与成本','',
            '| 每条实际接管次数 | 任务数 | 原版失败 | 救回 | 误伤 | V2 成功 | 外部总步数 |',
            '|---:|---:|---:|---:|---:|---:|---:|']
    for i in range(4):
        v=t['interventions_'+str(i)]
        lines.append(f"| {i} | {v['n']} | {v['native_failed']} | {v['rescued']} | {v['regressed']} | {v['online_succeeded']} | {v['moves']} |")
    def total(k):
        return sum(int(r[k]) for r in rows)
    choices=Counter(item.split(':')[1] for r in rows for item in r['decisions'].split())
    assert sum(choices.values())==s['alerts']
    delay=[float(r['first_control_to_score_s']) for r in rows if r['first_control_to_score_s']]
    time_note=(f"首次接管至最终评分平均 {mean(delay):.1f} 秒，中位数 {median(delay):.1f} 秒。" if delay else '')
    extra='ASENA 耗时含同机依次执行的两版。' if expert=='asenavln' else 'StreamVLN 耗时只含 V2，原版取已完成的 R2。'
    lines+=['',f"- Qwen 请求 {s['requests']} 次，形成 {total('reviews')} 次监督判断，其中 {total('raw_alarm_count')} 次标为报警。"
            f"扣除恢复中 {total('alarms_while_external')} 次和已达接管上限后 {total('alarms_after_limit')} 次，实际交给 Codex 复核 {s['alerts']} 次。",
            f"- 放行 {choices['A']} 次，同指令原地重启 {choices['B']} 次，原地改写 {choices['C']} 次，移动后按同指令交还 {choices['EB']} 次、按改写指令交还 {choices['EC']} 次。累计试读 {s['probes']} 次，外部动作 {s['external']} 步，含 {s['external_turns']} 次转向、{s['external_forward']} 次前进尝试。",
            f"- 原版累计 {s['baseline_steps']} 步，V2 共 {s['steps']} 步。V2 单条用时中位数 {s['wall_s_median']:.1f} 秒。{time_note}并行运行耗时 {timings(s)}。{extra}",
            f"- 从起点到首次实际接管前，或无接管时至终局，RGB、计划、动作和预算与配对原版相符的有 {100-len(s['prefix_discrepancies'])}/100 条。共 {s['with_intervention']} 条实际接管，{s['with_recheck']} 条在交还后继续产生监督记录。{s['terminated_by_expert']} 条由专家提交 STOP。"]
    if s['prefix_discrepancies']:
        lines.append('- 差异任务仍在分母内，ID 为 '+'、'.join(s['prefix_discrepancies'])+'。')
    if s['codex_errors'] or s['invalid']:
        lines.append(f"- 记录到 {s['codex_errors']} 次 Codex 通信异常，{s['invalid']} 次无效监督响应。")
    for lab,key in [('救回','recovered'),('误伤','lost')]:
        lines.append('- '+lab+'的任务 ID 为 '+('、'.join(sorted(s[key],key=int)) or '无')+'。')
    return '\n'.join(lines)


def export():
    stats=read(OUT/'breakdown.json')
    assert (PREVIOUS/'policy.json').read_bytes().replace(b'StreamVLN',b'ASENA-VLN')==(OUT/'policy.json').read_bytes()
    assert read(PREVIOUS/'launch.json')['ids']==read(OUT/'launch.json')['ids']
    records,graph,parts=[],[],[]
    for key in EXPERTS:
        s,rows,items=read_run(key)
        records.extend(rows)
        graph.append(items)
        parts.append(expert_report(key,s,rows,stats[key]))
    assert len(records)==200 and len(set((r['expert'],r['episode'],r['seed']) for r in records))==200
    guide=f"""# OpenNav-100 · ASENA-VLN-4B 与 StreamVLN 的在线恢复

[交互结果]({BASE}/index.html) · [逐任务数据]({BASE}/OpenNav100.csv) · [报告与表格]({BASE}/Results.zip)

2026-12-19 UTC。ASENA-VLN-4B 沿用 12 月 18 日在 StreamVLN 上选定的 Codex V2。提示和试读工具说明只换了专家名称。两套评测使用相同 100 个任务、相同预算与同一套 M192 在线监督和单路线记忆。每一版均从起点运行，交还后继续监督。无 RSI、无跨任务写回。

**如何读表。** 成功率按任务计，同一个任务多次报警只计一次。平均 SPL 包含失败的零分。救回指同任务、同 seed 的原版失败、V2 成功，误伤为相反变化。两次均独立运行，无法直接推断某一次接管的因果收益。报警代表监督器识别出风险，缺少人工偏航标注，因此分别统计原版失败覆盖率与报警后的救回率。

{parts[0]}

{parts[1]}

## 运行协议与数据说明

- 场景和任务顺序相同。ASENA 原版与 V2 使用同卡独立重置，StreamVLN 对照使用前一轮原版 R2。两位专家在各自原生的输入和控制器配置下运行。原开发与原留出各 50 条，沿用选版前的划分。原留出仅针对该轮恢复选版，整个 100 条包含开发任务。
- 专家按原生机制生成动作。Qwen3.8-27B-FP8 在检查点和拟停时读取已发生的轨迹并更新记忆，Codex gpt-6.2-sol high 在报警后查看图像、记忆与专家提案，可选择放行、重启、改写，或真实移动后再交还。试读不向环境提交动作。首段与后续共用 seed 100 和 500 步任务预算，至多接管三次，每次最多 24 个外部动作。拟停撤销发生在提交前。外部控制器无权提交 STOP。
- 两位专家各有 100 条逐帧核对记录。逐一核对监督判断所用的帧与事件日志当时已发生的最后一帧，再比较在线判断序列与最终保存的时序记忆。记忆随行动更新，结束时写入文件。
- CSV 每行对应一个专家、一条任务。before、after 为成功标记，base_spl、spl 为原版与 V2 的 SPL。alerts 是进入 Codex 的复核次数，raw_alarm_count 为监督器原始报警次数，interventions 为实际接管次数，external_each 是每次接管的步数，first_control_to_score_s 为首次实际接管至评分的秒数。同条件 Sol 完全代走的四项记录均为 NA。
- timeline 按发生顺序列出对应帧号。无后缀表示普通监督，S 表示拟停审核，! 表示报警，T 表示接管，H 表示交还。decisions 按帧列出处理方式，A 表示放行，B 表示同指令原地重启，C 表示原地改写重启，EB 和 EC 表示移动后按相同或改写指令交还。复核、试读和接管是不同事件。接管次数分组是运行后的描述，不能用于证明限制接管次数会增加或降低成功率。
"""
    site=(HERE/'page.html').read_text().replace('@DOC@',DOC).replace('@DATA@',json.dumps(graph,separators=(',',':')))
    SITE.mkdir(parents=True,exist_ok=False)
    (SITE/'index.html').write_text(site)
    (SITE/DOC).write_text(guide)
    (HERE/DOC).write_text(guide)
    write_csv(SITE/'OpenNav100.csv',records)
    with ZipFile(SITE/'Results.zip','x',compression=ZIP_DEFLATED) as z:
        for filename in [DOC,'OpenNav100.csv','index.html']:
            z.write(SITE/filename,filename)
        z.write(OUT/'alarm_summary.csv','alarm_summary.csv')
    print(SITE)


if __name__=='__main__':
    export()
