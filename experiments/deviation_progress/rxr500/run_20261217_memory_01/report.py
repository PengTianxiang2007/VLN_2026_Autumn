"""Render the paired results and an AI-readable standalone Markdown note."""
from score import HERE, OUT, csv, json, read, mean
from core.evo_recovery.structured import SYSTEM, SCHEMA

def pct(a,b):
    return f'{a}/{b} ({100*a/b:.1f}%)' if b else '0/0'

def metrics(r, name, show_baseline=True):
    rows=[]
    for prefix, version in [('base', 'M13-simple'),('alarm','M15')]:
        if not show_baseline and prefix=='base':
            continue
        early='base_early' if prefix=='base' else 'early'
        sr=pct(r['success'],r['n'])
        cells=[name,version,pct(r[prefix+'_fail'],r['n_fail']),pct(r[prefix+'_success'],r['n_success']),
               pct(r[early+'_fail'],r['n_fail']),pct(r[early+'_success'],r['n_success']),sr,f"{r['mean_spl']:.4f}"]
        rows.append('| '+' | '.join(cells)+' |')
    return rows

def render():
    table={}
    for r in csv.DictReader((OUT/'summary.csv').open()):
        table[r['panel']]={k:(float(v) if '.' in v else int(v)) for k,v in r.items() if k!='panel'}
    t=table['test']
    assert t['n']==50 and t['calls']==252
    a,b=table['read'],table['no_read']
    rows=list(csv.DictReader((OUT/'read_comparison.csv').open()))
    assert len(rows)==20
    changes=sum(x['full']!=x['masked'] for x in rows)
    frozen=next(r for r in csv.DictReader((OUT/'frozen_summary.csv').open()) if r['panel']=='test')
    tests=list(csv.DictReader((OUT/'test_pairs.csv').open()))
    made=[r for r in tests if r['proof']==r['steps']]
    proposed=[r for r in made if r['success']=='0']
    seen={(r['group'],r['key']):r for r in csv.DictReader((OUT/'frozen_test_pairs.csv').open())}
    changed=sum(r['alarm']!=seen[r['group'],r['key']]['alarm'] for r in tests)
    mismatch=overlap=0
    for r in rows:
        key=r['group']+'_'+r['key']
        def actual(tag):
            path=OUT/('checked_'+tag)/key/'result.json'
            return read(path if path.is_file() else OUT/tag/key/'result.json')
        different=actual('test')['memory']['progress']['goals']!=actual('ablate')['memory']['progress']['goals']
        mismatch+=different
        overlap+=different and r['full']!=r['masked']
    comparison=['| 数据 | 方法 | 失败检出 | 成功报警 | 拟停前失败检出 | 拟停前成功报警 | 原版与监督 SR | 共同 SPL |',
                '|---|---|---:|---:|---:|---:|---:|---:|']
    for key,title in [('test','全部验证'),('open','OpenNav'),('E','RxR E'),('asena','ASENA'),('streamvln','StreamVLN')]:
        comparison+=metrics(table[key],title)
    subtable=comparison[:2]+metrics(a,'读记忆',False)+metrics(b,'屏蔽回读',False)
    warnings={}
    for p in (OUT/'test').glob('*/decisions.jsonl'):
        for line in p.read_text().splitlines():
            for flag in json.loads(line)['errors']:
                warnings[flag]=warnings.get(flag,0)+1
    mistakes='，'.join(f'{k} {v} 次' for k,v in sorted(warnings.items())) or '无'
    text=f'''## 5. 实验设计和结果

**开发与验证分开。** OpenNav 100 条路线按 SHA256 排序，前五条路线的两位专家共 10 条录制用于开发。随后冻结提示、读图、写入与确认规则。取另外 15 条 OpenNav 路线和 RxR E 前 10 条路线各配对 ASENA 与 StreamVLN，共 25 条路线、50 条录制，涉及 9 个场景。排序键为 m15-、批名 open 或 E、以及原始路线编号的直接拼接。开发的三个场景也出现在验证中。M13-simple 曾使用这些历史数据选版。这里检验 M15 在独立路线上的回顾表现，不能作为新场景盲测。同一路线的两个专家相关，样本量也较小。

M15 的回答由本轮真实 Qwen 推理产生。M13-simple 使用已冻结的同条专家录制、同一检查时刻的历史判定，逐条校验检查次数。导航 seed 100，Qwen 解码 seed 2，temperature 0，关闭思考。两者的模型输入和生成内容不同。M13-simple 每次只答一个 token，M15 在一次调用中生成结构化结果。回放进程中断后，已经完成的 11 条未重跑，8 条未完成的隔离后从头执行。完成一个任务只计一次，额外中断请求不计入方法的正常调用数。

**冻结和修正的区别。** 冻结提示与检测逻辑后，在原验证的 {frozen['forks']} 个分支记录中发现 {frozen['turn_only']} 个只有转向的选择证据。初版检出 {frozen['alarm_fail']}/{frozen['n_fail']}，拟停前 {frozen['early_fail']}/{frozen['n_fail']}，成功报警 {frozen['alarm_success']}/{frozen['n_success']}。只增加一条动作合法性检查，拒绝把纯转向当作实际选择。对受影响的 {len(read(OUT/'checked_test/manifest.json'))} 条验证录制和 {len(read(OUT/'checked_ablate/manifest.json'))} 条屏蔽录制重新推理，其余逐次比对输入与记录一致后复用。下表为修正后的交付版本，有 {changed} 条主验证录制的整轨报警状态因此改变。修正发生在查看初版结果后，不能视为另一次独立测试。

**指标口径。** 失败检出率表示最终失败的录制里至少报警一次的比例。成功报警率表示最终成功里至少报警一次的比例，只反映误伤风险。成功轨迹也可能发生过自纠。拟停前统计不计仅在提出 STOP 时报警的任务。原版和监督共用导航动作，SR 和含失败的平均 SPL 相同。没有人工逐帧偏航真值，不能据此计算真实事件检出、岔口选择正确率或恢复收益。

{chr(10).join(comparison)}

相对 M13-simple，M15 新检出 {t['added_fail']} 条失败，失去 {t['removed_fail']} 条原本的检出。成功轨迹新增 {t['added_success']} 条报警，取消 {t['removed_success']} 条报警。不同数据批次和不同专家是同一组录制的两种切分，不能相加。若把每次 off 直接算报警，则检出 {pct(t['single_fail'],t['n_fail'])}，成功报警 {pct(t['single_success'],t['n_success'])}。此对照只改变读出方式，不重写模型输入。

### 实际读写情况

- {t['calls']} 次监督各有一条模型请求，平均 {t['calls']/t['n']:.2f} 次/录制。首轮之后的 {t['calls']-t['n']} 次都带有历史记录。回放核对了每次输入和先前写入是否一致。
- {t['n']} 条录制共切出 {t['steps']} 个子任务，{t['proof_episodes']} 条在最后一次监督仍保留至少一个子任务证据。{t['proof_reads']} 次调用重新展示了上次进度证据。完成前缀缩短 {t['corrected']} 次，可能是纠错，也可能是丢失进度。
- {t['forks_episodes']} 条录制有岔口记录，共 {t['forks']} 项。{t['choices']} 项带模型判断的出口选择，{t['forks']-t['choices']} 项仍不明确。{t['fork_reads']} 次调用重新展示了岔口关键帧。按动作记录核对，其中 {t['turn_only']} 项的岔口与后继帧之间没有前进命令。即使有前进命令也不保证真的越过了分支。
- {t['unclear']} 次模型意见在校验后为 unclear。{t['flagged']} 次更新带字段校验标记，按字段计有 {mistakes}。有效帧号只能证明模型当时可以看到该图。未人工标注每个子任务切点、分支和完成证明。
- 单卡运行一个常驻 Qwen 服务，最多八条录制并发。平均生成 {t['tokens']/t['calls']:.1f} token/请求，录制从开始处理到最后一轮回答平均 {t['avg_seconds']:.1f} 秒，包含并发等待。没有在同一负载下重测 M13-simple，因此不能用相同调用数声称耗时相同。

**进度的关键局限。** {len(made)} 条录制最终把所有子任务都标为已完成，其中 {len(proposed)} 条最终导航失败，占全部失败的 {pct(len(proposed),t['n_fail'])}。这说明模型能生成带帧号的进度，但进度表示带有过度乐观风险。存在帧引用只能说明证据可以回看，不能把最后一个证明直接当成终点成功标签。

### 关闭记忆读取的配对对照

取上述验证两批各自前五条路线，合计 20 条录制。屏蔽组仍使用同一首次指令拆解逻辑、当前窗口的动作与同一个监督提示，仍写出记录并用上次意见做连续确认。关闭上次观察、进度和岔口的文字回读，图像恢复为 M13-simple 的全程分布取帧。两组都重新向模型提问。这个对照联合改变回读与取帧，不能分辨单个记忆模块的因果贡献。它也没有去掉原指令、固定子任务或所有历史画面。

{chr(10).join(subtable)}

20 条中有 {changes} 条的整轨报警状态改变。每组 {a['calls']} 个检查点。两次真实生成中，{mismatch} 条录制的首次切分不同，属于配对运行的额外差异。其中 {overlap} 条改变了整轨报警状态。分母很小，不能据此宣称三个组件分别有效。表中的回读组是上表验证集子集，没有再增加测试样本。

### 版本判断

与 M13-simple 比，M15 在这批数据中能在拟停前检出更多失败，整体少检出一条，成功报警也少一条。只比较有无回读的 20 条时，回读让两条成功轨迹避免报警，同时漏掉一条原能检出的失败。不能据此把提前检出改善归因于记忆本身。先保留 M15 为结构化监督候选，默认版本不变。后续最需要验证的是完成证据与终点是否真的一致，尤其是走近入口和已经跨过入口之间的差别。

## 6. 在仓库里使用

- 统一入口 scripts/run_memory_supervision.py，使用 --version M15。M13-simple 是原版入口，支持显式指定。
- 算法在 core/evo_recovery/structured.py，输入输出在 core/evo_recovery/structured_replay.py，检查点和首轮取帧复用 simple.py。
- 实验目录 experiments/deviation_progress/rxr500/run_20261217_memory_01。运行脚本、逐条结果和验证记录与在线判定分开。输入录制以 JSON 提供 instruction、capture 和 actions。capture 是图片目录，0 只能出现在动作末尾。
- 下面示例中的端口与预算应当与本机 Qwen 服务和原导航设置一致。模型服务名为 route53-qwen27b，输出目录应为空缺路径。

```bash
python3 scripts/run_memory_supervision.py trial.json --version M15 --expert asena --budget 500 --check-inputs
python3 scripts/run_memory_supervision.py trial.json --version M15 --expert asena --budget 500 --port 8000 --out outputs/trial_m15
```

requests.jsonl 保留问答、帧号和计时。decisions.jsonl 保留每次更新。first_alarm_context.json 仅在报警时写入当时的三类记忆，可配合 --until-first 停在首报。result.json 是本次实际审查结束时的全量状态。快照里的录制路径仍指向原始目录，任何未来消费者都必须遵守当时的帧边界。代码不调用恢复、不发导航动作，也不做共享写回。

## 7. 固定提示和模型回复格式

下面是实际系统提示和结构约束。中文含义和字段写入方式见第 1 至 3 节。日期和任务成败不进入提示。图像依次附在 JSON 文本后，每张图都有对应的 Frame 编号。

```text
{SYSTEM}
```

```json
{json.dumps(SCHEMA,indent=2)}
```
'''
    return (HERE/'method.md').read_text()+text

if __name__=='__main__':
    (HERE/'EvoRecoveryNav_M15.md').write_text(render())
