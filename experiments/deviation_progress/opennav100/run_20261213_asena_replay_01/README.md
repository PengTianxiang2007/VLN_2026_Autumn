# ASENA 原版 OpenNav100 离线偏航评审

2026-12-13 UTC。对 run_20261212_01 中原版 ASENA 的 100 条完整轨迹按成功与失败分组统计首次偏航。Git 85b1f9e 加工作区增量，以输出中的源码快照为准。原导航 seed 100，监督 seed 2，Qwen3.8-27B-FP8。使用 Sol 第六轮同版 QwenSupervision 和提示，六帧窗口、最多超前两窗、去重后相邻有效节点含终止帧判定。只读原始 RGB 与指令，不接管。终止节点才报警计入总数并单列。离线处理速度与实时导航不同，判定区间取 A、B，不用处理到的帧表示报警位置。成败标签仅在统计时使用。

在仓库根目录执行
```bash
source ../../../envs/activate-streamvln.sh
python -Bu experiments/deviation_progress/opennav100/run_20261213_asena_replay_01/run.py
```

首次于 08:18 UTC 加载时 vLLM 拒绝以 UUID 指定 GPU，未进入评审。08:19 UTC 改用与原版服务一致的 PCI_BUS_ID 排序与数字卡号 5、3、1，各卡一个 vLLM 实例，固定显存缓存 1.5 GiB。未启动导航模型。输出在同名 outputs/deviation_progress/opennav100 目录，run02.log 为本次日志。原始图像以软链接引用，不修改原始采集文件。

## 完成

08:36:43 UTC 完成 100/100，5848 帧，三个服务退出。26 例报警。原版失败 24 例中 11 例报警，其中 3 例仅在终止节点报警。原版成功 76 例中 15 例报警，其中 3 例仅在终止节点报警。其余 20 例首次报警均来自更早的窗口。原版 SR 76/100（76%），平均 SPL 0.7063。成功与否并非偏航标注。此前 Sol R6 发生过接管的 1406 本次未报警，两次 Qwen 在第 12 帧的进度估计已经不同。其余 99 条的报警与否一致。运行 report.py 生成 [逐例表](OpenNav100_ASENA_alarms.csv)。源码快照在输出的 source_9jmopkw4。
