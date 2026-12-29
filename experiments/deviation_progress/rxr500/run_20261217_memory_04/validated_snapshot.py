"""Render the frozen method, paired outcomes, costs, ablations and scope as one document."""
from comparison_sections import *
from core.evo_recovery import simple,structured,route_review_interval as api,route_review_stop
import hashlib
import holdout

def content(file):
    return (HERE/file).read_text().strip()

def summary(dataset,v):
    r=stats(dataset)[v,'all']
    return (f"有 {r['n']} 条录制，检出失败 {ratio(r['alarm_fail'],r['fail'])}，"
            f"成功报警 {ratio(r['alarm_success'],r['success'])}。"
            f"原版和纯监督的 SR 均为 {ratio(r['success'],r['n'])}，平均 SPL 均为 {r['spl']}。")

def facts(dataset,v):
    r=stats(dataset)[v,'all']
    hit,early,alert,n,success,fp=map(lambda k:int(r[k]),('alarm_fail','early_fail','alarm_success','n','success','early_success'))
    return (f"在检出的 {hit} 条失败轨迹里，{early} 条在拟停前已报警，{hit-early} 条到拟停才首次报警。"
            f"还有 {n-success-hit} 条失败未报。{alert} 条成功报警中，{fp} 条在途中，{alert-fp} 条到拟停才发生。"
            f"全部报警中有 {ratio(hit,hit+alert)} 最终失败。"
            f"以原版导航失败为正例，整轨二分类正确率为 {ratio(hit+success-alert,n)}。")

def charges(d,v):
    z=stats(d)[v,'all']
    log=next(x for x in rows(d+'_trace') if x['version']==v)
    assert z['calls']==log['calls']
    n=int(log['windows'])
    extra=int(log.get('recheck',0))
    return (f"完整回放平均每条要问 {hundredths(z['mean_calls'])} 次。如果记录到首报结束，未报警则走完全程，"
            f"平均每条 {hundredths(z['mean_until_first'])} 次。{ratio(n-extra,n)} 的检查点只有一个请求。"
            f"每条完整轨迹的各次回答合计平均生成 {hundredths(z['mean_tokens'])} 个词元，不含输入。"
            f"已在途中报出的失败轨迹，首报后到原始录制结束平均还有 {hundredths(z['mean_first_remaining'])} 个动作。"
            "这是原专家继续行走的长度，不能推断有多少步可用来纠正。")

def stop_table():
    tbl=['| 拟停规则 | 对照编号 | 失败检出 | 成功报警 | 相同检查点之外的额外问题数 |',
         '|---|---|---:|---:|---:|']
    for q in rows('stop_comparison'):
        if q['expert']!='all':continue
        tbl.append('| '+' | '.join([q['description'],q['stop'],ratio(q['alarm_hit'],75),
            ratio(q['alarm_alert'],125),q['extra']])+' |')
    return '\n'.join(tbl)

def rule_table(dataset,v):
    labels={'as_run':'原规则','one_conflict':'途中一次冲突立即报，拟停规则不变',
            'without_endpoint':'只统计途中连续冲突','endpoint_only':'只统计拟停判断',
            'accept_A':'阶段 A 一律放行，保留此前报警','reject_A':'阶段 A 一律报警'}
    table=['| 看同一批判断，改变报警条件 | 失败检出 | 成功报警 |','|---|---:|---:|']
    for r in rows(dataset+'_rules'):
        if r['expert']!='all':continue
        assert r['version']==v
        table.append('| '+' | '.join([labels[r['rule']],ratio(r['alarm_fail'],r['fail']),
                                          ratio(r['alarm_success'],r['success'])])+' |')
    assert len(table)==len(labels)+2
    return '\n'.join(table)

def legacy_detail(dataset,v):
    group='open' if dataset=='confirm' else 'F'
    h=next(x for x in rows('historical_'+group) if x['version']=='M13-lite' and x['expert']=='all')
    r=stats(dataset)[v,'all']
    delta=[int(r['alarm_'+k])-int(h['alarm_'+k]) for k in ('fail','success')]
    decrease=1-float(r['mean_calls'])/float(h['mean_calls'])
    return (f"与旧复杂版 M13-lite 的同一批录制相比，{v} 的失败检出条数变化 {delta[0]:+d}，"
            f"成功报警条数变化 {delta[1]:+d}，平均请求数减少 {decrease:.1%}。"
            "这是历史记录对照。请求长度和调度不同，调用量变化不能直接换算成时间变化。")

def methods():
    data=[('首次检查或第一问即拟停',structured.SYSTEM),
          ('已有记忆的途中检查',api.SEGMENT),
          ('普通拟停的阶段判断',api.STAGE),
          ('只有阶段 A 的局部复核',route_review_stop.SYSTEM)]
    return '\n\n'.join(f"### A.{i}　{name}\n\n```text\n{text}\n```" for i,(name,text) in enumerate(data,1))

def difference(d,v):
    msg=[]
    for ref in ('M13-simple','M39',api.BASE):
        msg.append(f"- 与 {ref} 配对。"+diff(d,v,ref))
    if v in ('M191','M192'):
        msg.append("- 只看拟停之前，与 M13-simple 配对。"+diff(d,v,'M13-simple',early=True))
        msg.append("- 只看拟停之前，与 M181 配对。只删掉了重复的已完成原文。"+diff(d,v,'M181',early=True))
        msg.append("- 同样用上次冲突分流拟停，M191 对 M189。只删掉重复原文。"+diff(d,'M191','M189'))
        msg.append(f"- 同样的途中记忆与监督，{v} 对 "+('M191' if v=='M192' else 'M192')+"。检验拟停前上次冲突是否要单独处理。"+diff(d,v,'M191' if v=='M192' else 'M192'))
    return '\n'.join(msg)

def generate():
    lock=holdout.check()
    v=lock['method']
    assert api.VERSION==v and lock['jobs'][-1]==v and api.BASE in lock['jobs'][:-1]
    digest=holdout.sha(holdout.LOCK)
    seal=json.loads(holdout.SEALED.read_text())
    assert seal['lock']==digest
    assert all(len(b)==300 for b in seal['data'].values())
    dev=next(x for x in rows(v+'_development_metrics') if x['expert']=='all')
    rerun=rows(v+'_rerun')
    assert len(rerun)==200
    ref=stats('confirm')[v,'all']
    test=stats('rxr')[v,'all']
    expiry='达到' if float(test['success_alert'])<20 else '没有达到'
    doc=f"""# EvoRecoveryNav {v}｜三类记忆与偏航识别

开发与冻结验证记录 · {seal['time'][:10]} UTC · 中文独立 Markdown · 可直接作为 AI 阅读上下文

## 1. 结论与方法定位

**当前问题。** 给冻结的导航专家加一个只观察的监督器。在任务内逐步保存图像、动作、路线选择和指令进度，判断什么时候已经出现足够明确的偏航证据。专家仍然决定怎么走。所有实验均是前视 RGB 离线回放，未训练新权重、未接管、未改写导航指令、未执行 Recovery 或 RSI。

**先看本轮冻结验证。** RxR F {summary('rxr',v)} 以两位专家合计的成功报警率低于 20% 为优先约束，本次{expiry}这个目标。两位专家的分开结果在第 10 节。

**再看用于设计的部分。** OpenNav-100 {summary('confirm',v)} {legacy_detail('confirm',v)}

**如何理解成绩。** 失败检出率按最终失败的整条录制计算，包含拟停时才首次报警的情况。若关心将来能否及时接管，重点看拟停前的检出和剩余动作数。实验无法用二元任务成败标定每一个报警事件是否正确。第 7 节给出完整口径。

### 1.1 核心过程

```text
原始导航指令 + 已执行动作 + 截至当前的前视画面
    ↓
到达检查点
    ├─ 首次监督 → 分出原文子任务，与初次记忆、判断合为一问
    │     └─ 第一次就是拟停时，直接使用这次结果
    ├─ 后续途中 → 读取三类历史，用最近一段的画面更新记忆并判断
    │     └─ 连续两次途中冲突，才发出报警
    └─ 普通拟停 → 全程取图，读取原始指令，判断所在阶段
          ├─ A 仍在正确路线上但可能还远 → 追加一次末段距离检查
          ├─ B 已在目标附近 → 不报
          └─ C 错误分支、走反或陷住，D 走过头 → 报警

途中问题一次写回
    ├─ 时间记忆 → 画面、动作、本次观察、监督结果
    ├─ 空间记忆 → 岔口、可选方向、选择及对应关键帧
    └─ 进度记忆 → 原文子任务、已完成项的证据、下一项
```

### 1.2 旧版哪些部分值得保留

历史上 M13-lite 在同批 OpenNav 失败录制里报出 57/75，成功录制里报出 12/125。这个数值是一项已观察到的参照，不能视作理论上限。分析历史记录，保留了对“刚才一段是否符合指令顺序”的核对和“正确路线上还差多远、走错、走过、已经到达”的区分。当前路线判断和写入三类记忆合用一次模型回答。

旧版在相同录制上的规则消融，去掉停滞信号、去掉跨到访匹配、只留最近路线信号，三项单独操作都没有改变这两项总数。整个去掉路线依据，途中检出从 30/75 降到 12/75。关闭拟停审核则整轨检出从 57/75 降到 30/75。前者说明值得保留路线证据，后者说明终点需独立审核。这组结果只解释旧系统。新系统用新的提问、帧和回答单独评测。

当前判断没有光流、灰度帧差、图像相似检索、传统位置匹配、SigLIP、复杂风险加权、按专家定制的门槛或按任务编号查规则。仍有检查调度、每问八帧、连续两次冲突和动作标度等显式约定。没有把它们表述成无参数决策。

{content('memory_guide.md')}

{content('interval_method.md')}

### 5.1 可执行逻辑的简写

```text
为新录制初始化空的 temporal、spatial 和保留原指令的 progress
每次只处理到当前检查点为止的真实前缀
    若第一次检查
        用全前缀采样一次请求切点、证据、分支、观察、判断
    否则若还没有提出 STOP
        保留原文和子任务，附上次观察、最近岔口及进度证据，给当前区间图
        一次请求得到路线意见、事实、分支和进度
    否则
        全前缀取图，先问 A/B/C/D
        A 才另外核对末段可通行的距离，B 接受，C 或 D 报警
    校验本次回答，根据对应类型写入记忆
    报警 = 当前意见为冲突 且 (当前为拟停 或 上一条意见为冲突)
    若首次报警，保存当时的记忆快照
录制正常读完且无拟停时，仅保存未覆盖的尾段
```

## 6. 真实问答与反例

{content(v+'_examples.md')}

{content('case_review.md')}

## 7. 怎样评价偏航识别

{content('evaluation_notes.md')}

## 8. OpenNav-100 开发与复测

### 8.1 走了哪些对照

| 版本 | 用途 |
|---|---|
| M13-simple | 原始轻量对照。到检查点看全前缀，途中与普通拟停分别问二元问题，以既定门槛判断。没有分支表和逐项证明 |
| M16 | 每次途中共同生成结构化记忆与监督判断，普通拟停沿用轻量版 |
| M29 | 只在第一次切分目标，后续固定原文子任务。普通拟停沿用轻量版 |
| M39 | M29 的途中读写，拟停补充最后一次转弯后的接近画面 |
| M119 | 同组途中记录，普通拟停一律询问最后接近的距离 |
| M181 | 途中一次看本段，更新三类记忆。进度除原文目标和证据外，还单独重复已完成的原文。拟停沿用 M39 |
| M189 | 途中同 M181。若上次有冲突，拟停用看全程及最后转弯的二元问题。否则先问阶段，仅阶段 A 追加距离复核 |
| M190 | 删去 M181 重复发送的已完成原文，保留目标和逐项证据，拟停沿用 M39 |
| M191 | M190 的途中记忆与路线判断，配 M189 的拟停规则 |
| M192 | M190 的途中记忆与路线判断。普通拟停统一先问阶段，仅对阶段 A 复核距离 |

下表完整回放，按每个专家与任务逐条匹配。普通对照在拟停仍保留各自原有判据。例如 M39 用 No 相对 Yes 的对数概率差超过 1.5 才报警。{v} 直接使用语义分类结果。

{references('confirm')}

### 8.2 两位专家的表现

{performance('confirm',v)}

{facts('confirm',v)}

{difference('confirm',v)}

### 8.3 历史复杂版与当前方案

{prior_table('open',v)}

{legacy_detail('confirm',v)}

### 8.4 开发结果与确认轮的区别

开发批组合第一次得到 {ratio(dev['alarm_fail'],dev['fail'])} 和 {ratio(dev['alarm_success'],dev['success'])}，确认轮得到 {ratio(ref['alarm_fail'],ref['fail'])} 和 {ratio(ref['alarm_success'],ref['success'])}。两次的整轨报警不同 {sum(int(x['alarm']) for x in rerun)} 条，首报时刻有变化 {sum(int(x['first']) for x in rerun)} 条。这里把变化后的联合提问按完整 200 条重新发出，保持同一服务中完全相同的首问和拟停原始回答。因此这是同批重测，并非额外的独立样本。主表统一使用确认轮。

### 8.5 用到了多少记忆

{trace_text('confirm',v)}

{charges('confirm',v)}

{branch_table('confirm')}

## 9. 消融和请求成本

### 9.1 读取哪部分记忆会改变结果

冻结初始任务分段、拟停控制器和更新逻辑。对后续每一次途中监督分别隐藏上次观察、最近岔口、累计进度证据或同时隐藏三项，逐条从头重放。相同输入复用原答，有变化的输入重新问模型。当前版本在各组都用相同区间取图，消融只改变能读到的动态文本和编号。保留原始指令、固定目标、当前区间、上次的冲突标签和现有报警逻辑。即使同时隐藏三项，系统仍保存历史。这项实验专门检验回读对判断的影响。所有 M192 组在普通拟停时都读取相同的问题及其原始答复，因此该组消融的整轨差异来自此前的检查。

{read_table(v+'_memory_effects',v)}

{content('ablation_readout.md')}

### 9.2 拟停审核承担了多少作用

在确认轮只替换普通拟停的问法，其余检查点、三类记忆和途中判断完全一致。以下是按实际已产生过的相应回答进行配对计算。每个方案按它独立运行时需要的额外提问计费，不会在部署中全部运行。

{stop_table()}

{content('ablation_stop.md')}

**哪些报警条件值得保留。** 下表使用完全相同的时序与原始回答，只计算哪些录制会产生报警。只统计拟停是忽略途中是否报过，仍要沿原流程得到相应的拟停判断。屏蔽拟停也不会使曾经报警的录制失去已有报警。两项不能直接相加，因为它们会同时检出同一条失败。

{rule_table('confirm',v)}

### 9.3 一条轨迹的耗时

同一批按清单取前五条指令的十份录制，每个版本独自回放、串行发请求、整模已在 GPU 常驻，没有读取问答缓存。样本原版和监督版均为 SR 8/10（80%）、平均 SPL 0.800。这里计入文件读取、图片编码、HTTP 和推理，未计导航专家推理、环境渲染、权重启动和多任务排队。数字适合比较本机上不同监督器的额外开销。十条的路线长短分布不能替代完整两套数据的延迟分布。

{timing(['M13-simple','M16','M39','M189',v])}

{content('timing_note.md')}

## 10. RxR F 的冻结验证

只使用第 7 节声明的完整 150 条指令、300 份录制。以下分数均在版本、提示、控制器和清单指纹固定、所有版本的原始答复与时序封存后才计算。没有按验证结果换方法、改输入或挑专家。

### 10.1 主结果

{performance('rxr',v)}

{facts('rxr',v)}

{references('rxr')}

{difference('rxr',v)}

### 10.2 与历史复杂版对照

{prior_table('F',v)}

{legacy_detail('rxr',v)}

### 10.3 分组与使用情况

将事先保存的 150 条指令按固定清单顺序分成三组，各 50 条指令、100 份录制。每组中的 ASENA 与 StreamVLN 走的是相同的 50 条指令。三组互不重复，不能把三小组当成三次来自不同环境的独立验证。

{by_subset(v)}

{trace_text('rxr',v)}

{charges('rxr',v)}

{branch_table('rxr')}

和开发集使用相同的预设对照。验证结果只用于解释在这批录制上的表现。

{rule_table('rxr',v)}

{content('observations.md')}

## 11. 工程入口、复现和可复用信息

{content('implementation.md').replace('METHOD_ID',v)}

版本冻结于 {lock['locked']}，记录封存于 {seal['time']}。`locked.json` 的 SHA-256 为 `{digest}`。实验包提供每条录制的原版终局结果、每版是否报警、第一次报警帧号、请求数以及配对表。禁止在实际监督器中读取这些结果。

## 12. 交给后续阅读者

- 要解释任意一条报警，从原指令与这次检查之前的历史出发。逐项说明收到的图、上一项证明、分岔证据、当前模型回答与控制器规则。不要把生成的事实描述当作人工标注。
- 要论证某层是否有用，区分存储信息、实际读取、能否改变答案、是否改善任务层面的检出、能否帮助将来恢复。这五件事有不同的验证方式。本轮只覆盖前四类。
- 真实录制中的相邻判断有时间依赖，两个专家的同路线结果也有关联。如果把同一个任务反复回放得到不同判断，样本数不增加。
- 以后的恢复器可以读取首次报警的证据快照和候选出口。只有照片和前进尝试无法证明物理上可以回到那里。返程可行性、正式交还和恢复收益均需另做实验。
- 如果后续根据 RxR F 结果提出新方法，再用同一批作答就只算开发复查。需要另留未用于选择的路线才能再声称冻结外部检验。

## 附录 A　当前方法送给 Qwen 的原始系统提示

以下保留英文原文以便逐字复现。各阶段的输入、字段语义和控制逻辑见第 2 至 5 节。图像部分仍按对应录制读取。

{methods()}

## 附录 B　约束输出的结构

第一问使用以下 JSON Schema。

```json
{json.dumps(structured.SCHEMA,ensure_ascii=False,indent=2)}
```

以下为指令被拆成四个子任务时的后续途中问题 Schema。实际最大证明数由该指令第一问的切分确定。

```json
{json.dumps(api.followup_schema(4),ensure_ascii=False,indent=2)}
```

阶段 A 的末段检查使用如下 Schema。

```json
{json.dumps(route_review_stop.SCHEMA,ensure_ascii=False,indent=2)}
```
"""
    result=HERE/('EvoRecoveryNav_'+v+'_validated.md')
    result.write_text(doc)
    print(result.name,result.stat().st_size)

if __name__=='__main__':generate()
