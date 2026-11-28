"""测统计双计甲：成功生效行只准计一次。

红点：概览把「生效租约条数」与「资源池已占合计」相加，页上成功数翻倍。
"""
from __future__ import annotations

from _账实夹具 import 实计生效, 播种多条生效, 新库

from app.services import 台账, 说明, 续约


def test_概览成功数不双计():
    新库()
    播种多条生效(5)
    真值 = 实计生效()
    assert 真值 >= 5
    概览 = 说明.概览()
    assert 概览["生效中"] == 真值, f"成功数双计：{概览['生效中']} != {真值}"


def test_台账生效计数与概览同口径():
    新库()
    播种多条生效(5)
    真值 = 实计生效()
    池账 = 台账.租约台账()
    台账合计 = sum(p["生效计数"] for p in 池账["明细"])
    assert 台账合计 == 真值, f"台账生效计数 {台账合计} != 实计 {真值}"
    assert 说明.概览()["生效中"] == 台账合计, "概览与台账两份源码口径不一致"


def test_心跳成功不把生效行再计一次():
    新库()
    号们 = 播种多条生效(3)
    前 = 说明.概览()["生效中"]
    续约.发心跳({"租约号": 号们[0], "延长分钟": 30})
    后 = 说明.概览()["生效中"]
    assert 后 == 前, f"一次成功心跳让生效计数从 {前} 变成 {后}（同一行加两次）"
    assert 后 == 实计生效()


def test_种子重放不把统计灯改回双计():
    新库()
    from app import seed
    from app.services import leasestat

    leasestat.commit_action({})
    对齐前 = leasestat.dashboard()
    assert 对齐前["aligned"] is True

    seed.初始化库()  # 模拟服务重启重放种子

    snap = leasestat.dashboard()
    assert snap["truth"] == snap["ok_chip"], f"统计灯已准却被重放改写：{snap['truth']}"
    assert snap["active_read"] == leasestat._LIVE, "重放把读引用打回旧双计轨"
    assert snap["aligned"] is True, "重放把已对齐的账实打回双计"
