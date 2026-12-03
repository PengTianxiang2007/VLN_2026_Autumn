# 节点触发的偏航与语义进度联合评审

2026-12-02，[当前 RxR 偏航识别版本](rxr30_v006/README.md)采用 **Qwen 27B + 无规则英文偏航提示词**。

[DeepSeek 第六轮提示词独立评审 200 条](rxr30_v006/run_20261202_deepseek_r06_holdout200_01/README.md)，剔除调参 50 条，固定样本中原导航成功 116 条、失败 84 条。

[DeepSeek 官方 Flash 固定 50 条、每轮 50 并发提示词调参](rxr30_v006/run_20261202_deepseek_tune50_01/README.md)。

[DeepSeek 同一批 100 条的三条规则偏航评审](rxr30_v006/run_20261202_deepseek500_rules3_100_01/README.md)。

[DeepSeek 同一批 100 条的有规则版偏航评审](rxr30_v006/run_20261202_deepseek500_rules100_01/README.md)。

[DeepSeek 随机 100 条、100 个进程的配对偏航评审](rxr30_v006/run_20261202_deepseek500_random100_01/README.md)。

[DeepSeek 对 RxR 在线 500 条中的随机 20 条并发偏航评审](rxr30_v006/run_20261202_deepseek500_pilot20_01/README.md)。

[RxR 新增 400 条纯 Qwen 在线监督](rxr30_v006/run_20261201_online_qwen400_01/README.md)。

[RxR 100 条在线监督等待计时](rxr30_v006/run_20261201_online_qwen100_timing_01/README.md)，前 50 条后自动接续新增 50 条。

[RxR 50 条在线监督等待计时](rxr30_v006/run_20261201_online_qwen50_timing_01/README.md)。

[RxR 两例在线 Qwen 监督](rxr30_v006/run_20261201_online_qwen2_01/README.md)，完成 2/2，两例均最多领先 12 帧；N007 在 F48→F58 报警，返回时 F64，N013 全程未报警。

[RxR 随机 300 条中已完成的 152 条无规则偏航评审](rxr30_v006/run_20261201_rgb300_completed_no_rules_gpu0_01/README.md)。离线评审暂停于 109/152。

[RxR 追加 180 条单卡配对评审](rxr30_v006/run_20261201_remaining180_action_rules_gpu0_01/README.md)，已完成 180/180，两版报警率见实验记录。

[RxR 随机 200 条全英文配对评审](rxr30_v006/run_20261201_mixed200_action_rules_pair_01/README.md)，两版均已完成 200/200，报警分别为 55、48 条。

[RxR 成功 50 条英文规则对照](rxr30_v006/run_20261201_success50_action_rules_pair_01/README.md)。无规则版完成 50/50 条，8 条报警，其中 1 条首段报警，技术跳过 0 条；有规则版完成 50/50 条，10 条报警，其中 2 条首段报警，技术跳过 0 条。

[RxR30 全英文有规则与无规则配对实验](rxr30_v006/run_20261201_action_rules_pair30_01/README.md)。无规则版完成 30/30 条，14 条报警，其中 1 条首段报警，技术跳过 0 条；有规则版完成 30/30 条，12 条报警，其中 1 条首段报警，技术跳过 0 条。

[RxR30 显式判定与累计进度](rxr30_v006/run_20261201_verdict_prefix_dual30_03/README.md)，已完成 30/30 条，14 条报警，其中 4 条首段报警，技术跳过 0 条。

[RxR30 用户原文双卡重跑](rxr30_v006/run_20261201_prefix_verbatim_dual30_02/README.md)。已完成 30/30 条，30 条报警，其中 26 条首段报警，技术跳过 0 条。

[RxR30 双卡末帧进度偏航评审](rxr30_v006/run_20261201_prefix_only_dual30_01/README.md)，已完成 30/30，技术跳过 0 条，30 条均报警，其中 28 条首段报警。

[RxR30 简化提示词偏航评审](rxr30_v006/run_20261201_simple_segment_rxr30_01/README.md)。已完成 30/30 条，技术跳过 0 条。共 210 次区间评审，单次端到端平均 5.37 秒。C15 在 F41→F77 报偏航，其余 29 条评审到终止帧均未报警。整批墙钟 1153.73 秒。

[C19、C23 简化提示词偏航复评](rxr30_v006/run_20261201_simple_segment_c19_c23_01/README.md)。已完成 2/2，12 轮均未报警，平均 5.50 秒。[回放](http://134.175.18.101/vln/rxr30_progress_simple_segment_20261201_01/index.html)。

[C19、C23 累计进度与本段指令复评](rxr30_v006/run_20261201_prefix_segment_c19_c23_01/README.md)。已完成 2/2，12 次均未报警，双字段平均 6.76 秒。[回放](http://134.175.18.101/vln/rxr30_checkpoint_progress_segment_20261201_01/index.html)。

[C19、C23 原指令前缀偏航判断，含终止节点](rxr30_v006/run_20261201_prefix_c19_c23_01/README.md)。已完成 2/2，含终止节点共 12 次判断，两个已知错路案例均未报警。

2026-11-26 [Terra xhigh 43 例 · 7892](codex_memory_v002/run_20261126_02_terra_xhigh43_7892/README.md) 依用户指令停止剩余评审和自动重试，完成 39/43，取消 C02, C15, C31, C39。

2026-11-26 [Terra xhigh 43 例离线评审](codex_memory_v002/run_20261126_01_terra_xhigh43/README.md) 已按用户要求停止，完成 0/43。

[50 例原生仿真与 Codex 旁路](codex_memory_v002/run_20261125_10_live50/README.md) 仿真 50/50 已评分，依用户指令已停止剩余评审和重试。

2026-11-25 [34 个未跑 case 六帧补图评审](codex_memory_v002/run_20261125_09_gap6_remaining34/README.md)已完成 34/34，31 例报警，1 例到终点未报警，2 例仅终止初始化。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [八例六帧间隔偏航重跑](codex_memory_v002/run_20261125_08_gap6_eight/README.md)已完成 8/8，7 例报警（4 例在终止段），C40 仅初始化，累计补图 30 张。JEV v002 active、原 v002 英文偏航规则、8 进程。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [C35 英文标志物提示词 v003](codex_memory_v003/run_20261125_01_c35_landmarks4/README.md)按两段各补四张完成，两段均未报警。当前版与配对原版导航 SR、平均 SPL 均暂无，已评分 0 条。

2026-11-25 [Codex 同会话偏航 v002](codex_memory_v002/README.md)接入真实终止节点及 v002 active 候选。

2026-11-25 [Codex 同会话偏航 v001](codex_memory_v001/README.md)，在回退点保留后用纯文本评审 A→B。

2026-11-21 [v006 存档节点180°／360°多视角](v006/exports/node_multiview_20261121_01/README.md)已发布。五版本结果保留，376个保留节点及53个终止节点可查看同帧多视角，47个v006回退目标支持一键定位，附完整离线包。

2026-11-21 [v6 与 v3/v5 五组同页对比](v006/exports/comparison_20261121_01/README.md)已更新原网址，默认显示 Qwen v005、DeepSeek v005、Qwen v006，最多三组选取，附 84.4 MB 精简离线包。

2026-11-21 [Qwen v006 全 53 条单页回放](v006/exports/web_all53_20261121_01/README.md)已发布，完整收录 253 轮原答、输入帧与进度，附 78.3 MB 离线包。仅导出现有结果。

- [v6.1 二分类偏航识别](v006.1/README.md)，含 C35、C38 错误分析和中英文 Prompt。[GPU 3 双版本全样本评审](v006.1/paired53_20261120_01/README.md)已启动。

- [v006 二分类偏航识别](v006/README.md)，以当前要求和实际通路决定继续或报警，分别记录能够证实的子任务进度。

- [v5.1 子任务的进度确认](v005.1/README.md)，每次推进进度都需说明通行证据。诊断样本为 C38。

- [v005 二分类偏航评审](v005/README.md)，每轮只选 `consistent` 或 `deviated`。

- [v004 子任务进度与地标约束](v004/README.md)，含中英文 Prompt、十例历史回放核查和 GPU 2 本地六例重跑。

- [DeepSeek 十场景十轨迹离线评审](v003/run_20261118_02_deepseek10/README.md)，复用 53 条轨迹中同一批原始候选与前视图。

- [53 条离线轨迹，本地 Qwen27B](v003/run_20261118_01_qwen27b/README.md)，先去重，再执行 v003 偏航识别。

历史版本入口：[v003 方法与跨机接手](../../docs/DEVIATION_PROGRESS_V003.md)，包含累计语义进度、偏航判断、34案例快照和no31误报分析。v001含已删除节点，仅作历史保留。

在现有 JEV 节点建立与去重结果之后，新增一次 VLM 调用，同时审阅节点间实际经历并维护自然语言语义进度。节点方法与既有缓存保持不变。

- [v001 / run_20261112_01](v001/run_20261112_01/README.md)：用户授权六场景离线试验，DeepSeek，端点各一张＋均匀中间最多五张，六进程、轨迹内串行；新本地可视化。

- [v002 / run_20261112_02](v002/run_20261112_02/README.md)：仅20个有效节点、连续编号，六场景重跑完成；替代旧v001的含删除节点评审链。

- [v003 / run_20261112_03](v003/run_20261112_03/README.md)：20个有效节点加6个终止节点，六场景重跑完成；提示词和其他设置沿用v002。

- [v003 / run_20261112_04](v003/run_20261112_04/README.md)：补齐用户指定十二条，仅补跑六条、复用六条；共58个有效节点（含12个终止节点）。

- [v003 / run_20261112_05](v003/run_20261112_05/README.md)：全部34个案例；仅补跑22条，12条直接复用。

2026-11-17：用户授权发布 v003 / run05 的 34 案例历史结果，[在线页面](http://134.175.18.101/vln/jev_deviation_progress_v003_34cases_web_20261117_01/index.html)已完成，[发布记录](v003/run_20261112_05/exports/web_20261117_01/README.md)。补齐中文字体，保留全部原模型结论，无新推理或导航。
# RxR-CE 离线数据

[原版 StreamVLN 的 30 条固定轨迹，先去重再做 v006 偏航识别](rxr30_v006/run_20261123_01/README.md)
