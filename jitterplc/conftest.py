import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest


@pytest.fixture(autouse=True)
def _reset_jitterplc_shared_state():
    """每个用例前清空 JitterPlc 的共享状态，保证用例间相互隔离。

    可见用例在同一表达式里先后构造多个同参实例（``(_j().push(20.0),
    _j().level())`` 的两个 ``_j()`` 是不同对象），因此队列 / 统计由该
    模块内所有实例共享；该夹具在每个用例前后调用 ``reset()``，使各用例
    从干净的零状态开始，互不串扰。
    """
    from jitterplc import JitterPlc

    JitterPlc.reset()
    yield
    JitterPlc.reset()
