# 四个首轮失败案例的五轮 RSI

固定 R130、R141、R300、R462，均来自原 20 例实验中 W0 正式失败的样本。[名单与配对参照](selection.json)。本次从基础说明 W0 开始，五轮各重新评四条，共 20 个新评分。第一轮使用新轨迹，历史失败仅用于选样。每轮四条都取得正式评分后，由 Codex 读取这四条的反馈，生成下一版 W1 至 W4。轮间成绩按同一 episode 与 seed 配对。

与原实验使用相同的首次报警位姿、seed 100、300 步预算、最多三次局部接管、StreamVLN 交还和 Qwen 监督。执行与轮末总结均为 codex-peng 的 gpt-6.2-sol、low。每轮固定两条导航线，分别处理 R130/R300 和 R141/R462。复用 GPU 3、7 上的两个 Qwen 服务。新实验有独立的评分、经验库、队列和源码快照。

[实时状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_rsi4_01/status.json) · [运行目录](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_rsi4_01/) · [调度器](run.py)。设置 StreamVLN 运行环境后，使用 `run.py supervise --gpus <第一路导航卡> <第二路导航卡>` 启动。实际卡号、监督端点与源码摘要记录在运行目录的 protocol.json 中。

导航 GPU 5、7 重新加载原版 StreamVLN_R2R_v1_3，保留旧队列中暂停的两个导航实例。新进程保留相同 BF16 精度和 FlashAttention 2，解码层权重逐层从 CPU 调入当前 GPU 计算。GPU 5 对接 GPU 3 上的 Qwen，GPU 7 对接 GPU 7 上的 Qwen。新旧导航的墙钟耗时受权重搬运影响。

北京时间 12 月 11 日 02:20 左右按用户要求暂停。正式评分 18/20，四轮全部评分，第五轮 R130、R300 已评分，R141 在途。GPU 7 的旧导航实例保留。
