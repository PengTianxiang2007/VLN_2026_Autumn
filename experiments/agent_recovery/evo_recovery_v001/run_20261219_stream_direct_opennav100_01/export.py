"""Static summary of the three StreamVLN runs. No image, instruction or session content."""
import csv
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from score import HERE, ROOT, OUT, DEV, read, write_csv

NAME='evorecoverynav_streamvln_direct_opennav100_20261219_01'
SITE=ROOT/'outputs/visualization_publishing'/NAME
BASE='http://134.175.18.101/vln/'+NAME
DOC='EvoRecoveryNav_StreamVLN_Direct_OpenNav100.md'
FIELDS=('episode seed before base_spl baseline_steps native_s v2_after v2_spl after spl change vs_v2 '
        'prefix_match v2_prefix_match first_alarm v2_first_alarm same_first_frame same_first_prefix '
        'first_alarm_kind v2_first_option v2_alerts alerts v2_interventions interventions '
        'v2_decisions decisions v2_probes probes v2_zero_moves zero_moves v2_external_each external_each '
        'v2_external external external_turns external_forward v2_first_control_to_score_s '
        'first_control_to_score_s v2_steps steps v2_total_s total_s v2_requests requests checks_after_handback '
        'reviews raw_alarm_count alarms_while_external alarms_after_limit timeline codex_errors '
        'sol_full_success sol_full_spl sol_full_steps sol_full_seconds').split()


def sr(a,n):
    return f"{a['success']}/{n}（{a['sr']:.1%}） · {a['spl']:.4f}"


def report(s):
    groups=s['groups']
    lines=['# OpenNav-100 · StreamVLN 报警后直接接管','',
        f'[交互结果]({BASE}/index.html) · [逐条比较]({BASE}/OpenNav100.csv) · [离线资料]({BASE}/Results.zip)','',
        f"直接接管版成功 {s['direct']['success']}/100，平均 SPL {s['direct']['spl']:.4f}。"
        f"相对 V2，新成功 {len(s['wins_vs_v2'])} 条，转为失败 {len(s['losses_vs_v2'])} 条，净变化 "
        f"{s['direct']['success']-s['v2']['success']:+d} 个百分点，平均 SPL 变化 {s['direct']['spl']-s['v2']['spl']:+.4f}。",'',
        '运行日期为 2026-12-19 UTC。每条从起点独立实跑。原版取 R2，V2 取 12 月 18 日全量在线评测。三版使用同一 StreamVLN、任务 ID、seed 100 与总预算 500 步。两种恢复版均用 M192、Qwen 在线监督和 gpt-6.2-sol high，最多接管 3 次，每次至多 24 个外部动作。两版均无 RSI，交还后继续监督。','',
        '## 实际改变的行为','',
        'V2 先看证据，允许沿用原队列，也能试读专家再决定。直接接管版在每次允许接管的报警时立即移交控制权，Codex 可零步交还，也可实际移动。交还时提交剩余指令，清空旧状态，从当前观测重启专家。已提交的动作不可撤销。提前试读与沿用队列同时被移除，本次比较无法分离二者单独的贡献。','',
        '## 各组成功率和平均 SPL','',
        '| 任务组 | 原版 SR · SPL | V2 SR · SPL | 直接接管 SR · SPL | 比 V2 多成功 | 比 V2 少成功 |',
        '|---|---|---|---|---:|---:|']
    for label,k in [('全部',None),('原开发','development_50'),('原留出','reserved_50'),('相同首次报警前缀','same_alarm'),
                    ('V2 首次放行','v2_first_continue'),('V2 首次实际接管','v2_first_takeover'),
                    ('本版首次在拟停时报警','stop_first'),('本版首次在行进中报警','navigation_first')]:
        a=s if k is None else groups[k]
        if not a['n']:
            continue
        lines.append(f"| {label} | "+' | '.join(sr(a[b],a['n']) for b in ['native','v2','direct'])+
                     f" | {len(a['wins_vs_v2'])} | {len(a['losses_vs_v2'])} |")
    alarm=groups['alert']
    denom=alarm['n']-alarm['native']['success']
    rate=f"{len(alarm['recovered'])}/{denom}（{len(alarm['recovered'])/denom:.1%}）" if denom else '无适用任务'
    lines+=['',f"全部按任务去重，平均 SPL 计入失败。原留出仅指本轮恢复选版划分。除原开发和原留出外，分组可能重叠。"
           f"两版均报警 {s['both_alert']} 条，其中原生前缀和首个报警时的提案、观测及剩余预算均相同的有 {s['matching_alarm_prefixes']} 条。"
           f"首次报警帧或是否报警不同的有 {len(s['different_first_frame'])} 条，保留在全量统计内。",'',
           '## 接管结果与代价','',
           f"本版触发接管 {alarm['n']} 条，最终成功 {alarm['direct']['success']} 条。原版失败且触发接管的任务中救回 {rate}。"
           f"相对原版总计救回 {len(s['recovered'])} 条，误伤 {len(s['lost'])} 条。"
           f"其中仅原地接管的有 {groups['stationary_only']['n']} 条，有外部移动的有 {groups['motion']['n']} 条。",'',
           '| 版本 | 报警任务 | 接管任务 | 接管次数 | 零步次数 | 试读 | 外部动作 | 总步数 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|',
           f"| V2 | {s['v2_alarm_cases']} | {s['v2_control_cases']} | {s['v2_interventions']} | {s['v2_zero_moves']} | {s['v2_probes']} | {s['v2_external']} | {s['v2_steps']} |",
           f"| 直接接管 | {s['with_alert']} | {s['with_intervention']} | {s['interventions']} | {s['zero_moves']} | {s['probes']} | {s['external']} | {s['steps']} |",'',
           f"在线共 {s['reviews']} 次监督判断，其中 {s['raw_alarm_count']} 次报警。恢复中 {s['alarms_while_external']} 次、达到三次上限后 {s['alarms_after_limit']} 次不再嵌套或新增接管。"
           f"外部动作为 {s['external_forward']} 次前进尝试和 {s['external_turns']} 次转向。"
           f"有 {s['with_recheck']} 条在交还后产生了新的监督记录，{s['terminated_by_expert']} 条由专家提交 STOP。"
           f"三路并行总耗时 {s['elapsed_s']/60:.1f} 分钟，单条中位数 {s['wall_s_median']:.1f} 秒。",'',
           f"原版前缀匹配 {100-len(s['prefix_discrepancies'])}/100 条。通信异常 {s['codex_errors']} 次，重复使用历史监督响应 {s['reused']} 次。"
           '结果为同任务的独立运行，报警未经过人工偏航标注。','']
    for label,k in [('相对 V2 新成功','wins_vs_v2'),('相对 V2 转为失败','losses_vs_v2'),
                    ('相对原版救回','recovered'),('相对原版误伤','lost')]:
        lines.append('- '+label+'的 ID 为 '+('、'.join(sorted(s[k],key=int)) or '无')+'。')
    lines+=['','## 逐条表','',
            'before 与 base_spl 为原版。v2_ 前缀表示 V2，after 与 spl 为直接接管版。external_each 逐次记录外部动作，0 表示立即交还。first_control_to_score_s 含首次接管到评分的全部时间。same_first_prefix 在两版均报警时比较首报前缀。sol_full 字段保留 NA，没有同条件的 Sol 完全代走对照。','',
            'timeline 是直接接管版按帧记录的监督与控制权变化。S 为拟 STOP，! 为报警，T 为接管，H 为交还。decisions 是按帧记录的实际行为，A 表示沿用队列，仅 V2 允许。B 与 C 为原地交还时保留或更改指令，EB 与 EC 为移动后交还时保留或更改指令。这些标签由执行结果归类，直接接管版仅提供一个交还接口。','']
    return '\n'.join(lines)


def export():
    s=read(OUT/'summary.json')
    with (OUT/'paired.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert s['n']==len(rows)==len({r['episode'] for r in rows})==100
    assert s['alerts']==s['interventions'] and not s['probes'] and not s['choices'].get('A')
    hold=set((DEV/'confirm.txt').read_text().split())
    def sec(x):
        return float(x) if x else None
    public=[]
    data=[]
    for r in rows:
        i=r['episode']
        assert i.isdigit() and r['seed']=='100' and not set(r['timeline'])-set('0123456789 !STH')
        g=[0,1 if i in hold else 2]
        if r['same_first_prefix']=='1':
            g.append(3)
        if r['v2_first_option']!='none':
            g.append(4 if r['v2_first_option']=='A' else 5)
        public.append({**{k:r[k] for k in FIELDS},'split':'reserved' if i in hold else 'development'})
        data.append(dict(id=i,groups=g,b=int(r['before']),bs=float(r['base_spl']),v=int(r['v2_after']),
                   vs=float(r['v2_spl']),d=int(r['after']),ds=float(r['spl']),trace=r['timeline'],
                   a=int(r['alerts']),va=int(r['v2_alerts']),n=int(r['interventions']),vn=int(r['v2_interventions']),
                   m=int(r['external']),vm=int(r['v2_external']),z=int(r['zero_moves']),vz=int(r['v2_zero_moves']),
                   p=int(r['probes']),vp=int(r['v2_probes']),steps=int(r['steps']),vsteps=int(r['v2_steps']),
                   moves=r['external_each'].replace(' ',' + '),vmoves=r['v2_external_each'].replace(' ',' + '),
                   time=sec(r['first_control_to_score_s']),vtime=sec(r['v2_first_control_to_score_s'])))
    guide=report(s)
    site=(HERE/'page.html').read_text().replace('@DOC@',DOC).replace('@DATA@',json.dumps(data,separators=(',',':')))
    SITE.mkdir(parents=True,exist_ok=False)
    (SITE/'index.html').write_text(site)
    (SITE/DOC).write_text(guide)
    (HERE/DOC).write_text(guide)
    write_csv(SITE/'OpenNav100.csv',public)
    with ZipFile(SITE/'Results.zip','x',compression=ZIP_DEFLATED) as z:
        for filename in [DOC,'OpenNav100.csv','index.html']:
            z.write(SITE/filename,filename)
    print(SITE)


if __name__=='__main__':
    export()
