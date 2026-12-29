# 原模型复现

- [ASENA-VLN-4B · Open-Nav100](asenavln_opennav100/README.md)，单卡独立导航。

- [ASENA-VLN-4B 接入验证](initial_validation/asenavln_20261212/README.md)，R2R 与 RxR 各一条。

- [NavGPT3-8B RxR 配对 300 例](navgpt3_rxr/run_20261207_paired300_01/README.md)，空闲单卡队列。

- [R2R-CE 原版 StreamVLN，400 条与逐帧 RGB](streamvln_r2r/run_20261123_01/README.md)

- [RxR-CE 原版 StreamVLN，400 条与逐帧 RGB](streamvln_rxr/run_20261123_01/README.md)

更新时间：2026-11-04。本文依据既有记录整理；本次整理没有启动实验。

保留原生推理协议，原模型复现与研究干预分开统计。

- [StreamVLN 五 seed](streamvln_vlnverse/README.md)：10 个完整 scene，每 seed 250 条，已完成。
- [InternVLA-N1](internvla_n1_vlnverse/README.md)：目标 825 条；现存状态记录 50 条完成后阻塞，不能称全集复现完成。
- [初始六路验证](initial_validation/README.md)：StreamVLN/JanusVLN × R2R/RxR/VLNVerse 的少量运行验证，不是全集成绩。

历史更早的全量成绩本次未重新追溯，不与 250 条子集混合。
