# RxR 30 例粗筛候选点地图

沿用[原版 30 例回放](../random30_20261123_01/README.md)的样本、地图、RGB 和双语说明。冻结 v002 / active 采样器消费 4,435 个非终止帧已有的 EasyJEV v004 分数，产出 398 个原始候选。地图紫色菱形使用每个输出的 index 对应机器人的世界坐标 x、z。选择器显示 index 与 emittedAt；终止帧保留在轨迹中，不额外添加候选。未执行语义筛选、模型推理或导航。

命令：`python3 -B scripts/export_rxr_sampler_candidates.py --source <存有原始 outputs 的项目根目录>`。输出在同名 outputs 路径下，sampling.json 记录各例原始分数文件的哈希及完整采样输出。工作树基线 27abd48，本轮修改模板并新增导出脚本。采样器 SHA256 为 0662b5064b2d868f5f0215d4439772cc3f89c318f42376ceb61dda5b1a459b0c，HTML SHA256 为 6adcaf69c08b4da39fd71ced427914ddf74944bcc6219b5bf0d3afb50b42aef9。本地浏览器核对了30例候选数量，抽查了标记图层、选择候选后的同步跳帧和英文切换。本次展示固定版本采样结果，不变更采样算法。

2026-11-27 14:01 UTC 启动标准发布，远端哈希与公网入口检查通过。[打开回放](http://134.175.18.101/vln/rxr30_sampler_v002_active_map_20261127_01/index.html) · [发布回执](../../../../../../outputs/visualization_publishing/publish_20261127_140139_132179/publication.json)。
