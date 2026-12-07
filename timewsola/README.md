# timewsola

## 题面（可直接粘贴）

时域拉伸不能硬切：每帧要在搜索窗里挑最相似的位置拼接，否则会有咔哒。构造参数 frame 与 hop 为正整数（hop 小于 frame），search 为非负整数，否则抛 ValueError。stretch(block, ratio) 返回拉伸结果；offset(i) 返回第 i 帧对齐偏移；search_peak() 返回本次最大相关度；frames() 返回帧数。边界：frame 为 0、hop 不小于 frame、ratio 非正、ratio 为 NaN、block 短于一帧，都要给出确定行为；全部抛 ValueError。硬性能：二十万样本、ratio=1.5 拉伸一次总耗时不超过 300 毫秒；朴素做法每帧全窗重算相关度，必然超时。结构性要求：必须维护「窗函数 + 重叠累加缓冲 + 偏移记录」三张结构，每帧只做一次相关搜索。领域约束：每帧偏移必须落在 [-search, search] 且取该窗内相关度最大者，输出长度必须等于 round(输入长度 乘 ratio)。 工作目录为仓库内的 timewsola/。 验收：cd timewsola && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd timewsola && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
