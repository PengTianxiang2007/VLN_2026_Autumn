# VLNVerse 50 条成功轨迹偏航消融

源为 StreamVLN VLNVerse 原版 seed 2，按 ID 排序，以 seed 2 从 99 条成功轨迹中无放回抽取 50 条。清单记录原始导航评分和对应录像。用户确认后启动。沿用 EasyJEV v004、v002 active 采样和 Qwen27B 三组偏航判断。

从 H.264 录像左上角裁取 640×480 前视 RGB，以 JPEG 95 保存。EasyJEV 评分各动作前观测，Qwen 在 GPU1 串行评审。三组各自首次报警停止，保存报警位置及区间判断的回退目标。启动命令为 crossing_vllm27 环境下执行 python -Bu experiments/deviation_progress/vlnverse43/run_20261129_success50_three_01/run.py。对应 outputs 目录下保存版本哈希、状态、逐请求回答与结果。
