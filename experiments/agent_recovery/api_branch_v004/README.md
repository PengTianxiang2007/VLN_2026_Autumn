# 无 RSI 的 V3-B 暂定版

[双模型 OpenNav、RxR 补跑](run_20270101_repair_01/README.md) 已完成，新增 1,500 条评分，复用 100 条。RxR-300 的 SR 在 StreamVLN 上从 58.00% 提升至 73.33%，在 ASENA 上从 68.67% 提升至 83.00%。RxR 名单为重建版本。

[ASENA × GPT-6.2-Sol 无 RSI 消融](run_20270101_asena_sol150_01/README.md)已完成。R2R-CE val_unseen 固定 150 条，七组消融共 1,050 条，29 个干预点共 145 条接续。

2026-12-31 07:14 UTC 固定 `api_branch_v004`，供后续 RSI 迭代对照。Git 标签为 `recovery-v3b-api-provisional-20261231`。

[当前版本索引](../current_provisional.json) · [锁定清单](locked.json) · [API 提示词](b.md) · [评分修订](../branch_recovery_v003/scoring_v2.json) · [上一暂定版](../api_branch_v001/README.md)

## 固定内容

- StreamVLN 和 ASENA 与 Qwen4 MDW 并行运行。每条任务共享 500 步，含转向和 STOP，最多接管 3 次。导航 seed 为 100，监督 seed 为 2。StreamVLN 按任务维护提示词随机状态。
- Qwen 每 10 步监督一次，当前判断只能引用本轮展示的图像。连续两个有效窗口判偏航才触发复核。误报解除或交还控制权后重新计数。恢复期间继续更新记忆，暂停行进报警。STOP 仍同步复核。
- 自建 Responses Harness 在同一会话中完成复核、策略选择和恢复执行。误报时保留待执行动作。接受交还后直接恢复导航。
- [评测规则](../../../docs/RUNNING.md#v3-b-恢复评测)区分策略失败、技术中断和重试耗尽。每次请求最多发送 6 次，整题最多尝试 6 次。

## 版本与成绩

固定源码和协议时尚未用这个版本开展导航评测。此前的 R2R、RxR 和 OpenNav 成绩仍对应各自运行时的代码与配置。历史运行目录中的启动脚本保留原任务清单和交接条件。

用 `git show recovery-v3b-api-provisional-20261231:experiments/agent_recovery/api_branch_v004/locked.json` 查看本次清单。源码快照位于 `outputs/agent_recovery/api_branch_v004/selection_20261231_01/source/`。
