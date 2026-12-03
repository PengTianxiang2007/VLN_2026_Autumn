# RxR 在线报警恢复剩余 64 条，30 路并行

2026-12-02 按用户要求接续。126 条有原版正式评分的报警任务中，前两轮已有 62 个唯一 episode 取得恢复评分。接续其余 64 条，含上次技术跳过的 6 条。启动前 62 条的 Codex SR 为 52/62（83.87%），平均 SPL 0.541946，同 ID、同 seed 原版 SR 为 27/62（43.55%），平均 SPL 0.316695。

使用 GPU 1，上限 30 路，空位按清单补入。直接复用[上一轮](../run_20261202_astra_medium_remaining76_01/README.md)冻结的仿真、Codex worker、逐例计划、有效节点与提示词。gpt-6.2-astra medium，Habitat seed 100，每例在首次报警返回帧接管，最多 300 个移动动作；本轮技术中断按原协议单独重试一次。结果写入独立输出目录。

从本工作树根目录启动 `python3 -Bu -m experiments.recovery_ablation.rxr_online500.run_20261202_astra_medium_remaining64_30_01.run`。[本轮任务清单](selection.json) · [调度及本轮配对评分](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining64_30_01/status.json) · [参数与源码指纹](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium_remaining64_30_01/manifest.json)。

北京时间 16:24 已启动，调度 PID 1178218，首次派发 30 条、待跑 34 条。本轮当时两组均暂无，已评分 0 条。

2026-12-02 按用户要求降为 5 路。以 5 分钟无工具调用为切换时阈值，优先保留最近有进展的任务，超出并发上限及未评分的任务重新排队。运行入口为同目录的 continue05.py，切换记录见输出目录的 concurrency_05.json。

2026-12-02 18:00（北京时间）按用户要求派发全部剩余任务，并发上限 28，保留仍在执行的 Habitat worker。复用本轮冻结的样本、计划、模型和种子，逐条跳过已有正式评分的 episode。入口为同目录的 `continue_all.py`，切换记录见输出的 `concurrency_all.json`。

2026-12-02 18:01（北京时间），本轮恢复已派发全部未评分任务。GPU 1 并发上限 28，原位接续 5 条并新派发 22 条，排队 0 条，主进程 PID 1437391。累计同 episode、seed 100 配对 99 条，恢复版 SR 80/99（80.81%）、平均 SPL 0.518648，原版 SR 38/99（38.38%）、平均 SPL 0.282706。

## 后台队列最终结果

- full：SR 44/55（80.00%），平均 SPL 0.512782。同 ID 和 seed 的原版：SR 17/55（30.91%），平均 SPL 0.249295。技术跳过 9 条。
