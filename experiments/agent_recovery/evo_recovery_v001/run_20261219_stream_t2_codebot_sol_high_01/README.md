# 福利分组1 · StreamVLN T2 · 自建 Harness + Sol high

2026-12-19 UTC。用户要求在 codebot.one 使用自建 Harness 从零跑一轮 OpenNav-100。采用 [T2](../run_20261219_stream_three_full_01/README.md) 默认 gpt-6.2-sol 和 high，经 [Responses 后端](../t2_harness/README.md) 接入。冻结 100 条任务、seed 100、M192 监督 seed 2、原三种模式、五个工具和 24 步接管上限。交还后继续监督，无 RSI。使用 GPU 3 监督 0、4、6，GPU 1 监督 2、5、7。共用本轮全新任务锁和结果目录，不复用历史导航状态或评测结果。每组结束后自动关闭本组模型。

## 启动记录

13:45 UTC，[启动器](launch.py) 的 --check 在临时目录中通过。第一次连接 Codebot 时因账户余额不足停止。13:51 UTC，用户确认账户可用后，重新请求模型列表返回 HTTP 200。[接口检查](check.py) 完成两次真实 Responses 调用，observe 返回合成图像，模型辨色后调用 handoff。两次服务回显均为 gpt-6.2-sol 和 high。

13:51:59 UTC 两组旧任务都释放显存。13:52:01 UTC 在 tmux -L peng-vln 的 t2cb19 会话中通过 [start.sh](start.sh) 启动。Codebot 的 /v1/responses 接收工具会话，密钥经一次性私有管道传入。此次只使用自建 Harness，个人 Codex 登录配置保持不变。13:52:03 UTC 冻结 [原始启动配置](launch.at-start.json)。[实验配置](launch.json) 与 [标签文件](label.txt) 已标为「福利分组1」。[任务清单](episodes.txt) 与 [提示词及五个工具](policy.json) 已与原版 T2 逐字节核对。各任务从原始起点运行，交还后继续监督。

输出位于 outputs/agent_recovery/evo_recovery_v001/t2_harness/run_20261219_stream_t2_codebot_sol_high_01。两组共用本轮新建的 episodes 和 locks，与上一轮目录相互独立。只统计主目录 episodes 中的正式评分。两组各自清理模型，最终统计见 exit.json。

14:45:46 UTC，首轮结束。98 条正式评分，190 与 1071 遇到中转 HTTP 503 未评分。两组 release.json 已确认释放。详见 [首轮进度与配对结果](progress-145023.md)。[普通分组1](../run_20261219_stream_t2_codebot_sol_high_02b/README.md) 是独立的第二轮。
