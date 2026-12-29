# M13-simple · 任务内一条时间线

2026-12-17 已完成。代码基于 85b1f9e5bc3c761b07554b3c90387851a56120be 工作树及未提交变更，见 `source.sha256`。默认 `scripts/run_memory_supervision.py` 走标准库实现，旧对照显式加 `--version M13-diff`。历史代码及冻结记录保留。

[完整 AI 阅读版](EvoRecoveryNav_M13-simple.md) · [下载 Markdown](http://134.175.18.101/vln/evorecoverynav_m13_simple_markdown_20261217_01/index.html#download) · [对照表](summary.csv) · [附加分支与阈值对照](contrast.csv)

## 方法与范围

项目当前仅监督。ASENA、StreamVLN 和 Qwen3.8-27B-FP8 冻结。只读前视 RGB、原指令、已执行动作与拟停。没有新增视觉算法或额外模型。不写共享经验，不接管，不恢复，不做 RSI。不生成逐句进度与拓扑图，保留时间线、图像引用和指令一致性判断。新入口无需旧的实验路径和模型特征。代码见 `core/evo_recovery/simple.py` 和 `core/evo_recovery/simple_replay.py`。

先用 OpenNav 两位专家共 200 条记录开发。单次 m>2.5 或连续两次局部 wrong 的首个简化方案在 RxR D/E 检出 117/234，成功报警 52/366。随后用同批数据检查连续确认与终点判断，取消局部摘要。最终途中连续两个检查点 m>1，拟停当次 m>1.5。D/E 各 300 条是回顾数据，参与选版，不是独立测试。F 的 300 条缺少 1345 次必需提问，整批排除。未用缺失问答冒充不报警。

## 复算

使用项目现有 qwen27b-vllm Python 与原工作区存档，在本目录运行。导航 seed 100，Qwen 解码 seed 2。线上运行示例见方法第 7 节。回放读取原始问答缓存，按任务、检查点、问题、帧序列、上下文匹配，二元问题文本与历史源代码核对。只在计分时读取原轨迹结果。旧问答数量沿用 M13-lite，与 M13-diff 的问答相同。

```bash
python3 -B replay_simple.py
python3 -B contrast.py
python3 -B check_cli.py
```

`replay_simple.py` 生成 `outputs/deviation_progress/rxr500/run_20261217_simple_01/{pairs,summary}.csv`。`contrast.py` 计算 F 覆盖率并写 `contrast.csv`。其中 1 与 1.5 两列组指途中与拟停都使用该阈值，added 指额外允许局部连错触发。`check_cli.py` 用模拟 Qwen 检查两位专家、STOP 优先、连续冲突、首报快照和提前退出。另在一条真实录制执行新版与旧版 `--check-inputs`。全程没有重新跑模型。原始问答和专家录制依赖完整项目工作区，交付包内仅附监督器源码、回放脚本和脱离图像即可阅读的结果。

## 结果与限制

合计 800 条，旧版检出 206/309，成功报警 69/491。精简版检出 177/309，成功报警 63/491。原版导航与两套监督共用 SR 491/800 (61.38%)，平均 SPL 0.5330。完整回放总请求 26410 降到 5635。RxR D/E 各专家的成功报警均低于 20%，但 OpenNav StreamVLN 10/49 超过 20%。OpenNav ASENA 检出由 21/24 降至 11/24。后续如果更看重恢复前的发现时机，优先独立验证提前检出与终点检出，不要仅凭总报警选择。

## 文档发布

2026-12-17 13:49:05 UTC。来源为同名输出目录 `markdown/index.html` 与 `markdown/Markdown.zip`。发布记录见 `publication.json`。远端两文件 SHA256 已核对，页面 HTTP 200。本地浏览器下载文件与源码中的 Markdown 逐字节相同。

- 页面 SHA256 `0832bc26d42be99f3440a0dc162ff1758e9c55fb7a53fb283d4ae919e8773cb4`
- ZIP SHA256 `fa17f40cae157cd16d6837efb59fabe9082a125ecfe00f51b420c0224c8617bb`
- Markdown SHA256 `caef45f710a2fe51f0ed451aecade38c829bec410f1bf6de43b00d83728b4041`
