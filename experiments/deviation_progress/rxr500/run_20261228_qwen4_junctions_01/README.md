# Q4 每 10 步 · 只记岔路口帧号的提示迭代

2026-12-29 · **AJ 完整版** 已标记为 [暂定空间记忆简化版](../../current_best.json)，与[MDW 完整版](../run_20261228_qwen4_detailed_01/final/README.md)并列保留。对应[回读消融](../run_20261228_qwen4_aj_memory_read_01/full1/comparison.md)的 AJ 对照组，保留时空与进度记忆回读。forks 只记录 at，不回读。此前的 T 读写版保留作历史对照。

2026-12-28 · [AJ 的 40 条报警轨迹回放](http://134.175.18.101/vln/evorecoverynav_q4_aj_alarm40_20261228_01/index.html) 已发布。01–30 有记录，[31–40 全程无记录](http://134.175.18.101/vln/evorecoverynav_q4_aj_alarm40_20261228_01/index.html#31)。12 和 20 仅在首次报警之后写入。[抽样与校验](exports/aj_alarm_40_01/README.md)

2026-12-28 10:48 UTC，用户授权在三小时内自主迭代。目标是用很短的提示保存真实路线选择点，控制额外生成量，对照[完全移除分叉的第四版](../run_20261228_qwen4_noforks500_01/README.md)及[固定十步原版](../run_20261227_qwen4_gguf_01/README.md)的全程与拟停前检出和误报。两个检出率允许小幅波动。保留 [T 读写版](../run_20261228_qwen4_forkst500_01/README.md)，不改默认实现。不续跑已停止的第五版。

沿用[第五版](../run_20261228_qwen4_forkframes500_01/README.md)的帧号格式、校验、写入和不回读策略，仅调整首次和普通监督中 forks 的提示。每项只含整数 at。沿用 Qwen4-35B-A3B-UD-Q4_K_M、M192、固定 10 步、拟停优先、原始图像和动作、贪心解码、监督 seed 2、导航 seed 100，离线回放无接管。工作区基于 85b1f9e5bc3c761b07554b3c90387851a56120be 和已有修改，每轮保留快照。

使用既有 24 条 OpenNav 开发集，参考已独立检查的 110 个窗口并对照实际采样帧。岔路口定义为当前位置可选择至少两条不同通路。途经可选侧门也算。单一路径上的转头、摆设、封闭入口或没有岔路的开阔地不算。不能断定的单列，不要求证明已通过出口。选出候选后再用不同指令的混合样本验证，成功后扩大到 500 条。导航标签和人工复核仅离线统计，均不进入监督请求。

在仓库根目录执行 bash experiments/deviation_progress/rxr500/run_20261228_qwen4_junctions_01/start.sh dev1。每轮用对应名称替换 dev1。日志和回答在 outputs/deviation_progress/rxr500/run_20261228_qwen4_junctions_01 的对应子目录。

## 完成结果

2026-12-28 13:18 UTC 完成全部推理。共 59 个提示、16 个进入验证、6 个各跑满 500 条。原版和所有候选的 SR 均为 315/500（63.0%），含失败的平均 SPL 均为 0.559249。**[fork精简版（AJ）](final/candidate_AJ.json)** 只记录岔路口帧号，不回读。AJ 每条平均 3.09 个不同帧号。导航失败且报警的 153 条中，首次报警前已有记录的 117 条，含当轮 121 条，全程有记录的 130 条。

[选版与报警时已有的岔路](final/README.md) · [完整对照](final/comparison.md) · [抽查和重复记录](final/audit.md) · [AJ 报警逐条数据](final/at_alarm_AJ.csv) · [59 个提示开发集记录](development.csv)

## 开发和验证记录

- dev1 · A 至 E · 对比中文和英文短句、是否显式说明 at 写法以及如何指出两条通路。
- dev2 · F,G,H,I,J,K · 首轮 A、B 能频繁记录，D 几乎全空。第二轮加强两支同时可见，尝试减少误记。
- dev3 · L,M,N,O,P,Q · H 以 40 条记录覆盖 21 处，4 条明显误记。第三轮围绕两个同时可见的通路和侧门，测试更短的说法。

- dev4 · R,S,T1,U,V,W · 简化 H 的末句后，L 出现大量同一通道两侧的误记。第四轮比较通用排除条件，固定正面示例和帧号格式。

- dev5 · X,Y,Z,AA,AB,AC · R、S、U 的明显误记少，覆盖仍低于 H。尝试进一步缩短分叉提示，保持独立通路与直行经过两条核心线索。

- valid1 · H,R,S,U,AA · 开发集完成 5 轮 29 个提示。扩大到 64 条未参与本次调词的配对轨迹，其中 OpenNav 24 条，RxR F 40 条。H 偏覆盖，R 兼顾准确性，S 少误记，U 和更短的 AA 在开发集偏航检出较好。提前标注 72 个随机窗口，另统计整批检出、误报、实际生成量。

- dev6 · AD,AE,AF,AG,AH,AI · 前五轮的 64 条验证中，AA 开销小且检出较好，H 找到的岔路更多，R 的记录中可确认的比例高。第六轮围绕这些简短规则继续减少漏报与误记，不依赖具体场景。

- dev7 · end_H,end_R,end_AA,end_AD,first_AA,first_H · 仅改变记录岔路这句话在系统提示中的位置。保留取帧、其余系统文本、用户请求和结构化约束。end 为末尾，first 为开头。

- dev8 · AJ,AK,end_AL,end_AM,first_AN,first_AO · 第七轮末尾的 AA 只有 1 条明显误记，开头的 H 以较低生成量覆盖 22 处。第八轮对比更接近岔路时记帧与一般性两路描述。

- valid2 · AD,AJ,first_H,end_AA,end_AL,end_AM · 八轮共 47 个短提示。第二批验证覆盖更简洁的 AD、强调侧开口的 AJ、提示前置的 first_H，以及提示后置的 end_AA、end_AL、end_AM。使用同一 64 条和原有 72 个盲评窗口，结果只用于选版。

- test1 · AJ,AA,end_AA,end_AL · 在阅读留出集抽查画面前固定四个候选。首选 AJ，在验证集 31 个明确含路口的窗口定位 21 个，明确误记 1 条。AA 输出较短且全程检出高。end_AA 与 AA 仅提示位置不同，验证集非空轨迹较多且拟停前检出持平第四版。end_AL 偏向拟停前检出，但在更少轨迹上集中记录，作为对照。四版均用剩余 412 条，同各自 24 条和 64 条合并后各为 500 条。

- dev9 · AP,AQ,AR,end_AS,end_AT,end_AU · 初批长回放中，AA 的拟停前误报有增加。围绕 AJ 和 AA 尝试只描述可走位置、区分记录岔路与评价走法、以及把 AJ 移至提示末尾。只看原来的 24 条开发样本筛选，再用原来的 64 条验证。由于已看到第一批部分大样本表现，本轮属于追加优化。

- dev10 · AV,AW,AX,AY,end_AZ,end_BA · AJ 在 412 条的实际记录中随机抽查 60 个，结合局部可走地图和相邻采样帧确认 42 个、存疑 9 个、误记 9 个。常见问题是尚未到达分叉位置、只看见门板或有一条路受阻。继续只改 forks 的简短规则，强调走到路口、两条通路均能进入。后续新版用于探索，412 条不能视为新独立样本。

- valid3 · AP,end_AU,end_AT,AY,AV · 九、十轮共追加 12 个提示。AP 和 end_AU 在 6 条失败里均提前报出 4 条，观察能否控制误报。end_AT 测试 AJ 仅后移，AY 保持较多有效记录，AV 重点压低误记和生成量。固定五版沿用同一验证集。

- test2 · AY,AV · 只扩大第三批验证中兼顾全程检出、拟停前检出和误报的 AY、AV。两者全程均检出 22/26、误报 16/38。AY 保持较高记录覆盖、输出较短，AV 强调到达后两条路均能直接走入，保存量较少但提前报警表现较好。两版均沿用同一批轨迹，属于看过首批结果的探索性比较。

## 复核与复算

- 24 条开发轨迹覆盖 12 条指令，64 条验证覆盖 32 条指令，另 412 条覆盖 206 条指令。三组指令没有交集。按专家与指令配对，导航 seed 为 100。第一批 4 个候选确定后抽查固定的 96 个窗口并标帧，再查看对应记录。AY 和 AV 在已了解第一批结果之后提出，未再划出新测试集。
- 普通监督只保存可见帧号，复核只读已经生成的轨迹。第 1 至 8 轮与追加两轮都不读取过去的 forks。首次和普通请求检查了 schema 及写入结果，未修改 STOP 复核。不同版本的历史文字与判断会随模型回答自然变化。
- 三个主要候选的抽查各从同一组 412 条中的全程存档等概率抽 60 条，随机种子 20261228。可走区域取原场景 navmesh 当前高度切片。右侧俯视图以机器人为中心，朝上是当前面向，圆环间距 1 米，浅色为可走区域。地图用于协助分辨开口和死路，跨楼层与楼梯结合模拟器画面判断。相邻帧可以辅助判断，不能把多个时刻才成立的分流当成某一帧的路口。
- 复核图片位于 outputs/deviation_progress/rxr500/run_20261228_qwen4_junctions_01/audit。以 test1_AJ_points_map-1.jpg 为例，中间带 AT 的画面对应实际记录帧，左右为同一窗口的相邻采样帧。每页五行，序号对应 final/AJ_spotcheck.csv。窗口检查的逐条判断分别在 test1/test_review_AJ.csv 和 test2/test_review_AY.csv、test2/test_review_AV.csv。

在本实验目录下复算已有输出，不触发推理。

```bash
python3 -B development.py
python3 -B combine.py final AJ AA end_AA end_AL AY AV
python3 -B location_counts.py final
python3 -B at_alarm.py final AJ AY AV
for phase in control test1 test2; do python3 -B score_audits.py "$phase"; done
python3 -B score_audits.py test1 AJ
python3 -B score_audits.py test2 AY
python3 -B score_audits.py test2 AV
python3 -B audit_summary.py final
```
