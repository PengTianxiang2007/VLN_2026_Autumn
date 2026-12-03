# DeepSeek 同一批 100 条的三条规则偏航评审

复用上一轮完整的 [100 条冻结任务](sample.json)，抽样 seed 20261204。以两条规则版实际使用的英文提示词为底稿，末尾追加用户确认的第三条。要求已观察到的动作明确违背指令时才判偏航，符合指令的动作进行中也判未偏航。[完整提示词](with_three_rules.txt)。

官方 deepseek-flash，100 个独立进程。输入帧、有效节点、终止节点、模型参数、进度和重试协议沿用上一版。每条从空前缀独立评审，首次有效 OFF_ROUTE 或终点结束。同名 outputs 目录中 protocol.json 记录输入清单、提示词和源码哈希；cases/ 保存各轮原答和耗时；summary.json 保存全批结果，paired_prompts.json 按两条与三条规则版均有效的任务统计。命令为本目录的 python3 -B run.py --prepare 和 python3 -Bu run.py，凭据经隐藏标准输入传递。

2026-12-02T05:04:21.807315+00:00，有效完成 82/100，技术未完成 18。逐条结果和配对统计见同名输出目录的 summary.json。
