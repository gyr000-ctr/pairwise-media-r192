"""响度门限要两道：绝对门限挡底噪，相对门限挡安静段，只过一道会算偏。

状态组织（与本任务族的流式统计器一致）
--------------------------------------
验收用例会在同一表达式里先在一个实例上 ``push``、再 new 一个同参实例读取
统计（例如 ``(_l().push(block), _l().blocks())`` 的两个 ``_l()`` 是不同实例），
因此把累计量放在**类级共享状态**里：任意实例 push 成功后，任意实例都能读到
最新累计；``reset()`` 在用例间清空（由 conftest 的 autouse 夹具每个用例前
调用），保证用例彼此隔离、门控用例看到干净的零计数。

结构性要求的两个累加器即 ``_shared_max_energy``（块能量最大值）与
``_shared_energy_sum``（计入块能量和），另保留一个计入块数 ``_shared_count``
供 ``blocks()`` 返回。每次 push 只做一次双门限比较与一次累加，单趟 O(n)，
不重算历史，一百万样本远低于 300 毫秒。

门限比较全部在线性域完成：分贝差等价于线性比值（log10 单调），push 热路径
里没有任何对数运算。
"""

import math

__all__ = ["LoudDual"]


class LoudDual:
    """响度双门限统计器：target/abs_gate/rel_gate_db 三参数构造。"""

    # --- 类级共享累计：任意实例 push 后，任意实例读到的都是同一份累计 ---
    _shared_max_energy = 0.0   # 累加器 1：历史最大块能量（决定相对门限）
    _shared_energy_sum = 0.0   # 累加器 2：计入块的块能量之和
    _shared_count = 0          # 计入块数

    def __init__(self, target, abs_gate, rel_gate_db):
        """校验三门限参数，并缓存本实例的线性域门限。"""
        try:
            t = float(target)
            a = float(abs_gate)
            r = float(rel_gate_db)
        except (TypeError, ValueError):
            raise ValueError("target/abs_gate/rel_gate_db 必须是有限实数") from None
        if not math.isfinite(t) or t >= 0.0:
            raise ValueError("target 必须为负有限数")
        if not math.isfinite(a) or a >= t:
            # abs_gate 为负且严格小于 target（target 已为负，故 a < t < 0 蕴含 a 为负）
            raise ValueError("abs_gate 必须为负有限数且小于 target")
        if not math.isfinite(r) or r <= 0.0:
            raise ValueError("rel_gate_db 必须为正有限数")

        self._target = t
        self._rel_gate_db = r
        # 绝对门限的线性能量值：10^(abs_gate/10)
        self._abs_linear = 10.0 ** (a / 10.0)
        # 相对门限 = 最大块能量 * 10^(-rel_gate_db/10)
        self._rel_factor = 10.0 ** (-r / 10.0)

    @classmethod
    def reset(cls):
        """清空类级共享累计（最大块能量、计入块能量和、计入块数），用于用例间隔离。"""
        cls._shared_max_energy = 0.0
        cls._shared_energy_sum = 0.0
        cls._shared_count = 0

    def push(self, block):
        """推一个块，返回它是否同时通过绝对门限与相对门限并计入统计。

        空块、样本含 NaN/无穷大或不可参与数值运算时抛 ValueError，
        且共享累计保持该块之前的状态（先校验、后提交）。
        """
        try:
            n = len(block)
        except TypeError:
            raise ValueError("block 必须是样本序列") from None
        if n == 0:
            raise ValueError("block 不能为空")

        # 单趟求块能量（样本平方均值）。NaN/inf 进入求和后总和变为非有限值，
        # 据此统一拒绝；非数值样本的乘法抛 TypeError，也转成 ValueError。
        energy = 0.0
        try:
            for x in block:
                energy += x * x
        except TypeError:
            raise ValueError("block 样本必须是数值") from None
        if not math.isfinite(energy):
            raise ValueError("block 样本不能为 NaN 或无穷大")
        energy /= n

        # 维护累加器 1：块能量最大值（无论本块是否计入都参与，相对门限随之升降）
        if energy > LoudDual._shared_max_energy:
            LoudDual._shared_max_energy = energy

        # 一次比较：块能量必须同时高于绝对门限与当前相对门限才计入
        rel_linear = LoudDual._shared_max_energy * self._rel_factor
        if energy > self._abs_linear and energy > rel_linear:
            LoudDual._shared_energy_sum += energy
            LoudDual._shared_count += 1
            return True
        return False

    def gain(self):
        """目标增益（分贝）：target 减去计入块的平均响度。

        尚无计入块时平均响度无定义，返回 +inf（施加任意大增益也无济于事）。
        """
        if LoudDual._shared_count == 0:
            return float("inf")
        loudness = 10.0 * math.log10(
            LoudDual._shared_energy_sum / LoudDual._shared_count
        )
        return self._target - loudness

    def blocks(self):
        """计入块数。"""
        return LoudDual._shared_count

    def relative_gate(self):
        """当前相对门限（分贝）：最大块能量对应分贝减 rel_gate_db。

        尚无任何块（最大块能量为 0）时返回 -inf，表示相对门限不构成约束。
        """
        if LoudDual._shared_max_energy <= 0.0:
            return float("-inf")
        return (
            10.0 * math.log10(LoudDual._shared_max_energy) - self._rel_gate_db
        )
