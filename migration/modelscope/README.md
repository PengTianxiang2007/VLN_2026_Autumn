# 从魔搭还原 VLN 资源

目标账号为 `TianxiangPeng`。下表是准备上传的仓库名，在线可下载状态以实际发布为准。导航代码和环境入口随本 GitHub 仓库分发。

| 选择项 | 魔搭仓库名 | 内容 |
| --- | --- | --- |
| `rxr500` | `RxR-CE-Online500-20261201` | 500 个 case、62,866 张 PNG、轨迹、监督记录、逐例成绩和分卷索引 |
| `rxr` | `RxR-CE-v0` | 完整原始标注归档 `RxR_VLNCE_v0.zip` |
| `r2r` | `R2R-CE-v1-3` | 完整原始标注归档 `R2R_VLNCE_v1-3.zip` |
| `scenes` | `Matterport3D-Habitat` | 共用的完整 `mp3d_habitat.zip`；项目评测提取其中 11 个场景 |
| `model` | `StreamVLN-R2R-RxR-v1-3` | v1.3 权重、原始配置、Qwen 分词器与 SigLIP 视觉塔 |

## 新服务器下载

在 GitHub 项目根目录运行。将资源盘改成自己的可写目录。私有仓库需要先用有读取权限的魔搭账号进行身份验证。可按终端提示粘贴魔搭令牌，令牌见[魔搭账号的访问令牌页面](https://modelscope.cn/my/myaccesstoken)。

```bash
export VLN_RESOURCE_ROOT=/data/Resource_Peng
source scripts/uv_common.sh
ensure_uv
# 私有仓库需要执行下面这行，输入不会显示
read -rsp 'ModelScope token: ' MODELSCOPE_API_TOKEN && echo && export MODELSCOPE_API_TOKEN
uv run --no-project --isolated --python 3.12 --with 'modelscope-hub==0.7.2' \
  python migration/modelscope/prepare.py download
```

只下载部分资源可在最后追加 `--only r2r rxr scenes` 等选择项。下载保存在资源盘 `cache/modelscope-downloads/`，随后程序按冻结 SHA-256 校验并放入 `assets/`、`models/`。已有同名文件会校验；有差异会提示具体文件。原始 StreamVLN 配置和视觉塔在各服务器各自的资源路径下使用。[官方魔搭客户端](https://github.com/modelscope/modelscope_hub)

**启用标注和场景**。以下命令从已经下载到磁盘的文件恢复两个评测的输入。

```bash
(
  set -eu
  assets="$VLN_RESOURCE_ROOT/assets/StreamVLN"
  python3 scripts/prepare_r2r.py data --mp3d-archive "$assets/mp3d_habitat.zip"
  mkdir -p "$assets/rxr/val_unseen"
  unzip -n -j "$assets/RxR_VLNCE_v0.zip" \
    'RxR_VLNCE_v0/val_unseen/val_unseen_guide.json.gz' \
    'RxR_VLNCE_v0/val_unseen/val_unseen_guide_gt.json.gz' -d "$assets/rxr/val_unseen"
)
```

**还原 500 例图片和轨迹**。在代码仓库根目录运行。已校验的 tar 按原布局解压到 `outputs/`，已有文件保留。只需要一例时可按分卷索引解压其所在的一卷。[500 例分卷索引](../../experiments/reproduction/streamvln_rxr/online500_20261201/capture_index.csv)

```bash
(
  set -eu
  for file in "$VLN_RESOURCE_ROOT"/assets/RxR-CE-Online500-20261201/rxr500-part-*.tar; do
    tar --skip-old-files -xf "$file"
  done
)
```

需要运行 StreamVLN 时，继续按[新服务器环境说明](../../docs/NEW_SERVER.md)安装环境。

## 旧服务器准备和上传

项目默认将五个独立的上传目录放到 `$VLN_RESOURCE_ROOT/cache/modelscope-migration-20261203/`。重建时 `--captures` 指向已打包的 41 个 tar、3 个记录文件及 SHA256SUMS 所在目录。目录已在资源盘准备完成时可直接用于上传。

```bash
python3 migration/modelscope/prepare.py stage --captures /path/to/rxr500-release-assets
```

魔搭端创建同名仓库后，在已配置写令牌的上传终端执行下列命令。四个数据仓库选 dataset，StreamVLN 选 model。个人换机可使用私有仓库；若向其他人分发整套场景，按 Matterport 条款提供协议并要求接收者明确接受。[Matterport 学术使用协议](https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf)

```bash
(
  set -eu
  source scripts/uv_common.sh
  ensure_uv
  export MODELSCOPE_CACHE="$VLN_RESOURCE_ROOT/cache/modelscope"
  staging="$VLN_RESOURCE_ROOT/cache/modelscope-migration-20261203"
  for name in RxR-CE-Online500-20261201 RxR-CE-v0 R2R-CE-v1-3 Matterport3D-Habitat StreamVLN-R2R-RxR-v1-3; do
    kind=dataset
    if [[ "$name" == StreamVLN-R2R-RxR-v1-3 ]]; then kind=model; fi
    uv tool run --python 3.12 --from 'modelscope-hub==0.7.2' ms-hub upload \
      "TianxiangPeng/$name" "$staging/$name" --repo-type "$kind" --max-workers 4
  done
)
```
