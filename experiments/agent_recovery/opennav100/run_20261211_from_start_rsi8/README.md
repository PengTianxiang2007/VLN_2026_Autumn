# OpenNav100 全部 100 个 episode 从起点重跑，8 轮 RSI

8 轮任务已完成。2026-12-12 08:21:17 UTC 按用户要求停止常驻进程 PID `2680822` 及其子进程。原始结果保留。[停止时的快照](../../../../outputs/agent_recovery/opennav100/run_20261211_from_start_rsi8/stopped_by_user.json)

每轮使用相同的 OpenNav100 episode、起始位置与朝向、原始指令和 seed 100。首段依据当轮原始观测执行 StreamVLN 和 Qwen 在线监督。无报警的任务直接按 Habitat 原生指标评分。有报警的任务保存本轮实测前缀，在实际交接帧启动 Sol low，沿用 300 移动预算与最多 3 次接管。交还片段优先于下一条首次导航。每轮 SR、SPL 都来自当轮的 100 条正式评分。历史原版记录只作同 episode、同 seed 配对对照。

从新的 W0 开始。每完成 100 条，用 Astra xhigh 总结为下一轮经验，保留完整 notes、skills 和 cases。新队列与原来的十轮固定报警集有独立输出。首段 capture 保存原始 RGB-D 和位姿；其后的动作及观测见各 attempt 的 actions.jsonl 和 frames。每轮每例发生技术中断时保留原 attempt，正式分数按唯一 case 去重。

[运行状态和逐例记录](../../../../outputs/agent_recovery/opennav100/run_20261211_from_start_rsi8/)。从对应 StreamVLN 环境运行本目录 full_start.py。队列结束后保留模型。
