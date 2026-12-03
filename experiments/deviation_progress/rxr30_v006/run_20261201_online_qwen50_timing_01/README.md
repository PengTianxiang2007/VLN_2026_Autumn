# RxR 50 条在线监督等待计时

从 RxR-CE val_unseen 的 3,669 条英语 Guide 任务按场景占比分配样本，场景内无放回随机抽取 50 条，seed 20261203。[冻结清单](episodes.json)。GPU 1 运行原生 StreamVLN，GPU 0 运行无规则版 Qwen 监督；沿用[两例试跑](../run_20261201_online_qwen2_01/README.md)的六帧窗口和十二个未确认帧上限。Habitat seed 100，Qwen seed 2，原生提示衔接词 seed 100。

按用户更新，仅使用在线组的实测时钟。总时长 T 从初始观测录制完成到该任务处理结束，包括终点监督收尾；等待 W 为行进中等待和终点等待之和。等待耗时增幅按全部完成任务的 ΣW / (ΣT − ΣW) 计算，等待占比为 ΣW / ΣT。两者均以百分数输出。

原定单独的原版对照在执行前取消，在线导航沿用原进程。运行入口为 `python3 -Bu -m experiments.deviation_progress.rxr30_v006.run_20261201_online_qwen50_timing_01.run`。同名 outputs 目录的 online/ 保留计时、轨迹和监督记录，status.json 记录阶段，完成后 wait_summary.json 保存逐条计时及最终百分比。

本批结果纳入[100 条在线计时汇总](../run_20261201_online_qwen100_timing_01/README.md)，另 50 条由后续队列执行。

完成 50/50。每条总耗时 53.94 秒，合计等待 15.04 秒，等待使耗时增加 38.65%，占总时间 27.88%。
