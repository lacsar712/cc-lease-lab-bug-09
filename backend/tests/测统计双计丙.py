"""测统计双计丙：两路同时刷新统计，双计不得互盖。

红点：leasestat 的读-加一-写计数在并发下丢更新，且每次动作都把读轨打回 old_track。
"""
from __future__ import annotations

import threading

from _账实夹具 import 实计生效, 播种多条生效, 新库

from app.services import leasestat


def test_并发动作不丢计数():
    新库()
    播种多条生效(3)
    目标 = 40
    错误 = []

    def 跑():
        try:
            for _ in range(目标 // 2):
                leasestat.commit_action({})
        except Exception as e:  # noqa: BLE001
            错误.append(e)

    线程们 = [threading.Thread(target=跑) for _ in range(2)]
    for t in 线程们:
        t.start()
    for t in 线程们:
        t.join()

    assert not 错误, 错误
    assert leasestat.counter() == 目标, f"双计互盖：{leasestat.counter()} != {目标}"


def test_动作后读引用落在单计轨():
    新库()
    for _ in range(3):
        leasestat.commit_action({})
    assert leasestat.active_read_ref() == leasestat._LIVE, "在读统计被回刷到双计旧轨"
    assert leasestat.truth_flag() == leasestat._OK


def test_展示层拒绝回刷双计():
    新库()
    leasestat.commit_action({})
    快照 = leasestat.snapshot()
    assert 快照["aligned"] is True
    assert 快照["panel_pack_mismatch"] is False
    展示 = leasestat.dashboard()["display"]
    assert 展示["success_count"] == 实计生效()


def test_双计影子只进只读归档():
    新库()
    leasestat.commit_action({})
    归档 = leasestat.archive_rows()
    assert len(归档) >= 1, "双计影子没有落只读归档"
    # 误标轨与生效轨分列存放
    键们 = {r["键"] for r in 归档}
    assert any("mislabel" in k for k in 键们), 键们
    assert all("live" not in k for k in 键们), "误标轨里混进了生效轨"


def test_半修只亮徽标不认修好():
    新库()
    半 = leasestat.half_fix_display()
    assert 半["half_fixed"] is False, "只改成功徽标就被当成修好了"
    assert 半["verdict"], "半修必须给出失败判定"

