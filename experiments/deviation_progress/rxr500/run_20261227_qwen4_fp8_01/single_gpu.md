# Qwen4-35B-A3B 单卡候选评估

2026-12-27 UTC，审核前的网上调研。下载范围限于已有授权的官方 FP8。审核前仅查询公开说明和文件清单。用户随后批准首选方案，[UD-Q4_K_M](../run_20261227_qwen4_gguf_01/README.md) 已于 17:14:50 UTC 下载并完成校验。

## 按主流程度优先的推荐

最终推荐 [Unsloth Qwen4-35B-A3B-GGUF](https://www.modelscope.cn/models/unsloth/Qwen4-35B-A3B-GGUF) 的 UD-Q4_K_M 两个分片加 mmproj-BF16.gguf，llama.cpp CUDA 单卡。按[魔搭文件清单](https://www.modelscope.cn/api/v1/models/unsloth/Qwen4-35B-A3B-GGUF/repo/files?Revision=master&Recursive=true)合计 33.609 GiB，其中视觉文件 0.841 GiB。在此前空闲约 39.7 GiB 的卡上，静态文件外约剩 6 GiB。魔搭仓库下载量支持主流程度判断，下载计数包含不同量化档位。[社区对比表](https://github.com/2409324124/Qwen4-35B-A3B-Benchmarks/blob/main/README.en.md)给出该版文本 top-token 一致率 93.20%，不能解释为导航正确率。首次推荐更看重同卡运行记录，按用户新增的普及度优先条件将 Unsloth 排到首位。两份发布的权重和视觉文件都不同，不能将下面一版的测速直接套用到 Unsloth。

## 同款 GPU 公开实测参考 ggml-org Q4_K_M

[魔搭模型页](https://www.modelscope.cn/models/ggml-org/Qwen4-35B-A3B-GGUF)提供 ggml-org 的 Q4_K_M 权重和 Q8_0 视觉模型。按[仓库文件清单](https://www.modelscope.cn/api/v1/models/ggml-org/Qwen4-35B-A3B-GGUF/repo/files?Revision=master&Recursive=true)加总三片 Qwen4-35B-A3B-Q4_K_M 与 mmproj-Qwen4-35B-A3B-Q8_0.gguf，分别 30.639 和 0.572 GiB，共 31.211 GiB。未计可选 MTP。魔搭检索时仓库累计下载约 14.3 万次，含全部量化档。

[单张 4090 48GB 实测](https://www.hummingg.com/2026/12/05/qwen4-35b-a3b-q4km-4090-1m-context-benchmark/)和本机 nvidia-smi 都报告 49,140 MiB。该测试使用 llama.cpp CUDA b12977、同名 GGUF、单并发、关闭思考、无 MTP，128K 合成文本的短输出约 104 tokens/s，显存采样峰值 23.5 GiB。该证据支持单卡推理，不足以证明多图偏航任务的速度和正确率。该文提到未按要求输出平铺 JSON，评测应保留结构化语法约束。

[发布方说明](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF)显示采用 IQ4_NL 压缩 PLE 嵌入表，并提供 Q8_0 视觉投影。llama.cpp 默认对大表进行懒加载，实测的 23.5 GiB 不可作为全 GPU 驻留预算。本机较空闲的健康卡有约 39.7 GiB 可用，按静态文件估算剩约 8.5 GiB 用于运行开销。KV、视觉激活、缓冲区和实际张量放置仍须实测。该版本需要支持 [Qwen4 的 llama.cpp](https://github.com/ggml-org/llama.cpp/pull/33626)，当前实验使用 vLLM，性能差异会受推理后端影响。

## 同口径筛选

| 候选 | 权重及视觉文件 | 判断依据 |
|---|---:|---|
| [ggml-org Q4_K_M](https://www.modelscope.cn/models/ggml-org/Qwen4-35B-A3B-GGUF) | 31.21 GiB | 在同规格单卡上有直接实测，留给多图和缓存的空间最多 |
| [Unsloth UD-Q4_K_M + BF16 视觉文件](https://www.modelscope.cn/models/unsloth/Qwen4-35B-A3B-GGUF) | 33.61 GiB | 魔搭全仓下载约 436 万，保留 BF16 视觉投影。[社区测试](https://github.com/2409324124/Qwen4-35B-A3B-Benchmarks/blob/main/README.en.md)有文本质量数据，未确认本机八图全驻留表现 |
| [chuanSir AWQ W4A16](https://www.modelscope.cn/models/chuanSir/Qwen4-35B-A3B-AWQ-W4A16) | 35.31 GiB | 魔搭全仓下载约 384，模型说明与配置中 PLE 精度不一致，显存余量更小 |
| [官方 FP8](https://www.modelscope.cn/models/Qwen/Qwen4-35B-A3B-FP8) | 56.03 GiB | 本机 0 号卡并发 1、KV 1 GiB、无卸载，实际加载时 CUDA OOM |

## 审核后验证口径

若获准下载，通过魔搭直连。验证单张空闲卡、无 CPU 和磁盘权重卸载、16K 上下文、单并发、8 张相机帧、关闭思考。检查显存峰值、每个权重缓冲区的位置、视觉输入与回答格式、时空记忆更新和拟停复核。记录首帧批次预热与稳态耗时。比较同一批 BF16、FP8 的失败检出与成功误报。尚无该任务的 4-bit 实测结果。
