# c_development · V3 提示迭代

2026-12-29 23:51 UTC 登记。C 保留 B 的主动取图显示方式。按来时视角识别左右与相似路口，区分看见和实际穿过，交还前校对可通行的方向、重复动作和遗漏的过门动作。 [提示](../prompts/c.md)和[候选配置](candidate.json)固定。同一[实验协议](../README.md)，StreamVLN + MDW，seed 100，监督 seed 2，Sol high，default，至多 4 对空闲 GPU。development31 组共 31 条，见[任务清单](episodes.txt)。

从仓库根目录运行 `bash experiments/agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/start.sh c_development`。同名 outputs 目录保存代码快照、运行元数据、工具与轨迹。

## 完成结果

2026-12-30 00:22 UTC 已完成，调度耗时 31.2 分钟。正式配对 31 条，技术中断 0 次。原版 14/31（45.2%），SPL 0.3594。T2 定版 17/31（54.8%），SPL 0.4072。首轮 V3 17/31（54.8%），SPL 0.3571。本组 16/31（51.6%），SPL 0.3528。相对原版救回 4 条，误伤 2 条。另见[逐例成绩](paired.csv)、[配对汇总](comparison.json)与[调度摘要](summary.json)。

与 B 同批相比少成功 3 条，误伤多 1 条，实际接管由 37 增至 41 次。部分原本能走完的路线在面向多个相似开口时被提前纠正。未发现完全重复的复核帧组请求。保留观察结果，不选 C。
