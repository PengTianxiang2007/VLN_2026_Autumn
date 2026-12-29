"""Use scored tables only to export the note. No model or episode access."""
from pathlib import Path
import csv, json, shutil, base64, zipfile
from statistics import mean

here=Path(__file__).resolve().parent
out=here.parents[3]/'outputs/deviation_progress/rxr500'/here.name

def table(filename):
    with (out/filename).open() as f:
        return list(csv.DictReader(f))

def ratio(a,b):
    return f'{a}/{b}（{100*int(a)/int(b):.1f}%）' if int(b) else '无样本'

def export():
    stats=table('test_summary.csv')
    paired=table('test_aligned.csv')
    dev=table('dev_aligned.csv')
    fork=table('test_fork.csv')
    assert len(paired)==len(fork)==120
    main=next(r for r in stats if r['version']=='M16' and r['group']=='all')
    scenes={r['scene'] for r in paired}
    common=scenes&{r['scene'] for r in dev}
    total=int(main['calls'])
    assert total==853
    joint=sum(int(r['joint_calls']) for r in paired)
    split=['| 样本 | 版本 | 失败检出 | 成功报警 | 拟停前失败检出 | 拟停前成功报警 | SR | SPL |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    labels={'all':'全部','open':'OpenNav','E':'RxR E','asena':'ASENA','streamvln':'StreamVLN'}
    for r in stats:
        title=[labels[r['group']],r['version']]
        metrics=[ratio(r[a+'_'+b],r[b]) for a in ['alarm','early'] for b in ['fail','success']]
        split.append('| '+' | '.join(title+metrics+[ratio(r['success'],r['n']),r['spl']])+' |')
    gains=[]
    for key,title in [('M16_gain_vs_M15','M15'),('M16_gain_vs_simple','M13-simple')]:
        v=[sum(int(r[key])==sign and int(r['success'])==y for r in paired) for y in (0,1) for sign in (1,-1)]
        gains.append(f'相对 {title}，M16 多检出 {v[0]} 条失败，同时漏掉原来能检出的 {v[1]} 条。新增 {v[2]} 条成功报警，取消 {v[3]} 条原有成功报警。')
    fcounts=[sum(int(r['success'])==y and int(r['branch_alarm']) and not int(r['alarm']) for r in fork) for y in (0,1)]
    early=[sum(int(r['success'])==y and int(r['branch_alarm']) and not int(r['early']) for r in fork) for y in (0,1)]
    t15=sum(int(r['M15_tokens']) for r in paired)
    t16=sum(int(r['M16_tokens']) for r in paired)
    details=f"""
## 5. 扩大验证

验证名单在查看本轮新预测前固定。本轮开发使用 30 条路线，扩大验证另取 60 条路线，每条有 ASENA 与 StreamVLN 的两次原生导航录制，共 120 条，不与开发重复指令。按前一轮哈希顺序选取 OpenNav 第 21–50 条、RxR E 第 11–40 条。先处理长轨迹，统一在完整名单上评分。涉及 {len(scenes)} 个场景，其中 {len(common)} 个与本轮开发重合。M13-simple 过去使用过这两个批次。本次是按路线留出的历史回放，不能当作新场景盲测，也不能把两位专家当作两倍独立路线。

### 5.1 同轨迹比较

{chr(10).join(split)}

失败检出表示最终失败中有过任意报警的比例。成功报警表示最终成功中有过任意报警的比例。成功路线也可能有短暂偏航。缺少人工事件真值，不能把两项等同于逐事件召回率和误报率。拟停前指标只计真正的途中报警。SR 和含失败的 SPL 按专家录制计算，原版与三套监督共用动作和导航分数。按模型和按数据集的行是同一批录制的两种切分，不能相加。

{chr(10).join(gains)}

### 5.2 计算量、证据复用与局限

- 每个版本共 {total} 个检查点，平均每条 {total/120:.2f} 次逻辑提问。M16 包含 {joint} 次联合问答和 {total-joint} 次独立拟停判断。有 6 条没有拟停，另外 2 条首次检查即拟停。
- 新生成 120 条 M15 的全程问答。M16 的全部联合问题与 M15 共用同一批实际回答，所有独立拟停问题取自同一录制的 M13-simple 历史原始回答。逐条校验调用时刻、图像索引及上下文。逐步重建记忆并核对整个途中记录。M13-simple 按原始二元回答和原判据回放。没有把别的时刻、不同问题的回答移作本轮结果。开发候选 M17 重新生成了 60 个终点问答，未在扩大验证中选版。
- M15 在这些记录上共生成 {t15:,} 个回答词元，M16 对应 {t16:,} 个，平均每条 {t16/120:.1f} 个。M13-simple 每次只生成一个词元。不能直接从输出量推断端到端耗时。服务复用一张 GPU、一套冻结权重，最多 14 条录制并发。未独立计时运行整套 M16。
- 已执行动作、原指令、原始图像和拟停提案可用于监督。成败标签只在预测结束后用于评分。没有用分数选择测试轨迹，也没有用此轮预测继续调参。新旧版本在提示、取图和判据上存在差异，不能把整体差异归因于某一类记忆。

### 5.3 分支信息能否支持更早报警

单独检查一条预设假设。若本次 VLM 明确给出 off，同时记录了有后继帧支撑的分支选择，允许跳过一次连续确认。其余情况保持不变。这个对照只重算报警时刻，未改动提问或控制权。开发组只新增一次失败检出，额外成功报警为零。

在扩大验证中，增加 {early[0]} 条拟停前失败检出和 {early[1]} 条拟停前成功报警。按整轨口径增加 {fcounts[0]} 条失败检出和 {fcounts[1]} 条成功报警。分支发生和偏航发生不一定是一回事。该诊断未并入 M16。

### 5.4 结论与使用边界

三类记忆版中，本轮推荐 M16。对比 M15，整体多检出 7 条失败，少报 1 条成功，增益来自终点问题。对比 M13-simple，整轨只多检出 1 条失败、少报 1 条成功。拟停前的检出仍为 13/47，低于 M13-simple 的 20/47。成功报警分别为 4/73 和 5/73。若考虑未来恢复是否来得及介入，应特别注意这个差距，不能把拟停时刻的改善解释为途中识别的进步。按专家看，M16 在 ASENA 上检出 6/18、成功报警 1/42，在 StreamVLN 上检出 21/29、成功报警 4/31。

## 6. 跑法与文件

在项目根目录使用 scripts/run_memory_supervision.py。录制输入是 JSON，包含原文 instruction、图像目录 capture 和动作序列 actions。0 代表未执行的 STOP，只可出现在最后。1、2、3 分别为前进、左转、右转。图像从 0000.png 开始按帧编号。示例中的预算和端口应与本地录制及 Qwen 服务一致。

```bash
python3 scripts/run_memory_supervision.py trial.json --expert asena --budget 500 --version M16 --check-inputs
python3 scripts/run_memory_supervision.py trial.json --expert asena --budget 500 --version M16 --port 8000 --out outputs/trial_m16
```

结果文件包括逐次请求 requests.jsonl、更新与报警 decisions.jsonl、首报快照 first_alarm_context.json（如有）和全程 result.json。可加 --until-first 只回放到首次报警。实际运行需要本地服务提供 route53-qwen27b，导航 seed 100，监督 seed 2，温度为 0。服务权重和录制数据没有打包。

代码中 structured.py 管理三类记忆，arrival.py 处理终点与途中分工，structured_replay.py 连接本地模型。simple.py 与 simple_replay.py 提供原检查时刻、取图与二元判定。实验目录为 experiments/deviation_progress/rxr500/run_20261217_memory_02。
"""
    doc=here/'EvoRecoveryNav_M16.md'
    doc.write_text((here/'method.md').read_text()+details)
    folder=out/'markdown'
    folder.mkdir(exist_ok=True)
    shutil.copy2(doc,folder/doc.name)
    with zipfile.ZipFile(folder/'Markdown.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.write(doc,doc.name)
    source=(here.with_name('run_20261217_diff_01')/'markdown.py').read_text()
    page='<!doctype html>'+source.split('page="""<!doctype html>')[-1].split('"""')[0]
    page=page.replace('M13-diff','M16').replace('导航记忆与偏航识别','三类记忆与终点判断').replace('真实窗口记录和消融表','版本比较和扩大验证结果').replace('Navigation memory and deviation detection','Memory and destination checks').replace('archived windows and ablations','version comparisons and a larger evaluation')
    assert 'PAYLOAD' in page and doc.name in page
    (folder/'index.html').write_text(page.replace('PAYLOAD',base64.b64encode(doc.read_bytes()).decode()))
if __name__=='__main__':export()
