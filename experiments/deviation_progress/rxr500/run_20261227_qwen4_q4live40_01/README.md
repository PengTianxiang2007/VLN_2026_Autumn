# 单卡 Q4 异步监督 40 局

2026-12-27 19:03:35 UTC 启动。按本轮指示，只运行 Qwen4-35B-A3B 的 Unsloth UD-Q4_K_M，每 10 步监督。此前[双版本计时](../run_20261227_qwen4_live_01/README.md)与 FP8 后续排队已停止。没有将前一轮的局计入这 40 局。

## 选样与执行

[select_panel.py](select_panel.py) 从上一轮已冻结的 30 条共用指令中，按原 seed 100 的历史成败配对选出两位专家共用的 20 条，沿用按哈希排序及平衡配额规则。每位专家的 OpenNav 取 4 成功、4 失败，RxR F 取 6 成功、6 失败，共 20 局。两位专家合计 40 局。历史结果来自 run_20261217_memory_04 的 confirm_pairs.csv、rxr_pairs.csv。标签仅用于选择名单与对照评分，未传入模型。重跑后不按当次成败换样。

- [冻结输入](panel40.json) 的 SHA-256 为 44576dbffe2ab7336676f9ba38d8d90096bba2487a50eff9f8030d68a843c899。[原生导航结果](baselines.csv) 单独保存。
- [launch.py](launch.py) 为两个专家各启动一个独立的单卡 Q4，卡资源互斥。首批 ASENA 用 GPU 3，监督用 GPU 1。StreamVLN 用 GPU 7，监督用 GPU 2。导航 seed 100，最多 500 步。监督用 llama.cpp CUDA 单会话，seed 2，关闭思考，视觉编码器及 42 层权重均在 GPU。每位专家跨局复用整模，每局独立重置导航状态和 M192 记忆。
- 复用 [live_01](../run_20261227_qwen4_live_01/) 的 runner.py、detector.py、watch.execute 与 core/evo_recovery/m192_async.py。前进和转向共 10 个动作触发一次，拟停优先。同一时刻最多一个监督窗口在处理，导航继续。到下一窗口或拟停时如上一轮未返回才等待。末次监督等待计入收尾。只报警，无 Recovery，无 RSI。
- 首局环境重置时出现共享存储 RPC 等待。记录原始总耗时，另算重置耗时和首帧后的耗时。每局临时观测先写本机，归档时间单列。等待占比按各局等待秒数总和除以专家运行秒数总和，另列去掉重置后的占比。
- 输出在 outputs/deviation_progress/rxr500/run_20261227_qwen4_q4live40_01 下，按专家分目录。各有 watch.log、运行快照、gguf/status.json、gguf/session-*，每局仅计入固定 10 步目录下已独立提交的 final.json。保留所有活动轨迹和原始监督结果。已完成局不重复执行。

## 运行记录

从仓库根目录执行的命令如下。两个独立 tmux 会话使用同一调度锁约定。score.py 只读正式评分并与历史唯一任务配对。仅在两边完成后使用 --final 生成统计文件。

```bash
C=experiments/deviation_progress/rxr500/run_20261227_qwen4_q4live40_01
python3 -IBS "$C/select_panel.py"
for e in streamvln asena; do
  tmux -L peng-qwen4 new-session -d -s "q4-$e" -c "$PWD" bash "$C/start.sh" "$e"
done
python3 -IBS "$C/score.py" --final
```

## 完成

2026-12-27 19:19:50 UTC 已评分 40 局。[结果](results.md) · [逐局统计](timings.csv) · [分组统计](summary.json)。历史 SR 20/40（50.0%），SPL 0.4608。实测 SR 22/40（55.0%），SPL 0.4973。每局都有在监督期间提交移动动作。等待为每局平均 0.91 秒，普通窗口有 26/340 次阻塞，拟停窗口有 32/39 次阻塞。两组均无接管。六条 StreamVLN 的最终成败与历史不同，保持原样本。
