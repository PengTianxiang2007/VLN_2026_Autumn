# DeepSeek 回退点去重输出格式配对计时

已登记。对同一组 5 个冻结窗口各调用两版提示词一次，测量完整单次比较和两版累计耗时。一次只发一个请求。采用 C14 的 4 个有模型调用的窗口和 C16 的首个窗口，含上次讨论的 C14 F35→F43。顺序为 C14 S02、S03、S06、S08，再到 C16 S02。奇数对先原版，偶数对先精简版。

沿用 RxR seed 2 已存观测、原去重器的图文、判断规则和请求参数。API 使用 deepseek-flash，thinking enabled，reasoning_effort high，JSON，max_tokens 32768，非流式，沿用历史 API 参数未设生成 seed。计时从原比较函数开始至收到完整响应并完成校验，含读图和客户端打包，单位秒。原版使用原七字段校验，精简版只校验 relation 枚举。逐调用保存可见输出、推理与缓存 token 数。五对结果的一致性只用于比较输出，未使用人工真值。

基线提交 `27abd48839c66f95605d59451c5bfbc19d2cb737`。独立运行入口 [run.py](run.py) 读取冻结提示词和[替换的输出段](short_output.txt)，两份完整 prompt、源码哈希和各次原始响应写入 `outputs/deviation_progress/rxr30_v006/run_20261128_deepseek_dedup_prompt5_01/`。从仓库根目录运行以下命令，API 密钥在终端隐藏输入。

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu experiments/deviation_progress/rxr30_v006/run_20261128_deepseek_dedup_prompt5_01/run.py
```

## 完成结果

10/10 次请求返回 HTTP 200 并通过各自的 JSON 校验。结束于 2026-11-28 15:39:14 UTC。原版 5 次累计 194.047 秒，均值 38.809 秒，中位数 42.623 秒；精简版累计 145.845 秒，均值 29.169 秒，中位数 15.240 秒。总时间减少 48.202 秒（24.84%）。原版与精简版的可见输出总量分别为 1006、30 tokens，推理总量分别为 35200、25578 tokens。服务报告每次原版命中 768 个缓存 token、精简版 512 个。每对只测一次，服务推理长度和响应耗时均会波动。

| 窗口 | 原版秒 | 精简版秒 | 原版判定 | 精简版判定 |
|---|---:|---:|---|---|
| C14 F0→F7 | 46.204 | 15.240 | same | same |
| C14 F7→F15 | 42.623 | 49.297 | different | same |
| C14 F35→F43 | 36.651 | 54.997 | different | different |
| C14 F75→F82 | 21.806 | 13.634 | uncertain | different |
| C16 F0→F7 | 46.763 | 12.677 | same | same |

判定一致 3/5，实际去重动作一致 4/5。C14 F7→F15 由保留旧点改为删除旧点。精简版该窗口推理 8872 tokens，C14 F35→F43 推理 9683 tokens，两项都比原版用时长。原始记录见 [calls.json](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_deepseek_dedup_prompt5_01/calls.json)。同五对的 [GPU1 Qwen 实验](../run_20261128_qwen_dedup_prompt5_01/README.md) 另行登记。
