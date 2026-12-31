# ASENA-VLN-4B

统一入口使用 `--backbone asenavln`。权重来自 [Hugging Face](https://huggingface.co/nvidia/asenavln-4b)，
推理使用 [NVIDIA asena_vln](https://github.com/NVlabs/asena/tree/e776a8e939bd011da0b9f1bbe56201deddf72c60/asena_vln)。
[下载清单](../../migration/asenavln.json) 固定了两者的版本与文件 SHA256。模型附带 NVIDIA 非商业许可。

## 本机运行

在仓库根目录执行。示例中的 GPU 0 需换成可用的物理卡号。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-asenavln.sh
python3 scripts/evaluate.py --backbone asenavln --benchmark r2r --gpu 0 --episodes 1
python3 scripts/evaluate.py --backbone asenavln --benchmark rxr --gpu 0 --episodes 1
python3 scripts/evaluate.py --backbone asenavln --benchmark opennav100 --gpu 0 --episodes 100
```

`--dry-run` 打印命令。省略 `--episodes` 会运行整个 split。
结果写入 `outputs/asenavln/<benchmark>/<时间>/`。逐次预测的历史帧编号、轨迹点、停止标志和动作见 `run.log`。

| 个人目录下的位置 | 用途 |
| --- | --- |
| `envs/asenavln` | 独立 uv 环境，Python 3.9、PyTorch 2.6.0、Transformers 4.57.1 |
| `resources/models/asenavln-4b` | 本地权重与处理器 |
| `resources/software/asena/upstream/asena_vln` | NVIDIA 的提示词、采样、解码与控制器 |
| `resources/assets/StreamVLN` | 复用 MP3D、R2R 和 RxR 数据 |

## 评测协议

每个进程只加载一次整模，BF16、SDPA、单卡常驻，离线推理。每条任务重置观测和动作队列。
输入为指令和前视 RGB。中间动作产生的画面也进入历史，由官方代码选取最多 8 帧。
官方控制器每次执行至多 4 次移动，随后可执行 STOP。

Habitat 使用 720×720、水平视场 120°、相机高度 0.88 米、前进 0.25 米、转向 15°。
R2R、英语 Guide RxR 和 OpenNav-100 每条任务最多执行 500 步，保留官方停滞规则。
旧版独立评测的 R2R 和 RxR 使用 200 步上限，比较结果时需标明预算。
位置仅用于检测停滞和计分。评分复用项目的 Habitat 指标，RxR 另计 nDTW。
Open-Nav100 使用 `resources/assets/StreamVLN/opennav100` 下的 `episodes.json`、`rand100.json.gz` 和 `rand100_gt.json.gz`，
启动前核对 100 个唯一任务 ID，采用项目原有 seed 100 和 500 步预算。额外保存逐步 RGB、动作、位姿和 nDTW。
VLNVerse 从同一入口选择 `--benchmark vlnverse`，使用其原有 H1 相机和步数预算。
该路线只提供 RGB 和指令，没有 Habitat 的位置停滞检测，需另备 Isaac 和 VLNVerse 资产。

## 重建

设置个人资源目录 `VLN_RESOURCE_ROOT` 和环境目录 `ASENAVLN_VENV` 后，
按[新服务器指南](../../docs/NEW_SERVER.md)准备 MP3D，执行 `bash scripts/bootstrap_r2r.sh asenavln`。
已有 R2R/RxR 数据时也可分步执行以下命令。

```bash
python3 scripts/prepare_r2r.py software --backbone asenavln
python3 scripts/prepare_r2r.py weights --backbone asenavln
bash scripts/setup.sh asenavln
python3 scripts/check_environment.py --backbone asenavln --output outputs/checks/asenavln.json
```
