# ASENA + Terra W7 单轮共享队列

2026-12-13 UTC。Git 85b1f9e 加本地改动。OpenNav100，seed 100，三个常驻 ASENA 进程从同一队列取任务。每个 episode 仅计一次正式评分。自建 Responses 调用 gpt-6.1-terra high、default。读取第七轮结束后的 W7，不复盘。按相同任务匹配原版 ASENA 和使用 W7 的 Codex 第八轮。

旧调度误开三份全量队列，均已停止。每个 episode 保留旧队列最早写入的正式评分，按文件修改时间排序，同一时间按队列编号排序。选择不读取成败。复制评分，保留到原始轨迹的链接。技术中断且没有评分的任务重新从起点执行。旧记录保留在原路径。接管与导航分开调度，优先处理交还，按账号并发 3 限制活跃接管进程，低于用户设置的 20 上限。

从仓库根目录启动，私密输入 API 密钥。

```bash
source ../../../envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/shared.py
```

[配置](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/launch.json) · [任务状态](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/status.json) · [去重记录](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/imported.json)

## 调度记录

10:11 UTC 在 tmux 会话 `opennav-w7-shared-01` 启动共享调度器，PID 4139562。已导入 17 个不同任务，待处理 83 个。旧任务已释放。后台每 15 秒检查显存，等待期间不占用 GPU。服务按显存启动 1 至 3 份，本地监督端点可共用。三路导航独立常驻，一份 100 例队列，三个接管进程。重启保留已正式评分的任务。运行时状态见 [status.json](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/status.json) 和[控制器日志](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/controller.log)。

10:18:04 UTC，首次调度退出。GPU 1 从选卡时的 38,453 MiB 空闲降至初始化时的 22.97 GiB，达不到 31.74 GiB。未新增评分。已保留[首次配置](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/launch-20261213T101102Z.json)。10:23 UTC 在 tmux 会话 `opennav-w7-shared-02` 续跑，主进程 17218。若启动时部分监督服务退出，继续使用可用服务。全部失效时释放本批资源并重新选卡。重新导入仍为相同 17 个唯一任务。

10:29 UTC，监督服务通过检查，但共享目录缺少 harness.json，准备阶段中止。已校验旧队列配置并修复，离线检查确认 17 个已评分、83 个待跑。10:30 UTC 会话 `opennav-w7-shared-03` 载入服务，10:31:25 UTC 三个导航进程从同一队列分别领取 70、171、207 号任务。Terra 曾间歇返回 503。10:56:48 UTC 因账号额度不足（insufficient_user_quota）到达重试上限后退出，GPU 进程与资源锁均已释放。没有调用复盘模型。

## 93 例检查点

同 seed 的 [93 例配对结果](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/paired_w7_93.csv) 和 [7 例待续跑清单](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/remaining_93.json) 均已保存。已正式评分的 93 例中，ASENA 原版成功 73/93（78.49%），平均 SPL 0.7332。自建 Harness 为 80/93（86.02%），0.7737。Codex 第八轮为 81/93（87.10%），0.7732。尚无正式评分的 70、171、469、479、513、546、1085 不计入汇总。

账号额度恢复后按上述同一入口续跑，跳过已有正式评分的任务。完成后使用 `python3 -B experiments/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/paired.py --final` 校验并导出配对表。检查点保留[本次配置](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/launch-20261213T103003Z.json)、[退出记录](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/failed-20261213T103003Z.json)和[释放记录](../../../../outputs/agent_recovery/opennav100/run_20261213_terra_w7_shared_01/released-20261213T103003Z.json)。
