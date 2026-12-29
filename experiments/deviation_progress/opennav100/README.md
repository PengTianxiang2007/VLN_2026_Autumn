# OpenNav100 偏航监督与离线回放

2026-12-16 · [EvoRecoveryNav 跨数据集监督](run_20261216_evo_transfer_01/README.md) 完成第一批 RxR 150 条。[第二批泛化验证](run_20261216_evo_transfer_02/README.md) 已完成另外 150 条。v58 严格报警与 v50 持平，宽松少报 14 条成功轨迹和 4 条失败轨迹。

2026-12-16 · [EvoRecoveryNav v38 锁版测试](run_20261216_evo_locked_01/README.md) 已完成 50 条复测，旧 RxR 任务中止。

2026-12-16 · [EvoRecoveryNav 分批监督验证](run_20261216_evo_waves_01/README.md) v31、v30 和 v11 已完成 200 条回放。新一轮仅以 150 条开发轨迹选出 v38，50 条复测轨迹按指令配对隔离。

2026-12-16 · [EvoRecoveryNav 小样本迭代](run_20261216_evo_micro_01/README.md) 已完成 18 条监督回放，保留 v11。原版失败 8 条中，严格报警 8 条，其中拟 STOP 前 4 条。原版成功 10 条中严格报警 2 条。仅作开发诊断，GPU 4、6 继续驻留。

2026-12-16 · [EvoRecoveryNav v002 仅监督回放](run_20261216_evo_v002_01/README.md) 已停派。保留 8 条有效结果与 6 条未完成轨迹，GPU 4、6 上的本地模型转为小样本实验复用。

2026-12-16 · [EvoRecoveryNav v001 仅监督离线回放](run_20261216_evo_v001_01/README.md) 按用户要求停止，完成 49/200 条，严格报警 44 条、宽松 48 条。保留全部记录，后续使用 v002。

[MOON Judge 和 Route2Step MIA 离线回放](run_20261215_moon_mia_01/README.md) 于 2026-12-15 UTC 完成。两套模型各评估 200 条原版轨迹。StreamVLN 与 ASENA 中，首报时距参考路线超过 2 米的轨迹分别为 MOON 27/53、13/21，MIA 7/53、8/21，既有 Qwen 26/53、7/21。分母为曾超过 2 米的轨迹数，未运行接管。

