# 读表说明

先在 `locked.json` 里确认 `method` 为主方法，再按 `expert` 选 `all`、`asena` 或 `streamvln`。OpenNav 用于开发，RxR F 只用于冻结后评价。每条指令有两个专家的录制。比较结果按专家与任务配对，不能把重复推理当成独立样本。

| 文件 | 内容 |
|---|---|
| `selection.md` 和 `locked.json` | 看到本轮 RxR F 评测结果前保存的选版理由、对照、预测源码及清单指纹 |
| `confirm_metrics.csv`、`rxr_metrics.csv` | 开发确认轮和冻结验证的全套指标。看新方法相对基线优先读这两张 |
| `confirm_pairs.csv`、`rxr_pairs.csv` | 每条录制的结果、每个方法是否报警、何时首报、调用量和记忆条目数。无前缀的 `calls` 对应基础版，逐方法开销请看带版本名的列 |
| `confirm_effects.csv`、`rxr_effects.csv` | 与相应对照的配对增减和按物理路径做的自举范围。单位是百分点 |
| `confirm_early_effects.csv`、`rxr_early_effects.csv` | 只统计拟停之前的报警。三种去重方案共用途中判定，主版与 M181 的差别只涉及是否重复发送已完成的指令片段 |
| `*_trace.csv`、`*_reads.csv` | 使用三类记忆的输入核对。前者按真实时序核对，后者只看普通途中联合问答，不含首轮即拟停的特殊情况 |
| `*_branches.csv` | 拟停检查按处理分支的样本数、加问次数和到此处才出现的首报。没有拟停与首轮就拟停分开 |
| `*_rules.csv` | 相同回答下只改变是否发出报警。原规则、一次冲突就报、只计途中、只计拟停、A 一律放行及 A 一律报警。不能把单独统计拟停理解成全程只问一次模型 |
| `*_memory_effects.csv` | OpenNav 对动态读回输入的消融。confirm 前缀是先期 M39，当前方法见带版本号的文件 |
| `open_read_deltas.csv` | 选定版本后补充的开发集描述，完整 M192 减遮蔽读回的版本，按物理路径配对重抽。这里的增减方向与遮蔽表不同，alarm 表示整轨，early 表示拟停前 |
| `stop_comparison.csv` | OpenNav 同一组途中监督、改变拟停问题。hit 和 alert 分别以失败数和成功数为分母 |
| `*_development_metrics.csv`、`*_rerun.csv` | 开发三批合并，以及每条在开发与确认时输出是否改变。变化标志 1 表示不同 |
| `repeat_effects.csv` | 早期对照在两次推理之间的变化 |
| `historical_*.csv` | 历史复杂版 M13-lite 的同任务对照和配对差值，来自历史记录 |
| `*_latency.csv` | 相同十条开发录制的串行实测，每个版本独立运行。单位为秒 |
| `separation.csv`、`frozen_panels.csv` | 录制清单的重复与场景检查、固定顺序三组的冻结验证结果。shared 与 other 按场景是否与开发组重合划分 |

## 常用字段

- `n` 是录制数，`fail` 和 `success` 以原始导航任务终局判定。导航 SR 为 success / n。平均 SPL 包含失败。
- `alarm_fail`、`alarm_success` 是整轨至少报警一次的录制数。`recall`、`success_alert`、`precision` 是百分数。精确率以原版失败为正例。不能据此推断每个具体报警事件都是真偏航。
- `early` 是拟停前曾经报警，`terminal` 是拟停检查本身报警，二者允许重叠。`first` 是第一次报警帧号，空表示未曾报过。
- `calls` 是独立运行这一方法应发出的请求数，`mean_calls` 是完整回放的每条平均。`through` 和 `mean_until_first` 计算到首次报警为止，未报警则算到录制结束。`tokens` 是回答词元数量。单词元问题按一个计算。
- `live` 与 `seconds` 仅记录多方法研究中这一阶段新增的请求和它们的请求耗时合计。存在精确复用与并发，不能把这两个字段解读成独立运行的请求数与串行耗时。技术重试单列于实验日志。
- `forks` 和 `choices` 是任务结束时的岔口数和有选择的岔口数。`proof` 是最后保留的连续目标证明项数，`goals` 是初始任务片段数。均不能代替人工语义审核。
