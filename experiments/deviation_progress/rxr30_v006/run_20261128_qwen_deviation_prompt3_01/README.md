# GPU1 Qwen27B 偏航判定三例配对计时

**Qwen精简版1** 是本次实测的偏航判定版本，只输出 `verdict` 和 `semantic_progress`。[冻结的完整提示词](qwen_short_v1_prompt_zh.txt) 的 SHA256 为 `e477d37ca1d25a2432dd1c9ef436296bf70f0d0e47e6f475429a81cc7c96afbf`。

目的为比较原九字段输出与本次两字段输出的单次延迟、输出长度、判定和中文进度。3 个不同 episode 各取一个非零区间，沿用 RxR 30 条冻结实验的用户消息、历史中文进度、端点及区间图像。每版每区间各实际跑一次，共 6 次串行请求。

| 运行顺序 | 窗口 | episode | 选择依据 | 两版顺序 |
|---|---|---|---|---|
| 1 | C02 F6→F16 | 1825 | 历史首次可选的偏航样本 | 原版、精简版 |
| 2 | C03 F9→F19 | 1504 | 独立轨迹中的一致样本 | 精简版、原版 |
| 3 | C04 F7→F36 | 6858 | 会话中已讨论的不确定样本 | 原版、精简版 |

各请求使用 7 张原图，模型为项目常驻 GPU1 Qwen3.8-27B-FP8，端口 49049，服务 PID 4141183，GPU 引擎 4144557。复用历史参数 seed 2、temperature 0、top_p 1、关闭 thinking、max_tokens 8192。使用原区间评审函数的 elapsed_seconds（请求图文构造后开始，到完整响应解析、校验结束）。每组原版请求体哈希应与历史冻结请求相同。原版沿用九字段校验，精简版校验三分类和中文进度字符串或 null。单窗口比较使用固定历史进度，不把本轮生成的进度传给其他样本。

基线提交 `27abd48839c66f95605d59451c5bfbc19d2cb737`。[实验代码](run.py) 和[新版输出段](short_output.txt) 在本目录，实际两版完整提示词、哈希及请求响应写入同名 outputs 目录。启动命令如下。

```bash
/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python -Bu experiments/deviation_progress/rxr30_v006/run_20261128_qwen_deviation_prompt3_01/run.py
```

## 实测结果

完成于 2026-11-28 15:50:57 UTC。6 次串行调用均收到 HTTP 200。原版 3/3 次通过九字段校验；精简版 2/3 次通过两字段校验。三次原版完整请求哈希分别与对应的历史请求一致。

| 区间 | 原版秒 / 输出 tokens | 精简版秒 / 输出 tokens | 原版判定 | 精简版判定 |
|---|---:|---:|---|---|
| C02 F6→F16 | 27.876 / 506 | 4.525 / 69 | deviated | consistent |
| C03 F9→F19 | 34.599 / 644 | 4.706 / 71 | consistent | consistent |
| C04 F7→F36 | 47.422 / 884 | 0.958 / 2 | uncertain | 无有效输出，模型原答为 `{}` |

全部请求的实耗时为 109.897 秒与 10.189 秒，精简版含一次空对象。只比较两版均通过校验的两对，累计为 62.475 秒与 9.231 秒，减少 85.22%；判定一致 1/2。原版报警样本 C02 在精简版被判为一致并生成新进度；原版指向“向米色椅子后方左转”的指令冲突，精简版将沿台球桌左侧朝玻璃双开门行走写为已确认进度。C03 两版均记录已接近楼梯口。C04 精简版正常停止但未返回两个必需字段，未进入任何判定分支。每个版本每个区间仅一次，未在失败后另加请求。尚无人工真值，未验证后续导航效果。

[逐次计时和结果](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_deviation_prompt3_01/calls.json) · [C04 精简版原始回答](../../../../outputs/deviation_progress/rxr30_v006/run_20261128_qwen_deviation_prompt3_01/6858/short.response.json)
