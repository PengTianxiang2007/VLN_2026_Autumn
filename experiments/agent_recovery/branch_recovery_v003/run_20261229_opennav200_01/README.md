# Recovery v003 · OpenNav-100 双专家 200 条

2026-12-29 18:14:56 UTC，按用户要求调整超时及重试。此段停止领取新任务，在途任务正常收尾，已评分结果与中断记录由[第二段](../run_20261229_opennav200_02/README.md)接续。以下参数记录第一段的原始配置。

2026-12-29 UTC，按用户要求启动全新评测。基于 97912868e306dab573976c3e703f0e7d714f5d62 与 [v003 清单](../manifest.json)。[StreamVLN](streamvln/episodes.txt) 和 [ASENA](asenavln/episodes.txt) 各 100 条，分别从头评测。原版对照为 StreamVLN R2 和 ASENA 12 月 12 日同种子结果。每个专家两组常驻导航与监督进程，导航 seed 100，Qwen4 监督 seed 2。MDW fixed10 异步，STOP 同步。V1 复核，第二步使用 T2 取图和逐步动作反馈，gpt-6.2-sol high 直连。每题 500 步，最多三次实际接管。

[本轮入口](pipeline.py)复用 v003 控制器与配对统计，分别选择空闲 GPU。仅将正式评分计入各自的 summary.json 与 paired.csv，历史中断结果不复用。原始轨迹、技术中断、启动参数和源码快照保留在 outputs 的对应目录。

## 启动

2026-12-29 17:56:19 UTC 两个独立调度器开始分配任务。StreamVLN 首次分配的导航卡与 Qwen 卡分别为 0 / 2、1 / 3，ASENA 为 4 / 5、7 / 6。独立 tmux 服务名为 `ptx-v003-opennav200-1229`，会话分别为 `streamvln` 与 `asenavln`。用户提供的凭据经隐藏输入传给调度器，随后经匿名管道交给导航进程。

两条命令分别在仓库根目录的独立会话中执行。已有队列运行时无需重启。

```bash
source ../../../envs/activate-streamvln.sh
python -Bu experiments/agent_recovery/branch_recovery_v003/run_20261229_opennav200_01/pipeline.py --run experiments/agent_recovery/branch_recovery_v003/run_20261229_opennav200_01/streamvln --pairs 2
```

```bash
source ../../../envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/branch_recovery_v003/run_20261229_opennav200_01/pipeline.py --run experiments/agent_recovery/branch_recovery_v003/run_20261229_opennav200_01/asenavln --pairs 2
```

调度按专家分卡，StreamVLN 使用 0 至 3，ASENA 使用 4 至 7。每个队列按任务 ID 加锁。网络连接或超时异常记录为技术中断，当前 worker 继续下一题，连续三次网络中断时退出交由调度器处理。各题最多尝试两次，已评分的不重复。沿用调度器在三次异常退出后停止补充 worker 的保护。链接分别指向 [StreamVLN 统计](streamvln/summary.json)和 [ASENA 统计](asenavln/summary.json)。
