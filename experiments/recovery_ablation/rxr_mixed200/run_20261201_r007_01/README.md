# RxR R007 报警后查询历史并接管

R007（episode 837，场景 QUCTc6BB5sX）是无规则版报警的第一条。原导航 Habitat seed 100。报警区间 F42–76，F76 接管，保持原始 500 步总上限和前缀评分累计。原版在 F76 执行 STOP，接管回放前 75 个动作并暂缓该 STOP，在原位继续。采用模型 gpt-6.2-astra，推理强度 xhigh，个人 Codex 会话经用户 7892 代理连接。单个 GPU 1 Habitat 实例，不加载导航模型。

[英文提示词](prompt.txt)要求本次单例实际使用两种新增只读工具。checkpoint 数据只来自此前已可用的有效节点。get_past_frame 查询前缀 RGB 或接管后本次实际走过的画面。模型自行决定路线及最终 STOP。原版最终评分仅供配对统计。

启动命令为 `python3 -Bu scripts/run_rxr_checkpoint_recovery.py --gpu 1 --attempt 1`。版本 ba9159f19ec19f688b71a63503e47a98e377c550 加工作区改动，实际入口、工具、提示词和配置冻结在[运行目录](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_r007_01/)内各次尝试的 source 子目录，plan.json 记录哈希。状态见 status.json，动作见 calls.jsonl，两种只读工具见 history_reads.jsonl，最终评分见 result.json。

## 正式结果

R007 于 2026-12-01 09:23:35 UTC 正常完成。Codex 读取一次回退点清单，调阅九张历史图像，前进 79 次，左转、右转各 35 次，共 149 个动作后主动 STOP。终点距离 0.2076 米。接管位姿渲染与原版 F76 的 RGB 像素一致。恢复版 SR 1/1（100%），平均 SPL 0.233984。相同 episode、seed 的原版 SR 0/1（0%），平均 SPL 0。进行中 0，技术跳过 0。该单例验证端到端接管流程，样本来自无规则报警轨迹。

[实际提示词](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_r007_01/attempt_01/R007/prompt.txt) · [读取记录](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_r007_01/attempt_01/R007/history_reads.jsonl) · [正式评分](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_r007_01/attempt_01/R007/result.json)

本次使用原生剩余预算 425 步。用户随后指定后续每次接管有 300 个移动动作，前进、左转、右转各计一步，观察、查历史、读回退点和 STOP 不占用。当前入口和模板已更新，本例使用的旧版保存在输出 source 下。
