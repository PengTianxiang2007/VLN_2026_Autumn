# v004 无 RSI 主实验补跑

2027-01-01 16:00 UTC 完成。ASENA 和 StreamVLN 各跑 OpenNav 100、RxR D/E 300，原版新增 StreamVLN OpenNav 100 和两模型 RxR 各 300，共 1500。复用 ASENA OpenNav 原版 100。没有 R2R 或消融任务。原 v004 RxR 清单已删除，用早期配对 D/E 各 150 的名单和当前数据核对场景与指令，不能证明与被删名单完全一致。新结果单列。

锁定 api_branch_v004，GPT-6.2-Sol，导航 seed 100，监督 seed 2，500 步，最多 3 次干预。原版无监督和 API。使用逐题 StreamVLN 随机状态。每组 launch.json 记录提交和实际源码快照。运行 bash experiments/agent_recovery/api_branch_v004/run_20270101_repair_01/start.sh 。tmux 会话 v004_repair_1500。每对空闲卡常驻导航和监督模型，最多四路仿真，原版可在单卡启动。单题技术中断独立处理，最多六次。重复启动受文件锁保护。禁止删除或覆盖既有数据，删除前按 AGENTS.md 确认。

输出在 outputs/agent_recovery/api_branch_v004/run_20270101_repair_01/。status.json 记录评分数和进程，服务与客户端日志在 services/ 和各组 workers/。每题 scored.json 另存 /mnt/data/run_20270101_repair_01/，仅为本机分盘副本，不含图像。完成时检查 done 和 summary.json，未决任务见 needs_review.json。

## 配对结果

7 组新增评分共 1,500 条，加上复用的 ASENA OpenNav 原版 100 条，共 800 对。每行按同一模型、任务 ID、场景及指令配对。SR 和 SPL 均以百分数表示，SPL 包含失败任务。挽救指原版失败、暂定版成功，破坏指相反情况。

| 数据集 | 模型 | 原版成功 | 暂定版成功 | 原版 SR → 暂定版 SR | 原版 SPL → 暂定版 SPL | 挽救 | 破坏 |
|---|---|---:|---:|---:|---:|---:|---:|
| OpenNav | StreamVLN | 52/100 | 72/100 | 52.00 → 72.00 | 45.69 → 52.37 | 22 | 2 |
| OpenNav | ASENA | 76/100 | 79/100 | 76.00 → 79.00 | 70.63 → 70.79 | 6 | 3 |
| RxR | StreamVLN | 174/300 | 220/300 | 58.00 → 73.33 | 47.00 → 54.81 | 52 | 6 |
| RxR | ASENA | 206/300 | 249/300 | 68.67 → 83.00 | 58.92 → 66.57 | 45 | 2 |

在本目录运行 `python3 report.py`，即可用 [800 对逐题评分](paired.csv) 和任务清单离线复算。CSV 中 SPL 取值为 0 到 1。[导出脚本](report.py) 的 `--export` 模式需本地原始结果，校验身份、预算、种子及调度汇总后仅新建 CSV。原始轨迹和服务日志保留在本地。

运行期间，StreamVLN RxR 暂定版在 14:44 UTC 通过独立进程向同一调度池增加一组常驻模型，仿真并发由 12 路增至 16 路。仅此次对 GPU 4 放宽空闲显存占用阈值至 1,400 MiB，保留计算进程检查、设备锁和逐题锁。主调度器的客户端计数不含这 4 路，最终汇总覆盖全部评分。
