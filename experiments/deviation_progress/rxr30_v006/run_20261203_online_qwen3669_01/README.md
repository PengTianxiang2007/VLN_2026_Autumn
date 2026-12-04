# RxR 英语 Guide 全集在线偏航监督

新运行覆盖 val_unseen 的全部 3,669 个英语 Guide episode，含先前 500 例。复用 500 例的冻结 StreamVLN、Qwen 27B 配置、提示词、原生评分、Habitat seed 100 和监督 seed 2。保留初始至终止逐帧前视 PNG、机器人与相机位姿、动作、监督事件和等待计时。只监督、不接管。GPU 0 复用项目现有 27B，GPU 1 按原有准入规则等待空闲后导航。旧实验保留。

在主仓库执行 `python3 -Bu experiments/deviation_progress/rxr30_v006/run_20261203_online_qwen3669_01/run.py`。同名 outputs 目录的 status.json 记录实际阶段，protocol.json 记录源版本和命令，online/result.json 逐例追加，完成后生成 summary3669.json。

启动资源更新：14 例队列已结束。GPU 1 可与明确保留的 R500 worker 1802342 共享，仍要求至少 22,000 MiB 空闲；出现其他 worker 时继续等待。

模型释放后的接续：调度器每 30 秒检查项目锁、显存及进程。导航卡空闲且原监督服务可用时复用服务；否则等两卡空闲，按原配置将 27B 加载到 GPU 0，服务就绪后在 GPU 1 加载 StreamVLN。跳过已有评分，重试未完成 episode。只回收本队列启动的服务。

已按用户指令中止，已完成 287/3669 条；运行队列、StreamVLN 与本次 27B 服务均已退出，GPU 0、1 已释放。 已评分明细和同 seed 配对汇总见 [progress_snapshot.json](progress_snapshot.json)。
