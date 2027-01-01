# v004 无 RSI 主实验补跑

2027-01-01 登记。ASENA 和 StreamVLN 各跑 OpenNav 100、RxR D/E 300，原版新增 StreamVLN OpenNav 100 和两模型 RxR 各 300，共 1500。复用 ASENA OpenNav 原版 100。没有 R2R 或消融任务。原 v004 RxR 清单已删除，用早期配对 D/E 各 150 的名单和当前数据核对场景与指令，不能证明与被删名单完全一致。新结果单列。

锁定 api_branch_v004，GPT-6.2-Sol，导航 seed 100，监督 seed 2，500 步，最多 3 次干预。原版无监督和 API。使用逐题 StreamVLN 随机状态。每组 launch.json 记录提交和实际源码快照。运行 bash experiments/agent_recovery/api_branch_v004/run_20270101_repair_01/start.sh 。tmux 会话 v004_repair_1500。每对空闲卡常驻导航和监督模型，最多四路仿真，原版可在单卡启动。单题技术中断独立处理，最多六次。重复启动受文件锁保护。禁止删除或覆盖既有数据，删除前按 AGENTS.md 确认。

输出在 outputs/agent_recovery/api_branch_v004/run_20270101_repair_01/。status.json 记录评分数和进程，服务与客户端日志在 services/ 和各组 workers/。每题 scored.json 另存 /mnt/data/run_20270101_repair_01/，仅为本机分盘副本，不含图像。完成时检查 done 和 summary.json，未决任务见 needs_review.json。

2027-01-01 10:23 UTC 已启动调度，初始 PID 1831703。启动时八卡均在忙，等待空闲。两个导航环境均通过客户端导入、七组协议及任务身份检查。模拟 1、2、7、8 张可用卡的首轮分配通过，实际执行进度以 status.json 和 scored.json 为准。
