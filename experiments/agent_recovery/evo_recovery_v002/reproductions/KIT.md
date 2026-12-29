# EvoRecoveryNav · 最小复算包

在解压后的 EvoRecoveryNav_replay 目录运行。使用 Python 3.9 或更新版本的标准库。无需网络、GPU、模型或场景库。带 --gpu 的仿真入口需要项目工作区，不包含在本包。

    python3 -IBS replay.py
    python3 -IBS scripts/evo_handback_example.py
    python3 -IBS audit/verify.py --show 13/new
    python3 -IBS audit/verify.py --show 55/open

第一条从空表开始，重算四批反馈、校验原始表和反馈的摘要，然后按已执行动作独立重建受控回归与真实物理回退的选择。最后才读取对应的配对评分。第二条用任务 1136 的动作解释给定回退后专家能取到的历史帧号。后两条从逐题终局重新计算成功数、成功率、含失败的平均 SPL、按题和整栋建筑的比较。对照的全部未汇总数据在 audit/cases.csv。相同任务会在不同干预和研究中重复出现，样本量不能跨研究相加。

## 优先阅读交还接口

[核心文件](core/evo_handback.py)只读当前时刻、纠偏期间实际执行的动作和上批的八个计数。在目录内用普通 Python 可运行下面这段。F 代表前进 0.25 m，L、R 是向左、向右转 15°。应至少有一个 F。若交还为第 40 帧，cutoff=34 表示最后六次附加转向用于设定朝向，不作为历史。未设截止时刻默认取实际交还之前。下例只演示选择与一次成功位的更新。更新结果是另一张表，原表保持不变。

```python
from core.evo_handback import load_state, decide, next_block
bank = load_state()
d = decide(bank, frame=40, correction="FFLLLRRR", cutoff=34)
print(d.sector, d.angle, d.arm, d.slots)
following = next_block(bank, [(d, 1)])
```

## 从空表开始学习

只运行默认策略不能从空表学到历史的价值。冷启和历史都至少被选过两次，历史才有可能胜出。[训练函数](core/evo_handback_training.py)在每批开始时复制已发布计数。首批在每种转角内按冷启、历史交替，此后在同种转角的第 3、6、9… 个交还处反转一次。批内顺序事先固定。下面使用实际训练流水，每次选择时不传入选择标签或结果。

```python
import json
from pathlib import Path
from core.evo_handback import load_state, next_block
from core.evo_handback_training import training_block

bank = load_state("zero")
for k, batch in enumerate(json.loads(Path("records/interface.json").read_bytes())):
    choose = training_block(bank, k)
    feedback = []
    for event in batch["events"]:
        d = choose(frame=event["frame"], correction=event["correction"], cutoff=event["cutoff"])
        assert d.arm == event["arm"] and d.sector == event["context"]
        feedback.append((d, event["bit"]))
    bank = next_block(bank, feedback)
assert bank == load_state()
```

接入真实纠偏器时，在选定输入后运行一次接续，结束时只交付它的终局位。在不相交的任务上评测时固定 bank，只用 decide。正式训练的纠偏由参考路线辅助，结果不等于独立在线学习。

## 如何核对结论

最后的 Delayed feedback 来自实验 59。按 records/order.json 每栋楼先做完全部选择，再从实验 55 已经实走的分支中只把本策略选中的每个结果交给 [计数器](sequential.py)。重算完该策略的 100 个任务才核对记录的成功位和 SPL。整套计划未增加一次仿真。保持 G4 贪心更新的版本叫 greedy，只带两位偏好并探索的版本叫 refresh，固定初始偏好且同探索位置的是 fixed_probe。后两者所有试探的成败都计入。分支复用模拟了经验的顺序作用，不能充作一套独立的新测试。

- **核心交还策略**。records/interface.json 只携带做过的一次纠偏、时刻、训练时的选择及终局位。每条由更新前的表和已定探索分配恢复选择。用于复核的 records/decisions.json 不含成绩。43、52 是有几何帮助和人工朝向的压力测试，训练同样使用这种纠偏。55 在实际报警时反走，由同一张表决定交还。第一条命令中 55 只统计真正反走的题，完整每组 100 题的原版和策略由 audit/verify.py 给出。
- **独立策略**。angle 从实际动作估计复访，release 根据新提案复核后选择原地或反走，abstain 使用 44 的分支记录，按事先登记的掩码只读维持原会话或实际反走其中一个结果。stop 则在原生 STOP 与重读建议有分歧时，使用实际选择的终局位。它们用于检验不同的问题，不会串接。前三个原始发布文件含四次状态输入、输出与反馈摘要。abstain 复算离线遮蔽表。
- **复核范围**。本包核对已记录的反馈能否得到已发布的规则、静态动作能否得到已公布的选择，以及端点能否得到报告数字。没有原始像素与几何，无法从零验证物理可达、判别器分数、导出的图像或模型输出。每次正式仿真的逐题接管成本另见全项目工作簿。请留意同题同触发的 Sol 完全接管版缺失。

### 从实际分配重算交还角度

实验 60 的训练器没有 45° 这个输入。records/boundary.json 记录每个训练角度、抽签值、实际输入、其抽中概率的六倍和终局位。复算前会用当时已经发布的状态和该次抽签检查实际选择。然后只在一个角度格加一个整数。输出的 13 个 C 或 H 依次对应 0°、15°、…、180°。H 是真实历史，C 是冷启。records/angles.json 只保留测试时的转角和索引，缺失表示未发生反走。

在 [replay.py](replay.py) 的 verify_boundary 中，第一轮、合并、手写和最终版本都先根据角度取对应输入，再在实验 52–55 的原分支上核对成功位和 SPL。两种视角的检验以每道题的平均值为单位。每批只有一种被选输入，不能从训练期各格观察均值直接读取部署策略会怎样。可从解压目录运行下列对照。

    python3 -IBS audit/verify.py --show 60/52/rxr
    python3 -IBS audit/verify.py --show 60/55/open
