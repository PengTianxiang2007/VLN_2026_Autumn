# ASENA-VLN-4B 在 OpenNav100 上的六轮 RSI

2026-12-12 UTC，Git `85b1f9e` 加本地增量。基于 [success-only RSI v2](../run_20261212_success_only_rsi6/README.md)，在相同 100 个任务和 seed 100 下检验 ASENA 接管与跨轮记忆的效果。使用[同批 ASENA 独立成绩](../../../reproduction/asenavln_opennav100/run_20261212_01/README.md)作为配对基线。独立 W0，每轮从原始起点开始。复盘只接收二元成功标签及允许的在线经验，评分仅供评测。结果仅用于同一批任务内的跨轮学习。

三路 ASENA 与 Qwen 的 GPU 配对依次为 2→7、0→5、1→3。GPU 4、6 运行接管仿真，最多 20 路。初始导航和交还均使用官方 ASENA 控制器、720×720 前视 RGB、120° 水平视场和停滞规则。动作队列和视觉历史在交还时重置，每个 worker 常驻一份模型。首段 500 步，首次报警后共享 300 步，最多接管三次。Terra high 接管，Astra 6.3 xhigh 复盘，均请求 priority（/fast）。下一轮首段可与复盘并行，接管等待对应记忆发布。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/opennav100/run_20261212_asena_rsi6/asena_run.py
```

[输出目录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/) 保留配置、源码、分轮轨迹、评分和记忆。入口自动跳过已评分任务。

## 启动记录

2026-12-12 12:18:05 UTC 启动后台会话 `opennav100-asena-rsi6`，主进程 PID `3214956`。见[运行配置](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/launch.json)、[源码快照](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/source.tar.gz)和[队列状态](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/status.json)。第 1、2 路复用原有监督服务，第 3 路独立启动。首段和交还段都用同一 ASENA 模型。沿用 ASENA 基线的 RGB 相机与停滞判定，控制器仅用位置检测是否卡住，模型只接收 RGB 与指令。回放使用实际经历的动作，验证接管点位姿与画面。复盘不开放模拟器位姿、目标距离、SPL、参考路径或旧实验记忆。

此前 StreamVLN 的 [RSI v2](../run_20261212_success_only_rsi6/README.md) 已暂停，评分、W0 至 W6 和余下任务保留在原目录。

12:23 UTC 确认三路导航和三个监督服务均有实际推理记录，接管池分配 20 路。Episode 11 首段在 GPU 0 上运行，报警后由 GPU 6 恢复仿真，接管点画面平均绝对误差为 0。Terra high 以 priority 接管，移动 0 步，向 ASENA 交还剩余指令。GPU 2 的 ASENA 从局部第 0 帧重新推理并执行动作。[启动时配对记录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/startup_check.md)仅包含首批已评分任务及当时在途任务。首轮尚未复盘。

## 六轮结果

2026-12-12 15:11:04 UTC 完成。各轮成功数依次为 74、82、84、84、86、87，每轮 100 例。平均 SPL 依次为 0.6615、0.7295、0.7400、0.7341、0.7535、0.7547。第 6 轮成功 87/100（87%），ASENA 原版为 76/100（76%），平均 SPL 0.7063，StreamVLN 原版为 49/100（49%），平均 SPL 0.4385。相对 ASENA 原版，11 例从失败变为成功，0 例由成功转为失败。第 1 轮的 643 号任务曾因接管异常自动重试并完成评分，六轮均无跳过。详见[逐例配对记录](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/final_paired.md)。

本结果反映同一批任务上的跨轮学习。[Sol 实验](../run_20261212_asena_sol_xhigh_rsi6/README.md)使用独立 W0 重新开始。

## 第 7 至 10 轮原排队计划

2026-12-12 UTC，用户要求在 Sol 六轮结束后为原 Terra 组追加四轮。保持原来的三路 ASENA 与 Qwen，Terra 6.1 high 接管，Astra 6.3 xhigh 复盘，均使用 priority（/fast）。沿用相同 100 例、seed 100 和 success-only v2 协议。从 Terra 自己的 W5 和第 6 轮正式记录生成 W6，第 7 至 10 轮依次使用 W6 至 W9。Sol 仅提供完成信号。没有导入 Sol 的记忆或轨迹。

续跑入口等待 Sol 释放调度锁，并检查第 6 轮完成状态与 100 份评分。等待期间不加载模型。原六轮任务清单和完成状态分别保存在 `cohort-r1-r6.json` 和 `status-r1-r6.json`。原排队命令如下。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/opennav100/run_20261212_asena_rsi6/continue_after_sol.py
```

2026-12-12 15:25:42 UTC 启动等待进程 `3391077`，tmux 会话 `opennav100-asena-terra-r7-r10`。离线核验了 100 例复盘输入和四轮分派。见[等待状态](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/transition-r7-r10-wait.json)、[续跑配置](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/launch-r7-r10.json)和[续跑源码](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/source-r7-r10.tar.gz)。

## 优先续跑原 Terra 组第 7 至 10 轮

2026-12-12 16:52:51 UTC，用户改为优先运行 Terra。原等待进程已结束，Sol 已暂停，覆盖原排队计划。新进程 `3451541` 使用原 tmux 会话名 `opennav100-asena-terra-r7-r10`。仅本次显式传入 `--sol-paused`，要求 Sol 已释放运行锁，且其状态和切换记录均为暂停。省略该参数仍按原条件等待 Sol 六轮结束。

继续使用原 Terra 目录的同一批任务、第 6 轮记录和 W5，先生成 W6。第 7 轮首段导航可与复盘并行，报警后的接管等待 W6 发布。导航三路，接管上限 20 路，Terra 6.1 high 和 Astra 6.3 xhigh 均启用 `/fast`。保留原 Terra 接管脚本的首次 300 秒、后续 600 秒工具调用时限。此次没有引入 Sol 的评分或记忆。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-asenavln.sh
python -Bu experiments/agent_recovery/opennav100/run_20261212_asena_rsi6/continue_after_sol.py --sol-paused
```

见[切换状态](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/transition-r7-r10.json)、[本次配置](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/launch-r7-r10-manual.json)、[源码](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/source-r7-r10-manual.tar.gz)和[调度日志](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/queue-r7-r10-manual.log)。

## 十轮最终结果

2026-12-12 18:40:28 UTC，Terra 原组的第 7 至 10 轮已完成并退出。四轮各 100 例，均无跳过或技术重试。第 7 至 10 轮分别成功 85、88、86、86 例，平均 SPL 依次为 0.7493、0.7579、0.7486、0.7482。Astra 于 18:28:04 UTC 发布 W9，第 10 轮使用 W9，Terra 共接管 27 例、32 次。

同批 ASENA 原版成功 76/100（76%），平均 SPL 0.7063。StreamVLN 原版成功 49/100（49%），平均 SPL 0.4385。第 10 轮成功 86/100（86%），相对 ASENA 原版有 11 例由失败转为成功，1 例由成功转为失败。第 8 轮使用 W7，两项指标均为十轮最高。十轮重复使用同一批 100 个任务，结果仅反映该批任务的跨轮变化。后续若评估泛化，应固定记忆，在独立任务上检验。Sol 仍暂停，未自动切换。

[十轮逐例配对报告](../../../../outputs/agent_recovery/opennav100/run_20261212_asena_rsi6/final_paired_r1_r10.md)保留每次接管的步数和耗时，前六轮原报告单独保留。
