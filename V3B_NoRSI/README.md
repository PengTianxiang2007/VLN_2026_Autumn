# V3-B 无 RSI 固定版

2026-12-31 固定的暂定版 `api_branch_v004`，对应 Git 标签 `recovery-v3b-api-provisional-20261231`，提交 `101b92f`。本目录保存该版的实体文件，后续迭代另建目录。

## 方法

StreamVLN 或 ASENA 负责导航。Qwen4 MDW 每 10 步检查一次，连续两个有效窗口判断偏航后触发复核。复核、策略选择和恢复执行共用同一会话。恢复期间继续更新记忆，暂停行进偏航报警。每条任务共用 500 步，最多接管 3 次。导航和监督的随机种子分别为 100 和 2。

| 目录 | 内容 |
| --- | --- |
| [src/](src/) | [监督与记忆](src/core/evo_recovery/mdw_reader.py)、[恢复逻辑](src/core/evo_recovery/branch_recovery.py)、[Responses 会话](src/core/v3b_responses.py)、[导航适配](src/backbone/)和运行依赖 |
| [prompts/](prompts/) | [Qwen 监督提示词](prompts/qwen_mdw.json)和[恢复提示词](prompts/recovery.md) |
| [config/](config/) | [固定时的原始清单](config/locked.json)及[评分规则](config/scoring_v2.json)。各阶段的提示词见清单中的 `protocol.navigation_prompts` |
| [evaluation/](evaluation/) | 固定版本之后首次评测的[调度脚本快照](evaluation/driver/)、[共用任务清单](evaluation/cohort.csv)和[分组任务及原版对照](evaluation/tasks/) |

[文件索引](manifest.json)记录每个快照文件的来源和 SHA-256。原始清单保留固定当天的路径及状态。部分共享模块沿用含 `rsi` 的文件名，本版关闭 RSI。

## 校验与使用

在仓库根目录运行以下命令。校验仅需 Python 标准库，查看状态只读取本轮已有的 `status.json`。

```bash
python3 V3B_NoRSI/v3b.py check
python3 V3B_NoRSI/v3b.py status
```

两个模型先各跑 OpenNav-100，再各跑 R2R-300。`native.json` 是历史原版的配对成绩。OpenNav 的 StreamVLN 原版使用旧的提示词随机机制，比较时需注明这一差异。新成绩留在本轮输出目录，不写入固定版。

仅在需要启动或续跑[这一轮评测](../experiments/agent_recovery/api_branch_v004/run_20261231_open200_r2r600_01/README.md)时使用 `python3 V3B_NoRSI/v3b.py start`。入口会比对快照与仓库文件，再调用同一轮的调度器，沿用原有的互斥锁和进度。请勿直接执行 `evaluation/driver/` 下依赖原始路径的脚本副本。

本目录可单独查阅和校验。运行仍需原仓库的共享依赖、原版对照记录、模型环境、数据和本地 API 配置。
