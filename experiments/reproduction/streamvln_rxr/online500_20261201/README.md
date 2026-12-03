# RxR 英语 Guide 在线监督 500 例

2026-12-01，StreamVLN 在 RxR-CE 英语 Guide 的 `val_unseen` 上执行原生导航，Habitat seed 100，Qwen 在线监督记录首次偏航报警。三批分别为 50、50 和 400 条，共 500 个唯一 episode。正式评分 486 条，原版 SR 为 279/486（57.41%），平均 SPL 为 0.481645，技术未评分 14 条。132 条触发报警，其中 126 条有原生正式评分。

| 文件 | 内容 |
| --- | --- |
| [cohort500.json](cohort500.json) | 冻结顺序、episode ID、scene、trajectory ID 和语言 |
| [summary500.json](summary500.json) | 逐例原生导航评分、首次报警及等待耗时，含全部 500 条 |
| [capture_index.csv](capture_index.csv) | 按 R001–R500 列出 episode、批次、帧数、字节数、对应 tar 分卷和解压路径 |
| [SHA256SUMS](SHA256SUMS) | 41 个数据分卷与 3 个索引、成绩文件的 SHA-256 校验值 |

采集文件共 19,751,671,736 字节，包含 62,866 张原始 PNG，以及每例的 `episode.json`、`trace.jsonl`、`qwen_supervision/events.jsonl` 和 `qwen_supervision/result.json`。每个 episode 的所有文件位于同一分卷，tar 内保留相对仓库根目录的 `outputs/...` 路径。原始 11 个 MP3D 场景由两个评测共享，另见[场景准备说明](../../../../docs/NEW_SERVER.md#下载-matterport3d-场景)。

原始 PNG 由 Matterport3D 场景渲染。[Matterport 学术使用协议](https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf)

## 在新机器上还原

数据分卷使用 Release 标签 `rxr-online500-20261201`，共 41 个独立 tar。附件发布后，在仓库根目录运行以下命令可下载、校验并还原整批采集。若只需要某个 case，可在分卷索引查到文件名，单独下载并解压该卷。

```bash
repo=PengTianxiang2007/VLN_2026_Autumn
tag=rxr-online500-20261201
dir="${VLN_RESOURCE_ROOT:?请先设置资源盘}/cache/$tag"
mkdir -p "$dir"
gh release download "$tag" --repo "$repo" --dir "$dir" --skip-existing
(
  set -e
  (cd "$dir" && sha256sum -c SHA256SUMS)
  for volume in "$dir"/rxr500-part-*.tar; do
    tar --skip-old-files -xf "$volume"
  done
)
```
