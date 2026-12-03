# RxR 八条 Qwen 报警与 Astra 恢复配对回放

两批独立运行共 8 条正式评分，选自 Qwen Crossing 已报警的原版失败案例，Habitat seed 100。恢复版为 GPT-6.2 Astra medium。正式结果按相同 episode 配对，恢复版 SR 7/8（87.5%）、平均 SPL 0.612738，原版 SR 0/8（0%）、平均 SPL 0。C07/3998 用完 240 次移动后失败。无技术跳过。

[打开在线回放](http://134.175.18.101/vln/rxr_qwen_astra_recovery8_20261130_01/index.html)，或[下载离线 ZIP](../../../../../../outputs/recovery_ablation/rxr30/run_20261130_06_qwen_alarm_astra5/exports/paired8_20261130_01/rxr_qwen_astra_recovery8.zip)，解压打开 index.html。页面沿用 core/rxr_branch_replay.html 的前视 RGB、俯视图与同步滑条，默认中文。可切换两版轨迹与画面，跳转 Qwen 评审节点、实际接手帧及各自终点。紫线取自 Astra 接手后所有真实动作，日志没有单独标注实际回到某一节点的时刻，8 条均无物理回退跳转。

## 数据与导出

- [前三条运行记录](../../../run_20261130_05_qwen_alarm_astra3/README.md)和[追加五条运行记录](../../README.md)。依次为 C02、C04、C05、C07、C08、C11、C12、C13。
- 复用原版 1690 帧与冻结 Qwen 评审。恢复视图覆盖 8 张接手图像与全部 1023 次工具回执的 RGB，使用各运行的 placement.json、calls.jsonl、frames、final.txt 和 result.json。地图只标记实际评审的有效节点。
- 从仓库根目录用带 Pillow 的现有环境运行 [build.py](build.py)。配套 [界面](panels.html)和[回放交互](replay.js)。脚本要求新输出目录，已生成的历史导出保留。
- [离线入口](../../../../../../outputs/recovery_ablation/rxr30/run_20261130_06_qwen_alarm_astra5/exports/paired8_20261130_01/index.html) SHA256 为 7aa974746ddff2d77ab0370e07fe38f88e71b02f3929aa6cb3ee8d8f07f17ff0。离线 ZIP SHA256 为 21d9c0e93a0b78ba08391fde765874f0caca1e93eafd4bc4dc4406ffd4072b85。
- [在线清单](../../../../../../outputs/recovery_ablation/rxr30/run_20261130_06_qwen_alarm_astra5/exports/paired8_20261130_01/online/online_manifest.json)。原版媒体复用已发布且哈希相同的 sampler_v002_active 资源。在线入口 SHA256 为 ea7cf6fe93f9786d24d0b56be715bef0fb7f280542a2bbac1cccb1e41749316e。

2026-11-30 06:31 UTC 发布，版本 rxr_qwen_astra_recovery8_20261130_01。远端文件 SHA256 校验通过，公网入口及抽查的原版底图、原版 RGB、恢复 RGB 均返回 HTTP 200。本地 Chromium 逐例检查了双语切换、两版终止图像、底图、同步进度条，并检查评审节点和地图缩放。[发布记录](../../../../../../outputs/visualization_publishing/publish_20261130_063113_056182/publication.json)
