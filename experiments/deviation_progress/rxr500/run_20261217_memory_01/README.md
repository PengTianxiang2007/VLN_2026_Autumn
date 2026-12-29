# M15 · 结构化任务内记忆
2026-12-17，85b1f9e5bc3c761b07554b3c90387851a56120be 加未提交源码。验证、回读对照与工程修正复测已完成。
目标为一次 Qwen3.8-27B-FP8 调用联合记录时间线、岔路与进度并监督偏航。仅录制回放，排除 Recovery、RSI、真值与视觉匹配。保留 M13-simple 作为独立对照。沿用同一动作检查点、最多八帧、专家 seed 100、Qwen seed 2。先用 OpenNav 哈希抽 5 条路线的两专家记录开发；冻结后用其他 OpenNav 路线和 RxR E 回顾验证，不用验证的终局调参。核对检出、成功报警、提前检出、调用、成本和各类记忆。子集对比有无历史证据。输入不读终局，完整轨迹配对评分。项目 Qwen 环境启动 python -B service.py start。

预定开发使用 SHA256('m15-'+批名+路线号) 排序 OpenNav 前 5 条路线，两位专家各 5 条。候选固定后使用其后 15 条和 E 前 10 条，共 50 条录制。前述验证两组各前 5 条路线另做禁用记忆回读实验（取帧回到 M13-simple，仍提供原文和首次拆出的子任务）。以所有预选样本为准。E 为历史样本，此前曾用于 M13-simple 调参，不宣称全项目未见。开发和验证用同样的真实 RGB。命令 python -B run_panel.py dev dev01。

开发阶段 dev01、dev02 使用同一 10 条。dev02 明确提示应当记录正确与错误分支，限每子任务一个证明，并保留起点。单次 off 首报将 8 条成功误报 3 条，沿用 M13-simple 途中连续两次冲突、STOP 单次的协议后为 1/8，失败检出从 2/2 到 1/2。因此冻结 dev02 提示与两次确认，旧版阈值分换成联合回答的 off 标签。以下固定验证，预定保留即时 off 的对照，未根据验证修改任何阈值、提示、取帧或判定。

工程修正单列。检查回读时发现模型把纯转向当成已经进入分支。保留原冻结预测与代码于 frozen/ 和输出目录 test、ablate。当前交付版增加唯一一条动作合法性核对，若 at 到 via 未执行 F，则存为未判明，不声称实际穿越。此规则不用结局，既不新增问题也不加分。对原始回答中实际受影响的录制重新执行，另存 checked_test 与 checked_ablate。统计原冻结版和修正版各自结果。修正版已看过回放，不视为新盲测。


## 运行与对照

项目根目录运行下列检查，实际服务使用本地 Qwen3.8-27B-FP8 和项目对话模板，源文件为 core/evo_recovery/structured.py、structured_replay.py 和 scripts/run_memory_supervision.py。保留默认 M13-simple。选择 M15 时只用标准库和现有模型服务。

```bash
python3 -B experiments/deviation_progress/rxr500/run_20261217_memory_01/verify.py
python3 -B scripts/run_memory_supervision.py trial.json --expert streamvln --budget 500 --version M15 --check-inputs
python3 -B scripts/run_memory_supervision.py trial.json --expert streamvln --budget 500 --version M15 --port 8000 --out outputs/m15_trial
```

本目录实验运行时读取项目存档。输入依赖原始录制目录和同批 M13-simple 结果。服务使用 1 卡单实例、最大 8 个并发、模型本体常驻。先 source 项目 Qwen 环境和工作区变量，运行 service.py start，等待对应服务就绪。开发两个提示分别用 run_panel.py dev dev01 和 dev02。锁定初始方案后运行 run_panel.py test test 和 run_panel.py ablate ablate。回放曾被中断，continue_panel.py 隔离不完整记录后补跑同一名单。不覆盖已有结果，重新开展实验使用独立输出目录。

frozen/ 留存修正前推理代码。冻结运行结束后，用修正版执行 rerun_choices.py test ablate。只有原始分支见证间缺少前进的轨迹会被重跑。用 service.py stop 确认 PID、完整命令和 GPU 归属后只释放本次服务。score.py --frozen 验证并统计修正前版本，score.py 核对交付版本。report.py 生成方法文档，download.py 导出下载页。存档预测、请求日志与大文件均放 outputs/deviation_progress/rxr500/run_20261217_memory_01。

验证包括命令行选择、首次 STOP、连续冲突、历史引用、可撤回进度、无效帧和纯转向选择处理。逐请求重建实际模型输入和记忆并比对结果和首报快照。对照表 alarm 表示至少一次报警，early 排除单独的拟停报警，base 表示 M13-simple，single 表示直接使用单次 off。表中 success 指导航终局，SPL 含失败。主表与屏蔽表的配对用批名和两专家各自的录制键。


## 交付

[完整方法与结果](EvoRecoveryNav_M15.md) · [在线下载 Markdown](http://134.175.18.101/vln/evorecoverynav_m15_memory_20261217_01/index.html#download) · [统计表](summary.csv) · [逐条回读对照](read_comparison.csv)

验证共 25 条路线、50 条专家录制，主比较依次为 M13-simple 和 M15。总检出 11/20 和 10/20，成功报警 2/30 和 1/30。拟停前检出 6/20 和 9/20。原版与监督 SR 都是 30/50（60%），平均 SPL 0.539552。没有独立的未见场景主张，M15 保留为候选。原 M13-simple 的默认入口不变。

发布于 2026-12-17T14:19:50.571603+00:00，源文件为同名输出目录 markdown/index.html 与 Markdown.zip。远端两文件 SHA256 核对通过，入口 HTTP 200。浏览器本地触发下载，内容与仓库 Markdown 逐字节一致。发布记录在同名输出目录 publication.json。
- index.html SHA256 `2bccd4d2d62217790b7d0a21b293eb7c47f11f0bcabfde303361f7e0aa79ccde`
- Markdown.zip SHA256 `bc8f724c45cef122da706c92211441c0d938f3d17214287a2e87ccfe12b3aaf1`
