# RxR 30 条 Qwen27B 完整 Codex 双卡重跑

使用和[上次运行](../run_20261130_01_qwen_codex_full/README.md)相同的 30 条冻结轨迹、Habitat seed 100、Qwen27B medium、候选采样和首次偏航规则。重新做资格与去重、偏航评审、报警后的同会话 fork 和至终点 240 动作恢复。每 GPU 一个工作进程、各 15 例。每例均从头开始，成功与 SPL 按同 seed 的正式评分逐例配对。

本机 Qwen 单次评审限时从 300 秒调为 900 秒，同一判断含重试的总时限从 600 秒调为 1800 秒。连接立即返回 SSE 响应头并保活，断开后取消适配器的上游请求。模型完整输出仍按 Codex 事件格式交付。候选匹配的 A/B 引用分别限定为该次送入模型的合法帧标签，重试附上具体校验错误。恢复会话必须成功注册 rxr MCP，适配器核对 observe 和 step 函数，要求先获取当前图像。

定向验证使用 311 的四份历史 S03 无效回答。旧路径均被新 schema 拒绝，按原始附件精确映射的帧标签均通过既有校验。独立[8351 F110 真实仿真验证](../../../../outputs/recovery_ablation/rxr30/validation_20261130_02/8351_1796014769821999196/calls.jsonl)复用失败时的父会话，观察并左转后即终止，独立于正式分数。

启动命令为 `RXR30_QWEN_FULL=1 python3 -Bu scripts/run_rxr30_ablation.py launch`。实际提交、源码及新配置见运行目录的 manifest.json 与 source/。配对结果由[summary.json](../../../../outputs/recovery_ablation/rxr30/run_20261130_02_qwen_codex_full/summary.json)持续写入。

2026-11-30 05:01 UTC 双路已获正式有效评审回执。调度器 PID 1919738，GPU0 episode 311、GPU1 episode 99。启动确认后交后台。

## 用户取消

2026-11-30 21:37 北京时间，已按用户指令停止双卡调度、worker、评审和专用适配器。正式配对 17 条，Qwen27B 完整版与同 seed 原版 SR 均为 0/17（0%），平均 SPL 均为 0。3998、4408 技术跳过，3551、10847 在评审中取消，另 9 条未启动。GPU0 已释放，GPU1 的 Spotter 保留服务 49049 继续运行。[取消记录](../../../../outputs/recovery_ablation/rxr30/run_20261130_02_qwen_codex_full/cancelled.json)。
