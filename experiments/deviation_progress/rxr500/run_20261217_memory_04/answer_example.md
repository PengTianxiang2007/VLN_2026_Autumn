下面是同一条轨迹两次真实的模型回答，保留了返回字段，省略服务端计时与词元用量。第 19 帧的回答同时切分原文、提出岔口记录，并报告走错分支。

```json
{
  "cuts": [11, 21],
  "proof": [],
  "forks": [{
    "at": 16,
    "exits": ["left into bedroom door", "right into living room"],
    "choice": 2,
    "via": 19
  }],
  "fact": "Agent turned right into the living room instead of left at the bedroom door.",
  "evidence": 19,
  "verdict": "off"
}
```

第 31 帧收到先前的分支和观察，返回以下内容。

```json
{
  "proof": [],
  "forks": [],
  "fact": "Agent is in the living room facing a glass-walled dining area, not the bedroom.",
  "evidence": 31,
  "verdict": "off"
}
```

这里很容易误读两个空列表。`forks=[]` 表示本轮没有补充或修订岔口，第 16 帧那一条仍留在空间记忆里。`proof=[]` 表示模型当前没有为任一连续完成的原文要求保留证据，进度仍指向第 1 项。两次 `verdict` 都是 `off`，因此程序在第 31 帧写入 `alarm=true` 和 `reason="route"`。报警位由程序写入，模型没有再做一次投票。
