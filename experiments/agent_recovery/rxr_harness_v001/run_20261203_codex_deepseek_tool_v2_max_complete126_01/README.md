# RxR 报警全集 126 例 · Codex + DeepSeek Flash max · Tool v2

全集为有原生配对成绩的 126 个 RxR-CE 英语 Guide val_unseen 报警 episode。复用五例 max 正式评分，原随机 50 例队列继续运行，给其余 71 例追加接管（含 R032）。源数据、分组与唯一 episode ID 见 [selection.json](selection.json)。所有病例复用首次 Qwen 报警位姿、有效节点和原提示，Habitat seed 100，300 个原生移动动作，沿用随机 50 例的冻结 Tool v2 worker。

GPU 1 按现有图形进程、场景显存和可用 CPU 核对追加并发；已有队列退出的槽位自动补齐。技术中断单独保存 attempt；已评分的失败也是正式结果，按每个 episode 唯一计分。既有 50 例最终技术跳过的任务进入补跑队列。逐 attempt 保存墙钟和接管用时。

```bash
python3 -Bu experiments/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_complete126_01/run.py launch /mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn
```

分母随唯一正式评分更新，实时两组 SR、平均 SPL、主管及进程见[全集状态](../../../../outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_complete126_01/status.json)。各批次输入、源码版本和 SHA256 见 manifest.json。

最终已评分 103/126。 DeepSeek SR 36/103（34.95%），平均 SPL 0.2487。 配对原版 SR 42/103（40.78%），平均 SPL 0.3100。 最终技术跳过 23 条。

这 23 条的最后一次尝试均收到 DeepSeek API 的 HTTP 402 `Insufficient Balance`。103 条正式评分已保留。
