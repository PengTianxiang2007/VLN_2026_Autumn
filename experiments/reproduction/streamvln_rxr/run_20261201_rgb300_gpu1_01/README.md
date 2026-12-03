# GPU 1 原版 StreamVLN RxR-CE 随机 300 条

从 val_unseen 的英语 Guide 指令按场景比例无放回随机抽 300 个 episode，抽样 seed 20261201，允许与历史批次重合，Habitat seed 100。复用原生评测和 StreamVLN v1.3 权重。GPU 1 的既有恢复仿真同时运行，启动器保留 22,000 MiB 可用显存门槛并使用本项目的 GPU 锁。

从初始状态开始，逐动作保存 640×480 无损前视 RGB、机器人与 RGB 相机 XYZ、四元数和朝向、动作、碰撞与终止标记。原始指令与参考路线见每例 episode.json，评分与对应录制目录见结果文件。

[冻结清单](episodes.json)。运行命令为 `STREAMVLN_VENV=/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/backbone/streamvln/.venv python3 -Bu scripts/run_rxr_rgb_subset.py run run_20261201_rgb300_gpu1_01 --gpu 1`。工作区源码与版本指纹见同名输出目录的 source/versions.json；评测进程使用冻结入口。

2026-12-01T11:12:16+00:00 按用户要求暂停，保留 GPU 1 上的 StreamVLN 和仿真状态。已评分 40/300，SR 18/40（45.0%），平均 SPL 0.3462，技术跳过 0。评测 2319263、torchrun 2318844、主管 2318833 已 SIGSTOP。

2026-12-01T11:15:02+00:00 按用户要求用 SIGCONT 恢复上述三个原进程，沿用原模型和仿真现场，从已评分 40/300 处继续原版录制。恢复后评测日志已写入新动作。

2026-12-01T14:18:09+00:00 已暂停于 260/300，保留 GPU 1 模型与仿真。有效评分 253 条，SR 123/253，平均 SPL 0.3854，技术跳过 7 条。

2026-12-01T14:31:20+00:00 · 运行中断，原因见 status.json 和 run.log（）。

2026-12-01T14:33:52+00:00 按用户要求为新的在线试跑退出旧进程；已有 260 条和未结束的采集现场文件保留。
