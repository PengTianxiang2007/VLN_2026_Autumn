三条固定轨迹 1504、6858、8272，单进程、同步调用。DeepSeek 完成全部三条后，GPU1 启动 Qwen FP8 逐条执行，vLLM max-num-seqs=1。复用历史输入、原有模型参数与提前停止规则。分别报告请求延迟、实际调用数、每条总耗时，模型冷启动另计；规则跳过单列。仍是离线检测耗时，不包括 JEV 打分、仿真和导航。输出按 deepseek/qwen 分目录。

GPU1 上的 Qwen 由独立进程立即加载，测试完成后长期常驻。实际端口和 PID 见 qwen_service/server.json，ready.json 表示模型就绪。DeepSeek 结束后，独立队列复用常驻服务进行串行推理。
