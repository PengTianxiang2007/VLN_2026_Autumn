# RxR zsNo4HB9uLZ 路口多支路同框采集

[在线俯视图集](http://134.175.18.101/vln/rxr_zsNo4HB9uLZ_junction_atlas_20261130_02/index.html) · [离线 HTML、地图 PNG 和发布记录](exports/atlas_20261130_02/README.md)。共 8 个节点、30 条支路、33 张同框照片。

新建 Codex 会话与空图库，从 C04 / episode 6858 的初始位姿重新自由探索，Habitat seed 100。沿用个人 Codex 登录、端口 7892、GPT-6.2 Astra xhigh、原生 RGB 和移动接口。单个 Habitat 进程使用已授权共享的 GPU 0。既往节点、轨迹和图像没有作为探索输入。

每个节点有 N 条支路时，目标为至少 N 张不同的路口前视照片，每张同时呈现至少两个可辨的支路入口。优先轮换真实来路，在路口内调整站位取景。每张归档保存来路、实际可见支路、中文视觉依据、位姿和动作编号。八向扫描仅用于探索，支路接近过程只可能出现在操作日志。接口校验支路编号、重复取景和采集数量，图内入口可见性由 Codex 看图判断。记录覆盖缺口，不对导航任务评分。

工作树基准为 `ba9159f19ec19f688b71a63503e47a98e377c550`，实际代码和指令冻结于输出的 `source/`。运行命令如下。

```bash
python3 -B scripts/run_rxr_crossing_exploration.py launch run_20261130_09_junction 0 --effort xhigh --capture-mode junction
```

[采集指令](prompt.txt) · [状态](../../../../outputs/crossing_exploration/rxr/run_20261130_09_junction/status.json) · [图库索引](../../../../outputs/crossing_exploration/rxr/run_20261130_09_junction/catalog/index.json) · [实际动作](../../../../outputs/crossing_exploration/rxr/run_20261130_09_junction/trajectory.jsonl)。

结束记录 {"state": "finished", "time": "2026-11-30T11:44:52.932018+00:00", "checkpoints": 8, "movements": 2062, "images": 33, "missing": [], "coverage": "agent-reported"}
