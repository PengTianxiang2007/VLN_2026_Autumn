# Spotter 官方 RoboCasa 五例配对计时

沿用 run_20261128_01 的 Spotter、NVIDIA Cosmos Policy、RoboCasa checkout 和权重。本项目基线提交 27abd48839c66f95605d59451c5bfbc19d2cb737，未提交的本次运行入口与计时代码保存在本目录。样本见 cases.txt，取官方 smoke 一例与 s500q96 中前四种不同任务各首例。WINDOW=2，ASYNC_SCREEN=2，ASYNC_K=2，预算 1.8 倍，冻结经验库，禁止重置。使用 NVIDIA 原生动作推理的本地 RPC 适配器。GPU0 先跑官方 CTRL_ONLY，空闲双卡出现后以 REUSE_CONTROL 启动本地 Qwen 27B FP8 配对组。库导入已通过。

从仓库根目录启动：先 SPOTTER_CONTROL=1 python3 experiments/reproduction/spotter/run_20261128_02/run_five.py，成功后以 SPOTTER_CONTROL=0 运行相同命令。输出在 outputs/spotter/run_20261128_02，官方逐例产物位于前一运行的 Spotter/recovery_explore/runs_spotter_20261128_02_{control,pair}_cosmos。仅复用同任务、seed、episode、策略与窗口的原版成绩。

lifecycle 记录进程启动、模型 ready、等待与完成时间；timing-PID.jsonl 记录单次策略 RPC、各 seed 推理、仿真步、渲染、区间推进与干预。官方 env_service_calls.jsonl 保留所有仿真 RPC。Qwen 客户端记录每个 HTTP 调用实耗时与 usage，独占服务指标计数增量为 1 时记录 TTFT、prefill、decode 和排队时间。官方逐窗 JSON 与 async_timing.jsonl 记录快筛、完整 judge、干预及等待/重叠；按 case 汇总见 results.jsonl。嵌套与并行时间不可直接加和。无请求的阶段记为未触发。任务使用官方成功布尔值，不定义导航 SPL。

启动时两组均暂无，已评分 0 条。

启动适配：仅向本进程提供 CUDA_HOME；将作者绝对控制器路径映射到同版本官方 pkl。offline-config.patch 延迟解析两个未使用的训练默认权重。模型加载器实际使用上述 RoboCasa 2B 检查点与本地官方 tokenizer。

用户要求五例完成后持续保留本次本地 Qwen 服务。配对评分完成并确认健康后，保留 qwen38（127.0.0.1:48302），生命周期日志记录 PID。

2026-11-28T14:39:10.399586+00:00 发布 [control5_01](http://134.175.18.101/vln/spotter_timing_20261128_control5_01/index.html)。源文件 outputs/spotter/run_20261128_02/exports/control5_01/index.html，SHA256 f3bcd81161407b26f68ff2d483e19672f53c39e98346047739bc8e314a35c841。标准发布远程校验与公网验证通过。

2026-11-28 14:50 UTC 发布[单任务分层时间轴](http://134.175.18.101/vln/spotter_robocasa_episode_trace_20261128_01/index.html)。原版五例，以 driver 开始和结果日志为边界，层内按原始实测调用绘制。源文件 `outputs/spotter/run_20261128_02/exports/episode_trace_01/index.html`，SHA256 `babb464a96162eb442704bc03930ed129fcaea102cd334404dfeb144fca88df0`。在线目录 `outputs/visualization_publishing/spotter_robocasa_episode_trace_20261128_01`，发布记录 `outputs/visualization_publishing/publish_20261128_145048_346625/publication.json`。本地浏览器已检查切换任务与语言、调用详情及缩放；标准发布通过远端哈希及公网入口检查。
