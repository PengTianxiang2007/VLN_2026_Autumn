# RxR30 用户原文偏航评审

使用用户给出的完整英文 [prompt](prompt_en.txt)。只删除上一轮擅自加入的核对和转弯、入口判据。复用同一批 30 条冻结轨迹、有效节点和终止帧，每段最多 8 张图，首段进度为空，后续传入先前输出的原文前缀，首次偏航停止。沿用已有约束解码、计时、温度 0、推理 seed 2、轨迹 Habitat seed 100。GPU 0、1 各 15 条，按 case 编号奇偶分配。

启动命令为 `python3 -Bu -m experiments.deviation_progress.rxr30_v006.run_20261201_prefix_verbatim_dual30_02.run`。输出保存在 `outputs/deviation_progress/rxr30_v006/run_20261201_prefix_verbatim_dual30_02/`；其中 plan.json 登记实际 Git 提交、源文件哈希和节点，逐条 calls.jsonl 保存回答和耗时，summary.json 在批次结束时生成。本次仅做离线识别。

用户在运行期间指定 GPU 0 的 Qwen 此后常驻，以当前服务记录 resident.json 为准。

## 完成结果

已完成 30/30 条，技术跳过 0 条。30 条均报警，26 条首段报警。共 35 次区间判断，单次端到端平均 1.16 秒，批次墙钟 293.74 秒（含 GPU 0 加载等待）。两卡各处理 15 条。报警位置未经逐段标注核验。
