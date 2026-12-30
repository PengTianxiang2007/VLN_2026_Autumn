# Recovery v003 · T2 取图与动作反馈

2026-12-30 08:16 UTC · [Codebot 直连 15 并发测速](run_20261230_api_latency_02/README.md)完成。15 个同任务图文对照，单次均值从 13.30 秒增至 13.96 秒，整批从 199.55 秒降至 21.67 秒。30 次调用全部成功，未见 429。

2026-12-30 08:08 UTC · [Codebot 直连与 Dove 复测](run_20261230_api_latency_01/README.md)完成。同凭据、同两条 18 图首报，直连平均从 72.83 秒降到 12.55 秒，本次代理为 33.39 秒。短文本各 5 次，图文各 2 次，全部成功。

2026-12-29 18:42 UTC · [Recovery v003 双专家 200 条](run_20261229_opennav200_02/README.md)已按用户要求取消，保留 23 条正式评分和 4 条在途记录。

2026-12-29 18:32 UTC · [Recovery v003 直连测速第二轮](run_20261229_api_latency_02/README.md)完成。新凭据的 5/5 次短文本和 2/2 次图文请求成功，图文平均 72.8 秒，其中 85.9% 用于发送。

2026-12-29 18:17 UTC，按用户要求[放宽通信超时和重试并续跑](run_20261229_opennav200_02/README.md)。连接及发送超时 600 秒，读取超时 1200 秒。两阶段请求与每条任务最多各尝试 6 次。第一段的原始配置和源码随运行快照保留。

2026-12-29 17:56 UTC 启动 [OpenNav-100 双专家 200 条](run_20261229_opennav200_01/README.md)，StreamVLN 与 ASENA 各 100 条，各两组并发。

2026-12-29 UTC。基于 97912868e306dab573976c3e703f0e7d714f5d62 与工作区中的 [v002](../branch_recovery_v002/README.md)。本次按 [T2](../evo_recovery_v001/t2_harness/README.md) 对齐第二步的图片获取与动作反馈。第一步仍用固定 V1。沿用原始指令、文字记忆、复核结论、单循环控制和交还策略。

第二步首次请求不附图片。模型调用 `observe(frames=[])` 时，复用 [M192](../../../core/evo_recovery/m192_control.py) 从当前记忆中挑选最多 8 张图，包含当前视角。指定 1 至 8 个已观测帧号时，只返回这些帧。转向和前进按执行顺序返回每一步的图片，最后一帧是当前视角。一次动作工具调用的图片一起返回，后续请求继续携带本会话内的历史图片。

提示词沿用 T2 的首轮观察建议。只有模型实际调用观察工具才会返回图片。主动查图的 8 张上限只用于 `observe`。连续执行 10 步会一次返回 10 张图片。保留任务级动作预算，未新增单次接管或单次动作工具的步数上限。

[工作版本清单](manifest.json)供单任务与并行入口共用。之前的 v002 源码与清单保存在 `outputs/agent_recovery/branch_recovery_v002/selection_20261229_01/source/`。v001 暂定版与 V1 复核的锁定记录保留。

## 离线验证

15 项测试和两个导航专家的配置检查通过。覆盖指定帧号、M192 自动取图、并行报警的实际暂停帧、转向和前进的逐步图像。未启动实机推理、线上 API 调用或导航评测。

```bash
PYTHONPATH=tests ../../../envs/streamvln/bin/python -B -m unittest test_branch_recovery test_parallel_branch
../../../envs/streamvln/bin/python -B scripts/run_branch_recovery.py --check --expert streamvln
../../../envs/asenavln/bin/python -B scripts/run_branch_recovery.py --check --expert asenavln
```
