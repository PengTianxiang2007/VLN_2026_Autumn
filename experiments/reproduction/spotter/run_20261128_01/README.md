# Spotter 官方 RoboCasa 单例与 Qwen 调用分析

目标为 Cosmos Policy 与本地 Qwen 监督的配对运行，观察筛查、复核和动作执行各自的耗时。仅一个官方 smoke case，PnPCabToCounter，seed 195，episode 0，两组采用同一 1.8 倍步数预算，冻结经验库，无重置。成功或失败的正式终局均计为完成。

项目版本 27abd48839c66f95605d59451c5bfbc19d2cb737，接手时已有其他导航改动。运行使用独立 checkout。Spotter 7870559354b77e845f7bb72f6f4ea7bddf5e195c，Cosmos Policy 18a2accadf4e7a3531e56754102af5a24d2316da，RoboCasa edd9a328b3ec98050f42d194c1419307a79c4d87。运行目录为 outputs/spotter/run_20261128_01。

拟用入口为 ENGINE=qwen ASYNC_SCREEN=2 ASYNC_K=2 bash spotter.sh run cosmos smoke --arm both --lanes 1 --run spotter_20261128_01。异步模式用于观察监督延迟。启动前须对齐策略服务接口及只清理本次进程的仿真启动方式。

状态为资源准备中。作者 spotter.sh 启动 python -m rpc.server，两个官方 checkout 均缺少该模块。HF 镜像提供 Cosmos 权重与 T5 嵌入。原策略和 Spotter 均暂无，已评分 0 条。此操作基准不定义导航 SPL。

源码观察：快筛一张拼图，最多四个历史窗口标签，遥测文本最多 6000 字符，默认禁用 thinking，最多生成 120 tokens。完整复核与快筛计时应分开；异步模式需另计动作因等待审阅而暂停的时间。当前没有单例实测延迟。

## 本机快筛计时

单独加载同一套 27B FP8 到 GPU0，vLLM 0.19.1。作者 70% 显存配额实测只剩 0.52 GiB KV，而 131072 上下文需要 8.18 GiB。调整为 92% 后服务就绪。保留 64 并发上限、60 图和 2 视频上限、qwen38 别名。五次请求均为单路。测完已正常关闭该实例，GPU0 已释放。

采用 [作者公开的 150 条记录](https://www.modelscope.ai/datasets/seamoke/spotter-robotwin-150) 中 open_microwave、seed 0、episode 30 的五组原始拼图、遥测和任务指令，直接执行官方 screen_window.py，family 为 robotwin。每条作为独立窗口调用，未注入之前窗口的报警标签或干预预期。该部分衡量服务延迟，不能计作闭环任务评分。端口 48301，计时包含真实 HTTP 往返，vLLM 指标取单个请求前后差值。

| 窗口 | 请求秒数 | 生成 tokens | 首 token 秒数 |
|---|---:|---:|---:|
| w27 | 5.780 | 56 | 2.99 |
| w39 | 3.370 | 56 | 0.58 |
| w56 | 3.059 | 50 | 0.58 |
| w65 | 3.014 | 49 | 0.58 |
| w70 | 3.383 | 56 | 0.59 |

原始结果为 outputs/spotter/run_20261128_01/local-window-metrics/measurements.jsonl。同期 RxR 三例历史记录的 17 次区间复核，中位输入 3413 tokens、中位输出 754 tokens。作者 RoboTwin 150 条中 79 条成功，有 57 条成功任务没有调用完整 judge。一个成功的 adjust_bottle（episode 30）快筛 3 次合计 2.8 秒，任务 39 秒。

## 闭环准备

已在魔搭 nv-community 命名空间定位 Cosmos 主权重与视觉 tokenizer。动作模型与 HF 版本具有相同的 SHA256，tokenizer 原文件 SHA256 为 38071ab59bd94681c686fa51d75a1968f64e470262043be31f7a094e442fd981。备用 pi05 下载在确认 Cosmos 源后撤下，保留已有文件。本机 RPC 封装见 [cosmos_rpc.py](cosmos_rpc.py)。仿真环境用项目既有 Python 3.10.15 建立私有 venv，CUDA 组件按 NVIDIA cu128 锁文件安装。厨房采用 v0.2 对应四个 ZIP；上游安装器默认跳过 aigen_objs。正式评分待运行。

## 迁移到 RxR 的优先顺序

17 次历史区间复核的中位 HTTP 耗时为 41.45 秒，中位 754 个输出 token。Spotter 的后四个窗口加权解码为 19.88 tokens/s（首 token 单列）。两组采用不同图像和任务，不能据此报告导航加速倍数。

1. 保留现有完整区间复核器，增加仅判断“需复核 / 可继续”的快筛入口。以一个相邻有效节点区间的拼图、当前子指令和短进度记录作为输入；仅在报警时提交完整历史与单帧原图。快筛默认关闭 thinking；先试 120 tokens 上限并记录实际 token 数。
2. 在现有冻结回放中逐条配对，首先看已知偏航的漏报数和实际报警帧，特别是小门口、转向和相邻支路。一起记录升级比例、完整复核调用数、TTFT、生成 token 数及策略等待秒数。快筛报警只触发复核，由原复核器决定是否干预。
3. 先测同步再试有界异步，在导航继续行走时投递待检区间；用同一 episode 的有效节点 ID、帧边界和观察版本绑定结果。在途结果返回时核对位置，避免执行过时纠正。首轮控制最多超前一个区间，再根据真实延迟与错过分支代价选择窗口。

下一项在线验收仍为 RoboCasa 原版与 Spotter 配对单例。闭环实验当前暂无，已评分 0 条。仅有离线窗口性能证据。

用户已取消厨房资产下载。已确认本次下载器 PID 3912068 退出，保留 textures 121208832 字节、fixtures 44253184 字节的分块。模型与依赖下载未取消。单例接续流程仍需四个校验通过的 ZIP，不会自行恢复厨房下载。

2026-11-28T09:08+00:00 用户重新授权厨房资产下载。fetch_kitchen_7892.py 仅经 127.0.0.1:7892，复用现有分块，每次请求最多 4 MiB。已确认 textures.zip 从偏移 120668160 收到新数据，交后台。日志为 outputs/spotter/run_20261128_01/kitchen-7892.log。

用户授权将厨房资产调整至 50 路，经 7892 续传。纹理和设施各 8 路、物体 25 路、生成纹理 9 路，已收到新增分块数据。日志 kitchen-7892-50.log。
