# d_development · V3 提示迭代

2026-12-30 00:22 UTC 登记。D 从 B 出发，复核更注重实际走入的路径和自行纠正。回到可行走的朝向，给出自然、简洁的衔接语，保留未完成原文。 [提示](../prompts/d.md)和[候选配置](candidate.json)固定。同一[实验协议](../README.md)，StreamVLN + MDW，seed 100，监督 seed 2，Sol high，default，至多 4 对空闲 GPU。development31 组共 31 条，见[任务清单](episodes.txt)。

从仓库根目录运行 `bash experiments/agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/start.sh d_development`。同名 outputs 目录保存代码快照、运行元数据、工具与轨迹。

## 完成结果

2026-12-30 00:53 UTC 已完成，调度耗时 30.2 分钟。正式配对 31 条，技术中断 0 次。原版 14/31（45.2%），SPL 0.3594。T2 定版 17/31（54.8%），SPL 0.4072。首轮 V3 17/31（54.8%），SPL 0.3571。本组 19/31（61.3%），SPL 0.3895。相对原版救回 7 条，误伤 2 条。另见[逐例成绩](paired.csv)、[配对汇总](comparison.json)与[调度摘要](summary.json)。

与 B 同为 19/31，原版失败多救回 1 条，原版成功多误伤 1 条。B 的误伤更少，按预先约定的顺序暂居首位。D 的简短起步指令值得检验，但复核在同一任务中多次放行，部分轨迹继续绕行，外部动作由 B 的 710 增至 873。
