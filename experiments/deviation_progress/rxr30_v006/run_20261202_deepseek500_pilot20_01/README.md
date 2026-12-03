# DeepSeek 对 RxR 在线 500 条抽样 20 条的无规则偏航评审

在 500 条中按数字 episode ID 排序，以 seed 20261203 洗牌，取前 20 个，不按导航成败或 Qwen 报警筛选。[冻结任务](sample.json)。仅启动这 20 条。复用各自在线轨迹、去重节点与终止节点，调用原来的 uniform_eight，重合区间逐一核对 Qwen 输入帧。使用既有全英文无规则提示词。每个进程独立累计 DeepSeek 的进度，首次有效 OFF_ROUTE 后结束。模型只收到原指令、它自己的前缀和原始 PNG。

官方 DeepSeek API，deepseek-flash，关闭思考，温度 0，输出预算 512，20 个独立进程，单条内串行。官方接口用本地格式和原文前缀校验替代 Qwen 的解码语法约束。空前缀接受仅 ON_ROUTE 的响应。最多一次额外格式尝试，限流等瞬时错误在同一段有限重试。保留原答、usage、每轮耗时、输入帧和哈希。技术失败单列。按正式成败分开计算报警率，列出同一批的 Qwen 判定与分歧。

启动命令为本目录的 python3 -Bu run.py，凭据仅由 stdin 提供。输出位于同名 outputs 目录，含 protocol.json、status.json、cases/ 和最终 summary.json。

2026-12-02T04:27:25.647163+00:00，有效完成 20/20，技术未完成 0。逐条结果和配对统计见同名输出目录的 summary.json。
