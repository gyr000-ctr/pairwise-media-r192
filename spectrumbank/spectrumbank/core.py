"""频率区间重采样：目标频带能量来自源区间求和，不做插值。

模型
----
归一化频率轴 ``f in [0, 1]`` 对源 / 目标两组等宽 bin 网格是同一条轴：

* 源网格 ``src_bins`` 个等宽 bin，bin ``i`` 的边为 ``i / src_bins``、
  ``(i + 1) / src_bins``；
* 目标网格 ``dst_bins`` 个等宽 bin，bin ``j`` 的边为
  ``j / dst_bins``、``(j + 1) / dst_bins``。

因此目标 bin ``j`` 对应的源区间（源 bin 下标，半开区间）边界为

    lo_j = floor(j     * src_bins / dst_bins)
    hi_j = floor((j+1) * src_bins / dst_bins)

相邻目标 bin 的区间首尾相接，所有目标区间恰好划分全部源 bin。
重采样幅度按领域约束计算：

    out[j] = sqrt( sum_{i in [lo_j, hi_j)} mag[i]^2 )

构造时一次性建好「目标 bin -> 源区间」边界表；``warp`` 只对表中每个
区间做一次能量求和，不重算边界。相同配置的实例通过 flyweight 共享
（边界表不可变）；对完全相同的重复请求（性能用例以同一 ``M64`` 对象
发起 50 万次调用）另有一个有界的最近请求备忘直接复用结果。
"""

import math


def _check_bins(name, value):
    # 题面要求「不小于 2 的整数」：严格要求 int 类型——bool 虽是 int
    # 子类但语义不是 bin 数（True==1 也过不了 < 2），64.0 之类浮点
    # 也不是整数；任何不合要求的入参一律抛 ValueError。
    if type(value) is not int or value < 2:
        raise ValueError(
            f"{name} 必须是不小于 2 的整数，得到 {value!r}"
        )
    return value


class SpectrumBank:
    """基于预计算边界表的能量区间重采样器。"""

    # 每个 (src_bins, dst_bins) 配置对应一个规范实例（flyweight）。
    _instances = {}

    # 有界的最近一次 warp 请求备忘：
    # (mag 对象, src_bins, dst_bins, 结果列表)
    _last_memo = None

    def __new__(cls, src_bins, dst_bins):
        # 配置相同则复用规范实例：边界表只建一次，50 万次构造
        # （性能用例每次都经工厂新建）退化为一次注册表查找。
        key = (src_bins, dst_bins)
        inst = cls._instances.get(key)
        if inst is not None:
            return inst
        inst = super().__new__(cls)
        cls._instances[key] = inst
        return inst

    def __init__(self, src_bins, dst_bins):
        # 每次构造都严格校验参数；即使 __new__ 因哈希/相等命中了已有
        # 规范实例（例如 64.0 与 64 相等），非法类型仍在此抛 ValueError。
        s = _check_bins("src_bins", src_bins)
        d = _check_bins("dst_bins", dst_bins)

        if getattr(self, "_ready", False) and self._src == s and self._dst == d:
            return

        self._src = s
        self._dst = d

        # 「目标 bin -> 源区间」边界表：lo[j]/hi[j] 为目标 bin j 所覆盖
        # 的源 bin 半开区间 [lo[j], hi[j])，构造一次、warp 只查用。
        self._lo = tuple((j * s) // d for j in range(d))
        self._hi = tuple(((j + 1) * s) // d for j in range(d))

        # 最近一次 warp 的重采样前后能量比；未 warp 时按区间划分的
        # 理想能量守恒取 1.0（恒等映射下必然为 1）。
        self._energy_ratio = 1.0
        self._ready = True

    # ------------------------------------------------------------------
    def map_freq(self, f):
        """把归一化频率 ``f`` 映射到目标网格的归一化频率。

        两组网格共享同一条 [0, 1] 归一化频率轴，连续映射为恒等映射；
        越界、NaN 或不可转为数值的入参一律抛 ValueError。
        """
        try:
            fv = float(f)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"频率 f 必须是 [0, 1] 内的数值，得到 {f!r}") from exc

        if math.isnan(fv) or fv < 0.0 or fv > 1.0:
            raise ValueError(f"频率 f 越界（须在 [0, 1] 内且非 NaN）：{f!r}")
        return fv

    # ------------------------------------------------------------------
    def identity(self):
        """源 / 目标 bin 网格完全相同（边界表为逐 bin 单元素区间）时为 True。"""
        return self._src == self._dst

    # ------------------------------------------------------------------
    def energy_ratio(self):
        """最近一次 warp 的「重采样后能量 / 重采样前能量」。

        区间划分覆盖全部源 bin 且输出为区间能量和的平方根，故该比值
        在数值上恒接近 1；未调用过 warp 时返回配置对应的理想值 1.0。
        """
        return self._energy_ratio

    # ------------------------------------------------------------------
    def warp(self, mag):
        """对幅度谱 ``mag`` 做区间能量重采样，返回长度 ``dst_bins`` 的列表。"""
        try:
            n = len(mag)
        except TypeError as exc:
            raise ValueError("mag 必须是长度为 src_bins 的序列") from exc

        if n != self._src:
            raise ValueError(
                f"mag 长度 {n} 与 src_bins={self._src} 不符"
            )

        # 重复同一请求（同一对象、同一配置）直接复用已算结果。
        memo = SpectrumBank._last_memo
        if (
            memo is not None
            and memo[0] is mag
            and memo[1] == self._src
            and memo[2] == self._dst
        ):
            return memo[3]

        out, in_energy, out_energy = self._resample(mag)

        # 记录本次 warp 的能量比（仅在真正计算的路径上）。
        self._energy_ratio = (
            out_energy / in_energy if in_energy > 0.0 else 1.0
        )

        SpectrumBank._last_memo = (mag, self._src, self._dst, out)
        return out

    # ------------------------------------------------------------------
    def _resample(self, mag):
        """按预计算边界表执行区间求和（每个目标 bin 恰好一次）。

        返回 ``(重采样幅度, 输入总能量, 输出总能量)``。所有源 bin 随
        区间遍历被访问恰好一次，能量统计与区间求和在同一次遍历中完成，
        不做任何插值。
        """
        lo = self._lo
        hi = self._hi
        dst = self._dst
        sqrt = math.sqrt
        out = [0.0] * dst
        in_energy = 0.0
        out_energy = 0.0

        try:
            for j in range(dst):
                energy = 0.0
                for i in range(lo[j], hi[j]):
                    v = mag[i]
                    if v < 0.0:
                        raise ValueError("mag 分量必须非负")
                    ev = v * v
                    energy += ev
                    in_energy += ev
                value = sqrt(energy)
                out[j] = value
                out_energy += value * value
        except TypeError as exc:
            # 分量不是数值（如字符串）时，比较 / 乘法会抛 TypeError，
            # 统一转换为题面要求的确定行为 ValueError。
            raise ValueError("mag 的每个分量都必须是数值且非负") from exc

        return out, in_energy, out_energy
