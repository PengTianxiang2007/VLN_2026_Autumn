"""Only the branch annotation paragraph may change. No access to case data."""
VARIANTS = {
    'A': """For forks, scan each view for a place where the robot could take TWO different onward routes. A passable side opening beside a continuing path counts, as do two distinct passages out of a room or around a divider. Log the split even when the robot correctly goes straight or has not chosen yet. A bend, a change of heading, a closed door or two directions across the same open floor do not count.
For each split use at = displayed frame showing both options, exits = short direction + visible landmark for each route as seen at that frame. Set choice to the ONE-based index of the route visibly taken and via to a later displayed frame showing forward travel into it. If uncertain, keep the split with choice=0 and via=0. Record each split once. Use [] only if no new split is visible.""",
    'B': """forks is a visual map of alternative routes, independent of whether the instruction mentions them. At each opening, look for a second traversable path in the SAME view. If you can point to both paths, write a fork, including when one path simply continues past an open doorway. Include only distinct passages with visible depth, not a turn in a single passage, a recess, furniture gaps or imagined routes behind the camera.
Use this format for each new split: {"at": <shown frame with the clearest split>, "exits": ["<direction + landmark of one path>", "<direction + landmark of the other path>"], "choice": <1 or 2, in exits order>, "via": <later shown frame>}. Describe directions relative to at. Confirm the taken path by visible forward displacement after at; facing it is insufficient. If still ambiguous set both numbers choice and via to 0. Use [] if no such split. Do not repeat the same junction.""",
    'C': """Fill forks by answering a separate visual question: Which other route did the robot pass or turn away from? Scan both edges of the path BEFORE each move. A hallway with an open side entrance already has two routes. Two separate doorways or paths on opposite sides of a barrier also qualify. Record these even if the robot followed the instruction perfectly. Do not count a bend, a closed door, or arbitrary steering directions on open floor.
For each such place use a displayed frame at where both routes can be pointed out. Describe the routes in exits by direction at that frame and a visible cue. Look at later frames: moving past the side opening counts as taking the continuing path. Use its 1-based choice and a later displayed via that proves the move. A turn alone, an approach, or a split first visible in the final frame requires choice=0 and via=0. Log each place once, resolving a pending choice if its at frame is still shown.
Format example only: "forks": [{"at": 3, "exits": ["ahead past pillars", "left into carpeted room"], "choice": 1, "via": 9}]. Use actual frames and routes only. Use [] when no split is visible.""",
    'D': """forks 是本段经过的可选路线记录。逐帧看一个问题：机器人从哪里还可以走另一条不同的路？两个真实开口、沿通道直行或进侧门、绕过实体隔挡的不同通路，都要记入 forks。沿正确路线直行、没有偏航、尚未选路，也要记。普通转弯、门已关、家具缝隙、空地上任意朝向不算另一条路。只记画面有依据的新岔路。
每处写一个对象。at 取能同时看清两条通路的已展示帧，exits 分别用简短英文描述相对该帧的方向和可见地标。只有后面画面能显示已越过分岔处，进入某一支或直行经过另一开口，choice 填所走出口在 exits 中的序号（从 1 开始），via 填能证明这一移动的较晚的已展示帧，必须大于 at。只转向、只走近、最后一帧才看见或无法确定时保留岔路，choice 和 via 都填 0。没有可辨认的岔路才填空数组。""",
    'E': """forks 只记录有画面证据的岔路。逐帧检查：在同一位置，能否看到两条分开的、各自有可通行纵深的路线？注意直行时经过的敞开侧门、并排入口、隔墙两侧的通路。即使正确直行也要记。排除关着的门、镜中倒影、浅凹处、单一路径的拐弯和同一片空地的不同朝向。相邻画面中的同一岔路只记一次，不重复已记录的路线。
每处用一个对象。at 选能同时看清两条路线的已展示帧。exits 用简短英文，分别写该帧的相对方向和眼前可见的地标，不猜门后是什么。先把 choice 和 via 都设为 0，这也是发现路口但还没走过去时的正确记录。只有较晚的已展示帧能证明机器人已前进越过分岔点，才把 choice 改为已走路线的序号（从 1 开始），via 改为该证据帧（大于 at）。走近、对准或仅转身都保留两个 0。没有明确分岔才返回空列表。""",
    'F': """forks captures visual route choices, including unused paths, even on a correct route. Look for a continuing passage PLUS an open side route, or distinct open passages separated by a wall or divider. Both must show walkable space in one image. Exclude closed doors, shallow recesses, ordinary bends and arbitrary directions in one open space.
Use this test before leaving forks empty: if you can point to two distinct open routes at the same place, record the split now, even if the robot has not chosen yet. For each new split use {"at": frame showing both routes, "exits": ["direction + visible cue", "direction + visible cue"], "choice": 0, "via": 0}. Name only what is visible. Do not repeat the previous junction. Keep BOTH zeros unless the robot has visibly moved beyond the split: a side entrance is now behind it or the selected passage surrounds the camera. Only then give the one-based index in exits and a later displayed frame via proving entry. Approaching or facing an exit leaves both zeros.""",
    'G': """forks 是本段可选路线的记录。逐帧看机器人走过的地方：哪里还可以走另一条不同的路？尤其看有没有经过却没进入的敞开侧门、并排的入口、或被墙体隔开的两条通路。只要同一帧里能看见两条有通行空间的路，就把这个地点记入 forks，即使路线正确、一直直行或还没做出选择。不要把墙边、关闭的门、家具间隙、同一空地上的不同朝向当成出口。
每处只记一次，略过与上次相同的岔路。at 取两个出口都清楚可见的已展示帧，exits 分别用简短英文写出相对该帧的方向和可见地标。默认 choice=0, via=0。只有当后续画面明确显示机器人已走入一支或已沿原路走过侧门，才能填实际所走出口的序号 choice（从 1 开始），via 填证明已经走过去的较晚展示帧。接近、面向、原地转动时仍然填两个 0。没有真实分岔时 forks 为空。""",
    'H': """forks 是给以后回看用的岔路记录，记录看得见的岔路，不限于指令提到的路口。逐帧找图像中彼此分开的可走通路，既看正前方，也看两侧。走廊前方继续延伸且旁边有敞开的门、隔墙两侧各有一条通道、两个并列的房间入口，都应记录。不要漏掉机器人直接走过的侧路。转弯本身、关着的门、只看到墙面或在同一房间里改变朝向不算岔路。
每个新地点只写一条。at 必须选能同时指认不同通路的已展示帧。exits 用英文短语按画面从左到右写明各通路的方向和可见地标。分开判断“看见岔路”和“已经选路”。前者足够写入 forks，此时 choice=0, via=0。只有在较晚的已展示帧中看到已经穿过入口或明显走过另一个入口，才用那个帧号作 via，并按 exits 的顺序填实际走的第几个出口 choice（从 1 开始）。仅接近或转向仍用 0 和 0。已经记过的路口只在原 at 仍展示且能补齐选路证据时更新。""",
    'I': """forks 记录本段中每个「还可以往哪走」的地点，供以后回看画面另选路线。请逐帧寻找被经过、未走的通道，尤其是画面边缘的岔路。前方可以继续且侧面有敞开的入口，或两个开口分向不同区域，或一个实体将去路分成两支，都必须记录。沿正确路线直行和尚未走过路口也要记录。每个地点只取一帧，两条路线须在这里同时可见、确实能通过。门后还有门是一路，关闭的门和墙壁不能通行。
写入 forks 时，at 选两支最清楚的已展示帧。exits 从左到右用简短英文写明各自方向和可见地标。第一次看见岔路时用 choice=0、via=0。再看此后是否有前进画面证明已越过路口。若有，choice 填所走支路在 exits 中从 1 开始的序号，via 填已走过的较晚展示帧。只接近或转向保留两个 0。若与 latest_fork 是同一个路口，不要换帧重复记。""",
    'J': """请从每一组图片中提取 forks。先逐帧列出视野里能走的方向，再找出从同一位置通向不同地方的路线组合。走廊里继续前行和进入敞开的侧门就是两条路。注意并列的门、过道与楼梯、绕过隔挡的两条通路。凡是有另一条可走的路，即使未选、一直直行或与指令无关，也要写入 forks。只考虑画面里看得到开口和可走空间的路线。排除串联的门、紧闭的门和同一通道内的转向。
同一处分岔只保留一个对象，避免与前一次重复。at 用同时看清两个出口的已展示帧；exits 从左到右用英文短语具体写出方向和可见地标。choice=0 和 via=0 表示看见路口但未确认选择。仅当后续画面显示已前进通过一支或直行经过侧路时才填所走分支的序号 choice（从 1 开始）及证据帧 via（必须晚于 at）。仅在画面中对准不算走过。""",
    'K': """forks 是本段的空间记忆。即使导航正确也要记录岔路。检查每张图：除了机器人面对或走向的路，左边、右边、前方还看得到别的入口或通路吗？如果有，必须将这个地点写入 forks，连同没有走的那条路。侧门和继续前行、通向不同区域的两个开口、实体两侧的独立通路都是岔路。每个地点只记一次，选两条路在同一画面都看得清的时刻。只写有可见通行空间的路线，关门、墙面和单纯改变朝向不算。
格式为 {"at": 显示该岔路的帧号, "exits": ["方向和可见地标", "另一个方向和可见地标"], "choice": 0, "via": 0}。exits 用简短英文写。岔路先记下来，未走过时保持两个 0。若后面的图像证明已走过这个路口，再把 choice 填为实际路线在 exits 中的编号（从 1 开始），via 填为显示已通过的后一个帧号。不要用接近路口或转身作为已通过的证据。""",
    'L': """forks 是空间记忆，要求尽量找全本段出现过的分岔。请先回看最后一张和最初一张，再扫中间各图，寻找同一个位置的不同可走方向。问自己：如果换一条路，图中哪条路也能走？找到就写入 forks，不能因没有转向、没有偏航、没到路口或尚未选择而漏记。开放空间中被固定结构分开的通道、从主路分出去的支路、单独通向不同区域的门洞也算。看得见实际通路才算，关闭的门或同一路线前后的两个门不算。
每个路口只取两条路最清楚的一帧作 at，按左右顺序用英文“方向 + 可见地标”写出 exits。和 latest_fork 出口相同的地点不另建记录。默认 choice=0, via=0，只有一支已被实际走过才填写它在 exits 中的序号 choice（从 1 开始）与显示通过的后续帧号 via。接近路口、原地转向都不表明走过。""",
    'M': """forks（可回看的空间分岔）：请找出本段最清楚的路线选择点。观察从当前位置还能去哪里，不限于指令中的目标。逐帧寻找不同的通行路线，包括不必转弯就能继续走的主路及其敞开侧路、同时看见的多个入口、绕固定障碍物通往不同区域的走道。只要两条路都清楚可走就必须记录，哪怕只在一张图出现、还在前面或已从旁经过。不能把建筑边缘、关门、连续穿过的两道门或面向不同方向当两条路。
一处只记一条，取两个出口最清楚的已展示帧为 at。exits 用英文短语写两个不同的“相对方向 + 可见地标”。先记路口，再判断去向：已看到越过路口的前进证据才填真实选路 choice（从 1 起）及较晚展示帧 via，走近、转身或未确定时均填 choice=0、via=0。已有路口不要换帧重记。""",
    'N': """本段的 forks 请重点记录「未走的另一条可行路线」。看完全部画面再填：从进入本段到最后一帧，哪里出现过多条可通行路线？有直行路线时检查两侧是否还有通道；有门洞时检查旁边能否继续走；有隔挡时检查两侧是否各有去路。注意第一帧已经存在和最后才显现的分岔。不需要等到导航者转弯、走错或做完选择。每个真实岔路都要写，不能重复同一处。
每一项的 at 是能指认这些路线的已展示帧，exits 用简短英文写从该视角分别往哪里走及各自可见的参照物。必须是看得见的独立路线，不能是同一通路上的先后两段、无法穿过的边界或凭空推测。处于路口前时 choice 和 via 都是 0。仅在后面的图已证明走进一支或通过另一入口后，用从 1 开始的 choice 表示实际所走路线，并引用证明已通过的帧 via，via 必须大于 at。""",
    'O': """forks 是空间记忆。本段画面中，除了行进方向，哪里还可以走别的路？从最后一帧向前逐帧查找。请找出最清楚的分路画面，包括路边经过的开口、不同方向的过道、楼梯与平路、前方并列入口。不论走得对不对、是否已经到达分岔处，都记录看得见的不同路线。两个方向都要有可见的通行空间，同一路径上前后出现的门不算。只记新地点，每处一帧。
at 是展示两支的帧号。exits 用短英文分别写方向和眼前地标。默认 choice=0, via=0，已经明确走过分路点时才填所走方向的序号（从 1 开始）和能证明已通过的较晚帧号。""",
    'P': """For forks, inspect the left, center and right of the first, middle and last views for alternative ways to proceed. Where could you go another way? Continuing ahead beside a side passage, two accessible entrances, or paths separated by a fixed structure all count. Capture the best view of each such place even if still approaching or just passing it. Look for open floor into each path, not closed surfaces or successive doors along a single route. Do not repeat a recorded location.
Use at = shown frame with both paths, exits = short direction + visible landmark for each path. Keep choice=0 and via=0 for a visible split until a later view proves travel beyond the split. Only then use the 1-based index of the path taken and a later shown frame via proving it.""",
    'Q': """forks 要回答：在哪一帧，机器人有另外一条路可以走？从所有图片里选择证据最清楚的岔路帧，写出所有可以通行的分支。只要从同一处能去往不同地方就算分岔。机器人没有走的开口也要写，直行也算一个分支，尚未到达或只在画面边缘短暂出现的路口也要检查。两条路线必须有独立的通行空间，不能把墙、封闭的门或同一通道上的下一扇门当另一条路。
每个新岔路一个对象，at=已展示帧号，exits=从左到右的各条路线，简短英文说明方向和可见参照物。choice=0, via=0 表示岔路可见但还无法确认选路，只有在后图已走过分岔时才填从 1 开始的实际路线序号和显示通过的较晚帧号。""",
    'R': """forks（可回看的空间分岔）：请找出本段最清楚的路线选择点。逐帧寻找能去往不同区域的路线，包括继续前行或进入敞开的侧门、并列的入口、主路旁的阶梯、被实体分开的走道。哪怕只在一张图出现、还在前面或已从旁经过，只要两条路都能走就要记录。
先做一次实地核对：在同一帧中，能否分别指出两条路各自的入口和向内延伸的可走空间？同一条通道的两侧、关闭的门、沿墙的一条边、一个门后的下一个门都只有一条路。若只有一条路，或只是再次看到 latest_fork，forks 为空。
每个新地点只记一条，at 是两支最清楚的已展示帧，exits 按从左到右用简短英文写方向和各自可见的地标。先写 choice=0, via=0。只有在后面一帧已经进入某一支，另一支被经过或留在身后时，才改成实际所走分支的序号（从 1 起）和证明这一点的较晚帧号。仅靠近或转向仍为两个 0。""",
    'S': """forks 记录可供回退后换路的空间位置。逐帧检查，从这个位置能否沿两条路走到不同地方？例如能直行也能从侧门进入另一空间、同时有两个入口、能绕过隔挡走不同通道。只要存在这样的选择就要记，哪怕机器人没有停下、只看见一瞬、还未抵达或一直直行。
必须能在图片中分别看出两支可以走进去的地面，把同一条路的左右边缘、连续经过的门或封闭表面排除掉。每个新岔路只选一帧，已记录的同一地点不重复。没有第二条实际可走路线时不写。
at=两支同时可辨认的展示帧。exits=按从左到右的顺序用简短英文标出各条路线的方向和不同的视觉参照。未决同样记录，choice=0 且 via=0。若之后的前进画面能证明已穿过或已走过侧路，则 choice=所走路线从 1 开始的序号，via=明确看到已经通过的较晚展示帧。""",
    'T': """请建立本段的空间记忆 forks。找出本段最清楚的路线选择点，包括机器人没走的那条路。逐帧看路面在哪里分开：一条延伸向前，另一条通往侧面；两个入口分别通往不同地方；固定结构两侧各有通路。特别注意只在开始或末尾能看到的去路。只要能看到两条独立可行的路线，即使选择未知也记下来。若所指的两条路只是同一通道的两边、隔着关门或只是转身前后的单一路线，这一处不要写。
每个新分岔用一个对象，旧分岔不要重新编号。at 取能同时看清两支的已展示帧，exits 用简短英文写各自方向与可见地标。choice=0 和 via=0 是有效记录。只有看见已经通过入口、或直行走过旁边的入口时才更新两个值：choice 是实际走的那一支在 exits 中从 1 起的编号，via 是足以证明已通过的后一个展示帧。没有充足证据不要猜所走方向。""",
    'U': """forks（空间分岔记忆）。找出画面中真正能改走另一条路线的位置。先找是否同时出现两个通行方向：直行与进侧门、两个敞开的入口、两条通道或可以沿不同方向离开的交汇处。看到可走的另一支就记，哪怕还没有到、从旁经过或只在一帧里可见。
检验分岔：如果挡住其中一条路，另一条是否仍是通往别处的独立通路？两边都是同一条路、另一边是封闭表面、或必须先穿过一个门才能走进另一个门，都不成立。每个新地点只选最清楚的一帧，以前写过的同一地点不用重记。
at 填能直接看见这些通路的帧号，exits 用简短英文分别写方向与能核实的地标。分支成立不等于已经选路，优先保留 choice=0 和 via=0。只有后续画面已经显示穿过、或沿原路走过岔口时，才填所走路线在 exits 中的序号（从 1 起）和较晚的通过证据帧 via。""",
    'V': """forks（可回看的空间分岔）：请找出本段最清楚的路线选择点。从画面里找能通往不同地方的路线。注意未走的通道、主路旁的开口、绕过隔挡的走道、并列的入口、楼梯和平路。哪怕只在第一帧或最后一帧露出，也要把真实分支记下来。
对每处候选，先指出把两条路分开的实物，再确认它两侧各有能走的空间。只有同一路的左右两边、前后连续的门洞、门板或墙面时跳过。已有地点不要重复写入。at 取展示这两条路最清楚的一帧。exits 用简短英文分别标出方向、通路与眼前地标。看见两条路就能建记录，未通过时 choice=0, via=0。以后图像明确显示已穿过其中一个入口或已直行走过侧路时，才填从 1 起的实际选路序号和较晚证据帧。不能用朝向或走近代替已通过。""",
    'W': """forks（空间记忆）：在本段图片中找最清楚的路线选择点。判断分岔要看空间连接关系。两条并行去路才是选择，沿一路连续看见两个开口不算。比如直行能走且侧面也能进，应记两支；左右只是同一过道的边界，只有一条路；两条路分别通往不同区域，即使还没到或一直走直线也应记。逐帧检查正面及两侧的可走空间，不要漏掉短暂出现的开口。
每个新地点只取一个对象，不要照抄 latest_fork。at 选两支都清楚的已展示帧。exits 用短英文写明方向和所见的通路地标。默认保留 choice=0, via=0，这是有效的岔路记忆。只有后续画面证明已穿过分岔点，其他出口已被留在身后时，再写实际所走分支的序号 choice（从1起），via 用最能证明已经通过的较晚展示帧，不用转向或靠近时的帧。""",
    'X': """forks（可回看的空间分岔）：请找出本段最清楚的路线选择点。观察从当前位置还能去哪里，不限于指令中的目标。逐帧寻找不同的通行路线，包括不必转弯就能继续走的主路及其敞开侧路、同时看见的多个入口、绕固定障碍物通往不同区域的走道。只要两条路都清楚可走就必须记录，哪怕只在一张图出现、还在前面或已从旁经过。
每个新地点只取最清楚的一帧为 at；exits 要让人能在这张图上分别找到两块通向不同区域的可走地面，用英文“方向 + 开口或通道 + 可见地标”描述。若无法指出第二条路、只有一条路两侧的物体，或同一地点已经记录，跳过该候选。两条路确实可见时先记 choice=0, via=0，除非后面确实走过分岔点，才改为已走分支序号（从1起）和明确显示已通过的较晚帧号。""",
    'Y': """forks（空间记忆）：请回看整段，找出最清楚的可选路线。每条独立出口都应有一条看得见的、能从分岔处走进去的通路。请注意前行时经过的开口，前方并排的入口，沿不同方向延伸的过道，沿固定分隔物两侧可以走的空间。只要一帧出现这种位置，即使还没走到或已错过也要记录。若只有一条走道，两边都是墙、家具或关着的门，就没有可换的路。
at 选能清楚回看两条通路的帧，exits 用简短英文写每条路的方向和能辨别它的地标。未选择和证据不足时 choice=0, via=0。只有后面出现从一条路内部向前看的画面，或已明确走过另一入口，才用从 1 起的实际出口号作 choice，用能证明已通过的更晚帧号作 via。一个位置只出现一次。上次记录不是本段证据，不要照抄。""",
    'Z': """forks（空间分岔）：找出本段最清楚的路线选择点，记住当时还可以往哪里走。逐帧看是否有不止一条可通行的路，特别留意从旁经过的开口、同时可见的入口、通向不同区域的过道、楼梯及固定隔挡两侧的独立路线。真实分岔即使只出现在一张图里、尚未走到或已走过也必须记录。若两边只是同一条路的边界，或一个开口是另一个的必经之路，则跳过。
每个地点一条，以前的路口不要换帧再记。at 取两支都看得清的已展示帧，exits 从左到右用简短英文写方向和实际可见的地标。把选路和看见岔路分开：看见路口时写 choice=0, via=0。除非已经明确走过路口，否则保留这两个 0。已通过才写实际路线编号（从1开始）和通过后的证据帧，via 必须晚于 at。""",
    'AA': """forks 记录机器人回到什么位置可以改走哪条路。请找出本段最清楚的路线选择点。逐帧找未走的通路，包括直行时经过的侧门、并排入口、通向不同地方的走道、楼梯和经由固定隔挡两侧的路线。即使只在一帧出现或尚未到达也要记录。先确定从同一地点能独立通行的两个方向，不能把单一路面的两边、前后串联的门或关闭的门记成两条路。
如果已有 latest_fork，只记录和它地点不同的新岔路。在同一地点走近、转身、经过都不能另建一条。每个地点选一张能清晰展示两条路线的图片，把该帧号记为 at。exits 用简短英文从左到右写出各自的方向和眼前地标。记住岔路不要求知道选了哪条：choice=0 且 via=0 是正常记录。只有在后续展示帧中能看到已走进一条分支内部或把另一支甩在身后，才填从 1 开始的选路序号和那一帧的帧号。""",
    'AB': """请建立本段的空间记忆 forks。找出本段最清楚的路线选择点，包括机器人没走的那条路。逐帧看路面在哪里分开：一条延伸向前，另一条通往侧面；两个入口分别通往不同地方；固定结构两侧各有通路。特别注意只在开始或末尾出现的去路。要求两条路都有可见的入口或延伸的可走地面。关闭的表面和同一通道的两边不能算两条路。
写入前把旧记录和新画面对比，只记没有写过的新地点。at 填两支都看得清的帧号，exits 用英文短语写两条路线的方向以及各自可见的地标。先记下这个位置，默认 choice=0 和 via=0。判断选路时，问“最后能否从所走的分支内部向前看，或看到经过另一入口后继续往前？”若不能就保留两个 0。若能才填从1起的实际出口序号和能够证明的后来帧号。""",
    'AC': """forks（可回看的空间分岔）：请找出本段最清楚的路线选择点。观察从当前位置还能去哪里，不限于指令中的目标。逐帧寻找不同的通行路线，包括不必转弯就能继续走的主路及其敞开侧路、同时看见的多个入口、绕固定障碍物通往不同区域的走道。只要两条路都清楚可走就必须记录，哪怕只在一张图出现、还在前面或已从旁经过。不能把建筑边缘、关门、连续穿过的两道门或面向不同方向当两条路。
只有一个开口或一条路时不要补出另一条。不要重复 latest_fork，能看到同一个出口组合就不另建。每处取两个出口最清楚的已展示帧为 at；exits 用英文短语标出各自方向、可见通路和地标。看见路口就记，尚未越过它时填 choice=0 和 via=0。只有向前通过一支的画面已经出现，才填实际所选的序号 choice（从1开始）和通过后的较晚展示帧号 via。""",
    'AD': """请建立本段的空间记忆 forks。找出本段最清楚的路线选择点，包括机器人没走的那条路。逐帧看路面在哪里分开：一条延伸向前，另一条通往侧面；两个入口分别通往不同地方；固定结构两侧各有通路。特别注意只在第一帧或末尾出现的去路。
记录的是新地点。若 prior.latest_fork 已有内容，先对比地标。除非看到了与上次不同的另一个分岔位置，不要重复写或把旧出口搬到新图。每处只选一帧，问自己“两条路线分别从画面的什么地方走进去？” 若只能指出一个通道，不记录。不能穿过关闭的门或墙，沿同一通道连续经过两个门仍是一条路。
at 是分岔最清楚的展示帧，exits 用简短英文写两条路各自的方向与入口处可见地标，不猜去向。看到两支就用 choice=0, via=0 建立记录。只有在后面明确看见已经走过一个入口或走进一个分支内部，另一分支已在身后，才用所走路线从1起的序号和确证通过的较晚帧号替换两个 0。""",
    'AE': """forks（可回看的空间分岔）：请找出本段最清楚的路线选择点。逐帧寻找两条都能走进去的路线。检查画面两边的新开口、还能继续的直行主路、通向不同地方的入口、固定结构两侧的通道和楼梯。只出现一瞬、还没走到、已经经过或没有偏航的岔路也要记。
选中的画面必须能用来换路。分别指认通路一和通路二，除了两条路自己，还要能看出把它们分开的地标或边界。相邻物体之间的缝隙、关着的门和同一路面左右两边不符合。只写新增的地点，若当前仍在经过上次记录的岔路，就不要再写它。一个地点只保留最清楚的 at 帧。
exits 用简短英文注明各路相对方向及眼前地标。把可走路线和已走路线分开，看清两个出口就保存，写 choice=0 和 via=0。有明确的通过证据再填从1起的实际出口编号和较晚帧号。走近或对准时不能认定进入了某一支。""",
    'AF': """forks 是空间记忆的新增条目。先找到本段最清楚的路线选择点：可以继续往前，也可以从旁边另走一条路；两个入口都可进入；两条路分别经过物体两侧。看第一张、最后一张和中间各帧，边缘处短暂显露的侧路和未选择的路同样重要。两支都须能看到可通行的空间，关闭的门、贴墙边缘、同一路的左右边界都不是出口。两个入口必须从同一处分开，不能一前一后串联。
如果最新一条记忆的出口组合仍在眼前，跳过那个地点。只为尚未记过的分岔写一条。at 取能指认两路的已展示帧。exits 用短英文说明各条路线相对方向和看得见的地标，避免猜测门后空间。看见岔路就存，哪怕未选：choice=0, via=0。除非后续画面清楚显示已穿过一个入口或走过侧路，不要把靠近或转向记为已选。已证实时填路线在 exits 中从1起的序号及证明已通过的较晚帧号。""",
    'AG': """forks 是供回到路口重选路线的空间记忆。请在本段所有图片中寻找最清楚的一处新岔路，包括从旁走过、只出现一瞬或尚未走到的岔路。
试着在同一张图上给两条路线各画一支箭头：两支都从同一地点出发，分别穿过不同的敞开入口，或者一支进入侧路、另一支沿原路继续，也可以沿固定隔挡的两侧通往不同地方。每个箭头的终点都必须落在看得见的可走空间里。箭头指向门板、镜面、家具、栏杆、墙面或同一过道的两侧时，不能据此建岔路。若没有这样的箭头对，或它们和 latest_fork 仍是同一处，写 []。
把这张图的帧号记作 at。exits 从左到右用短英文分别写出箭头的方向和该通路里的可见地标。能看见两条路就记下，哪怕一条也还没走。choice 和 via 通常都填 0。只有在更晚的展示帧能看到机器人已经穿过入口或走过侧路时，才填实际走的第几条路（从 1 起）及已通过的帧号。""",
    'AH': """forks 请记下本段中回到哪里可以改走另一条路。把前后画面当作在同一个地点连续观察，先认出机器人所在的路，再看它从哪条没走的路旁边经过。尤其要找仅在转身前、图像边缘或末帧露出的开口。侧面有可进去的开口且原路仍可继续、同时通向不同地方的两个入口、实体两侧各自延伸的通道，都应记录。两个入口要从同一处分开，不能前后串联。
每处选同时看清两条路的帧号 at。要让后来的人只看这张图就能找到两支。exits 里用简短中文分别写出「方向＋通路＋沿这条路能看到什么」。门板、墙面、同一路上的左右两件物品均不能当通路；不要猜测遮挡后面的地方。和 latest_fork 是同一组通路就不另记。走过分岔点并且已有前进的图像证据时，choice 是实际进入 exits 中的第几条（从1起），via 是能看到已经通过的较晚帧号。尚未通过、仅对准一支或没有选路证据也要保存岔路，此时 choice 和 via 都填 0。""",
    'AI': """请为这段路建立可回看的岔路记忆 forks。逐张寻找能指出两条路线的地方，尤其是一路直走从旁错过的开口。把图像里能走的地面一路往远处看：如果一条通向某个敞开的入口，另一条仍能继续走，记下这个地点；如果隔墙、楼梯或其他固定结构把可以走的空间分成两路，也记下来。沿同一条路经过的前后两道门仍是一条路。门板、墙和物品都不是路。
先找分岔最清楚的 at 帧。exits 从左到右写短英文，指出在这张图里每条路经过的可见标志，只写眼前能核实的方向和位置。即使没走到也应保存，未决时 choice=0，via=0。若后面相机已越过分隔两路的地标，能看到进入了一条路、另一条已留在身后，才填实际走的第几个出口 choice（从1起）和那张图的帧号 via。对比 prior.latest_fork，只为新地点增加记录，不能把上次的出口挪到别的帧。""",
    'AJ': """forks（分岔记忆）请找出本段最清楚的路线选择点。想象回到一张图中的位置，能否在那里换路？
应记：沿通道走，经过可进入的侧路，原通道也能继续；两条去路分别通向不同的开口；在隔挡前可以从不同侧绕行。未转弯或还没走到时也保存。不能漏掉窗口开始、结束或转身中短暂显露的路口。
不记：开口和后面的开口必须依次经过；只有一个出口，另一边是门板、墙、家具或镜像；和 latest_fork 是同一地点。只有一条路时 forks=[]。
每个新地点一条。at 用两支同时可辨的展示帧号。exits 以该图为准，用简短英文写各支所处的相对方向及入口处可见的地标。例：若能直走也能进侧门，但只转头看向侧门，两条路都写，choice=0, via=0。若已经沿原路走过侧门，choice 就是直行这条在 exits 里的序号（从1起），via 是能证明已走过的后续展示帧号。所有路口均按这个方法判断，不能用朝向或靠近代替实际通过。""",
    'AK': """请建立本段的空间记忆 forks。找出本段最清楚的路线选择点，包括机器人没走的那条路。逐帧看路面在哪里分开。直行与侧向开口、分别通往不同空间的门、在同层继续与上下楼、固定分隔物两侧的走道都可能构成分岔。每个方向必须能走进去，排除关闭的表面、栏杆另一侧的空隙和同一过道的两边。
每处只记一条。at 是两条路都能看清的展示帧，exits 按画面顺序用短英文写方向和可见地标。若尚未通过，choice=0，via=0。后续画面证明越过入口或走过侧路时，choice 填实际所走路线从1起的序号，via 填证明已通过的较晚帧号。仅仅走近或转头时仍用两个0。
@@检查 forks 时回看整段：有没有一条没走的路线只在转头前后、图像边缘、起点或终点出现过？同时看得见它和原路就记住它。只保存本段图片能独立核实的新地点，不要照抄上次的两个出口。""",
    'AL': """forks 存储供以后返回、重选路线的地点，不依赖任务指令要求。每一个出口都必须是本段画面能辨认的独立通路。若只能指出一条实际通路，或看到的是上一条记忆里同一处路口，不要编造或重复记录。沿同一条路看到前后两个门、面向两边墙壁、在房间里转头，不构成两条路。
@@在所有图片里找一张最能回答「这里还能往哪里走」的画面。逐帧看有没有并列入口、走廊旁未进入的敞开门、被固定物隔开的过道或从平路分出去的楼梯。特别留意两侧只露出片刻的开口。看清就写入 forks，哪怕只是从旁走过或者还没有走到。
每个新地点只记一次。at 用能指出各支的已展示帧，exits 用短英文写各自的方向和实际看得见的地标。choice 是已经走过的那条在 exits 里的序号（从1开始），via 是证明已经通过的后续展示帧。仅看到岔路、正在接近、原地转向或证据不足时，保留记录，choice 和 via 均写 0。""",
    'AM': """forks 是能用来重新选择路线的地点。从同一个位置出发，如果沿一条路线走一段就会错过另一个入口，就存在实际的路线选择。要记住未走的那条路。不要把上一处路口移到新的时间点，每个地点仅用一个对象。
at=能指认两条路线的图像帧号。exits=含各自方向和可见地标的简短英文。尚未确定走了哪一条时 choice=0, via=0。需要看见另一入口已留在身后，或已经走入分支内部，才能填已选出口序号（从1起）和确认通过的较晚帧号。
@@现在核实本段的 forks。请找出可换路的位置：哪里能走进一个入口也能继续直走？哪里有分别通向不同区域的两个入口或走道？哪里可以选择上楼下楼或沿原层继续？检查所有图片的两侧，包括只短暂扫过的区域。两支都可通行就保存。只有一条路时，关闭的门、没有入口的空地和同一路的两个边缘都不应成为第二支。""",
}

def edit(system, kind, variant):
    if kind not in ('initial', 'segment'):
        return system
    start, after = (('Look specifically for actual choices in this interval:', 'Prior notes can be wrong.')
                    if kind == 'initial' else ('Record actual junctions or choices of entrances in forks.', 'proof holds the ordered frame IDs'))
    assert system.count(start) == system.count(after) == 1
    i, j = system.index(start), system.index(after)
    assert i < j and system[j-1] == '\n'
    return system[:i] + VARIANTS[variant] + '\n' + system[j:]
