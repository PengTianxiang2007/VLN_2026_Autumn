# 外部 Agent 独立 R2R 纠错

[双模型 OpenNav、RxR 补跑](api_branch_v004/run_20270101_repair_01/README.md) 已登记，v004 无 RSI 800 条、原版 700 条，单独保存。

[ASENA × GPT-6.2-Sol 无 RSI 消融](api_branch_v004/run_20270101_asena_sol150_01/README.md)已完成。R2R-CE val_unseen 固定 150 条，七组消融共 1,050 条，29 个干预点共 145 条接续。

2026-12-31 07:14 UTC · **[当前暂定版 · 无 RSI 的 V3-B](api_branch_v004/README.md)** 已登记为 `api_branch_v004`。[版本索引](current_provisional.json) · [锁定清单](api_branch_v004/locked.json) · 本地 Git 标签 `recovery-v3b-api-provisional-20261231`。本次固定修复后的代码和评测协议，历史成绩仍归原版本。

2026-12-31 02:19 UTC · [R2R 配对评测](api_branch_v003/run_20261230_v3b_r2r300_01/README.md)完成 600 对，StreamVLN 176→203，ASENA 200→221，各 300 条。加上 [RxR D、E](api_branch_v001/run_20261230_v3b_rxr_de_01/README.md) 共 1,200 对。两条 RxR 中断均补评，R2R 无中断。两批交接时保留全部八张卡，最终队列清空后确认本轮进程已退出。R2R 使用逐任务随机状态修复，RxR 沿用旧快照。

2026-12-30 21:56 UTC · [RxR D、E](api_branch_v001/run_20261230_v3b_rxr_de_01/README.md) 完成 600/600。StreamVLN 168→224，ASENA 198→248，各 300 条。两条技术中断已补评。[R2R 配对评测](api_branch_v003/run_20261230_v3b_r2r300_01/README.md)已接续全部八张卡，使用逐任务随机状态，先测两组原版。

2026-12-30 19:38 UTC · [StreamVLN 与 ASENA 的 R2R-300 配对评测](api_branch_v003/run_20261230_v3b_r2r300_01/README.md)已在本机排队。RxR D、E 共 600 条全部评分后启动，保持四组 GPU 交接。两个专家使用相同 300 条新轨迹，先测无干预原版，再用 V3-B。StreamVLN 提示词按任务隔离。本机监护每 10 秒检查任务。

2026-12-30 19:18 UTC · [RxR D、E 600 条继续运行](api_branch_v001/run_20261230_v3b_rxr_de_01/handover/README.md)。重复偏航版已停止。后续 StreamVLN 评测使用逐任务独立的提示词随机序列，交还或切换常驻模型时延续原序列。

2026-12-30 18:38 UTC · [DualVLN 已接入三种运行模式](../../backbone/dualvln/README.md)。完整双系统通过真实 GPU 交还测试，任务 824 的原生和并行监督动作逐步一致。[验证记录](dualvln_v001/run_20261230_integration_01/README.md)。尚未进行该专家的批量评测。

2026-12-30 18:32 UTC · [新版 RxR-150 分组接续](api_branch_v002/run_20261230_repeat_rxr150_01/README.md)按每个专家自己的 OpenNav-100 完成时间交接。ASENA 已完成，18:32:36 UTC 使用原两对服务开始 RxR-150。StreamVLN 完成后接同一批 RxR，最后才归还给 RxR D/E。此前串行和整批交还安排已更新。[DualVLN 接入验证](dualvln_v001/run_20261230_integration_01/README.md)已跑通真实权重、双视角、局部动作和重置交还。

2026-12-30 17:47 UTC · [OpenNav-100 双专家并行](api_branch_v002/run_20261230_repeat_open200_01/parallel/README.md)。用户已改为两组同时运行，StreamVLN 使用 4/7、6/1，ASENA 使用 0/2、5/3，全部模型保持常驻。ASENA 实际进度参看 parallel/status.json 和两组配对表。下文串行安排仅为历史记录。

2026-12-30 17:25 UTC · [OpenNav-100 再次确认偏航直接物理接管](api_branch_v002/run_20261230_repeat_open200_01/README.md)已进入交接队列。仅同一任务的第二次及以后明确 deviation 省略恢复选择。复用全部八卡常驻服务，先 StreamVLN 100 条，全部评分后 ASENA 100 条，之后接续 RxR D、E。暂定版独立保留。

2026-12-30 17:12 UTC · [上一版无 RSI 的 V3-B](api_branch_v001/README.md) 已固定。[历史锁定清单](api_branch_v001/locked.json)。完整 MDW，单会话三阶段，自主选图，最多 15 路并发恢复。本地 Git 标签为 `recovery-v3b-api-provisional-20261230`。

2026-12-30 17:00 UTC · [自建 Harness V3-B 俯视回放](api_branch_v001/run_20261230_v3b_500_01/exports/map200_01/README.md)已[发布 200 条](http://134.175.18.101/vln/v3b_api_recovery_map200_web_20261230_01/index.html)。从前批 500 条中选取 StreamVLN 120 条、ASENA 80 条，含全部 146 条接管。仅展示地图，支持原版与 V3-B 逐步对比。

2026-12-30 16:33 UTC · [自建 Harness 600 条常驻交接](api_branch_v001/run_20261230_v3b_rxr_de_01/handover/README.md)。前批 500/500 已全部评分。GPU 2、3 及 0、5 随早结束的进程退出，剩余 GPU 6、1 和 4、7 的导航与监督模型均直接接续。已取得新批首条评分。StreamVLN 先跑，ASENA 等待可用卡对。

2026-12-30 15:11 UTC · [自建 Harness V3-B 追加 600 条](api_branch_v001/run_20261230_v3b_rxr_de_01/README.md)已排队。按最新要求等 500 条全部正式评分后再跑 StreamVLN、ASENA 各 300 条，沿用 RxR D、E 各 150 条。自建 API 直连 Sol high，最多 15 路 Recovery。旧版 Codex 队列保持停止。

2026-12-30 12:36 UTC · [V3-B 500 条追加 GPU](api_branch_v001/run_20261230_v3b_500_01/scale_out/README.md)。保留 GPU 4、7 运行 StreamVLN OpenNav，GPU 1、6 加入 ASENA RxR F。两组共用原调度池，继续检查余下卡对。已注册的全部常驻服务见输出目录 `concurrency.json` 的 `residents`。

2026-12-30 12:28 UTC · [V3-B 自建 Harness 500 条](api_branch_v001/run_20261230_v3b_500_01/README.md)按用户要求从 3/500 续跑。Codebot 直连已通过两次真实报警复核。先启动 StreamVLN OpenNav，其他组按空闲 GPU 对自动加入，最多并发 15 个恢复会话。RxR D、E 600 条仍取消。

2026-12-30 11:01 UTC · [StreamVLN 三组记忆消融](codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)已完成 300/300。[V3-B 自建 Harness](api_branch_v001/run_20261230_v3b_500_01/README.md)在 Codebot 连接中断后按用户要求停止，保留 3/500 条正式评分。这三条均未触发 Recovery，不能据此评估恢复效果。8 张 GPU 已释放，自动续跑已关闭。RxR D、E 共 600 条仍取消。

2026-12-30 08:27 UTC · [V3-B 自建 Harness 500 条](api_branch_v001/run_20261230_v3b_500_01/README.md)已登记并排队。三组记忆消融全部正式评分后自动启动。StreamVLN、ASENA 各跑 OpenNav 100 与 RxR F 150，完整 MDW，直连 Sol high，最多 15 个并发恢复会话。此前取消的 RxR D、E 600 条保持取消。

2026-12-30 08:16 UTC · [Codebot 直连 15 并发测速](branch_recovery_v003/run_20261230_api_latency_02/README.md)完成。15 个同任务图文对照，单次均值从 13.30 秒增至 13.96 秒，整批从 199.55 秒降至 21.67 秒。30 次调用全部成功，未见 429。

2026-12-30 08:08 UTC · [Codebot 直连与 Dove 复测](branch_recovery_v003/run_20261230_api_latency_01/README.md)完成。同凭据、同两条 18 图首报，直连平均从 72.83 秒降到 12.55 秒，本次代理为 33.39 秒。短文本各 5 次，图文各 2 次，全部成功。

2026-12-30 07:55 UTC · [OpenNav-100 三组消融效率记录](codex_branch_v002/run_20261230_v3b_opennav_memory_01/efficiency/README.md)已从第一条回补。独立进程每分钟按复核、选路、执行统计工具、图像、Token 和耗时，Qwen 监督单列，附同任务和种子的完整 V3-B 对照。原实验配置不变。

2026-12-30 07:45 UTC · 已取消 [RxR D、E 600 条](codex_branch_v002/run_20261230_v3b_rxr_de_02/README.md)，未启动。当前 [StreamVLN 三组记忆消融](codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)继续运行。

2026-12-30 07:38 UTC · [StreamVLN OpenNav-100 三组记忆消融](codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)已启动。首轮 8 张 GPU 组成 4 对，均已开始处理任务。

2026-12-30 07:35 UTC · 更新调度顺序。[首批 400 条](codex_branch_v002/run_20261230_v3b_transfer_01/README.md)全部评分后，先跑 [StreamVLN 三组记忆消融 300 条](codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)，随后跑 [RxR D、E 两种专家共 600 条](codex_branch_v002/run_20261230_v3b_rxr_de_02/README.md)。

2026-12-30 07:15 UTC · [StreamVLN V3-B RxR F 接管回放](http://134.175.18.101/vln/streamvln_v3b_rxrf_recovery30_web_20261230_01/index.html)已发布。按最终结果选择 22 条成功、8 条失败，含 39 次原地改写、17 次物理接管。[样本、核验和离线包](codex_branch_v002/run_20261230_v3b_transfer_01/stream_rxr150/exports/recovery30_01/README.md)。

2026-12-30 06:45 UTC · [StreamVLN Recovery 记忆消融](codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md)已登记，待 400 条与 600 条全量评分后，按禁读时空、禁读进度、两者均禁读各跑同一批 OpenNav-100。监督和记忆构建完整保留。

2026-12-30 06:24 UTC · [V3-B 共享专家](codex_branch_v002/run_20261230_v3b_transfer_02/README.md)按任务边界接续 400 条的未完成部分。[后续 D、E 两组共 600 条](codex_branch_v002/run_20261230_v3b_rxr_de_02/README.md)使用相同调度，仍等待前批全量评分。Codex 并发上限 10，记录限流和分阶段耗时。

2026-12-30 04:07 UTC · [V3-B RxR D、E 追加评测](codex_branch_v002/run_20261230_v3b_rxr_de_01/README.md)已登记，等待前一批 400 条全部正式评分。ASENA 与 StreamVLN 各跑 300 条相同的 RxR D、E 任务，共 600 条。沿用 V3-B 普通速度与四对空闲 GPU 的并行上限。

2026-12-30 03:00 UTC · [V3-B 双专家补充评测](codex_branch_v002/run_20261230_v3b_transfer_01/README.md)已并行启动，4 对常驻进程。ASENA OpenNav-100、ASENA RxR F 150、StreamVLN RxR F 150 均已取得首条正式评分。

2026-12-30 02:57 UTC · [V3-B 双专家补充评测](codex_branch_v002/run_20261230_v3b_transfer_01/README.md)已登记。ASENA OpenNav-100 及两位专家各 150 条 RxR F，共 400 条。沿用 B 原提示、普通速度和完整 MDW。

2026-12-30 02:41 UTC · [Codex V3 提示迭代](codex_branch_v002/run_20261229_v3_prompt_01/README.md)已完成。B 普通速度 68/100，平均 SPL 0.4998，救回 19 条，误伤 3 条。首轮 V3 Fast 64/100、0.4722，T2 67/100、0.5297，原版 52/100、0.4558。确认组 B 为 35/50。无技术中断，进程均已退出。本次仅冻结实验候选。

2026-12-30 01:24 UTC · [Codex V3 提示迭代](codex_branch_v002/run_20261229_v3_prompt_01/README.md)开发筛选完毕，候选 B 在同批 31 条上为 19/31、SPL 0.3862，误伤 1 条。已冻结 B 并启动独立 100 条 OpenNav-100，普通速度，无开发轨迹复用。

2026-12-30 00:53 UTC · [Codex V3 提示迭代](codex_branch_v002/run_20261229_v3_prompt_01/README.md)完成 B、C、D 三款提示的 31 条配对开发评测，分别成功 19、16、19 条。B 的误伤少于 D。已启动最后一个开发候选 E，之后冻结一版做全量评测。

2026-12-29 23:51 UTC · [Codex V3 提示迭代](codex_branch_v002/run_20261229_v3_prompt_01/README.md)在 31 条开发样本上，B 成功 19 条，首轮 V3 和 T2 均为 17 条，原版 14 条。C 已登记并启动，使用同一批任务。

2026-12-29 22:52 UTC · [Codex 首轮三组](codex_branch_v001/run_20261229_stream_three_01/README.md)已完成 300 条，V1、V2、V3 分别成功 66、64、64 条。[V3 提示迭代](codex_branch_v002/run_20261229_v3_prompt_01/README.md)已登记，普通速度，模型主动选帧，开发组和确认组分开。

2026-12-29 18:47 UTC · [原生 Codex 三组 StreamVLN](codex_branch_v001/run_20261229_stream_three_01/README.md)已并行启动。OpenNav-100 每组 100 条，使用同一 Sol high Fast、MDW 和 v003 规则，分别采用独立会话、共享会话两轮和共享会话三轮。

2026-12-29 18:42 UTC · [Recovery v003 双专家 200 条](branch_recovery_v003/run_20261229_opennav200_02/README.md)已按用户要求取消，保留 23 条正式评分和 4 条在途记录。

2026-12-29 18:32 UTC · [Recovery v003 直连测速第二轮](branch_recovery_v003/run_20261229_api_latency_02/README.md)完成。新凭据的 5/5 次短文本和 2/2 次图文请求成功，图文平均 72.8 秒，其中 85.9% 用于发送。

2026-12-29 18:17 UTC · [Recovery v003 双专家 200 条续跑](branch_recovery_v003/run_20261229_opennav200_02/README.md)已启动。两个阶段均放宽超时与重试，按专家分别接续。

2026-12-29 · [Recovery v003 独立 API 测速](branch_recovery_v003/run_20261229_api_latency_01/README.md)完成。两次成功图文复测的发送耗时合计占 82.1%，另两次发送超时。

2026-12-29 17:56 UTC · [Recovery v003 双专家 200 条](branch_recovery_v003/run_20261229_opennav200_01/README.md)已启动。两份 OpenNav-100 从头独立评测，使用 MDW 异步监督、V1 复核和 T2 取图。

2026-12-29 · [Recovery v003 · T2 取图与动作反馈](branch_recovery_v003/README.md)为当前工作版本。首次请求为纯文字，随后可用空列表或指定帧号查图。转向与前进逐步返回图片。15 项离线测试通过。

2026-12-29 · [Recovery v002 主动选图](branch_recovery_v002/README.md)第一步沿用 V1，第二步首次请求为纯文字，模型用 `observe` 指定帧号。旧版选图和运行快照保留。StreamVLN 与 ASENA 的 v001 队列已停止。

2026-12-29 · [ASENA + MDW 并行监督 + Recovery 暂定版 v001 · OpenNav-100](branch_recovery_v001/run_20261229_asena_opennav100_01/README.md) 已新增一个 ASENA 工作进程的独立队列，10:33 UTC 启动本机排队。与 StreamVLN 共用同一实验协议，分别按各自原版配对。

2026-12-29 · [StreamVLN + MDW 并行监督 + Recovery 暂定版 v001 · OpenNav-100](branch_recovery_v001/run_20261229_stream_opennav100_01/README.md) 已整合为单一入口，09:19 UTC 启动本机等待队列，按同 ID、seed 与原版 R2 配对。

2026-12-29 · **[Recovery 暂定版 · v001](branch_recovery_v001/README.md)** 第一步保留固定 V1。仅误报放行，偏航和证据不足均进入恢复。单次接管不限动作数和工具调用次数。正确支路可见时优先原地改写，不可见或距离过远易混淆时物理回退，对准后重写并交还。10 项模拟测试通过，两条历史首报输入与 V1 一致。尚未进行在线导航评测。

2026-12-29 · **[Recovery 第一步已固定为 V1](alarm_review_v001/run_20261229_opennav100_mdw_once18_01/README.md)**。MDW 完整版首报快照，gpt-6.2-sol high 直连，最多 18 张图，单次调用只返回复核结论。121 条首报中，按原生导航最终成败衡量，成功判偏航 15/53，失败误放行 20/68。V2 与 Astra 保留作对照。

2026-12-29 · [Recovery 复核 V2](alarm_review_v001/run_20261229_opennav100_mdw_once24_v2_01/README.md) 已完成 121/121，Sol high 直连，10 个进程，每条最多 24 张图。按原生导航最终成败衡量，V1 和 V2 成功判偏航分别为 15/53、14/53，失败误放行分别为 20/68、19/68，判断正确数分别为 86 和 88。原版及两版离线复核 SR 均为 125/200（62.5%），平均 SPL 均为 0.572416。

2026-12-29 · [Astra high 单次复核](alarm_review_v001/run_20261229_opennav100_mdw_once18_astra_01/README.md) 完成 121/121，10 个进程直连，输入与 V1 一致。按原生成败衡量，成功判偏航从 Sol 的 15/53 降至 Astra 的 14/53，失败判误报从 20/68 增至 22/68。原版与两种离线复核 SR 均为 125/200（62.5%），平均 SPL 均为 0.572416。

2026-12-29 · [MDW 仅提交结论的复核](alarm_review_v001/run_20261229_opennav100_mdw_verdict20_01/README.md) 20 个进程直连，121 条首报全部完成。按原生成败衡量，判断正确数从 87 增至 91，平均 token 用量减少 62.7%。原版与离线复核 SR 均为 125/200（62.5%），平均 SPL 均为 0.572416。

2026-12-29 · [OpenNav-100 首报复核直连补齐](alarm_review_v001/run_20261229_opennav100_mdw_direct15_01/README.md) 已完成。保留 22 条原判，15 个进程直连补齐 99 条，79 条未报警。按原生成败衡量，首报判断正确数从 68/121 增至 87/121，拟停增加 20 条，途中减少 1 条。原版与离线复核 SR 均为 125/200（62.5%），平均 SPL 均为 0.572416。

2026-12-29 · [MDW 首报复核直连测速](alarm_review_v001/run_20261229_opennav100_mdw_direct6_01/README.md) 已完成 6/6，6 个进程共用时 53.09 秒。相同首报的平均耗时从代理的 187.07 秒降至直连的 42.12 秒，6 条结论一致。

2026-12-29 · [OpenNav-100 首次报警离线复核](alarm_review_v001/run_20261229_opennav100_mdw_01/README.md) 已按用户要求停止，MDW 完整版与 Codebot Sol high 完成 22/121 条首报，6 条中断，93 条未启动，另 79 条无报警。不续跑。

2026-12-26 · [EvoRecoveryNav v002](evo_recovery_v002/README.md) 截至 2026-12-27 12:17 UTC，实验 64 的 OpenNav-100 同 M192 对照完成。原版 52/100（SPL 0.4558），机械回退冷启 55/100（0.4285），补本题历史 54/100（0.4299），原 V2 主动恢复 69/100（0.5492）。两项楼宇检验校正后 p 均为 0.25。400 条轨迹已复核，5 张卡全部释放。其余研究保持暂停。

2026-12-22 · [StreamVLN 第一层 RSI，OpenNav 开发集 50 条](evo_recovery_v001/run_20261222_rsi50_01/README.md) 已启动。固定 50 条，G0 至 G4 各跑一轮。Codebot Sol high 在线恢复，个人 Codex Astra xhigh 整轮复盘并更新 R1–R5。进展按输出 status.json 与各代 scored.json 汇总。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](evo_recovery_v001/run_20261221_async20_success_01/README.md) 预选原版成功 20 条，全部再次成功。扣除 STOP 相关等待，平均途中等待 9.92 秒，增幅 46.05%。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](evo_recovery_v001/run_20261221_async40_01/README.md) 40 条计划已取消，未进入评测。

2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery](evo_recovery_v001/run_20261221_async10_01/README.md) OpenNav-100 前 10 条已完成。原版与异步版均为 3/10（30%），平均 SPL 0.260090。49 个普通窗口均与移动重叠，43 次等到下一检查点。

2026-12-18 · [M192 在线恢复与冻结专家交还](evo_recovery_v001/run_20261218_m192_01/README.md) 已按用户要求停止迭代。H9 在开发区 50 个任务 × 双专家中，原版 63/100（63%，平均 SPL 0.572275），恢复后 69/100（69%，平均 SPL 0.597599），救回 7、误伤 1。未启动恢复留出评测。

2026-12-16 · [EvoRecoveryNav v001](evo_recovery_v001/README.md) 新增单任务监督、最小干预、同前缀配对和盲验收。未加载跨任务记忆。见[专家适配验证](evo_recovery_v001/run_20261216_adapters_01/README.md)。

[ASENA + 自建 Harness，单队列三进程评测](opennav100/run_20261213_terra_w7_shared_01/README.md) 于 2026-12-13 10:56 UTC 因 Terra 账号额度不足中断，GPU 已释放。冻结 W7，已评分 93/100。原版 ASENA 为 73/93（78.49%）、SPL 0.7332，自建版 80/93（86.02%）、0.7737，Codex 第八轮 81/93（87.10%）、0.7732。剩余 7 个任务待续跑。

[ASENA · Sol 六轮 RSI](opennav100/run_20261212_asena_sol_xhigh_rsi6/README.md) 2026-12-12 21:17 UTC 完成六轮，本组 ASENA 和 Qwen 均已释放。第 6 轮成功 86/100（86%），平均 SPL 0.7627。同批 ASENA 原版成功 76/100（76%），平均 SPL 0.7063。

[ASENA-VLN-4B · OpenNav100 Terra RSI](opennav100/run_20261212_asena_rsi6/README.md) 2026-12-12 18:40 UTC 完成全部十轮。第 10 轮成功 86/100（86%），平均 SPL 0.7482。第 8 轮两项最高，成功 88/100（88%），平均 SPL 0.7579。同批 ASENA 原版成功 76/100（76%），平均 SPL 0.7063。

[OpenNav100 十轮 RSI v2，仅用成功标签复盘](opennav100/run_20261212_success_only_rsi6/README.md) 已于 2026-12-12 UTC 暂停在第 7 轮，45 例已评分，剩余 55 例保留在队列。

[OpenNav100 六轮 RSI](opennav100/run_20261212_terra_fast_rsi6/README.md) 已于 2026-12-12 08:21 UTC 按用户要求停止，保留原始输出。

[RxR 独立 recovery harness 与 DeepSeek 单例验证](rxr_harness_v001/README.md)

[自建 harness 的三条 DeepSeek 预算终止记录与补评](rxr_harness_v001/run_20261203_direct_deepseek_budget_debug3_01/README.md)。

2026-11-21 [Recovery 两阶段同模型对照 · v006 全部 47 例](branch_instruction_v001/run_20261121_02_paired47/README.md)完成。Qwen 两阶段生成 43 条指令，DeepSeek 两阶段生成 45 条；各 47 份有效回答。[双语对照回放](http://134.175.18.101/vln/recovery_instruction_v001_paired47_web_20261121_01/index.html)已发布。

2026-11-21 [Recovery 第二次调用 v001 · DeepSeek 十例](branch_instruction_v001/run_20261121_01/README.md)完成。十例各输出一条替代支路和一句 8–12 词的英文局部指令，全部排除第一次匹配的已走支路。仅做离线指令生成。[双语回放](http://134.175.18.101/vln/recovery_instruction_v001_deepseek10_web_20261121_02/index.html)已发布。

2026-11-21 [DeepSeek v1 全部 47 例](branch_review_v001/run_20261121_04_deepseek47/README.md)完成，45 例并行新跑、2 例复用，47 份原答格式有效，共 111 条支路。[统一对照网页](http://134.175.18.101/vln/recovery_branch_models_v006_47_web_20261121_02/index.html)已发布，支持勾选模型，回放标记仅取 v006 有效节点。

2026-11-21 [Recovery v1.1 两例试跑](branch_review_v001.1/run_20261121_01/README.md)完成。逐视图候选和跨视图分组可追溯；Qwen 在 C50、C07 均合并了右视图候选，未保留独立右支路。GPU3 原服务已回到待用状态。

2026-11-21 [DeepSeek 两例并行复核](branch_review_v001/run_20261121_03_deepseek2/README.md)完成。v006 C50、C07 复用原七图和 Prompt，两例均返回格式有效的结果，且均列出右前方支路。

2026-11-21 10:43 UTC，[v006 全部回退节点的第一次调用](branch_review_v001/run_20261121_02_all47/README.md)完成。已处理 47/47 个回退节点，其中新增 37 例、复用 10 例。格式有效 47 例，共列出 101 条支路，匹配到此前所走支路 47 例、模型回答不确定 0 例。

2026-11-21 09:20 UTC，[Recovery 第一次调用 v001 十例](branch_review_v001/run_20261121_01/README.md)完成：按用户指定使用 v006 的 C42、C46、C49、C50、C07、C05、C09、C10、C20、C21，GPU3 Qwen27B，每例固定七图且不输入任务指令。10/10 格式有效，模型共列 24 条支路、10 次 identified；无准确率评分。没有第二次指令调用或导航，GPU3 模型按要求继续保留。[双语可视化已发布](http://134.175.18.101/vln/recovery_branch_review_v001_ten_web_20261121_02/index.html)，支路清单、此前所走支路与七图证据醒目展示，附完整离线包。

2026-11-21：[Recovery 第一次调用 v001](branch_review_v001/README.md)已整理为独立草稿：节点 ±70°／0° 三图，加 C+2、+5、+8、+10 四张原生前视，共七图；一次识别当前直接可选支路和此前已走支路，明确排除建立在另一项选择之上的后续分叉。中英文 Prompt、输入协议与输出 Schema 已保存。用户明确本次只编写版本，不运行模型；第二次 R2R 指令调用尚未定义。

**当前最优 prompt：v007（用户于2026-11-08指定）。** [英文](r2r_v007/prompt_en.txt) · [中文](r2r_v007/prompt_zh.txt) · [七例运行结果](r2r_v007/run_20261108_01/README.md) · [版本索引](current_best.json)。此标记针对指令生成审阅，未验证实际恢复导航；后续以此版为当前参考，不自动重跑。

[首版七例部署](r2r_v001/run_20261107_01/README.md)：复用选路，清空StreamVLN记忆，局部任务。

2026-11-07：用户明确停止七例v001部署队列，原因是指令过长并延伸至房间/后续路线；向已核验主管1855535发送SIGTERM。旧七条结果保留且不执行。新最小局部纠正prompt见 experiments/agent_recovery/r2r_v002/，仅方向输入，未调用模型或导航，不自动重启。

2026-11-07：局部纠正prompt v003已保存于 experiments/agent_recovery/r2r_v003/，限制关键分支纠正的移动范围，允许必要的靠近＋转向＋少量前进；取代v002机械方向映射，仅文本修改，无模型或导航运行，v001保持取消。

2026-11-07：用户授权v003七例局部纠正prompt生成，准备后台运行；记录 experiments/agent_recovery/r2r_v003/run_20261107_01/README.md。Qwen27B、原选路＋C帧画面，7次请求，无导航/仿真。

2026-11-07：v004局部导航prompt已保存于 experiments/agent_recovery/r2r_v004/，仅当前画面＋已选方向＋局部入口描述，删除原任务路线字段、实验背景与固定动作示例。仅供审阅，无模型/仿真调用；旧运行器未接入新版。

2026-11-07：v005七例新prompt生成已准备后台资源等待；见 experiments/agent_recovery/r2r_v005/run_20261107_01/README.md。使用C画面＋原选择方向＋分支视觉landmark，不传任务或旧route_description；当前无可准入GPU，等待24小时以内，未运行模型/导航。

2026-11-07：按用户要求准备v005 Qwen3-4B现有服务文字版七例；接口HTTP401，自动审批拒绝读取他人凭据，推理0/7。见 experiments/agent_recovery/r2r_v005/run_20261107_02_qwen4b_text/README.md。原27B资源等待队列保留。

2026-11-07：用户切换DeepSeek多模态，v005/run_20261107_03_deepseek准备七进程并行，复用原图文输入。原Qwen27B资源等待队列已停止；Qwen4B未调用。密钥仅内存传递，无导航或仿真。

2026-11-07：v006 DeepSeek七例多模态新prompt对比已准备，除prompt外请求逐项一致；见 experiments/agent_recovery/r2r_v006/run_20261107_01/README.md。七进程各一次，无导航/仿真。

2026-11-08：v007最新简短prompt七例DeepSeek图文并行准备完成，仅更换prompt；见 experiments/agent_recovery/r2r_v007/run_20261108_01/README.md。无导航/仿真，v006保留。

2026-11-08：v007全量34点/33轨迹重新生成已准备，34独立进程，全部新调用（含旧七例），DeepSeek多模态；见 experiments/agent_recovery/r2r_v007/run_20261108_02_all34/README.md。上游11/31格式问题保留，不重新选路；未启动导航/仿真。

2026-11-08：全量run_20261108_02_all34已完成34/34，实际请求重建/原答核验通过，34请求区间并行、worker全部退出。原七例重跑7/7一致；15方向表述与34移动终点待复核，无导航结果。

2026-12-30 06:29 UTC · [V3-B 双专家补充评测](codex_branch_v002/run_20261230_v3b_transfer_01/README.md)退出，保留已评分记录，已评分 321/400。调度记录 1127987。

2026-12-30 07:36 UTC · [V3-B 双专家补充评测](codex_branch_v002/run_20261230_v3b_transfer_01/README.md)完成，已评分 400/400。调度记录 1152016。

[StreamVLN Recovery 记忆消融](codex_branch_v002/run_20261230_v3b_opennav_memory_01/README.md) · 2026-12-30 11:01 UTC · 消融调度记录 1195240，完成，已评分 300/300。

[自建 Harness 500 条](api_branch_v001/run_20261230_v3b_500_01/README.md) · 2026-12-30 11:01 UTC · API V3-B 调度记录 1499635，已中断 3/500。

2026-12-30 21:55 UTC · [自建 Harness V3-B RxR D、E 追加评测](api_branch_v001/run_20261230_v3b_rxr_de_01/README.md)完成，已评分 600/600。调度记录 1609470。

[自建 Harness 500 条](api_branch_v001/run_20261230_v3b_500_01/README.md) · 2026-12-30 21:56 UTC · API V3-B 调度记录 1578823，已完成 500/500。
