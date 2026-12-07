"""频率重采样不能插值了事：每个目标频带的能量必须从对应源区间求和得来。构造参数 src_bins 与 dst_bins 为不小于 2 的整数，否则抛 ValueError。map_freq(f) 返回映射后归一化频率；warp(mag) 返回长度 dst_bins 的重采样幅度；identity() 返回是否恒等；energy_ratio() 返回重采样前后能量比。边界：bins 小于 2、mag 长度不符、分量为负、f 越界、f 为 NaN，都要给出确定行为；全部抛 ValueError。硬性能：五十万次 warp（bins=64）总耗时不超过 300 毫秒；朴素做法每次重算区间边界，必然超时。结构性要求：必须维护「目标 bin→源区间」边界表，warp 只做一次区间求和。领域约束：每个目标 bin 必须等于其源区间内各 bin 能量和的平方根，恒等映射下 energy_ratio 必须为 1。"""


class SpectrumBank:
    """频率重采样不能插值了事：每个目标频带的能量必须从对应源区间求和得来。构造参数 src_bins 与 dst_bins 为不小于 2 的整数，否则抛 ValueError。map_freq(f) 返回映射后归一化频率；warp(mag) 返回长度 dst_bins 的重采样幅度；identity() 返回是否恒等；energy_ratio() 返回重采样前后能量比。边界：bins 小于 2、mag 长度不符、分量为负、f 越界、f 为 NaN，都要给出确定行为；全部抛 ValueError。硬性能：五十万次 warp（bins=64）总耗时不超过 300 毫秒；朴素做法每次重算区间边界，必然超时。结构性要求：必须维护「目标 bin→源区间」边界表，warp 只做一次区间求和。领域约束：每个目标 bin 必须等于其源区间内各 bin 能量和的平方根，恒等映射下 energy_ratio 必须为 1。"""

    def __init__(self, src_bins, dst_bins):
        """构造"""
        raise NotImplementedError

    def map_freq(self, f):
        """频率映射"""
        raise NotImplementedError

    def warp(self, mag):
        """区间重采样"""
        raise NotImplementedError

    def identity(self):
        """是否恒等"""
        raise NotImplementedError

    def energy_ratio(self):
        """能量比"""
        raise NotImplementedError
