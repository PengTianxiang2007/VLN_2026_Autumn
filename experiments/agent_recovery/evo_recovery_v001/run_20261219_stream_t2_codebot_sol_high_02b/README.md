# 普通分组1 · 第二轮换密钥续跑 02b

2026-12-19 15:14:23 UTC 启动。沿用[换密钥前段](../run_20261219_stream_t2_codebot_sol_high_02/README.md)的 Codebot Responses、自建 Harness、gpt-6.2-sol high、StreamVLN 和 M192 配置。第二轮统一使用[普通分组1](label.txt)。[原始启动记录](launch.at-start.json)保留当时的标签，换密钥前后分别统计。上一轮为[福利分组1](../run_20261219_stream_t2_codebot_sol_high_01/README.md)。

[配置](launch.json) 中的 carry_over 是前段已评分任务 11、140、265、513。续跑目录通过链接保留这四条的原始评分和任务锁。其余 96 条由新密钥对应的进程执行，包含切换时中断的 70、116、166、330、403、643。中断记录留在旧目录，未计分。每条从原始起点单独运行。新进程不继承中断任务的记忆或专家内部状态。

[启动器](launch.py) 使用 [原 100 条清单](episodes.txt) 和 [T2 提示词与工具](policy.json)，两组共用任务队列，GPU 5 监督 0、4、6，GPU 1 监督 2、3、7。启动会话 t2cb19-enterprise-b。统计时仅遍历本段主输出目录 episodes 一次，按 ID 和 seed 100 去重。对比密钥耗时须排除前段四条。两组分别自动关闭模型，并由 [检查脚本](check_release.py) 核对释放情况。

输出目录为 outputs/agent_recovery/evo_recovery_v001/t2_harness/run_20261219_stream_t2_codebot_sol_high_02b。
