# StreamVLN 在 RxR-CE 上的原版复现

[GPU 1 原版 StreamVLN RxR 随机 300 条逐动作录制](run_20261201_rgb300_gpu1_01/README.md)。已录制 260/300，旧进程已退出。

[原版 StreamVLN 单例 C04 动作计时](run_20261130_c04_step_timing_01/README.md)。99 步用时 30.35 秒，两秒窗口中位数 7 步。本次与同 seed 历史原版均为 SR 0/1（0%）、平均 SPL 0。

2026-11-27 [RxR-CE 在线完整方法 100 条](run_20261127_03_online100_astra62_medium/README.md) 已提交。GPU0、GPU1 各 50 条，StreamVLN 实时导航，评审与恢复使用 gpt-6.2-astra medium。

[400 条英语 Guide 任务与逐动作 RGB 采集](run_20261123_01/README.md)。指标、采样范围、源码和运行状态见批次记录。
