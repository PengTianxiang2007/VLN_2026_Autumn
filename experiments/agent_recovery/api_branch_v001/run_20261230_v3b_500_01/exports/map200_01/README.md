# V3-B 自建 Harness · 200 条配对俯视回放

2026-12-30 UTC。只读导出[正式评分的 500 条](../../README.md)中主要用于研究接管行为的 200 条。导航 seed 100，Qwen 监督 seed 2。沿用[此前 30 条导出](../../../../codex_branch_v002/run_20261230_v3b_transfer_01/stream_rxr150/exports/recovery30_01/README.md)的动作重放方法，仅展示俯视地图，无第一人称相机内容、原始指令、模型回答或 API 日志。未重新运行模型或修改调度。

## 样本和核验

[清单](selection.csv)按专家、数据集、episode、seed 对齐。收录 146 条实际接管和 21 条无接管但结果变化的任务，另按组内 UID 的 SHA256 升序补 33 条复核放行且结果未变的对照。StreamVLN 的 OpenNav100 / RxR F 分别为 50 / 70，ASENA 分别为 30 / 50。样本经过筛选，不用于估计总体成功率。成败变化不能单独归因于恢复。

同场景 Habitat 导航网格离线重放实际动作，前进 0.25 m，转动 15°，使用 try_step 碰撞过滤。参考路线来自数据集 GT。底图为 2.5 cm 分辨率的可通行区采样，按经过的高度范围分层，叠加楼梯和斜坡切片。节点使用记忆中实际评审帧。历史分叉锚点来自 choice.fork_frame，实际接管动作取 effective_at 之后至 handoff_at，逐步核对 external 标记。原地改写可能只转向或零步交还。不存在瞬移回退，不绘制假想跳转。

## 复现

仓库基线 95af2d640ed6d269068e0be307807153799e0e65。使用运行目录内 4 份已评分 paired.csv 和 native.json，本次新增导出脚本、页面源码、清单和索引。原版 StreamVLN OpenNav 取 run_20261218_native_repeat_01/round2，ASENA OpenNav 取 run_20261212_01 的 trace，RxR F 按 mdw_tag 读取 run_20261217_spatial_02 的动作列表。生成物位于 outputs 下与本目录对应的路径。仓库根目录执行以下命令。

```bash
source ../../../envs/activate-streamvln.sh
U=experiments/agent_recovery/api_branch_v001/run_20261230_v3b_500_01/exports/map200_01
python -B "$U/source.py"
CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HABITAT_SIM_LOG=quiet python -Bu "$U/build.py"
python -B "$U/package_site.py"
```

400 条轨迹成功判定与 SPL 均匹配原始评分，59,148 帧的落点均在底图采样容差内。含 256 次接管，原地改写 200 次，物理接管 56 次。核验见 audit.json。

## 发布和交付

2026-12-30 17:00 UTC 发布[200 条俯视回放](http://134.175.18.101/vln/v3b_api_recovery_map200_web_20261230_01/index.html)和[离线 ZIP](http://134.175.18.101/vln/v3b_api_recovery_map200_web_20261230_01/V3B_Map200.zip)。默认打开 StreamVLN R2R 的 655，另可直达 [ASENA RxR F 的 2552](http://134.175.18.101/vln/v3b_api_recovery_map200_web_20261230_01/index.html#ar-2552/v3b/116)。离线解压后打开 index.html 即可。页面按需加载单条地图，支持中英文、原版与 V3-B 切换、时间轴、接管定位、图层选择和任务筛选。

本地输出目录为 outputs/agent_recovery/api_branch_v001/run_20261230_v3b_500_01/exports/map200_01。其中 site/index.html 的 SHA256 为 f80e5cf617b72647d17bb62cdf3da80474ae99fe925fafa946c07403ab9def5d，site/V3B_Map200.zip 的 SHA256 为 62dfd7bb23a0446437e80b28b51de89f17e62699677d2ddc557088c936538e58。离线包 205 个文件完整性检查通过。Chromium 验证 200 条回放、400 个轨迹终点、双语同帧切换、筛选和手机布局，记录见 check.log 与 ui.log。远端 206 项文件 SHA256 一致，公网入口 HTTP 200。发布记录位于 outputs/visualization_publishing/publish_20261230_170007_237966/publication.json。

在上述环境执行浏览器检查和发布。历史发布版本保留，再次发布需另选新名称。

~~~bash
export LD_LIBRARY_PATH=/tmp/rsi-binary/lib:$LD_LIBRARY_PATH FONTCONFIG_FILE=/tmp/v106ui/fonts.conf
node "$U/check.cjs" "outputs/agent_recovery/api_branch_v001/run_20261230_v3b_500_01/exports/map200_01"
python3 -B "$U/publish.py" v3b_api_recovery_map200_web_20261230_01
~~~
