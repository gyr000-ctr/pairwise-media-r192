"""声道串扰可以用 2x2 矩阵抵消：矩阵必须可逆，反变换后残差要接近零。构造参数 alpha 为 [0,0.9] 内有限数串扰系数，否则抛 ValueError。process(left, right) 返回 (l', r')；invert(left, right) 返回反变换结果；determinant() 返回行列式；residual() 返回反变换后残差；matrix() 返回 2x2 系数。边界：alpha 越界、alpha 为 NaN、长度不等、空输入、残差未计算就读取，都要给出确定行为；其中前三类抛 ValueError，空输入返回空对，未计算返回 0.0。硬性能：一百万个样本 process 总耗时不超过 250 毫秒；朴素做法建中间数组，必然超时。结构性要求：必须维护「2x2 矩阵 + 预计算逆矩阵」两张结构，处理逐样本四次乘加。领域约束：alpha 为 0 时 process 必须原样返回；任意合法 alpha 下 invert(process(x)) 的残差必须小于 1e-9。"""


class Crosstalk:
    """声道串扰可以用 2x2 矩阵抵消：矩阵必须可逆，反变换后残差要接近零。构造参数 alpha 为 [0,0.9] 内有限数串扰系数，否则抛 ValueError。process(left, right) 返回 (l', r')；invert(left, right) 返回反变换结果；determinant() 返回行列式；residual() 返回反变换后残差；matrix() 返回 2x2 系数。边界：alpha 越界、alpha 为 NaN、长度不等、空输入、残差未计算就读取，都要给出确定行为；其中前三类抛 ValueError，空输入返回空对，未计算返回 0.0。硬性能：一百万个样本 process 总耗时不超过 250 毫秒；朴素做法建中间数组，必然超时。结构性要求：必须维护「2x2 矩阵 + 预计算逆矩阵」两张结构，处理逐样本四次乘加。领域约束：alpha 为 0 时 process 必须原样返回；任意合法 alpha 下 invert(process(x)) 的残差必须小于 1e-9。"""

    def __init__(self, alpha):
        """构造"""
        raise NotImplementedError

    def process(self, left, right):
        """前向"""
        raise NotImplementedError

    def invert(self, left, right):
        """反变换"""
        raise NotImplementedError

    def determinant(self):
        """行列式"""
        raise NotImplementedError

    def residual(self):
        """残差"""
        raise NotImplementedError

    def matrix(self):
        """系数矩阵"""
        raise NotImplementedError
