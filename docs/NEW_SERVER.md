# 换服务器与 R2R-CE、RxR-CE 数据恢复

GitHub 的 `main` 包含模型适配代码、Habitat-Lab 源码、实验启动器、运行记录、回放模板和迁移工具。在新服务器上选择独立的代码目录和资源盘。下面的命令从新机器执行。[项目仓库](https://github.com/PengTianxiang2007/VLN_2026_Autumn)

## 从空目录准备 R2R

使用 Linux x86_64、Bash、Git、curl、tar/bzip2、C/C++ 编译工具和 Python 3.9 或更高版本。安装程序优先使用已有 uv；没有 uv 时会用系统 Python 的 pip 将它装入项目。运行导航还需要 NVIDIA 驱动、可用的 EGL/OpenGL 和 X11 运行库。StreamVLN 使用 Torch 2.1.2+cu121，JanusVLN 使用 Torch 2.5.1+cu124，两者各用独立的 Python 3.9.25 环境。

```bash
git clone https://github.com/PengTianxiang2007/VLN_2026_Autumn.git
cd VLN_2026_Autumn
export VLN_RESOURCE_ROOT=/data/Resource_Peng
mkdir -p "$VLN_RESOURCE_ROOT"
```

将 `/data/Resource_Peng` 换成本人可写的共享资源盘路径，之后每个运行终端都要设置同一个绝对路径。项目把软件包、下载缓存、模型、数据分别放到这个目录的 `software/`、`cache/`、`models/`、`assets/`。两套模型共享同一份 R2R 标注和场景。旧机资源盘仍可挂载时，直接指定挂载点即可。

魔搭迁移准备覆盖 500 例采集、R2R-CE、RxR-CE、共用场景和 StreamVLN 权重。发布后可在新机器按需下载并校验，命令见[魔搭下载与还原](../migration/modelscope/README.md)。

### 下载 Matterport3D 场景

**旧服务器的下载脚本使用 Hugging Face 上的 `Believe0029/MP3D_hab`。** 其中的 `mp3d_habitat.zip`（16.1 GB）是房屋的三维场景包。R2R 和 RxR 的 `val_unseen` 共用其中 11 个场景，下载一次即可。`RxR_VLNCE_v0.zip` 则装的是 RxR 导航指令和参考轨迹。[Hugging Face 场景文件](https://huggingface.co/datasets/Believe0029/MP3D_hab/blob/main/mp3d_habitat.zip) · [旧服务器下载脚本](../backbone/streamvln/scripts/download_mp3d_r2r_unseen.sh)

**新机复用这个下载源**时，先按上文设置 `VLN_RESOURCE_ROOT`。在有权使用该数据的前提下，从仓库根目录运行下面的命令。它支持断点续传，按旧机记录的 SHA256 校验整包，再提取 11 个场景并安装 R2R 标注。RxR 标注按下文[下载 RxR-CE](#下载-rxr-ce)准备。

```bash
(
  set -eu
  assets="${VLN_RESOURCE_ROOT:?请先设置资源盘的绝对路径}/assets/StreamVLN"
  archive="$assets/mp3d_habitat.zip"
  sha=470948ee78ff4d6dc4c4870395d1e790a0f15c72065d1f62cdd229b2bcbe0d36
  mkdir -p "$assets"
  if [[ -f "$archive" ]]; then
    printf '%s  %s\n' "$sha" "$archive" | sha256sum -c -
  else
    curl -fL --retry 3 -C - -o "$archive.partial" \
      'https://huggingface.co/datasets/Believe0029/MP3D_hab/resolve/main/mp3d_habitat.zip'
    printf '%s  %s\n' "$sha" "$archive.partial" | sha256sum -c -
    mv -n "$archive.partial" "$archive"
  fi
  python3 scripts/prepare_r2r.py data --mp3d-archive "$archive"
)
```

**如果新机可以挂载旧资源盘**，将 `VLN_RESOURCE_ROOT` 指向挂载点即可复用现有的 `assets/StreamVLN/mp3d/`。手头已有场景 ZIP 时，也可直接把它的路径传给下节的 `--mp3d-archive`。

<details>
<summary>通过 Matterport3D 官方渠道申请访问和下载</summary>

**首次获取场景**时，到 Matterport3D 项目页的 **Dataset Download** 下载并签署 Terms of Use，按页面说明发送至 `matterport3d@googlegroups.com` 申请访问。获批后取得官方 `download_mp.py`。[Matterport3D 官方申请入口](https://niessner.github.io/Matterport/) · [VLN-CE 官方 Habitat 下载命令](https://github.com/jacobkrantz/VLN-CE#scenes-matterport3d)

从仓库根目录执行下列命令。将第一行换成收到的脚本路径。VLN-CE 文档指定用 Python 2.7 运行这份下载脚本；后续项目安装和数据准备使用 Python 3。若新机只有 Python 3，可在有 Python 2.7 的已授权机器完成下载，再将 ZIP 复制到新机资源盘。

```bash
mp_script="$HOME/Downloads/download_mp.py"
scene_download="${VLN_RESOURCE_ROOT:?请先设置资源盘的绝对路径}/assets/StreamVLN/mp3d_download"
mkdir -p "$scene_download"
python2.7 "$mp_script" --task habitat -o "$scene_download"
```

下载完成后，在同一终端定位场景包并为这两个评测解压所需场景。

```bash
scene_zip=$(find "$scene_download" -type f -name 'mp3d_habitat.zip' -print -quit)
if [[ -n "$scene_zip" ]]; then
  python3 scripts/prepare_r2r.py data --mp3d-archive "$scene_zip"
else
  echo "未找到 mp3d_habitat.zip，请查看下载脚本输出和目录 $scene_download" >&2
fi
```

</details>

成功后，每个场景位于 `$VLN_RESOURCE_ROOT/assets/StreamVLN/mp3d/<场景ID>/`，包含同名的 `.glb` 场景模型和 `.navmesh` 导航网格。

### 准备 R2R 标注和模型

**只下载 R2R 数据**时，运行下面这条命令。它会下载并校验官方标注，解压到 `$VLN_RESOURCE_ROOT/assets/StreamVLN/r2r/`，并准备本项目 `val_unseen` 的 11 个场景。也可以用浏览器下载同一个 ZIP，放到 `$VLN_RESOURCE_ROOT/assets/StreamVLN/R2R_VLNCE_v1-3.zip` 后执行同一命令。[R2R-CE v1-3 官方下载](https://drive.google.com/file/d/1T9SjqZWyR2PCLSXYkFckfDeIs6Un0Rjm/view)

```bash
python3 scripts/prepare_r2r.py data --mp3d-archive /path/to/mp3d_habitat.zip
```

要同时安装模型和环境，可以直接使用完整入口。

```bash
bash scripts/bootstrap_r2r.sh streamvln --mp3d-archive /path/to/mp3d_habitat.zip
```

若场景已解压，或 ZIP 已放到 `$VLN_RESOURCE_ROOT/assets/StreamVLN/mp3d_habitat.zip`，可省略 `--mp3d-archive`。要用 JanusVLN，把 `streamvln` 换成 `janusvln`。

该命令从官方来源下载 R2R-CE **v1-3** 标注，按 `val_unseen` 的实际 episode 选择 11 个场景，准备所选模型与 Habitat-Sim、FlashAttention，重建 uv 环境并创建数据软链接。StreamVLN 的四个权重分片来自作者发布的 v1.3 模型，四个分词器文件来自 Qwen2-7B-Instruct，视觉塔来自 SigLIP。下载清单固定了文件哈希和这三个模型仓库的版本。JanusVLN 下载器使用 ModelScope 文件清单的 SHA256。[StreamVLN 权重清单](../migration/r2r_models.json) · [作者的模型文件](https://huggingface.co/mengwei0427/StreamVLN_Video_qwen_1_5_r2r_rxr_envdrop_scalevln_v1_3/tree/main) · [Qwen 分词器](https://huggingface.co/Qwen/Qwen2-7B-Instruct/tree/main) · [SigLIP](https://huggingface.co/google/siglip-so400m-patch14-384/tree/main)

最后一步在 CPU 上导入实际评测代码、读取 R2R 的 1,839 条任务、检查 11 个场景及 navmesh、加载 tokenizer 并核对权重分片。报告位于 `outputs/checks/<模型>_r2r.json`。模型推理在单独的命令中启动。选择已确认空闲的 GPU，将示例中的 0 换成实际编号。

```bash
nvidia-smi
python3 scripts/evaluate.py --backbone streamvln --benchmark r2r --gpu 0 --episodes 1
```

**受限网络与断点恢复。** 各阶段可以分别执行。Google Drive 受限时，从官方数据页获取 `R2R_VLNCE_v1-3.zip` 并放在 `$VLN_RESOURCE_ROOT/assets/StreamVLN/`，或从旧资源盘复制同名归档；脚本会校验 SHA256。FlashAttention、Habitat-Sim 及 PyTorch 的已缓存安装包可以按原相对路径放入 `software/`。大型权重支持续传。使用代理时，只给当前下载进程配置本人获授权的代理地址。

```bash
python3 scripts/prepare_r2r.py data --mp3d-archive /path/to/mp3d_habitat.zip
python3 scripts/prepare_r2r.py software --backbone streamvln
python3 scripts/prepare_r2r.py weights --backbone streamvln
bash scripts/setup.sh streamvln r2r
python3 scripts/check_environment.py --backbone streamvln --benchmark r2r --output outputs/checks/streamvln_r2r.json
```

## 下载 RxR-CE

本项目的 RxR 评测使用 `RxR_VLNCE_v0.zip` 中的 `val_unseen` Guide 标注和对应的参考轨迹。运行下面的命令需要 Bash、`unzip` 和 `sha256sum`。从仓库根目录执行，沿用上面设置的 `VLN_RESOURCE_ROOT`。如果新机访问 Google Drive 受限，可以在浏览器下载后将 ZIP 放到 `$VLN_RESOURCE_ROOT/assets/StreamVLN/RxR_VLNCE_v0.zip`，再执行同一段命令。[RxR-CE v0 官方下载](https://drive.google.com/file/d/145xzLjxBaNTbVgBfQ8e9EsBAV8W-SM0t/view)

```bash
(
  set -eu
  assets="${VLN_RESOURCE_ROOT:?请先设置资源盘的绝对路径}/assets/StreamVLN"
  archive="$assets/RxR_VLNCE_v0.zip"
  sha=c6f26f084ebafd71d759472e38cea9aaa417687eb8fa8f3c7bcb65e4e670ceb0
  mkdir -p "$assets/rxr/val_unseen"
  if [[ ! -f "$archive" ]]; then
    source scripts/uv_common.sh
    ensure_uv
    uv tool run --from gdown gdown 'https://drive.google.com/uc?id=145xzLjxBaNTbVgBfQ8e9EsBAV8W-SM0t' -O "$archive.part"
    printf '%s  %s\n' "$sha" "$archive.part" | sha256sum -c -
    mv -n "$archive.part" "$archive"
  else
    printf '%s  %s\n' "$sha" "$archive" | sha256sum -c -
  fi
  unzip -n -j "$archive" \
    'RxR_VLNCE_v0/val_unseen/val_unseen_guide.json.gz' \
    'RxR_VLNCE_v0/val_unseen/val_unseen_guide_gt.json.gz' \
    -d "$assets/rxr/val_unseen"
)
```

R2R 和 RxR 的 `val_unseen` 使用同一组 11 个 MP3D 场景。已完成前面 R2R 安装的机器可以直接执行下面的 CPU 检查，它会创建 RxR 数据链接并核对 **3,669 条英语 Guide 任务**和场景文件。另选 JanusVLN 时把模型名换成 `janusvln`。

```bash
python3 scripts/check_environment.py --backbone streamvln --benchmark rxr --output outputs/checks/streamvln_rxr.json
```

## 其他实验栈

| 用途 | 需要单独准备的资源与入口 |
| --- | --- |
| VLNVerse | 准备 `assets/VLNVerse/` 下的任务、场景和 Embodiments，以及 `software/VLNVerse/isaac-sim-4.5.0.zip`。运行 `bash scripts/setup.sh vlnverse` 重建 Isaac 和仿真环境。模型权重及模型环境沿用上面的对应步骤。[环境说明](ENVIRONMENT.md) · [运行指南](RUNNING.md) |
| InternVLA-N1 | Git 中包含本项目实际采用的 `backbone/internvla_n1/vendor/` 冻结源码和注册表修改。先准备 JanusVLN 依赖，再运行 `bash scripts/setup.sh internvla_n1` 重建独立环境。另备 VLNVerse 仿真资源、N1 和 Depth-Anything-V2-Small 权重。[协议与权重获取](INTERNVLA_N1_VLNVERSE.md) |
| Crossing / Recovery | 从分类实验 README 找到具体版本的模型、配置、prompt 与运行命令。需要外部 API 的版本在新机配置相应 `.env.*`，权限设为 0600。旧机的代理端口、PID 或运行中标记仅作历史记录。[实验目录](../experiments/README.md) · [Crossing 说明](../README_CROSSING_CHECKPOINT.md) |

## 在新机查看历史实验

### 从魔搭恢复历史 outputs

历史运行文件保存在[魔搭私有数据集 TianxiangPeng/VLN-2026-Autumn-Outputs](https://modelscope.cn/datasets/TianxiangPeng/VLN-2026-Autumn-Outputs)。500 例的 62,866 张 PNG 单独保存在 [RxR 500 例分卷](https://modelscope.cn/datasets/TianxiangPeng/RxR-CE-Online500-20261201)。

重跑 2026-12-03 的 Sol 并行 15 例 harness 时，先设置资源盘和魔搭读取令牌 `MODELSCOPE_API_TOKEN`，再在项目根目录执行。小包包含 45 个冻结输入、4 个源码文件及 4 个配套文件。

```bash
(
  set -eu
  source scripts/uv_common.sh
  ensure_uv
  export MODELSCOPE_CACHE="${VLN_RESOURCE_ROOT:?请先设置资源盘}/cache/modelscope"
  dest="$VLN_RESOURCE_ROOT/cache/vln-historical-outputs"
  uv tool run --python 3.12 --from modelscope-hub==0.7.2 ms-hub download \
    TianxiangPeng/VLN-2026-Autumn-Outputs harness15-frozen-inputs.zip --repo-type dataset --local-dir "$dest"
  unzip -n "$dest/harness15-frozen-inputs.zip"
)
```

其他历史记录按原始工作目录分类。`main-*.zip` 对应主项目，`3112-*.zip` 对应独立工作目录。分别解压到各自的空目录，可保留同名实验的不同版本。批量归档在魔搭文件页按需下载，`inventory.json` 和 `excluded-paths.zip` 随包提供收录数量和排除原因。


`experiments/` 保留版本说明、选样、配置、逐次实验 README 和已登记结果，随仓库克隆。原始运行目录由旧机保管。[实验目录](../experiments/README.md)

**旧机下线前**，若要继续使用完整回放或从冻结观测接续实验，请另行私密迁移对应的原始运行目录，包括 RGB、轨迹、LMDB、逐帧请求响应及运行引用的上游输入。以下示例在新机拉取一项运行，替换 SSH 别名和相对目录后执行。目标放在单独的归档区。

```bash
old_repo=/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn
run=agent_recovery/rxr_harness_v001/run_20261203_sol_xhigh_parallel15_01
mkdir -p "/data/vln-history/$run"
rsync -a --partial --ignore-existing --info=progress2 "OLD_SERVER:$old_repo/outputs/$run/" "/data/vln-history/$run/"
```

历史运行清单中记录的旧绝对路径用于溯源。使用依赖这些清单的旧启动器时，按该实验 README 恢复依赖并在新运行目录配置路径。旧机的 `.venv` 含本地绝对路径，应在新机重建。网页发布账号可通过私钥或本机 0600 凭据文件配置。[发布手册](VISUALIZATION_PUBLISHING.md)
