# RxR-CE 离线节点与偏航识别

## 当前 RxR 偏航识别版本

2026-12-02 起，RxR 偏航判定采用 **Qwen 27B + 无规则英文提示词**（服务模型 `route53-qwen27b`）。每六帧选回退点，独立去重，遇到 `same` 保留较早的节点，并将终止帧纳入评审。Qwen 按相邻有效节点顺序读取原始指令、此前已确认的指令前缀和本段最多八张图。偏航时输出 `OFF_ROUTE`；未偏航时第一行输出 `ON_ROUTE`，第二行输出到达本段终点时已完成的原指令前缀。

[无规则提示词原文](run_20261201_action_rules_pair30_01/no_rules.txt) · [在线监督配置](../../../outputs/deviation_progress/rxr30_v006/run_20261201_online_qwen50_timing_01/config.json) · [500 条评审结果](../../../outputs/deviation_progress/rxr30_v006/run_20261201_online_qwen400_01/summary500.json)

## 实验记录

[DeepSeek 第六轮提示词独立评审 200 条](run_20261202_deepseek_r06_holdout200_01/README.md)，剔除调参 50 条，固定样本中原导航成功 116 条、失败 84 条。

[DeepSeek 官方 Flash 固定 50 条、每轮 50 并发提示词调参](run_20261202_deepseek_tune50_01/README.md)。

[DeepSeek 同一批 100 条的三条规则偏航评审](run_20261202_deepseek500_rules3_100_01/README.md)。

[DeepSeek 同一批 100 条的有规则版偏航评审](run_20261202_deepseek500_rules100_01/README.md)。

[DeepSeek 随机 100 条、100 个进程的配对偏航评审](run_20261202_deepseek500_random100_01/README.md)。

[DeepSeek 对 RxR 在线 500 条中的随机 20 条并发偏航评审](run_20261202_deepseek500_pilot20_01/README.md)。

[在线监督 500 条中随机 30 条偏航报警回放](run_20261201_online_qwen400_01/exports/online_alarm30_01/README.md)已发布，支持对照首次报警节点和结果实际返回帧。

[RxR 380 条无规则版中随机 20 条报警回放](run_20261201_remaining180_action_rules_gpu0_01/exports/no_rules_alarm20_380_01/README.md)已发布，含 17 条原版失败与 3 条原版成功。

[RxR 新增 400 条纯 Qwen 在线监督](run_20261201_online_qwen400_01/README.md)。

[RxR 100 条在线监督等待计时](run_20261201_online_qwen100_timing_01/README.md)，前 50 条后自动接续新增 50 条。

[RxR 50 条在线监督等待计时](run_20261201_online_qwen50_timing_01/README.md)。

[RxR 两例在线 Qwen 监督](run_20261201_online_qwen2_01/README.md)，完成 2/2，两例均最多领先 12 帧；N007 在 F48→F58 报警，返回时 F64，N013 全程未报警。

[RxR 随机 300 条中已完成的 152 条无规则偏航评审](run_20261201_rgb300_completed_no_rules_gpu0_01/README.md)。离线评审暂停于 109/152。

[RxR 追加 180 条单卡配对评审](run_20261201_remaining180_action_rules_gpu0_01/README.md)，已完成 180/180，两版报警率见实验记录。

[RxR 随机 200 条全英文配对评审](run_20261201_mixed200_action_rules_pair_01/README.md)，两版均已完成 200/200，报警分别为 55、48 条。

[RxR 成功 50 条英文规则对照](run_20261201_success50_action_rules_pair_01/README.md)。无规则版完成 50/50 条，8 条报警，其中 1 条首段报警，技术跳过 0 条；有规则版完成 50/50 条，10 条报警，其中 2 条首段报警，技术跳过 0 条。

[RxR30 全英文有规则与无规则配对实验](run_20261201_action_rules_pair30_01/README.md)。无规则版完成 30/30 条，14 条报警，其中 1 条首段报警，技术跳过 0 条；有规则版完成 30/30 条，12 条报警，其中 1 条首段报警，技术跳过 0 条。

[RxR30 显式判定与累计进度](run_20261201_verdict_prefix_dual30_03/README.md)，已完成 30/30 条，14 条报警，其中 4 条首段报警，技术跳过 0 条。

[RxR30 用户原文双卡重跑](run_20261201_prefix_verbatim_dual30_02/README.md)。已完成 30/30 条，30 条报警，其中 26 条首段报警，技术跳过 0 条。

[RxR30 双卡末帧进度偏航评审](run_20261201_prefix_only_dual30_01/README.md)，已完成 30/30，技术跳过 0 条，30 条均报警，其中 28 条首段报警。

[RxR30 简化提示词偏航评审](run_20261201_simple_segment_rxr30_01/README.md)。已完成 30/30 条，技术跳过 0 条。共 210 次区间评审，单次端到端平均 5.37 秒。C15 在 F41→F77 报偏航，其余 29 条评审到终止帧均未报警。整批墙钟 1153.73 秒。

[C19、C23 简化提示词偏航复评](run_20261201_simple_segment_c19_c23_01/README.md)。已完成 2/2，12 轮均未报警，平均 5.50 秒。[回放](http://134.175.18.101/vln/rxr30_progress_simple_segment_20261201_01/index.html)。

[C19、C23 累计进度与本段指令复评](run_20261201_prefix_segment_c19_c23_01/README.md)。已完成 2/2，12 次均未报警，双字段平均 6.76 秒。[回放](http://134.175.18.101/vln/rxr30_checkpoint_progress_segment_20261201_01/index.html)。

[C19、C23 原指令前缀偏航判断，含终止节点](run_20261201_prefix_c19_c23_01/README.md)。已完成 2/2，含终止节点共 12 次判断，两个已知错路案例均未报警。

[Qwen27B 等节点数均匀采样消融](run_20261128_qwen_uniform30_01/README.md)

[Qwen精简版1 三选一去重批次 · 14 条有效轨迹回放](http://134.175.18.101/vln/rxr_qwen27b_short1_valid14_20261128_01/index.html)包含 8 条报警与 6 条未报警案例。

[Qwen27B 二选一去重与偏航 JSON 修复后重跑 30 条](run_20261128_qwen_short1_30_02/README.md)，两条历史空对象请求已通过实际重放。

[GPU1 Qwen精简版1 · 30 条完整离线轨迹](run_20261128_qwen_short1_30_01/README.md)逐条重跑候选去重、进度初始化与区间偏航判断。

[DeepSeek Flash 直连 · C03 原版与精简输出版配对计时](run_20261128_codex_deepseek_pair1_01/README.md)已完成，精简版少用 30.7% 的时间，两版均在 F64 报警、回退目标为 F39。

[Codex 精简版离线评审重新运行与计时](run_20261128_codex_compact3_02/README.md)已按用户要求在前两条结束。C03、C04 的有效节点与报警帧均与原版一致，合计评审墙钟 19 分 24 秒，历史原版 21 分 09 秒。

[Codex 精简输出的 RxR 三轨迹离线评审](run_20261128_codex_compact3_01/README.md)已按用户要求停止，完成 1/3。C03 两版均在 F54 报警，回退目标均为 F39；C04 中途停止，C14 未开始。

[Qwen精简版1 · GPU1 Qwen27B 三个偏航区间的配对计时](run_20261128_qwen_deviation_prompt3_01/README.md)已完成。原版 3/3 有效，精简版 2/3 有效；双方均有效的两对累计 62.475 秒与 9.231 秒，一致 1/2。

同 5 个冻结窗口的去重提示词串行计时已完成。原版与精简版累计耗时分别为 [DeepSeek 194.05 / 145.85 秒](run_20261128_deepseek_dedup_prompt5_01/README.md)、[GPU1 Qwen27B 84.15 / 6.97 秒](run_20261128_qwen_dedup_prompt5_01/README.md)。

2026-11-27 [RxR 10例完整方法偏航判断](run_20261127_04_astra62_10/README.md)已进入10路并行评审，首次报警即停。

- [Mistral DeepSeek两轮各30进程](run_20261123_03_mistral30/README.md)：两轮30/30已完成；295有效节点，23条模型报警、7条未报警。

- [GPU3 启动超时接续，当前运行](run_20261123_02_startup_timeout/README.md)：旧服务45分钟等待超时退出后，改用120分钟启动等待，保留全部JEV结果。

- [30 条明确错支路轨迹的两轮实验](run_20261123_01/README.md)
