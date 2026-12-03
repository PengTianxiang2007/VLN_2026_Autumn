# RxR 全部 126 条报警任务，Astra xhigh 分批恢复

沿用上一轮有原生正式评分的 126 个报警 episode，从首次报警实际返回帧接管。使用 GPU 1、gpt-6.2-astra xhigh、Habitat seed 100、300 个移动动作预算，与 medium 轮复用相同的冻结 worker、提示词、节点和原版配对结果。全部任务重新执行。[任务清单](selection.json)。

按原 case 编号升序分为 30、30、30、30、6 条。每批内部技术中断沿用原协议单独重试一次。上一批所有任务取得正式评分或技术跳过、worker 均已退出后，才派发下一批。各批独立输出。总状态指向当前批的实时状态文件，并汇总已结束批次。

启动命令为 `python3 -Bu outputs/recovery_ablation/rxr_online500/run_20261202_astra_xhigh126_batch30_01/run_batches.py outputs/recovery_ablation/rxr_online500/run_20261202_astra_xhigh126_batch30_01`。运行使用输出目录冻结的分批调度源码及已登记的 worker 源码指纹。[总状态](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_xhigh126_batch30_01/status.json) · [首批状态](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_xhigh126_batch30_01/batch_01/status.json)。

北京时间 18:58，已确认调度 PID 1574923 和首批 30 个对应 Habitat worker。第 2 至第 5 批待派发。启动时 xhigh 版及配对原版均暂无，已评分 0 条。

2026-12-02 20:03（北京时间），用户取消本轮运行。第 3 批 30 条在途任务已退出，第 4 至第 5 批共 36 条未派发，GPU 1 显存已释放。共保留 24/126 条正式评分，技术跳过 36 条。相同 episode、Habitat seed 100 配对，xhigh SR 22/24（91.67%）、平均 SPL 0.5814，medium SR 19/24（79.17%）、平均 SPL 0.5123，原版 SR 11/24（45.83%）、平均 SPL 0.3569。 [取消记录](../../../../outputs/recovery_ablation/rxr_online500/run_20261202_astra_xhigh126_batch30_01/cancellation.json)。
