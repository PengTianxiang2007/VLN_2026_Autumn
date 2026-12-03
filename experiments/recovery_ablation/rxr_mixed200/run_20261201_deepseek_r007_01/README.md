# DeepSeek Flash 完整组接管 R007

单例 R007，episode 837，原版 Habitat seed 100，在 F76 恢复位姿，原始路径计入评分。复用[55 条完整组](../run_20261201_pair55_gpu1_01/README.md)的原始英文 prompt、此前各帧及有效回退点 JSON。接管后最多 300 次移动或转向。通过用户指定的 codex-deepseek/home 配置、--no-daemon 和 deepseek-flash 直连，推理参数沿用配置 max，GPU 1 运行一个 Habitat 实例。

运行命令为 `python3 -Bu -m experiments.recovery_ablation.rxr_mixed200.run_20261201_deepseek_r007_01.run`。实际 Git 版本、工作区源码快照哈希及输入来源见[清单](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_deepseek_r007_01/manifest.json)。控制、读取与评分见[单例输出](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_deepseek_r007_01/full/R007/)和[运行状态](../../../../outputs/recovery_ablation/rxr_mixed200/run_20261201_deepseek_r007_01/status.json)。

## 后台队列最终结果

- full：暂无，已评分 0 条。同 ID 和 seed 的原版：暂无，已评分 0 条。技术跳过 1 条。
