# Spatial-AT + MemoryBank 说明版

2026-12-20 18:15 UTC 提交。普通分组2，GPT-6.2-sol high，自建 Harness，StreamVLN 和 Qwen27B M192 全程监督。沿用完整说明版的主提示与动作接口，memory 和 observe 注册说明见同名 txt。

复用上一轮 fork_at.install 与 follow.project。监督器内部照常构建记忆。Recovery 从空间表只能读到 at，默认选帧不读真实选择。时间表去掉 forks、fact、evidence 等，进度表去掉 observation 和到达自由文本，历史恢复去掉理由。保留历史图像访问、执行动作和进度证据。此对照同时涉及信息过滤与选帧，不能把相对完整说明版的差异只归给三个字段。原 Spatial-AT 的主提示也有一处措辞差异。

沿用完整说明版 300 个 ID，按原顺序交替拆为 a、b 各 150 条。每组先 OpenNav 50，再扩展集 100。两组各自结束释放。使用 receiver.sh 传入组名与私有管道路径，日志位于 outputs/agent_recovery/evo_recovery_v001/t2_harness/at-manual-{a,b}.log。compare.py 按同 ID 已计分记录比较，完整说明版只完成 165 条。
