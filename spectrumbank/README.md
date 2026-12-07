# spectrumbank

## 题面（可直接粘贴）

频率重采样不能插值了事：每个目标频带的能量必须从对应源区间求和得来。构造参数 src_bins 与 dst_bins 为不小于 2 的整数，否则抛 ValueError。map_freq(f) 返回映射后归一化频率；warp(mag) 返回长度 dst_bins 的重采样幅度；identity() 返回是否恒等；energy_ratio() 返回重采样前后能量比。边界：bins 小于 2、mag 长度不符、分量为负、f 越界、f 为 NaN，都要给出确定行为；全部抛 ValueError。硬性能：五十万次 warp（bins=64）总耗时不超过 300 毫秒；朴素做法每次重算区间边界，必然超时。结构性要求：必须维护「目标 bin→源区间」边界表，warp 只做一次区间求和。领域约束：每个目标 bin 必须等于其源区间内各 bin 能量和的平方根，恒等映射下 energy_ratio 必须为 1。 工作目录为仓库内的 spectrumbank/。 验收：cd spectrumbank && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd spectrumbank && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
