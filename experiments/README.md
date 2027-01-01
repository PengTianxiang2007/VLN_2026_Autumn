# 实验总目录

[双模型 OpenNav、RxR 补跑](agent_recovery/api_branch_v004/run_20270101_repair_01/README.md) 已登记，v004 无 RSI 800 条、原版 700 条，单独保存。

[ASENA × GPT-6.2-Sol 无 RSI 消融](agent_recovery/api_branch_v004/run_20270101_asena_sol150_01/README.md)已完成。R2R-CE val_unseen 固定 150 条，七组消融共 1,050 条，29 个干预点共 145 条接续。

2026-12-31 07:14 UTC · **[当前暂定版 · 无 RSI 的 V3-B](agent_recovery/api_branch_v004/README.md)** 已登记为 `api_branch_v004`。[版本索引](agent_recovery/current_provisional.json) · [锁定清单](agent_recovery/api_branch_v004/locked.json) · 本地 Git 标签 `recovery-v3b-api-provisional-20261231`。本次固定修复后的代码和评测协议，历史成绩仍归原版本。

2026-12-31 02:19 UTC · [R2R 配对评测](agent_recovery/api_branch_v003/run_20261230_v3b_r2r300_01/README.md)完成 600 对，StreamVLN 176→203，ASENA 200→221，各 300 条。加上 [RxR D、E](agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01/README.md) 共 1,200 对。两条 RxR 中断均补评，R2R 无中断。两批交接时保留全部八张卡，最终队列清空后确认本轮进程已退出。R2R 使用逐任务随机状态修复，RxR 沿用旧快照。

2026-12-30 21:56 UTC · [RxR D、E](agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01/README.md) 完成 600/600。StreamVLN 168→224，ASENA 198→248，各 300 条。两条技术中断已补评。[R2R 配对评测](agent_recovery/api_branch_v003/run_20261230_v3b_r2r300_01/README.md)已接续全部八张卡，使用逐任务随机状态，先测两组原版。

2026-12-30 19:38 UTC · [StreamVLN 与 ASENA 的 R2R-300 配对评测](agent_recovery/api_branch_v003/run_20261230_v3b_r2r300_01/README.md)已在本机排队。RxR D、E 共 600 条全部评分后启动，保持四组 GPU 交接。两个专家使用相同 300 条新轨迹，先测无干预原版，再用 V3-B。StreamVLN 提示词按任务隔离。本机监护每 10 秒检查任务。

2026-12-30 19:18 UTC · [RxR D、E 600 条](agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01/handover/README.md)已接回四组常驻服务。StreamVLN 的提示词随机状态隔离仅用于新运行，历史成绩未改动。

2026-12-30 18:38 UTC · [DualVLN 已接入三种运行模式](../backbone/dualvln/README.md)。完整双系统通过真实 GPU 交还测试，任务 824 的原生和并行监督动作逐步一致。[验证记录](agent_recovery/dualvln_v001/run_20261230_integration_01/README.md)。尚未进行该专家的批量评测。

2026-12-30 18:32 UTC · [新版 RxR-150 分组接续](agent_recovery/api_branch_v002/run_20261230_repeat_rxr150_01/README.md)按每个专家自己的 OpenNav-100 完成时间交接。ASENA 已完成，18:32:36 UTC 使用原两对服务开始 RxR-150。StreamVLN 完成后接同一批 RxR，最后才归还给 RxR D/E。此前串行和整批交还安排已更新。[DualVLN 接入验证](agent_recovery/dualvln_v001/run_20261230_integration_01/README.md)已跑通真实权重、双视角、局部动作和重置交还。

2026-12-30 17:47 UTC · [OpenNav-100 双专家并行](agent_recovery/api_branch_v002/run_20261230_repeat_open200_01/parallel/README.md)。用户已改为两组同时运行，StreamVLN 使用 4/7、6/1，ASENA 使用 0/2、5/3，全部模型保持常驻。ASENA 实际进度参看 parallel/status.json 和两组配对表。下文串行安排仅为历史记录。

2026-12-30 17:25 UTC · [OpenNav-100 再次确认偏航直接物理接管](agent_recovery/api_branch_v002/run_20261230_repeat_open200_01/README.md)已进入交接队列。仅同一任务的第二次及以后明确 deviation 省略恢复选择。复用全部八卡常驻服务，先 StreamVLN 100 条，全部评分后 ASENA 100 条，之后接续 RxR D、E。暂定版独立保留。

2026-12-30 17:12 UTC · [上一版无 RSI 的 V3-B](agent_recovery/api_branch_v001/README.md) 已固定。[历史锁定清单](agent_recovery/api_branch_v001/locked.json)。完整 MDW，单会话三阶段，自主选图，最多 15 路并发恢复。本地 Git 标签为 `recovery-v3b-api-provisional-20261230`。

2026-12-30 17:00 UTC · [自建 Harness V3-B 俯视回放](agent_recovery/api_branch_v001/run_20261230_v3b_500_01/exports/map200_01/README.md)已[发布 200 条](http://134.175.18.101/vln/v3b_api_recovery_map200_web_20261230_01/index.html)。从前批 500 条中选取 StreamVLN 120 条、ASENA 80 条，含全部 146 条接管。仅展示地图，支持原版与 V3-B 逐步对比。

2026-12-30 16:33 UTC · [自建 Harness 600 条常驻交接](agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01/handover/README.md)。前批 500/500 已全部评分。GPU 2、3 及 0、5 随早结束的进程退出，剩余 GPU 6、1 和 4、7 的导航与监督模型均直接接续。已取得新批首条评分。StreamVLN 先跑，ASENA 等待可用卡对。

2026-12-30 15:11 UTC · [自建 Harness V3-B 追加 600 条](agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01/README.md)已排队。按最新要求等 500 条全部正式评分后再跑 StreamVLN、ASENA 各 300 条，沿用 RxR D、E 各 150 条。自建 API 直连 Sol high，最多 15 路 Recovery。旧版 Codex 队列保持停止。

2026-12-30 12:36 UTC · [V3-B 500 条追加 GPU](agent_recovery/api_branch_v001/run_20261230_v3b_500_01/scale_out/README.md)。保留 GPU 4、7 运行 StreamVLN OpenNav，GPU 1、6 加入 ASENA RxR F。两组共用原调度池，继续检查余下卡对。已注册的全部常驻服务见输出目录 `concurrency.json` 的 `residents`。

2026-12-30 12:28 UTC · [V3-B 自建 Harness 500 条](agent_recovery/api_branch_v001/run_20261230_v3b_500_01/README.md)按用户要求从 3/500 续跑。Codebot 直连已通过两次真实报警复核。先启动 StreamVLN OpenNav，其他组按空闲 GPU 对自动加入，最多并发 15 个恢复会话。RxR D、E 600 条仍取消。

2026-12-30 11:01 UTC · [StreamVLN 三组记忆消融](agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)已完成 300/300。[V3-B 自建 Harness](agent_recovery/api_branch_v001/run_20261230_v3b_500_01/README.md)在 Codebot 连接中断后按用户要求停止，保留 3/500 条正式评分。这三条均未触发 Recovery，不能据此评估恢复效果。8 张 GPU 已释放，自动续跑已关闭。RxR D、E 共 600 条仍取消。

2026-12-30 08:27 UTC · [V3-B 自建 Harness 500 条](agent_recovery/api_branch_v001/run_20261230_v3b_500_01/README.md)已登记并排队。三组记忆消融全部正式评分后自动启动。StreamVLN、ASENA 各跑 OpenNav 100 与 RxR F 150，完整 MDW，直连 Sol high，最多 15 个并发恢复会话。此前取消的 RxR D、E 600 条保持取消。

2026-12-30 08:16 UTC · [Codebot 直连 15 并发测速](agent_recovery/branch_recovery_v003/run_20261230_api_latency_02/README.md)完成。15 个同任务图文对照，单次均值从 13.30 秒增至 13.96 秒，整批从 199.55 秒降至 21.67 秒。30 次调用全部成功，未见 429。

2026-12-30 08:08 UTC · [Codebot 直连与 Dove 复测](agent_recovery/branch_recovery_v003/run_20261230_api_latency_01/README.md)完成。同凭据、同两条 18 图首报，直连平均从 72.83 秒降到 12.55 秒，本次代理为 33.39 秒。短文本各 5 次，图文各 2 次，全部成功。

2026-12-30 07:55 UTC · [OpenNav-100 三组消融效率记录](agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01/efficiency/README.md)已从第一条回补。独立进程每分钟按复核、选路、执行统计工具、图像、Token 和耗时，Qwen 监督单列，附同任务和种子的完整 V3-B 对照。原实验配置不变。

2026-12-30 07:45 UTC · 已取消 [RxR D、E 600 条](agent_recovery/codex_branch_v002/run_20261230_v3b_rxr_de_02/README.md)，未启动。当前 [StreamVLN 三组记忆消融](agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)继续运行。

2026-12-30 07:38 UTC · [StreamVLN OpenNav-100 三组记忆消融](agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)已启动。首轮 8 张 GPU 组成 4 对，均已开始处理任务。

2026-12-30 07:35 UTC · 更新调度顺序。[首批 400 条](agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01/README.md)全部评分后，先跑 [StreamVLN 三组记忆消融 300 条](agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)，随后跑 [RxR D、E 两种专家共 600 条](agent_recovery/codex_branch_v002/run_20261230_v3b_rxr_de_02/README.md)。

2026-12-30 07:15 UTC · [StreamVLN V3-B RxR F 接管回放](http://134.175.18.101/vln/streamvln_v3b_rxrf_recovery30_web_20261230_01/index.html)已发布。按最终结果选择 22 条成功、8 条失败，含 39 次原地改写、17 次物理接管。[样本、核验和离线包](agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01/stream_rxr150/exports/recovery30_01/README.md)。

2026-12-30 06:45 UTC · [StreamVLN Recovery 记忆消融](agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)已登记，待 400 条与 600 条全量评分后，按禁读时空、禁读进度、两者均禁读各跑同一批 OpenNav-100。监督和记忆构建完整保留。

2026-12-30 06:24 UTC · [V3-B 共享专家](agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_02/README.md)按任务边界接续 400 条的未完成部分。[后续 D、E 两组共 600 条](agent_recovery/codex_branch_v002/run_20261230_v3b_rxr_de_02/README.md)使用相同调度，仍等待前批全量评分。Codex 并发上限 10，记录限流和分阶段耗时。

2026-12-30 04:07 UTC · [V3-B RxR D、E 追加评测](agent_recovery/codex_branch_v002/run_20261230_v3b_rxr_de_01/README.md)已登记，等待前一批 400 条全部正式评分。ASENA 与 StreamVLN 各跑 300 条相同的 RxR D、E 任务，共 600 条。沿用 V3-B 普通速度与四对空闲 GPU 的并行上限。

2026-12-30 03:00 UTC · [V3-B 双专家补充评测](agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01/README.md)已并行启动，4 对常驻进程。ASENA OpenNav-100、ASENA RxR F 150、StreamVLN RxR F 150 均已取得首条正式评分。

2026-12-30 02:57 UTC · [V3-B 双专家补充评测](agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01/README.md)已登记。ASENA OpenNav-100 及两位专家各 150 条 RxR F，共 400 条。沿用 B 原提示、普通速度和完整 MDW。

2026-12-30 02:41 UTC · [Codex V3 提示迭代](agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/README.md)已完成。B 普通速度 68/100，平均 SPL 0.4998，救回 19 条，误伤 3 条。首轮 V3 Fast 64/100、0.4722，T2 67/100、0.5297，原版 52/100、0.4558。确认组 B 为 35/50。无技术中断，进程均已退出。本次仅冻结实验候选。

2026-12-30 01:24 UTC · [Codex V3 提示迭代](agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/README.md)开发筛选完毕，候选 B 在同批 31 条上为 19/31、SPL 0.3862，误伤 1 条。已冻结 B 并启动独立 100 条 OpenNav-100，普通速度，无开发轨迹复用。

2026-12-30 00:53 UTC · [Codex V3 提示迭代](agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/README.md)完成 B、C、D 三款提示的 31 条配对开发评测，分别成功 19、16、19 条。B 的误伤少于 D。已启动最后一个开发候选 E，之后冻结一版做全量评测。

2026-12-29 23:51 UTC · [Codex V3 提示迭代](agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/README.md)在 31 条开发样本上，B 成功 19 条，首轮 V3 和 T2 均为 17 条，原版 14 条。C 已登记并启动，使用同一批任务。

2026-12-29 22:52 UTC · [Codex 首轮三组](agent_recovery/codex_branch_v001/run_20261229_stream_three_01/README.md)已完成 300 条，V1、V2、V3 分别成功 66、64、64 条。[V3 提示迭代](agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/README.md)已登记，普通速度，模型主动选帧，开发组和确认组分开。

2026-12-29 18:47 UTC · [原生 Codex 三组 StreamVLN](agent_recovery/codex_branch_v001/run_20261229_stream_three_01/README.md)已并行启动。OpenNav-100 每组 100 条，使用同一 Sol high Fast、MDW 和 v003 规则，分别采用独立会话、共享会话两轮和共享会话三轮。

2026-12-29 18:42 UTC · [Recovery v003 双专家 200 条](agent_recovery/branch_recovery_v003/run_20261229_opennav200_02/README.md)已按用户要求取消，保留 23 条正式评分和 4 条在途记录。

2026-12-29 18:32 UTC · [Recovery v003 直连测速第二轮](agent_recovery/branch_recovery_v003/run_20261229_api_latency_02/README.md)完成。新凭据的 5/5 次短文本和 2/2 次图文请求成功，图文平均 72.8 秒，其中 85.9% 用于发送。

2026-12-29 18:17 UTC · [Recovery v003 双专家 200 条续跑](agent_recovery/branch_recovery_v003/run_20261229_opennav200_02/README.md)放宽超时及技术重试，保留前段成绩。

2026-12-29 · [Recovery v003 独立 API 测速](agent_recovery/branch_recovery_v003/run_20261229_api_latency_01/README.md)完成，含短文本和同帧复核请求对照。

2026-12-29 17:56 UTC · [Recovery v003 双专家 200 条](agent_recovery/branch_recovery_v003/run_20261229_opennav200_01/README.md)已启动。StreamVLN 与 ASENA 各 100 条，直连 Sol high。

2026-12-29 · [Recovery v003 · T2 取图与动作反馈](agent_recovery/branch_recovery_v003/README.md)已完成离线验证，保留 V1 复核。未启动线上运行。

2026-12-29 · [Recovery v002 主动选图](agent_recovery/branch_recovery_v002/README.md)保留第一步 V1，第二步由模型指定帧号取图。已完成离线验证。v001 的两轮并行任务均已停止。

2026-12-29 · [ASENA + MDW 并行监督 + Recovery 暂定版 v001 · OpenNav-100](agent_recovery/branch_recovery_v001/run_20261229_asena_opennav100_01/README.md) 已新增一个 ASENA 工作进程的独立队列，10:33 UTC 启动本机排队。与 StreamVLN 共用同一实验协议，分别按各自原版配对。

2026-12-29 · [StreamVLN + MDW 并行监督 + Recovery 暂定版 v001 · OpenNav-100](agent_recovery/branch_recovery_v001/run_20261229_stream_opennav100_01/README.md) 已整合为单一入口，09:19 UTC 启动本机等待队列，按同 ID、seed 与原版 R2 配对。

2026-12-29 · **[Recovery 暂定版 · v001](agent_recovery/branch_recovery_v001/README.md)** 第一步保留固定 V1。仅误报放行，偏航和证据不足均进入恢复。单次接管不限动作数和工具调用次数。正确支路可见时优先原地改写，不可见或距离过远易混淆时物理回退，对准后重写并交还。10 项模拟测试通过，两条历史首报输入与 V1 一致。尚未进行在线导航评测。

2026-12-29 · **[Recovery 第一步已固定为 V1](agent_recovery/alarm_review_v001/run_20261229_opennav100_mdw_once18_01/README.md)**。MDW 完整版首报快照，gpt-6.2-sol high 直连，最多 18 张图，单次调用只返回复核结论。121 条首报中，按原生导航最终成败衡量，成功判偏航 15/53，失败误放行 20/68。V2 与 Astra 保留作对照。

2026-12-29 · [Recovery 复核 V2](agent_recovery/alarm_review_v001/run_20261229_opennav100_mdw_once24_v2_01/README.md) 已完成 121/121，Sol high 直连，10 个进程，每条最多 24 张图。按原生导航最终成败衡量，V1 和 V2 成功判偏航分别为 15/53、14/53，失败误放行分别为 20/68、19/68，判断正确数分别为 86 和 88。原版及两版离线复核 SR 均为 125/200（62.5%），平均 SPL 均为 0.572416。

2026-12-29 · [Astra high 单次复核](agent_recovery/alarm_review_v001/run_20261229_opennav100_mdw_once18_astra_01/README.md) 完成 121/121，10 个进程直连，输入与 V1 一致。按原生成败衡量，成功判偏航从 Sol 的 15/53 降至 Astra 的 14/53，失败判误报从 20/68 增至 22/68。原版与两种离线复核 SR 均为 125/200（62.5%），平均 SPL 均为 0.572416。

2026-12-29 · [MDW 仅提交结论的复核](agent_recovery/alarm_review_v001/run_20261229_opennav100_mdw_verdict20_01/README.md) 20 个进程直连，121 条首报全部完成。按原生成败衡量，判断正确数从 87 增至 91，平均 token 用量减少 62.7%。原版与离线复核 SR 均为 125/200（62.5%），平均 SPL 均为 0.572416。

2026-12-29 · [OpenNav-100 首报复核直连补齐](agent_recovery/alarm_review_v001/run_20261229_opennav100_mdw_direct15_01/README.md) 已完成。保留 22 条原判，15 个进程直连补齐 99 条，79 条未报警。按原生成败衡量，首报判断正确数从 68/121 增至 87/121，拟停增加 20 条，途中减少 1 条。原版与离线复核 SR 均为 125/200（62.5%），平均 SPL 均为 0.572416。

2026-12-29 · [MDW 首报复核直连测速](agent_recovery/alarm_review_v001/run_20261229_opennav100_mdw_direct6_01/README.md) 已完成 6/6，6 个进程共用时 53.09 秒。相同首报的平均耗时从代理的 187.07 秒降至直连的 42.12 秒，6 条结论一致。

2026-12-29 · [OpenNav-100 首次报警离线复核](agent_recovery/alarm_review_v001/run_20261229_opennav100_mdw_01/README.md) 已按用户要求停止，MDW 完整版与 Codebot Sol high 完成 22/121 条首报，6 条中断，93 条未启动，另 79 条无报警。不续跑。

2026-12-29 · **[Q4 偏航检测并列保留两个暂定版本](deviation_progress/current_best.json)**。[AJ 完整版 · 暂定空间记忆简化版](deviation_progress/rxr500/run_20261228_qwen4_junctions_01/final/README.md)只存岔路口帧号。[MDW 完整版 · 暂定空间记忆复杂版](deviation_progress/rxr500/run_20261228_qwen4_detailed_01/final/README.md)记录帧号、支路、实际选择和通过证据。两版均每 10 步监督，拟停优先。普通轮回读上一轮事实、拆分目标和进度证据，均不回读 forks。[T 读写版](deviation_progress/rxr500/run_20261228_qwen4_forkst500_01/README.md)保留作历史对照。

2026-12-29 · [MDW 三组记忆回读消融](deviation_progress/rxr500/run_20261229_qwen4_mdw_memory_read_01/README.md) 已完成 1,500/1,500。按 MDW 完整版、去时空、去进度、两者都去的顺序，全程检出为 152、147、144、138 条（共 185 条失败），拟停前检出为 96、76、75、65 条，全程误报为 117、98、101、99 条（共 315 条成功）。原版与各组 SR 均为 315/500（63.0%），平均 SPL 均为 0.559249。

2026-12-28 · [详细岔路记忆的短提示迭代](deviation_progress/rxr500/run_20261228_qwen4_detailed_01/final/README.md) 已完成。19 版各跑 500 条，18 版达到检出约束。推荐候选 MDW 全程检出 152/185（82.2%），误报 117/315（37.1%），468/500 条存下分叉，平均 3.85 条。保留四个字段，不回读分叉。原版与各组 SR 均为 315/500（63.0%），平均 SPL 为 0.559249。

2026-12-28 · [AJ 三组记忆回读消融](deviation_progress/rxr500/run_20261228_qwen4_aj_memory_read_01/README.md) 已完成 1,500/1,500。AJ、禁读时空、禁读进度、均不回读的全程检出分别为 153、142、141、134 条（共 185 条失败），误报分别为 117、103、100、93 条（共 315 条成功）。原版与各组 SR 均为 315/500（63.0%），平均 SPL 均为 0.559249。

2026-12-28 · [AJ 的 40 条报警轨迹回放](http://134.175.18.101/vln/evorecoverynav_q4_aj_alarm40_20261228_01/index.html) 已发布。01–30 有记录，[31–40 全程无记录](http://134.175.18.101/vln/evorecoverynav_q4_aj_alarm40_20261228_01/index.html#31)。12 和 20 仅在首次报警之后写入。[抽样与校验](deviation_progress/rxr500/run_20261228_qwen4_junctions_01/exports/aj_alarm_40_01/README.md)

2026-12-28 · [fork精简版（AJ）与岔路口帧号迭代结果](deviation_progress/rxr500/run_20261228_qwen4_junctions_01/final/README.md) 已完成，6 个候选各 500 条。AJ 平均 3.09 条记录，全程检出 153/185，拟停前检出 89/185。153 条检出的失败轨迹中 130 条有记录，117 条在首次报警前已有。原版和各候选 SR 均为 315/500（63.0%），平均 SPL 均为 0.559249。

2026-12-28 · [Q4 第五版只存分叉帧号](deviation_progress/rxr500/run_20261228_qwen4_forkframes500_01/README.md) 已按用户要求停止，保留 161/500 条完整结果。共 2 条分叉记录。原版和第五版在同批轨迹上 SR 均为 99/161（61.5%），平均 SPL 0.573757。未安排续跑。

2026-12-28 · [Q4 T 版 500 条岔路与偏航回放](deviation_progress/rxr500/run_20261228_qwen4_forkst500_01/README.md) 完成。434/500 条有存档，平均 4.488 个。T 版全程检出 136/185，成功误报 89/315。原版分别为 150/185 和 107/315。两版 SR 315/500（63.0%），平均 SPL 0.559249。[关闭回读消融](deviation_progress/rxr500/run_20261228_qwen4_forksnoread500_01/README.md) 完成，平均 3.394 个，检出 137/185，误报 94/315，SR 和 SPL 相同。[完全移除分叉提取](deviation_progress/rxr500/run_20261228_qwen4_noforks500_01/README.md) 完成，检出 150/185，误报 115/315，拟停前检出 96/185，误报 52/315，SR 和 SPL 相同。[四版配对结果](deviation_progress/rxr500/run_20261228_qwen4_noforks500_01/comparison.md)。

2026-12-28 · [Q4 每 10 步岔路记忆迭代](deviation_progress/rxr500/run_20261228_qwen4_forks_01/README.md) 已完成 8 轮同批 24 条开发回放。原版无岔路，T 有 16/24 条轨迹至少一条有效，59 条存档中 20 条通过复核、14 条随后原样读到。未达 20/24，未替换默认配置。原版与各版 SR 18/24（75%），平均 SPL 0.6944。 [22 条轨迹与岔路地图回放](http://134.175.18.101/vln/evorecoverynav_q4_forks_t22_20261228_01/index.html)

2026-12-27 · [Q4 检测暂定方案](deviation_progress/rxr500/run_20261227_qwen4_gguf_01/provisional_fixed10.json) 已按用户确认锁定 UD-Q4_K_M 和完整 M192，每 10 步监督。[三轮输入迭代及结论](deviation_progress/rxr500/run_20261227_qwen4_q4input_01/findings.md) 已完成。D 在 160 条扩大验证中误报从 32/100 降为 28/100，检出从 49/60 降为 47/60，未通过。保留暂定方案，未启动候选版 500 条全量评测。

2026-12-27 · [Q4 记忆消融与 15、5 步监督](deviation_progress/rxr500/run_20261227_qwen4_q4follow_01/README.md) [三组消融](deviation_progress/rxr500/run_20261227_qwen4_q4follow_01/no_memory/results.md) 各完成 500 条。21:53 UTC [5、10、15 步对照](deviation_progress/rxr500/run_20261227_qwen4_q4follow_01/periods.md) 全部完成。在线 40 局动作序列一致，平均专家等待分别为 8.71、0.91、0.52 秒。

2026-12-27 · [Q4 每 10 步异步监督 40 局](deviation_progress/rxr500/run_20261227_qwen4_q4live40_01/README.md) 19:19 UTC 完成。[40 局统计](deviation_progress/rxr500/run_20261227_qwen4_q4live40_01/results.md) 中，ASENA 和 StreamVLN 平均等待 0.91 和 0.90 秒。历史 SR 为 20/40（50.0%），SPL 0.4608，实测 22/40（55.0%），SPL 0.4973。无接管。

2026-12-27 · [FP8 固定 10 步记忆模块消融](deviation_progress/rxr500/run_20261227_qwen4_ablation_01/README.md) 19:02 UTC 停止排队，未执行。原计划去进度、去时空各 500 条，分别从提示、生成约束和记忆构建中移除对应模块，与原 FP8 的 10 步组配对。

2026-12-27 · [FP8 每 14、18 步监督](deviation_progress/rxr500/run_20261227_qwen4_intervals_01/README.md) 19:02 UTC 停止排队，未执行。原计划每种间隔离线 500 条、在线 60 局，共 1,000 条加 120 局。

2026-12-27 · [Qwen4 并行纯监督计时](deviation_progress/rxr500/run_20261227_qwen4_live_01/README.md) 18:48 UTC 启动，19:02 UTC 按用户要求停止。保留 FP8 的 14 局和 Q4 的 22 局，不并入新一轮 40 局。

2026-12-27 · [UD-Q4_K_M 单卡偏航检测](deviation_progress/rxr500/run_20261227_qwen4_gguf_01/README.md) 18:48 UTC 已完成单卡回放 1,000 条。[三版配对结果](deviation_progress/rxr500/run_20261227_qwen4_gguf_01/comparison.md) 中，Q4 两阶段检出 142/185、误报 97/315，每 10 步检出 150/185、误报 107/315。

2026-12-27 · [Qwen4 官方 FP8 双调度](deviation_progress/rxr500/run_20261227_qwen4_fp8_01/README.md) 18:03 UTC 完成 1,000 条并与 BF16 配对。两阶段失败检出 134/185、成功报警 87/315，固定 10 步为 146/185 和 102/315。原始导航和两种纯监督的 SR 都是 315/500（63.0%），含失败 SPL 0.559249。

2026-12-27 · [Qwen4 原版 BF16 双调度](deviation_progress/rxr500/run_20261227_qwen4_m192_01/README.md) 17:18 UTC 完成 1,000 条离线回放。19:22 UTC 按要求删除 BF16 权重，保留结果。两阶段检出 146/185、成功误报 94/315，每 10 步检出 154/185、成功误报 123/315。原始导航与两种纯监督的 SR 均为 315/500（63.0%），含失败 SPL 0.559249。

2026-12-26 · [EvoRecoveryNav v002](agent_recovery/evo_recovery_v002/README.md) 截至 2026-12-27 12:17 UTC，实验 64 的 OpenNav-100 同 M192 对照完成。原版 52/100（SPL 0.4558），机械回退冷启 55/100（0.4285），补本题历史 54/100（0.4299），原 V2 主动恢复 69/100（0.5492）。两项楼宇检验校正后 p 均为 0.25。400 条轨迹已复核，5 张卡全部释放。其余研究保持暂停。

2026-12-22 · [StreamVLN 第一层 RSI，OpenNav 开发集 50 条](agent_recovery/evo_recovery_v001/run_20261222_rsi50_01/README.md) 已启动。固定 50 条，G0 至 G4 各跑一轮。Codebot Sol high 在线恢复，个人 Codex Astra xhigh 整轮复盘并更新 R1–R5。进展按输出 status.json 与各代 scored.json 汇总。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](agent_recovery/evo_recovery_v001/run_20261221_async20_success_01/README.md) 预选原版成功 20 条，全部再次成功。扣除 STOP 相关等待，平均途中等待 9.92 秒，增幅 46.05%。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](agent_recovery/evo_recovery_v001/run_20261221_async40_01/README.md) 40 条计划已取消，未进入评测。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](agent_recovery/evo_recovery_v001/run_20261221_async10_01/README.md) OpenNav-100 前 10 条已完成。原版与异步版均为 3/10（30%），平均 SPL 0.260090。49 个普通窗口均与移动重叠，43 次等到下一检查点。

2026-12-20 18:15 UTC · [Spatial-AT + MemoryBank 说明版](agent_recovery/evo_recovery_v001/run_20261220_at_manual/README.md) 两组并行，OpenNav-100 与扩展 200。上一轮完整说明版按要求停止于 165 条。

2026-12-20 15:56 UTC · [memorybank说明版](agent_recovery/evo_recovery_v001/run_20261220_memory_manual/README.md) 已排队，OpenNav-100 加上一轮扩展集前 200 条。只修改 memory 和 observe 工具说明。

2026-12-20 12:10 UTC · [空间记忆仅保留 at](agent_recovery/evo_recovery_v001/run_20261220_memory300/README.md) 已与进度消融并行启动，进度组完成后自动扩容。普通分组2，OpenNav-100 全量。

2026-12-20 · [T2 三层记忆消融与新增 300 条评测](agent_recovery/evo_recovery_v001/run_20261220_memory300/README.md) 已更新，福利分组2 严格时间消融运行中，已排队空间、进度消融及两条完整对照。普通分组2 继续跑扩展集。

2026-12-19 · [福利分组2](agent_recovery/evo_recovery_v001/run_20261219_stream_t2_sol_benefit2/README.md)、[普通分组2](agent_recovery/evo_recovery_v001/run_20261219_stream_t2_sol_normal2/README.md) 已排队，普通分组1 释放后并行各跑 100 条。

2026-12-19 15:14 UTC · [普通分组1 · 第二轮换密钥续跑 02b](agent_recovery/evo_recovery_v001/run_20261219_stream_t2_codebot_sol_high_02b/README.md) 保留 4 条原评分，使用新密钥运行剩余 96 条。统计从 02b 主目录读取，分开说明换密钥前后来源。

2026-12-19 14:53 UTC · [普通分组1 · 自建 Harness + Codebot Sol high 第二轮前段](agent_recovery/evo_recovery_v001/run_20261219_stream_t2_codebot_sol_high_02/README.md) 已启动独立 OpenNav-100 测试。GPU 1、5 监督，0、2、3、4、6、7 导航。上一轮 98 条已评分，190、1071 因中转 503 中断，不合并成绩。

2026-12-19 13:52 UTC · [福利分组1 · 自建 Harness + Codebot Sol high](agent_recovery/evo_recovery_v001/run_20261219_stream_t2_codebot_sol_high_01/README.md) 图像工具与交还调用已通过，已启动 OpenNav-100 全新一轮。GPU 1、3 监督，0、2、4、5、6、7 导航。DeepSeek 已终止，保留 76 条正式评分。

2026-12-19 13:45 UTC · [福利分组1 · 自建 Harness + Codebot Sol high](agent_recovery/evo_recovery_v001/run_20261219_stream_t2_codebot_sol_high_01/README.md) 准备从零重跑 OpenNav-100。中转账户返回余额不足，未启动。DeepSeek 已暂停，76 条已评分，6 条在途，8 张卡保留显存。

2026-12-19 · [T2 自建 Harness 直连 DeepSeek Flash max](agent_recovery/evo_recovery_v001/run_20261219_stream_t2_deepseek_max_01/README.md) OpenNav-100 单轮评测。12:47 UTC 终止原 Terra 轮，保留 46 条有效结果。12:48 UTC 启动第二组，监督 GPU 1、3，导航 GPU 0、2、4、5、6、7。共用任务队列，结束后释放全部模型。两组汇总见本轮输出的 combined.json。

2026-12-19 12:28 UTC · T2 Terra xhigh 按用户要求暂停，46/100 已评分。导航、Codex 和 Qwen 子进程已挂起，父进程等待。GPU 1、2、5、7 显存保留。暂停清单在本轮输出的 pause-*.json。

2026-12-19 · [T2 双后端 Harness](agent_recovery/evo_recovery_v001/t2_harness/README.md) 已接入自建 Responses 执行器，保留 Codex 后端与相同工具。5 项接口测试和 2 项旧 RSI 测试通过。尚未发起新线上评测。

2026-12-19 · [T2 Terra xhigh 全量轮](agent_recovery/evo_recovery_v001/run_20261219_stream_t2_terra_xhigh_01/README.md) 已启动。冻结 StreamVLN T2 配置，更换 Recovery 为 gpt-6.1-terra xhigh，100 条从头执行。

2026-12-19 11:40 UTC · 按用户要求停止 T3-auto（39/100）及取消单次上限重跑（5/11）。两轮已释放，保留部分结果，不自动恢复。

2026-12-19 · [T3-auto 已接管 11 条重跑](agent_recovery/evo_recovery_v001/run_20261219_stream_shared_retake_01/README.md) 已启动。从头执行，取消单次物理接管上限，保留 500 步总预算。独立于原全量轮。

2026-12-19 · [后续 Codex 接管配置](agent_recovery/evo_recovery_v001/run_20261219_stream_shared_budget_01/README.md) 已取消单次 24 步限制，沿用任务总预算。未启动新轮，当前 T3-auto 配置不变。

2026-12-19 · [StreamVLN T3-auto](agent_recovery/evo_recovery_v001/run_20261219_stream_t3_auto_01/README.md) 已启动 OpenNav-100 独立全量轮。A/C/EC 自主选择，物理纠偏时优先回到误选分叉并进入正确支路。个人账号，本轮不预留额度。按用户要求仅核实启动，未安排后续跟踪。

2026-12-19 · [T2 接管回放 36 条](agent_recovery/evo_recovery_v001/run_20261219_stream_three_full_01/exports/recovery_replay_01/README.md) 已发布[同步回放](http://134.175.18.101/vln/evorecoverynav_streamvln_t2_replay36_20261219_01/index.html)和[离线包](http://134.175.18.101/vln/evorecoverynav_streamvln_t2_replay36_20261219_01/StreamVLN_T2_Recovery_36.zip)。27 条仅改写，9 条含物理纠偏，排除全程放行。两版 72 条轨迹的成败与 SPL 已校验。

2026-12-19 · [StreamVLN 三选项 T2](agent_recovery/evo_recovery_v001/run_20261219_stream_three_full_01/README.md) 完成独立 OpenNav-100 全程评测。原版 52/100（52%，SPL 0.4558），V2 为 69/100（69%，0.5492），直接接管 62/100（62%，0.4872），T2 为 67/100（67%，0.5297）。T2 报警 51 条，救回 16 条、误伤 1 条。与 V2 比少成功 2 条，外部动作从 622 步降至 163 步。[开发迭代](agent_recovery/evo_recovery_v001/run_20261219_stream_three_tune_01/README.md)共 42 次，覆盖 17 个难例。三个专家与共享 Qwen 均已释放。[结果与下载](http://134.175.18.101/vln/evorecoverynav_streamvln_three_modes_opennav100_20261219_01/index.html)

2026-12-19 · [StreamVLN 直接接管对照](agent_recovery/evo_recovery_v001/run_20261219_stream_direct_opennav100_01/README.md) 已完成。原版 52/100（52%，SPL 0.4558），V2 69/100（69%，0.5492），直接接管 62/100（62%，0.4872），相对原版救回 14 条、误伤 4 条。 [逐条结果](http://134.175.18.101/vln/evorecoverynav_streamvln_direct_opennav100_20261219_01/index.html)

2026-12-19 · [ASENA-VLN-4B + M192 + Codex V2 全量配对评测](agent_recovery/evo_recovery_v001/run_20261219_asena_sol_opennav100_01/README.md) 已完成。原版 76/100（76%，SPL 0.7063），V2 82/100（82%，SPL 0.7207）。救回 8 条，误伤 2 条。原留出 50 条从 37/50（74%，0.6716）升至 40/50（80%，0.6989）。 ASENA 模型全部退出。[逐例结果](http://134.175.18.101/vln/evorecoverynav_asena_opennav100_v2_20261219_01/index.html)

2026-12-18 · [StreamVLN + M192 + Codex V2 全量在线单轮](agent_recovery/evo_recovery_v001/run_20261218_sol_opennav100_01/README.md) 已完成并释放模型。原版 R2 为 52/100（52%，SPL 0.4558），V2 为 69/100（69%，0.5492），救回 18、误伤 1。原留出 50 条从 28/50（56%，0.5080）增至 35/50（70%，0.5820）。冻结、无 RSI。[逐例结果](http://134.175.18.101/vln/evorecoverynav_streamvln_opennav100_v2_20261218_01/index.html)

2026-12-18 · [原版 StreamVLN 补跑两轮已完成](agent_recovery/evo_recovery_v001/run_20261218_native_repeat_01/README.md)。两轮均为 52/100、SPL 0.4558。50 条开发任务中 26 条三轮至少失败两次，分为 8 条初筛、9 条扩展、9 条同场景不同路径专项测验，[Codex V2 开发难例初筛 5/8、扩展 3/9，合计 8/17（47.1%，SPL 0.2492）](agent_recovery/evo_recovery_v001/run_20261218_sol_filtered_01/README.md)。另外 50 条不参与迭代。[旧初筛](agent_recovery/evo_recovery_v001/run_20261218_m192_sol_high_01/README.md) 已中止，已评分 3 条不纳入新一轮。

2026-12-18 · [H15 开发分支组合](agent_recovery/evo_recovery_v001/run_20261218_m192_01/one_edit/README.md) 原版 63/100（63%），SPL 0.5723；H9 在线 69/100（69%），SPL 0.5976；H15 离线组合 74/100（74%），SPL 0.6230。未做独立在线验证。

2026-12-18 · [M192 串行纯监督](deviation_progress/rxr500/run_20261218_m192_serial_01/README.md) RxR 10 条平均 67.04 秒，中位数 53.91 秒，平均 11.5 次请求。

2026-12-18 · [冻结 M192 补测 RxR D、E](deviation_progress/rxr500/run_20261218_m192_de_01/README.md) 已完成。600 条全程失败检出 164/234、成功报警 88/366，途中分别为 130/234、69/366。原版与纯监督 SR 同为 366/600（61%），平均 SPL 0.519862。

2026-12-18 · [M192 在线恢复与冻结专家交还](agent_recovery/evo_recovery_v001/run_20261218_m192_01/README.md) 07:42 暂停，随后恢复开发。H9 在开发区 50 个任务 × 双专家中，原版 63/100（63%，平均 SPL 0.572275），恢复后 69/100（69%，平均 SPL 0.597599），救回 7、误伤 1。未启动恢复留出评测。

2026-12-18 · 用户指定 **[M192](deviation_progress/rxr500/run_20261217_memory_04/README.md) 为偏航识别暂定最优版**。[版本记录](deviation_progress/current_best.json) 指向已冻结的三类记忆监督器。复用时显式指定 `--version M192`，命令行默认对照仍为 M13-simple。

2026-12-17 · [OpenNav-100 开发与 RxR F 验证](deviation_progress/rxr500/run_20261217_memory_04/README.md) 已完成。M192 开发 55/75、23/125，原版和监督 SR 125/200（62.5%）、平均 SPL 0.572416。RxR F 失败检出 73/110（66.4%），成功报警 39/190（20.5%），原版和监督 SR 190/300（63.3%）、平均 SPL 0.550471。GPU 已释放。[下载方法 Markdown](http://134.175.18.101/vln/evorecoverynav_m192_validated_20261218_01/index.html#download)

2026-12-17 · [三类记忆与途中偏航迭代](deviation_progress/rxr500/run_20261217_memory_03/README.md) 按用户要求暂停，等待核对需求。M20 只启动首批 60 条中的 14 条，记录 52 个检查点，整条完成 0 条。没有进入本轮留出组评测。GPU1 本次进程已退出，M16 保留。

2026-12-17 · [M16 三类记忆与终点判断](deviation_progress/rxr500/run_20261217_memory_02/README.md)。120 条验证轨迹上，M13-simple、M15、M16 依次检出 26、20、27 条失败（共 47 条），成功报警依次为 6、6、5 条（共 73 条）。[下载完整说明](http://134.175.18.101/vln/evorecoverynav_m16_20261217_01/index.html#download)

2026-12-17 · [M15 单次问答与三类记忆](deviation_progress/rxr500/run_20261217_memory_01/README.md)（实验候选）。50 条配对录制，拟停前检出从 6/20 提至 9/20，总检出从 11/20 降至 10/20，成功报警从 2/30 降至 1/30。保留 M13-simple 作为默认对照。[下载方法和实验](http://134.175.18.101/vln/evorecoverynav_m15_memory_20261217_01/index.html#download)

2026-12-17 · **偏航监督默认使用 [M13-simple](deviation_progress/rxr500/run_20261217_simple_01/README.md)**。一个检查点一次问答，删除本地视觉算法与空间图。800 条历史回放平均 7.04 次请求，检出 177/309，成功报警 63/491。OpenNav ASENA 检出下降较多。[下载完整方法](http://134.175.18.101/vln/evorecoverynav_m13_simple_markdown_20261217_01/index.html#download)

2026-12-17 · **历史对照  [M13-diff](deviation_progress/rxr500/run_20261217_diff_01/README.md)**。用灰度帧差替换稀疏光流。M13-lite 保留作历史对照。[下载新版方法文档](http://134.175.18.101/vln/evorecoverynav_m13_diff_markdown_20261217_01/index.html#download)

2026-12-17 · [M13-lite 记忆架构与偏航识别交互图解](http://134.175.18.101/vln/evorecoverynav_m13_lite_memory_web_20261217_01/index.html) · [源码与验证记录](deviation_progress/rxr500/m13_lite_explainer/README.md)

2026-12-17 · [单路线记忆与偏航识别](deviation_progress/rxr500/run_20261217_spatial_02/README.md) 已完成双专家离线监督。RxR F 的 150 对留出轨迹上，M13-lite 检出 64/110、成功报警 18/190，v106 为 63/110、15/190。原版和监督版 SR 均为 190/300（63.3%），平均 SPL 0.55047。精简版不加载 SigLIP。模型已释放。

2026-12-16 · [EvoRecoveryNav 双专家复测 E](deviation_progress/rxr500/run_20261216_evo_confirm_01/README.md) 已完成。[20 个版本对照](deviation_progress/rxr500/run_20261216_evo_confirm_01/results.html)中 7 个新版本在全部七个 RxR 分组成功报警均低于 20%。事前首选 v105 通过。按 E 检出优先选择 v106，识别 81/121 条失败，ASENA 和 StreamVLN 分别报 14/94、14/85 条成功。E 原版与仅监督版均为 SR 179/300（59.7%）、平均 SPL 0.5108。OpenNav-100 同轨重跑 v106 检出 54/75，其中 ASENA 19/24。OpenNav 原版与监督版均为 SR 125/200（62.5%）、平均 SPL 0.5724。

2026-12-16 · [EvoRecoveryNav 双专家候选比较 D](deviation_progress/rxr500/run_20261216_evo_options_01/README.md) 完成。v84 与 v82 过线。v84 识别 66/113 条失败（58.4%），ASENA 和 StreamVLN 分别报 11/104、12/83 条成功轨迹。原版与监督版 SR 均为 187/300（62.3%），平均 SPL 0.5289。

2026-12-16 · [EvoRecoveryNav 低报警率实验](deviation_progress/rxr500/run_20261216_evo_guard_01/README.md) 完成。独立复测 C 中，v82 识别 44/65 条失败（67.7%），成功组报警 14/85（16.5%）。v72 成功组报警 24/85（28.2%），超限。原版和监督版 SR 均为 85/150（56.7%），平均 SPL 0.4573。

2026-12-16 · [EvoRecoveryNav 跨数据集监督](deviation_progress/opennav100/run_20261216_evo_transfer_01/README.md) 完成第一批 RxR 150 条。[第二批泛化验证](deviation_progress/opennav100/run_20261216_evo_transfer_02/README.md) 已完成另外 150 条。v58 严格报警与 v50 持平，宽松少报 14 条成功轨迹和 4 条失败轨迹。

2026-12-16 · [EvoRecoveryNav v38 锁版测试](deviation_progress/opennav100/run_20261216_evo_locked_01/README.md) 已完成 50 条复测，旧 RxR 任务中止。

2026-12-16 · [EvoRecoveryNav 分批监督验证](deviation_progress/opennav100/run_20261216_evo_waves_01/README.md) v31、v30 和 v11 已完成 200 条回放。新一轮仅以 150 条开发轨迹选出 v38，50 条复测轨迹按指令配对隔离。

2026-12-16 · [EvoRecoveryNav 小样本迭代](deviation_progress/opennav100/run_20261216_evo_micro_01/README.md) 已完成 18 条监督回放，保留 v11。原版失败 8 条中，严格报警 8 条，其中拟 STOP 前 4 条。原版成功 10 条中严格报警 2 条。仅作开发诊断，GPU 4、6 继续驻留。

2026-12-16 · [EvoRecoveryNav v002 仅监督回放](deviation_progress/opennav100/run_20261216_evo_v002_01/README.md) 已停派。保留 8 条有效结果与 6 条未完成轨迹，GPU 4、6 上的本地模型转为小样本实验复用。

2026-12-16 · [EvoRecoveryNav v001 仅监督离线回放](deviation_progress/opennav100/run_20261216_evo_v001_01/README.md) 按用户要求停止，完成 49/200 条，严格报警 44 条、宽松 48 条。保留全部记录，后续使用 v002。

2026-12-16 · [EvoRecoveryNav v001](agent_recovery/evo_recovery_v001/README.md) 已实现不含 RSI 的冻结专家交还流程。两位专家均通过 GPU 短前缀隔离检查，无正式导航成绩。

[RxR Online500 上的 MOON 与 MIA](deviation_progress/rxr500/run_20261215_moon_mia_01/README.md) 于 2026-12-15 UTC 完成。41 个分卷全部校验通过。500 条 StreamVLN 轨迹中，MOON、MIA、原 Qwen 在失败组分别报警 79、121、79 条（共 207 条），成功组分别报警 21、71、47 条（共 279 条）。MOON 用已执行动作近似候选计划。本轮只做离线评估。

[MOON Judge 和 Route2Step MIA 离线回放](deviation_progress/opennav100/run_20261215_moon_mia_01/README.md) 于 2026-12-15 UTC 完成。两套模型各评估 200 条原版轨迹。StreamVLN 与 ASENA 中，首报时距参考路线超过 2 米的轨迹分别为 MOON 27/53、13/21，MIA 7/53、8/21，既有 Qwen 26/53、7/21。分母为曾超过 2 米的轨迹数，未运行接管。

[ASENA + 自建 Harness，单队列三进程评测](agent_recovery/opennav100/run_20261213_terra_w7_shared_01/README.md) 于 2026-12-13 10:56 UTC 因 Terra 账号额度不足中断，GPU 已释放。冻结 W7，已评分 93/100。原版 ASENA 为 73/93（78.49%）、SPL 0.7332，自建版 80/93（86.02%）、0.7737，Codex 第八轮 81/93（87.10%）、0.7732。剩余 7 个任务待续跑。

[ASENA 原版 OpenNav100 100 例离线偏航回放](deviation_progress/opennav100/run_20261213_asena_replay_01/README.md) 2026-12-13 UTC 完成，失败报警 11/24，成功报警 15/76。[StreamVLN 同协议离线偏航回放](deviation_progress/opennav100/run_20261213_streamvln_replay_01/README.md) 已完成，失败报警 32/51，成功报警 12/49。两组均已释放 GPU。

[ASENA-VLN-4B · Open-Nav100](reproduction/asenavln_opennav100/run_20261212_01/README.md) 于 2026-12-12 12:05 UTC 完成。ASENA 成功 76/100（76%），平均 SPL 0.7063。原版 StreamVLN 在相同任务和 seed 下成功 49/100（49%），平均 SPL 0.4385。

[ASENA-VLN-4B 接入验证](reproduction/initial_validation/asenavln_20261212/README.md) 记录统一入口的 R2R 与 RxR 单例检查。

[ASENA · Sol 六轮 RSI](agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/README.md) 2026-12-12 21:17 UTC 完成六轮，本组 ASENA 和 Qwen 均已释放。第 6 轮成功 86/100（86%），平均 SPL 0.7627。同批 ASENA 原版成功 76/100（76%），平均 SPL 0.7063。

[ASENA-VLN-4B · OpenNav100 Terra RSI](agent_recovery/opennav100/run_20261212_asena_rsi6/README.md) 2026-12-12 18:40 UTC 完成全部十轮。第 10 轮成功 86/100（86%），平均 SPL 0.7482。第 8 轮两项最高，成功 88/100（88%），平均 SPL 0.7579。同批 ASENA 原版成功 76/100（76%），平均 SPL 0.7063。

[OpenNav100 十轮 RSI v2，仅用成功标签复盘](agent_recovery/opennav100/run_20261212_success_only_rsi6/README.md) 已于 2026-12-12 UTC 暂停在第 7 轮，45 例已评分，剩余 55 例保留在队列。

[OpenNav100 六轮 RSI](agent_recovery/opennav100/run_20261212_terra_fast_rsi6/README.md) 已于 2026-12-12 08:21 UTC 按用户要求停止，保留原始输出。

[OpenNav100 从原始起点重跑全部 100 例的 8 轮 RSI](agent_recovery/opennav100/run_20261211_from_start_rsi8/README.md) 已完成，常驻进程于 2026-12-12 08:21 UTC 按用户要求退出。

[OpenNav100 的 44 个报警案例，十轮 Sol low 接管与交还 RSI](agent_recovery/opennav100/run_20261211_sol_low_rsi10_01/README.md)，两路并行。

[OpenNav100 单轮 StreamVLN 导航与 Qwen 在线监督](deviation_progress/opennav100/run_20261211_online_01/README.md)使用两路并行、全程逐步 RGB-D 和位姿采集。

[同批 20 例 RSI 续跑第七至第十轮](agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_w0fail20_rsi10_ext_01/README.md) 已完成 80/80，十轮累计 200/200。第七至第十轮的 SR 为 80%、80%、75%、75%。

[20 个 W0 失败样本的六轮 RSI](agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_w0fail20_rsi6_01/README.md) 已完成 120/120。六轮依次成功 6、6、11、12、14、15 条，最后一轮 SR 为 75%，平均 SPL 为 0.301。4 样本五轮队列已按用户要求暂停在 18/20。

[四个首轮失败案例的五轮 RSI](agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_rsi4_01/README.md)。

[Codex Sol low 局部接管与轮间经验更新，固定 20 例 × 4 轮](agent_recovery/rxr_harness_v001/run_20261210_codex_sol_low_handoff_rsi20_01/README.md)。

- [StreamVLN 同清单 RxR 配对 300 例](reproduction/streamvln_rxr/run_20261208_paired300_01/README.md)，复用 NavGPT3 的 episode 顺序和 Habitat seed。

- [NavGPT3-8B / StreamVLN RxR 配对 300 例](reproduction/navgpt3_rxr/run_20261207_paired300_01/README.md) 已按用户要求停止 NavGPT3，保留 16 条正式评分及第 17 条的部分轨迹，StreamVLN 在 GPU 6 续跑。

[Sol xhigh 完全接管 · 126 个报警 case，复用 15、补跑 111](agent_recovery/rxr_harness_v001/run_20261203_sol_xhigh_full126_01/README.md)。最终 115/126 条取得正式评分，11 条因端点并发限流（HTTP 429）技术跳过。Sol 完全接管 SR 99/115（86.09%）、平均 SPL 0.5273；配对原版 SR 44/115（38.26%）、平均 SPL 0.2986。


[RxR 全量 3669 例并行监督与逐帧位姿采集](deviation_progress/rxr30_v006/run_20261203_online_qwen3669_01/README.md)已按用户指令中止，已完成 287/3669 条；运行队列、StreamVLN 与本次 27B 服务均已退出，GPU 0、1 已释放。
[Sol xhigh 移交版 · 冻结 15 例续跑](agent_recovery/rxr_harness_v001/run_20261203_sol_handoff_remaining14_01/README.md)。

[Sol xhigh 移交控制权 · R500 单例验证](agent_recovery/rxr_harness_v001/run_20261203_sol_handoff_r500_02/README.md)。移交版 SR 1/1（100%）、平均 SPL 0.4562；配对原版 0/1（0%）、平均 SPL 0.0000。

[自建 harness · GPT-6.2 Sol xhigh · 同批 15 例并行](agent_recovery/rxr_harness_v001/run_20261203_sol_xhigh_parallel15_01/README.md)。

[Codex 与自建 harness · Astra 两档 15 例配对串行计时](agent_recovery/rxr_harness_v001/run_20261203_astra_paired_serial15_01/README.md)。

[自建 harness + Astra xhigh、low 同两例串行计时](agent_recovery/rxr_harness_v001/run_20261203_direct_astra_xhigh_low_serial2_01/README.md)。

[Codex + Astra xhigh、low 同两例串行计时](agent_recovery/rxr_harness_v001/run_20261203_codex_astra_xhigh_low_serial2_01/README.md)。

[自建 harness · GPT-6.2 Astra xhigh · 同批 20 例](agent_recovery/rxr_harness_v001/run_20261203_direct_astra_xhigh20_01/README.md)。

[自建 recovery harness · DeepSeek Flash max · 20 例并行恢复](agent_recovery/rxr_harness_v001/run_20261203_direct_deepseek_max20_01/README.md)。

[DeepSeek 三例预算终止的原轨迹补评](agent_recovery/rxr_harness_v001/run_20261203_direct_deepseek_budget_debug3_01/README.md)。

[DeepSeek、Astra xhigh 与 low 的 30 例配对恢复回放](agent_recovery/rxr_harness_v001/run_20261203_codex_astra_tool_v2_xhigh_low126_02/exports/deepseek_astra30_20261203_01/README.md)。

[Astra xhigh / low · Tool v2 重跑 02](agent_recovery/rxr_harness_v001/run_20261203_codex_astra_tool_v2_xhigh_low126_02/README.md)

[RxR 126 例 · Codex + Astra xhigh / low · Tool v2](agent_recovery/rxr_harness_v001/run_20261203_codex_astra_tool_v2_xhigh_low126_01/README.md)

[RxR 报警全集 126 例 · Codex + DeepSeek max 补跑](agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_complete126_01/README.md)

[Codex + DeepSeek max · Tool v2 随机 50 例](agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_random50_02/README.md)

[Tool v2 · DeepSeek max 五例并行计时](agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max5_01/README.md)已完成。max SR 2/5（40%）、平均 SPL 0.3690，同 seed 原版 SR 3/5（60%）、平均 SPL 0.5942。

[Tool v2 · Codex + DeepSeek 五例恢复](agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01/README.md)已完成 5/5，技术跳过 0 条。Tool v2 的 SR 为 2/5（40%）、平均 SPL 0.3858，配对原版 SR 为 3/5（60%）、平均 SPL 0.5942。

[Astra 同配置的 Codex + DeepSeek 五例重跑前检查](agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_astra_parity_01/README.md)

[Codex + DeepSeek Flash 同五例并行接管](agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_highspl5_01/README.md)

[DeepSeek recovery harness 并行五例历史高 SPL 任务](agent_recovery/rxr_harness_v001/run_20261202_deepseek_highspl5_01/README.md)

[RxR 独立 recovery harness 与 DeepSeek 单例验证](agent_recovery/rxr_harness_v001/README.md)

2026-11-27 13:48 UTC，用户取消34例双卡消融。两路调度、仿真及评审子进程已退出，保留28/102项正式评分。完整方法2/10（20%）、平均SPL 0.0778–0.0793；均匀组4/9（44.44%）、0.2226–0.2242；终点组3/9（33.33%）、0.1625。配对原版分别0/10、0/9、0/9（均0%，平均SPL 0）。C34/full、C12/uniform取消时在途，未评分；其余72项未启动。旧C33技术中断独立保留。

2026-11-27：[GPU0 C33 网络中断接续](recovery_ablation/v001/run_20261127_05_gpu0_resume_c33/README.md)，GPU1沿用04，已有正式评分保留。

2026-11-27 12:32 UTC，[34例三组双卡恢复消融](recovery_ablation/v001/run_20261127_04_dual34_astra62_240/README.md)已启动，16场景分给GPU0/1，各17例51项，新调用均为GPT-6.2 Astra medium、7892，每次恢复240个移动动作。首项完整方法与同seed原版均为SR 0/1（0%）、平均SPL 0；两消融组与各自原版暂无，已评分0条。

2026-11-27 09:55 UTC：[45例、18场景三组恢复消融run03](recovery_ablation/v001/run_20261127_03/README.md)已正常开跑并交后台：GPU0、7892、Astra medium，调度PID2329238，复用仿真1548476。首条C02/full已从F42执行真实恢复动作；按场景/case/组集中运行，同场景复位，full复用九例，均匀组匹配去重后节点数量，末端组仅一次判断。full当前SR6/9（66.67%）、平均SPL区间0.37728–0.37832，配对原版SR0/9（0%）、平均SPL0；两消融组及其原版暂无，已评分0条。进行中1条，本运行技术跳过0条；前两次零动作技术失败记录保留。按用户要求不持续人工跟踪。

2026-11-27：[Codex 全程恢复 60 条配对可视化](serial_recovery/codex_v001/exports/scored_20261127_01/README.md)已发布，地图支持拖动与滚轮缩放。当前 SR 40/60（66.67%）、平均 SPL 0.4781；同 episode / seed 2 原版 SR 32/60（53.33%）、平均 SPL 0.4256，含失败。为 08:09:59 UTC 固定快照，不是 73 条最终结果。

2026-11-27：[0208/0240 未评分 30 条续跑](serial_recovery/codex_v001/run_20261127_02_resume30/README.md)已提交后台队列 PID 2120500，复用双 GPU 已挂起模型，自动验证 JEV；按用户要求不跟踪进度。续跑前累计当前 SR 31/43（72.09%）、平均 SPL 0.4920；配对原版 SR 21/43（48.84%）、平均 SPL 0.3867。

2026-11-27：按用户要求提交 [双 GPU StreamVLN 常驻模型](../experiments/serial_recovery/codex_v001/run_20261127_01_model_hold/README.md)后台启动，GPU0/1 PID 2117878/2117879。仅挂载服务，不等待模型加载、不恢复导航；旧仿真保留。

2026-11-27 04:26 UTC：[run11 0036](serial_recovery/codex_v001/run_20261126_11_scene0036_terminal_rgbfix/README.md)25/25 完成；[run12 0208/0240](serial_recovery/codex_v001/run_20261126_12_scene0208_0240_after_terminalfix/README.md)完成 4/25、14/23 后因 JEV 余额不足 HTTP 402 退出。累计当前 SR 31/43（72.09%）、平均 SPL 0.4920；同批 seed 2 原版 21/43（48.84%）、SPL 0.3867。进行中 0、技术中断 2、未开始 28；任务服务已清理，旧保留仿真仍在。

2026-11-26 21:28 UTC：[run11 首条完整恢复并正式评分](serial_recovery/codex_v001/run_20261126_11_scene0036_terminal_rgbfix/README.md)成功，`kujiale_0036_32_4` recovery 84 步，769.057 秒、118 张 RGB。当前 SR 1/1（100%）、平均 SPL 0.5970；同 seed 原版 SR 1/1（100%）、SPL 0.8171。GPU1 已进下一条，GPU0 继续；1/25 已评分、2 进行中、22 待跑、技术跳过 0。[run12 0208/0240](serial_recovery/codex_v001/run_20261126_12_scene0208_0240_after_terminalfix/README.md)等待接续。

2026-11-26：[run11 终止 RGB 与原生评分衔接修复](serial_recovery/codex_v001/run_20261126_11_scene0036_terminal_rgbfix/README.md)启动，保留之前已完成的真实恢复动作证据但不冒充正式评分，6 项定向验证通过。[run12 后续 0208/0240](serial_recovery/codex_v001/run_20261126_12_scene0208_0240_after_terminalfix/README.md)接本轮。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26 20:37 UTC：[GPU1 恢复接口导入修复 run07](serial_recovery/codex_v001/run_20261126_07_scene0036_gpu1_bridgefix/README.md)已单独重启，run05 GPU0 继续；最终 [0208/0240 队列 run08](serial_recovery/codex_v001/run_20261126_08_scene0208_0240_high_after_bridgefix/README.md)接各路有效前置。旧运行保留故障证据，当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26：[0036 修复重跑](serial_recovery/codex_v001/run_20261126_05_scene0036_high_dual_nodefix/README.md)已重新双路启动，修复评审子进程 Node 路径丢失；3 项定向检查及实际 worker/JEV/采样器验证通过。[0208/0240 后续队列](serial_recovery/codex_v001/run_20261126_06_scene0208_0240_high_after_nodefix/README.md)接新运行。保留全部旧失败证据，当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26 20:06 UTC，[0208/0240 两场景后续队列](serial_recovery/codex_v001/run_20261126_04_scene0208_0240_high_queued/README.md)已入队，新增 25+23 条，seed 2、Codex high、恢复 180 步，排除 0128 和已被替换的 0234。0208 等待 GPU0 前置；0240 因 GPU1 前置 BrokenPipeError 阻塞。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26：[kujiale_0036 全 25 条 · 双 GPU · Codex high](serial_recovery/codex_v001/run_20261126_03_scene0036_high_dual/README.md)启动，GPU0/1 各 13/12 条、每卡模型与仿真同卡，seed 2。JEV 真实验证通过；两路处于模型初始化，交后台执行。当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26：[串行 guard1 保护](serial_recovery/codex_v001/run_20261126_02_guards/README.md)完成，最多 10 次请求，累计期限与 Codex 无进展监督，技术中断停止队列；仅 CPU 验证，未启动导航。

2026-11-26：既有双 GPU 恢复队列全部结束。[五例 120 步](inverse_rollback/codex_tools_v001/run_20261126_08_five_goal120/README.md)当前 SR 3/5（60%）、平均 SPL 0.3291，原版 0/5（0%）、SPL 0；[四例 180 步](inverse_rollback/codex_tools_v001/run_20261126_09_four_goal180/README.md)当前 SR 3/4（75%）、平均 SPL 范围 0.4375–0.4399，原版 0/4（0%）、SPL 0。两台仿真继续保留。

2026-11-26：[Codex 在线串行接管 v001](serial_recovery/codex_v001/README.md)已实现并完成 CPU 定向验证；STOP 等待最后一段评审，偏航后 GPT 接管至终点，180 步预算。尚未启动本版导航实验，当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26，[C19、C21、C22、C30 接管至终点 · 180 步](inverse_rollback/codex_tools_v001/run_20261126_09_four_goal180/README.md)追加至既有双 GPU 队列，保留逐步 RGB 和计时。当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26，[五例接管至原始导航终点 · 双 GPU · 120 步](inverse_rollback/codex_tools_v001/run_20261126_08_five_goal120/README.md)已双进程启动，记录第一人称 RGB、计时及同 seed 原版配对评分。当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26，[120 步回退与支路恢复五例可视化](http://134.175.18.101/vln/c11_codex_region60_f57_f45_web_20261126_01/index.html)已发布，同一网页可切换原 60 步回放。

2026-11-26，[五例回退并进入正确支路 · 120 步](inverse_rollback/codex_tools_v001/run_20261126_07_five_branch120/README.md)已结束，整批用时 33 分 40 秒。4 例声明已进入所选支路，C23 在 56 步触发物理终止。C43、C20 报告使用更早回退点。保留 315 张第一人称 RGB 及 C20 仿真停点。

2026-11-26，[五例回退回放](http://134.175.18.101/vln/c11_codex_region60_f57_f45_web_20261126_01/index.html)已更新，新增 C43、C23、C20，可切换逐步第一人称图像与物理回退轨迹。

2026-11-26，[C17、C43、C23、C20 四例回退与计时](inverse_rollback/codex_tools_v001/run_20261126_06_four_region60/README.md)已完成。四例均在 60 步内主动声明到达，分别使用 55、32、47、5 步，逐帧第一人称 RGB 与分例耗时已保存。最终仿真保留在 C20 停点。

2026-11-26，[C11 英文区域回退 · 60 步上限](inverse_rollback/codex_tools_v001/run_20261126_05_c11_region60/README.md)已结束。从 F57 起步，模型在 31 步后声明到达，终点距 F45 水平位置 1.060 米，仿真保留在现场 F88。

2026-11-26，[C11 Codex 实走回退回放](http://134.175.18.101/vln/c11_codex_return_f57_f45_web_20261126_01/index.html)已发布。[运行与导出记录](inverse_rollback/exports/c11_branch_return_20261126_01/README.md)。控制客户端已退出，H1 保留在 F112，截断点距目标 0.537 米。

2026-11-26，常驻 H1 已切至 [kujiale_0128_fix_20_0 第 58 张观测（F57）](inverse_rollback/pose_hold/run_20261126_03_f57/README.md)，原进程 3122551 等待动作。

2026-11-26，[常驻 H1 已摆到数据集 F65](inverse_rollback/pose_hold/run_20261126_02_f65/README.md)。kujiale_0036_0_0，seed 2，原进程 3122551 等待动作。

[电视前导航回放 · 占据地图与逐调用第一视角](http://134.175.18.101/vln/codex_tv_f38_h1_20261126_01/index.html) · [导出记录](inverse_rollback/exports/codex_tv_20261126_01/README.md)

2026-11-26 [Codex 从 F38 自主走到电视柜前](inverse_rollback/codex_tools_v001/run_20261126_03_tv/README.md)已完成。机身中心距柜子正面 1.13 米，朝向偏差 3.42°，27 个动作由 11 次模型响应发出。当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26 [Codex 在三个位置执行连续动作](inverse_rollback/codex_tools_v001/run_20261126_02_multisite/README.md)已完成。12 次前进、2 次转向、6 次观察，20 张前视图逐张核对通过。已恢复常驻 F38。当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-26 [Codex 直接操作常驻 VLNVerse H1](inverse_rollback/codex_tools_v001/run_20261126_01_f38/README.md)，kujiale_0036_0_0 F38 单步实测通过。两个观察各 0 tick，前进 50 tick，水平位移 2.23 厘米。原进程已恢复 F38，工具持续可用。

2026-11-26 [H1 第 38 步常驻摆位](inverse_rollback/pose_hold/run_20261126_01/README.md)，kujiale_0036_0_0，供后续回退实验使用。实际状态见运行记录。

2026-11-26 [Terra xhigh 43 例 · 7892](deviation_progress/codex_memory_v002/run_20261126_02_terra_xhigh43_7892/README.md) 依用户指令停止剩余评审和自动重试，完成 39/43，取消 C02, C15, C31, C39。 [Astra / Terra 双模型回放](http://134.175.18.101/vln/codex_deviation_v002_terminal4_map_layers_web_20261125_01/index.html)。

2026-11-26 [Terra xhigh 43 例离线评审](deviation_progress/codex_memory_v002/run_20261126_01_terra_xhigh43/README.md) 已按用户要求停止，完成 0/43。

[50 例原生仿真与 Codex 旁路](deviation_progress/codex_memory_v002/run_20261125_10_live50/README.md) 仿真 50/50 已评分，依用户指令已停止剩余评审和重试。

2026-11-25 [34 个未跑 case 六帧补图评审](deviation_progress/codex_memory_v002/run_20261125_09_gap6_remaining34/README.md)已完成 34/34，31 例报警，1 例到终点未报警，2 例仅终止初始化。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [八例六帧间隔偏航重跑](deviation_progress/codex_memory_v002/run_20261125_08_gap6_eight/README.md)已完成 8/8，7 例报警（4 例在终止段），C40 仅初始化，累计补图 30 张。JEV v002 active、原 v002 英文偏航规则、8 进程。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [C35 英文标志物提示词 v003](deviation_progress/codex_memory_v003/run_20261125_01_c35_landmarks4/README.md)按两段各补四张完成，两段均未报警。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [C35 两段条件补图评审](deviation_progress/codex_memory_v002/run_20261125_07_c35_conditional/README.md)完成。第一段仅四图组报警，另四支均在终止段补五图后仍未报警。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [C27 补图五档计时复测](deviation_progress/codex_memory_v002/run_20261125_06_c27_frames3to7_repeat/README.md)完成。五档均报警，单次均耗 68.91 秒，上轮 100.78 秒。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [C27 补 3–7 张图对照](deviation_progress/codex_memory_v002/run_20261125_05_c27_frames3to7/README.md)完成。五支均报警。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [C27 终止段双分支对照](deviation_progress/codex_memory_v002/run_20261125_04_c27_interval7/README.md)完成。原输入未报警（84.972 秒），补七张中间图后报警（81.580 秒）。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [C01 S04 单候选复判](deviation_progress/codex_memory_v002/run_20261125_03_c01_s04/README.md)完成。增加视野受限时的资格指引后，S04 从排除改为保留。仅一轮。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [Codex 终止节点评审随机追加五例](deviation_progress/codex_memory_v002/run_20261125_02_random5/README.md)已完成 5/5。C42 在终止段、C19 在终止前判定偏航。JEV v002 active，Astra 常规档，4 进程。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。 [九例合并回放](http://134.175.18.101/vln/codex_deviation_v002_terminal4_map_layers_web_20261125_01/index.html)已更新。

2026-11-25 [Codex 终止节点评审四例](deviation_progress/codex_memory_v002/run_20261125_01_terminal4/README.md)完成并[发布](http://134.175.18.101/vln/codex_deviation_v002_terminal4_map_layers_web_20261125_01/index.html)。四例均报警，其中三例在 END 首次报警。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [Codex 同会话偏航识别三例](deviation_progress/codex_memory_v001/run_20261125_01/README.md)完成，14 轮偏航评审均只发文本。C05 在 F26→F46 报警，C25、C09 未报警。当前版及配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

**JEV 采样版本**　v001 原版（当前默认） · v003 覆盖优先（候选） · v002 精简（候选）。[版本记录与验证指标](../docs/STATUS.md#jev-sampling-selection)

2026-11-25，[早期 48 条 Crossing 错选轨迹三版采样](crossing_checkpoint/online_sampling_v003/run_20261125_01_early48/README.md)已完成缓存阶段 33 条，余 15 条缺 1,500 个 JEV 分数。按历史错选帧 ±3 步，v001 命中 20/33、v003 coverage 命中 16/33、v002 active 命中 17/33。当前版和配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，[JEV 采样 v003](crossing_checkpoint/online_sampling_v003/run_20261124_01/README.md)完成。复用 22 条留出轨迹，60% 目标档采纳 28/45（62.22%），覆盖 28/51；严格档 13/19（68.42%），覆盖 13/51。四档均已保留。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，[JEV 三种流式采样规则](crossing_checkpoint/online_sampling_v002/run_20261124_02_tradeoffs/README.md)完成。排除指定 11 例，随机 20 例设计、22 例验证，±3 步一对一匹配。验证集原版 51/174，保守版 51/171，均衡版 50/135，精简版 48/114；共 51 个 Astra 参考点。当前版及配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

GPT-6 Astra 常规档 v006.1 完成 53 例。494 个原始候选保留 146 个，排除 161 个不合格候选与 187 个重复候选。候选调用均值 94.19 秒。当前版及配对原版的 SR、平均 SPL 均暂无，已评分 0 条。[完整回放](http://134.175.18.101/vln/astra_standard_v006_1_all53_web_20261124_01/index.html)。

GPT-6 Astra 常规档 v006.1 全 53 例评审已启动。C01/C11 复用，其余 51 例（482 个原始候选）最多 20 路并发，含 C32。记录 codex_dedup_v006_1/run_20261124_04_astra_standard_all53。当前版及配对原版的 SR、平均 SPL 均暂无，已评分 0 条。

C32 v006.1 双 Fast 计时完成。GPT-6 Astra 整例 304.07 秒（初始化 37.29 秒，候选均值 32.60 秒），GPT-6.1 Terra 整例 288.79 秒（初始化 35.59 秒，候选均值 30.81 秒）。Terra 本次总耗时少 15.27 秒（5.02%）。Astra 保留 S02/S03/S05/S08，Terra 保留 S02/S08。当前版及配对原版的 SR、平均 SPL 均暂无，已评分 0 条。

GPT-6.1 Terra Fast v006.1 九例全部完成，77 个原始候选保留 21 个，排除 26 个不合格候选、30 个重复候选，0 格式错误。Terra v006 同批保留 18 个。九路并行 9 分 16 秒，候选调用均值 32.85 秒。当前版及配对原版的 SR、平均 SPL 均暂无，已评分 0 条。[九例双语对照](http://134.175.18.101/vln/terra_fast_v006_1_selected9_web_20261124_01/index.html)。

GPT-6 Astra v006.1 已完成 C01/C11 的 12 次候选判断。C01 保留 S05；C11 保留 S04、S07。v006 同批分别保留 0 个、S07。两路并行 18 分 30 秒，0 格式错误。当前版及配对原版的 SR、平均 SPL 均暂无，已评分 0 条。[双语回放](http://134.175.18.101/vln/astra_v006_1_c01_c11_web_20261124_01/index.html)。

GPT-6 Astra v006 九例已完成，77 个原始候选保留 24 个，23 个不具备回退点资格，30 个因重复被替换。同批 Terra Fast 保留 18 个。当前版及配对原版的 SR、平均 SPL 均暂无，已评分 0 条。[九例对照网页](http://134.175.18.101/vln/astra_terra_v006_selected9_web_20261124_01/index.html)。

Terra Fast v006 九例全部完成，77 个原始候选保留 18 个，删除 59 个。新跑七例 54 次候选调用平均 27.04 秒，七路并行共 489.4 秒；九例全部候选平均 28.05 秒。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

v006 Terra Fast 两例全部完成，23 次候选调用平均 30.43 秒，中位数 29.21 秒，初始化平均 35.66 秒，两例并行共 508.01 秒。所有请求均带 priority。与上一轮 Astra 对照见 codex_dedup_v006/run_20261124_02_terra_fast/timing.json。当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24 12:54 UTC，v006 两例均完成。23 个原始候选保留 4 个，12 次重复替换，7 个不符合资格，0 格式错误。C04 保留 S13，S12 与 S13 均为 eligible/same；C32 保留 S02、S05、S08。两例最终节点与 v005 一致。当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，C04/C32 已启动 v006 二元回退点判断，两路并行。记录 codex_dedup_v006/run_20261124_01。当前版与配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24 12:28 UTC，v005 两例完成，23 个原始候选保留 4 个。C04（15→1）保留 S13，S12 资格合格并替换 S11，随后资格不确定的 S13 判为同一处并替换 S12。C32（8→3）保留 S02、S05、S08，S06 判为新决策，最终由 S08 代表。16 次重复替换，3 个不合格，8 次资格或关系不确定，0 格式错误，无失败 case。当前版和配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，C04/C32 回退点去重 v005 已启动，两例并行，资格不确定亦参与比较，相同则以后一个替换前一个。实验记录 codex_dedup_v005/run_20261124_01。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24 11:53 UTC，局部路线选择 prompt v004 的 C04/C32 两例全部完成，23 原始候选保留 7、删除 16，4 次不确定、0 格式错误、0 调用失败。C04 保留 S04/S05/S06/S07，S12 仍重复；C32 保留 S01/S03/S06，S06 已作为新的下游决策保留。可视化待导出。记录 codex_dedup_v004/run_20261124_01。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，按用户授权启动局部路线选择 prompt v004 的 C04/C32 两路并行重跑，共 23 原始候选，gpt-6-astra / medium，代理 127.0.0.1:17982，两例新会话均已进入初始化调用。记录 codex_dedup_v004/run_20261124_01，旧结果保留。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24 10:57 UTC，Codex 会话历史九例全部完成并[发布可视化](http://134.175.18.101/vln/codex_memory_selected9_web_20261124_01/index.html)。77 原始候选→24 有效节点，删除 53（不符合定义 21、重复 32），4 次不确定保留，最终格式错误 0。同九例旧 Astra 保留 47、Qwen 保留 54；DeepSeek 仅覆盖 C04/C34。双语、模型勾选、图像及进度条检查通过，远端哈希与 HTTP 200 通过。最终汇总 selected9_20261124_01，未启动新导航。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，用户将本次 Codex 代理指定为 127.0.0.1:17982。C05、C11、C19、C32、C34 已完成并复用，C04、C17 各保留 9 条判断，从原会话 S10 接续，记录为 codex_dedup_v003/run_20261124_07_proxy17982。加上已导出的 C01、C03，共 7/9 例完成。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，按用户要求后四例 C17、C19、C32、C34 已在 codex_dedup_v003/run_20261124_06_parallel4 立即四路启动，与 run_20261124_05_restart7 的 C04、C05、C11 合计七路。旧队列四例已登记移交占位，防止重复调用，进度按两轮实际归属汇合。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，C01、C03 新版回退点筛选对照已[发布](http://134.175.18.101/vln/codex_memory_c01_c03_web_20261124_01/index.html)，11 原始候选，新版保留 3、旧 Astra 保留 6、Qwen 保留 8。其余七例按用户要求在 codex_dedup_v003/run_20261124_05_restart7 以 3 路重启，旧记录保留。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-24，[Codex 会话历史九例](crossing_checkpoint/codex_dedup_v003/run_20261124_01/README.md)初始 9 路出现服务超时及 429，现由 run_20261124_03_retry2 的 2 路与 run_20261124_04_c11 的 1 路接续，共 77 原始候选。09:38 UTC 已完成 9 条候选评审、0/9 完整 case。英文初始化、历史图像引用和资格判断已接通，导出待结果齐全。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-23，[GPT-6 Astra 全 53 条三帧去重](crossing_checkpoint/codex_dedup_v002/run_20261123_03_all53/README.md)已完成：复用10条、剩余43条一次性并行，合计53条、494原始候选→308有效节点，338次比较、26不确定、0格式/调用错误。Qwen同批保留376；[全集对照页面](http://134.175.18.101/vln/codex_astra_three_frame_route53_compare_web_20261123_01/index.html)已发布，支持各模型独立去重勾选及中英文原答。当前版及配对原版SR、平均SPL均暂无，已评分0条。

2026-11-23 22:45 UTC，[GPT-6 Astra 三帧去重](crossing_checkpoint/codex_dedup_v002/run_20261123_02/README.md)十路完成 10/10，89 原始候选→57有效节点，63 次比较、4 uncertain、0 格式/调用错误；耗时约 8 分 59 秒。四版本[对照页](http://134.175.18.101/vln/codex_astra_three_frame_route10_compare_web_20261123_01/index.html)已发布，三帧为默认独立选项，保留旧五帧（56）、Qwen（63）和 DeepSeek（仅 C04/C08）；双语、证据帧、勾选和 929 文件远端哈希及 HTTP 200 通过。当前版与配对原版 SR/平均 SPL 均暂无，已评分 0 条。

2026-11-23，[GPT-6.2 Astra 三帧去重](crossing_checkpoint/codex_dedup_v002/run_20261123_01/README.md)十路首轮均被当前 Codex 登录返回 HTTP 400 / model_not_found，完成 0/10、技术失败 10 例；等待可用模型配置。三帧接口及网页新增选项代码已准备，尚未发布新版结果。当前版与配对原版 SR/平均 SPL 均暂无，已评分 0 条。

2026-11-23 22:05 UTC，[Codex 十条三模型去重对照](crossing_checkpoint/codex_dedup_v001/run_20261123_02/exports/compare_20261123_03/README.md)已[发布](http://134.175.18.101/vln/codex_astra_route10_dedup_compare_web_20261123_03/index.html)。GPT-6 Astra 89→56，Qwen 89→63，DeepSeek 仅 C04/C08 共 26→9。支持独立去重勾选、并集组合、原始候选、双语原答及离线包；929 文件远端哈希与 HTTP 200 通过。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-23 21:47 UTC，[VLNVerse C01–C10 Codex 去重](crossing_checkpoint/codex_dedup_v001/run_20261123_02/README.md)十条全部完成。89 原始候选→56 有效节点，删除 33 个；63 次比较，4 uncertain、0 格式错误、0 调用失败。用户已授权按旧模板导出可勾选模型的去重对照。当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-23 21:27 UTC，[Codex / GPT-6 Astra 候选去重接口](crossing_checkpoint/codex_dedup_v001/run_20261123_01/README.md)完成：7 项局部检查通过；复用 RxR episode 837 前三个原始候选，两次真实调用均合法返回，确认 exec/resume 同会话，均判 different，保留三个有效节点。每任务/每轮历史已归档。仅接口连通验证，无导航运行；当前版及配对原版 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-23 19:53 UTC，[RxR30 Qwen两轮实验](deviation_progress/rxr30_v006/run_20261123_02_startup_timeout/README.md)全部完成。去重30/30，517有效节点＋30终止节点；偏航30/30，18条报警、12条未报警，共349轮、22轮格式错误。总用时9小时34分钟（含加载）；服务已退出，GPU3占用已释放。报警数量不是准确率，现有Qwen网站仍为首4条偏航快照。当前版及配对原版SR、平均SPL均暂无，已评分0条。

2026-11-23 18:16 UTC，[RxR30 DeepSeek 完整双语回放](http://134.175.18.101/vln/rxr30_deepseek_full_web_20261123_01/index.html)已发布，覆盖30/30条、295有效节点＋30终止节点、656次去重和137轮偏航评审。23条模型报警的实际区间轨迹可独立勾选染红；7轮无效回答单列。202进程完成展示翻译，浏览器检查及2225个远端文件哈希通过。当前版及配对原版SR、平均SPL均暂无，已评分0条。 [导出记录](deviation_progress/rxr30_v006/run_20261123_03_mistral30/exports/full_20261123_01/README.md)

2026-11-23 17:42 UTC，[RxR30 Mistral DeepSeek两轮并发](deviation_progress/rxr30_v006/run_20261123_03_mistral30/README.md)全部完成，用时约47分钟。去重725原始候选→295有效节点（另加30终止节点），656次比较0格式错误；偏航30/30，共137轮，23条模型报警、7条未报警、7轮格式错误。报警比例非准确率。主管与工作进程已退出。当前版及配对原版SR/平均SPL均暂无，已评分0条。

2026-11-23 [C21 七图回退、独立到达判断](inverse_rollback/vlm_action_v001/run_20261123_08_restore_c21/README.md)已完成，seed 2。新版用尽物理步数，终点距 A 3.999 米，新版与同例原版局部回退均为 0/1。

2026-11-23 16:55 UTC，[RxR30 Mistral DeepSeek两轮并发](deviation_progress/rxr30_v006/run_20261123_03_mistral30/README.md)已启动，主管2081596、30个工作进程。复用JEV的725原始候选，用deepseek-v4-1-flash-1017/high重新去重；全部完成冻结本次节点后，再并发运行v006偏航识别。首个真实调用HTTP 200且校验通过，已复用；30例均进入任务后交后台。当前版及配对原版SR/平均SPL均暂无，已评分0条。

2026-11-23 [按 A 的选路位置判断退出 · DeepSeek 四例回退](inverse_rollback/vlm_action_v001/run_20261123_06_choice_position4/README.md)已完成，四例复用历史去程描述。局部回退新版和旧版均为 0/4。保留的 C34 仿真已释放。

2026-11-23 [RxR30 有效节点及已完成偏航网页](deviation_progress/rxr30_v006/run_20261123_02_startup_timeout/exports/deviation_snapshot_20261123_02/README.md)已[发布](http://134.175.18.101/vln/rxr30_deviation_snapshot_web_20261123_02/index.html)。冻结15:20 UTC结果：去重30/30（517有效节点＋30终止节点），偏航4/30（51轮、2条有效报警、7轮格式错误）。独立勾选可将模型报警A→B实际轨迹染红，保留完整双语偏航原答。当前版及配对原版SR/平均SPL均暂无，已评分0条。

2026-11-23 [RxR30 去重阶段首次快照](deviation_progress/rxr30_v006/run_20261123_02_startup_timeout/exports/snapshot4_20261123_01/README.md)已发布，固定首4条完成结果，显示有效节点、JEV曲线、134次去重评审及完整双语原答。原始30条回放保留，偏航阶段标记未开始。无新导航评分，当前版及配对原版均暂无，已评分0条。

2026-11-23 10:19 UTC [RxR30 Qwen GPU3 部署超时接续](deviation_progress/rxr30_v006/run_20261123_02_startup_timeout/README.md)已启动。旧运行45分钟启动超时，旧日志保留；新运行等待上限120分钟、直接复用全部JEV结果，当前加载模型，去重及偏航均0/30。无新导航评分，当前版和配对原版均暂无，已评分0条。

2026-11-23 [R2R / RxR 各类失败占比](crossing_analysis/r2r_rxr_failure_types/run_20261123_01/README.md)完成，94 / 165 条失败按八类汇总，原错路合计 67 / 80 条保持不变。当前版与原版均为同次复现，R2R SR 均为 123/217（56.68%）、平均 SPL 0.4933；RxR SR 均为 224/389（57.58%）、平均 SPL 0.4915。

2026-11-23 [R2R 已完成 217 条的离线失败归因](crossing_analysis/r2r_seed2_400/run_20261123_02_partial217/README.md)完成。明确走错支路 67/94 条失败（71.28%），占全部已评分 30.88%；当前版与原版 SR 均为 123/217（56.68%），平均 SPL 均为 0.4933，技术异常 0 条。

2026-11-23 [R2R400 暂停](reproduction/streamvln_r2r/run_20261123_01/README.md)，保留 217 条正式结果，GPU3 调给 [RxR30 两轮离线实验](deviation_progress/rxr30_v006/run_20261123_01/README.md)的本地 Qwen27B。

2026-11-23 [RxR 30 条离线回退点与偏航识别](deviation_progress/rxr30_v006/run_20261123_01/README.md)，复用 VLNVerse 的 JEV v004、v001 采样与去重和 Qwen v006。

2026-11-23 [RxR-CE 明确错选支路随机 30 例回放](crossing_analysis/rxr_seed2_400/run_20261123_01/exports/random30_20261123_01/README.md)已发布，含抽样清单、逐帧轨迹、RGB 与双语归因。

2026-11-23 [R2R-CE 原版 StreamVLN 400 条](reproduction/streamvln_r2r/run_20261123_01/README.md)，val_unseen 分层抽样，逐动作采集 RGB、位姿和评分。

2026-11-23 [RxR-CE 400 条逐例 Crossing 归因](crossing_analysis/rxr_seed2_400/run_20261123_01/README.md)已完成。80/165 条有效失败有明确错选支路证据（48.48%），其中正常 STOP 74 条。

2026-11-23 [DeepSeek H1 回退全 22 例](inverse_rollback/vlm_action_v001/run_20261123_05_finish22/README.md)已完成，位置达标 2/22，平均终点误差 2.403 米。[带独立路线图层和线宽的地图与 RGB 回放](inverse_rollback/exports/deepseek_h1_22_20261123_01/README.md)

2026-11-23 [DeepSeek 实走回退追加十例](inverse_rollback/vlm_action_v001/run_20261123_04_deepseek10/README.md)按原清单顺序从 C12 开始，沿用首批三例的完整回退协议。

2026-11-23 [DeepSeek 三例实走回退](inverse_rollback/vlm_action_v001/run_20261123_03_deepseek3/README.md)已完成。C03、C05、C07 依次在距 A 0.318、4.541、1.940 米时自行退出，位置达标 1/3。

2026-11-23 [VLNVerse H1 的 VLM 动作回退样本集](inverse_rollback/vlm_action_v001/run_20261123_02/README.md)已构建，22 个原始报警案例共 538 个去程动作与 154 张前视图。每例包含 A、B 两端和 5 张中间图。

2026-11-23 [StreamVLN 原版 RxR-CE 400 条](reproduction/streamvln_rxr/run_20261123_01/README.md)，11 个场景按比例抽样，逐动作保存原始前视 RGB、动作与位姿。状态与评分见批次记录。

2026-11-22 [RxR-CE 五场景随机点对往返](inverse_rollback/rxr_ce_v001/run_20261122_01_rgb20/README.md)完成 20/20，掉头、倒走均全部达标，共采集 2,823 张第一人称 RGB。

2026-11-22 [H1 倒走回退及 RGB 采集](inverse_rollback/v002/run_20261122_01_backward_rgb22/README.md)完成 22/22，倒走 0/22、直接 reset 22/22 达标。

2026-11-22 [H1 回退及 RGB 采集 · 原始报警距离 ≥1.5 米的 22 组](inverse_rollback/v001/run_20261122_03_rgb22/README.md)完成 22/22，掉头 2/22、直接 reset 22/22 达标。

2026-11-22 [203 条报警立即回退与主任务 STOP 前评审](serial_recovery/v002/run_20261122_01_scene203_stop_review/README.md)已准备，启动器等待 EasyJEV 认证。新版和同批原版均为暂无，已评分 0 条。上一运行保留 53 条评分和 8 条技术跳过。

2026-11-22 [原版成功、当前失败的配对回放](serial_recovery/v002/run_20261121_06_scene203/exports/paired_losses_20261122_01/README.md)已发布，从 47 条正式评分中筛出 6 条。全批当前版 SR 15/47（31.91%）、平均 SPL 0.2634，原版 SR 17/47（36.17%）、平均 SPL 0.2976。

2026-11-22 [41 条配对回放新增回退跳转及地图缩放](serial_recovery/v002/run_20261121_06_scene203/exports/event_diagnosis_20261122_02/README.md)已发布。每次实际回退可一键定位，完整底图支持缩放和平移。快照成绩为当前版 SR 15/41（36.59%）、平均 SPL 0.3019，同批原版 SR 17/41（41.46%）、平均 SPL 0.3411。

2026-11-22 [41 条配对任务的偏航与回退事件回放](serial_recovery/v002/run_20261121_06_scene203/exports/event_diagnosis_20261122_01/README.md)已发布。当前版 SR 15/41（36.59%）、平均 SPL 0.3019；同批原版 SR 17/41（41.46%）、平均 SPL 0.3411。7 条技术跳过。可定位 51 次报警、29 次两阶段选路和 18 次实际回退，查看识别支路、选择及实走结果。

2026-11-22 [37 条配对任务的逐次模型原答](serial_recovery/v002/run_20261121_06_scene203/exports/paired_snapshot_20261122_060956_recovery/README.md)已发布，含两阶段候选支路、完整纠错指令及回退后的实际动作。

2026-11-22 [37 条配对回放地图图层版](serial_recovery/v002/run_20261121_06_scene203/exports/paired_snapshot_20261122_060956_map02/README.md)已发布。

2026-11-22 [在线恢复 37 条配对回放](serial_recovery/v002/run_20261121_06_scene203/exports/paired_snapshot_20261122_060956/README.md)已发布，含双语网页和完整离线下载。

2026-11-21 [在线恢复与原版配对 · 八个完整场景 203 条](serial_recovery/v002/run_20261121_06_scene203/README.md)已启动。原版逐条成绩齐全。

2026-11-21 [四个完整场景的 98 条配对评测](serial_recovery/v002/run_20261121_05_scene98/README.md)已准备。原版 seed 2 对照齐全，在线恢复批次尚未启动。

2026-11-21 [C13 在线恢复闭环已通过](serial_recovery/v002/run_20261121_03/README.md)。自然报警、实际回退、40 个局部动作、策略记忆恢复及交还后 157 个原任务动作均已记录。任务最终卡住，正式 SR 0、NE 9.7192 米。本轮资源已释放，备用任务未启动。

2026-11-21 [在线恢复 v002 C01](serial_recovery/v002/run_20261121_02/README.md)已完成，66 动作，非终止报警 1 次，两次 Recovery 后因支路选择无效未接管。正式 SR 0、NE 3.6499 米。[C13 单条补验](serial_recovery/v002/run_20261121_03/README.md)已完成。

2026-11-21 [Recovery 两阶段同模型对照 · v006 全部 47 例](agent_recovery/branch_instruction_v001/run_20261121_02_paired47/README.md)完成。Qwen 两阶段生成 43 条指令，DeepSeek 两阶段生成 45 条；各 47 份有效回答。[双语对照回放](http://134.175.18.101/vln/recovery_instruction_v001_paired47_web_20261121_01/index.html)已发布。

2026-11-21 [Recovery 第二次调用 v001 · DeepSeek 十例](agent_recovery/branch_instruction_v001/run_20261121_01/README.md)完成。十例各输出一条替代支路和一句 8–12 词的英文局部指令，全部排除第一次匹配的已走支路。仅做离线指令生成。[双语回放](http://134.175.18.101/vln/recovery_instruction_v001_deepseek10_web_20261121_02/index.html)已发布。

2026-11-21 [DeepSeek v1 全部 47 例](agent_recovery/branch_review_v001/run_20261121_04_deepseek47/README.md)完成，45 例并行新跑、2 例复用，47 份原答格式有效，共 111 条支路。[统一对照网页](http://134.175.18.101/vln/recovery_branch_models_v006_47_web_20261121_02/index.html)已发布，支持勾选模型，回放标记仅取 v006 有效节点。

2026-11-21 [Recovery v1.1 两例试跑](agent_recovery/branch_review_v001.1/run_20261121_01/README.md)完成。逐视图候选和跨视图分组可追溯；Qwen 在 C50、C07 均合并了右视图候选，未保留独立右支路。GPU3 原服务已回到待用状态。

2026-11-21 [DeepSeek 两例并行复核](agent_recovery/branch_review_v001/run_20261121_03_deepseek2/README.md)完成。v006 C50、C07 复用原七图和 Prompt，两例均返回格式有效的结果，且均列出右前方支路。

2026-11-21 10:43 UTC，[v006 全部回退节点的第一次调用](agent_recovery/branch_review_v001/run_20261121_02_all47/README.md)完成。已处理 47/47 个回退节点，其中新增 37 例、复用 10 例。格式有效 47 例，共列出 101 条支路，匹配到此前所走支路 47 例、模型回答不确定 0 例。

2026-11-21 09:20 UTC，[Recovery 第一次调用 v001 十例](agent_recovery/branch_review_v001/run_20261121_01/README.md)完成：按用户指定使用 v006 的 C42、C46、C49、C50、C07、C05、C09、C10、C20、C21，GPU3 Qwen27B，每例固定七图且不输入任务指令。10/10 格式有效，模型共列 24 条支路、10 次 identified；无准确率评分。没有第二次指令调用或导航，GPU3 模型按要求继续保留。[双语可视化已发布](http://134.175.18.101/vln/recovery_branch_review_v001_ten_web_20261121_02/index.html)，支路清单、此前所走支路与七图证据醒目展示，附完整离线包。

2026-11-21 [GPU3 Qwen27B 待用服务](agent_route_choice/services/qwen27b_gpu3_20261121_01/README.md)按用户要求启动，主管及模型服务进程存活，确认后交后台；无就绪探针、无实验请求。

2026-11-21 [Recovery 第一次调用 v001](agent_recovery/branch_review_v001/README.md)：七图固定输入、当前直接支路与已走支路联合识别；已保存中英文 Prompt、输入协议与输出 Schema，仅为草稿，无模型或导航运行。

2026-11-21 [v006 多视角页面的 ±70° 选项](deviation_progress/v006/exports/node_multiview70_20261121_01/README.md)已更新原网址，接入376节点的1128张补采图，附157.9 MB离线包。

2026-11-21 06:04 UTC，[v006 节点三向补采](multiview_capture/v006_pose70/run_20261121_01/README.md)完成，已保存 376 个节点的 1,128 张观测，GPU 3 已释放。

2026-11-21 04:48 UTC，[v006 去重节点三向观测补采](multiview_capture/v006_pose70/run_20261121_01/README.md)已在 GPU 3 启动。按 376 个保留节点的实测相机位姿重新渲染 +70°／0°／−70°，共预计 1,128 张，进度见运行记录。

2026-11-21 04:41 UTC，用户要求的 [GPU3 Qwen 服务释放](agent_route_choice/services/qwen27b_gpu3_20261120_01/README.md)已完成。服务及子进程均退出，GPU3 显存释放，模型权重和全部实验结果保留，不自动恢复常驻服务。

2026-11-21 04:37 UTC 核对，[v6 / v6.1 双版本离线评审](deviation_progress/v006.1/paired53_20261120_01/resume_20261121_01/README.md)已全部完成。v6.1 于 04:00 UTC 完成 53/53，236 轮，45 条轨迹报警，2 轮格式错误。v6.1 尚未导出至对比网页。

2026-11-21 [v006 全部存档节点的180°／360°多视角](deviation_progress/v006/exports/node_multiview_20261121_01/README.md)已发布。沿用五版本页面，覆盖376个保留节点和53个终止节点，标记47个v006回退目标；3,432张展示图、138.0 MB离线包，必要交互与发布检查通过，无新推理或导航。

2026-11-21 [Qwen v6 接入既有多版本网页](deviation_progress/v006/exports/comparison_20261121_01/README.md)已发布并更新原入口，五组共 1,131 轮原答。默认两组 v5 与 Qwen v6，最多显示三组区间，附 84.4 MB 完整精简包。无新增模型调用。

2026-11-21 01:41 UTC，[Qwen v006 全 53 条单页回放](deviation_progress/v006/exports/web_all53_20261121_01/README.md)已发布，含 253 轮原答、实际输入清单、累计进度和 78.3 MB 精简离线包。中英文、失败原答、双进度条与发布校验通过，无新增模型调用。

2026-11-21 01:12 UTC，[v6 全 53 条已完成](deviation_progress/v006.1/paired53_20261120_01/resume_20261121_01/README.md)，253 轮，47 条报警，9 轮格式错误。v6.1 已自动接续。

2026-11-21 00:56 UTC，[v6 / v6.1 GPU 3 后台接续](deviation_progress/v006.1/paired53_20261120_01/resume_20261121_01/README.md)已正常生成，PID 619682。先补 v6 的 C50–C53，再补 v6.1 的 51 条，复用所有已完成结果。

2026-11-21 [双版本后台评审状态](deviation_progress/v006.1/paired53_20261120_01/README.md)核对。v6 完成 49/53 后在 C50／S03 超时退出，v6.1 剩余 51 条尚未接续。GPU 3 Qwen 健康接口正常。

2026-11-20 17:12 UTC，[v6 / v6.1 GPU 3 后台全样本评审](deviation_progress/v006.1/paired53_20261120_01/README.md)已启动，C01 首轮通过校验。两版各复用两条，按 v6、v6.1 的顺序各补 51 条。

2026-11-20 17:00 UTC，[GPU 3 Qwen v6.1 复评 C35、C38](deviation_progress/v006.1/run_20261120_01_qwen_gpu3_c35_c38/README.md)完成。C35 在 F4→F14 报警，C38 七轮无报警。两版完整评审均可复用各自的这两条。

2026-11-20 [v6.1 错误分析与新 Prompt](deviation_progress/v006.1/README.md)已准备。[v6 / v6.1 单进程 Route53 评审](deviation_progress/v006.1/paired53_20261120_01/README.md)已核对清单，等待用户启动。

2026-11-20 [v006 Qwen 离线复评 C35、C38](deviation_progress/v006/run_20261120_01_qwen_gpu3_c35_c38/README.md)完成。C35 五轮均未报警，C38 在 F0→F5 提前报警。七轮原答全部通过校验。

2026-11-20 [v5.1 Qwen 复评 C38](deviation_progress/v005.1/run_20261120_01_qwen_gpu3_c38/README.md)完成，七轮均为 `consistent`。相较 v005，模型到 S05 仍保留走廊地标要求，在 S06 跳到了卧室阶段。

2026-11-20 [四版本对比去重显示修复](deviation_progress/v005/run_20261120_06_deepseek_official33/exports/four_versions_20261120_02/README.md)已发布到原入口。仅修复去重数据标识匹配，模型节点和原答不变；新版离线包同步提供。

2026-11-20 13:48 UTC，[v003 / v005 四模型版本同页对比](deviation_progress/v005/run_20261120_06_deepseek_official33/exports/four_versions_20261120_01/README.md)已发布到原网址，四选最多三组偏航区间，含 878 轮原答和 82.3 MB 离线包。DeepSeek v003 覆盖 29 条，其他三组各 53 条；缺失结果明确标注，未新增模型调用。

2026-11-20 13:24 UTC，[DeepSeek v005 全 53 条官方接续汇总](deviation_progress/v005/run_20261120_06_deepseek_official33/README.md)已完成，219 轮、47 条有效报警、11 轮格式错误、0 条接口失败。结果包含旧网关回答与官方新回答，来源记录保留。

2026-11-20 [DeepSeek v005 官方接口 33 并行接续](deviation_progress/v005/run_20261120_06_deepseek_official33/README.md)已正常启动：保留已完成 20 条，33 个工作进程同时处理余下样本，首批 6 轮官方回答已通过校验。保留旧网关与官方新回答的来源区别。

2026-11-20 13:05 UTC，[DeepSeek v005 15 并行接续](deviation_progress/v005/run_20261120_05_deepseek15/README.md)以 incomplete 退出：20/53 条完成，33 条因网关 524、525 或断连失败。已返回的模型结果全部保留，当前没有该批评审进程在运行。

2026-11-20 [DeepSeek v005 15 并行接续全 53 条](deviation_progress/v005/run_20261120_05_deepseek15/README.md)后台主管已启动。原 53 并行触发网关 HTTP 429，按用户新指令等待在途任务收尾后以最多 15 并行接续，保留并复用已有回答。

2026-11-20 [v005 全 53 条精简离线下载](deviation_progress/v005/run_20261120_03_remaining47/exports/compact_20261120_01/README.md)已发布，78.4 MB，保留全部帧和原答，输入图与回放共用已有 WebP 展示副本。

2026-11-20 12:20 UTC，[v005 全 53 条可视化](deviation_progress/v005/run_20261120_03_remaining47/exports/web_all53_20261120_01/README.md)已发布到原网址，含全部 272 轮原答、输入图片、累计进度和完整离线 ZIP。

2026-11-20 11:53 UTC，[v005 全 53 条离线评审](deviation_progress/v005/run_20261120_03_remaining47/README.md)已完成（复用六条、补跑 47 条），共 272 轮、40 条轨迹报警、0 次格式错误。GPU 3 模型保留；网页目前仍是 48 条阶段版。

2026-11-20 [v005 已完成 48 条样本阶段回放](deviation_progress/v005/run_20261120_03_remaining47/exports/web_partial_20261120_02/README.md)已发布到原网址，含 250 轮原答与输入图像。余下评审仍在 GPU 3 后台运行。

2026-11-20 [v005 剩余 47 条补跑](deviation_progress/v005/run_20261120_03_remaining47/README.md)已在 GPU 3 常驻 Qwen 上启动，复用已完成六条，目标汇总 53 条。

2026-11-20 [Qwen v005 六例可视化与 v004 对照](deviation_progress/v005/run_20261120_02_qwen_gpu3/exports/web_20261120_01/README.md)已发布到原网址，包含三组原答和离线下载。

2026-11-20 [v005 二分类偏航评审](deviation_progress/v005/README.md)，附中英文 Prompt 和离线接口验证。[GPU 3 常驻 Qwen 的六例评审](deviation_progress/v005/run_20261120_02_qwen_gpu3/README.md)已完成 6/6，33 轮全部通过格式校验，5 条轨迹报警。

2026-11-20 [GPU 3 Qwen27B 待用服务](agent_route_choice/services/qwen27b_gpu3_20261120_01/README.md)，用户明确要求保留，后续复用。

2026-11-20 [Qwen27B 与 DeepSeek v004 六例同页回放](deviation_progress/v004/run_20261120_01/exports/paired_web_20261120_01/README.md)。Qwen 35 轮均通过新旧校验器，原网页可在同帧切换两组原答和进度。

2026-11-20 [v004 校验兼容修复与六条原答回放](deviation_progress/v004/run_20261120_03_contract_replay/README.md)。C47 S04 的报警被采纳，共 5 条报警轨迹。

2026-11-20 [DeepSeek v004 六条逐轮回答、证据和离线下载](deviation_progress/v004/run_20261120_02_deepseek6/exports/web_20261120_01/README.md) 已发布。共 30 次模型调用，4 条轨迹出现通过校验的偏航报警。

2026-11-20 [DeepSeek v004 六进程偏航评审](deviation_progress/v004/run_20261120_02_deepseek6/README.md)，C07、C11、C19、C30、C47、C50 各一条进程内判断链。

2026-11-20 [偏航识别 v004 的离线诊断与本地六例重跑](deviation_progress/v004/run_20261120_01/README.md)。先核对 10 条轨迹的 65 轮历史请求，再以同一离线样本、节点和原生前视图在 GPU 2 运行 Qwen27B。

2026-11-18 [Qwen 全部 53 条偏航结果已同步至原网页](deviation_progress/v003/run_20261118_01_qwen27b/exports/deviation53_web_20261118_01/README.md)，C30–C53 新增 17 条红色区间，全组 36 条。

2026-11-18 [Qwen 去重回退点的分叉覆盖](deviation_progress/v003/run_20261118_01_qwen27b/analysis/branch_coverage_01/README.md)。44 次明确分叉中，22 次的标注决策区间内有保留节点，16 次原始候选未命中，6 次在去重中失去命中。

2026-11-18 [DeepSeek 与 Qwen 的 29 条偏航回放](deviation_progress/v003/run_20261118_03_deepseek29/exports/web_20261118_01/README.md)已发布，两组各自判出 28 条和 19 条偏航。

2026-11-18 [DeepSeek 对前 29 条的偏航识别](deviation_progress/v003/run_20261118_03_deepseek29/README.md)。与 Qwen 共用 210 个节点（含 29 个终止节点），每条轨迹一个进程。

2026-11-18 [Qwen 53 条回放的固定终止节点](deviation_progress/v003/run_20261118_01_qwen27b/exports/terminal53_web_20261118_01/README.md)。已核对 53 个终止帧、429 个有效节点及双滑块。

2026-11-18 [Qwen 前 28 条的偏航图层](deviation_progress/v003/run_20261118_01_qwen27b/exports/deviation28_web_20261118_01/README.md)已更新至原网址，新增 7 条红色区间。

2026-11-18 [Qwen27B 前 19 条偏航识别图上标记](deviation_progress/v003/run_20261118_01_qwen27b/exports/deviation19_web_20261118_01/README.md)已并入 53 条去重回放原网址。

2026-11-18 [Qwen27B 全部 53 条轨迹的去重回放与离线版](deviation_progress/v003/run_20261118_01_qwen27b/exports/all53_web_20261118_01/README.md)。覆盖 19 个场景，494 个候选中保留 376 个，可逐对查看 338 次比较。

2026-11-18 [Qwen27B 前 31 条去重回放](deviation_progress/v003/run_20261118_01_qwen27b/exports/first31_web_20261118_01/README.md)已按十场景模板发布。

2026-11-18 [DeepSeek 十场景节点去重网页与离线版](deviation_progress/v003/run_20261118_02_deepseek10/exports/web_20261118_01/README.md)已交付。

2026-11-18 [DeepSeek 十场景去重补齐](deviation_progress/v003/run_20261118_02_deepseek10/resume_01/README.md)。10/10 条完成去重，保留 49/93 个候选，偏航识别暂缓。

2026-11-18 [DeepSeek 十场景离线对照](deviation_progress/v003/run_20261118_02_deepseek10/README.md)，10 个并行进程评审 93 个候选节点及其去重后的偏航区间。

2026-11-18 [GPU 3 本地 Qwen27B 离线节点去重与偏航识别](deviation_progress/v003/run_20261118_01_qwen27b/README.md)，输入为 JEV 已生成的 53 条轨迹、494 个候选节点。

2026-11-18 [53 条 JEV 候选回退点在线回放](http://134.175.18.101/vln/jev_route53_sampling_v001_web_20261118_01/index.html)已发布，沿用采样回放模板，展示 494 个去重前候选。[发布记录](crossing_checkpoint/online_sampling_v001/run_20261118_01/exports/web_20261118_01/README.md)

2026-11-18 [53 条前视轨迹去重前候选点](crossing_checkpoint/online_sampling_v001/run_20261118_01/README.md)已完成。4,837 个有效评分，固定 v001 采样生成 494 个候选，逐条轨迹中位数 9 个。[本地回放](../outputs/crossing_checkpoint/online_sampling_v001/run_20261118_01/exports/front_candidates_01/index.html)已验收。

2026-11-18 05:36 UTC，[53 条选路错误离线数据集回放](offline_route_dataset/v001/run_20261118_01/exports/replay_20261118_01/README.md)已发布，支持独立路线图层、逐步多视角与事件跳转。[打开网页](http://134.175.18.101/vln/offline_route53_replay_web_20261118_01/index.html)

2026-11-18T05:17:33Z：[69条多视角失败归因与离线数据集](offline_route_dataset/v001/run_20261118_01/README.md)完成。69条失败纳入53（早期25、新28；分支核心43、方向扩展10）、排除13、不确定3。54事件/19场景/4890观测，完整多视角和位姿离线包约9.801 GiB；53条打包检查及独立哈希抽验、隔离搬迁读取通过。仅离线归因，尚未经人工复核，无导航或服务变更。

2026-11-18T04:35:22.095970+00:00：[69条多视角失败归因与离线数据集](offline_route_dataset/v001/run_20261118_01/README.md)开始。原104条采集完整性已通过；仅分析本次SR=0的69条新轨迹（早期来源34、新来源35），逐事件审阅选路错误，历史标签不直接沿用，保留模型与仿真不变。

2026-11-18T04:27:15.269416+00:00：[104条逐步多视角采集](multiview_capture/v001/run_20261117_03/README.md)后台状态`complete_services_retained`，正式评分104/104，详见记录。

2026-11-17：[450条原版合并错误分析](crossing_analysis/pooled450_v001/run_20261117_01/README.md)完成。21场景/seed2，197成功、253失败；选路/方向107、回返13、未完成/局部无效移动45、目标走过头1、无明确选路偏航跌倒12/卡住5、旧异常终止未复核46、不确定24。按既有证据映射，保存450总表、253失败明细、分类/场景/终止方式交叉表和静态图；未重跑导航。

2026-11-17T09:39:30.496666+00:00：[104条逐步多视角采集运行03](multiview_capture/v001/run_20261117_03/README.md)真实启动验证通过，已交后台继续。GPU3原模型3194667未重载，GPU2仿真2366636；前5步40张360°视图、15张180°引用及真实位姿/朝向、物理状态不变、外观恢复均通过，前2步原生前视与模型收到图像逐像素一致。后向自身遮挡修复并经图像抽查；18项CPU检查通过。交接时正式评分0/104，采集至step 26；完整终止与104条验证由后台负责，不持续人工跟踪。

2026-11-17T09:27:21.709375+00:00：[104条逐步多视角采集](multiview_capture/v001/run_20261117_02/README.md)后台状态`stopped`，正式评分0/104，详见记录。

2026-11-17T09:13:18.893749+00:00：[104条逐步多视角采集](multiview_capture/v001/run_20261117_01/README.md)后台状态`failed`，正式评分0/104，详见记录。

2026-11-17T09:04:06.500221+00:00：[104条逐步多视角采集](multiview_capture/v001/run_20261117_01/README.md)已获启动授权，正在准备；复用GPU3保留模型，逐step采集180°/360°与真实位姿，确认正常后后台运行。

2026-11-17T08:28:37.669213+00:00：[原版选错路56条对照可视化](oracle_recovery/auto_branch_v001/run_20261117_04_pair200/exports/route_choice56_20261117_01/README.md)已完成并发布：[打开网页](http://134.175.18.101/vln/oracle_route_choice56_run04_web_20261117_01/route_choice56.html)。沿用原Oracle双进度条模板，含两组真实轨迹、56张俯视图、66次纠错与四类筛选；46条有干预且成功、3条有干预失败、3条未干预成功、4条未干预失败。原版缺失RGB明确标注，56条双语与本地浏览器检查、远端全资源哈希及公网入口验证通过。只导出现有结果，服务未变。


2026-11-17T07:57:50.584928+00:00：[原版102条失败离线分类](oracle_recovery/auto_branch_v001/run_20261117_04_pair200/analysis/baseline_failure_20261117_01/README.md)完成：64条偏航/方向错误（56条选路、8条回返），占失败62.75%；8条原因不确定。全102条逐项证据、CSV、地图及限制已记录，未重跑导航。


2026-11-17T07:33:13.047602+00:00：[Oracle同200条两组对照04](oracle_recovery/auto_branch_v001/run_20261117_04_pair200/README.md)完成400/400；纠错SR78%（156/200），原版49%（98/200），+29个百分点，69胜11负。原生验证和离线汇总完成，模型/最后仿真保留；失败分类尚未开始。


2026-11-17T02:13:43.668942+00:00：[自动纠错25条可视化导出](oracle_recovery/auto_branch_v001/run_20261117_04_pair200/exports/auto_branch25_20261117_01/README.md)已发布：[打开回放](http://134.175.18.101/vln/oracle_auto_branch25_run04_web_20261117_01/auto_branch25.html)。沿用原Oracle双进度条模板，覆盖11场景、27次纠错，含俯视底图、25张独立地图和中英文切换；本地浏览器与远端资源哈希、公网入口验证通过。仅导出现有数据，原版对照继续后台运行。

2026-11-16T23:43:02.054517+00:00：用户将两组缩减为各约200条，后续以[缩量接续04](oracle_recovery/auto_branch_v001/run_20261117_04_pair200/README.md)为准。保留当前算法已完成结果，在200条附近原生任务评分边界结束，再运行完全相同任务的原版对照；旧400条对照队列已取消。GPU3模型继续复用，6项CPU检查及真实已完成子集封印检查通过；控制器PID 1653533，新进度见运行04的`progress.json`。旧400条配置/源码/结果全部保留，不继续跑满400条。

2026-11-16T17:06:02.348080+00:00：[400条在线分支Oracle与原版对照03](oracle_recovery/auto_branch_v001/run_20261116_03_gpu2sim_gpu3model/README.md)已确认真实导航正常，当前算法组已原生计分3/400条，4次实际纠错记忆一致性检查通过。GPU2仿真运行、GPU3原模型未重载；原版400条等待自动接续，后台汇总已启动。遵用户要求结束持续人工跟踪，最终保留服务；启动证明已保存，未宣称800条已完成。

2026-11-16 16:48 UTC：用户批准仅重启GPU2仿真，复用GPU3原模型。新[400条在线分支Oracle与原版对照03](oracle_recovery/auto_branch_v001/run_20261116_03_gpu2sim_gpu3model/README.md)已启动：主管1332457、GPU2仿真1332521、GPU3模型3194667，auto_branch400先跑，baseline400等待器1332458。算法与准备01一致，17项启动适配检查通过；当前首场景初始化，0/400，尚未确认真实导航。旧串行主管/仿真/采样按授权退出，原记录及策略状态存档保留；模型未重载。

2026-11-16：[400条/22场景在线分支Oracle准备01](oracle_recovery/auto_branch_v001/run_20261116_01/README.md)完成，等待用户验收，禁止自动开跑。baseline/auto_branch各400条；59项CPU检查、实际仿真解释器21项复验及1325源码/44几何文件冻结核验通过。无预定静态落点，导航0条；验收说明与合成A/B分支示意已保存。

2026-11-16：[400条新任务场景覆盖草案](oracle_recovery/auto_branch_v001/scene_plan_20261116_01/README.md)已保存：排除已记录StreamVLN的290条后剩535条、22场景，400条均衡覆盖全部22场景（18×18＋4×19）。历史证据1321份、解析异常0；没有启动新导航或恢复暂停任务。

2026-11-16：[自动轨迹分支锚点Oracle v001](oracle_recovery/auto_branch_v001/README.md)代码/CPU准备完成：估计实际轨迹与参考路线发生分支的位置，固定锚点后前移1.25米；52项检查通过。取代当前点投影方案，旧记录保留；没有启动新导航，400条场景覆盖草案单独登记，暂停任务保持暂停。

2026-11-16 15:04 UTC：[自动参考路线落点Oracle v001](oracle_recovery/auto_route_v001/README.md)代码准备完成：去除人工分叉点依赖，0.75米偏航触发、当前位置投影后沿路线前移1.25米；同任务原版baseline与auto_route两组。38项CPU检查、825任务路线几何、冻结/仅打印计划及环境检查通过；尚无新导航结果，正式400条未冻结，暂停任务保持暂停。

2026-11-16 14:34 UTC：按用户明确要求，运行05已暂停，保留模型/仿真/GPU状态。主管1160721、仿真1160808及采样子进程1218163均SIGSTOP/T；GPU3原模型3194667继续在线，未释放GPU2/3。本轮正式2/33、成功1/2、跳过3条；禁止自动恢复，等待用户后续指令。 [暂停记录](serial_recovery/v001/run_20261116_05_full33/README.md)。

2026-11-16 14:24 UTC：运行05正式1/33、成功0/1、跳过3条，已继续kujiale_0240_8_4，同一模型/引擎。上一条199动作中实际执行2次回退与纠错交还，两次记忆哈希及交还后运动均核验；之后因DeepSeek缺少verdict技术跳过，无正式成绩。闭环技术证据与导航成功分开统计。 [运行记录](serial_recovery/v001/run_20261116_05_full33/README.md)。

2026-11-16 14:08 UTC：运行05仍在推进，正式1/33、成功0/1、跳过2条。当前kujiale_0257_82_4由17推进至83动作，84次有效JEV、11次偏航评审完成，当前等待下一次DeepSeek响应；无新增技术失败，模型/引擎均未重启。 [运行记录](serial_recovery/v001/run_20261116_05_full33/README.md)。

2026-11-16 13:44 UTC：运行05仍在推进，正式1/33、成功0/1、跳过2条。新增JEV HTTP520失败已自动跳过，同一仿真1160808继续下一任务kujiale_0257_82_4，已17动作/17次有效JEV；实际容错继续已验证，未重启模型或引擎。 [运行记录](serial_recovery/v001/run_20261116_05_full33/README.md)。

2026-11-16 13:35 UTC：逐条容错运行05启动验证通过，新任务kujiale_0257_73_4已3动作/3次有效JEV，原生策略记忆重置通过。继承1条评分，旧失败1条已绕过待补跑，继续后31条；主管1160721/仿真1160808，GPU2仿真/GPU3原模型保留。43项CPU检查与21份实答复核通过；按用户要求停止持续人工跟踪。 [运行05](serial_recovery/v001/run_20261116_05_full33/README.md)。

2026-11-16 13:29 UTC：逐条容错运行05已启动，主管1160721、仿真1160808，GPU2空闲44675MiB通过准入，GPU3原模型3194667未重载。继承1条正式结果、1条技术失败待补跑、31条待运行，43项CPU检查及21份历史实答重验通过。当前仿真初始化，真实新任务导航验证待完成；本轮不自动补跑已跳过条目。 [记录](serial_recovery/v001/run_20261116_05_full33/README.md)。

2026-11-16 13:15 UTC检查：DeepSeek串行运行04于13:01 UTC退出，1/33完成、成功0/1、未执行回退；第二条5动作后因uncertainties返回zh/en两个列表而校验失败，HTTP200、非接口断连。GPU2本项目仿真已退出，GPU3原模型保留；本次只核验和登记，没有重启。 [运行记录](serial_recovery/v001/run_20261116_04_full33/README.md)。

2026-11-16 12:59 UTC：三组33任务Oracle可视化已齐备，复用原Oracle双进度条模板。0.75米组17/33、实际存档回退组6/33、额外前移0.5米组22/33官方成功；旧两页保留并重验HTTP200，新回退页通过33任务/25回退本地浏览器检查、6943文件远端SHA256与公网HTTP200。仅导出现有结果。 [三组网址与导出证据](oracle_recovery/distance_v001/run_20261115_06_checkpoint/exports/checkpoint_20261116_01/README.md)。

2026-11-16 12:36 UTC：[DeepSeek串行运行04](serial_recovery/v001/run_20261116_04_full33/README.md)已启动，主管1121493、仿真1121566，GPU2共享仿真/GPU3原模型3194667。38项CPU检查及11份历史实答复核通过；只包装完整双语uncertainties单项对象，原答/文字/判定不改、不重试判断。当前初始化，0/33；运行03失败记录保留。

2026-11-16 12:34 UTC：[运行03](serial_recovery/v001/run_20261116_03_full33/README.md)在11:55 UTC因DeepSeek将uncertainties写成单个双语对象而退出，0/33完成，50实际动作/50JEV，未执行回退；GPU2本次占用已释放，GPU3原模型保留。已添加仅容器包装的无损兼容，原答/文字/结论不改，38项CPU检查通过，11份真实偏航响应重验全部通过；正准备[运行04](serial_recovery/v001/run_20261116_04_full33/README.md)继续原定33任务。

2026-11-16 11:42 UTC：[DeepSeek串行33任务运行03](serial_recovery/v001/run_20261116_03_full33/README.md)启动验证通过：首条kujiale_0257_4_3已执行11个实际动作，11次JEV有效、2次DeepSeek偏航评审成功（HTTP200/完整响应），原任务记忆重置验证通过。主管1066001/仿真1066074，GPU2共享仿真、GPU3原模型3194667未重载；评分0/33，实际恢复闭环待后续。停止人工持续跟踪，后台继续全批。证据startup_verified.json。

2026-11-16 11:32 UTC：[DeepSeek串行33任务运行03](serial_recovery/v001/run_20261116_03_full33/README.md)已实际启动，仿真GPU2/PID1066074，主管1066001，原StreamVLN GPU3/PID3194667不变。用户授权容量允许时共享忙卡；启动利用率80–100%、空闲约33GiB，通过12GiB准入。36项CPU检查通过；当前场景初始化，0/33，真实API/导航启动验证待完成。Qwen计划已被用户替换，不再重启。

2026-11-16 07:56 UTC：[Qwen27B串行33任务](serial_recovery/qwen27b_v001/run_20261116_01/README.md)代码接入与35项CPU检查通过，自动队列PID917244已运行，当前等待GPU2/GPU3资源，仿真0/33。两卡新增他人Arrow任务，不抢占；首次Qwen服务预热失败已清理。资源满足后自动部署02、真实图片预检、冻结并启动33任务/34事件；原GPU3模型及旧仿真仍保留。队列状态：`outputs/serial_recovery/qwen27b_v001/queue_20261116_01/status.json`。

2026-11-16：[Qwen27B全模块串行实验](serial_recovery/qwen27b_v001/run_20261116_01/README.md)准备中：用户确认GPU2本地Qwen替换全部DeepSeek语义模块；JEV/StreamVLN保留。33任务、34历史错误事件、9场景，真实仿真重跑。GPU2服务加载中，34项CPU检查通过，尚未启动本轮导航。

2026-11-16：按用户指定复用原JEV模板，已发布[串行联调02波形/采样/去重回放](http://134.175.18.101/vln/serial_jev_template_run02_web_20261116_01/serial_jev_replay.html)。`core/jev_sampling_lab`模板、原app和冻结采样器直接复用；7个实时节点逐点核验，地图/波形显示开关及去重7→2同步、完整曲线和双语通过本地浏览器，44文件远端哈希与公网HTTP200通过。登记见[导出README](serial_recovery/v001/run_20261116_02/exports/jev_template_20261116_01/README.md)。无新模型/仿真。

2026-11-16：[串行联调02双语可视化](serial_recovery/v001/run_20261116_02/exports/replay_20261116_02/README.md)已发布：[打开回放](http://134.175.18.101/vln/serial_pipeline_v001_run02_web_20261116_01/serial_pipeline_replay.html)。40帧、53次实际请求、三类轨迹、节点去重及评审、双进度条和中英文完整内容通过本地浏览器；44个文件远端哈希及公网入口HTTP 200通过。仅导出现有结果，无新模型/仿真；本次0恢复事件的证据边界明确标注。

2026-11-16 06:48 UTC查验：[单条串行联调02](serial_recovery/v001/run_20261116_02/README.md)已于06:41 UTC完成1/1，官方成功0/1、NE 8.543米，最后动作STOP，未到目标。40次JEV、7个候选节点、6次去重后留2点；7次偏航评审为5次consistent、2次uncertain，回退/纠错/交还均0，完整恢复闭环未验证。模型3194667及引擎836845按要求保留，主管正常结束；未启动更多任务。

2026-11-16 06:28 UTC：[单条串行联调02](serial_recovery/v001/run_20261116_02/README.md)已确认在GPU3正常导航：6帧真实观测、5个原任务动作，前5次实时JEV均有效，无运行失败；正式评分0/1，完整恢复闭环尚待结果。主管836172、仿真836845、原模型3194667保留。用户再次要求正常开跑后不持续跟踪，现交由后台主管继续单条任务与最终验证，不扩大任务量。

2026-11-16：[EasyJEV新渠道验证](serial_recovery/v001/jev_easyjev_20261116_01/README.md)2/2图像请求成功；继续准备[串行联调02](serial_recovery/v001/run_20261116_02/README.md)，仅原授权单条开发样本，不自动扩大。

2026-11-16：[TypeSafe官方格式与SDK核验](serial_recovery/v001/typesafe_official_audit_20261116_01/README.md)：公开schema和图像校验通过；官方SDK文本200，两种图像封装均400。JEV通道仍阻塞，未取得新导航结果。

2026-11-16：[Cttai新端点/令牌验证](serial_recovery/v001/jev_cttai_20261116_01/README.md)：模型目录空，原生路径404，兼容路径503无JEV渠道，未取得有效图像推理结果。

2026-11-16：[原JEV脚本再次复测02](serial_recovery/v001/jev_original_retest_20261116_02/README.md)仍HTTP400，无有效结果；原请求和代码保持一致。

2026-11-16：[原成功调用脚本复测api.site](serial_recovery/v001/jev_original_retest_20261116_01/README.md)：旧脚本原样运行，历史三帧请求逐字节相同，仍HTTP400，真实闭环仍阻塞。

2026-11-16：[AnyAIGC新端点/令牌诊断](serial_recovery/v001/jev_anyaigc_20261116_01/README.md)：实际图像请求头已发出，单帧/三帧均404无可用模型渠道；目录鉴权200，但321模型无JEV，闭环验证仍阻塞。

2026-11-16：[JEV图像接口诊断](serial_recovery/v001/jev_diagnostics_20261116/README.md)：模型名符合文档，1.14/1.13文本成功但图片失败；直连/7892均相同，最小图片复现已保存。串行仿真仍阻塞，未扩大实验或使用缓存替代实时JEV。

2026-11-16 串行联调01：实际仿真0/1，初始化后scripts包名冲突导致失败；公共实现已修复，原失败源码保留。另有JEV网关图像请求400待排查，鉴权/模型目录正常；原模型保留。见[运行记录](serial_recovery/v001/run_20261116_01/README.md)。

2026-11-16：[串行单目恢复v001首条联调](serial_recovery/v001/run_20261116_01/README.md)代码与10项CPU测试通过，准备在GPU3复用保留StreamVLN，串行执行JEV建点→去重→偏航判断→回退→单目选路→v007局部纠错→记忆恢复及续走。仅一条开发验证，尚未取得GPU完整闭环通过证据，不自动扩量。

2026-11-16 00:20 UTC：[Oracle落点额外前移0.5米组可视化](oracle_recovery/distance_v001/run_20261115_07_early_plus05/exports/early_plus05_20261116_01/README.md)已发布：[打开网页](http://134.175.18.101/vln/oracle_distance_plus05_33_run07_web_20261116_01/oracle_plus05_33.html)。33条、70次纠正，官方成功22/33、正常成功停止19条；三类轨迹、全部纠正回放与双语通过本地浏览器检查，6980文件远端哈希和公网HEAD通过。仅导出已有产物。

2026-11-16 00:10 UTC检查：回退06和额外前移0.5米07均完成33/33并通过评分导出核验，分别成功6/33（18.18%）和22/33（66.67%）。后续JEV点位采集03失败，0/159，三次均于首点probe阶段退出，具体根因尚未定位；日志与attempt保留。GPU3原模型3194667仍在，当前无本项目仿真运行；未重跑任何任务。

2026-11-15：JEV回退点采集03等待器PID3570684已运行，等待前移0.5米组07完成；159点/165引用，GPU图像仍0。朝向为估计值，尚未验证真实图像复原效果。

2026-11-15：[JEV去重节点180°/360°采集](jev_point_capture/v001/run_20261115_03/README.md)已准备：165节点引用、159实际点、9场景，采用估计基础朝向并在采集时与原RGB校准。7项CPU检查通过，尚无本轮GPU图像；等待Oracle额外前移0.5米组07完整结束后在GPU3执行，模型保持加载。

2026-11-15 16:59 UTC：resume_20261115_02启动验证通过，正式评分已从9增至10/33。第10条`kujiale_0234_34_4`完成真实导航和评分；原版任务重置时模型历史/动作队列清空，9条旧结果哈希不变。主管3518096、仿真3518229继续后台运行，GPU3原模型PID3194667未重载。证据`resumes/resume_20261115_02/startup_verified.json`。07等待器3518738正常等待06全33条评分及导出后接续。停止人工持续跟踪；实验阈值、回退规则、原版场景与RSS生命周期均未改变。

2026-11-15 16:52 UTC：resume_20261115_02已实际启动，主管3518096、仿真3518229，从9/33继续；模型3194667仍在GPU3/40617，未重载。9条结果SHA256核验不变。07等待器3518738为waiting_for_checkpoint_group；只有06完整导出后才接续。当前仿真初始化中，首条新导航验证待完成。

2026-11-15 16:50 UTC：第一次续跑完成第9条`kujiale_0234_63_3`，官方计数已为9/33、成功0/9；本次轨迹未达到触发条件，未回退，不能称原朝向失败已在相同前缀通过。随后主管轮询碰到原版ResultLogger原位重写JSON的短暂空文件，JSONDecodeError导致仿真退出；9条正式评分与原模型均保留。已在独立`resumes/resume_20261115_02/`修复：读到未写完的JSON时沿用最后完整计数，下次重新读；最终完成仍要求完整评分/仿真保留标记和独立导出验证。9项相关测试通过（此前全套27项通过），实验协议不变，仿真缓存继续使用原代码目录的原缓存。从第10条续跑，后续07新计划为queue_plan_resume_20261115_02.json。

2026-11-15 16:39 UTC：已实际启动断点续跑，主管PID3506858、仿真PID3506983；模型保持PID3194667/GPU3/40617，未重载。启动时正式评分8/33，8条既有结果SHA256全部一致。仿真正在初始化，尚未确认第9条恢复通过；维护版本在`resumes/resume_20261115_01/`，tmux `oracle_checkpoint_resume_20261115_01`。后续07等待器PID3507365，tmux `oracle_extra05_resume_20261115_01`，状态为waiting_for_checkpoint_group。

2026-11-15 16:35 UTC：[回退06](oracle_recovery/distance_v001/run_20261115_06_checkpoint/README.md)按用户要求准备续跑；27项CPU检查通过、8条评分保留，模型GPU3继续加载。[额外前移0.5米07](oracle_recovery/distance_v001/run_20261115_07_early_plus05/README.md)仍等待06完整结束，旧距离组不恢复。

2026-11-15 16:23 UTC：[回退06](oracle_recovery/distance_v001/run_20261115_06_checkpoint/README.md)异常中断，8/33评分、0成功；第9条恢复后的朝向偏差17.596°超过原15°校验上限。模型GPU3保留，仿真已退出。[新增前移0.5米07](oracle_recovery/distance_v001/run_20261115_07_early_plus05/README.md)未启动（0/33），前置组未完成，队列已停止推进。

2026-11-15 16:03 UTC：[回退06](oracle_recovery/distance_v001/run_20261115_06_checkpoint/README.md)首条真实存档、一次回退、自主续走和正式评分已完成，1/33，模型GPU3持续加载；停止人工跟踪。完成后自动接续[额外前移0.5米07](oracle_recovery/distance_v001/run_20261115_07_early_plus05/README.md)，仍0.75米偏航触发，落点前移1.25米，共33条。

2026-11-15 15:55 UTC：[实际存档回退06](oracle_recovery/distance_v001/run_20261115_06_checkpoint/README.md)已启动仿真初始化，GPU3原模型保持加载，0/33；[落点额外前移0.5米07](oracle_recovery/distance_v001/run_20261115_07_early_plus05/README.md)经用户明确选择已串行排队，仍0.75米触发、落点前移共1.25米，0/33。旧剩余距离组取消，结果保留；24项针对性CPU检查通过。

2026-11-15 最新：[实际存档回退运行06](oracle_recovery/distance_v001/run_20261115_06_checkpoint/README.md)已准备33任务，尚未开始。用户取消其余距离组并要求保留加载的模型/仿真；05的short在19条评分时停止推进，结果与服务保留，等待仅重启仿真的例外确认。

2026-11-15：[距离Oracle 0.75米组33条回放](oracle_recovery/distance_v001/run_20261115_05/exports/early_20261115_01/README.md)已发布。正确参考/历史原始/本次Oracle三类轨迹、93次纠正前后回放、双语与双进度条均完成核验；远端全部资源哈希和入口HTTP 200通过。

2026-11-15 14:59 UTC：[自动Oracle运行05](oracle_recovery/distance_v001/run_20261115_05/README.md)累计40/165正式评分，GPU3继续运行。early全33条完成，官方成功17/33；short完成7条、成功5条，其余三组未开始。保留20条历史结果，本轮新增20条；原版连续导航、逐任务重置和early整组导出已通过实际验证。

2026-11-15 13:41 UTC：[自动Oracle运行05](oracle_recovery/distance_v001/run_20261115_05/README.md)已按用户指定固定GPU3，使用原版共享参数。模型已ready，仿真正在初始化，无新增评分；20条历史结果保留，继续145条。19项CPU检查通过，原版复现生命周期不变；04已停止，GPU2本项目资源已释放。

2026-11-15 最新：[自动Oracle原版运行04](oracle_recovery/distance_v001/run_20261115_04/README.md)按用户明确要求采用原版复现机制；撤除自定义固定场景批次和缓存，20条完成结果保留，剩余145条交由原版连续循环。03已正常停止；04源码冻结、18项CPU检查和环境检查通过，主管PID3091732已启动并等待空闲GPU，尚无新版GPU验证结果。

2026-11-15：[自动Oracle批量运行03](oracle_recovery/distance_v001/run_20261115_03/README.md)按用户要求改为模型常驻、同场景连续仿真；02在完成17条后正常停止，03保留结果继续148条/40批。18项CPU检查及环境检查通过，主管PID3066523已后台启动并等待空闲GPU；实际复用验证尚未开始。

2026-11-15 12:37 UTC 检查：[自动Oracle运行02](oracle_recovery/distance_v001/run_20261115_02/README.md)完成16/165（early组16/33），10条触发共21次纠正，9条成功；首条实际纠正、续跑及评分链路已通过。第17条在GPU2初始化仿真，其他四组未开始。主管PID2786697继续后台执行，不持续人工跟踪；中间成绩不作为完整对照结论。

2026-11-15：[自动Oracle运行02](oracle_recovery/distance_v001/run_20261115_02/README.md)承接01的资源准入失败，增加空闲GPU自动选择与后台等待。01没有启动模型/仿真；12项新增CPU检查通过，样本及协议不变。

2026-11-15：[距离阈值自动Oracle v001](oracle_recovery/distance_v001/README.md)代码与CPU验证完成。33任务/34事件、四档距离纠正加实际存档回退，共165作业；用户已授权GPU启动，正常后后台推进。[正式运行01](oracle_recovery/distance_v001/run_20261115_01/README.md)记录实际状态；无在线GPT。

2026-11-12：[偏航与累计语义进度 v003 方法及接手](../docs/DEVIATION_PROGRESS_V003.md)已冻结在 `codex/jev-online-sampling-v001` 分支；包含34案例原始结果、提示词、运行脚本与本地网页源码，记录no31提前误报限制。本次仅归档，无新增模型调用。

2026-11-12：[全部34个案例](deviation_progress/v003/run_20261112_05/README.md)已完成：补跑22条，新请求74次、有效73次，12条的40次记录原样复用；六进程、本地网页。

2026-11-12：[十二条轨迹补齐](deviation_progress/v003/run_20261112_04/README.md)已完成：仅补跑六条，新请求17次、有效16次，其余六条的23次记录原样复用；本地网页合并展示。

2026-11-12：[终止节点评审 v003](deviation_progress/v003/run_20261112_03/README.md)已完成：26个有效节点（含6个终止节点），23次请求、17次有效、6次偏航判定，DeepSeek六进程；仅本地网页。

2026-11-12：[有效节点联合评审 v002](deviation_progress/v002/run_20261112_02/README.md)已完成同六场景重跑，20个有效节点连续编号，19次请求、18次有效、2次偏航判定；旧v001包含已删除节点，不作为本轮结果。网页仅本地使用。

2026-11-12：[偏航与语义进度 v001 / 六场景](deviation_progress/v001/run_20261112_01/README.md)已准备：复用已有节点/去重，新增DeepSeek联合评审，六轨迹进程并行、轨迹内串行，本地新网页；不运行导航。

2026-11-12 最新：[本地节点去重完整快照](crossing_checkpoint/online_sampling_v001/review_snapshot_20261112/README.md)已完成34条：298→165节点，206次实际调用含1次格式错误保留双方；源码和结果保存至原交接分支，网页仅本地使用。此条更新下方“尚未接入后续模型”的历史状态。

2026-11-12：[JEV 在线采样 v001](crossing_checkpoint/online_sampling_v001/README.md)：用户认可固定延迟局部峰、滞回区域与间隔采样。参考实现、41组固定样例和本地网页导出已验证，源码经授权在 `codex/jev-online-sampling-v001` 分支交接；[接手说明](../docs/JEV_SAMPLING_HANDOFF.md)给出合并、验证和运行循环适配步骤。网页仅本地使用；尚未新增模型/导航运行。

2026-11-09：人工标定集 34 个错误选择点已完成 JEV v004 与最初 Qwen4B 对照。
29 个新调用、5 个完整请求 SHA256 精确复用，34/34 有效；JEV 平均 yes 概率
0.762，19/34 ≥0.75，无低于 0.50 的点；Qwen4B 均分 3.353。用户指定并发上限
500，实际提交 29 个缺失任务并使用 29 个 worker。新端点 `jev-1` 上游持续 429 后，
按用户指令切回此前可用端点。三栏双语页面已发布：
http://134.175.18.101/vln/jev_noul_v004_wrong_choices34_qwen4b_template_20261109_05/jev_noul_v004_vs_qwen4b.html 。
见
[`run_20261109_03_wrong_choices34_prevapi`](crossing_checkpoint/jev_noul_v004/run_20261109_03_wrong_choices34_prevapi/README.md)。

2026-11-09：InternVLA-N1 fine Val Unseen seed0 正在 GPU3 继续，当前
195/825条、8个完整scene，局部SR44.62%。`kujiale_0093`的Isaac/PhysX停顿已改为
仿真420秒无进展后重启并复用LMDB，最多5次，当前已继续。见
[`run_20261109_01_gpu3_resume`](reproduction/internvla_n1_vlnverse/run_20261109_01_gpu3_resume/README.md)。

2026-11-09：本地 StreamVLN + Isaac Sim 实时 JEV 实验已完成并发布。
`kujiale_0272`全部40条新 episode、seed 0、H1 physical；StreamVLN/仿真使用
GPU4/GPU5，导航过程中实时提交JEV v004，最多5个未决调用并使用`N=11,D=5`。
40/40完成，SR45%；2878次JEV回答0错误，215个节点。在线入口：
http://134.175.18.101/vln/streamvln_live_jev_0272_40_template_20261109_03/streamvln_live_jev_0272_40.html 。
见
[`jev_live_vlnverse/run_20261109_01_0272_40`](crossing_checkpoint/jev_live_vlnverse/run_20261109_01_0272_40/README.md)。

2026-11-07 起，所有新生成/重导出的 HTML 可视化须按[统一发布规范](../docs/VISUALIZATION_PUBLISHING.md)
上传到用户指定服务器，并在具体实验/导出 README 记录源文件、网址、SHA256、发布时间及在线验证结果。
本地导出成功不等于完成交付；回复必须提供可直接打开的完整网址。历史原件与版本保持不变。

2026-11-06：按用户纠正，human_v002/run_20261106_04保持原标注C为current_view_id，固定七帧[-4,-2,0,+2,+4,+6,+10]，同十例阶段一完成。10响应、9格式有效，sample_11多层字段包装无效原答保留；0阶段二。默认停C的同步HTML已导出验证，GPU0服务保留。03批判断点后移不代表本次协议。

2026-11-06：用户最终指定采样[C-4,C+3,C+6,C+10]，human_v002/run_20261106_03十例阶段一已完成，10次响应均格式有效，共22条分支；语义正确性待复核，阶段二0次。原+1版本02批中止并保留6条响应。同步主视图/俯视地图HTML已导出并通过浏览器检查，Qwen27B GPU0保持待用。

2026-11-06：human_v002/run_20261106_01两例阶段一窗口试验完成。统一采样[C-5,C,C+5,C+10]、current=P=C+10，沿用原英文prompt与Qwen27B；2次响应、0次阶段二。样本11补出卧室分支，样本23仍有首帧/当前帧错配及把墙列为分支；各3条不等于语义正确。GPU0常驻服务保留。同步回放HTML已导出并通过两例12个位置浏览器检查。 [运行记录](agent_route_choice/human_v002/run_20261106_01/README.md)。

2026-11-06：[Qwen27B GPU0待用服务](agent_route_choice/services/qwen27b_gpu0_20261106_01/README.md)已按用户明确保留指令启动，主管PID197411；就绪后保留等待调用，非实验批次。

2026-11-06：[上午v001提示词保留基准](agent_route_choice/v001/prompts/frozen_morning_20261106/README.md)已归档并验证；[晚间human_v002优化方向](agent_route_choice/human_v002/README.md)独立登记，尚未运行。

2026-11-06：[人工Crossing离线数据集v001](crossing_dataset/seed2_human_v001/README.md)已完成。用户上传69条标注后剔除8条零标注，保留61条（34失败/27成功）、128个Crossing（94普通/34错误选择）、5439帧。ZIP、只读HTML、因果读取器及全部文件/标注/浏览器校验通过；未运行模型测评。

2026-11-06：[69条人工标注工具：中文导航指令](crossing_analysis/seed2_annotation69/exports/run_20261106_02/README.md)已完成。全部69条指令已翻译，浏览器逐条显示及保存恢复检查通过；原版保留，未重跑导航。

2026-11-06：[seed2 69条人工标注工具](crossing_analysis/seed2_annotation69/README.md)已交付：39条至少三seed失败＋30条seed2成功，共6409帧。单文件HTML支持双图同步、Crossing/错误选择标注、删除/撤销及完整HTML保存；浏览器验证通过。等待用户上传人工标注，尚未生成金标准或测评分数。

2026-11-06：[seed2的48条跨seed共性筛选](crossing_analysis/seed2_multiseed48/README.md)完成。用户简化为同episode任务失败交集：17条五seed均失败，47条至少两seed失败；不将其他seed的失败原因自动视作Crossing错选。仅离线读取已有数据。

2026-11-06：[无全景v001新版可视化](agent_route_choice/v001/run_20261106_01/exports/run_20261106_03/README.md)已交付：完整737帧、地图/RGB同步双进度条、一键回Crossing，31条支路及原选择保留。737帧实际浏览器验证通过；仅CPU导出，无模型调用。

2026-11-06 已完成：[外部Agent v002 / Qwen27B十条](agent_route_choice/v002/run_20261106_01/README.md)，20次响应、38条支路，第二轮全部证据不足、选择0条。GPU0已释放，中文全景/支路/俯视地图HTML已交付并通过浏览器检查。空路线描述兼容修复仅离线复核，9条通过其余协议，第7条缺全景来路引用；不是9条正确。

2026-11-06：[外部Agent v002 / 本地Qwen27B](agent_route_choice/v002/run_20261106_01/README.md)原十条离线选路已启动，计划20次独立调用，GPU0单卡。新12/16图协议、完整清单传递及两类排除校验已接入，8项CPU检查通过。运行完成后交付中文全景/支路/最终选择/俯视地图HTML；历史准备状态不代表当前状态。

2026-11-06：[外部Agent v002提示词第1稿](agent_route_choice/v002/prompts/draft01/README.md)已完成英文与中文对照，重点修改360°支路盘点与来路识别，第二轮完整清单传递及两类路线排除。仅提示词准备，运行链路尚未接入，无新模型调用。

<!-- AGENT_ROUTE_360_CAPTURE_START -->
2026-11-06T06:58:35.413777+00:00：外部 Agent v002 的原十条360°画面补采完成：八场景、九个Crossing、72张唯一RGB（十条引用80张）。本轮复用64张，新增8张。图像哈希、640×480、固定光心、八方向覆盖、不同方位像素差异及离线浏览器检查通过；模型调用0次、导航动作0次，本次仿真进程已退出。原图与相机元数据位于 `outputs/agent_route_choice/v002/capture_20261106_04/panoramas/`；中文预览位于同目录 `exports/run_20261106_01/crossing_360_zh.html`，原图压缩包为 `crossing_360_images.zip`。尚未进行Qwen支路识别/选路，视觉语义复核另记。
<!-- AGENT_ROUTE_360_CAPTURE_END -->

2026-11-06：[外部 Agent v002 360°补采](agent_route_choice/v002/capture_20261106_04/README.md)已完成：原十条、九个点、72张图，中文离线预览及原图ZIP已生成，图像、浏览器和ZIP校验通过。本项目仿真进程已退出，尚未启动新选路推理；前三轮及复用来源保留。

新 Codex 先读仓库 `AGENTS.md` 和 `docs/STATUS.md`，再阅读对应类别与具体实验 README。
更新时间：2026-11-05（Crossing 03版双进度条HTML已固化为以后每轮默认模板并接入自动导出，验证通过）。状态来自已有结果文件；不将历史 PID 当作实时状态。

| 类别 | 内容 | 当前记录 |
| --- | --- | --- |
| [外部 Agent 复位后选路](agent_route_choice/README.md) | 已知 Crossing，两次独立调用：盘点支路→识错并重新选路 | 2026-11-06 Qwen32B十条/20次响应完成，9条协议有效、sample_07选择已排除支路而无效；语义复核未完成，HTML已导出、GPU已释放。GLM因1113无额度停止，0回答 ；[中文可视化](../outputs/agent_route_choice/v001/run_20261106_01/exports/run_20261106_01/agent_route_choice_qwen32b_zh.html)已交付并通过浏览器验证 ；[新版：判断帧＋支路＋选择](../outputs/agent_route_choice/v001/run_20261106_01/exports/run_20261106_02/crossing_branches_choice_zh.html) |
| [原模型复现](reproduction/README.md) | StreamVLN、InternVLA-N1、初始六路验证 | StreamVLN 1250/1250；N1 历史状态 50/825，运行错误阻塞 |
| [Crossing 分析](crossing_analysis/README.md) | 25 条地图复核、seed2 错误归因 | 已有报告；48/250 归因为 crossing 错选 |
| [Crossing 存档点](crossing_checkpoint/README.md) | 27B 离线因果回放与方法迭代 | v001 开发集 8 条完成；40 条验证未运行 |
| [Crossing v002](crossing_checkpoint/v002/README.md) | 5条开发、15条验证，按证据迭代 | 全部完成：两次修改未改善，按预算退出；基准验证TP3/FP4/FN20，F1 20.00%；统一离线HTML、报告审计及实际浏览器检查完成，GPU已释放 |
| [Crossing v003固定5条](crossing_checkpoint/v003/run_20261105_01/README.md) | 第2稿prompt，原5条离线轨迹，每两动作步调用一次 | 146次计划调用；自动评分、按默认模板导出、清理GPU；最新状态见下方 |
| [27B 单卡部署验证](crossing_checkpoint/single_gpu_smoke/README.md) | GPU 0、TP=1、单并发，三个既有八帧请求 | 三个请求通过，测试服务已释放 |
| [Crossing默认可视化模板](crossing_checkpoint/visualization_template/README.md) | 每轮自动导出，地图/RGB旁同步进度条 | 单版、自动双版和完整四版验证通过；不启动推理 |
| [Oracle 恢复](oracle_recovery/README.md) | 原五组及新共享前缀三分支语义延迟 | 原50条完成，尽早全成功组已按新模板单独导出；新配对实验10/10完成，30项结果（22个实际分支、8项未触发），离线HTML与下降原因分析已完成，GPU已释放 |
| [跌倒重试](fall_retry/README.md) | reset 与历史动作重放 | 41+40 条完成；直接回退补测取消 |

<!-- CROSSING_V003_BATCH_STATUS_START -->
已完成；5条固定离线样本，每2个动作步调用一次。 TP 4 / FP 2 / FN 9。 GPU已释放。
<!-- CROSSING_V003_BATCH_STATUS_END -->

## 存放与命名

每个类别和每个具体实验目录都必须有 README。使用清晰稳定的名称；方法迭代用 v001/v002，具体运行使用 run_日期_序号。
公共实现继续放 core/、scripts/；实验专属配置、任务清单、轻量摘要放本目录并纳入版本管理。
大体积轨迹、日志、视频、HTML 放 outputs/，README 用相对链接关联。历史产物和冻结源码不搬动、不改写。
新实验建议使用 outputs/<类别>/<实验>/<运行编号>/，保存 manifest.json、status.json、logs/、results/、summary.json、report/。
模型放 Resource_Peng/models，数据、场景等放 Resource_Peng/assets，不进入仓库。

## 必须及时记录

1. 开始前：建立 README，固定问题、方法版本、样本清单、seed、指标、停止条件和命令。
2. 修改时：同步记录方法变化；修改协议不能覆盖旧版结果。修复代码要标注受影响运行。
3. 收尾时：补齐结果、限制、产物位置、状态、下一步和更新时间，同时更新本索引与 docs/STATUS.md。
4. 重跑使用新运行目录；记录实际 Git 提交和工作区差异/源码快照，不能拿整理时的 HEAD 冒充历史版本。
5. 正常结束、失败、取消后释放自己的闲置 GPU。停止前核实进程归属。不得自动恢复取消的任务。

模板见 [具体实验 README 模板](TEMPLATE.md)。文档里的命令供查阅，不代表新一轮运行授权。
历史文档可能记录旧状态，当前索引与对应最新原始结果优先；索引不替代原始证据。


最新授权：v003第2稿恢复每步调用，仅取原五条中的前三条。记录：`experiments/crossing_checkpoint/v003/run_20261105_02/README.md`。

<!-- CROSSING_V003_DEV3_STRIDE1_STATUS_START -->
已完成；3条固定离线样本，每1个动作步调用一次。 TP 3 / FP 3 / FN 5。 GPU已释放。
<!-- CROSSING_V003_DEV3_STRIDE1_STATUS_END -->


2026-11-05：Crossing v003第3稿prompt已准备，仅小幅降低局部支路线索门槛；未测评、未启动GPU。此前第2稿逐步三条已完成并释放GPU。详见 `experiments/crossing_checkpoint/v003/README.md` 的第3稿记录。


最新授权：第3稿在相同三条上逐步测评，自动导出HTML并释放GPU。记录：`experiments/crossing_checkpoint/v003/run_20261105_03/README.md`。此前“尚未测评”是提示词准备时状态。

<!-- CROSSING_V003_DRAFT03_DEV3_STATUS_START -->
已完成；3条固定离线样本，每1个动作步调用一次。 TP 4 / FP 3 / FN 4。 GPU已释放。
<!-- CROSSING_V003_DRAFT03_DEV3_STATUS_END -->


第3稿追加六条逐步离线测评，记录：`experiments/crossing_checkpoint/v003/run_20261105_04/README.md`。

<!-- CROSSING_V003_DRAFT03_EXTRA6_STATUS_START -->
失败/未完成；6条固定离线样本，每1个动作步调用一次。 GPU已释放。
<!-- CROSSING_V003_DRAFT03_EXTRA6_STATUS_END -->


六条批次run_04在正式调用前因缺少版本选择记录失败，GPU已释放。已补齐并以run_05重启，记录：`experiments/crossing_checkpoint/v003/run_20261105_05/README.md`。

<!-- CROSSING_V003_DRAFT03_EXTRA6_RETRY_STATUS_START -->
已完成；6条固定离线样本，每1个动作步调用一次。 TP 2 / FP 3 / FN 6。 GPU已释放。
<!-- CROSSING_V003_DRAFT03_EXTRA6_RETRY_STATUS_END -->


v004智谱GLM-5.3-Flash：10条、10进程、每步调用，第3稿prompt；准备启动。记录 experiments/crossing_checkpoint/v004/README.md；实时状态 outputs/crossing_checkpoint/v004/run_20261105_01/status.json。

智谱v004十进程批次已启动，已收到通过schema校验的逐步图像回答；不持续人工跟踪。最终状态由 outputs/crossing_checkpoint/v004/run_20261105_01/status.json 提供，HTML自动导出，子进程结束释放内存密钥。


2026-11-05状态核验：智谱v004批次于09:19:50 UTC失败退出，累计26/588次有效回答、0/10条完成。一条请求首次输出达到长度上限，重试时遇到连接重置，随后触发整批停止。全部worker和主管已退出，密钥没有落盘，未生成最终分数或HTML。病例旧running状态只代表中断前状态；以批次status.json为准。未自动重启。

智谱十条已授权重试并跑完：run_20261105_02，复用26条有效回答，流式请求/输出预算/退避修复已登记于experiments/crossing_checkpoint/v004/run_20261105_02/README.md。

最终状态：{"phase": "failed", "error": "RuntimeError: Termination requested", "finished_at": "2026-11-05T09:49:24.434617+00:00", "credential_on_disk": false, "workers_exited": true}

智谱run_02默认max持续长思考，已结束自己的进程；切换run_03统一low重新评测10条、10并发、588次，不混用旧结果。详细记录 experiments/crossing_checkpoint/v004/run_20261105_03/README.md。

最终状态：{"phase": "failed", "error": "RuntimeError: Termination requested", "finished_at": "2026-11-05T10:06:33.405403+00:00", "credential_on_disk": false, "workers_exited": true}

智谱low续跑run_04：保留82次成功回答，将实测600秒空等的网络读超时缩至60秒；方法不变。见experiments/crossing_checkpoint/v004/run_20261105_04/README.md。

最终状态：{"phase": "complete", "error": null, "finished_at": "2026-11-05T10:40:48.502818+00:00", "credential_on_disk": false, "workers_exited": true}


智谱v004最终完成：run_20261105_04，GLM-5.3-Flash low，10条/588判定，TP8/FP11/FN12，P42.11%、R40.00%、F1 41.03%。默认模板HTML及588条远端请求审计通过；全部API进程退出，临时凭据未落盘。详见 experiments/crossing_checkpoint/v004/run_20261105_04/README.md。此前max失败记录保留且排除出成绩。

Qwen第三稿九条统一可视化已完成：原3条＋追加6条，共481观测，单文件保留两个批次入口；默认模板及实际浏览器检查通过，未启动推理。记录 experiments/crossing_checkpoint/v003/combined9_visualization/README.md；HTML outputs/crossing_checkpoint/v003/combined9_export_20261105_01/visualization/qwen_draft03_9_cases.html。

2026-11-05：v005第4稿已按用户要求小幅放宽，原10条/588观测、智谱max、10进程、每步调用，准备启动；记录 experiments/crossing_checkpoint/v005/run_20261105_01/README.md。旧版结果保留。

v005第4稿智谱max已启动：run_20261105_01，10个独立worker、每步调用；计划588次。首批回答验证中，最终状态以该批status.json为准。

启动验证通过：10个独立worker存活，已验证6个有效回答及实际远端max请求哈希；提示词与第4稿一致。个别网络读取超时由既有退避自动重试。后台继续，停止人工持续跟踪；完成后自动评分、完整审计、模板导出和进程清理。

Qwen3.5-4B第四稿三条并发已准备：v005/run_20261105_02，GPU0单模型服务、3个episode进程、168次逐步调用；智谱原批次继续。详见 experiments/crossing_checkpoint/v005/run_20261105_02/README.md。

Qwen4B启动记录：{"run": "v005/run_20261105_02", "phase": "loading", "supervisor_pid": 1391704, "server_pid": 1391810, "gpu": 0, "concurrency": 3}。模型加载中，尚未确认有效回答。

Qwen4B run_20261105_02启动验证通过：3个独立episode进程并发，已核验23次有效回答及因果前缀，第四稿prompt一致、关闭思考；服务日志确认同时3请求。停止人工持续跟踪，后台完成后自动评分、释放GPU和导出模板HTML。

Qwen4B三条最终状态：{"phase": "complete", "tag": "qwen35_4b_draft04_dev3", "started_at": "2026-11-05T11:18:08.102884+00:00", "supervisor_pid": 1391704, "gpu": 0, "updated_at": "2026-11-05T11:33:47.236689+00:00", "server_pid": 1391810, "base_url": "http://127.0.0.1:38239/v1", "replay_pid": 1406833, "expected_calls": 168, "concurrency": 3, "gpu_released": true, "error": null, "finished_at": "2026-11-05T11:33:47.236662+00:00"}

最终状态：{"tag": "glm53flash_draft04_max_10", "output": "/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/outputs/crossing_checkpoint/v005/run_20261105_01", "phase": "failed", "error": "RuntimeError: Worker failure", "finished_at": "2026-11-05T13:25:22.234308+00:00", "credential_on_disk": false, "workers_exited": true}

智谱第四稿max：178/588次，0/10条；超时和HTTP429耗尽重试，worker已退出。未完成片段预览已导出，178条因果请求重建校验通过，不计算最终分数，不启动推理。HTML：outputs/crossing_checkpoint/v005/run_20261105_01/exports/partial_20261105_01/glm_draft04_max_partial178.html。

2026-11-05：用户授权原十条任务的新真实存档点配对实验（StreamVLN续走 vs Oracle实际动作选路），已完成；不使用正确路径瞬移落点。记录 experiments/oracle_recovery/checkpoint_action10/README.md。

真实存档点动作接管十例已完成：7条有效配对（局部正确StreamVLN1/7、Oracle7/7；最终成功2/7与5/7），2条未触发（1成功1失败），1条恢复技术失败。全部从实际存档恢复，Oracle仅执行动作；GPU0已释放。详见 experiments/oracle_recovery/checkpoint_action10/README.md。

2026-11-06：真实存档十例的可视化已修正为完整“首次走错→复位→续走”时间线，七对十四条恢复边界经原始帧/restore_proof与浏览器核验；新入口 `outputs/oracle_crossing/checkpoint_action10/run_20261105_01/exports/timeline_20261106_02/oracle_checkpoint_timeline.html`。旧模板导出的遗漏已登记，实验未重跑，成绩未改变。


2026-11-06T03:53:41.853390+00:00 自动收尾：Agent选路 run_20261106_01/glm；状态 `failed_partial`，完成两次调用 0/10 条，HTML导出 True，GPU释放 不适用。结果 `outputs/agent_route_choice/v001/run_20261106_01/glm`；语义正确率仍待复核。


2026-11-06T03:59:36.574355+00:00 自动收尾：Agent选路 run_20261106_01/glm；状态 `interrupted`，完成两次调用 0/10 条，HTML导出 True，GPU释放 不适用。结果 `outputs/agent_route_choice/v001/run_20261106_01/glm_retry02`；语义正确率仍待复核。


2026-11-06 GLM启动阻塞已确认：服务端错误1113“余额不足或无可用资源包，请充值”。首次glm/及恢复glm_retry02/均无有效回答；已正常停止本轮恢复进程，不再重复请求，等待用户充值或替换key。Qwen32B原批继续，GPU 0、3，监督PID3194485；运行状态以 outputs/agent_route_choice/v001/run_20261106_01/qwen32b/status.json 为准。


2026-11-06T04:16:08.990844+00:00 自动收尾：Agent选路 run_20261106_01/qwen32b；状态 `failed_partial`，完成两次调用 9/10 条，HTML导出 True，GPU释放 True。结果 `outputs/agent_route_choice/v001/run_20261106_01/qwen32b`；语义正确率仍待复核。


2026-11-06：人工标注无全景v001恢复选路已授权并完成准备，34个错误点/33条轨迹、最多68次调用，本地Qwen27B；7项新增及27项既有CPU检查通过。按用户要求本轮不生成HTML，确认正常启动后后台运行并自动释放GPU。当前无完全空闲GPU，GPU0低负载且有他人进程，等待共享资源选择。记录：experiments/agent_route_choice/human_v001/run_20261106_01/README.md。


2026-11-06T14:49:26.196528+00:00：用户已明确授权共享GPU0，后台主管已启动（PID 44492），单卡单并发，本轮不生成HTML。三次资源准入后加载Qwen27B；确认有效双调用后停止人工持续跟踪。实际状态见 outputs/agent_route_choice/human_v001/run_20261106_01/qwen27b/status.json。


2026-11-06T15:03:14.061403+00:00 启动核验完成：Qwen27B在共享GPU0正常提供服务，首条两次完整响应已保存，finish_reason=stop、网络错误0，实际请求哈希与第二次完整传递第一次JSON核验通过。首例模型弃答且route_description为空，原v001校验拒绝，作为协议无效保留；未修改冻结校验或模型答案，后续样本继续。当前处理进度见status.json；按用户要求停止人工持续跟踪，后台完成34点后自动审计、保存结果、释放服务，本轮不生成HTML。


2026-11-06T15:12:04.148979+00:00：GLM-5.3-Flash人工34点无全景批次已获授权并完成准备，复用Qwen同一输入和v001英文prompt，low思考、最多10个独立worker；4项凭据传输CPU检查通过。密钥仅经stdin进入进程内存，本轮无HTML。记录 experiments/agent_route_choice/human_v001/run_20261106_02/README.md。


2026-11-06T15:12:48.814078+00:00 GLM-5.3-Flash人工34点无全景批次收尾：`blocked_account`，保存0/68次回答，协议有效0/34。worker全部退出True，凭据未落盘True，本轮无HTML；语义正确率待复核。结果 `outputs/agent_route_choice/human_v001/run_20261106_02/glm`。


2026-11-06T15:14:24.003697+00:00 账户阻塞已核验：首个GLM请求返回HTTP429 / code1113“余额不足或无可用资源包，请充值。”仅1次请求、0次模型回答，未展开10进程队列；主管及首个worker已退出。凭据只经无回显stdin与匿名管道进入内存，运行文本扫描未发现凭据，未生成HTML。等待用户充值或替换有额度的key，不自动反复请求；本地Qwen继续。


2026-11-06T15:21:16.872308+00:00 人工标注无全景选路自动收尾：状态 `complete_with_invalid_samples`，处理 34/34 个点，保存 65/68 次回答，协议有效 7/34；语义正确率待复核。本轮按用户要求不生成HTML，GPU释放 True。结果 `outputs/agent_route_choice/human_v001/run_20261106_01/qwen27b`。


2026-11-06：用户追加要求的手工标注 Qwen27B 离线可视化已完成。34例，主视图与俯视地图双进度条同步，展示模型识别/排除/选择、原始回答、失败状态与复核导出；34例及131个关键帧浏览器验证通过，零外部请求，未重跑模型。HTML：`outputs/agent_route_choice/human_v001/run_20261106_01/exports/run_20261106_01/human_qwen27b_review.html`（约116 MiB）。记录：`experiments/agent_route_choice/human_v001/run_20261106_01/exports/run_20261106_01/README.md`。


2026-11-06：按用户要求，将上午无全景Qwen32B十条按同步主视图/俯视地图模板重新导出至 `outputs/agent_route_choice/v001/run_20261106_01/exports/run_20261106_04/crossing_v001_timeline_zh.html`，约55.4 MiB。20份原答、31支路、中英切换及第7条矛盾完整保留；十条全部737帧浏览器检查通过，无新模型调用。导出记录：`experiments/agent_route_choice/v001/run_20261106_01/exports/run_20261106_04/README.md`。


2026-11-06T16:09:23.977981+00:00 Qwen27B GPU0待用服务已就绪：`http://127.0.0.1:37007/v1`，模型名`route-choice-qwen27b-standby`，主管PID197411、API PID198361。图文请求检查通过；按用户明确要求保留，正常空闲不自动释放。状态见 `outputs/model_services/qwen27b_gpu0_20261106_01/service.json`。无新选路实验。

2026-11-06：human_v002/run_20261106_05仅sample_01阶段一提示词开发：01—03稿被用户否决为针对案例；04—11稿改为通用证据阈值逐步放宽，8次均返回前方客厅与后方来路，未识别目标右侧候选，目标未达成。原稿与所有结果保留，七帧及C=37固定，0阶段二，GPU0按用户要求保留。记录 experiments/agent_route_choice/human_v002/run_20261106_05/README.md。

2026-11-06：human_v002/run_20261106_06已授权并启动准备，复用04批十例第一轮原答，第二轮输入七帧上下文+均匀四帧错误经历去重；原C固定。GPU0保留服务上限扩至11图，单并发；完成后导出完整双进度条HTML。记录 experiments/agent_route_choice/human_v002/run_20261106_06/README.md。

2026-11-06：human_v002/run_20261106_06第二轮10/10完成，复用04批第一轮原答；3选择（08/11/23）、7弃答，语义正确性待复核。7例弃答null路线描述不合严格schema，sample_11第一轮额外包装保留；两轮格式均通过2/10。完整965帧HTML已导出，10例40关键位置浏览器检查通过。产物outputs/agent_route_choice/human_v002/run_20261106_06/exports/run_20261106_01/crossing_two_stage_review.html。GPU0新11图服务02按用户要求保留，旧01已停止。

2026-11-06：human_v002/run_20261106_07按用户要求开始第二阶段强制选择十例；第一轮、图片、任务、动作与06批一致，仅改prompt及选择schema/校验，允许错路未知但必须选已有分支。旧版保留，完成后导出完整HTML；服务02保留。

2026-11-06：human_v002/run_20261106_07强制选择第二轮十例完成，10/10选择且第二轮格式通过；第一轮原有sample_11包装问题保留，两轮均有效9/10。输入及第一轮结果不变，仅prompt/schema/校验变化。完整HTML已导出，浏览器10例40关键帧通过。第4例sample_06选B3右侧，语义正确性待复核；强制选择率不是成功率。GPU0服务保留。记录 experiments/agent_route_choice/human_v002/run_20261106_07/README.md。

2026-11-06：human_v002/run_20261106_08仅sample_08第二轮试验启动：先按后续图像匹配实际路线，再排除，最后结合指令强制选择。沿用07批全部输入和schema，仅system修改；新结果/HTML单独保存。

2026-11-06：human_v002/run_20261106_08单例sample_08完成，先观察后排除prompt仍输出排除B3/选择B1，目标未达成。仅system变化审计通过，原答与失败解释保留；完整单例HTML已导出，GPU0保留。

2026-11-06：human_v002/run_20261106_09仅sample_08启动独立视觉识别与替代选路两调用。视觉调用不给任务/动作/错误标签，识别结果程序锁定排除；仅此episode，不重跑第一阶段。

2026-11-06：human_v002/run_20261106_09单例隔离调用完成。视觉识别B1前方，程序排除B1，独立任务选路选择B3右侧（medium）。2次新调用、第一轮复用，实际请求及隔离审计通过；仅单例开发结果，最终选择待复核。单例HTML含两次原答与锁定排除，GPU0保留。

2026-11-06：human_v002/run_20261106_10十例隔离识别/选路已启动（worker488856）。复用原第一轮，09批prompt不变，每例视觉识别→锁定排除→独立任务选路，最多20次新调用。运行后自动导出完整HTML；GPU0服务02保留。

2026-11-06：human_v002/run_20261106_10隔离版十例完成，第一轮原答复用、20次新增响应（识别10＋选路10），10次选择均遵守锁定排除。sample_11原有第一轮格式异常保留；语义正确性待复核。20实际请求重建及隔离审计通过，完整965帧HTML、十例40关键帧浏览器检查通过。产物outputs/agent_route_choice/human_v002/run_20261106_10/exports/run_20261106_01/crossing_two_stage_review.html；GPU0服务保留。

2026-11-07：human_v002/run_20261107_01全部34人工错误点已授权并启动，复用10批十例，补跑24例（最多72次新调用）。轨迹开头缺失历史按边界规则略去，其余同七帧＋隔离识别/选路协议；完成后完整34例HTML。worker1187819，GPU0服务02保留。

2026-11-07：human_v002/run_20261107_01全部34人工错误点/33轨迹完成；10例复用、24例新增72响应，共102原答。34选择均遵守锁定排除；sample_11旧包装问题及sample_31任务引用问题保留，全流程严格格式有效32/34，语义待复核。102请求重建和隔离审计通过，完整3161帧HTML（141.80MiB）及34例131关键帧浏览器检查通过。产物outputs/agent_route_choice/human_v002/run_20261107_01/exports/run_20261106_01/crossing_two_stage_review.html；GPU0服务保留。

2026-11-07：用户授权三帧Crossing轻量评分，10失败＋20成功、GPU0 Qwen3.5-4B vLLM＋4进程；准备完成。原GPU0 Qwen27B已按核验PID释放，其他用户进程保留。记录 experiments/crossing_checkpoint/lite_v001/run_20261107_01/README.md；实际状态 outputs/crossing_checkpoint/lite_v001/run_20261107_01/status.json。

2026-11-07：三帧评分后台主管1292524、vLLM API1292779已启动加载，端口60859；冻结30条/2559次调用。6项CPU协议测试通过，独立无预测预览30条/2589帧/156关键位置浏览器检查通过（双滑条、复核导出、移动端、零外部请求/JS错误），不计作模型结果。

2026-11-07T03:34:36.957330+00:00 启动核验通过：GPU0 Qwen3.5-4B vLLM、4独立episode进程；前12份真实响应及三帧输入/请求哈希/1–5评分通过，4请求时间区间并发已确认。此刻有效回答12/2559。停止人工持续跟踪；后台自动完成、导出双进度条HTML及请求/浏览器审计，释放本轮服务。

2026-11-07T03:41:01.901924+00:00：按用户要求更新三帧评分HTML俯视轨迹配色，1–5分浅绿到深绿；t→t+1线段使用起点t的有效原始评分，无评分灰色虚线，原地转向同色点，并加入图例。仅修改core/crossing_lite_review.js；原启动manifest/source快照保留，导出修订与授权哈希见outputs/crossing_checkpoint/lite_v001/run_20261107_01/export_revisions/score_route_colors_20261107_01/。推理源码、prompt、任务与原答未改，不查询/跟踪运行进度。独立CPU预览30条/2589帧/156位置及五档明度、实际Canvas线段颜色、起点评分对应、回放前缀和灰色缺失检查通过；合成配色测试不计模型结果。本轮自动导出会应用此修订。

2026-11-07T03:54:38.445077+00:00：三帧Crossing五级评分 outputs/crossing_checkpoint/lite_v001/run_20261107_01 自动收尾：{"phase": "complete", "supervisor_pid": 1292524, "started_at": "2026-11-07T03:27:26.666080+00:00", "gpu": 0, "concurrency": 4, "expected_calls": 2559, "updated_at": "2026-11-07T03:54:38.399180+00:00", "base_url": "http://127.0.0.1:60859/v1", "server_pid": 1292779, "worker_pids": [1300869, 1300871, 1300874, 1300875], "inference_error": null, "gpu_released": true, "finished_at": "2026-11-07T03:54:38.399149+00:00", "error": null, "summary": {"episodes": 30, "groups": {"failure": 10, "success": 20}, "expected_calls": 2559, "attempted_calls": 2559, "responses": 2559, "valid_calls": 2559, "invalid_or_missing": 0, "audited_requests": 2559, "score_histogram": {"1": 1911, "4": 2, "5": 646}, "replay_frames": 2589, "annotation_points": 70, "mean_latency_seconds": 1.2661769690414968, "evaluation": "Raw score distribution and exact annotated-point scores only. No unlabeled-frame negatives or PR/F1.", "created_at": "2026-11-07T03:54:30.690423+00:00"}, "html": "/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/outputs/crossing_checkpoint/lite_v001/run_20261107_01/exports/final/crossing_lite_review.html"}。未标帧不视为负类，语义准确性待复核。

2026-11-07：[Oracle十条四条件回放发布](oracle_recovery/four_conditions_publication/README.md)完成：尽早组＋短/中/长语义延迟，双语任务指令与按需媒体，原实验未重跑。[在线入口](http://134.175.18.101/vln/oracle_four_conditions_20261107_01/index.html)。仅三档延迟共享前缀，尽早组为独立历史运行。

2026-11-07：Qwen27B人工错误集[双语在线选路回放](http://134.175.18.101/vln/qwen27b_human33_20261107_01/crossing_two_stage_review.html)已发布。33条轨迹/34错误点完整保留；用户提供人工选路复核18/33（54.5%），无逐点标签映射，不混为导航成功率。467条英文自然语言完整翻译可切换，原回答不变；本地34例/3161帧及双滑条检查、全部远端哈希与入口HEAD通过。记录：experiments/agent_route_choice/human_v002/run_20261107_01/exports/online_20261107_01/README.md。未启动新模型或导航。

2026-11-07：七例独立R2R纠错指令生成与部署检查已准备；见 experiments/agent_recovery/r2r_v001/run_20261107_01/README.md。按用户要求后台运行，不持续跟踪；物理恢复尚未执行。


后台部署结果：{"phase": "failed", "pid": 1855535, "started_at": "2026-11-07T09:24:00.232022+00:00", "gpu": 0, "qwen_pid": 1855958, "base_url": "http://127.0.0.1:43351/v1", "updated_at": "2026-11-07T09:48:57.696716+00:00", "sample": "sample_34", "instructions": 7, "streamvln_pid": 1866191, "error": "KeyboardInterrupt: Termination requested", "finished_at": "2026-11-07T09:48:57.696700+00:00", "gpu_released": true}。仅指令生成和环境加载检查；七例物理恢复尚未执行。

2026-11-07：用户明确停止七例v001部署队列，原因是指令过长并延伸至房间/后续路线；向已核验主管1855535发送SIGTERM。旧七条结果保留且不执行。新最小局部纠正prompt见 experiments/agent_recovery/r2r_v002/，仅方向输入，未调用模型或导航，不自动重启。

2026-11-07：局部纠正prompt v003已保存于 experiments/agent_recovery/r2r_v003/，限制关键分支纠正的移动范围，允许必要的靠近＋转向＋少量前进；取代v002机械方向映射，仅文本修改，无模型或导航运行，v001保持取消。

2026-11-07：用户授权v003七例局部纠正prompt生成，准备后台运行；记录 experiments/agent_recovery/r2r_v003/run_20261107_01/README.md。Qwen27B、原选路＋C帧画面，7次请求，无导航/仿真。


2026-11-07 v003七例局部纠正命令后台收尾：状态`complete`，完成7/7，GPU释放True；原答语义待复核，无导航或仿真。产物 `outputs/agent_recovery/r2r_v003/run_20261107_01`。

2026-11-07：v004局部导航prompt已保存于 experiments/agent_recovery/r2r_v004/，仅当前画面＋已选方向＋局部入口描述，删除原任务路线字段、实验背景与固定动作示例。仅供审阅，无模型/仿真调用；旧运行器未接入新版。

2026-11-07：v005七例新prompt生成已准备后台资源等待；见 experiments/agent_recovery/r2r_v005/run_20261107_01/README.md。使用C画面＋原选择方向＋分支视觉landmark，不传任务或旧route_description；当前无可准入GPU，等待24小时以内，未运行模型/导航。

2026-11-07：按用户要求准备v005 Qwen3-4B现有服务文字版七例；接口HTTP401，自动审批拒绝读取他人凭据，推理0/7。见 experiments/agent_recovery/r2r_v005/run_20261107_02_qwen4b_text/README.md。原27B资源等待队列保留。


2026-11-07 v005七例局部纠正命令后台收尾：状态`cancelled`，完成0/7，GPU释放True；原答语义待复核，无导航或仿真。产物 `outputs/agent_recovery/r2r_v005/run_20261107_01`。

2026-11-07：用户切换DeepSeek多模态，v005/run_20261107_03_deepseek准备七进程并行，复用原图文输入。原Qwen27B资源等待队列已停止；Qwen4B未调用。密钥仅内存传递，无导航或仿真。


DeepSeek v005七例图文并行收尾：{"phase": "complete", "supervisor_pid": 2542551, "started_at": "2026-11-07T16:26:11.859144+00:00", "model": "deepseek-flash", "concurrency": 7, "expected_calls": 7, "completed": 7, "credential_on_disk": false, "navigation_executed": false, "simulation_started": false, "updated_at": "2026-11-07T16:26:19.457060+00:00", "worker_pids": [2542581, 2542582, 2542583, 2542584, 2542585, 2542586, 2542587], "semantic_review": "pending", "workers_exited": true, "finished_at": "2026-11-07T16:26:19.457044+00:00"}；产物 outputs/agent_recovery/r2r_v005/run_20261107_03_deepseek。无导航或仿真。

2026-11-07：v006 DeepSeek七例多模态新prompt对比已准备，除prompt外请求逐项一致；见 experiments/agent_recovery/r2r_v006/run_20261107_01/README.md。七进程各一次，无导航/仿真。


DeepSeek r2r_v006七例图文并行收尾：{"phase": "complete", "supervisor_pid": 2570826, "started_at": "2026-11-07T16:41:56.622603+00:00", "model": "deepseek-flash", "concurrency": 7, "expected_calls": 7, "completed": 7, "credential_on_disk": false, "navigation_executed": false, "simulation_started": false, "updated_at": "2026-11-07T16:42:04.566564+00:00", "worker_pids": [2570830, 2570831, 2570832, 2570833, 2570834, 2570835, 2570837], "semantic_review": "pending", "workers_exited": true, "finished_at": "2026-11-07T16:42:04.566548+00:00"}；产物 outputs/agent_recovery/r2r_v006/run_20261107_01。无导航或仿真。

2026-11-08：v007最新简短prompt七例DeepSeek图文并行准备完成，仅更换prompt；见 experiments/agent_recovery/r2r_v007/run_20261108_01/README.md。无导航/仿真，v006保留。


DeepSeek r2r_v007七例图文并行收尾：{"phase": "complete", "supervisor_pid": 3885224, "started_at": "2026-11-08T05:20:06.223152+00:00", "model": "deepseek-flash", "concurrency": 7, "expected_calls": 7, "completed": 7, "credential_on_disk": false, "navigation_executed": false, "simulation_started": false, "updated_at": "2026-11-08T05:20:12.214645+00:00", "worker_pids": [3885259, 3885260, 3885261, 3885262, 3885263, 3885264, 3885265], "semantic_review": "pending", "workers_exited": true, "finished_at": "2026-11-08T05:20:12.214630+00:00"}；产物 outputs/agent_recovery/r2r_v007/run_20261108_01。无导航或仿真。

2026-11-08：外部Agent局部纠正 **[v007](agent_recovery/r2r_v007/README.md)为用户指定的当前最优prompt**；[七例结果](agent_recovery/r2r_v007/run_20261108_01/README.md)，[统一指针](agent_recovery/current_best.json)。保留原答，不重跑；实际恢复导航尚未验证。

2026-11-08：v007全量34点/33轨迹重新生成已准备，34独立进程，全部新调用（含旧七例），DeepSeek多模态；见 experiments/agent_recovery/r2r_v007/run_20261108_02_all34/README.md。上游11/31格式问题保留，不重新选路；未启动导航/仿真。


DeepSeek r2r_v00734例图文并行收尾：{"phase": "complete", "supervisor_pid": 3897400, "started_at": "2026-11-08T05:29:33.811152+00:00", "model": "deepseek-flash", "concurrency": 34, "expected_calls": 34, "completed": 34, "credential_on_disk": false, "navigation_executed": false, "simulation_started": false, "updated_at": "2026-11-08T05:29:41.709800+00:00", "worker_pids": [3897401, 3897402, 3897403, 3897404, 3897405, 3897406, 3897407, 3897408, 3897409, 3897410, 3897411, 3897412, 3897413, 3897414, 3897415, 3897416, 3897417, 3897418, 3897419, 3897420, 3897421, 3897422, 3897423, 3897424, 3897425, 3897426, 3897427, 3897428, 3897429, 3897430, 3897431, 3897432, 3897433, 3897434], "semantic_review": "pending", "workers_exited": true, "finished_at": "2026-11-08T05:29:41.709785+00:00"}；产物 outputs/agent_recovery/r2r_v007/run_20261108_02_all34。无导航或仿真。

2026-11-08：用户要求GPU0挂起本项目Qwen3.5-4B；配置与启动器已准备，尚未启动。停止GPU0他人ljh服务的SIGTERM操作被自动审批拒绝（缺少所有者/管理员授权），未执行；待授权或对方释放。记录 experiments/agent_route_choice/services/qwen4b_gpu0_20261108_01/README.md。

2026-11-08：用户确认管理员/所有者授权后，GPU0原Qwen3-4B API2294080及引擎2294951已正常退出，释放约41GiB，SAM3保留。本项目Qwen3.5-4B常驻主管3935702已启动，后台自动就绪检查；实际状态outputs/model_services/qwen4b_gpu0_20261108_01/service.json。用户明确要求挂起待用，不因空闲清理。

2026-11-08：新增完整61条人工集三帧评分后台实验，登记 `experiments/crossing_checkpoint/lite_full_v001/run_20261108_01/README.md`；5378次评分，完成后自动可视化及发布。不重跑导航，不持续人工轮询。

2026-11-08T07:42:49.132117+00:00 full61后台流程状态：{"phase": "failed", "pid": 3955960, "started_at": "2026-11-08T06:07:30.349439+00:00", "expected_calls": 5378, "updated_at": "2026-11-08T07:42:48.945430+00:00", "service": "http://127.0.0.1:58317/v1", "service_reused": true, "server_max_num_seqs": 1, "error": "CalledProcessError: Command '['/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/backbone/streamvln/.venv/bin/python', '-B', '/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/scripts/crossing_lite_full_finish.py', '/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/outputs/crossing_checkpoint/lite_full_v001/run_20261108_01']' died with <Signals.SIGTERM: 15>.", "finished_at": "2026-11-08T07:42:48.945408+00:00"}

机器人位置点修正版已发布：http://134.175.18.101/vln/crossing_lite_full61_run_20261108_01_web_02/crossing_lite_review.html 。48组双时间轴/参考路径开关/完整轨迹开关位置及可见像素检查通过，远端资源SHA256和公网HTTP验证通过。发布记录：outputs/visualization_publishing/publish_20261108_081302_517506/publication.json。

2026-11-08：用户将当前三帧五级评分版本标记为“最优版本1”（best_v001），冻结登记 experiments/crossing_checkpoint/best_v001/；当前指针 experiments/crossing_checkpoint/current_best.json，网页为web_02机器人位置点修正版。

2026-11-08：部署lite_v002/run_20261108_01，20条（10失败10成功，含kujiale_0113_66_1），八步局部选择与部分可见支路新提示词；后台评分→Qwen4B翻译→与最优版本1同帧对比→检查发布；不持续人工轮询。

2026-11-08T09:34:56.502540+00:00 v002_20后台流程状态：{"phase": "complete", "pid": 57834, "started_at": "2026-11-08T08:40:54.323042+00:00", "expected_calls": 1824, "updated_at": "2026-11-08T09:34:56.297353+00:00", "service": "http://127.0.0.1:58317/v1", "service_reused": true, "server_max_num_seqs": 1, "finished_at": "2026-11-08T09:34:56.297326+00:00", "url": "http://134.175.18.101/vln/crossing_lite_v002_20_compare_best1_run_20261108_01_web_01/crossing_lite_review.html", "html": "/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/outputs/crossing_checkpoint/lite_v002/run_20261108_01/exports/final/crossing_lite_review.html", "html_sha256": "02612d5aeca697dcab73fcdc8a813a0564823e57cb15a6c155bf934cfde20c7d", "summary": {"episodes": 20, "groups": {"failure": 10, "success": 10}, "expected_calls": 1824, "attempted_calls": 1824, "responses": 1824, "valid_calls": 1824, "invalid_or_missing": 0, "audited_requests": 1824, "score_histogram": {"1": 1406, "4": 194, "5": 224}, "replay_frames": 1844, "annotation_points": 47, "mean_latency_seconds": 3.183620818345317, "evaluation": "Raw score distribution and exact annotated-point scores only. No unlabeled-frame negatives or PR/F1.", "created_at": "2026-11-08T09:32:59.733707+00:00"}, "comparison": {"episodes": 20, "paired_frames": 1824, "changed": 281, "increased": 38, "decreased": 243, "baseline_histogram": {"1": 1367, "5": 456, "4": 1}, "new_histogram": {"1": 1406, "4": 194, "5": 224}, "diagnostic": [{"episode_id": "kujiale_0113_66_1", "frame": 84, "new": 1, "baseline": 1}], "interpretation": "Score changes only, not accuracy gains; user-selected diagnostic is development data."}, "publication_records": ["/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/outputs/visualization_publishing/publish_20261108_093423_410947/publication.json"], "published_at": "2026-11-08T09:34:56.081204+00:00"}

2026-11-08：[lite_v003 单帧诊断](crossing_checkpoint/lite_v003/README.md)完成。仅在v002 prompt加入“短距离侧向转弯不要求与当前朝向平行”，对`kujiale_0113_1_4` frame 56只调用1次；仍返回1分且理由与v002相同。未更新最优版本，不启动整批。

2026-11-08：[lite_v004 单帧诊断](crossing_checkpoint/lite_v004/README.md)完成。以`best_v001`为底稿，仅加入逐方向显式检查（前方、左侧、右侧、来路，各方向可含多个候选支路）；对`kujiale_0257_11_2` frame 26只调用1次，仍返回1分。未更新最优版本，不启动整批。

2026-11-08：[lite_v005 单帧诊断](crossing_checkpoint/lite_v005/README.md)完成。进一步展开逐方向证据检查，要求各方向枚举多个入口并在全部检查后评分；`kujiale_0257_11_2` frame 26仍返回1分。未更新最优版本，不启动整批。

2026-11-08：[lite_v006 双帧诊断](crossing_checkpoint/lite_v006/README.md)完成。显式要求怀疑墙边、门框、柜体或画面边界后的空间延伸；`kujiale_0207_14_4` F58、F96均仍返回1分。未更新最优版本，不启动整批。

2026-11-08：[lite_v007 双帧诊断](crossing_checkpoint/lite_v007/README.md)完成。进一步规定受限视野不能直接判成墙壁，只有明确封闭才能支持1分；`kujiale_0207_14_4` F58、F96仍均为1分。未更新最优版本，不启动整批。

2026-11-08：[lite_v012 候选与控制面板](crossing_checkpoint/lite_v012/README.md)完成。门洞内部延续及受限侧面默认候选规则使F58=2、F96=3、F105=1；47个人工标注帧 `>=3` 从25增至30，20个稳定性控制帧中3个升至2、0个达到3以上。出现可测效果，尚未更新最优版本。

2026-11-08：[JEV Noul v002 完整61条](crossing_checkpoint/jev_noul_v002/README.md)完成。首轮按用户要求1000 worker运行，API高并发传输故障产生371条失败并导致进程池收尾阻塞；5007条成功结果保留，371条以100并发补跑全部成功。最终5378/5378有效、0失败。网页以Qwen同一轨迹对照Qwen 1–5分和JEV回退概率，路径颜色深浅表示数值高低，地图仅保留路线与机器人位置。[在线入口](http://134.175.18.101/vln/jev_noul_v002_full61_vs_qwen_20261108_02/jev_noul_vs_qwen.html)。

2026-11-08：[JEV Noul v003](crossing_checkpoint/jev_noul_v003/README.md)邻近候选回退点prompt已在`kujiale_0123_fix_15_3`完成90/90全观测、90进程同时判断。新版平均概率0.317，上一版0.223；80帧更高、8帧更低、2帧相同。网页地图仅绘制同一Qwen轨迹上按概率深浅染色的两条路线和机器人位置。[在线对照](http://134.175.18.101/vln/jev_noul_v003_kujiale_0123_fix_15_3_20261108_01/jev_noul_v002_vs_v003.html)。

2026-11-08：[JEV Noul v004](crossing_checkpoint/jev_noul_v004/README.md)精简邻近回退点prompt在`kujiale_0123_fix_15_3`和`kujiale_0257_13_4`完成188/188有效判断，并补齐第二条轨迹v003对照。两版各188/188有效；v003平均概率0.388、v004为0.446。网页可切换两条轨迹，仅显示同一Qwen轨迹的概率深浅路线与机器人位置。[在线对照](http://134.175.18.101/vln/jev_noul_v004_two_cases_20261108_01/jev_noul_v003_vs_v004.html)。

2026-11-08：[JEV Noul v004十条新增轨迹](crossing_checkpoint/jev_noul_v004/run_20261108_03_ten_final/README.md)完成862/862有效判断；最多200并发worker，首轮3个空响应以3并发补跑成功。与v002相比平均回退概率0.380→0.495，753帧升高、91帧降低、18帧相同。网页可切换10条轨迹，地图仅保留同一Qwen轨迹的概率深浅路线和机器人位置。[在线对照](http://134.175.18.101/vln/jev_noul_v004_ten_cases_20261108_01/jev_noul_v002_vs_v004.html)。

2026-11-08：用户指定 `jev_noul_v004` 为**当前最好 JEV 版本**，指针为
`experiments/crossing_checkpoint/current_jev_version.json`。该状态与Qwen当前最优
版本1分开记录，不覆盖Qwen `current_best.json`。

2026-11-08：[v004与最初Qwen4B 12条轨迹对照](crossing_checkpoint/jev_noul_v004/combined12_qwen/README.md)已发布。合并v004全部12条已运行轨迹，1050/1050个同帧结果；Qwen平均分1.891、JEV平均概率0.486。网页仅显示同一Qwen轨迹的两条概率深浅路线与机器人位置。[在线对照](http://134.175.18.101/vln/jev_noul_v004_vs_qwen4b_12cases_20261108_01/jev_noul_v004_vs_qwen4b.html)。

2026-11-09：[v004概率增强可视化](crossing_checkpoint/jev_noul_v004/filtering/README.md)完成。折线图支持Gaussian、EMA、Moving Average、离线Relative Prominence和Streaming Prominence，统一N=3..31窗口及D=0..5最大延迟，原始两线可独立勾选。流式突出度只使用过去及最多D个未来观测，达到i+D后冻结历史。所有增强只改变图表，不改地图或原始结果。[在线增强版](http://134.175.18.101/vln/jev_noul_v004_vs_qwen4b_12cases_filters_20261109_01/jev_noul_v004_vs_qwen4b.html)。

2026-11-09：用户指定 **v004 prompt + Streaming Prominence（N=7,D=5）** 为当前
最好 JEV 流水线。滤波版本登记为`jev_noul_v004_filter_v001`，指针为
`experiments/crossing_checkpoint/current_jev_version.json`。其余滤波保留为对照，
该指定不代表独立准确率结论。

2026-11-09：[流式突出度横轴采样](crossing_checkpoint/jev_noul_v004/sampling/README.md)完成。流式曲线勾选后，按高点0.6/低峰0.18、相对峰谷差0.03、节点间距3帧、最短3帧平台中心起每5帧采样，在波形横轴绘制圆点、竖虚线和S编号；新增地图勾选项可同步显示节点。修复开头短平台漏采，`kujiale_0207_41_0` 在N=5时首峰F3已采样。不调用大模型、不改变路线或原始结果。[在线采样页](http://134.175.18.101/vln/jev_noul_v004_vs_qwen4b_12cases_nodes_20261109_04/jev_noul_v004_vs_qwen4b.html)。

2026-11-17：[偏航与语义进度 v003 / 34案例网页发布](deviation_progress/v003/run_20261112_05/exports/web_20261117_01/README.md)完成：[在线查看](http://134.175.18.101/vln/jev_deviation_progress_v003_34cases_web_20261117_01/index.html)。按最新指令发布原本地结果，199节点、33偏航区间，修复字体缺字，原判断不变；本地双语/图片/交互及3288文件远端哈希、公网HTTP200通过，无新模型或导航。
2026-11-22 [H1 历史动作逆向回退与直接 reset 的 30 例配对物理验证](inverse_rollback/v001/run_20261122_02/README.md)。种子 2，使用 v006 ±70° 批次的冻结报警点和回退目标。


2026-12-30 06:29 UTC · [V3-B 双专家补充评测](agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01/README.md)退出，保留已评分记录，已评分 321/400。调度记录 1127987。

2026-12-30 07:36 UTC · [V3-B 双专家补充评测](agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01/README.md)完成，已评分 400/400。调度记录 1152016。

[StreamVLN Recovery 记忆消融](agent_recovery/codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md) · 2026-12-30 11:01 UTC · 消融调度记录 1195240，完成，已评分 300/300。

[自建 Harness 500 条](agent_recovery/api_branch_v001/run_20261230_v3b_500_01/README.md) · 2026-12-30 11:01 UTC · API V3-B 调度记录 1499635，已中断 3/500。

2026-12-30 21:55 UTC · [自建 Harness V3-B RxR D、E 追加评测](agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01/README.md)完成，已评分 600/600。调度记录 1609470。

[自建 Harness 500 条](agent_recovery/api_branch_v001/run_20261230_v3b_500_01/README.md) · 2026-12-30 21:56 UTC · API V3-B 调度记录 1578823，已完成 500/500。
