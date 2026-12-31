# 自建 Responses Harness 的 V3-B Recovery

2026-12-30 21:55 UTC · [RxR D、E](run_20261230_v3b_rxr_de_01/README.md) 完成 600/600。StreamVLN 成功数从 168 增至 224，ASENA 从 198 增至 248，各 300 条。两条中断已补评。后续 R2R 转入 [api_branch_v003](../api_branch_v003/README.md)。

## 2026-12-30 暂定版 · 自建 Harness V3-B（无 RSI）

2026-12-31 起，当前暂定版为 [api_branch_v004](../api_branch_v004/README.md)。本页保留首次固定的版本及其评测记录。

2026-12-30 17:12 UTC 依用户指定固定。[当前版本索引](../current_provisional.json) · [锁定清单](locked.json) · [实际提示词](run_20261230_v3b_rxr_de_01/b.md)。本地 Git 标签为 `recovery-v3b-api-provisional-20261230`。后续改动单独登记新版本，保留这份基线。

- StreamVLN 或 ASENA 与 Qwen4 MDW 完整版并行。监督每 10 步异步评审，STOP 同步。保留时空记忆和进度记忆。
- 每次报警创建一个自建 Responses 会话，使用 gpt-6.2-sol high，普通速度、直连。按复核、选择方式、执行恢复分三次输入。复核不预载图片，由模型调取观测。仅明确误报时原样放行，偏航或证据不足进入下一阶段。
- 先转向确认。正确支路可见且能用清晰指令可靠接回时优先原地改写，否则物理回到走错的分叉点并对准正确出口。交还时重置专家，删去已完成部分，尽量复用未完成的原始指令。
- 导航 seed 100，监督 seed 2。单任务共享 500 步，至多三次接管，单次接管不另限动作数。进入恢复后专家可以接其他任务，交还后同组优先续跑。最多 4 对 GPU，最多 15 个并发恢复会话。
- [首批 500 条](run_20261230_v3b_500_01/README.md)和[追加 RxR D、E 600 条](run_20261230_v3b_rxr_de_01/README.md)共六组使用相同的恢复协议。当前追加批次增加直连路由切换和常驻服务交接。清单记录每组实际启动来源、共享协议和 122 个文件的 SHA256。未纳入动态评分表、进程租约或密钥。交接脚本含当时的进程信息，仅供审计。
- 本地源码副本位于 `outputs/agent_recovery/api_branch_v001/selection_20261230_01/source`。可用 `git show recovery-v3b-api-provisional-20261230:experiments/agent_recovery/api_branch_v001/locked.json` 查看锁定清单。历史 `current_best.json` 仍由已启动实验校验，保留原内容。完整 Recovery 的现行暂定版以本页和新索引为准。

2026-12-30 17:00 UTC · [自建 Harness V3-B 俯视回放](run_20261230_v3b_500_01/exports/map200_01/README.md)已[发布 200 条](http://134.175.18.101/vln/v3b_api_recovery_map200_web_20261230_01/index.html)。从前批 500 条中选取 StreamVLN 120 条、ASENA 80 条，含全部 146 条接管。仅展示地图，支持原版与 V3-B 逐步对比。

2026-12-30 16:33 UTC · [自建 Harness 600 条常驻交接](run_20261230_v3b_rxr_de_01/handover/README.md)。前批 500/500 已全部评分。GPU 2、3 及 0、5 随早结束的进程退出，剩余 GPU 6、1 和 4、7 的导航与监督模型均直接接续。已取得新批首条评分。StreamVLN 先跑，ASENA 等待可用卡对。

2026-12-30 15:11 UTC · [自建 Harness V3-B 追加 600 条](run_20261230_v3b_rxr_de_01/README.md)已排队。按最新要求等 500 条全部正式评分后再跑 StreamVLN、ASENA 各 300 条，沿用 RxR D、E 各 150 条。自建 API 直连 Sol high，最多 15 路 Recovery。旧版 Codex 队列保持停止。

2026-12-30 12:28 UTC · [原批次续跑](run_20261230_v3b_500_01/README.md)。保留原有 3 条正式评分，继续其余 497 条。

[首轮 500 条](run_20261230_v3b_500_01/README.md)沿用完整 V3-B 的提示、记忆、导航工具、控制器与异步调度。每次报警创建一个独立的 API 会话，按复核、选路、执行三次输入，最多并行 15 个会话。

[自建 Harness 500 条](run_20261230_v3b_500_01/README.md) · 2026-12-30 11:01 UTC · API V3-B 调度记录 1499635，已中断 3/500。

2026-12-30 21:55 UTC · [自建 Harness V3-B RxR D、E 追加评测](run_20261230_v3b_rxr_de_01/README.md)完成，已评分 600/600。调度记录 1609470。

[自建 Harness 500 条](run_20261230_v3b_500_01/README.md) · 2026-12-30 21:56 UTC · API V3-B 调度记录 1578823，已完成 500/500。
