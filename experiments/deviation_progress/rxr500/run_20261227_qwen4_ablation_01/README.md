# FP8 每 10 动作的记忆模块消融

2026-12-27 UTC，Git 85b1f9e 加工作区。17:53:02 UTC 开始排队。等待[每 14 和 18 步监督](../run_20261227_qwen4_intervals_01/README.md)离线 1,000 条及在线 120 局全部完成并产出配对表后，才申请 GPU。只跑离线 FP8，各消融组 500 条，共 1,000 条。完整对照复用[官方 FP8 的固定 10 步组](../run_20261227_qwen4_fp8_01/README.md)同一批结果。模型回答从头生成，不复用完整组答案。

## 对照原则

开始生成消融数据前固定两组的提示、输出字段及规则。只删除缺失模块的指令和引用，修正必要的表述，不补充替代提示、推理示例或新训练，不依据结果调整报警规则或删选样本。所有完成录制按既定口径配对，保留变好、无变化及变差的结果。具体提示及输出字段见 prompts.json，随运行源码留档。

## 设计

同一批 OpenNav-100 的 200 条与 RxR F 的 300 条原始导航录制，两位专家各一份，导航 seed 100，FP8 监督 seed 2，贪心关闭思考，vLLM TP2，整模常驻 GPU。每 10 次前进或转向监督一次，拟停优先。每条录制首次窗口、途中、拟停分级判断和必要时的靠近复核沿用相同图像与动作。对每组单独构造 system prompt、输入、受约束输出 schema 及状态更新。删除的模块从未初始化，首轮也不生成相应字段。全程无接管、无 Recovery。

|实验组|初次输出|途中输出|后续输入的记忆|持久记忆|
|---|---|---|---|---|
|去进度 no_progress|forks、fact、evidence、verdict|verdict、fact、evidence、forks|上一段观察和最近岔路|temporal、spatial|
|去时空 no_spatiotemporal|cuts、proof、verdict|verdict、proof|子目标表和已完成目标的证据帧|progress|

- 去进度组取消编号词表、切分目标、进度证明和当前目标索引。观察字段只描述可见运动或变化。末段靠近复核取消 goal，只输出 cue 和 assessment。
- 去时空组取消观察事实、事实帧、岔路、出口和选择。末段靠近复核取消 cue，只输出 goal 和 assessment。保留的 proof 是已完成目标的依据，继续检验引用的帧。由于此组不输出独立的 evidence，无法再用它对 verdict 作越界降级。解释差异时须计入这项影响。
- 两组都保留原始指令、输入窗口的动作和图像、拟停 A/B/C/D 分级以及报警规则。途中连续两次 off 才报警，拟停一次 off 即报警。用于连续判定的上次 off 布尔值不传入模型。调用日志仅供评分、审计和中断续跑，不作为额外历史输入。

## 复现和评分

在仓库根目录执行。输出目录为 outputs/deviation_progress/rxr500/run_20261227_qwen4_ablation_01。进度见 status.json，任务由 pipeline.py 排队，复用前序的 tp2_runner.py。check.py 在 CPU 上用构造的判定检查了两个模块各自的初次、途中、拟停和靠近复核，验证 schema 拒绝已删除字段，核对 500 对样本和第二次连续偏航报警，未计入评测。

```bash
AB=experiments/deviation_progress/rxr500/run_20261227_qwen4_ablation_01
tmux -L peng-qwen4 new-session -d -s ablation-01 -c "$PWD" bash "$AB/start.sh"
```

配对按原始录制、专家、动作序列哈希、检查点数和 seed 核验。结果写入 paired.csv、summary.json 与 results.md，分开汇总拟停前、含拟停的失败检出率和成功误报率，列出相对完整组增减的报警条数及百分点变化。离线纯监督与原始导航的 SR 和含失败 SPL 完全相同。

2026-12-27 19:02 UTC 按用户要求停止排队，两组均未启动，保留方案，禁止自动恢复。
