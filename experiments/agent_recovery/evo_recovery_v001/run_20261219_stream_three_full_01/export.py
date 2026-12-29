"""Export only episode metrics and public protocol details, never controller conversations."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import csv
import json
import re
import sys
from collections import Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
DEV=HERE.parent/'run_20261218_m192_01'
TUNE=HERE.parent/'run_20261219_stream_three_tune_01'
TRIALS=OUT.parent/TUNE.name
NATIVE=OUT.parent/'run_20261218_native_repeat_01'
sys.path.insert(0,str(TUNE))
from study import read,write_csv,evaluator

NAME='evorecoverynav_streamvln_three_modes_opennav100_20261219_01'
SITE=ROOT/'outputs/visualization_publishing'/NAME
BASE='http://134.175.18.101/vln/'+NAME
DOC='EvoRecoveryNav_StreamVLN_Three_Options_OpenNav100.md'
FIELDS=('episode seed before base_spl baseline_steps native_s v2_after v2_spl direct_after direct_spl '
        'after spl change vs_v2 vs_direct prefix_match v2_prefix_match direct_prefix_match '
        'first_alarm v2_first_alarm direct_first_alarm first_alarm_kind same_first_frame same_first_prefix '
        'same_direct_alarm same_direct_prefix v2_alerts direct_alerts alerts v2_interventions direct_interventions '
        'interventions v2_decisions direct_decisions decisions v2_probes direct_probes probes v2_zero_moves '
        'direct_zero_moves zero_moves v2_external_each direct_external_each external_each v2_external '
        'direct_external external external_turns external_forward v2_first_control_to_score_s direct_first_control_to_score_s '
        'first_control_to_score_s v2_steps direct_steps steps v2_total_s direct_total_s total_s v2_requests '
        'direct_requests requests checks_after_handback reviews raw_alarm_count alarms_while_external '
        'alarms_after_limit timeline codex_errors sol_full_success sol_full_spl sol_full_steps sol_full_seconds').split()
STAGES={'pilot':'初筛','expand':'扩展','both':'合计'}
MODELS=[('原版','native'),('V2','v2'),('直接接管','direct'),('三选项','modes')]


def format_score(s,key):
    if not s['n']:
        return '—'
    m=s[key]
    return f"{m['success']}/{s['n']}（{m['sr']:.1%}） · {m['spl']:.4f}"


def development():
    groups=[]
    for v in ['t1','t2','t3']:
        for stage,tag,n in [('pilot',v+'_pilot',8),('expand',v+'_expand',9),('both',v+'_pilot+'+v+'_expand',17)]:
            f=TRIALS/tag/'summary.json'
            if f.exists():
                s=read(f)
                assert s['n']==n
                groups.append(dict(variant=v.upper(),stage=stage,n=n,success=s['modes']['success'],
                     sr=s['modes']['sr'],spl=s['modes']['spl'],moves=s['external'],probes=s['probes'],
                     native_success=s['native']['success'],native_spl=s['native']['spl'],
                     v2_success=s['v2']['success'],v2_spl=s['v2']['spl'],
                     direct_success=s['direct']['success'],direct_spl=s['direct']['spl']))
    return groups


def breakdown(rows):
    screen=NATIVE/'screen'
    sets={'pilot':screen/'pilot.txt','expand':screen/'expand.txt','hard_test':NATIVE/'reserved_shared/hard_test.txt'}
    segments={k:set(f.read_text().split()) for k,f in sets.items()}
    assert [len(a) for a in segments.values()]==[8,9,9] and len(set.union(*segments.values()))==26
    assert set.union(*segments.values())<=set((DEV/'development.txt').read_text().split())
    assert len(rows)==100 and len({r['episode'] for r in rows})==100
    for ids in segments.values():
        assert ids<={r['episode'] for r in rows}
    sub={k:evaluator.summarize([read(OUT/'comparison'/(i+'.json')) for i in sorted(ids,key=int)])
         for k,ids in segments.items()}
    return segments,sub


def public_data(rows,segments):
    hold=set((DEV/'confirm.txt').read_text().split())
    data,public=[],[]
    for r in rows:
        i=r['episode']
        assert i.isdigit() and r['seed']=='100' and not set(r['timeline'])-set('0123456789 !STH')
        assert all(re.fullmatch(r'[0-9]+:(A|EC|C)',item) for item in r['decisions'].split())
        groups=[0,1 if i in hold else 2]
        if r['same_first_prefix']=='1':
            groups.append(3)
            if r['same_direct_prefix']=='1':
                groups.append(4)
        if int(r['alerts']):
            groups.append(5)
        segment=next((k for k,v in segments.items() if i in v),'')
        if segment:
            groups.append(6+list(segments).index(segment))
        rec={k:r[k] for k in FIELDS}
        assert not any(v.startswith(('=','@','+','-')) and not re.fullmatch(r'-[0-9.]+',v) for v in rec.values())
        public.append(dict(rec,split='reserved' if i in hold else 'development',hard_subset=segment))
        info=dict(id=i,groups=groups,b=int(r['before']),bs=float(r['base_spl']),v=int(r['v2_after']),
                  vs=float(r['v2_spl']),x=int(r['direct_after']),xs=float(r['direct_spl']),d=int(r['after']),
                  ds=float(r['spl']),trace=r['timeline'],options=[d.split(':') for d in r['decisions'].split()])
        for code,prefix in [('v','v2_'),('x','direct_'),('','')]:
            for short,key in [('a','alerts'),('n','interventions'),('p','probes'),('m','external'),
                              ('z','zero_moves'),('steps','steps')]:
                info[code+short]=int(r[prefix+key])
            info[code+'moves']=r[prefix+'external_each'].replace(' ',' + ')
            t=r[prefix+'first_control_to_score_s']
            info[code+'time']=float(t) if t else None
        data.append(info)
    return public,data


def access():
    """Count explicit reads once per decision even after a transport retry."""
    counts=Counter()
    for marker in (OUT/'episodes').glob('episode-*/scored.json'):
        root=marker.parent
        for folder in root.glob('alarm-*'):
            calls=[json.loads(line) for f in folder.glob('try-*/context.jsonl') for line in f.read_text().splitlines()]
            # Requests made after the one committed handoff get only an idempotent acknowledgement.
            used=Counter(x.get('tool') for x in calls if 'error' not in x and
                         x.get('result',{}).get('message')!='Already handed off. End turn now.')
            assert used['observe'] and used['handoff']==1
            counts['reviews']+=1
            counts['memory']+=bool(used['memory'])
            counts['moved']+=bool(used['move'])
            counts['both']+=bool(used['memory'] and used['move'])
    return counts


def export():
    s=read(OUT/'summary.json')
    selection=read(TUNE/'selection.json')
    assert selection['variant']==read(OUT/'launch.json')['variant']
    assert read(OUT/'policy.json')==read(TRIALS/(selection['variant']+'_expand')/'policy.json')
    assert s['n']==100 and s['choices'].get('C',0)==s['zero_moves']
    isolation=read(OUT/'isolation_audit.json')
    assert isolation['complete']==100 and isolation['sessions']==s['sessions']
    with (OUT/'paired.csv').open() as f:
        rows=list(csv.DictReader(f))
    segments,sub=breakdown(rows)
    dev=development()
    public,data=public_data(rows,segments)
    counts=access()
    assert counts['reviews']==s['alerts'] and counts['moved']==s['choices'].get('EC',0)
    guide=report(s,sub,dev,selection,counts)
    page=(HERE/'page.html').read_text().replace('@DOC@',DOC).replace('@VARIANT@',selection['variant'].upper())
    for var,values in [('DATA',data),('TRIALS',dev)]:
        page=page.replace('@'+var+'@',json.dumps(values,separators=(',',':'),allow_nan=False))
    assert not re.search(r'@[A-Z]+@',page)
    SITE.mkdir(parents=True,exist_ok=False)
    (SITE/'index.html').write_text(page)
    (SITE/DOC).write_text(guide)
    (HERE/DOC).write_text(guide)
    write_csv(SITE/'OpenNav100.csv',public)
    write_csv(HERE/'development.csv',dev)
    (HERE/'breakdown.json').write_text(json.dumps(dict(hard_subsets=sub,memory_reads=counts),indent=2)+'\n')
    with ZipFile(SITE/'Results.zip','x',compression=ZIP_DEFLATED) as z:
        for name in [DOC,'OpenNav100.csv','index.html']:
            z.write(SITE/name,name)
        z.write(HERE/'development.csv','development.csv')
    print(SITE)


def timing():
    """Separate time in Codex-controlled review from wall time across concurrent workers."""
    runs=[('历史 V2',[evaluator.V2]),('直接接管',[evaluator.DIRECT]),
          ('三选项开发',[TRIALS/k for k in ('t1_pilot','t1_expand','t2_pilot','t2_expand','t3_pilot')]),('正式 T2',[OUT])]
    lines=['## 为什么开发组耗时长','',
           '开发阶段多次从头运行原版经常失败的任务。一次报警对应一次复核，可能发生多轮取图、试读和移动。下表单次耗时从报警交给 Codex 算到作出处理，包含工具执行、网络等待和会话重试。三路并行的耗时相互重叠。','',
           '| 组别 | 运行次数 | 触发复核的运行 | 复核次数 | 平均每次复核 | 最早分配到最后评分 |',
           '|---|---:|---:|---:|---:|---:|']
    from datetime import datetime
    for label,roots in runs:
        stats=[read(root/'summary.json') for root in roots]
        rows=[read(f) for root in roots for f in (root/'audit').glob('*.json')]
        assert len(rows)==sum(x['n'] for x in stats)
        controls=[c['control_seconds'] for root in roots for f in root.glob('episodes/episode-*/result.json')
                  for c in read(f)['decisions']]
        assert len(controls)==sum(x['alerts'] for x in stats)
        def parse(r,k):
            return datetime.fromisoformat(r[k].replace('Z','+00:00'))
        span=(max(parse(r,'finished') for r in rows)-min(parse(r,'started') for r in rows)).total_seconds()
        lines.append(f"| {label} | {len(rows)} | {sum(x['with_alert'] for x in stats)} | {len(controls)} | {sum(controls)/len(controls):.1f} 秒 | {span/60:.1f} 分钟 |")
    lines+=['','开发阶段共比较 3 份提示，42 次运行只覆盖 17 个任务。此前因范围和渠道变更而中断的轨迹均未计入。正式 T2 的 100 条均单独从起点运行。','']
    for f in sorted((OUT/'audit').glob('*.json')):
        row=read(f)
        if not row['codex_errors']:
            continue
        directory=OUT/'episodes'/('episode-'+row['episode'])
        events=[json.loads(x) for x in (directory/'events.jsonl').read_text().splitlines()]
        latest=None
        periods=[]
        for e in events:
            if e['kind']=='review' and e['alarm'] and not e.get('during_recovery'):
                latest=e['seconds']
            if e['kind']=='codex_error':
                periods.append((e['frame'],e['seconds'],e['seconds']-latest))
            if e['kind']=='decision' and periods:
                for frame,ts,spent in periods:
                    lines.append(f"- 任务 {row['episode']} 在第 {frame} 帧记录通信异常。单条全程 {row['total_s']:.1f} 秒。从复核到异常记录 {spent:.1f} 秒，从异常记录到本次决定写入 {e['seconds']-ts:.1f} 秒。时长保留这段等待，未重置仿真。")
                periods=[]
    return lines+['']


def report(s,sub,dev,selection,counts):
    g=s['groups']
    chosen=selection['variant'].upper()
    def compare(key):
        gain=len(s['wins_vs_'+key])
        harm=len(s['losses_vs_'+key])
        return f"新成功 {gain} 条，转为失败 {harm} 条，净变化 {gain-harm:+d} 条"
    def frac(x,n):
        return f"{x}/{n}（{x/n:.1%}）" if n else '—'
    lines=['# OpenNav-100 · StreamVLN 的三种恢复方式','',
      f'[逐条查看]({BASE}/index.html) · [下载 CSV]({BASE}/OpenNav100.csv) · [下载离线资料]({BASE}/Results.zip)','',
      f"冻结 {chosen} 后从起点跑完 100 条。成功 {s['modes']['success']}/100，平均 SPL {s['modes']['spl']:.4f}。"
      f"相对 V2，{compare('v2')}。相对直接接管版，{compare('direct')}。",'',
      f"原版成功 {s['native']['success']} 条。T2 救回 {len(s['recovered'])} 条，误伤 {len(s['lost'])} 条。"
      f"与 V2 对比，外部动作从 {s['v2_external']} 步降至 {s['external']} 步（减少 {1-s['external']/s['v2_external']:.1%}），"
      f"全部动作从 {s['v2_steps']} 步变为 {s['steps']} 步。全量总耗时接近，主要减少的是 Codex 代走。若按成功率和 SPL 选底座，V2 更好。",'',
      '## 同任务配对','',
      '表中为成功数、成功率和含失败的平均 SPL。原版为 StreamVLN 第 2 轮。按 ID、seed、场景和原始指令核对。各行有重叠。','',
      '| 范围 | 原版 | V2 | 直接接管 | '+chosen+' |','|---|---|---|---|---|']
    for label,group in [('全部',s),('原留出',g['reserved_50']),('原开发',g['development_50']),
          ('共享场景专项留出',sub['hard_test']),('与 V2 首报前缀一致',g['same_alarm']),
          ('三种恢复首报前缀一致',g['all_same_alarm']),('新版报警',g['alert']),('新版未报警',g['no_alarm']),
          ('首次由拟 STOP 触发',g['stop_first']),('首次由导航中途触发',g['navigation_first']),
          ('报警后全程放行',g['continued_only']),('接管且仅原地改写',g['stationary_only']),('外部实际发出运动指令',g['motion'])]:
        lines.append('| '+' | '.join([label]+[format_score(group,k) for _,k in MODELS])+' |')
    alarm=g['alert']
    lines+=['',
        f"有 {alarm['n']} 条进入 Codex 复核，其中最终成功 {format_score(alarm,'modes')}。"
        f"以同一任务的原版成败作参照，报警且原版失败时救回 {frac(len(alarm['recovered']),alarm['n']-alarm['native']['success'])}，"
        f"报警且原版成功时误伤 {frac(len(alarm['lost']),alarm['native']['success'])}。"
        f"原版失败且新版未进入复核的有 {g['no_alarm']['n']-g['no_alarm']['native']['success']} 条。",'',
        '报警反映监督器判断，没有逐帧人工偏航标注。报警任务最终成功可能包含原本就能成功的任务。救回与误伤只描述任务成败的变化，无法分离交还后的专家贡献和 Codex 代走贡献。不同处理面对的任务难度也不同。','',
        '## Codex 怎样作决定','',
        'StreamVLN 先走。Qwen 实时更新 M192 记忆并同时检查拟 STOP 和导航过程。报警时 Codex 核对原始指令、当前画面、历史分岔和未执行的动作。它可以用相同的当前画面和改写后的剩余指令试读专家，每帧最多保留两个候选。如果预览已经能开始按证据纠偏，T2 优先采用原地改写。转向只能表明有意对齐，不能证明已经进入正确支路。','',
        '| 处理 | 次数 | 占全部复核 | 占实际接管 |',
        '|---|---:|---:|---:|']
    for code,desc in [('A','放行'),('C','原地改写'),('EC','物理纠偏并改写')]:
        count=s['choices'].get(code,0)
        share=f"{count/s['interventions']:.1%}" if code!='A' else '—'
        lines.append(f"| {code} {desc} | {count} | {count/s['alerts']:.1%} | {share} |")
    lines+=['',
       '| 按报警任务去重 | 占报警任务 | 原版成功 | 原版失败 | 失败 → 成功 | 成功 → 失败 | 最终成功 | 外部动作 |',
       '|---|---:|---:|---:|---:|---:|---:|---:|']
    for label,key in [('全程放行','continued_only'),('有改写且未移动','stationary_only'),('至少一次物理纠偏','motion'),('报警合计','alert')]:
        b=g[key]
        n=b['n']
        raw=b['native']['success'] if n else 0
        lines.append('| '+' | '.join(map(str,[label,frac(n,alarm['n']),raw,n-raw,frac(len(b.get('recovered',[])),n-raw) if n>raw else '0',frac(len(b.get('lost',[])),raw) if raw else '0',frac(b['modes']['success'],n) if n else '—',b.get('external',0)]))+' |')
    records=[read(f) for f in (OUT/'audit').glob('*.json')]
    mixed=[r for r in records if r['external'] and r['zero_moves']]
    standalone=[r for r in records if r['external'] and not r['zero_moves']]
    assert len(mixed)+len(standalone)==g['motion']['n']
    lines+=['',f"有物理纠偏的任务中，{len(mixed)} 条还做过原地改写，救回 {sum(r['change']==1 for r in mixed)} 条。另有 {len(standalone)} 条没有做过单独的原地改写，救回 {sum(r['change']==1 for r in standalone)} 条。物理纠偏本身也包含交还时的改写。",'',
       f"另有 {g['no_alarm']['n']} 条未触发复核，原版成功 {g['no_alarm']['native']['success']} 条，最终成功 {g['no_alarm']['modes']['success']} 条。",'','同一条任务可以多次复核。三组按是否发出过物理动作、是否重启改写互斥，组内差异与任务难度有关。放行不占实际接管次数。','',
        '- A 放行。沿用原专家、当前指令、历史和待执行队列。',
        '- C 原地改写。保持物理状态，用剩余指令试读，采用选中的新专家状态。',
        '- EC 物理纠偏并改写。对走错支路的情况，优先查 MemoryBank 和旧视图，考虑退回错误分岔、进入正确支路、核对新画面后再交还。Codex 可以根据现场采用更短的纠偏。移动后必须重新试读并改写。',
        '',
        '试读只生成候选，不移动机器人。三种处理均保留监督，原指令原地重启和原指令移动后重启均已移除。系统能校验改写是否不同，语义和交还时机由 Codex 判断。','',
        '## 唯一的误伤','',
        '任务 1084 的原版在 94 步后成功。T2 在第 36、66、90 帧原地改写，第 54 帧放行。首次改写将原来以前进起步的计划改为连续右转，最后一次改写要求返回之前看到的浴室入口。T2 用完三次接管额度，在 132 步后失败。全程没有外部移动。V2 在同一任务原地改写两次，最终成功。记录能定位决策差异，但没有在同一个专家内部状态上分支复跑，无法断定是哪次改写导致失败。','',
        '## 开发迭代','',
        '原开发 50 条中，原版三轮至少失败两次的 26 条按共享场景划为初筛 8、扩展 9、专项留出 9。候选调整只参考初筛共性。扩展用于选版。专项留出与原留出 50 条均不参与本次优化。此前已看过历史全量结果，留出组无法作为全新盲测。','',
        '| 候选 | 阶段 | 原版成功 | V2 成功 | 直接成功 | 候选成功 | 候选 SPL | 外部动作 | 试读 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in dev:
        n=r['n']
        lines.append('| '+' | '.join(map(str,[r['variant'],STAGES[r['stage']],f"{r['native_success']}/{n}",f"{r['v2_success']}/{n}",
                 f"{r['direct_success']}/{n}",frac(r['success'],n),f"{r['spl']:.4f}",r['moves'],r['probes']]))+' |')
    lines+=['','## 为什么保留 V2 的部分能力','',
       '历史 V2 在同一批 100 条成功 69 条，直接接管 62 条。V2 独自成功 10 条，直接接管独自成功 3 条。首次报警前缀一致的 39 条，V2 成功 23 条，直接接管成功 15 条。V2 发出 622 个外部动作，直接接管发出 1482 个。V2 误伤 1 条，直接接管误伤 4 条。','',
       'V2 允许沿用原动作队列，隔离试读改写后的专家动作，再决定何时接管和交还。直接接管在报警时切换控制权，即使没有移动也要重启专家。整套比较支持保留选择权，无法分辨各项机制单独带来的收益。','',
       '## 选版依据']
    lines+=['',selection['change'],'',selection['reason'],'',
        '开发表和上方全量表来自独立运行。全量从 100 个初始状态重新开始，无分支挑选，不拼接历史成绩。按用户要求，初筛与 T1 扩展经独立中转，T2 扩展经原 Codex 账号，T3 未进入扩展阶段。最终 100 条与历史 V2、直接接管均经原账号。同模型、同推理强度下，服务渠道仍可能影响开发结果。','',
        f"重新跑完整 100 条时，T2 在相同 17 条开发难例中成功 {sub['pilot']['modes']['success']+sub['expand']['modes']['success']}/17，低于选版时的 7/17。"
        f"原留出 50 条 T2 成功 {g['reserved_50']['modes']['success']} 条，V2 成功 {g['reserved_50']['v2']['success']} 条。原开发 50 条相应为 {g['development_50']['modes']['success']} 和 {g['development_50']['v2']['success']} 条。小样本结果会变动，不将分组领先解释为稳定的泛化优势。",'',
        '## 运行成本与交接','',
        '| 版本 | 报警任务 | 接管任务 | 接管次数 | 零步 | 外部动作 | 试读 | 总步数 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,key in [('V2','v2'),('直接接管','direct'),(chosen,'')]:
        pre=key+'_' if key else ''
        a,b=(s[pre+'alarm_cases'],s[pre+'control_cases']) if key else (s['with_alert'],s['with_intervention'])
        lines.append('| '+' | '.join(map(str,[name,a,b]+[s[pre+k] for k in ('interventions','zero_moves','external','probes','steps')]))+' |')
    lines+=['',
       f"新版 {s['alerts']} 次复核，放行 {s['choices'].get('A',0)} 次，原地改写 {s['choices'].get('C',0)} 次，物理纠偏并改写 {s['choices'].get('EC',0)} 次。"
       f"外部动作含 {s['external_forward']} 次前进尝试和 {s['external_turns']} 次转向。每轮复核默认带有进度与近期证据，另有 {counts['memory']} 次复核主动读取完整记忆。"
       f"涉及运动的 {counts['moved']} 次复核中，{counts['both']} 次调用完整记忆。该数字只记录使用频率，未做逐层消融。",'',
       f"在线监督共 {s['reviews']} 次，产生 {s['raw_alarm_count']} 次原始报警。纠偏中 {s['alarms_while_external']} 次、达到上限后 {s['alarms_after_limit']} 次不再触发新接管。"
       f"交还后产生下一次检查的有 {s['with_recheck']} 条，{s['terminated_by_expert']} 条由专家提交 STOP。"
       f"从首次分配至最后评分 {s['elapsed_s']/60:.1f} 分钟，单条中位数 {s['wall_s_median']:.1f} 秒。",'',
       f"按每条首次实际接管前的观测、动作和提案逐项核对，未接管时对比到终局。匹配原版 {100-len(s['prefix_discrepancies'])}/100 条。"
       f"共启动 {s['sessions']} 个恢复会话，通信异常记录 {s['codex_errors']} 次。在线复用旧响应 {s['reused']} 次。",'',
       'StreamVLN 整模常驻 GPU 0、5、7，共用 GPU 1 的 Qwen3.8-27B-FP8。M192 偏航判断和记忆保持原样。Codex 使用 gpt-6.2-sol high。seed 100，监督 seed 2。总预算 500 步，每条最多接管 3 次，每次最多 24 个外部动作。交还后持续监督，无 RSI。','']
    for label,k in [('相对原版救回','recovered'),('相对原版误伤','lost'),('相对 V2 新成功','wins_vs_v2'),('相对 V2 转为失败','losses_vs_v2'),
                    ('相对直接接管新成功','wins_vs_direct'),('相对直接接管转为失败','losses_vs_direct')]:
        lines.append('- '+label+'的任务 ID 为 '+('、'.join(sorted(s[k],key=int)) or '无')+'。')
    lines+=['','任务 171 走满 500 步预算，按失败计入。任务 191 在第 102 帧有一次无效监督响应，随后收到可用的区段判断。任务 42 曾因额度读数暂时不可用暂停调用，恢复后从原状态继续。以上均保留在总体统计中。']
    lines+=['']+timing()
    lines+=['## 逐条表','',
       'before 与 base_spl 为原版，v2_、direct_ 分别指 V2 和直接接管。after 与 spl 是新版。external_each 记录各次接管的动作数，0 表示原地交还。first_control_to_score_s 从首次实际接管计到最终评分，包含交还后的运行时间。sol_full 字段均保留 NA，尚无同条件 Sol 完全代走结果。','',
       'timeline 记录新版的帧号。S 为拟 STOP，! 为报警，T 为接管，H 为交还。decisions 记录各次处理。A 为放行，C 为原地改写，EC 为移动后改写。历史版本中的 B、EB 表示原指令重启和移动后原指令重启。','',
       '[历史 V2](http://134.175.18.101/vln/evorecoverynav_streamvln_opennav100_v2_20261218_01/index.html) · [历史直接接管](http://134.175.18.101/vln/evorecoverynav_streamvln_direct_opennav100_20261219_01/index.html)','']
    return '\n'.join(lines)


if __name__=='__main__':
    export()
