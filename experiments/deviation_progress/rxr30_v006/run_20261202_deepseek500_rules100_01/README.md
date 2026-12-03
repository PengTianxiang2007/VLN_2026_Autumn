# DeepSeek 同一批 100 条有规则版偏航评审

复用无规则版 seed 20261204 的完整 [100 条冻结任务](sample.json)，包括此前因格式无效的三条。官方 deepseek-flash，100 个独立进程。在相同录制轨迹、有效节点、入口、采帧、解码参数、格式校验和重试条件下，使用原实验的英文 with_rules.txt。两条附加规则涉及起点处所选支路是否符合指令，以及仅将已经执行的动作计入前缀。各任务从空前缀开始，由本轮 DeepSeek 独立维护语义进度，首次报警或终点结束。

本目录运行 python3 -B run.py --prepare 和 python3 -Bu run.py，凭据经隐藏标准输入提供。实际源码与提示词哈希见同名 outputs 目录的 protocol.json，逐任务原答与耗时见 cases/，全批结果见 summary.json，两版均有效的同任务对照见 paired_prompts.json。

2026-12-02T04:41:57.342154+00:00，有效完成 89/100，技术未完成 11。逐条结果和配对统计见同名输出目录的 summary.json。
