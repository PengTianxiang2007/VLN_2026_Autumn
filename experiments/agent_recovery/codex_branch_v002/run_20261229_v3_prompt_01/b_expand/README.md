# b_expand · V3 提示迭代

2026-12-29 23:33 UTC 登记。复用 B 原提示，在预先划分的另外 16 条开发任务上确认收益，避免仅按首批表现决定。 [提示](../prompts/b.md)和[候选配置](candidate.json)固定。同一[实验协议](../README.md)，StreamVLN + MDW，seed 100，监督 seed 2，Sol high，default，至多 4 对空闲 GPU。expand 组共 16 条，见[任务清单](episodes.txt)。

从仓库根目录运行 `bash experiments/agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/start.sh b_expand`。同名 outputs 目录保存代码快照、运行元数据、工具与轨迹。

## 完成结果

2026-12-29 23:50 UTC 已完成，调度耗时 16.6 分钟。正式配对 16 条，技术中断 0 次。原版 7/16（43.8%），SPL 0.3533。T2 定版 9/16（56.2%），SPL 0.3942。首轮 V3 10/16（62.5%），SPL 0.3993。本组 10/16（62.5%），SPL 0.3980。相对原版救回 3 条，误伤 0 条。另见[逐例成绩](paired.csv)、[配对汇总](comparison.json)与[调度摘要](summary.json)。

扩展组 40 次复核，100 次取图，无完全重复的帧组。合并两个互斥开发组后，B 成功 19/31，首轮 V3、T2 各 17/31，原版 14/31。原版失败 17 条中救回 6 条，原版成功 14 条中误伤 1 条。少数失败仍反复指向同一开口或仅凭相似的地标认定完成。
