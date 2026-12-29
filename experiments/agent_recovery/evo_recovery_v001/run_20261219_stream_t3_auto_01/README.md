# StreamVLN T3-auto · OpenNav-100
2026-12-19 UTC。按用户要求只启动，独立全量在线运行 100 条，沿用 T2 清单、seed 100、监督 seed 2、M192 记忆和交还后监督，无 RSI。A/C/EC 自主选择，走错分支且选择物理纠偏时优先回到分叉口并确认进入对应支路。与旧 T3 初筛独立。500 步、最多 3 次接管、每次至多 24 个外部动作。个人 codex-peng，gpt-6.2-sol high。本轮取消余量保留与预暂停，不切换账号。GPU 1 监督，GPU 2、5、7 常驻专家。基于 85b1f9e 和工作区快照。K 为本目录，Q 是 outputs 下对应目录。服务和专家归同一任务，退出后释放。根目录启动如下。

```bash
source ../../../envs/activate-streamvln.sh
python -Bu "$K/run.py" --freeze
python -Bu "$K/run.py" --launch
```

10:46:09 UTC 在 tmux -L peng-vln 的 t3auto19 会话启动。10:48:10 UTC 监督服务就绪，三个专家均进入 running，任务 11、70、116 均已产生连续观测。启动核验结束。见 [提示词](prompt.txt) 与 [配置](launch.json)。

2026-12-19 11:40:42 UTC 按用户要求停止，已评分 39 条，保留部分结果。两轮自有进程均退出，GPU 已释放。不自动恢复。
