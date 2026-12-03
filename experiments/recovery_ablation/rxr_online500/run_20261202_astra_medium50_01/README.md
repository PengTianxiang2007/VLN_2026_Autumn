# 500 条在线监督中随机 50 条报警的 Astra medium 接管

从 132 条 Qwen 无规则版报警中保留 126 条有本次原生导航正式评分的轨迹。按数字 episode ID 排序，用 random.Random(20261202) 无放回抽 50 条，无成败配额。[冻结样本](selection.json)。

每个 episode 在首次报警的 robot_frame 原位姿接管；重放已执行的前缀，暂缓原版终止 STOP。完整组提示词、历史观测、有效回退点、300 个接管移动动作上限与昨天实验相同。节点及语义进度以报警事件为界，只给出当时已返回的信息。原版对照为同一在线监督轨迹的原生 StreamVLN 正式评分，Habitat seed 100。GPU 1 运行 50 个独立 Habitat 工作进程；每个 Codex 会话使用用户个人登录，127.0.0.1:7892，gpt-6.2-astra medium。逐例保存历史读取、真实动作与评分，技术中断独立重试一次。

启动命令为 `python3 -Bu -m experiments.recovery_ablation.rxr_online500.run_20261202_astra_medium50_01.run`。[状态及配对成绩](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium50_01/status.json) · [源码哈希、Git 提交和运行参数](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_medium50_01/manifest.json)。

## 后台队列最终结果

- full：SR 41/50（82.00%），平均 SPL 0.543673。同 ID 和 seed 的原版：SR 22/50（44.00%），平均 SPL 0.314431。技术跳过 0 条。
