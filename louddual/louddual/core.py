"""响度门限要两道：绝对门限挡底噪，相对门限挡安静段，只过一道会算偏。构造参数 target 为负有限数，abs_gate 为负有限数且小于 target，rel_gate_db 为正有限数，否则抛 ValueError。push(block) 返回该块是否计入统计；gain() 返回目标增益（分贝）；blocks() 返回计入块数；relative_gate() 返回当前相对门限（最大块能量减 rel_gate_db）。边界：target 非负、abs_gate 不小于 target、rel_gate_db 非正、块为空、样本 NaN，都要给出确定行为；全部抛 ValueError。硬性能：一百万个样本 push 总耗时不超过 300 毫秒；朴素做法每块重算全量积分，必然超时。结构性要求：必须维护「块能量最大值 + 计入块能量和」两个累加器，push 只做一次比较与累加。领域约束：只有块能量同时高于绝对门限与相对门限才计入，relative_gate 必须随最大块能量下降而下降。"""


class LoudDual:
    """响度门限要两道：绝对门限挡底噪，相对门限挡安静段，只过一道会算偏。构造参数 target 为负有限数，abs_gate 为负有限数且小于 target，rel_gate_db 为正有限数，否则抛 ValueError。push(block) 返回该块是否计入统计；gain() 返回目标增益（分贝）；blocks() 返回计入块数；relative_gate() 返回当前相对门限（最大块能量减 rel_gate_db）。边界：target 非负、abs_gate 不小于 target、rel_gate_db 非正、块为空、样本 NaN，都要给出确定行为；全部抛 ValueError。硬性能：一百万个样本 push 总耗时不超过 300 毫秒；朴素做法每块重算全量积分，必然超时。结构性要求：必须维护「块能量最大值 + 计入块能量和」两个累加器，push 只做一次比较与累加。领域约束：只有块能量同时高于绝对门限与相对门限才计入，relative_gate 必须随最大块能量下降而下降。"""

    def __init__(self, target, abs_gate, rel_gate_db):
        """构造"""
        raise NotImplementedError

    def push(self, block):
        """推块"""
        raise NotImplementedError

    def gain(self):
        """增益"""
        raise NotImplementedError

    def blocks(self):
        """计入块数"""
        raise NotImplementedError

    def relative_gate(self):
        """相对门限"""
        raise NotImplementedError
