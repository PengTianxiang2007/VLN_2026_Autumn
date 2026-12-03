# RxR 新增 400 条纯 Qwen 在线监督

[在线监督 500 条中随机 30 条偏航报警回放](exports/online_alarm30_01/README.md)已发布，支持对照首次报警节点和结果实际返回帧。

按场景任务数比例从 3,569 条剩余英语 Guide val_unseen 任务中无放回抽 400 条，seed 20261205。排除上一批 100 个 episode，保留其他历史曝光，不按成败筛选。[新增 400 条清单](episodes.json)和[500 条合并清单](cohort500.json)。

沿用上一轮冻结的 StreamVLN 原生评测器和 Qwen 三份提示词，GPU 1 原生导航，GPU 0 常驻服务监督。Habitat seed 100、提示衔接词 seed 100、Qwen seed 2。六帧选点、same 保留早帧、相邻有效节点间取至多八张图，最多十二个未审完的观测。首次报警记录 A、B 和实际返回帧，语义进度停在最后确认节点；选点、去重与原生导航继续到终点。全程录制逐动作 RGB 和位姿。

分原生成功和失败统计轨迹报警率；正式导航评分给出 SR、平均 SPL 和技术跳过。所有计时完整的任务及成功且未报警子集分别汇总平均行进等待、终点等待、合计等待与等待增幅 ΣW/(ΣT−ΣW)。新增批 400 条和累计 500 条分别汇总。

仓库根目录启动命令为 `python3 -Bu -m experiments.deviation_progress.rxr30_v006.run_20261201_online_qwen400_01.run`。同名 outputs 目录保存 protocol.json、status.json、online/run.log、逐任务结果、summary400.json 和 summary500.json。

完成 400 条，SR 216/389、平均 SPL 0.46584664811262944。平均等待 15.26 秒/条，增幅 36.69%。

完成 500 条，SR 279/486、平均 SPL 0.48164524551945925。平均等待 15.28 秒/条，增幅 37.71%。
