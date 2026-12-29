# StreamVLN 原版 OpenNav100 偏航回放

2026-12-13 UTC 排在 ASENA 同协议回放之后。Git 85b1f9e 加本地增量。取 run_20261211_online_01 两路原版 StreamVLN 的 100 条轨迹和 8390 帧，导航 seed 100，Qwen3.8-27B-FP8 seed 2。按原始 RGB、指令重新推理，旧报警不参与推理。与 ASENA 共用相同版本 QwenSupervision、提示及服务参数。按六帧窗口选取候选，去重后相邻有效节点均匀采样检查，包含终止帧。每条按首次 OFF_ROUTE 统计，另列终止节点与末窗。原版任务成败仅用于事后分组。保留每轮服务和评审记录，退出时释放服务。

仓库根目录执行
```bash
source ../../../envs/activate-streamvln.sh
python -Bu experiments/deviation_progress/opennav100/run_20261213_streamvln_replay_01/run.py
```

## 完成

08:36:44–08:50 UTC，GPU 5、7、3，100/100 任务 8390 帧。原版 SR 49/100（49%），平均 SPL 0.4385。44 例报警，失败 32/51，成功 12/49。终止节点才报警分别 12、4 例，另有 1 条失败例首次偏航节点早于终止帧但来自最后一个窗口。与之前在线监督相比，新增 312、550、1077，减少 469、755、810。成功与失败均非逐段偏航真值。执行 report.py 得到[逐例表](OpenNav100_StreamVLN_alarms.csv)，输出源快照 source_2_3qmxsc。三路服务已退出。
