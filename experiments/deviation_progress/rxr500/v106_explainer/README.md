# EvoRecoveryNav v106 偏航识别与记忆更新

[打开方法图解](http://134.175.18.101/vln/evorecoverynav_v106_memory_web_20261217_02/index.html) · [轨迹回放](http://134.175.18.101/vln/evorecoverynav_v106_memory_web_20261217_02/index.html#replay) · [冻结记录](../run_20261216_evo_confirm_01/README.md)

默认的“方法图解”由 method.js 和 method.css 构成，构建时嵌入同一份 HTML。图中五组状态的输入输出连线、读写过程与报警分支都独立于轨迹数据，可通过 #structure、#cycle、#logic 定位。

“轨迹回放”选择三条 OpenNav-100 开发集失败轨迹来解释行进、反复冲突和停止复核，分别是 StreamVLN 247、ASENA 670、ASENA 1406。案例只用于解释机制。五组记忆是界面按用途的归纳。原实现把对应状态分布在多个读取和决策模块里。页面默认中文，英文保留展示字段的原文。

在项目根目录使用已安装 Pillow 的项目 Python 执行

```bash
python3 -B experiments/deviation_progress/rxr500/v106_explainer/build.py
```

构建器从同级的 run_20261216_evo_confirm_01 导入冻结配置、运行时和结果，依次读取历史问答，校验 v106 每窗分数、两类报警、总调用量与耗时。原始图按索引读出，缩放压缩供浏览。仅用保存的回答，不启动 Qwen 或导航。图表取自 metrics_long.csv 的 replay 和 E 两批。template.html 包括按这三个案例顺序对应的译文和解说，换样本须同步更新。

## 发布记录

### 方法图解与轨迹回放 02

- 2026-12-17 05:32:37 UTC 公开发布，记录编号 publish_20261217_053235_528430。沿用同一项目工作树中的标准发布器。
- 离线源 outputs/deviation_progress/rxr500/v106_explainer/index.html 的 SHA256 为 6d6fbbb1b5b30850b057904a33cdbd1946f9f662bc7280dcd2cbb6d404fc7148。
- 拆分版 outputs/visualization_publishing/evorecoverynav_v106_memory_web_20261217_02/index.html 共 148028 字节，SHA256 为 4cdcc1f38e3ebf65c28e7d5365ad5a60067f9cd694ce1a0f532712778ce6168b。入口与 142 张图均通过远端 SHA256 校验，公网入口 HEAD 200。本地 Chromium 检查中英文、窄屏、交互结构图、步骤切换、行进和停止判定，以及与轨迹回放间的切换。

### [轨迹回放原版 01](http://134.175.18.101/vln/evorecoverynav_v106_memory_web_20261217_01/index.html)

- 2026-12-17 04:32:35 UTC 发布。使用相同项目的 vln-rxr-online-e3c1c5b 工作树中已配置的标准发布器，记录编号 publish_20261217_043231_023483。
- 离线原版备份为 outputs/deviation_progress/rxr500/v106_explainer/index_20261217_01.html，SHA256 为 d0e6124d548e5df4394236ad95ce3dc04716c363ebcfbfb451ee674440e749a0。
- 拆分版位于 outputs/visualization_publishing/evorecoverynav_v106_memory_web_20261217_01/。入口 102398 字节，SHA256 为 411e9cc1ba39edd481b13b7b26f6cf8078a9f9c659ac68b108a7c8c3662aee7b，另有 142 个图像资源。
- 远端 SHA256 校验通过，公网入口 HEAD 200。桌面和窄屏交互检查在本地 Chromium 完成，包括语言、选窗、放大、记忆切换、动作模拟与统计口径。
