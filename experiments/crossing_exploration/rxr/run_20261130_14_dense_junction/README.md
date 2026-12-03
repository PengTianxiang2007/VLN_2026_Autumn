# RxR 场景 zsNo4HB9uLZ 路口内多站位、多角度采集

2026-11-30 14:08:09 UTC 按用户指令停止采集。状态为 `interrupted`，机器人接口已关闭，仿真与 Codex 均已退出并释放本轮 GPU 资源。最终索引包含 8 个节点、121 张照片，逐项确认文件已保存。

独立采集批次。从 C04 / episode 6858 初始位姿开始，Habitat seed 100。使用个人 Codex、GPT-6.2 Astra xhigh、127.0.0.1:7892、共享 GPU 1。英文运行指令以[上轮八节点、三十个来向](../run_20261130_09_junction/README.md)的地标和支路文字清单对齐编号。起始图库为空，本轮数量仅计新拍图片。由 Codex 根据实拍前视观测选择路线与站位。

以每个来向尝试 4–6 张为采样目标。优先以不同的实际站位、距入口远近和朝向获得不同构图；每张需清楚同框至少两个真实入口。拍摄时必须处在能直接选择不同支路的公共选路区域内。狭窄或遮挡时缩小移动范围，允许少拍并记录原因。路口内的位置及入镜入口由 Codex 看图判断。中文照片说明记录站在区域内何处、真实来向、角度或距离变化以及各入口的视觉依据。保存原始 RGB、站位、四元数和动作号。

覆盖审计按八个既定节点和三十个来向记录。回执按来向返回当前张数、最远两站位水平间距、最大朝向差；结束时将少于四张或站位、朝向变化有限的来向写入缺口清单。0.10 米和 10° 仅用于提示几乎没有平移或转向，路口区域按真实视觉布局判断。覆盖目标不会阻止几何条件受限的批次正常退出。

Git 基线 `ba9159f19ec19f688b71a63503e47a98e377c550`，实际运行源码、英文 prompt 和目标配置冻结在输出 `source/` 中。

```bash
python3 -B scripts/run_rxr_crossing_exploration.py launch run_20261130_14_dense_junction 1 --effort xhigh --capture-mode junction
```

[英文指令](prompt.txt) · [采集目标](capture_targets.json) · [状态](../../../../outputs/crossing_exploration/rxr/run_20261130_14_dense_junction/status.json) · [本轮图库索引](../../../../outputs/crossing_exploration/rxr/run_20261130_14_dense_junction/catalog/index.json)。

结束记录 {"state": "interrupted", "time": "2026-11-30T14:08:09.844721+00:00", "error": "Traceback (most recent call last):\n  File \"/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/scripts/run_rxr_crossing_exploration.py\", line 345, in worker\n    drive(survey,out,manifest)\n  File \"/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/scripts/run_rxr_crossing_exploration.py\", line 283, in drive\n    conn, _ = server.accept()\n  File \"/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/python/cpython-3.9.25-linux-x86_64-gnu/lib/python3.9/socket.py\", line 293, in accept\n    fd, addr = self._accept()\n  File \"/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/scripts/run_rxr_crossing_exploration.py\", line 323, in interrupt\n    raise KeyboardInterrupt\nKeyboardInterrupt\n"}
