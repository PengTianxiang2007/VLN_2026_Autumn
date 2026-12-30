# StreamVLN V3-B · RxR F 的 30 条接管回放

2026-12-30。只读导出同一批 [StreamVLN 150 条](../../README.md)正式得分的接管案例。导航 seed 100，监督 seed 2。仅收录实际交还过新指令的任务。按最终评分选 22 条成功、8 条失败，抽样不用于重新估计整体成功率。保留 21 条从失败变为成功的记录和 4 条从成功变为失败的记录，另选两版都成功的 5427 和两版都失败的 2021、8918、4680、7201，覆盖原地改写、物理接管、反复纠偏和耗尽步数。只读历史 RGB、动作及评分，按同 ID 和 seed 匹配原版，使用导航网格离线重建。不调用模型，不修改后台调度。沿用 T2 的配对回放模板和发布方式，使用独立目录。

在仓库根目录激活 activate-streamvln.sh，依次运行本目录的 source.py、content.py、track.py、mapdata.py、media.py 和 build.py --zip。静态发布名为 streamvln_v3b_rxrf_recovery30_web_20261230_01。

## 样本与展示

基于 97912868e306dab573976c3e703f0e7d714f5d62 和登记时的工作区。[选例和评分](selection.csv)覆盖 30 个不同任务，V3-B 成功 22/30（73.3%），平均 SPL 0.3646，同 seed 原版 5/30（16.7%），平均 SPL 0.1109。全量 150 条中原版 87/150（58.0%），平均 SPL 0.5008，V3-B 108/150（72.0%），平均 SPL 0.5692。同条件的 Sol 全接管对照缺失。统计按每次实际接管所选的策略计算，改写前可能也有原地转向。

| 范围 | 发生接管的任务 | 原地改写 | 物理接管 | 误报放行，另计 |
|---|---:|---:|---:|---:|
| 全批 150 条 | 44 | 71/91（78.0%） | 20/91（22.0%） | 75 |
| 回放 30 条 | 30 | 39/56（69.6%） | 17/56（30.4%） | 38 |

- 回放中 15 条仅改写，7 条仅物理接管，8 条两种都用过。按接管方式筛选时包含混用的任务。所有任务都可分别切换到同 seed 原版。两版独立计步，均保留第 0 帧和终帧。16 条在首次报警观测帧或之前已有动作差异，配对结果变化不一定由接管造成。
- 记录的 7,562 帧 V3-B 和 4,715 帧原始 RGB 共 12,277 帧。保留 640 × 480，按实际动作使用 Habitat-Sim 导航网格离线重建，未调用渲染器。重建轨迹与网格邻域吻合，60 条成功标记和SPL 逐条一致。没有向专家提供真值导航信息。地图可独立切换两版轨迹、报警、评审、纠偏、记忆分叉和选定回退分叉点。分叉点标记为选路时的历史锚点，物理路线按实际动作绘制。
- 监督报警对应观测帧，接管对应异步复核发生时的帧，后续步数截至下一次实际接管或终局。选路记录保留模型原文，6262 的第三次及 2170 的第一次仅记录了方式。专家预览动作可能与最终执行不同。取图列表按各阶段显式调图记录展示。30 条原始指令、56 条交还指令和 56 条选路记录逐个关联[中英文正文](translations.json)。
- 前端基于[过往配对回放](../../../../../evo_recovery_v001/run_20261219_stream_three_full_01/exports/recovery_replay_01/README.md)，首次进入定位于 9387 接管帧。网页版按需加载 896 个图像分块，含 10,593 个任务内去重画面。离线包解压后直接打开 index.html。

## 发布与验证

2026-12-30 07:15 UTC 已发布[全部 30 条](http://134.175.18.101/vln/streamvln_v3b_rxrf_recovery30_web_20261230_01/index.html)、[仅看失败](http://134.175.18.101/vln/streamvln_v3b_rxrf_recovery30_web_20261230_01/index.html#2021/v3b/114/loss)和[离线 ZIP](http://134.175.18.101/vln/streamvln_v3b_rxrf_recovery30_web_20261230_01/StreamVLN_V3B_RxR_30.zip)。发布版本为 streamvln_v3b_rxrf_recovery30_web_20261230_01。本机目录为 `outputs/agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01/stream_rxr150/exports/recovery30_01/site`，入口 index.html 与发布清单 publish_assets.json 对应。运行 `python3 -B experiments/agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01/stream_rxr150/exports/recovery30_01/publish.py streamvln_v3b_rxrf_recovery30_web_20261230_01`，仅发布选定的独立静态资源。再次导出使用新版本名。

本地 ZIP 完整性检查及解压后的 Chromium 交互检查通过，覆盖双语原文和指令、拖动播放、版本切换、手机宽度、30 个任务、56 次接管、204 处帧定位及结果与方式筛选。记录在同名 outputs 目录的 check-zip.log。远端 902 项 SHA256 校验通过，公网入口直连 HEAD 返回 HTTP 200。完整发布记录在 `outputs/visualization_publishing/publish_20261230_071138_550615/publication.json`。

- index.html SHA256 为 `4bc014d74f06f77662035b173839f0847edf87af9e936992a03848fc104a838e`。
- 离线包 SHA256 为 `cac557117dc3a17c676bd0bb905e0a8213471500a17ce53eae0207afedb9d1bc`，共 226,981,800 字节。
