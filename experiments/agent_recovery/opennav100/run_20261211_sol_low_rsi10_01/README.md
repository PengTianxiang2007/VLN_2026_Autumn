# OpenNav100 报警集十轮 RSI

从 OpenNav100 单轮在线监督的正式记录冻结 44 个首次偏航报警（原版成功 12 个、失败 32 个）。每轮从相同的报警返回帧与实际位姿重放并恢复，同 seed 100。Codex gpt-6.2-sol low 接管，纠正后交还当前位姿与剩余指令给 StreamVLN。Qwen 再次报警可再次接管。沿用 RxR 移交协议，每例最多 3 次接管，首次报警后共享 300 个移动动作的预算。W0 使用原实验的初始提示；44 条正式评分全部完成后再更新经验库。第十轮使用 W9。

两个 StreamVLN worker 各负责固定的 22 例，模型整套常驻 GPU，跨 episode 和轮次复用，交还时重置导航状态。复用原有两路 Qwen 监督服务；基线 StreamVLN 的保留进程继续驻留。十轮结束后保留模型。正式评分记录原版与 RSI 的 SR、SPL；整套 OpenNav100 的汇总纳入原版 56 条无报警任务。OpenNav100 未做全程接管对照，相应字段为 null。

[输出及运行状态](../../../../outputs/agent_recovery/opennav100/run_20261211_sol_low_rsi10_01/)包含 cohort.json、各例报警输入、原始配对成绩、接管与交还日志、帧和动作位姿、每轮评分和逐轮经验库。启动入口为本目录 run.py，先加载新服务器 envs/activate-streamvln.sh。

## 并行恢复调度

切换后的入口为本目录 queued.py，同一时间最多运行 20 个 gpt-6.2-sol low 接管会话。交还时落盘剩余指令、位姿和完整动作历史；交还队列按就绪顺序交给两个常驻 StreamVLN 工作进程，每个进程一次处理一个片段。切换控制方时用原 Habitat 配置重放到交接点，核对机器人位置、朝向、帧号和预算，保留原生计分的累计路径长度。新的偏航报警通过同一个 Codex 恢复队列再次接管。status.json 内含两种队列和当前任务，每个 attempt 下的 stage.json 记录调度阶段，intervention 和 streamvln 目录记录实际接管及续跑。沿用每例最多三次干预和每轮 44 个正式评分的经验更新边界。

W1 与 W2 已由 gpt-6.2-sol low 总结。自 W3 起，轮间经验总结使用 gpt-6.2-astra xhigh。各轮实际接管继续使用 gpt-6.2-sol low。
