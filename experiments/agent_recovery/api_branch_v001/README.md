# 自建 Responses Harness 的 V3-B Recovery

## 当前暂定版 · 自建 Harness V3-B（无 RSI）

2026-12-30 17:12 UTC 依用户指定固定。[当前版本索引](../current_provisional.json) · [锁定清单](locked.json) · [实际提示词](run_20261230_v3b_rxr_de_01/b.md)。本地 Git 标签为 `recovery-v3b-api-provisional-20261230`。后续改动单独登记新版本，保留这份基线。

- StreamVLN 或 ASENA 与 Qwen4 MDW 完整版并行。监督每 10 步异步评审，STOP 同步。保留时空记忆和进度记忆。
- 每次报警创建一个自建 Responses 会话，使用 gpt-6.2-sol high，普通速度、直连。按复核、选择方式、执行恢复分三次输入。复核不预载图片，由模型调取观测。仅明确误报时原样放行，偏航或证据不足进入下一阶段。
- 先转向确认。正确支路可见且能用清晰指令可靠接回时优先原地改写，否则物理回到走错的分叉点并对准正确出口。交还时重置专家，删去已完成部分，尽量复用未完成的原始指令。
- 导航 seed 100，监督 seed 2。单任务共享 500 步，至多三次接管，单次接管不另限动作数。进入恢复后专家可以接其他任务，交还后同组优先续跑。最多 4 对 GPU，最多 15 个并发恢复会话。
- [首批 500 条](run_20261230_v3b_500_01/README.md)和[追加 RxR D、E 600 条](run_20261230_v3b_rxr_de_01/README.md)共六组使用相同的恢复协议。当前追加批次增加直连路由切换和常驻服务交接。清单记录每组实际启动来源、共享协议和 122 个文件的 SHA256。未纳入动态评分表、进程租约或密钥。交接脚本含当时的进程信息，仅供审计。
- 本地源码副本位于 `outputs/agent_recovery/api_branch_v001/selection_20261230_01/source`。可用 `git show recovery-v3b-api-provisional-20261230:experiments/agent_recovery/api_branch_v001/locked.json` 查看锁定清单。历史 `current_best.json` 仍由已启动实验校验，保留原内容。完整 Recovery 的现行暂定版以本页和新索引为准。

[首轮 500 条](run_20261230_v3b_500_01/README.md)沿用完整 V3-B 的提示、记忆、导航工具、控制器与异步调度。每次报警创建一个独立的 API 会话，按复核、选路、执行三次输入，最多并行 15 个会话。

[自建 Harness 500 条](run_20261230_v3b_500_01/README.md) · 2026-12-30 11:01 UTC · API V3-B 调度记录 1499635，已中断 3/500。
