# 无 RSI 的 V3-B 评测 · OpenNav-100 和 R2R-300

2026-12-31 07:23:54 UTC，后台调度已启动，初始状态为 `waiting_for_gpus`。tmux 会话 `v004_open200_r2r600`，初始调度 PID 1679650。先后顺序和任务数量已在四组启动清单中固定。实时状态以输出目录的 `status.json` 为准。

2026-12-31 UTC。按用户指定，先跑完整 OpenNav-100，StreamVLN、ASENA 各 100 条。两组全部评分并通过记录检查后，接续 R2R-CE val_unseen 同一份 300 条任务，两个专家各 300 条。共 800 条新版评测，不启动 RxR。

## 版本及对照

使用 [api_branch_v004](../README.md) 和 [锁定清单](../locked.json)，对应 Git 标签 `recovery-v3b-api-provisional-20261231`、提交 `101b92f`。本目录新增独立启动、调度与验收脚本。各组 launch.json 及 source/ 冻结实际运行源码，未改变方法和提示词。配置直连，密钥仅由调度器在本机读取。

每条共享 500 步，最多 3 次接管。导航 seed 100，监督 seed 2，StreamVLN 使用逐任务的提示词随机状态。两个专家共用 [任务清单](cohort.csv)，按任务 ID、场景、指令和 seed 核验原版。SR 分母仅含已评分任务，平均 SPL 包括失败。策略失败按协议计 0，未解决的技术中断单列。

| 阶段 | StreamVLN | ASENA | 原版来源 |
|---|---|---|---|
| OpenNav | [100 条](stream_open100/episodes.txt) | [100 条](asena_open100/episodes.txt) | [历史原版](../../api_branch_v001/run_20261230_v3b_500_01/README.md)，其中 StreamVLN 的提示词随机状态按旧机制生成，差异包含此项影响 |
| R2R | [300 条](stream_r2r300/episodes.txt) | [300 条](asena_r2r300/episodes.txt) | [逐任务随机原版](../../api_branch_v003/run_20261230_v3b_r2r300_01/README.md)，已逐条复核 600 份评分 |

## 调度与验收

从仓库根目录启动。调度锁防止重复运行，恢复时只领取未评分且符合重试条件的任务。每条任务最多尝试 6 次。

```bash
bash experiments/agent_recovery/api_branch_v004/run_20261231_open200_r2r600_01/start.sh
```

每 12 秒检查空闲 GPU。两次检查均符合条件后才尝试领取卡对。每对一张承载导航、一张承载 Qwen，常驻服务就绪后再派发任务。最多 4 对，恢复会话并发上限 15。只有一对时按顺序跑两位专家，切换时保留双卡锁和 Qwen。先完成的专家可将卡对交给剩余任务。

两阶段均核对唯一配对、步数、Qwen 引用、报警与交还记录。未触发的行为另列，验收不按成绩筛选。任何一组未通过验收、遇到需人工处理的中断或用尽重试次数，均不能进入下一阶段。

输出目录为 `outputs/agent_recovery/api_branch_v004/run_20261231_open200_r2r600_01/`。调度状态见 `status.json` 和 `dispatcher.log`，每组汇总见本目录各组的 `summary.json` 和评分后生成的 `paired.csv`。两阶段分别导出 `open200_audit.json`、`open200_paired.csv` 和 `r2r600_audit.json`、`r2r600_paired.csv`。只有两阶段都通过才写入 `done`。
