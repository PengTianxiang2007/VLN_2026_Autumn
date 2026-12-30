# V3-B RxR D、E 追加评测

2026-12-30 UTC 登记。在[前一批 400 条](../run_20261230_v3b_transfer_01/README.md)全部正式评分后，两种专家各追加 300 条。使用[历史 D、E 清单](../../../deviation_progress/rxr500/run_20261218_m192_de_01/M192_DE_cases.csv)中的英语 Guide 任务，各 150 条。两种专家的 [300 个 ID](cohort.csv) 与顺序一致，和当前 F 组的任务 ID、指令文本均无交集。历史原版只供离线配对评分。

| 组别 | 任务数 | 原版成功数与 SR | 平均 SPL |
|---|---|---|---|
| [ASENA](asena_rxr300/README.md) | 300 | 198/300（66.0%） | 0.573650 |
| [StreamVLN](stream_rxr300/README.md) | 300 | 168/300（56.0%） | 0.466074 |

## 设置与启动顺序

基于 97912868e306dab573976c3e703f0e7d714f5d62 及登记时的工作区，沿用前批[启动参数](source_b.json)、[V3-B 提示](b.md)、模型和三阶段恢复流程。导航 seed 100，监督 seed 2，共享 500 步预算，每任务最多三次恢复，单次接管无额外动作上限。模型整模常驻，Qwen4 完整版 MDW 每 10 步异步监督，STOP 同步。Codex-peng 经用户指定代理运行 gpt-6.2-sol high 普通速度。在线构建记忆，模型自主选图。同一会话内先复核，再选择恢复方式并执行。

after.py 每 30 秒检查上一批调度状态。三组都已完成、无在途和重试耗尽的任务，且正式评分表与 100、150、150 的清单逐个 ID 和 seed 匹配后，才会启动本轮调度。若前批中断，保留等待。等待期间不占卡。两组共同使用最多四对空闲 GPU，沿用原调度器的资源检查、任务锁及重试机制。原调度进程与文件保持不变。

## 复现

从仓库根目录执行。任务清单及启动快照已提前生成。独立 tmux 服务 ptx-v3b-rxr-de-1230 的 queue 会话负责等待、启动与汇总。

~~~bash
J=experiments/agent_recovery/codex_branch_v002/run_20261230_v3b_rxr_de_01
K=outputs/agent_recovery/codex_branch_v002/run_20261230_v3b_rxr_de_01
(source ../../../envs/activate-streamvln.sh && python -B "$J/prepare.py")
bash "$J/start.sh" --prepare-only
tmux -L ptx-v3b-rxr-de-1230 new-session -d -s queue -c "$PWD" "umask 077 && exec python3 -Bu '$J/after.py' >>'$K/queue.log' 2>&1"
~~~

同名 outputs 目录下的 dependency.json 记录等待与启动状态，status.json 记录正式评测。每组保存 launch.json、source、episodes、日志和逐条评分。每组的 paired.csv 与 summary.json 按已正式评分的唯一 ID、seed 计算原版及 V3-B 的 SR 和含失败的平均 SPL。在途、技术中断及其分段时长分列。无同条件的 Sol 完全接管数据时标为 NA。report.py 可导出含子集标签的即时 CSV。调度结束后 finish.py 自动写入 paired_all.csv 及汇总记录。

2026-12-30T04:07:47Z · 已启动独立等待进程（PID 1138857）。已验证前批不满 400 条、中断、缺行或 seed 不匹配时继续等待，完整匹配后才放行。

2026-12-30 06:24 UTC · 此队列在首条任务开始前由[新调度](../run_20261230_v3b_rxr_de_02/README.md)替代，保留已冻结的原始清单和启动快照。
