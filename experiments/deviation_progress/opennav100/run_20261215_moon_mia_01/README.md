# OpenNav100 上的 MOON Judge 与 Route2Step MIA 离线回放

2026-12-15 08:36 UTC，已完成。基于 Git 85b1f9e 和本地未提交改动。目标是比较两种公开模型在原版 StreamVLN 与 ASENA 的同 100 条导航任务上的首报效果。原导航 seed 100。复用 12 月 13 日两组 Qwen27B 离线回放作对照。只读已有 RGB、指令和决策日志，用已执行动作核对时序，不启动仿真、导航、接管或复盘。

在每次原生模型生成动作序列时评审，MOON 按官方 R2R 默认阈值 2.54 和三次均值，排除含 STOP 的计划。MIA 用官方采样与提示，解析原始 answer 里的 Recovering 前缀。单独说明末次决策与终止帧差异。任务成败只用于事后分组，不等于偏航真值。模型、脚本与评测单独留存，无新训练。

适配代码见 [replay.py](replay.py)，数据对齐见 [prepare.py](prepare.py)，离线统计见 [report.py](report.py)。输出位于 `outputs/deviation_progress/opennav100/run_20261215_moon_mia_01/`。

## 主要结果

同一组 100 条任务在两个导航器上分别执行过一次，得到 200 条原始轨迹。两种新模型都完成全部 200 条回放。MOON 共 3,399 次判断，MIA 共 3,596 次，MIA 的回答均包含可解析的 answer 标签，无截断。08:36 UTC 所有工作进程正常退出并释放 GPU。原版 StreamVLN 的 SR 为 49/100，平均 SPL 为 0.4385。原版 ASENA 的 SR 为 76/100，平均 SPL 为 0.7063。本次没有更改轨迹，无法估计接管后的 SR 或 SPL。

| 导航器 | 评审方式 | 失败任务报警 | 成功任务报警 | 曾超过 2 米且有报警 | 首报时超过 2 米 | 全程未超过 2 米但报警 |
|---|---|---:|---:|---:|---:|---:|
| StreamVLN | 既有 Qwen | 32/51 | 12/49 | 33/53 | 26/53 | 11/47 |
| StreamVLN | Qwen 去掉仅终止节点报警 | 20/51 | 8/49 | 22/53 | 15/53 | 6/47 |
| StreamVLN | MOON 默认 | 30/51 | 4/49 | 34/53 | 27/53 | 0/47 |
| StreamVLN | MIA | 31/51 | 8/49 | 33/53 | 7/53 | 6/47 |
| StreamVLN | MIA 排除含 STOP 的计划 | 30/51 | 8/49 | 32/53 | 7/53 | 6/47 |
| ASENA | 既有 Qwen | 11/24 | 15/76 | 10/21 | 7/21 | 16/79 |
| ASENA | Qwen 去掉仅终止节点报警 | 8/24 | 12/76 | 9/21 | 6/21 | 11/79 |
| ASENA | MOON 默认 | 15/24 | 19/76 | 17/21 | 13/21 | 17/79 |
| ASENA | MIA | 12/24 | 17/76 | 12/21 | 8/21 | 17/79 |
| ASENA | MIA 排除含 STOP 的计划 | 11/24 | 17/76 | 12/21 | 8/21 | 16/79 |

“曾超过 2 米且有报警”包括先报警后偏离、在偏离期间报警以及回到路线附近后报警。其右侧一列只统计报警当时的距离，同样以所有曾越界的轨迹为分母。两组都没有人工逐帧偏航标签。StreamVLN 有 9 条成功轨迹曾超过 2 米，7 条失败轨迹全程未超过 2 米。ASENA 分别有 6 条和 9 条。不能将成功任务中的报警直接视为误报。

### 如何选择

- 对于 StreamVLN，优先验证 MOON。它比含终止节点的 Qwen 少覆盖 2 条失败任务，成功任务中的报警少了 8 条。全程在 2 米内的 47 条均未报警。MOON 的 34 条报警中，6 条早于首次越界，27 条在越界时，1 条在回到 2 米内后。两者共同报警的 23 条中，MOON 相对 Qwen 观察窗结束时刻的帧号差值中位数为 −5 步。
- MIA 在 StreamVLN 上的 39 条报警中，有 23 条早于首次越界，提前量中位数为 21 步，范围 2 至 102 步，其中 21 条最终失败。另有 7 条首报时超过 2 米，3 条首报时已回到 2 米内，6 条全程未超过 2 米。如果目标是提前提示风险，建议先人工核对这 23 条的指令和画面，再决定是否允许直接干预。
- 对于 ASENA，MOON 默认阈值 2.54 使失败与成功任务的报警相对 Qwen 各增加 4 条。若更重视少打断成功轨迹，公开阈值 3.08 下两组分别为 10/24 和 12/76，首报时超过 2 米为 11/21，全程在 2 米内但报警为 9/79。此处只比较作者公布的阈值，未重新训练或拟合。本组观察不能替代独立验证。
- 三套评审看到的内容和触发时刻不同。MOON 评估导航器的下一段计划，MIA 根据图像和全局指令生成子指令，Qwen 按去重后的有效节点检查区间。去掉 Qwen 的终止节点只控制一种差异，StreamVLN 仍有 1 条任务在最后一个观察窗才判断出较早节点的偏航。两种新模型的首报都在最后一帧之前。

### 产物

- [分组汇总](summary.csv) 和 [200 条配对结果](paired.csv) 保存首报帧号、首报当时的距离及相对首次越界的步数。空单元格表示未发生或不适用，0 是有效帧号。qwen_node 为原始有效节点 B，qwen 为对应的窗口结束帧。mia_shared 与 MOON 使用相同的决策点。
- [MOON 的五档公开阈值](moon_thresholds.csv) 直接由已保存的三次滚动均值重算。主表始终用 2.54。
- 输出目录中 cases.json 与 inputs.json 记录输入及哈希，distances.json 记录逐帧路线距离，moon/ 与 mia/ 保留逐次模型输出，timings.csv 记录单轨迹耗时。report.py 检查每条轨迹的预期决策点、采样时序、输入哈希和首报一致性。

## 启动记录

08:06 UTC。MOON 5 个基座分片及 Judge LoRA 通过 ModelScope SHA256 校验。使用工作区 envs/opennav-judges 环境，BF16、SDPA、PEFT。每个进程常驻完整模型，按任务锁共享单一清单，保留全部决策点预测。首进程的运行方式为在仓库根目录执行以下命令。

```bash
E=experiments/deviation_progress/opennav100/run_20261215_moon_mia_01
source "$E/env.sh"
python3 -B "$E/prepare.py"
python3 -B "$E/launch.py" moon 1
```

08:08 UTC 增加 GPU 2、3，08:12 UTC 已开始写入结果。08:15 UTC ASENA 100 条已完成，StreamVLN 继续。环境、下载缓存和权重均在 PengTianxiang 下。此前开在本机临时目录的安装尝试已终止，临时文件已移入工作区，未使用该环境进行推理。未使用 GPU 运行导航或调用接管模型。

08:26 UTC，MOON 三个进程以状态码 0 结束，完成 200 条轨迹的 3,399 次评审。MIA 首次启动时 vLLM 要求独立的输出层，加载失败，未产生样本。原始 MIA 索引只有词嵌入层，且 `text_config.tie_word_embeddings=true`。在加载时向顶层及文本配置同时传入原始共享设置，模型文件保持原样。08:30 UTC 在 5 张卡上重新启动，均正常加载。实际使用的 MIA 脚本另存为 `source/replay_mia.py`。

## 样本与测量

- [原版 ASENA](../../../reproduction/asenavln_opennav100/run_20261212_01/README.md) 5,848 帧，共 1,484 个决策点，MOON 可评 1,384 次。使用 ASENA 的 run.log，空计划和控制器停滞强制结束还原为 STOP。
- [原版 StreamVLN](../run_20261211_online_01/README.md) 8,390 帧，共 2,112 个决策点，MOON 可评 2,015 次。逐路解析 navigation.log 中的动作队列。两套轨迹均与 trace.jsonl 的实际动作逐步核对。清单哈希见输出 inputs.json。
- [MOON](https://github.com/AutoLab-SAI-SJTU/MOON) 使用官方图像处理、历史采样、提示与评分，最近 12 个历史动作和当前计划来自被评导航器。最多 9 帧，JPEG 回读后调整到 352×288。读每个决策点最后一个位置的标签概率。仅保留 Judge，未启用恢复策略。PEFT 0.17.1 忽略了新版配置中本模型未启用的若干可选字段，已检查 144 组 rank 32 的 LoRA 全部驻留 GPU。
- [Route2Step](https://github.com/BUAA-GAMMA-LAB/Route2Step) 只用 MIA。采用作者的 m1_frame_indices 和 m1_prompt，至多 13 张历史帧加当前连续 3 帧，640×480、JPEG 95，按官方表达式识别 Recovering 和 Recovring 前缀。原文留在输出的 mia/ 目录，原生策略拟执行的动作不提供给 MIA。MIA 同时统计全决策点和与 MOON 相同的非 STOP 子集。
- [Qwen 对照 A](../run_20261213_asena_replay_01/README.md) 与 [Qwen 对照 B](../run_20261213_streamvln_replay_01/README.md) 复用已有离线记录。沿用原窗口和原终止节点。逐条保存原报警位置 B 和该判断实际需看到的窗口末帧。后者用于比较可得时刻，不含异步排队耗时。Qwen 的终止节点和 MIA 读到的最后一个决策前画面可能不同。
- 仅作离线诊断的距离由 [geometry.py](geometry.py) 读取已有 navmesh 和轨迹位姿，通过 Habitat PathFinder 计算到参考路线采样点集合的最小可通行距离。以首次严格大于 2 米作为几何偏离起点。几何指标不提供给模型，也未据此调整报警阈值。成功不排除途中绕路，失败也可能源自提前停下。早于几何起点的报警不自动视为正确预警。
- 离线回放覆盖原轨迹的全部合格决策点，首报后仍沿原轨迹评分，单条任务只计一次报警。决策点使用从 0 开始的原始帧编号。模型输入只读当时及以前的观测。输出的 timings.csv 包含预处理、数据读取和推理耗时，多任务批处理及共享盘开销影响该值，不能直接当作在线延迟。

## 权重、环境和复现

本次使用 `PengTianxiang` 下的以下相对路径。两套模型的推理文件按发布方清单完成校验，见 [weights.json](weights.json)。[upstream.sha256](upstream.sha256) 记录实际使用的上游代码。首次运行需要使用 [upstream.py](upstream.py) 准备这些文件。

- [MOON 权重](https://www.modelscope.cn/models/jmzhou/moon-iclr2027-weights) 从 ModelScope 下载至 `resources/models/MOON/`。环境为 `envs/opennav-judges/`，uv 创建，Python 3.11.9，复用系统 PyTorch 2.4.1，安装 Transformers 4.57.1 和 PEFT 0.17.1。将 5.x 格式的 RoPE 字段转换为 4.x 格式，保留模型的原参数。
- [Route2Step 权重](https://huggingface.co/XiangyunHuang/Route2Step/tree/main/MIA) 从 HF 镜像下载至 `resources/models/Route2Step/MIA/`。复用 `envs/qwen27b-vllm/`，Python 3.12、vLLM 0.19.1，BF16、贪心解码，最多 256 个新 token，重复惩罚 1.05。08:25 UTC 两个分片均通过 SHA256 校验，在 GPU 5、7、1 上启动，08:26 UTC 增加 GPU 2、3。
- 输出根目录 `outputs/deviation_progress/opennav100/run_20261215_moon_mia_01/` 下的 `source.json` 和 `source/` 保存启动时的源码、素材清单及哈希。汇总脚本后续增补了报警当帧的距离和 MOON 公开阈值统计，另存为 `source/report_final.py`。下载缓存位于 `resources/cache/opennav-judges/`，上游代码位于 `resources/software/opennav-judges/`。

下面是从仓库根目录运行的命令。复用现有权重与环境时可以跳过下载。原目录中已有的单轨迹结果会自动跳过，修改推理协议后复现实验请先复制实验脚本到新的运行目录。GPU 编号按当时空闲情况选择。

```bash
E=experiments/deviation_progress/opennav100/run_20261215_moon_mia_01
source "$E/env.sh"
python3 -B "$E/upstream.py"
python3 -B "$E/download.py" MOON
python3 -B "$E/download.py" Route2Step
python3 -B "$E/prepare.py"
( source ../../../envs/activate-asenavln.sh && CUDA_VISIBLE_DEVICES="" python -B "$E/geometry.py" )
python3 -Bu "$E/launch.py" moon 1 2 3
python3 -Bu "$E/launch.py" mia 5 7 1 2 3
python3 -B "$E/report.py"
```

若 HF 镜像的大文件传输中断，停下普通下载后可用 `python3 -Bu "$E/mia_ranges.py"` 对 MIA 的两个大分片续传。普通下载和分段续传不能同时写同一文件。推理只从校验通过的模型目录读取。
