# EvoRecoveryNav v001 · OpenNav100 仅监督离线回放

2026-12-16 UTC，准备与启动。Git 85b1f9e 加工作区 v001。复用 12 月 15 日已对齐的 ASENA 和 StreamVLN 各 100 条原版轨迹。原始 seed 100，Qwen3.8-27B-FP8 seed 2。每例独立维护记忆，回放至末尾。严格首报取 conflict，宽松取 uncertain 或 conflict，两者共用同一次推理。只读历史 RGB、原始指令、已执行动作和当时已有的原生提案。没有试读、接管、复盘、在线导航或新评分。

在主仓库根目录激活 envs/activate-asenavln.sh，执行 `python -Bu experiments/deviation_progress/opennav100/run_20261216_evo_v001_01/launch.py`。仅调度 GPU 0、4、5、6，满足可用条件后每卡启动一份本地服务。记录保留在同名 outputs 目录。

## 输入与协议

[清单摘要](inputs.json)记录两份输入的 SHA256。执行 `python -B experiments/deviation_progress/opennav100/run_20261216_evo_v001_01/prepare.py` 从[已有 200 条对齐结果](../run_20261215_moon_mia_01/README.md)导出仅推理使用的清单。原始 14,238 帧，3,596 段提案。队列按两位专家使用同一指令配对，先选两条总长最短的 377 号作联调，保留正式判断。随后两组交错共用队列。进程按任务加锁，重试保留失败目录。

[回放入口](replay.py)沿用 core/evo_recovery 中的指令分段、监督、去重、证据取帧和进度状态机。为消除磁盘速度对可见历史的影响，离线版等当前窗口评审完成再读下一帧，每条最多六帧一窗，转向结束、疑似停滞和拟 STOP 可提前提交。单次图像上限为 8 帧。按原始动作块还原剩余队列，ASENA 补回原始 waypoint、选帧和 stop 提案。无外部模型复核。第一处报警后继续维护同一条任务的记忆。未通过进度约束的子任务变更单独记录并忽略，保留原始回答及报警判断。无法解析的判断重试，最终技术错误不计入未报警。

首报帧为窗口末帧。197 条轨迹在真实拟 STOP 边界审核，不重复使用已执行 STOP 后的相同画面。StreamVLN 中 150、609、781 用完 500 步，保留预算终止观测并单列，无虚构的 STOP。报警以 verdict 为准，goal 独立记录。仅统计阶段可读几何距离和成功标签。距离超过 2 米作为辅助参照，成功组报警不能直接当作误报。

## 运行与输出

06:39 UTC，独立 tmux 服务 evo16、会话 supervise。调度器进程 2838374，GPU 5 先开始加载。每个通过准入的 GPU 启动一个本地 vLLM 实例，完整权重常驻，KV 缓存 3 GiB，最多同时处理三个互不共享记忆的样本。0、4、6 启动时显存不足，队列运行中持续检查。代码快照和轨迹结果在[运行目录](../../../../outputs/deviation_progress/opennav100/run_20261216_evo_v001_01/)。启动器等到输入与源码快照就绪标志 go 后发出推理请求。

[调度状态](../../../../outputs/deviation_progress/opennav100/run_20261216_evo_v001_01/controller.json) · [逐例进度](../../../../outputs/deviation_progress/opennav100/run_20261216_evo_v001_01/progress.json) · [统计代码](report.py)。结束自动生成 summary.csv、paired.csv、strict.csv、broad.csv、stop_analysis.csv、memory_analysis.csv、timing.csv。按任务及原始种子配对。timing.csv 包含共享服务排队耗时。原版、MOON、MIA 和本实验的判断触发点不同，不能用整组差值单独归因记忆模块。

首轮在读取共享盘权重时达到 1,200 秒启动上限，07:00 UTC 进程退出，未发出模型请求。保留 workers/20261216T063939Z-gpu5 的完整日志。后续允许 5,400 秒加载，使用 vLLM 的 eager 模式顺序读取权重分片，减少共享盘重复预读。启动参数快照见 source/launch-eager.py 和 source/service-eager.py。未改推理参数、样本顺序或统计口径。

07:05:44 UTC 在 GPU 5 重试，07:09:23 UTC GPU 0、4、6 满足条件后同时启动加载。07:09:41 UTC GPU 5 领取 ASENA 和 StreamVLN 的 377 号轨迹，开始调用 Qwen。每条有效结果保留完整窗口记录，输入摘要与 inputs.json 一致。

07:16:34 UTC 两条联调均通过，已计入 200 条。共享队列转入全量回放。联调阶段的统计输出保留在 pilot-report.json，运行结束重算全部 CSV。运行途中以 progress.json 为准。

| 377 号轨迹 | 窗口数 | 首次明确矛盾帧 | 首次存疑或明确矛盾帧 | 拟 STOP 时的判断 |
|---|---:|---:|---:|---|
| StreamVLN | 8 | 8 | 2 | 一致，终点有支持 |
| ASENA | 7 | 20 | 4 | 矛盾，终点有反证 |

两条轨迹的历史几何距离均未超过 2 米。StreamVLN 原版成功，ASENA 原版失败。报警只表示监督器给出的判断。仅凭联调结果无法估计偏航率或准确率。

## 运行结束与交接

2026-12-16 08:18:45 UTC 新版完成后按用户要求写入 halt，08:19:08 旧调度器和本次服务退出，已核验四卡解除占用，见 release_check.csv。切换时有两条在退出前完成写盘，最终 49/200 条有效，11 条中断（progress.json 的 active 与 paired.csv 的 active 是退出前记录），1 条技术失败（StreamVLN 150 两次回答截断），139 条未运行。ASENA 739 重试已成功。所有原日志和中断尝试保留。不要续跑旧任务。

| 专家 | 原版 SR | 原版平均 SPL | 严格报警（失败组 / 成功组） | 宽松报警（失败组 / 成功组） |
|---|---:|---:|---:|---:|
| ASENA | 16/26，61.54% | 0.5269 | 10/10，13/16 | 10/10，15/16 |
| StreamVLN | 7/23，30.43% | 0.2587 | 15/16，6/7 | 16/16，7/7 |

[汇总](../../../../outputs/deviation_progress/opennav100/run_20261216_evo_v001_01/summary.csv)含拟 STOP 与排除仅拟 STOP 两种统计。表中包含拟 STOP。纯监督没有新导航成绩。下一版和固定的首批 37 条诊断见 [v002](../run_20261216_evo_v002_01/README.md)。
