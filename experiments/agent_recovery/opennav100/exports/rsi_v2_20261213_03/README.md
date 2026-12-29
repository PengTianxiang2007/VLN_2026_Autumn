# RSI v2 交互演示

取自 [ASENA 与 Sol 六轮实验](../../run_20261212_asena_sol_xhigh_rsi6/README.md)。使用 OpenNav100 的第 70 号任务，seed 100，第五轮从原始起点运行，W4 接管，复盘生成 W5。第六轮用于展示新记忆的使用。场景为示意，路径取自实际记录。只导出既有结果，无新推理。版本为 Git 85b1f9e 加本地 RSI 增量和本目录源码。

在仓库根目录执行下列命令导出单文件页面。

```sh
python3 -B experiments/agent_recovery/opennav100/exports/rsi_v2_20261213_03/build.py
```

## 记忆样例与工作流程

对照 W0、W4 和 W5 的真实文件及第 6 轮的执行日志展示 70 号任务。技能参数按日志还原。使用本地 Chromium 检查两种语言、桌面与手机、四个示例、图片和代码展开。

[opennav100_rsi_v2_20261213_03](http://134.175.18.101/vln/opennav100_rsi_v2_20261213_03/index.html#memory) 于 2026-12-13T06:51:50.317343+00:00 发布，远端 29 个文件 SHA256 校验通过，公网入口 HEAD 200。未做线上浏览器复测。

离线文件 `outputs/agent_recovery/opennav100/exports/rsi_v2_20261213_03/index.html` 的 SHA256 为 `d6e28c60a14b0aae5d3ce0c82ff3266786956dd480268376e9b1e07598e197be`。在线目录 `outputs/visualization_publishing/opennav100_rsi_v2_20261213_03/` 的入口 SHA256 为 `449e53fabe17712423f46f3b9e0bcf368b2fcc331efc4ecf97fc6a3882f7e0da`。使用 e3c1c5b 工作树同版发布工具，记录位于 `/mnt/fdu/gezuhao/workspace/PengTianxiang/codex/worktrees/vln-rxr-online-e3c1c5b/outputs/visualization_publishing/publish_20261213_065146_633454/publication.json`。
