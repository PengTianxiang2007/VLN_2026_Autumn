# 原版 StreamVLN 单条动作墙钟计时

测量 RxR C04（episode 6858，场景 zsNo4HB9uLZ），Habitat seed 100，StreamVLN v1.3，GPU 0。复用 11 月 23 日原版导航评测快照，原生动作队列和评分。记录从 reset 后初始观测到每次 env.step 返回的单调时钟，不保存逐帧 PNG，不调用 JEV 或 Qwen。计时包含导航推理和 Habitat 动作，不含权重加载和场景初始化。模型与仿真在同一卡。

运行命令为在仓库根目录执行 `python3 -B outputs/reproduction/streamvln_rxr/run_20261130_c04_step_timing_01/launch.py`。实际源码、环境来源、启动命令与哈希在[本次输出](../../../../outputs/reproduction/streamvln_rxr/run_20261130_c04_step_timing_01/)中保存。

## 计时结果

C04 原生 STOP 结束，99 个动作，初始观测到终止动作 30.353225409 秒，3.262 步/秒。以每个动作边界起算的 93 个完整两秒窗口中，77 个走了 7 步，5 个走了 6 步，9 个走了 5 步，1 个走了 4 步，1 个走了 0 步。窗口中位数 7 步，F41 起算到 F48。进程总墙钟 114.24 秒，启动到首帧约 76.6 秒（用原版首张调试图写入时刻估计）。计时只代表此 case 和本机环境。当前原版重跑 SR 0/1（0%）、平均 SPL 0，同 episode、seed 的历史原版 SR 0/1（0%）、平均 SPL 0。技术跳过 0 条。

[逐步单调时钟与动作](../../../../outputs/reproduction/streamvln_rxr/run_20261130_c04_step_timing_01/step_times.json) · [两秒窗口统计](../../../../outputs/reproduction/streamvln_rxr/run_20261130_c04_step_timing_01/timing_summary.json) · [原生评分](../../../../outputs/reproduction/streamvln_rxr/run_20261130_c04_step_timing_01/result.json)。

用户在运行中要求评分后保留 StreamVLN。计时评测进程已正常退出，之后用相同权重与 RxR 环境在 GPU 0 单独启动常驻进程。本次只运行一次导航。常驻状态与 PID 见 [model_hold/state.json](../../../../outputs/reproduction/streamvln_rxr/run_20261130_c04_step_timing_01/model_hold/state.json)。常驻进程读取该私有目录的 next_episode.fifo，每行一个获授权的数字 episode ID，沿用已加载模型和原版 evaluator，后续结果写入新的 tasks 子目录。保留至用户另行要求释放。
