# ASENA-VLN-4B 接入验证

检查统一入口能否加载本地模型、连续执行导航、正常停止并写出 Habitat 指标。
仅做接入验证，每个数据集各取入口选出的第一条 val_unseen，Habitat 默认 seed 100。
不启动监督、接管或全量评测。代码基于 Git `85b1f9e` 加本地 ASENA 改动。
权重和官方推理代码版本见[下载清单](../../../../migration/asenavln.json)，
相机、200 步预算与历史帧协议见[模型说明](../../../../backbone/asenavln/README.md)。

从仓库根目录运行，`GPU` 为启动前检查通过的物理卡号。

```bash
source /mnt/fdu/gezuhao/workspace/PengTianxiang/envs/activate-asenavln.sh
out=outputs/reproduction/initial_validation/asenavln_20261212
python3 scripts/check_environment.py --backbone asenavln --output "$out/environment.json"
python3 scripts/evaluate.py --backbone asenavln --benchmark r2r --gpu "$GPU" --episodes 1 --output "$out/r2r"
python3 scripts/evaluate.py --backbone asenavln --benchmark rxr --gpu "$GPU" --episodes 1 --output "$out/rxr"
```

产物保留在[独立输出目录](../../../../outputs/reproduction/initial_validation/asenavln_20261212/)。
VLNVerse 缺少本机资产和 Isaac，验证范围限于启动命令和 RGB 适配接口。

2026-12-12 UTC，GPU 6 依次完成两条任务，两个进程均已正常退出。R2R episode 10 在第 25 步因原地转向触发停滞停止，未成功，SPL 0。RxR episode 4 在第 32 步成功，SPL 1.0，nDTW 0.9472。两次均通过结果校验，单例仅用于验证推理与计分。
