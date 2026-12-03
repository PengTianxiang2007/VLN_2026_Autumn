# 自建 recovery harness · DeepSeek Flash max · 20 例

在上一轮三版共用的 30 例回放清单中按 case ID 排序，用 Python `random.Random(20261203).sample(pool, 20)` 无放回抽样。选择不使用任何版本的成绩。每条使用冻结的首次 Qwen 报警返回帧、有效节点、历史 RGB、原导航指令和同 seed 原版成绩。[冻结清单和运行代码哈希](selection.json)。

自建 harness 直接调用 DeepSeek Chat Completions，模型 `deepseek-flash`，显式启用思考并设置 `reasoning_effort=max`。同一 case 单独维护上下文，按 Tool v2 的 `count`、`show` 选择返回观测。Habitat seed 100，300 个移动或转向动作预算，使用原生 STOP 和 SPL。GPU 1 同时最多十个 Habitat 进程，十个工作槽轮流取队列中的任务，五个密钥各固定对应两个工作槽。技术异常另存尝试并重试一次，每个 episode 只计一次正式评分。

启动命令为 `python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_direct_deepseek_max20_01/run.py submit`。仓库工作目录私有配置文件为 `.env.deepseek-recovery`，模式 0600；状态文件只记录槽号。每例保存上下文工具记录、已执行动作及原始观测，记录与大文件存放在同名输出目录。[实时进度及配对结果](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_direct_deepseek_max20_01/status.json)。

最终正式评分 17/20，技术跳过 3 例。 自建 harness SR 7/17（41.18%），平均 SPL 0.2877。 原版 SR 6/17（35.29%），平均 SPL 0.3153。

R500、R498、R252 的最后一次尝试都耗尽动作预算，末轮没有工具调用，旧版在评分前退出。[终止原因和已停止的本地回放记录](../run_20261203_direct_deepseek_budget_debug3_01/README.md)。
