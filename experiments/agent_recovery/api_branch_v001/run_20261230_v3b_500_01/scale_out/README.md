# 运行中追加 GPU

2026-12-30 12:35 UTC。用户要求为[自建 Harness 500 条](../README.md)用上其他 GPU。保留调度器 1578823 和 GPU 4、7 上的 StreamVLN OpenNav。在仓库根目录通过 tmux 服务 `ptx-v3b-resume-1230-1228` 的 `extra-gpus` 会话执行 `bash experiments/agent_recovery/api_branch_v001/run_20261230_v3b_500_01/scale_out/start.sh`。追加进程 1580180 只适用于本次运行，依赖已核实的主调度器和启动时的首个常驻进程。不要对新批次沿用这些 PID。

- [追加脚本](attach.py)使用原生 `transfer.launch` 和 `runner.py`。与主进程共用同一个本地调度服务、按任务加锁的评分目录、最多 4 对常驻模型和 15 个恢复会话。运行代码、完整记忆、专家、监督和评分规则未改动。无需在追加进程传递 API 密钥。
- 主进程继续优先使用两张空闲显存各至少 46,500 MiB 的卡。追加进程每 5 秒检查一次，连续 3 次通过原低负载及可见计算进程检查后，按角色核对显存。Qwen4 至少需 42,500 MiB，依据本批实测的模型约 35,000 MiB、仿真约 3,100 MiB 和余量。StreamVLN 和 ASENA 各要求至少 33,000、28,000 MiB。仍需通过原 GPU 锁、加载检查及全模型驻卡检查。
- 12:35:46 UTC 在 GPU 1、6 启动 ASENA RxR F，12:36:09 UTC 两套常驻模型均已注册。其他卡按可用情况继续加入。合并查看输出目录 `concurrency.json` 的 `residents` 和 `resources_1230_1233/status.json`。主调度的 `status.json` 计入全部评分，其分组活动进程只列主调度直接启动的进程，所以已追加的组仍可能显示等待。各组 `summary.json` 的在途记录和正式评分来自同一目录。
- 采样、追加日志和源码快照在本轮输出的 `resources_1230_1233/`。原进程结束时追加进程会回收自己启动的子进程。不会关闭或替换原来的 GPU 4、7 服务。
