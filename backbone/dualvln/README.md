# DualVLN 运行说明

[官方模型](https://huggingface.co/InternRobotics/InternVLA-N1-DualVLN)使用完整 nextdit_async。这里采用 [InternNav 的 Habitat 双系统评测逻辑](https://github.com/InternRobotics/InternNav/blob/7a5c62400ac45b313d9b709c740b64191556a242/internnav/habitat_extensions/vln/habitat_vln_evaluator.py)。现有 backbone/internvla_n1 目录只对应旧版 VLNVerse 复现。

## 启动

本机已安装。项目根目录运行以下检查，无需 GPU 或外部 API。

~~~bash
bash backbone/dualvln/start.sh --check --mode repeat --benchmark opennav100
bash backbone/dualvln/start.sh --check --mode provisional --benchmark rxr
bash backbone/dualvln/start.sh --check --mode native --benchmark r2r --ids 1
~~~

实际运行时选取已分配的空闲卡。下面以导航 GPU 0、监督 GPU 2 为例，使用各自独立的输出目录。

~~~bash
bash backbone/dualvln/start.sh --mode native --gpu 0 --output outputs/dualvln/native_open100
bash backbone/dualvln/start.sh --mode repeat --gpu 0 --qwen-gpu 2 --output outputs/dualvln/repeat_open100
bash backbone/dualvln/start.sh --mode provisional --gpu 0 --qwen-gpu 2 --output outputs/dualvln/v3b_open100
~~~

| 模式 | 行为 |
| --- | --- |
| native | 双系统原生导航，单卡，无监督或外部服务 |
| repeat | 当前新版，Qwen4 并行 MDW，同一任务第二次及以后确认真实偏航直接物理接管 |
| provisional | 自建 Harness 的 V3-B 暂定版，每次需要恢复时都选择策略 |

默认使用 OpenNav-100，指定 --benchmark rxr 时默认使用已配对的 RxR-150。R2R 需提供 --ids 或 --ids-file，另两组也可显式选择任务。导航 seed 100、监督 seed 2，导航与外部接管共享 500 步。每次报警沿用同一会话的复核、选择和执行逻辑，误报直接执行暂停时的原有动作。API 密钥由当前仓库本地配置提供，只在恢复时经本地进程池传递。

多卡示例参数为 --gpu 0 5 --qwen-gpu 2 3。每组至多四对常驻服务，每对默认最多四个仿真，可用 --lanes 调小，总计至多 15 个 Recovery。每个恢复会话独立保留 Habitat 和 MDW 状态，接管期间别的任务可以借用专家。交还后只传入新命令与当前观测，S1 轨迹、S2 历史和动作队列均重新初始化。两个控制器及模型接入点都在新进程内绑定，原版与暂定版已有文件的锁定内容保持不变。

输出目录包含 launch.json、status.json、scores.csv、workers、episodes 及调度记录。相同配置可从相同目录续跑，正式评分按 episode 去重，达到原有技术重试上限的任务需要单独处理。禁止将不同配置的结果混入同一目录。

## 实现差异

正视和下视共用相机位置、640×480 和 79° 视场。下视固定为 −30°，等效于连续低头两次各 15°。只把正视图送入 MDW 记忆和恢复工具。S1 局部终止触发重规划，只有专家的最终停止提议进入监督停止检查。环境动作统一为前进 0.25 m、转向 15° 和停止，取景及内部重规划不计入导航步数。若模型在一次选点中连续要求进一步低头，当前实现将其记作技术异常。任务命令末尾没有句号时保留最后一个字符。各会话单独维护采样随机流。

## 资源恢复

本机使用 VLN_RESOURCE_ROOT 指向用户的 resources 目录，源码在 software/dualvln/upstream，模型在 models/InternVLA-N1-DualVLN 和 models/Depth-Anything-V2-Metric-Hypersim-Small。固定的源码和模型摘要见 [assets.json](assets.json)。Depth Anything 视觉编码器由官方实现用于 RGB 特征提取。恢复到同一服务器布局时，已有 ASENA Python 3.9 环境提供只读的 PyTorch 2.6.0+cu124 与 Habitat Sim 0.2.4 依赖，新环境使用独立的 Transformers、Diffusers 和 FlashAttention。创建新环境时可使用以下命令。

~~~bash
export VLN_RESOURCE_ROOT="$(realpath ../../../resources)"
export UV_CACHE_DIR="$VLN_RESOURCE_ROOT/cache/uv"
envs="$(realpath ../../../envs)"
python3 scripts/prepare_dualvln.py
uv venv --python "$envs/asenavln/bin/python" "$envs/dualvln"
uv pip install --python "$envs/dualvln/bin/python" --no-deps -r backbone/dualvln/requirements.txt
printf "import site; site.addsitedir('%s/asenavln/lib/python3.9/site-packages')\n" "$envs" > "$envs/dualvln/lib/python3.9/site-packages/z_shared_asena.pth"
~~~

下载脚本逐件校验 SHA-256，已有同名但摘要不符的资源会保留并报错。仅校验可使用 --verify-only。首次接入的真实 GPU 和并行监督验证见[集成记录](../../experiments/agent_recovery/dualvln_v001/run_20261230_integration_01/README.md)。
