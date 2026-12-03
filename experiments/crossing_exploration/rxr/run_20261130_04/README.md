# RxR 自由探索 · zsNo4HB9uLZ

2026-11-30 GPU1 正式批次。探索器使用 GPT-6.2 Astra medium 和用户个人 Codex 登录，经 127.0.0.1:7892 访问。一个 Habitat 实例，沿用原生 RxR RGB、0.25 米前进和 15° 转向。

场景来自 RxR 30 条失败样本，关联 C04/6858、C14/7076、C22/3237 和 C24/10243。仅借用第一条 C04 的初始位姿，Habitat seed 100。探索器自行决定路线，不接收目标、指令、参考轨迹、俯视图或位姿真值。

[探索指令](prompt.txt)规定 Crossing 定义、同地点去重、按已验证去向记录支路，分别采集路口全景中的有效方向、每条支路即将进入路口的观测，以及实际移动站位后的观测。每张归档图记录 XYZ、机器人与取景朝向。机器人调用的审计帧独立存放。由探索器报告已探索可达区域和未解决的支路，覆盖程度未经穷举验证。本轮不编码 embedding、不做导航评分。

启动命令为 `python3 -B scripts/run_rxr_crossing_exploration.py launch run_20261130_04 1`。用户明确允许共享两张卡，本次在 GPU1 运行单个 Habitat。Git 基线 `ba9159f19ec19f688b71a63503e47a98e377c550`，实际启动源码和提示词冻结在输出目录的 `source/`。仿真和控制器退出时释放本次资源。

[运行状态](../../../../outputs/crossing_exploration/rxr/run_20261130_04/status.json) · [启动清单](../../../../outputs/crossing_exploration/rxr/run_20261130_04/manifest.json) · [回退点与图像索引](../../../../outputs/crossing_exploration/rxr/run_20261130_04/catalog/index.json) · [实际动作](../../../../outputs/crossing_exploration/rxr/run_20261130_04/trajectory.jsonl)

上一批已收到原生 RGB。补齐本地探索工具的 MCP 注解后重启，以便无交互执行扫描、移动和归档。

结束记录 {"state": "interrupted", "time": "2026-11-30T07:31:33.374584+00:00", "error": "Traceback (most recent call last):\n  File \"/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/scripts/run_rxr_crossing_exploration.py\", line 260, in worker\n    proc.wait()\n  File \"/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/scripts/run_rxr_crossing_exploration.py\", line 208, in drive\n    proc = robot.controller(config,folder,resume=manifest.get('thread_id'))\n  File \"/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/python/cpython-3.9.25-linux-x86_64-gnu/lib/python3.9/socket.py\", line 293, in accept\n    fd, addr = self._accept()\n  File \"/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/scripts/run_rxr_crossing_exploration.py\", line 248, in interrupt\n    last = time.monotonic()\nKeyboardInterrupt\n"}

按用户要求在动作 295 交接至 [xhigh 续跑](../run_20261130_05_xhigh/README.md)。最后一次 observe 为不移动的交接回执。
