"""Export a completed, audited run. Only aggregate metrics and numeric episode rows leave the workspace."""
import csv
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from score import HERE, ROOT, OUT, DEV, NATIVE, read, write_csv

TRIAL=OUT.parent/'run_20261218_sol_filtered_01'
NAME='evorecoverynav_streamvln_opennav100_v2_20261218_01'
SITE=ROOT/'outputs/visualization_publishing'/NAME
BASE='http://134.175.18.101/vln/'+NAME
DOC='EvoRecoveryNav_Codex_V1-V10_OpenNav100.md'


def csv_rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def pct(k,n):
    return f'{k}/{n}（{k/n:.1%}）'


def report(s):
    a,b=s['native'],s['v2']
    assert s['n']==100
    diff=b['success']-a['success']
    cases=len(s['recovered'])-len(s['lost'])
    assert diff==cases
    sense='增加' if diff>=0 else '减少'
    outcome=(f"原版 {pct(a['success'],100)}，加入 V2 后 {pct(b['success'],100)}，成功率净{sense} {abs(diff)} 个百分点。"
             f"平均 SPL 从 {a['spl']:.4f} 变到 {b['spl']:.4f}。有 {len(s['recovered'])} 条由失败变成功，"
             f"{len(s['lost'])} 条由成功变失败。")
    summary=[]
    for label,stats in [('全部 100 条',s),('原留出 50 条',s['groups']['reserved_50']),
                       ('专项测验 9 条',s['groups']['reserved_hard_9']),('开发难例 17 条',s['groups']['development_17']),
                       ('原开发 50 条',s['groups']['development_50'])]:
        a,b,n=stats['native'],stats['v2'],stats['n']
        summary.append(f"| {label} | {pct(a['success'],n)} | {a['spl']:.4f} | {pct(b['success'],n)} | "
                       f"{b['spl']:.4f} | {len(stats['recovered'])} | {len(stats['lost'])} |")
    base=('从第 0 帧到首次实际接管前，对照原版核对 RGB、已执行动作、待执行提案和剩余预算。未接管的任务核对到终局。'
          f"共 {100-len(s['prefix_discrepancies'])}/100 条符合。")
    if s['prefix_discrepancies']:
        base+=' 有差异的任务为 '+'、'.join(s['prefix_discrepancies'])+'，保留在整组分母中。'
    audit=(f"**实际调用。** {s['with_alert']} 条触发 Codex 复核，{s['with_intervention']} 条发生接管，"
           f"{s['with_motion']} 条发生外部移动。累计 {s['alerts']} 次复核、{s['interventions']} 次接管，"
           f"其中 {s['zero_moves']} 次为原地接管。外部执行 {s['external']} 步，含 {s['external_turns']} 次转向和 "
           f"{s['external_forward']} 次前进尝试。试读 {s['probes']} 次。\n\n"
           f"三路使用独立的仿真器和常驻专家，共享一个 Qwen 监督服务。从第一条开始到最后评分用时 {s['elapsed_s']/3600:.2f} 小时。"
           f"单条用时中位数 {s['wall_s_median']:.1f} 秒。实际用时含排队与通信。\n\n{base}")
    if s['codex_errors']:
        audit+=f" 另有 {s['codex_errors']} 条 Codex RPC 异常事件，详见运行记录。"
    pilot=csv_rows(TRIAL/'pilot_sol02_sol01_sol03_sol04_sol05_sol06_sol07_sol00_summary.csv')
    names={'sol01':'V1 | 运行基础控制器','sol02':'V2 | 精简交还指令并明确停点',
           'sol03':'V3 | 禁用外部移动','sol04':'V4 | 禁用试读','sol05':'V5 | 等出口可区分后交还',
           'sol06':'V6 | 给历史帧标出净转向','sol07':'V7 | 外部只能旋转','sol00':'V2 复测 | 保持代码不变'}
    table=['| 原版 R2 | 直接导航 | 0/8（0%） | 0 | 0 | 0 | 520 |']
    for key,title in names.items():
        row=next(r for r in pilot if r['version']==key)
        assert row['n']=='8'
        table.append(f"| {title} | {pct(int(row['success']),8)} | {float(row['spl']):.4f} | {row['moves']} | {row['probes']} | {row['steps']} |")
    text=(HERE/'report_template.md').read_text()
    for name,value in dict(BASE=BASE,OUTCOME=outcome,SUMMARY_ROWS='\n'.join(summary),AUDIT=audit,
                           PILOT_ROWS='\n'.join(table)).items():
        text=text.replace('@'+name+'@',value)
    assert '@' not in text
    return text


def export():
    s=read(OUT/'summary.json')
    rows=csv_rows(OUT/'paired.csv')
    assert s['n']==len(rows)==100 and len({r['episode'] for r in rows})==100
    groups=[set(f.read_text().split()) for f in (HERE/'episodes.txt',DEV/'confirm.txt',
            NATIVE/'reserved_shared/hard_test.txt', NATIVE/'screen/development.txt', DEV/'development.txt')]
    assert list(map(len,groups))==[100,50,9,17,50]
    fields=('episode seed before after base_spl spl prefix_match first_alarm alerts decisions interventions '
            'external_each external external_forward external_turns first_control_to_score_s zero_moves probes '
            'steps baseline_steps requests total_s native_s sol_full_success sol_full_spl sol_full_steps '
            'sol_full_seconds checks_after_handback codex_errors').split()
    data=[]
    for r in rows:
        assert r['episode'].isdigit()
        data.append(dict(id=r['episode'],groups=[j for j,g in enumerate(groups) if r['episode'] in g],
                    b=int(r['before']),v=int(r['after']),bs=float(r['base_spl']),vs=float(r['spl']),
                    a=int(r['alerts']),n=int(r['interventions']),m=int(r['external']),
                    moves=r['external_each'].replace(' ',' + '),steps=int(r['steps']),s=float(r['total_s']),
                    **{'from':float(r['first_control_to_score_s']) if r['first_control_to_score_s'] else None}))
    site=(HERE/'page.html').read_text().replace('@DOC@',DOC).replace('@DATA@',json.dumps(data,separators=(',',':')))
    guide=report(s)
    SITE.mkdir(parents=True,exist_ok=False)
    (SITE/'index.html').write_text(site)
    (SITE/DOC).write_text(guide)
    (HERE/DOC).write_text(guide)
    write_csv(SITE/'OpenNav100.csv',[{k:r[k] for k in fields} for r in rows])
    with ZipFile(SITE/'Results.zip','x',compression=ZIP_DEFLATED) as z:
        for name in [DOC,'OpenNav100.csv','index.html']:
            z.write(SITE/name,name)
        for name,src in [('development_cases.csv','cases.csv'),('development_decisions.csv','decisions.csv'),
                         ('qwen_development.csv','development_H9_H15_sol02.csv')]:
            z.write(TRIAL/src,name)
    print(SITE)
    print(guide[:900])


if __name__=='__main__':
    export()
