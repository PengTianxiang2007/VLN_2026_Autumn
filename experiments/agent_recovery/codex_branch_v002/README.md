# Codex 三轮 Recovery 的提示迭代

2026-12-30 07:55 UTC · [OpenNav-100 三组消融效率记录](run_20261230_v3b_opennav_memory_01/efficiency/README.md)已从第一条回补。独立进程每分钟按复核、选路、执行统计工具、图像、Token 和耗时，Qwen 监督单列，附同任务和种子的完整 V3-B 对照。原实验配置不变。

2026-12-30 07:45 UTC · 已取消 [RxR D、E 600 条](run_20261230_v3b_rxr_de_02/README.md)，未启动。当前 [StreamVLN 三组记忆消融](run_20261230_v3b_opennav_memory_01/README.md)继续运行。

2026-12-30 07:38 UTC · [StreamVLN OpenNav-100 三组记忆消融](run_20261230_v3b_opennav_memory_01/README.md)已启动。首轮 8 张 GPU 组成 4 对，均已开始处理任务。

2026-12-30 07:35 UTC · 更新调度顺序。[首批 400 条](run_20261230_v3b_transfer_01/README.md)全部评分后，先跑 [StreamVLN 三组记忆消融 300 条](run_20261230_v3b_opennav_memory_01/README.md)，随后跑 [RxR D、E 两种专家共 600 条](run_20261230_v3b_rxr_de_02/README.md)。

2026-12-30 07:15 UTC · [StreamVLN V3-B RxR F 接管回放](http://134.175.18.101/vln/streamvln_v3b_rxrf_recovery30_web_20261230_01/index.html)已发布。按最终结果选择 22 条成功、8 条失败，含 39 次原地改写、17 次物理接管。[样本、核验和离线包](run_20261230_v3b_transfer_01/stream_rxr150/exports/recovery30_01/README.md)。

2026-12-30 06:45 UTC · [StreamVLN Recovery 记忆消融](run_20261230_v3b_opennav_memory_01/README.md)已登记，待 400 条与 600 条全量评分后，按禁读时空、禁读进度、两者均禁读各跑同一批 OpenNav-100。监督和记忆构建完整保留。

2026-12-30 06:24 UTC · [V3-B 共享专家](run_20261230_v3b_transfer_02/README.md)按任务边界接续 400 条的未完成部分。[后续 D、E 两组共 600 条](run_20261230_v3b_rxr_de_02/README.md)使用相同调度，仍等待前批全量评分。Codex 并发上限 10，记录限流和分阶段耗时。

2026-12-30 04:07 UTC · [V3-B RxR D、E 追加评测](run_20261230_v3b_rxr_de_01/README.md)已登记，等待前一批 400 条全部正式评分。ASENA 与 StreamVLN 各跑 300 条相同的 RxR D、E 任务，共 600 条。沿用 V3-B 普通速度与四对空闲 GPU 的并行上限。

2026-12-30 03:00 UTC · [V3-B 双专家补充评测](run_20261230_v3b_transfer_01/README.md)已并行启动，4 对常驻进程。ASENA OpenNav-100、ASENA RxR F 150、StreamVLN RxR F 150 均已取得首条正式评分。

2026-12-30 02:57 UTC · [V3-B 双专家补充评测](run_20261230_v3b_transfer_01/README.md)已登记。ASENA OpenNav-100 及两位专家各 150 条 RxR F，共 400 条。沿用 B 原提示、普通速度和完整 MDW。

2026-12-30 02:41 UTC · [Codex V3 提示迭代](run_20261229_v3_prompt_01/README.md)已完成。B 普通速度 68/100，平均 SPL 0.4998，救回 19 条，误伤 3 条。首轮 V3 Fast 64/100、0.4722，T2 67/100、0.5297，原版 52/100、0.4558。确认组 B 为 35/50。无技术中断，进程均已退出。本次仅冻结实验候选。

2026-12-30 01:24 UTC · [Codex V3 提示迭代](run_20261229_v3_prompt_01/README.md)开发筛选完毕，候选 B 在同批 31 条上为 19/31、SPL 0.3862，误伤 1 条。已冻结 B 并启动独立 100 条 OpenNav-100，普通速度，无开发轨迹复用。

2026-12-30 00:53 UTC · [Codex V3 提示迭代](run_20261229_v3_prompt_01/README.md)完成 B、C、D 三款提示的 31 条配对开发评测，分别成功 19、16、19 条。B 的误伤少于 D。已启动最后一个开发候选 E，之后冻结一版做全量评测。

2026-12-29 23:51 UTC · [Codex V3 提示迭代](run_20261229_v3_prompt_01/README.md)在 31 条开发样本上，B 成功 19 条，首轮 V3 和 T2 均为 17 条，原版 14 条。C 已登记并启动，使用同一批任务。

从 [V3 首轮](../codex_branch_v001/README.md)独立开展[开发与确认评测](run_20261229_v3_prompt_01/README.md)。不改变已固定的复核 V1 和 v003，也不改变历史结果。

2026-12-30 06:29 UTC · [V3-B 双专家补充评测](run_20261230_v3b_transfer_01/README.md)退出，保留已评分记录，已评分 321/400。调度记录 1127987。

2026-12-30 07:36 UTC · [V3-B 双专家补充评测](run_20261230_v3b_transfer_01/README.md)完成，已评分 400/400。调度记录 1152016。

[StreamVLN Recovery 记忆消融](run_20261230_v3b_opennav_memory_01/README.md) · 2026-12-30 11:01 UTC · 消融调度记录 1195240，完成，已评分 300/300。
