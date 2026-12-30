# ASENA 和 StreamVLN 同时运行

2026-12-30 17:47 UTC 按用户新要求从串行改为并行，原版基线、策略、任务列表和评分口径不变。17:47:23 UTC 追加调度 PID 1620498 接入已有 ASENA 服务，17:47:48 UTC 任务 11 与 70 已开始导航，17:48:01 UTC 首条完成。四对导航与监督服务的八个 GPU 计算进程均保留。

| 专家 | 导航 GPU / Qwen4 GPU | 仿真进程上限 |
|---|---|---:|
| StreamVLN | 4 / 7、6 / 1 | 8 |
| ASENA | 0 / 2、5 / 3 | 7 |

仿真进程保存任务现场，复用同组两套专家与监督模型。两组各自调度，最多同时 8 和 7 个恢复会话，合计不超过 15。借用原 RxR 暂停中的两项 ASENA 服务租约，记录为 open200-asena-handoff，不计入 RxR 样本。ASENA 驱动退出才交还租约，原调度器按正式评分和任务锁去重，总计完成 200 条后交回 RxR。

本批主 status.json 的等待阶段名称来自最初的串行入口。当前 ASENA 进程和实际阶段以 outputs 同名运行目录的 parallel/status.json 为准。两组评分读取各自 summary.json、paired.csv。主目录的 concurrency.json 和 scheduling.jsonl 记录 StreamVLN，parallel 目录下对应文件记录 ASENA。效率汇总读取两组实际调用日志，ASENA 的调度耗时和并发另查 parallel 下的日志。原启动清单与本次变更清单 parallel/allocation.json 同时保留。

本轮启动命令只适用于正在运行的这一组常驻进程。

~~~bash
A=experiments/agent_recovery/api_branch_v002/run_20261230_repeat_open200_01
B=outputs/agent_recovery/api_branch_v002/run_20261230_repeat_open200_01
tmux -L ptx-v3b-repeat-1230 new-session -d -s asena -c "$PWD" "umask 077; exec bash '$A/parallel/start.sh' >>'$B/parallel/dispatcher.log' 2>&1"
~~~
