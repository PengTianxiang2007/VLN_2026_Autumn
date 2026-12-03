# RxR30 简化提示词偏航评审

在冻结失败集 C01–C30 上重新执行[两例验证所用的简化提示词](../run_20261201_simple_segment_c19_c23_01/prompt_en.txt)。复用保留前帧版本的有效节点与原版 RGB 轨迹，Habitat seed 100。C21 的 F0 同时是起始观察与有效节点，从该帧以空进度开始。各例追加实际终止帧，首次报偏航即结束该例的评审。每段至多均匀抽取八张图，包含两端，继续传入上一个节点在本次运行确认的累计进度。

使用本项目已常驻的 GPU 1 Qwen3.8-27B-FP8，推理 seed 2、temperature 0、关闭 thinking，单并发。启动命令为 `python3 -Bm experiments.deviation_progress.rxr30_v006.run_20261201_simple_segment_rxr30_01.run`。输出目录保存运行计划、源文件快照、逐段原答与计时、逐例结果和最终 summary.json。[运行输出](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_simple_segment_rxr30_01/)。

## 完成结果

已完成 30/30 条，技术跳过 0 条。共 210 次区间评审，单次端到端平均 5.37 秒。C15 在 F41→F77 报偏航，其余 29 条评审到终止帧均未报警。整批墙钟 1153.73 秒。

当前版与配对原版的导航 SR、平均 SPL 均暂无，已评分 0 条。[最终汇总](../../../../outputs/deviation_progress/rxr30_v006/run_20261201_simple_segment_rxr30_01/summary.json)。
