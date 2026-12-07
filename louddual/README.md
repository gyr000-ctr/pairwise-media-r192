# louddual

## 题面（可直接粘贴）

响度门限要两道：绝对门限挡底噪，相对门限挡安静段，只过一道会算偏。构造参数 target 为负有限数，abs_gate 为负有限数且小于 target，rel_gate_db 为正有限数，否则抛 ValueError。push(block) 返回该块是否计入统计；gain() 返回目标增益（分贝）；blocks() 返回计入块数；relative_gate() 返回当前相对门限（最大块能量减 rel_gate_db）。边界：target 非负、abs_gate 不小于 target、rel_gate_db 非正、块为空、样本 NaN，都要给出确定行为；全部抛 ValueError。硬性能：一百万个样本 push 总耗时不超过 300 毫秒；朴素做法每块重算全量积分，必然超时。结构性要求：必须维护「块能量最大值 + 计入块能量和」两个累加器，push 只做一次比较与累加。领域约束：只有块能量同时高于绝对门限与相对门限才计入，relative_gate 必须随最大块能量下降而下降。 工作目录为仓库内的 louddual/。 验收：cd louddual && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd louddual && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
