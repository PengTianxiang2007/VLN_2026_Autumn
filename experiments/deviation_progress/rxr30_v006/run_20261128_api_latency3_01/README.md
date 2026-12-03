# RxR 三条直接 API 耗时测试

三个独立进程处理 1504、6858、8272，轨迹内串行。复用 v002 active 的冻结原始候选，从历史去重 v001_run02_all 的新请求开始，到 v002 协议完成或首次偏航为止。首节点单图初始化，不追加 END。使用 v003 快照继承自 v002 的偏航提示词，完整路径和哈希见 plan.json。模型 deepseek-flash，thinking enabled/high，JSON，直连官方 API。无 Codex、GPU 和 recovery。每条 timing.json 分列规则跳过和实际请求，成功、错误分别计算次数、平均数、中位数和总耗时。summary.json 保存三路并发总墙钟。启动命令为 scripts/run_rxr_api_latency3.py submit，以具备 httpx 的现有环境运行。