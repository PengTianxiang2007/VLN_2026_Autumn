# V3-B 双专家补充评测

2026-12-30 02:57 UTC 登记。用户指定用[刚完成的 V3-B](../run_20261229_v3_prompt_01/b_full/README.md)跑 ASENA OpenNav-100 和两位专家各 150 条。对应[完整版 MDW 的 500 条清单](../../../deviation_progress/rxr500/run_20261229_qwen4_mdw_memory_read_01/README.md)中的剩余三组。StreamVLN OpenNav-100 已跑完，不在本次 400 条内。两组 RxR 使用原 F 分组内同样的 150 条英语 Guide 指令，未抽新样本。

| 组 | 条数 | 原版 SR | 平均 SPL | 任务 |
|---|---|---|---|---|
| [ASENA OpenNav](asena_open100/README.md) | 100 | 76/100（76.0%） | 0.706347 | [ID](asena_open100/episodes.txt) |
| [StreamVLN RxR F](stream_rxr150/README.md) | 150 | 87/150（58.0%） | 0.500794 | [ID](stream_rxr150/episodes.txt) |
| [ASENA RxR F](asena_rxr150/README.md) | 150 | 103/150（68.7%） | 0.600148 | [ID](asena_rxr150/episodes.txt) |

## 协议

基于 97912868e306dab573976c3e703f0e7d714f5d62 和当前工作区。材料包括 [B 原始启动清单](source_b.json)、[提示源文件](b.md)和各子目录的配置、原版参考。沿用冻结的导航与复核逻辑。新增跨数据集调度入口，为原生 Codex worker 增加可选 benchmark 入参。启动前核对原控制器哈希、动态工具、提示、模型、数据清单与标签，一组一份实际启动快照。在线重走并重建记忆，各轮不导入监督回放结果。

导航 seed 100、监督 seed 2、500 步共享预算、每条至多三次实际恢复、单次接管无额外动作上限。整模常驻，Qwen4 完整版 MDW 每 10 步异步监督，STOP 同步。codex-peng 经用户指定的代理，gpt-6.2-sol high 普通速度。报警后同一会话三轮。模型自主选图，明确误报原地放行，偏航及证据不足进入转向选方案和执行。原地改写或物理回退后重启专家。无训练和跨任务记忆。

原版 OpenNav 使用 ASENA 12 月 12 日记录。RxR 使用 [F 组原始配对成绩](../../../deviation_progress/rxr500/run_20261217_memory_04/rxr_pairs.csv)。分专家、数据集、任务 ID 与 seed 匹配，核对场景与原始指令。正式 SR 与含失败的平均 SPL 按已评分的唯一任务计算。在途和中断单列。同条件的 Sol 完全接管尚无数据，记 NA。

## 运行

从仓库根目录运行以下命令。prepare.py 已执行，任务清单已锁定。运行中同名 outputs 目录保存 status.json、dispatcher.log 和各组启动信息、源码、动作与评分。各组以独立任务锁去重。调度器只向空闲卡分配最多四对专家与监督进程，让三组都先获得一对，余下按未完成任务量分配。任务耗尽自动释放，技术失败继承原有重试策略。独立 tmux 服务 ptx-v3b-transfer-1230，会话 evaluate。

~~~bash
X=experiments/agent_recovery/codex_branch_v002/run_20261230_v3b_transfer_01
source ../../../envs/activate-streamvln.sh
python -B "$X/prepare.py"
bash "$X/start.sh"
~~~

## 启动记录

2026-12-30 02:57:18 UTC 启动，02:57:35 进入统一调度。四对进程分别于 02:57:44、02:57:52、02:58:00 和 02:58:08 启动。ASENA OpenNav 专家与监督使用 GPU 3、2，ASENA RxR 使用 6、5，StreamVLN RxR 使用 1、0 和 4、7。均为启动分配，收尾按剩余任务再调度。三组已各自完成首次评分。两项复核定向测试通过。运行期间由调度器自动更新配对表、在途与异常统计。用本目录的 report.py 和可选的 CSV 输出路径导出三组正式评分与在途快照。

收尾由同一服务的 report 会话运行 finish.py。它等待本轮调度进程退出，随后汇总三组正式成绩、产出合并 CSV 并补记实验文档，不会发起新导航或额外模型调用。

2026-12-30 06:24 UTC · 按用户要求，当前在途任务结束后由[共享专家调度](../run_20261230_v3b_transfer_02/README.md)继续未评分任务，使用原始任务锁和评分记录。

## 2026-12-30 06:29 UTC · 调度记录 1127987

本次运行退出，保留已评分记录，已评分 321/400。合并明细位于同名 outputs 目录的 paired_all.csv。以下每组单独配对，平均 SPL 含失败。

asena_open100 原版 76/100（76.0%），SPL 0.7063。V3-B 82/100（82.0%），SPL 0.7188。救回 9 条，误伤 3 条，技术中断 0 次。

stream_rxr150 原版 82/143（57.3%），SPL 0.4965。V3-B 103/143（72.0%），SPL 0.5685。救回 28 条，误伤 7 条，技术中断 0 次。

asena_rxr150 原版 48/78（61.5%），SPL 0.5522。V3-B 60/78（76.9%），SPL 0.6141。救回 12 条，误伤 0 条，技术中断 0 次。

2026-12-30 07:15 UTC · [StreamVLN V3-B RxR F 接管回放](http://134.175.18.101/vln/streamvln_v3b_rxrf_recovery30_web_20261230_01/index.html)已发布。按最终结果选择 22 条成功、8 条失败，含 39 次原地改写、17 次物理接管。[样本、核验和离线包](stream_rxr150/exports/recovery30_01/README.md)。

## 2026-12-30 07:36 UTC · 调度记录 1152016

本次运行完成，已评分 400/400。合并明细位于同名 outputs 目录的 paired_all.csv。以下每组单独配对，平均 SPL 含失败。

asena_open100 原版 76/100（76.0%），SPL 0.7063。V3-B 82/100（82.0%），SPL 0.7188。救回 9 条，误伤 3 条，技术中断 0 次。

stream_rxr150 原版 87/150（58.0%），SPL 0.5008。V3-B 108/150（72.0%），SPL 0.5692。救回 28 条，误伤 7 条，技术中断 0 次。

asena_rxr150 原版 103/150（68.7%），SPL 0.6001。V3-B 125/150（83.3%），SPL 0.6677。救回 22 条，误伤 0 条，技术中断 0 次。
