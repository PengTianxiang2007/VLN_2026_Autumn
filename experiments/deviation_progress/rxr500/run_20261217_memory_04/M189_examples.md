案例取自 OpenNav-100 确认轮，顺序沿用录制清单。图像编号只在该条录制内有效。观察文字来自真实模型回答，模型对现场的描述可能有误。

### 6.1 真实的连续两次监督

在 `asena-516` 的第 18 帧和第 34 帧，两次判定分别为 `ok` 和 `ok`。以下是后一次调用实际看到的文本、图像编号和返回值。图片本身没有嵌入 Markdown。

```json
{
  "data": {
    "instruction": "Walk past the sink, and through the open door. Make a hard left at the closed brown and frosted glass french doors, and then a hard right.. Walk past the kitchen, and wait near the sofa end table.",
    "completed": "Walk past the sink, and through the open door. Make a hard left at the closed brown and frosted glass french doors,",
    "start": 18,
    "end": 34,
    "executed": "LLFFFFRRRRFFFFFF",
    "goals": [
      "Walk past the sink, and through the open door.",
      "Make a hard left at the closed brown and frosted glass french doors,",
      "and then a hard right..",
      "Walk past the kitchen,",
      "and wait near the sofa end table."
    ],
    "prior": {
      "last_fact": "Agent turned left at the french doors and is now in the hallway past the kitchen.",
      "latest_fork": {
        "at": 15,
        "exits": [
          "left hallway",
          "straight to living room"
        ],
        "choice": 1,
        "via": 18
      },
      "proof": [
        5,
        12
      ]
    }
  },
  "frames": [
    18,
    20,
    23,
    25,
    27,
    29,
    32,
    34
  ],
  "answer": {
    "verdict": "ON_ROUTE",
    "fact": "Agent moved forward through the hallway into the open living room area.",
    "evidence": 34,
    "forks": [],
    "proof": [
      5,
      12
    ]
  }
}
```

此前的岔口记录在第 15 帧，后续选择由第 18 帧支持。选择序号 1 对应 `left hallway`。检查 `frames` 就能区分本轮重新看过的照片和只从先前记录中带过来的描述。

### 6.2 在途中抓到后来失败的轨迹

`streamvln-432` 原版最终失败，SPL 0.0000。首次报警在第 26 帧，发生在途中。

> Walk out through the door. Follow the red carpet to the right of the table. Stop in the next doorway.

```json
{
  "goals": [
    "Walk out through the door.",
    "Follow the red carpet to the right of the table.",
    "Stop in the next doorway."
  ],
  "successive_checks": [
    {
      "end": 11,
      "fact": "Agent is still inside the room, moving toward the table, not yet at the exit door.",
      "evidence": 11,
      "verdict": "off",
      "proof": [],
      "alarm": false
    },
    {
      "end": 26,
      "fact": "Agent moved toward the curtained windows, away from the exit door.",
      "evidence": 26,
      "verdict": "off",
      "proof": [],
      "alarm": true
    }
  ]
}
```

### 6.3 到拟停才发现异常

`streamvln-403` 原版最终失败，SPL 0.0000。首次报警在第 53 帧，发生在拟停时。

> Turn right to walk through the right doorway. Walk through the left doorway. Stop at the entrance to the dining room.

```json
{
  "last_proof": [
    48
  ],
  "goals": [
    "Turn right to walk through the right doorway.",
    "Walk through the left doorway.",
    "Stop at the entrance to the dining room."
  ],
  "arrival": {
    "frame": 53,
    "views": [
      0,
      8,
      18,
      26,
      33,
      39,
      46,
      53
    ],
    "stage": "C",
    "verdict": "off"
  }
}
```

### 6.4 成功轨迹也可能触发报警

`asena-705` 原版最终成功，SPL 1.0000。首次报警在第 32 帧，发生在拟停时。

> Walk forward along red carpet. Stop at the fire extinguisher.

```json
{
  "last_proof": [],
  "goals": [
    "Walk forward along red carpet.",
    "Stop at the fire extinguisher."
  ],
  "arrival": {
    "frame": 32,
    "views": [
      0,
      5,
      9,
      14,
      19,
      23,
      28,
      32
    ],
    "stage": "A",
    "approach_views": [
      20,
      22,
      24,
      25,
      27,
      29,
      31,
      32
    ],
    "goal": "Stop at the fire extinguisher",
    "cue": "The red carpet continues through a narrow, wood-paneled corridor into a larger room where a red fire extinguisher is visible on the right wall.",
    "assessment": "substantial",
    "verdict": "off"
  }
}
```

这次按整轨口径计入成功报警。第一次报警已经在拟停帧，之后没有继续走。

### 6.5 没有报警也可能失败

`streamvln-187` 原版最终失败，SPL 0.0000。整条轨迹没有报警。

> Go down the hall past some plants towards a doorway to the hot tub and some lounge chairs.  Stop in front of the large tub.

```json
{
  "last_proof": [
    17,
    30
  ],
  "goals": [
    "Go down the hall past some plants towards a doorway to the hot tub and some lounge chairs.",
    "Stop in front of the large tub."
  ],
  "arrival": {
    "frame": 37,
    "views": [
      0,
      11,
      16,
      20,
      24,
      28,
      33,
      37
    ],
    "stage": "B",
    "verdict": "ok"
  }
}
```

这次计入漏检。原专家最终失败的事实不能反推出它在某一帧已经偏航，需要另外检查沿途视觉证据。
