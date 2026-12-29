# EvoRecoveryNav 冻结监督器测试

2026-12-16 UTC。Git 85b1f9e 加本轮工作区文件。先按路线元数据冻结测试清单，完成开发筛选后才能用 Qwen3.8-27B-FP8 读取测试轨迹。开发源为[分批回放](../run_20261216_evo_waves_01/README.md)的 150 条 ASENA 与 StreamVLN 轨迹。[选版标准](../run_20261216_evo_waves_01/selection.md)在运行完整候选之前已经写入。

1. OpenNav100 的 25 条指令、50 条轨迹用于两位专家同组复测。v11、v30、v31 已有聚合结果。后续开发未使用逐条反馈。原组不作为从未看过汇总的独立测试。
2. RxR 归档使用[既有 500 条轨迹的元数据](../../../../experiments/reproduction/streamvln_rxr/online500_20261201/README.md)。用固定盐对英文指令 ID 做 SHA256 排序，按场景和原始轨迹 ID 排重，排除与原 OpenNav100 相同的组合，取前 100 条。源任务、地区、长度和语言风格可能变化。只检验本轮未用于开发的 StreamVLN 跨任务表现，无法代表 ASENA 或全新场景。归档更早用过其他监督器。
3. 先在本目录运行 `python3 -B reserve.py` 保存清单。抽样不读成败、位置或模型反馈。所有抽中轨迹都评估，原导航缺少正式成绩时单列，不补抽。原导航 seed 100，监督器 seed 2、温度 0。一次运行同时统计严格、宽松与拟 STOP 前的首报。监督不介入导航，不做 RSI。

## 锁版与复测

v38 通过[预设筛选](../run_20261216_evo_waves_01/v38_selection.json)，逐一去掉某场景时，途中失败覆盖相对 v31 的计数变化仍为正。该检查仅用于选版。使用 `python3 -B lock.py` 固定依赖和清单，`python3 -Bu run_primary.py` 在 GPU 4 和 6 两个模型实例上运行，每卡最多 3 个请求并发。每条均从原始前视图开始，无回答复用，完整轨迹不重跑。主结果按测试轨迹单独计算。

### 运行和计分

2026-12-16 12:26:23 UTC 将监督器和评估协议写入[锁版记录](locked.json)，12:26:33 UTC 开始 OpenNav100 测试。[抽样清单](reserved.json)已提前固定于 12:21 UTC，包含 C 组 ID 和 RxR 的额外指令 ID。调用 4、6 号卡，每台服务最多并发 3 条轨迹。

- 复测使用 [run_primary.py](run_primary.py)。进入 [results.py](results.py) 后，必须全组完整才读取原版成败。核对实际窗口、所有请求的帧号和动作边界、版本哈希以及缓存数量。以 `python3 -B results.py C` 计分。监督端用图像和命令推断，离线成败和几何距离不进入提示。
- 跨任务检查使用 `python3 -Bu run_rxr.py`，仅通过 [run_rxr.py](run_rxr.py) 从本地归档读取前视图，原有 MOON、MIA 与 Qwen 判断一律不读。复用的是 12 月 15 日已校验的 PNG 偏移索引。采用相同的 v38 与拟 STOP 语义，无原生 STOP 时按自然窗口收尾。完成后使用 `python3 -B results.py RxR`。本入口的哈希为 `b29b64bfc5c0d5a589698ed3b211ab15f69d5851092946313499b5e03876d6e1`。
- [比例波动](intervals.py) 运行 `python3 -B intervals.py C` 或 `python3 -B intervals.py RxR`。按有原始评分的指令 ID 有放回抽取 1 万次，种子 20261216，OpenNav100 的两位专家始终一起抽。取报警比例的 2.5% 和 97.5% 分位数。这个范围描述本次指令抽样的波动，无法校正同场景相关性、历史使用以及标注偏差。
- 测试日志与原始 JSONL 分组保存在[输出目录](../../../../outputs/deviation_progress/opennav100/run_20261216_evo_locked_01/)。各分组独立，不能把两项测试的结果相加。
