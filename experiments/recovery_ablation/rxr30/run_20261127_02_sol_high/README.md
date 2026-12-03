# RxR 30 例完整方法 · GPT-6.2 Sol high

2026-11-27。在与 run_20261127_01 相同的 30 个 episode 上重新运行完整方法。节点资格、去重、偏航判断与接管分支均使用 gpt-6.2-sol，reasoning effort 为 high，代理 7892。每例独立评审，仅复用冻结的观测、采样候选、位姿和原生对照成绩。配置 seed 100，5 帧可用延迟，6 帧补图，首次报警后按登记位姿接管，显式指定回退点并续走至原任务终点，每例 240 个移动动作。完整方法的检测与 recovery 提示词沿用同批 Astra 实验。

GPU0 和 GPU1 各分配 15 个工作进程，场景按上一轮分配。启动命令为 `RXR30_FULL_SOL_HIGH=1 python3 -Bu scripts/run_rxr30_ablation.py launch`。输出目录为 outputs/recovery_ablation/rxr30/run_20261127_02_sol_high，保存版本、源码快照、分支回执、评分和汇总。

启动确认：调度器 PID 2692357，两个 GPU 各分配 15 例，30 个会话配置均为 gpt-6.2-sol / high。2026-11-27T16:33:52.257801+00:00 核对到 30 个有效初始化回执。
