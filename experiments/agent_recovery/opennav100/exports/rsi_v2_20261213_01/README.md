# RSI v2 交互演示

取自 [ASENA 与 Sol 六轮实验](../../run_20261212_asena_sol_xhigh_rsi6/README.md)。使用 OpenNav100 的第 70 号任务，seed 100，第五轮从原始起点运行，W4 接管，复盘生成 W5。第六轮用于展示新记忆的使用。场景为示意，路径取自实际记录。只导出既有结果，无新推理。版本为 Git 85b1f9e 加本地 RSI 增量和本目录源码。

在仓库根目录执行下列命令导出单文件页面。

```sh
python3 -B experiments/agent_recovery/opennav100/exports/rsi_v2_20261213_01/build.py
```

## 发布完成

[http://134.175.18.101/vln/opennav100_rsi_v2_20261213_01/index.html](http://134.175.18.101/vln/opennav100_rsi_v2_20261213_01/index.html) 于 2026-12-13T06:39:20.795382+00:00 发布。版本 `opennav100_rsi_v2_20261213_01`。

- 离线源文件为 `outputs/agent_recovery/opennav100/exports/rsi_v2_20261213_01/index.html`，SHA256 为 `6bd24c0f404356f51a89f14ae964cf87dab3d6484329981aba7464137722b4d2`。
- 在线目录为 `outputs/visualization_publishing/opennav100_rsi_v2_20261213_01/`，入口 SHA256 为 `ac3c3e20c563185d182fb902629bf104d7316a3a157c72fa4bf9635690320457`。
- 发布记录位于 `/mnt/fdu/gezuhao/workspace/PengTianxiang/codex/worktrees/vln-rxr-online-e3c1c5b/outputs/visualization_publishing/publish_20261213_063918_184749/publication.json`。使用同仓库 e3c1c5b 工作树中已有认证的同版发布脚本。发布记录中的提交号指发布脚本所在工作树。
- 本地 Chromium 检查中文和英文的五个步骤、画面与指令切换、播放暂停、重置、经验选项、成绩、桌面与移动布局。23 张图均可解码。远端全部 24 个文件 SHA256 通过，公网入口 HEAD 200。未另做公网浏览器回放。
