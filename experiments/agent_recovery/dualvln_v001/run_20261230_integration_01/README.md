# DualVLN 接入验证

2026-12-30 UTC。以 629b6c5 的工作区、api_branch_v002 正在使用的 repeat 版本及 api_branch_v001 V3-B 为基础，单独实现第三种专家，不改冻结的源码。采用 InternNav 7a5c62400ac45b313d9b709c740b64191556a242 的 nextdit_async、DualVLN 全量 BF16 与 Depth Anything V2 Metric Hypersim Small 视觉编码器。目标为实际加载、前进/转向、同位下视、原地放行、重置交还与独立仿真。检查使用导航 seed 100，OpenNav-100 任务 11，从当前项目已持有且有余量的卡上做一次受限验证。验证轨迹不并入正式评测。运行日志在 outputs 同相对目录。

18:30 UTC，真实 Habitat 与 GPU 短程验证通过，见 [hardware_smoke.json](hardware_smoke.json)。使用 FlashAttention 2.7.3、PyTorch 2.6.0+cu124、Transformers 4.51.0、Diffusers 0.32.2。0.33.1 不兼容官方 NextDiT 的梯度检查点接口。11 次环境动作包含一次脚本控制的外部转向，5 次 S2、1 次 S1，使用单独 30° 下视 RGB 传感器。验证覆盖专家交还及恢复时的租约复用，没有调用付费复核服务。实际日志位于同名 outputs 下的 probe-182907。脚本从仓库根目录加载 backbone/dualvln/environment.sh，在已分配的导航卡上用该环境的 Python 运行本目录的 smoke.py，参数为新建的空输出目录。
