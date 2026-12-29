# OpenNav-100 · ASENA-VLN-4B + M192 + Codex V2

**已完成。原版 76/100（76%，SPL 0.7063），V2 82/100（82%，SPL 0.7207）。救回 8 条，误伤 2 条。原留出 50 条从 37/50（74%，0.6716）升至 40/50（80%，0.6989）。**

[配对结果与监督时序](http://134.175.18.101/vln/evorecoverynav_asena_opennav100_v2_20261219_01/index.html) · [完整统计](http://134.175.18.101/vln/evorecoverynav_asena_opennav100_v2_20261219_01/EvoRecoveryNav_ASENA_V2_OpenNav100.md) · [双专家逐条 CSV](http://134.175.18.101/vln/evorecoverynav_asena_opennav100_v2_20261219_01/OpenNav100.csv) · [资料包](http://134.175.18.101/vln/evorecoverynav_asena_opennav100_v2_20261219_01/Results.zip)

2026-12-19 UTC。用户要求在 ASENA 上再跑一轮。沿用上一轮 StreamVLN 确定的 V2（gpt-6.2-sol high），只替换专家名称和输入适配，固定监督、单路线记忆和接管上限，不做 RSI 或重新选版。100 条从起点独立执行，seed 100，预算 500 步，每次最多 24 个外部动作，每条最多 3 次接管。交还后继续监督。每条原版与增强版从各自独立重置的仿真和专家状态出发，按 ID 和 seed 配对，统计含失败的平均 SPL。

GPU 1 启动 Qwen3.8-27B-FP8，GPU 0、5、7 各常驻一份 ASENA，共享队列。所有卡在完成后释放。源码基于 85b1f9e 加当前未提交的代码，输出在同名 outputs 目录。仓库根目录下设置 A 为本实验目录，R 为将路径开头 experiments 换为 outputs 得到的目录。启动服务用 source ../../../envs/activate-asenavln.sh 后运行 python -Bu "$A/serve.py" 1 "$R/service"。锁定、启动方法和实际结果见下文。

## 执行记录

- 02:16:42 UTC 在 GPU 1 上启动独立 Qwen 监督服务。02:17:37 UTC 固定清单和源码，启动 GPU 0、5、7 三个常驻导航进程。每张卡持有完整 ASENA，跨任务复用权重。使用本机共享队列的原子目录锁，各自顺序执行独立的原版与 V2。两次从初始姿态重置，不传递原版输入轨迹或评分。控制器只看到 V2 在该条任务上的真实经历。原版无监督与外部干预。
- 具体设置见同名输出目录的 launch.json、policy.json 和 source/。锁定的 V2 控制器文件 SHA-256 为 42a852e579808d67f4a2c32cd152f1d8cd5a9fe144357b413c4b2211867ee878。只在提示和试读工具说明中替换专家名称。动作尺度为前进 0.25 米、转向 15 度。与 StreamVLN 版相同，仅允许放行、同指令或改写指令的当前帧重启、实际移动后再试读交还。没有增加 ASENA 专用的历史帧注入。使用同一 gpt-6.2-sol high。额度从已用 73% 开始，读数达到 79% 时暂停新调用，以留出至少 20%。
- 在尚未使用的实验目录下，设置 A 和 R 后，分别启动服务与导航进程。每次重跑必须使用新编号，已有轨迹不能覆写。服务在最后一份评分写入后按回车退出。在线轨迹不读取分组和结果，离线评分才将同 ID、seed、场景、指令、预算的两版结果配对，对首次接管前的原生提案、RGB、已执行动作和剩余预算做比较。

```bash
source ../../../envs/activate-asenavln.sh
python -Bu "$A/full.py" --freeze
for gpu in 0 5 7; do
  tmux -L peng-vln new-session -d -s "a19nav$gpu" -c "$PWD" "exec bash '$A/nav.sh' $gpu"
done
python3 -B "$A/score.py"
```

02:30:51 UTC 用户取消 20% 额度保留要求。此时已加载的 ASENA 评测脚本包含启动时的保护检查，评测期间保留原始快照。后续 StreamVLN 直接接管版取消此条件。Qwen 服务在两版之间继续使用，导航卡按任务释放并重载下一位专家。

## 结果与核对

02:18:47 至 03:43:24 UTC，配对共耗时 1 小时 24 分 37 秒。GPU 0、5、7 分别完成 29、30、41 对。原版和 V2 各 100 条真实轨迹，初始状态到首次接管前或未接管全程的动作、提案、预算和 RGB 逐一符合。544 次监督判断都与事件当时的观测帧及最终记忆一致。29 条报警，19 条实际接管，13 条有外部移动，19 条均在交还后产生新的监督判断。75 次 Codex 复核，36 次接管，17 次零步，313 步外部动作。无技术跳过、无重用、无 RPC 报错。

原版失败的 24 条中，14 条报警、10 条无报警。报警失败任务救回 8/14（57.1%）。误伤为 705 和 715。两组的成功率变化按配对结果统计，未独立标注偏航真值。对两位专家的逐条统计可查看同目录报告。本次 ASENA 原版 56 次、V2 53 次在控制器解码为空后按原生规则给出 STOP，分别另有 3、0 次停滞 STOP。保留原始协议，未把外部动作记为专家动作。

03:43:27 UTC 最后一份 ASENA 模型退出。03:37:34 UTC 已空的 0、5 先启动 [StreamVLN 直接接管](../run_20261219_stream_direct_opennav100_01/README.md)，7 在 03:43:33 加入。两批重叠的只有 ASENA 最后一条和 StreamVLN 的最初几条，仅共用 Qwen 服务。每条结果及耗时均按自身日志统计。

运行 score.py 后依次运行 timeline.py 和 breakdown.py 可复算。关键结果为本目录的 summary.json、paired.csv、alarm_summary.csv。逐帧事件和原始证据只在同名输出目录。发布记录在 outputs/visualization_publishing/evorecoverynav_asena_opennav100_v2_20261219_01/publication.json。中英文、筛选、时序和下载已核对。以下四项均经远端与 HTTP 200 文件校验。

- index.html · 573903ca57336d2ebc39fd771dfeb63e8d16e61977d014b23ed6663105bd9601
- EvoRecoveryNav_ASENA_V2_OpenNav100.md · 4e0f3bbf2747c89bada53f64a57269b620d4ff52e49044176dcc3603917cf3fb
- OpenNav100.csv · 810792ec3da92136ebaa8b37165b5f910d6d99cf819aed452ddd4bb261fdb159
- Results.zip · 03680e91ef1b8a8fbd8f4adff1593d046b6c964732f1db04e4aa84046fa783f0

## 记忆使用情况

用户询问三类记忆对恢复是否有独立作用。现有 V2、去移动的 V3、去提前试读的 V4 和直接接管版均未拆开时间、空间、进度三类记忆。已有 [M192 回读消融](../../../deviation_progress/rxr500/run_20261217_memory_04/M192_memory_effects.csv) 在两位专家合计 200 条录制轨迹上测偏航检测，整轨报警的失败任务数依次为完整 55/75、去上段事实 50/75、去最近分岔 54/75、去进度凭据 55/75、去三项 51/75。途中对应为 36、26、34、37、27 条。对同一原轨迹的判断变化不能换算成 Recovery 救回数。

[调用统计](memory_access.csv) 由 memory_access.py 从已完成的两轮 V2 工具调用日志汇总。StreamVLN 的 120 次复核中有 96 次读取完整记忆，涉及 42 个任务。ASENA 的 75 次中有 51 次，涉及 21 个任务。两位专家全部复核都执行了默认 observe，自动根据分岔、进度凭据、近期事实与时序位置选图，且状态摘要直接提供目标和最近检查。完整记忆工具被调用与否无法作为对照分组。

如要验证恢复端的贡献，可冻结报警和写入，只对 Codex 的输入逐项删去对应读出，覆盖状态摘要、按需完整记忆和默认取图三处。保留可比的帧数、动作与模型预算，明确能否主动检索未筛选的历史。先检查首次报警帧与此前轨迹，再按相同任务计救回、误伤及成本。此次未另跑消融。

## 完成与交付

供后续 StreamVLN 评测复用的共享 Qwen 已于 2026-12-19 09:33:21 UTC 正常退出。[最终释放记录](../run_20261219_stream_three_full_01/release.json)
