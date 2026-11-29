# RxR 10例完整方法偏航判断

从11月27日30条轨迹的398个v002/active原始候选出发，用线性插值的第75百分位过滤掉候选数大于12的轨迹。保留原清单顺序，从23例中用Python Random(2)无放回抽10例，名单和候选见manifest.json。Habitat原复现配置seed 100，2只用于抽样。

每例独立进程、独立会话，10路并行。新判断均使用gpt-6.2-astra、medium和7892。本地逐步提供原始前视PNG，v006.1三视时刻（F−2、F0、F+2）资格/去重、codex_memory_v002偏航进度和最大6帧间隔补图。首个偏航报警结束该例，否则评至END。记录报警区间、报警可用帧、理由和回退目标。技术错误另计。不运行仿真或恢复，没有新增导航评分。

从工作树根目录执行：`/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu scripts/run_rxr10_checkpoint_review.py launch /mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn`。同名outputs目录保留workers.json、每例review/、outcome.json或error.json，最后生成completion.json。

启动确认：主管2479283，10/10个独立进程均已发起真实初始化请求，交后台。

已完成 10/10 例、52 次区间判断；5 例途中报警，3 例终点首次报警，2 例直到终点未报警。[可视化导出记录](exports/review_map_20261127_01/README.md)。

[十例独立 C11 模板回放](exports/standalone_c11_20261127_01/README.md)。
