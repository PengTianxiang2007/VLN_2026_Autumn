# Recovery v002 · 主动选图

2026-12-29 UTC。基于 97912868e306dab573976c3e703f0e7d714f5d62 及工作区中的 [v001 暂定版](../branch_recovery_v001/README.md)。本轮修改第二步的取图方式，沿用 [T2](../evo_recovery_v001/t2_harness/README.md) 的按需观察，帧号全部由模型指定。本地验证仅使用模拟请求与已存轨迹，未启动导航或调用线上模型。

第一步 V1 固定，仍用 MDW 快照与最多 18 张图复核。误报原地放行。偏航或证据不足时进入独立的恢复会话。

## 第二步

- 首次请求只含文字。模型收到原始指令、复核结论、Memory Bank、近期动作、当前暂停帧和剩余步数。并行监督延迟时还可见报警帧及未复核的动作。
- 模型用 `observe` 明确指定 1 至 8 个已观测帧号，可以分多次查询。空列表、非法帧号或未来帧会返回错误。恢复工具列表中没有自动挑选历史图片的入口。
- 模型必须先看当前帧才能转向或选择策略。物理回退还需在本次会话中看过选定的历史分叉帧。V1 看过的图片不会自动计入。选定策略时无需再附图。
- `turn` 和 `forward` 只返回动作结束时的视角。模型可以继续指定其他帧号。会话内已返回的图片仍随历史发送。转向、恢复策略、重写与交还保持在同一个循环中。

## 验证与入口

[版本清单](manifest.json)记录工作版本、V1 和源码指纹。[单任务入口](../../../scripts/run_branch_recovery.py)和[并行入口](../../../scripts/run_parallel_branch.py)读取同一份清单。v001 暂定版及其运行快照保留，两轮旧队列均已停止。后续评测使用新的运行目录。

在仓库根目录执行本地检查。

```bash
PYTHONPATH=tests ../../../envs/streamvln/bin/python -B -m unittest test_branch_recovery test_parallel_branch
../../../envs/streamvln/bin/python -B scripts/run_branch_recovery.py --check --expert streamvln
../../../envs/asenavln/bin/python -B scripts/run_branch_recovery.py --check --expert asenavln
```

14 项测试及两个专家的配置检查通过。复用 v001 已保存的 StreamVLN 任务 140 首次报警和 116 第二次报警，V1 选出的 18 张图与各自存档一致。模拟模型分别请求帧 59、60 和 55、56，两个会话的首次请求均为 0 张图，第二次均为指定的 2 张。未测线上延迟与导航成功率。
