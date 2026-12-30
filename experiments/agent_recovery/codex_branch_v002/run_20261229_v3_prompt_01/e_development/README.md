# e_development · V3 提示迭代

2026-12-30 00:53 UTC 登记。E 完整保留 B 的第一轮复核和第二轮选策略提示，只采用 D 的第三轮执行提示。目标是让交还指令更自然、简短，减少歧义。 [提示](../prompts/e.md)和[候选配置](candidate.json)固定。同一[实验协议](../README.md)，StreamVLN + MDW，seed 100，监督 seed 2，Sol high，default，至多 4 对空闲 GPU。development31 组共 31 条，见[任务清单](episodes.txt)。

从仓库根目录运行 `bash experiments/agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/start.sh e_development`。同名 outputs 目录保存代码快照、运行元数据、工具与轨迹。

## 完成结果

2026-12-30 01:23 UTC 已完成，调度耗时 30.5 分钟。正式配对 31 条，技术中断 0 次。原版 14/31（45.2%），SPL 0.3594。T2 定版 17/31（54.8%），SPL 0.4072。首轮 V3 17/31（54.8%），SPL 0.3571。本组 16/31（51.6%），SPL 0.3454。相对原版救回 4 条，误伤 2 条。另见[逐例成绩](paired.csv)、[配对汇总](comparison.json)与[调度摘要](summary.json)。

E 与 B 在同一批上相比少成功 3 条，误伤多 1 条，外部动作由 710 增至 970。保留观测，不选择 E。
