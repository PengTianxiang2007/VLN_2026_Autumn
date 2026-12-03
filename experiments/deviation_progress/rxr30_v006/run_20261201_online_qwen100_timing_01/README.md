# RxR 100 条在线监督等待计时

[原有 50 条](../run_20261201_online_qwen50_timing_01/README.md)完成后，GPU 1 接续运行[新增 50 条](episodes.json)，GPU 0 复用常驻 Qwen。按原始 3,669 条英语 Guide 样本的场景占比以最大余数法分配 100 条的总配额，减去第一批已分配的名额，场景内剔除已选任务后按数字 episode ID 排序，无放回抽样，seed 20261204。两批共 [100 个唯一 episode](cohort100.json)。

后批直接使用前批冻结的原生评测器、配置和提示词。Habitat seed 100、Qwen seed 2、提示衔接词 seed 100。六帧选点与去重，无规则版偏航评审，未确认观测上限十二帧。总时间 T 包含行进和终点等待，合计等待 W；全批耗时增幅 = 100 × ΣW / (ΣT − ΣW)，另列等待占总时长的百分比及各项每条均值。

排队命令为 `python3 -Bu -m experiments.deviation_progress.rxr30_v006.run_20261201_online_qwen100_timing_01.run`。同名 outputs 目录中的 status.json 记录队列状态，additional50_summary.json 保存后 50 条结果，wait_summary.json 为 100 条的逐条结果和总汇总。源码指纹见 protocol.json。

总汇总的 successful_no_alarm 字段单列原生评分成功且 Qwen 全程未报警的任务。等待含行进中等待与终点等待，增幅沿用同组 ΣW / (ΣT − ΣW)。

完成 100/100。每条总时长 51.66 秒，行进等待 9.73 秒、终点等待 5.65 秒，合计等待 15.38 秒。等待增加耗时 42.38%，占总时长 29.76%。
