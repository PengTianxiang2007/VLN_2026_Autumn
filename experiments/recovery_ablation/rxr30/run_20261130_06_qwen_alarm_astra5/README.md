# RxR 冻结 Qwen Crossing 报警后的 Astra 恢复，追加五例并行

从同批 14 条有效报警中排除[前三例](../run_20261130_05_qwen_alarm_astra3/README.md)，按原 case 编号升序选 C07/3998、C08/3420、C11/8272、C12/7267、C13/9387。五个独立 Habitat 实例并行，GPU0 承担 C08、C11，GPU1 承担 C07、C12、C13。每例从报警实际可用帧接管，seed 100，240 个移动动作。沿用[前三例的英文提示词](prompt.txt)，建议回退位置由 GPT 自主判断，使用个人 CODEX_HOME、127.0.0.1:7892 和 GPT-6.2 Astra medium。

启动命令为 `RXR_ASTRA_NEXT_FIVE=1 python3 -Bu scripts/run_rxr_qwen_alarm_astra.py launch`。实际 Git 提交、源码快照、逐例输入与历史图像索引见[运行目录](../../../../outputs/recovery_ablation/rxr30/run_20261130_06_qwen_alarm_astra5/)。[配对评分汇总](../../../../outputs/recovery_ablation/rxr30/run_20261130_06_qwen_alarm_astra5/summary.json)按同一批正式已评分 episode 计算。

五例均已通过报警位姿校验并收到真实机器人回执，监督进程 PID 2136371。确认启动后交后台。

## 最终结果

2026-11-30 14:15 北京时间，5/5 已评分。Astra 恢复版 SR 4/5（80%），平均 SPL 0.610136；同 episode、同 seed 原版 SR 0/5（0%），平均 SPL 0。无进行中或技术中断。C07 用完 240 个动作后失败，C08、C11、C12、C13 成功。与前三例去重合并后，恢复版 SR 7/8（87.5%），平均 SPL 0.612738；原版 SR 0/8（0%），平均 SPL 0。此统计仅覆盖已选取的原版失败且 Qwen 报警的八例。

[Qwen 报警与 Astra 恢复八条配对回放](exports/paired8_20261130_01/README.md)。
