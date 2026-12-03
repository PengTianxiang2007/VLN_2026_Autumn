# RxR 前视图直接选择回退点

[RxR30 六帧选点，重复时保留前帧](run_20261201_rxr30_keep_previous_01/README.md)。已完成 30/30 条，760 个窗口产生 316 个原始候选，丢弃 134 个重复后帧，保留 182 个有效节点。

[RxR 回退点判定暂定版（2026-11-30）](provisional_20261130/README.md)。每六帧选点，独立双图去重，`same` 时保留当前帧。

[C01–C03 两轮选点与保留当前帧去重](run_20261130_c01_c03_keep_current_01/README.md)。共 36 个原始候选，去重后保留 15 个有效节点。

[C04 的 same 替换规则：保留当前帧](run_20261130_c04_pair_keep_current_01/README.md)。去重前 9 个候选，去重后 5 个有效节点：F17、F24、F30、F42、F78。

[C04 冻结首轮，独立比较相邻回退点](run_20261130_c04_pair_only_01/README.md)。复用 9 个入选帧，独立比较 8 对，4 对 same、4 对 different。

C04 六图重跑 · [无 same](run_20261130_c04_rules2_en6_02/README.md) 选中 9 组，[有 same](run_20261130_c04_previous_same_02/README.md) 选中 3 组。两版分别与本版上次原答一致 17/17、17/17。

[C04 六图选帧附上一回退点，输出 same](run_20261130_c04_previous_same_01/README.md)。17 组中 3 组选帧，2 次在编号后附加 same，14 组返回 NONE。

[C04 英文六图选帧加入两条房间规则](run_20261130_c04_rules2_en6_01/README.md)。相同 17 组中，上版有 16 组选帧，本版有 9 组选帧、8 组返回 NONE。

[C04 简短英文提示词，每六张判一次](run_20261130_c04_simple_en6_01/README.md)。17 组中 16 组选中，1 组返回 NONE。

[C04 五张指定帧的单图回退点判断](run_20261130_c04_five_simple_01/README.md)，F23、F29、F43、F75、F78 均返回 YES。

[C04 F29 简短英文回退点单帧判断](run_20261130_c04_f29_simple_01/README.md)，Qwen 回答 YES。

[C04 英文回退点判定，全轨迹六帧分组](run_20261130_c04_checkpoint_en6_01/README.md)。100 帧、17 组全部返回 NONE。

[GPU 1 Qwen 在选帧后追加完整指令判断进度](run_20261130_c04_progress_3to8_02/README.md)。3 至 8 张连续前视图，各测三个窗口，共 18 次有效短答。

[GPU 1 Qwen 在 C04 的 3 至 8 张前视图试验](run_20261130_c04_3to8_01/README.md)
