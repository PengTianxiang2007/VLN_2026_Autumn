# V3-B RxR D、E 共享专家评测

2026-12-30 07:45 UTC · 用户取消后续 RxR D、E 600 条（StreamVLN 和 ASENA 各 300 条）。排队进程已按 halt.json 退出，未启动任何样本。当前 300 条消融继续，完成后不再启动本批。

2026-12-30 UTC 登记。替代[尚未启动的旧队列](../run_20261230_v3b_rxr_de_01/README.md)。首批 400 条完成后优先进行 [StreamVLN 记忆消融](../run_20261230_v3b_opennav_memory_01/README.md)。等三组消融各 100 条全部正式评分且 ID、seed 一一匹配后，才会调度新的 600 条。沿用[原始 D、E 任务清单](cohort.csv)，每位专家各 300 条，D、E 各 150 条，导航 seed 100、监督 seed 2。无与 RxR F 重复的 ID 和指令。原版 ASENA 成功 198/300、平均 SPL 0.573650，StreamVLN 成功 168/300、平均 SPL 0.466074。

[ASENA](asena_rxr300/README.md)和[StreamVLN](stream_rxr300/README.md)按[共享专家协议](../run_20261230_v3b_transfer_02/README.md)分别调度。基于 97912868e306dab573976c3e703f0e7d714f5d62 及登记时的工作区。原模型、[提示](b.md)、[复核与恢复参数](source_b.json)、500 步共享预算、最多三次接管和评分口径均延续。Codex 使用普通速度，全局最多 10 路。新旧样本配置逐文件一致。使用原始专家的同任务同 seed 匹配，失败计入平均 SPL。在途、技术中断、无对照的 Sol 完全接管分别单列。

~~~bash
P=experiments/agent_recovery/codex_branch_v002/run_20261230_v3b_rxr_de_02
V=outputs/agent_recovery/codex_branch_v002/run_20261230_v3b_rxr_de_02
bash "$P/start.sh" --prepare-only
tmux -L ptx-v3b-pool-de-1230 new-session -d -s queue -c "$PWD" "umask 077 && exec python3 -Bu '$P/after.py' >>'$V/queue.log' 2>&1"
~~~

同名 outputs 路径保存 dependency.json、status.json、concurrency.json、scheduling.jsonl、启动快照和轨迹。report.py 支持导出已评分及在途 CSV，finish.py 收尾汇总。

2026-12-30 06:24:19 UTC 等待进程启动。原预约已于 06:24:32 UTC 按替代标记退出，未启动旧版的导航进程。两批任务共享 400 条全部正式评分的前置条件，持续等待不占 GPU。

2026-12-30 07:35 UTC · 按用户要求调整队列。完成首批 400 条后，先跑 StreamVLN OpenNav-100 三组记忆消融，再跑 RxR D、E 各专家 300 条。两批调整前均无导航任务启动，原登记和等待记录保存在同名 outputs 加后缀 `_queued_0734utc` 的目录。五组任务、模型、提示和评测协议逐项核对一致。 RxR 等待进程 1194533。
