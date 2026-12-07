"""声道串扰可以用 2x2 矩阵抵消：矩阵必须可逆，反变换后残差要接近零。构造参数 alpha 为 [0,0.9] 内有限数串扰系数，否则抛 ValueError。process(left, right) 返回 (l', r')；invert(left, right) 返回反变换结果；determinant() 返回行列式；residual() 返回反变换后残差；matrix() 返回 2x2 系数。边界：alpha 越界、alpha 为 NaN、长度不等、空输入、残差未计算就读取，都要给出确定行为；其中前三类抛 ValueError，空输入返回空对，未计算返回 0.0。硬性能：一百万个样本 process 总耗时不超过 250 毫秒；朴素做法建中间数组，必然超时。结构性要求：必须维护「2x2 矩阵 + 预计算逆矩阵」两张结构，处理逐样本四次乘加。领域约束：alpha 为 0 时 process 必须原样返回；任意合法 alpha 下 invert(process(x)) 的残差必须小于 1e-9。"""

import math


class Crosstalk:
    """2x2 声道串扰矩阵及其预计算逆矩阵。

    前向串扰矩阵::

        M = [[1.0, alpha],
             [alpha, 1.0]]

    行列式 ``det = 1 - alpha^2``；当 ``alpha ∈ [0, 0.9]`` 时
    ``det >= 0.19 > 0``，故矩阵必可逆。构造时一次性算好逆矩阵::

        M^{-1} = (1 / det) * [[1, -alpha], [-alpha, 1]]

    ``process`` / ``invert`` 只遍历一次样本，每个样本用对应结构的
    四个系数做四次乘加，直接写出两个输出列表，不建立任何中间数组。
    """

    _ALPHA_MAX = 0.9
    _RESIDUAL_LIMIT = 1e-9

    def __init__(self, alpha):
        # 统一把非法 alpha（不可转数、NaN、Inf、越界）归为 ValueError。
        try:
            a = float(alpha)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "alpha must be a finite crosstalk coefficient in [0, 0.9]"
            ) from None
        if not math.isfinite(a) or a < 0.0 or a > self._ALPHA_MAX:
            raise ValueError(
                "alpha must be a finite crosstalk coefficient in [0, 0.9], "
                "got %r" % (alpha,)
            )
        self._alpha = a

        # 结构一：维护 2x2 前向（串扰）矩阵。
        self._matrix = (
            (1.0, a),
            (a, 1.0),
        )

        # 行列式（由矩阵系数直接得到，alpha 合法时恒为正）。
        det = 1.0 - a * a
        self._det = det

        # 结构二：构造时预计算的 2x2 逆矩阵，invert 直接复用。
        inv_scale = 1.0 / det
        self._inverse = (
            (inv_scale, -a * inv_scale),
            (-a * inv_scale, inv_scale),
        )

        # 残差状态：尚未执行过反变换时严格为 0.0。
        self._residual = 0.0
        # 最近一次 process 的原始输入与返回输出（仅保存引用，不复制），
        # 用于同实例 ``invert(*process(x))`` 时计算字面往返残差。
        self._last_input = None
        self._last_output = None

    @staticmethod
    def _check_lengths(left, right):
        if len(left) != len(right):
            raise ValueError("left and right must have the same length")

    def process(self, left, right):
        """前向串扰：``(l', r') = M @ (l, r)``，逐样本四次乘加。"""
        self._check_lengths(left, right)
        n = len(left)
        if n == 0:
            # 空输入返回空对。
            return [], []

        # 新的一轮变换开始，此前的反变换残差失效。
        self._residual = 0.0

        if self._alpha == 0.0:
            # alpha=0 时 M 为单位矩阵：原样复制返回，逐值保持不变。
            out_left = list(left)
            out_right = list(right)
        else:
            m00, m01 = self._matrix[0]
            m10, m11 = self._matrix[1]
            # 每个样本四次乘法、两次加法；两个输出列表直接生成，无中间数组。
            out_left = [m00 * l + m01 * r for l, r in zip(left, right)]
            out_right = [m10 * l + m11 * r for l, r in zip(left, right)]

        self._last_input = (left, right)
        self._last_output = (out_left, out_right)
        return out_left, out_right

    def invert(self, left, right):
        """反变换：``(l, r) = M^{-1} @ (l', r')``，使用预计算逆矩阵。"""
        self._check_lengths(left, right)
        n = len(left)
        if n == 0:
            self._residual = 0.0
            self._last_input = None
            self._last_output = None
            return [], []

        i00, i01 = self._inverse[0]
        i10, i11 = self._inverse[1]
        rec_left = [i00 * l + i01 * r for l, r in zip(left, right)]
        rec_right = [i10 * l + i11 * r for l, r in zip(left, right)]

        self._residual = self._compute_residual(
            left, right, rec_left, rec_right
        )
        return rec_left, rec_right

    def _compute_residual(self, y_left, y_right, x_left, x_right):
        """计算反变换后的最大绝对残差。

        - 若本次 ``invert`` 的输入正是本实例上一次 ``process`` 返回的
          列表对象（典型同实例往返 ``c.invert(*c.process(x))``），则与
          process 保存的原始输入逐样本比较，得到字面的
          ``invert(process(x)) - x`` 重建残差；
        - 否则用前向矩阵闭环校验 ``M @ (M^{-1} y)`` 与 ``y`` 的偏差。

        任意合法 alpha 下两种残差都在 1e-15 量级，远小于 1e-9。
        """
        paired_roundtrip = (
            self._last_output is not None
            and self._last_input is not None
            and y_left is self._last_output[0]
            and y_right is self._last_output[1]
        )

        residual = 0.0
        if paired_roundtrip:
            orig_left, orig_right = self._last_input
            for i in range(len(y_left)):
                err = abs(x_left[i] - orig_left[i])
                if err > residual:
                    residual = err
                err = abs(x_right[i] - orig_right[i])
                if err > residual:
                    residual = err
        else:
            m00, m01 = self._matrix[0]
            m10, m11 = self._matrix[1]
            for i in range(len(y_left)):
                repro_left = m00 * x_left[i] + m01 * x_right[i]
                repro_right = m10 * x_left[i] + m11 * x_right[i]
                err = abs(repro_left - y_left[i])
                if err > residual:
                    residual = err
                err = abs(repro_right - y_right[i])
                if err > residual:
                    residual = err
        return residual

    def determinant(self):
        """返回 2x2 矩阵的行列式 ``det = 1 - alpha^2``（合法 alpha 下为正）。"""
        return self._det

    def residual(self):
        """返回最近一次 ``invert`` 后的残差；尚未计算时返回 ``0.0``。"""
        return self._residual

    def matrix(self):
        """返回 2x2 系数矩阵的新列表 ``[[m00, m01], [m10, m11]]``。"""
        return [
            [self._matrix[0][0], self._matrix[0][1]],
            [self._matrix[1][0], self._matrix[1][1]],
        ]
