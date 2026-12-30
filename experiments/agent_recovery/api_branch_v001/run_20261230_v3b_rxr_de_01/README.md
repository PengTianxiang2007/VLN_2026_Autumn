# 自建 Harness V3-B · RxR D、E 追加 600 条

2026-12-30 16:33 UTC · [自建 Harness 600 条常驻交接](handover/README.md)。前批 500/500 已全部评分。GPU 2、3 及 0、5 随早结束的进程退出，剩余 GPU 6、1 和 4、7 的导航与监督模型均直接接续。已取得新批首条评分。StreamVLN 先跑，ASENA 等待可用卡对。

2026-12-30 UTC。用户重新指定在[当前 500 条](../run_20261230_v3b_500_01/README.md)全部完成后追加两组各 300 条。采用[已冻结的 D、E 名单](../../codex_branch_v002/run_20261230_v3b_rxr_de_02/cohort.csv)，旧 Codex 队列保持停止。本轮在独立目录运行当前自建 Responses Harness。两位专家的[任务顺序](cohort.csv)完全一致，D 和 E 各 150 条。准备程序已核对任务 ID、场景、指令哈希和原版成绩来源，和 F 组没有重叠的任务 ID 或指令。

| 专家 | 新评估任务 | 同任务原版 SR | 原版 SPL |
|---|---:|---:|---:|
| [StreamVLN](stream_rxr300/README.md) | 300 | 168/300（56.0%） | 0.466074 |
| [ASENA](asena_rxr300/README.md) | 300 | 198/300（66.0%） | 0.573650 |

## 实验设置

基于 Git 95af2d640ed6d269068e0be307807153799e0e65 和登记时的工作区。两个子组各自继承上一批同专家 RxR F 的启动协议，校验公共代码及[提示](b.md)哈希。实际运行版本以各组输出的 launch.json、source/ 和本轮脚本快照为准。保留导航 seed 100、监督 seed 2、每条共享 500 步、最多三次恢复，单次接管不限额外动作数。导航与 Qwen4 完整 MDW 并行，每 10 步异步监督、STOP 同步。使用完整时空记忆与进度记忆。每次报警一个三阶段会话，模型自主选图。复核误报时保留专家，进入恢复后将空出的专家派给其他任务，交还时同组优先。

直连 gpt-6.2-sol high，普通速度。最多四对 GPU 和 15 个并发恢复会话。只在前批完成后使用本地私有配置，按福利分组、普通分组、备用站点排序。保留 HTTP 请求超时与重试配置。认证或额度错误可换路，连续传输失败或服务故障在原请求重试时换路。429 仍按共享调度器退避。每次切换只重试未完成的 HTTP 请求，保留同一对话的工具结果。凭据不写入日志和快照。

## 调度和交接

[接续入口](runner.py)在独立 tmux 服务中等待。前批必须四组全部完成，500 份正式评分齐全，逐条匹配任务 ID 和 seed，且无在途、耗尽的重试或未退出的常驻服务。前批中断时继续等待。等待期间不派发仿真、不调用 API。最后一份评分写入后，[交接程序](handoff.py)尝试在原进程退出时接收同项目的 GPU 文件锁，并将已持有的锁直接传给下一批常驻进程。旧调度器退出时会卸载模型，新进程在原卡重新加载。项目锁无法阻止其他租户占用 GPU。复查显存和可见进程，不满足条件时继续自动寻找可用卡对。每组优先分配一对，再按剩余任务分配额外卡对。按任务锁续跑，只领取未正式评分的任务。

从仓库根目录执行。准备阶段仅核对配置和生成快照，首批 500 条完成前不运行新增样本。已启动的调度器有排他锁。若需要取消本批，可在本轮输出目录写入 halt.json。

~~~bash
N=experiments/agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01
O=outputs/agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01
../../../envs/streamvln/bin/python -B "$N/prepare.py"
bash "$N/start.sh" --prepare-only
tmux -L ptx-v3b-api-de-1230 -f /dev/null new-session -d -s queue -c "$PWD" "umask 077 && exec bash '$N/start.sh' >>'$O/dispatcher.log' 2>&1"
~~~

## 输出与验收

同名 outputs 目录的 dependency.json 记录当前依赖状态，prerequisite.json 保存前批四张配对表的哈希。启动后查看 status.json、concurrency.json 和 scheduling.jsonl。按专家、任务 ID 和 seed 与原版配对，SR 只计正式评分，平均 SPL 含失败。技术中断与未完成任务单列。每组生成 paired.csv 和 summary.json，结束后输出合并表 paired_all.csv。[效率明细](efficiency/README.md)包含工具次数、各阶段耗时、token、缓存命中、图片、监督、HTTP 尝试、路由和限流记录。此前同清单的 Codex 计划未执行，不能提供其对照成绩。

2026-12-30 15:11:58 UTC 已启动接续进程 1601299，tmux 服务 `ptx-v3b-api-de-1230`，会话 `queue`。首次检查时前批已正式评分 324/500。新批任务为 0/600，尚未占卡或请求 API。已通过清单一致性、前置条件与模拟换路检查。
