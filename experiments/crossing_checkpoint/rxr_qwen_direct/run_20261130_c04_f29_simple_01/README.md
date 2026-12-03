# RxR30 C04 F29 单帧回退点简短问句

仅询问当前位置能否选择通往不同空间的支路，使用[英文原句](prompt_en.txt)。只发送 episode 6858 的 F29 原始前视 PNG 一次。沿用原导航 seed 100，GPU 1 本地 Qwen3.8-27B-FP8，temperature 0、请求 seed 2、thinking 关闭。只允许回答 YES 或 NO。独立于此前的六图选一实验。工作树基线 ba9159f19ec19f688b71a63503e47a98e377c550，本次新增的脚本、图片和提示词哈希保存在输出。启动命令为 `python3 -B experiments/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_f29_simple_01/run.py`。

## 结果

模型原答 YES。单次请求 0.2646 秒，从读图到完整应答 0.2686 秒。F29 原图可见两个相邻敞开的门洞。本次为单帧判断，前次 F24–F29 整组提问方式与图片数量均不同。当前版与配对原版的导航 SR、平均 SPL 均为“暂无，已评分 0 条”。[模型原答与计时](../../../../outputs/crossing_checkpoint/rxr_qwen_direct/run_20261130_c04_f29_simple_01/result.json)。
