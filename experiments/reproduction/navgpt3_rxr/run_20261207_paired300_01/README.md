# NavGPT3-8B 与 StreamVLN 的 RxR 配对 300 例

从 StreamVLN 在线监督 500 例的冻结列表中按顺序取前 300 条原版有正式评分的英语 Guide val_unseen episode。配对依据为 episode ID、场景、轨迹和 Habitat seed 100。[清单与原版成绩](episodes.json) · [原版批次](../../streamvln_rxr/online500_20261201/README.md)

NavGPT3-8B 使用官方独立 VLA、3072 视觉 token、precompute 帧缓存、BF16、SDPA 和最多 400 步。机器人按官方 waypoint 执行与连续两次到达判断停止。使用本项目 Habitat-Sim 0.2.4，摄像机规格构造和视场参数按其接口适配。配对的是相同初始任务；两种模型各自使用原生动作协议。原版记录的时间包含当时 Qwen 监督等待。

每步记录模型实际输入的前、右、后、左四张 400×400 无标注 PNG。每次尝试的 trace.jsonl 逐步列出四个文件、机器人在世界坐标系的 XYZ（米）、朝向四元数（WXYZ）、航向角（弧度）、产生此状态的动作、UTC 时间和单调时钟已用秒数。第 0 步是初始状态，最后一步是终止观测。每例统计含放置、推理、渲染、写图及评分的墙钟总耗时，并分别记录策略请求、观测记录及环境动作耗时。模型加载另计。

2026-12-07 曾在共享的物理 GPU 6 加载权重，按用户最新指令在首条导航开始前停止，并以 `python3 wait_for_gpu.py` 恢复空卡队列。队列每 30 秒检查一次，任一物理卡空闲后自动运行，模型与 Habitat 共用选中的卡。队列锁防止重复启动。每次失败保留独立目录并重试一次，同 episode 的正式结果只计一次。

12 月 8 日北京时间 11:07，队列选中空闲 GPU 1。11:27 权重加载到 42/754 时触发原有的启动总时限，尚无轨迹或评分。已将启动超时条件改为连续 20 分钟没有新的加载日志，恢复空卡等待。

12 月 8 日北京时间 14:09，按用户指令退出空卡等待，运行 `python3 wait_for_gpu.py --share-gpu 6`。模型服务和仿真使用物理 GPU 6，采用修正后的启动超时判定。

[队列状态](../../../../outputs/reproduction/navgpt3_rxr/run_20261207_paired300_01/queue.json) · [配对成绩与计时](../../../../outputs/reproduction/navgpt3_rxr/run_20261207_paired300_01/summary.json)

12 月 8 日北京时间 15:35，按用户要求将 NavGPT3 从 GPU 6 切至 GPU 1。启动命令为 `VLN_TIMING_REPLAY_EPISODE=6003 python3 -Bu wait_for_gpu.py --share-gpu 1`。9 条已评分结果保留。单独复测 6003（seed 100）后，从未评分的 2521 开始续跑，保留此前未完成的轨迹。复测写入批次下的 `gpu_timing/gpu_1/6003/`，独立于正式评分。换卡前记录见 [原始计时](../../../../outputs/reproduction/navgpt3_rxr/run_20261207_paired300_01/swap_20261208_gpu1_gpu6/before_6003.json)。

NavGPT3 两次均为 67 步且成功，全部 68 个观测位姿一致。整条墙钟耗时从 230.63 秒增至 281.22 秒，初始观测从 4.46 秒增至 47.23 秒，策略请求累计耗时从 202.65 秒降至 199.53 秒。复测未重复计入正式成绩，两组已在新卡续跑。[换卡前后计时对照](../../../../outputs/reproduction/navgpt3_rxr/run_20261207_paired300_01/swap_20261208_gpu1_gpu6/episode_6003_comparison.json)

12 月 8 日北京时间 17:19，按用户要求停止 NavGPT3 队列、导航进程和模型服务，已核对 GPU 1 上本任务显存释放。已评分 16/300，NavGPT3 成功 9/16（56.25%）、平均 SPL 0.4175，同 16 条历史 StreamVLN 成功 6/16（37.50%）、平均 SPL 0.3099。第 17 条 9275 已保留至第 10 步的四视角和位姿。
