# OpenNav-100 · 原版 StreamVLN 三次记录

2026-12-18 UTC。用户要求补跑两轮完整原版。两轮均从真实起点运行，每条独立重置 Habitat 和专家状态。seed 100，最多 500 动作，原生 STOP，3 米成功半径。原版不接管，不启用 Recovery，不改变专家指令。仅运行这两个新批次，不把其他已有局部原版计入投票。

|记录|来源|用途|
|---|---|---|
|R1|[12 月 11 日两路](../../deviation_progress/opennav100/run_20261211_online_01/README.md)，StreamVLN 纯导航，旧监督旁观|第一次成败|
|R2|GPU 0，[round2](../../../../outputs/agent_recovery/evo_recovery_v001/run_20261218_native_repeat_01/round2/)|第二次成败，后续同接口、同卡主对照|
|R3|GPU 1，[native3](../../../../outputs/agent_recovery/evo_recovery_v001/run_20261218_native_repeat_01/native3/)|第三次成败|

R2、R3 使用相同的 StreamVLN 入口，按场景排序，分别整模常驻。相同 seed 的重复运行相关，不当作多个独立样本。每个 episode 最终只占一行。R1 入口不同，结论应同时参考两次新跑的数据。

[筛选脚本](screen.py) 在两轮完整后核对 ID、seed、场景、指令、步数和成败。沿用先前按相同路径和反向路径归组后的划分。50 条留出路线无条件排除出迭代，保留供锁版后验证。只在其余 50 条上将每条三次中失败至少两次的任务纳入开发，按场景内的路线分组划出专项测验组后再扩展。不得根据曾经报警、历史救回或新版本成绩二次挑选任务。筛选结果不送给 Codex。[输出目录](../../../../outputs/agent_recovery/evo_recovery_v001/run_20261218_native_repeat_01/screen/)

启动记录。GPU 0 最初按串行方案启动 [native.py](native.py)。随后按用户指定 [round3.py](round3.py) 在 GPU 1 启动。原串行任务的第二次循环由 [transition.py](../run_20261218_sol_filtered_01/transition.py) 在 GPU 0 完成 100 条后终止，避免重复，状态 143 表示切换。是否完整以轮次各自的 100 个正式结果和筛选校验为准。GPU 0 随后进入新的常驻导航进程，GPU 1 转入监督。进度可运行本目录 progress.py。

## 完成情况

12:28 UTC 全部完成。R1 成功 49/100（49%），含失败平均 SPL 0.438486。R2、R3 各成功 52/100（52%），平均 SPL 0.455767。两轮新结果中 100 条的成败、SPL 和步数均逐条一致。不能把相同配置重测视为独立随机试验。三轮中开发组失败 0、1、2、3 次的任务依次有 21、3、3、23 条。筛选得到 26 条，初筛 8 条，扩展 9 条，专项测验 9 条。另有 50 条按原计划隔离。R2 和 R3 均在这 26 条上失败，筛选后的开发实验无法估计原先成功任务的误伤率。

[汇总](../../../../outputs/agent_recovery/evo_recovery_v001/run_20261218_native_repeat_01/screen/summary.json) · [开发集明细](../../../../outputs/agent_recovery/evo_recovery_v001/run_20261218_native_repeat_01/screen/development.csv) · [在线迭代](../run_20261218_sol_filtered_01/README.md)

## 12:37 UTC 固定共享场景划分

用户确认需要共享场景。[划分代码](partition.py) 先在 26 条中按场景和无向完整参考路径归组。7 个场景共 24 组路径。沿用固定顺序，每个场景的第一组路径纳入初筛，包含同路径的两条指令。每个场景留出一条任务，含至少五条指令的两个场景各留两条。满足数量且路径组完整的候选以固定哈希排序选取，不依赖分数。其余进入扩展。

初筛 8、扩展 9、专项测验 9。初筛和专项测验都含全部 7 个场景，组间共享参考路径 0 条（正反向均检查）。同场景路线可能有局部重叠。按用户本次要求，独立性指未参与这轮 Sol 迭代。此前的检测器和历史恢复实验可能使用过这些路线。

专项清单只以 reserved_shared/hard_test.txt 为准，SHA-256 为 8d10bd2638b80afeeebfb268467059a7ff3b4843a9c3f41bd891019cd01c6bde。12:34 的两整场景版本已作废，存档于 superseded_1234。原来的 50 条留出不变。日常开发读取 screen 目录，不能用专项结果继续调参。
