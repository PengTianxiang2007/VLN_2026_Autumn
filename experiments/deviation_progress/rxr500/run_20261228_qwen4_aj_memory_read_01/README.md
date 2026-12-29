# AJ 偏航检测的三组记忆输入消融

2026-12-29 · 本表的 **AJ 对照组（AJ 完整版）** 已标记为 [暂定空间记忆简化版](../../current_best.json)，保留时空与进度两类记忆的回读。

2026-12-28 14:19 UTC 登记。基线为 [AJ 的 fork 精简版](../run_20261228_qwen4_junctions_01/final/README.md)。复用原版和 AJ 已有的 500 条对照，另跑三组各 500 条，共 1,500 次独立离线回放。每个实验组在自己的目录内从零构建记忆，跨轨迹、跨组均不共享回答。原始导航 seed 100，Qwen4-35B-A3B-UD-Q4_K_M 监督 seed 2，贪心解码，M192 每 10 步，拟停优先，保持连续两次偏航才在途中报警的规则。无接管。

## 最终结果

2026-12-28 15:11:57 UTC 完成。[五组配对对照](full1/comparison.md) · [逐条评分](full1/paired.csv) · [汇总和校验统计](full1/summary.json)。三组各 500 条共 1,500 条，无跳过，每组 4,349 个窗口。原版、AJ 和三组的 SR 均为 315/500（63.0%），含失败的平均 SPL 均为 0.559249。

相对 AJ，关时空回读、关进度回读和两者都关分别净少检出 11、12、19 条失败轨迹，同时净减少 14、17、24 条成功轨迹误报。仅计拟停前，三组分别净少检出 19、16、33 条，净少误报 21、24、36 条。两种记忆均参与了提前报警。只关一种时结果相近，现有差异不足以认定哪种更重要。

禁读进度的两组仍生成 proof。取消目标数约束后，不回读进度的组有 518 轮、两者均不回读的组有 602 轮生成超过已拆目标数的 proof，原始回答完整保留，多余条目按共同写入规则截断。AJ 和只关时空组均为 0 轮。系统提示仍沿用 AJ 对历史信息的描述。该对比衡量切断相应历史输入的影响，不能直接推广到同时重新设计提示和输出的情况。

一次普通轮请求达到生成长度上限，no_progress 的 F_S062 按原配置自动重试后成功。推理结束后首次评分将 split.json 的汇总键 all 当作子集名而报错。评分映射已限定为 dev、valid、test 三个互斥子集，并核对它们与 all 完全一致。保留原失败状态 before_score_fix.json，复用已有全部结果，只重做评分。最终汇总与独立读取 1,500 份结果的统计一致。8 个推理进程全部退出。

## 回读设置

| 组别 | 下一轮可见的记忆 | 保持生成和落盘 |
|---|---|---|
| AJ 对照 | goals、prior.proof、prior.last_fact | 两类记忆 |
| no_spatiotemporal | goals、prior.proof | 两类记忆 |
| no_progress | prior.last_fact | 两类记忆 |
| neither | 无 | 两类记忆 |

所有组继续使用原始指令、当前窗口边界、动作、图像及其帧号。沿用 AJ 系统提示与输出字段。首次切分、fact、evidence、forks、proof 和 verdict 照常生成并走 AJ 校验存储逻辑。AJ 本已不回读 forks。禁读进度的两组还去掉普通轮 proof 数组依赖旧目标数量的 maxItems 上限，防止解码器获得隐含的拆分信息，写入时仍按原有规则校验。STOP 阶段原本只使用原始指令和抽帧，必要时补看近期动作和画面，保持不变。标签只用于事后配对评分。

基于 85b1f9e5bc3c761b07554b3c90387851a56120be 和已有工作区修改。沿用 AJ 调度、双锁、整模常驻与重试，独立目录记录代码快照、输入和回答。启动前用一条缓存的 AJ 轨迹检查三组的首次、普通、STOP 和接近复核四类请求，并验证相同原始回答可重建完全相同的记忆和报警。测试不写入正式结果。

从仓库根目录执行以下命令。输出在 outputs/deviation_progress/rxr500/run_20261228_qwen4_aj_memory_read_01/full1。进度看 status.json 和 dispatch.log，统计全程与拟停前失败检出、成功误报和分叉记录数。

~~~bash
M=experiments/deviation_progress/rxr500/run_20261228_qwen4_aj_memory_read_01
../../../envs/qwen4-gguf/bin/python -Bu "$M/test_request.py"
tmux -L peng-qwen4 new-session -d -s aj-memory-read-01 -c "$PWD" bash "$M/start.sh" full1
~~~

14:19:56 UTC 调度启动，tmux 会话为 aj-memory-read-01。调度按同一条轨迹的三个变体交错提交，允许断点续跑。本次独立目录为 full1。已抽查三组实际 segment 请求的输入键以及输出键。运行中执行 python3 -B "$M/report.py" 查看三个消融组共同完成的轨迹和配对对照。完成后执行 python3 -B "$M/report.py" --final 汇总正式评分。
