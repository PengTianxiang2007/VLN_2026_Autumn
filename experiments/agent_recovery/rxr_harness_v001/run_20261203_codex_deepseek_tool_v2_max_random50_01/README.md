# Codex + DeepSeek Flash max · Tool v2 · 随机 50 例

初次调度在派发前退出：旧快照的 schedule 不接受 worker_script 参数。未启动导航，当前版和配对原版 SR、平均 SPL 均暂无，已评分 0 条。原启动器保存在 outputs 同名目录的 source/run.py。相同清单接续见[运行 02](../run_20261203_codex_deepseek_tool_v2_max_random50_02/README.md)。

从 RxR-CE 英语 Guide val_unseen 的在线 Qwen 报警且有正式配对评分的 126 个 episode 中，排除已试的 R032、R383、R393、R109、R311、R165。其余 120 个按数字 episode ID 排序，以 random.Random(20261202).sample 无放回抽取 50 个，不按历史成败、SPL 或步数筛选。[冻结抽样清单](selection.json)。

GPU 1 上同时运行 50 个独立 Habitat worker 和 Codex 会话。沿用上一轮 Tool v2 冻结源码、DeepSeek Flash、max 思考、完整原始提示词、历史 RGB 和首次报警时的有效节点，从报警实际可用帧接管，Habitat seed 100，每例 300 个移动动作。每个技术中断按历史调度器至多独立重试一次；每个 episode 只计一次正式得分。各 attempt 的 timing.json 记录 worker 耗时以及摆位核验到评分的耗时，summary.json 记录整批墙钟时间。

```bash
python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_random50_01/run.py launch /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn
```

源码、版本、哈希及实验输入在同名 outputs 的 manifest.json。启动后从 [status.json](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_random50_01/status.json) 读取并行进程、待跑数、技术跳过和原生配对成绩。准备时当前版及原版 SR 和平均 SPL 均暂无，已评分 0 条。
