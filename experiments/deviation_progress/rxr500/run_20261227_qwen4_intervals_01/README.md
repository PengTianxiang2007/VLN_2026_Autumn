# FP8 每 14、18 动作监督一次

2026-12-27 UTC，Git 85b1f9e 与当前工作区。用户要求在此前任务彻底结束后运行。17:44:37 UTC 启动等待进程，tmux 会话 intervals-01。它先读三个离线版本的完成状态、评分文件及[两版在线计时](../run_20261227_qwen4_live_01/README.md)的 240 局完成状态与 120 对比较结果，等待期间不申请 GPU。随后先离线、再在线。

## 离线 1,000 条

沿用[官方 FP8](../run_20261227_qwen4_fp8_01/README.md)权重、vLLM TP2、M192 记忆、提示、采样和 500 条原始录制的输入哈希。每个健康双卡组独立推理，整模常驻 GPU。导航 seed 100，监督 seed 2。每个间隔独立建立时空记忆。前进、左转、右转都计入动作数。拟停优先，恰好到达窗口边界时只检查一次。达到动作上限不补拟停。OpenNav-100 200 条与 RxR F 300 条，每种激活各跑一遍。按原动作序列预计算，14 步 3,165 个窗口，18 步 2,525 个窗口。拟停可能有多个模型请求。scoring.py 逐条核对录制、导航专家、seed 和监督次数，用 paired.csv、summary.json、results.md 记录 FP8 两阶段、10、14、18 步的失败检出和成功报警。

## 在线 120 局

复用前序 panel60.json 的 30 条指令，OpenNav 12、RxR F 18。沿用按 seed 100 历史原生导航结果筛选的同一份名单，两位专家各有 15 条成功与 15 条失败。在线重跑结果独立评分，不因实际成败换样。每种间隔 StreamVLN 与 ASENA 各 30 局。每个 FP8 实例只监督一位专家，独立导航、异步监督，上一轮未完成时只在下一窗口等候。全程不接管，无 Recovery。FP8 使用 TP2，专家独占一张卡。比较总时间、监督延迟、专家等待、收尾、同动作序列比例和 SR、含失败 SPL。在线独立输出在 online/，四种激活的汇总在 timing_comparison.csv 和 timing_comparison.md。

在仓库根目录执行。等待、离线、在线状态分别见输出目录下的 status.json、offline/status.json、online/status.json。

```bash
I=experiments/deviation_progress/rxr500/run_20261227_qwen4_intervals_01
tmux -L peng-qwen4 new-session -d -s intervals-01 -c "$PWD" bash "$I/start.sh"
```

2026-12-27 19:02 UTC 按用户要求停止排队。离线与在线均未启动，保留方案，禁止自动恢复。
