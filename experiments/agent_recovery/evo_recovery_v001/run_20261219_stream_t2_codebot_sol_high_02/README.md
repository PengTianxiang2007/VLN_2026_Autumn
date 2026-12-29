# 普通分组1 · StreamVLN T2 · 第二轮换密钥前段 02

2026-12-19 14:53 UTC，[启动时的原始记录](launch.at-start.json) 使用「企业分组」。第二轮统一标为「普通分组1」，已更新 [实验配置](launch.json) 和 [标签文件](label.txt)。使用本轮提供的 Codebot 密钥，调用 gpt-6.2-sol，推理强度 high。密钥经私有管道传入，项目文件不保存密钥。标签由用户指定。

## 配置与验证

沿用[福利分组1](../run_20261219_stream_t2_codebot_sol_high_01/README.md)配置和 [T2 自建 Harness](../t2_harness/README.md)。[100 条清单](episodes.txt) 和 [提示词及五个工具](policy.json) 与上一轮逐字节相同。StreamVLN 从每条原始起点运行，seed 100，M192 监督 seed 2，交还后继续监督。预算 500 步，每条至多 3 次接管，每次至多 24 个外部动作，不启用 RSI。保留原有的中转重试设置。独立队列、锁、状态和结果，不复用其他轮次的评分。

[图像与工具测试](check.py) 通过，真实接口先调用 observe 再辨色并调用 handoff，两次响应都回显 gpt-6.2-sol 和 high。因 GPU 3 可用显存低于上轮 Qwen 的实际占用，对调 GPU 3 与 5。GPU 5 监督 0、4、6，GPU 1 监督 2、3、7。

## 运行记录

14:53:00 UTC，在 tmux -L peng-vln 的 t2cb19-enterprise 会话使用 [start.sh](start.sh) 调用 [launch.py](launch.py)。14:53:03 冻结两组配置。输出目录为 outputs/agent_recovery/evo_recovery_v001/t2_harness/run_20261219_stream_t2_codebot_sol_high_02。主目录和 extra 共用 episodes、locks，只统计主目录的正式评分。两组独立清理模型，[释放核查](check_release.py) 仅针对本轮进程。结束状态见 exit.json，释放状态分别见 release.json 和 extra/release.json。

15:13 UTC 按用户要求切换至新密钥，已停止前段。任务 11、140、265、513 的正式评分保留，另有 6 条未完成，均在 [02b 续跑](../run_20261219_stream_t2_codebot_sol_high_02b/README.md) 中从各自起点重跑。旧进程已核对释放。
