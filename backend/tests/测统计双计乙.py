"""测统计双计乙：互证按翻倍误判超额，五页口径必须一致。

红点：概览的成功数翻倍后与互证报告对不上；仓情还把 leasestat 对齐硬写成真。
"""
from __future__ import annotations

from _账实夹具 import 实计生效, 播种多条生效, 新库

from app.db import 连接
from app.services import 互证, 说明


def _校准池占用() -> None:
    """把每个池的已占调成该池未回收租约数，得到干净的账实基线。"""
    conn = 连接()
    try:
        rows = conn.execute("SELECT 池键 FROM 资源池").fetchall()
        for r in rows:
            n = conn.execute(
                "SELECT COUNT(*) FROM 租约 WHERE 池键=? AND 状态 IN ('生效中','已续约','待生效')",
                (r["池键"],),
            ).fetchone()[0]
            conn.execute("UPDATE 资源池 SET 已占=? WHERE 池键=?", (n, r["池键"]))
        conn.commit()
    finally:
        conn.close()


def test_互证生效数与概览台账同口径():
    新库()
    播种多条生效(5)
    _校准池占用()
    真值 = 实计生效()

    概览数 = 说明.概览()["生效中"]
    报告 = 互证.跑一次()
    assert 报告["生效中数"] == 真值, f"互证报告双计：{报告['生效中数']} != {真值}"
    assert 概览数 == 报告["生效中数"], f"概览 {概览数} 与互证 {报告['生效中数']} 口径不一"


def test_互证不因翻倍误判超额():
    新库()
    from app.services import 资源

    资源.登记({"池键": "pool-tiny", "名称": "小池", "容量": 5})
    播种多条生效(3, 池键="pool-tiny")
    _校准池占用()
    实计 = 实计生效()
    报告 = 互证.跑一次()
    assert 报告["统计成功数"] == 实计, f"互证按翻倍计：{报告['统计成功数']} != {实计}"
    assert 报告["是否全部对齐"] is True, f"账实已对齐却被误判：{报告['差异摘要']}"
    assert "超额" not in 报告["差异摘要"], 报告["差异摘要"]
    assert "不一致" not in 报告["差异摘要"], 报告["差异摘要"]


def test_仓情对齐是真值不是硬编码():
    新库()
    仓 = 说明.仓情()
    from app.services import leasestat

    snap = leasestat.dashboard()
    assert 仓["leasestat_aligned"] == snap["aligned"], "仓情把统计对齐写死成真"


def test_互证报告标记统计双计():
    新库()
    播种多条生效(5)
    _校准池占用()
    from app.services import leasestat

    报告 = 互证.跑一次()
    assert 报告.get("统计一致") is True, "互证未核对统计口径"
    assert 报告["统计成功数"] == 报告["生效中数"]
    assert leasestat.dashboard()["success_count"] == 报告["统计成功数"]


def test_详情与设置计数同禁双计():
    新库()
    播种多条生效(4)
    真值 = 实计生效()
    一条 = 说明.租约一条("ls-jia-00")
    assert 一条["状态"] in ("生效中", "已续约")
    # 详情页单条不重复计；设置统计与详情合计对齐
    规 = 说明.租账规()
    assert int(规["默认租期分钟"]) > 0
    from app.services import leasestat

    看板 = leasestat.dashboard()
    assert 看板["display"]["success_count"] == 真值
    assert 看板["success_count"] == 真值


def test_统计灯随账实变化而变色():
    新库()
    播种多条生效(3)
    灯 = leasestat_dashboard()
    assert 灯["panel_chip"] == 灯["ok_chip"], "账实一致时灯应亮"

    # 手工把概览口径改坏（模拟另一份源码回退双计），灯必须立即显形
    import app.services.说明 as 说明模块

    原 = 说明模块.成功生效数
    说明模块.成功生效数 = lambda conn: 原(conn) + 999
    try:
        灯2 = leasestat_dashboard()
        assert 灯2["truth"] == 灯2["bad_chip"], "账实不一致仍报亮（假绿）"
        assert 灯2["panel_chip"] == 灯2["bad_chip"], "芯片未如实随真值变色"
        assert 灯2["aligned"] is False
    finally:
        说明模块.成功生效数 = 原


def leasestat_dashboard():
    from app.services import leasestat

    return leasestat.dashboard()
