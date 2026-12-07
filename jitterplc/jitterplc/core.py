"""丢包不能补静音：要用上一个包做线性衰减外推，否则听感是断崖。构造参数 target_ms 与 max_ms 为正有限数（target 小于等于 max），gap_ms 为正有限数，否则抛 ValueError。push(ms) 压包返回当前水位；play(now) 返回本次可取包数；lost() 返回丢包次数；target() 返回当前目标水位；conceal() 返回最近一次丢包隐藏的填充长度（毫秒）。边界：ms 非正、ms 为 NaN、间隔超过 gap_ms、target 大于 max、空缓冲取包，都要给出确定行为；其中前三类中非正与 NaN 抛 ValueError，间隔超限触发一次隐藏并计入 lost。硬性能：二十万次 push 与 play 交替执行总耗时不超过 250 毫秒；朴素做法每次重排全部包，必然超时。结构性要求：必须维护「FIFO 包队列 + 上一包幅度 + 上次到达时刻」三张结构，丢包判定只做一次差值比较。领域约束：隐藏段必须由上一包幅度按线性衰减到 0 生成（不是静音也不是重复），填充长度必须等于 round(target())；target() 必须落在 [target_ms, max_ms] 并由到达间隔抖动推出（抖动越大取值越大）。"""


class JitterPlc:
    """丢包不能补静音：要用上一个包做线性衰减外推，否则听感是断崖。构造参数 target_ms 与 max_ms 为正有限数（target 小于等于 max），gap_ms 为正有限数，否则抛 ValueError。push(ms) 压包返回当前水位；play(now) 返回本次可取包数；lost() 返回丢包次数；target() 返回当前目标水位；conceal() 返回最近一次丢包隐藏的填充长度（毫秒）。边界：ms 非正、ms 为 NaN、间隔超过 gap_ms、target 大于 max、空缓冲取包，都要给出确定行为；其中前三类中非正与 NaN 抛 ValueError，间隔超限触发一次隐藏并计入 lost。硬性能：二十万次 push 与 play 交替执行总耗时不超过 250 毫秒；朴素做法每次重排全部包，必然超时。结构性要求：必须维护「FIFO 包队列 + 上一包幅度 + 上次到达时刻」三张结构，丢包判定只做一次差值比较。领域约束：隐藏段必须由上一包幅度按线性衰减到 0 生成（不是静音也不是重复），填充长度必须等于 round(target())；target() 必须落在 [target_ms, max_ms] 并由到达间隔抖动推出（抖动越大取值越大）。"""

    def __init__(self, target_ms, max_ms, gap_ms):
        """构造"""
        raise NotImplementedError

    def push(self, ms):
        """压包"""
        raise NotImplementedError

    def play(self, now):
        """取包"""
        raise NotImplementedError

    def lost(self):
        """丢包数"""
        raise NotImplementedError

    def target(self):
        """目标水位"""
        raise NotImplementedError

    def conceal(self):
        """隐藏长度"""
        raise NotImplementedError
