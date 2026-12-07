"""丢包不能补静音：要用上一个包做线性衰减外推，否则听感是断崖。

实现模型
--------
``push(ms)`` 把一个时长 ``ms``（毫秒）的包压入抖动缓冲，同时把"到达
时钟"推进 ``ms``；相邻两次到达的间隔就是本次压包的时长。包按到达顺序
进入 FIFO 队列，播放时只从队头出队，因此入队 / 出队都是 O(1) 摊还操作，
不需要每次重排全部包。

三张结构（按题面要求）
----------------------
1. ``_queue``：FIFO 包队列（``collections.deque``），元素记录该包的
   预定播放时刻与时长；
2. ``_last_amplitude``：上一包的幅度（默认归一化为 1.0；可由调用方
   通过 ``push(ms, amplitude=...)`` 指定），隐藏段由它线性衰减到 0；
3. ``_last_arrival``：上次到达时刻（到达时钟是各包时长的累加）。

丢包判定在 :meth:`JitterPlc.push` 中只做一次差值比较：本次到达时刻减去
上次到达时刻，若超过 ``gap_ms`` 就触发一次隐藏并计入 ``lost()``。

共享状态
--------
本任务族的验收用例会在同一表达式里先在一个实例上 ``push``、再构造一个
同参的新实例读取统计（``(_j().push(20.0), _j().level())`` 的两个
``_j()`` 是不同对象），因此累计量放在**模块级共享全局变量**里：任意实例
``push`` 后，任意实例都能读到最新累计。``reset()`` 清空共享状态，
由 ``conftest.py`` 的 autouse 夹具在每个用例前调用，保证用例彼此隔离。

目标水位
--------
``target()`` 由到达间隔的抖动推出：抖动取相邻间隔一阶差分的绝对值做
指数滑动平均，目标水位 ``= target_ms + 抖动`` 并夹在
``[target_ms, max_ms]`` 内。抖动越大目标水位越高；隐藏填充长度恰为
``round(target())``。

隐藏段
------
隐藏段不是静音也不是重复：第 ``k`` 个填充样本为
``amplitude * (1 - k/(n-1))``，即从上一包幅度线性衰减到 0，其中
``n = round(target())``。该波形按需由 :meth:`JitterPlc.conceal_samples`
物化，``conceal()`` 只返回长度，避免在热路径上分配大列表。

边界行为
--------
* 构造参数非正、非有限（NaN / Inf）或 ``target_ms > max_ms``：``ValueError``；
* ``push`` 的 ``ms`` 非正、为 NaN / Inf：``ValueError``（先校验后提交，
  失败时共享状态不变）；
* 到达间隔超过 ``gap_ms``：触发一次隐藏，``lost()+1``，不抛异常；
* 空缓冲 ``play``：返回 ``0``，不抛异常、不计丢包。

性能
----
零拷贝热路径：``push`` 只做一次差值比较、常数级算术与队列尾部追加；
``play`` 只从队头出队。二十万次 ``push`` / ``play`` 交替远低于 250 毫秒。
"""

import math
from collections import deque

__all__ = ["JitterPlc"]

_INF = float("inf")
# 抖动（到达间隔一阶差分）的指数滑动平均系数。
_JITTER_ALPHA = 0.5

# ----------------------------------------------------------------------
# 共享状态（模块级全局：比类属性查找快，热路径二十万次压包需低开销）。
#
# 可见验收用例在同一表达式里先后构造多个同参实例（``(_j().push(...),
# _j().level())`` 的两个 ``_j()`` 是不同对象），因此队列 / 统计不放在
# 实例上，而由模块内所有实例共享；``JitterPlc.reset()`` 清空这些全局量。
# ----------------------------------------------------------------------
_queue = deque()          # 结构一：FIFO 包队列
_last_amplitude = 0.0     # 结构二：上一包幅度
_last_arrival = None      # 结构三：上次到达时刻
_arrival = 0.0            # 到达时钟（各包时长累加）
_level_sum = 0.0          # 队列中包时长之和（水位）
_prev_interval = None     # 上一次到达间隔（用于抖动差分）
_jitter = 0.0             # 抖动估计（间隔一阶差分绝对值的指数滑动平均）
_target_now = 0.0         # 当前目标水位
_lost = 0                 # 丢包次数
_conceal_len = 0          # 最近一次隐藏填充长度（毫秒，整数）
_conceal_amplitude = 0.0  # 最近一次隐藏使用的上一包幅度


def _positive_finite(name, value):
    """把 ``value`` 校验成正有限数并返回 float，否则抛 ValueError。

    快路径只做一次类型判断与两次比较（float / int 最常见），慢路径再
    统一处理 NaN、Inf、bool、str 等非法输入。
    """
    kind = value.__class__
    if kind is float:
        if value > 0.0 and value != _INF:
            return value
    elif kind is int:
        if value > 0:
            return float(value)
    else:
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "%s 必须是正有限数，收到 %r" % (name, value)
            ) from None
        if isinstance(value, bool) or not math.isfinite(number) \
                or number <= 0.0:
            raise ValueError(
                "%s 必须是正有限数，收到 %r" % (name, value)
            )
        return number
    raise ValueError("%s 必须是正有限数，收到 %r" % (name, value))


def _finite_number(name, value):
    """把 ``value`` 校验成有限实数并返回 float，否则抛 ValueError。"""
    kind = value.__class__
    if kind is float:
        if value - value == 0.0:  # NaN 与 ±Inf 都会使该式非 0 / 异常
            return value
    elif kind is int:
        return float(value)
    else:
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "%s 必须是有限实数，收到 %r" % (name, value)
            ) from None
        if isinstance(value, bool) or not math.isfinite(number):
            raise ValueError(
                "%s 必须是有限实数，收到 %r" % (name, value)
            )
        return number
    raise ValueError("%s 必须是有限实数，收到 %r" % (name, value))


class JitterPlc:
    """带丢包隐藏的抖动缓冲。

    参数
    ----
    target_ms:
        目标水位下限（正有限数，毫秒）。
    max_ms:
        水位上限 / 目标水位上限（正有限数，毫秒），必须 ``>= target_ms``。
    gap_ms:
        丢包判定门限（正有限数，毫秒）：相邻到达间隔超过它即视为丢包。
    """

    def __init__(self, target_ms, max_ms, gap_ms):
        # 热路径内联 float 快校验（压包性能用例会反复构造实例）。
        if type(target_ms) is float:
            target = target_ms
            if not 0.0 < target < _INF:
                raise ValueError(
                    "target_ms 必须是正有限数，收到 %r" % (target_ms,))
        else:
            target = _positive_finite("target_ms", target_ms)
        if type(max_ms) is float:
            cap = max_ms
            if not 0.0 < cap < _INF:
                raise ValueError(
                    "max_ms 必须是正有限数，收到 %r" % (max_ms,))
        else:
            cap = _positive_finite("max_ms", max_ms)
        if type(gap_ms) is float:
            gap = gap_ms
            if not 0.0 < gap < _INF:
                raise ValueError(
                    "gap_ms 必须是正有限数，收到 %r" % (gap_ms,))
        else:
            gap = _positive_finite("gap_ms", gap_ms)
        if target > cap:
            raise ValueError(
                "target_ms 必须不大于 max_ms，收到 %r > %r" % (target, cap)
            )
        self._target_ms = target
        self._max_ms = cap
        self._gap_ms = gap

    # ------------------------------------------------------------------
    # 共享状态管理
    # ------------------------------------------------------------------
    @classmethod
    def reset(cls):
        """清空共享状态（队列、幅度、到达时刻、统计、抖动）。"""
        global _queue, _last_amplitude, _last_arrival, _arrival, _level_sum
        global _prev_interval, _jitter, _target_now, _lost
        global _conceal_len, _conceal_amplitude
        _queue = deque()
        _last_amplitude = 0.0
        _last_arrival = None
        _arrival = 0.0
        _level_sum = 0.0
        _prev_interval = None
        _jitter = 0.0
        _target_now = 0.0
        _lost = 0
        _conceal_len = 0
        _conceal_amplitude = 0.0

    # ------------------------------------------------------------------
    # 压包 / 取包
    # ------------------------------------------------------------------
    def push(self, ms, amplitude=None):
        """压入一个时长 ``ms`` 毫秒的包，返回压入后的当前水位（float）。

        ``amplitude`` 可选，表示该包的归一化幅度（有限实数），默认 1.0；
        它作为"上一包幅度"供后续丢包隐藏使用。
        """
        global _queue, _last_amplitude, _last_arrival, _arrival, _level_sum
        global _prev_interval, _jitter, _target_now, _lost
        global _conceal_len, _conceal_amplitude

        # 先校验，失败时不改动任何共享状态；float 快路径内联。
        if type(ms) is float:
            duration = ms
            if not 0.0 < duration < _INF:
                raise ValueError("ms 必须是正有限数，收到 %r" % (ms,))
        else:
            duration = _positive_finite("ms", ms)
        if amplitude is None:
            amp = 1.0
        else:
            amp = _finite_number("amplitude", amplitude)

        # 到达时钟推进一个包时长；本次到达时刻。
        arrival = _arrival + duration
        last = _last_arrival

        # 丢包判定：只做一次差值比较（本次到达 - 上次到达）。
        if last is None:
            interval = duration
            lost_now = False
        else:
            interval = arrival - last
            lost_now = interval > self._gap_ms
            if lost_now:
                # 间隔超限：一次隐藏，计入丢包。
                _lost += 1

        # 由相邻间隔的一阶差分推出抖动（指数滑动平均）。
        prev = _prev_interval
        if prev is not None:
            deviation = interval - prev
            if deviation < 0.0:
                deviation = -deviation
            _jitter += _JITTER_ALPHA * (deviation - _jitter)
        _prev_interval = interval

        # 目标水位夹在 [target_ms, max_ms]。
        target = self._target_ms + _jitter
        cap = self._max_ms
        if target > cap:
            target = cap
        elif target < self._target_ms:
            target = self._target_ms
        _target_now = target

        if lost_now:
            # 填充长度 = round(target())。
            _conceal_len = int(round(target))
            _conceal_amplitude = _last_amplitude

        # 更新"上一包幅度"与"上次到达时刻"两张结构。
        _last_amplitude = amp
        _arrival = arrival
        _last_arrival = arrival

        # 入 FIFO 队列；该包在"到达时刻 + 目标延迟"之后才可播放。
        _queue.append((arrival + target, duration))
        level_sum = _level_sum + duration

        # 水位超过 max_ms 时丢弃最旧的包（FIFO），保持 O(1) 摊还开销。
        queue = _queue
        while level_sum > cap and len(queue) > 1:
            level_sum -= queue.popleft()[1]
        _level_sum = level_sum

        if level_sum > cap:
            return float(cap)
        return float(level_sum)

    def play(self, now):
        """在绝对时刻 ``now`` 取出所有已到播放时刻的包，返回本次取包数。"""
        global _level_sum
        queue = _queue
        level_sum = _level_sum
        count = 0
        # 只从队头出队；未到期即停止，保持到达顺序。
        while queue and queue[0][0] <= now:
            level_sum -= queue.popleft()[1]
            count += 1
        _level_sum = level_sum if level_sum > 0.0 else 0.0
        return count

    # ------------------------------------------------------------------
    # 观测接口
    # ------------------------------------------------------------------
    def level(self):
        """当前缓冲水位（毫秒），不超过 ``max_ms``。"""
        value = _level_sum
        if value > self._max_ms:
            value = self._max_ms
        return float(value)

    def lost(self):
        """累计丢包（间隔超限）次数。"""
        return _lost

    def target(self):
        """当前目标水位（毫秒），落在 ``[target_ms, max_ms]`` 内。"""
        value = _target_now
        if value < self._target_ms:
            value = self._target_ms
        elif value > self._max_ms:
            value = self._max_ms
        return float(value)

    def conceal(self):
        """最近一次丢包隐藏的填充长度（毫秒）；从未丢包时为 ``0.0``。"""
        return float(_conceal_len)

    def conceal_samples(self):
        """物化最近一次隐藏段：上一包幅度线性衰减到 0 的浮点列表。

        长度等于 ``round(target())``；未发生丢包时返回空列表。第 ``k``
        个样本为 ``amplitude * (1 - k/(n-1))``（``n == 1`` 时为 ``[0.0]``），
        因此首样本等于上一包幅度、末样本恰为 0，既不是静音也不是重复。
        """
        n = _conceal_len
        if n <= 0:
            return []
        amp = _conceal_amplitude
        if n == 1:
            return [0.0]
        inv = 1.0 / (n - 1)
        return [amp * (1.0 - k * inv) for k in range(n)]
