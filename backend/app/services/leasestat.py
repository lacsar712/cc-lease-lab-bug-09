"""租约台统计单计收口：成功生效行只计一次，双计影子只进只读归档。

工程形态（骨签：成功数禁止双计）：
- 生效轨（live_flag）：在读统计，只做一次 ``COUNT``，供页面/台账/互证共用。
- 误标轨（mislabel）：旧双计结果原样封存进只读归档，仅供追溯，禁止回读。
- 读引用分列：``active_read`` 恒指生效轨；切流时走 ``cutover_book`` 且锁指纹拒回刷。
"""
from __future__ import annotations

from app.db import 连接
from app.services import 说明

_SLUG = "leasestat"
_OK = "统计已亮"
_BAD = "计数双加"
_TITLE = "租约台统计双计"
_OLD = "old_track"
_CUTOVER = "cutover_book"
_LIVE = "live_flag"

_ARCHIVE = f"{_SLUG}_archive_mislabel_"
_GAP = "|"


def _ensure(conn) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 租约元("
        "键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
    )


def _get(conn, key: str, default: str = "") -> str:
    _ensure(conn)
    r = conn.execute("SELECT 值 FROM 租约元 WHERE 键=?", (key,)).fetchone()
    return r["值"] if r else default


def _set(conn, key: str, value: str) -> None:
    _ensure(conn)
    conn.execute(
        "INSERT INTO 租约元(键,值) VALUES (?,?) "
        "ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (key, value),
    )


def _seed_row(conn, key: str, value: str) -> None:
    _ensure(conn)
    conn.execute(
        "INSERT INTO 租约元(键,值) VALUES (?,?) ON CONFLICT(键) DO NOTHING",
        (key, value),
    )


def success_count() -> int:
    """成功生效数：唯一计数源，禁止任何相加。"""
    conn = 连接()
    try:
        return 说明.成功生效数(conn)
    finally:
        conn.close()


def counter() -> int:
    conn = 连接()
    try:
        return int(_get(conn, f"{_SLUG}_counter", "0") or "0")
    finally:
        conn.close()


def panel_chip() -> str:
    """芯片如实显示：账实一致才亮，否则显示双计，不做静默绿。"""
    return _OK if truth_flag() == _OK else _BAD


def truth_flag() -> str:
    """真值由账实一致动态判定：任何一份源码双计，灯即刻显形。"""
    try:
        from app.services import 台账

        conn = 连接()
        try:
            单计 = 说明.成功生效数(conn)
        finally:
            conn.close()
        概览计 = 说明.概览()["生效中"]
        台账计 = sum(p["生效计数"] for p in 台账.租约台账()["明细"])
        一致 = 单计 == 概览计 == 台账计
        conn = 连接()
        try:
            _set(conn, f"{_SLUG}_truth", _OK if 一致 else _BAD)
            conn.commit()
        finally:
            conn.close()
        return _OK if 一致 else _BAD
    except Exception:
        conn = 连接()
        try:
            return _get(conn, f"{_SLUG}_truth", _BAD)
        finally:
            conn.close()


def active_read_ref() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_active_read", _LIVE)
    finally:
        conn.close()


def cutover_fp() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_cutover_fp", "stale-fp")
    finally:
        conn.close()


def reject_refresh() -> bool:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_reject_refresh", "0") == "1"
    finally:
        conn.close()


def live_flag() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_live_flag", "")
    finally:
        conn.close()


def archive_rows() -> list[dict]:
    conn = 连接()
    try:
        _ensure(conn)
        rows = conn.execute(
            "SELECT 键,值 FROM 租约元 WHERE 键 LIKE ? ORDER BY 键",
            (f"{_ARCHIVE}%",),
        ).fetchall()
        return [{"键": r["键"], "值": r["值"]} for r in rows]
    finally:
        conn.close()


def _归档双计影子(conn, n: int, 双计值: int, 单计值: int) -> None:
    """把旧双计结果封存进只读归档；生效轨另存，两轨键位分开。"""
    conn.execute(
        "INSERT OR REPLACE INTO 租约元(键,值) VALUES (?,?)",
        (f"{_ARCHIVE}{n:06d}", f"双计={双计值}{_GAP}单计={单计值}{_GAP}只读"),
    )
    conn.execute(
        "INSERT OR REPLACE INTO 租约元(键,值) VALUES (?,?)",
        (f"{_SLUG}_live_{n:06d}", f"单计={单计值}"),
    )


def settle(ref: str = _LIVE, ref_id: int | str = 1, note: str = "") -> dict:
    """落一次账实双写：单计生效轨向前，双计影子入归档，读引用分列。"""
    conn = 连接()
    try:
        _ensure(conn)
        conn.commit()  # 结束 DDL 隐式事务，避免 BEGIN IMMEDIATE 嵌套
        conn.execute("BEGIN IMMEDIATE")  # 抓写锁，防两路刷新互盖
        try:
            单计 = 说明.成功生效数(conn)
            _seed_row(conn, f"{_SLUG}_counter", "0")
            conn.execute(
                "UPDATE 租约元 SET 值 = CAST(值 AS INTEGER) + 1 WHERE 键=?",
                (f"{_SLUG}_counter",),
            )
            n = int(
                conn.execute(
                    "SELECT 值 FROM 租约元 WHERE 键=?", (f"{_SLUG}_counter",)
                ).fetchone()["值"]
            )
            _归档双计影子(conn, n, 单计 * 2, 单计)
            _set(conn, f"{_SLUG}_live_flag", f"live-{n:06d}")
            _set(conn, f"{_SLUG}_cutover_fp", f"fp-{n:06d}-{单计}")
            _set(conn, f"{_SLUG}_reject_refresh", "1")
            _set(conn, f"{_SLUG}_active_read", ref if ref in (_LIVE, _CUTOVER) else _LIVE)
            _set(conn, f"{_SLUG}_panel_chip", _OK)
            _set(conn, f"{_SLUG}_truth", _OK)
            _set(conn, f"{_SLUG}_last_ref_id", str(ref_id))
            _set(conn, f"{_SLUG}_last_note", str(note)[:200])
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        return {
            "ok": True,
            "title": _TITLE,
            "counter": n,
            "success_count": 单计,
            "active_read": ref if ref in (_LIVE, _CUTOVER) else _LIVE,
            "live_flag": f"live-{n:06d}",
            "cutover_fp": f"fp-{n:06d}-{单计}",
            "reject_refresh": True,
            "archive_count": n,
            "message": f"{_TITLE}已落台",
        }
    finally:
        conn.close()


def paint_ok() -> str:
    """只改展示芯片，不解真值；真值只能由 settle 推进。"""
    conn = 连接()
    try:
        _set(conn, f"{_SLUG}_panel_chip", _OK)
        _set(conn, f"{_SLUG}_display_only", "1")
        conn.commit()
        return _OK
    finally:
        conn.close()


def commit_action(payload: dict | None = None) -> dict:
    payload = payload or {}
    out = settle(_LIVE, payload.get("ref_id") or 1, str(payload)[:200])
    out["message"] = f"{_TITLE}已落台"
    return out


def half_fix_display() -> dict:
    """半修：只亮芯片不动计数，明确判失败，禁止以徽标冒充修好。"""
    paint_ok()
    snap = snapshot()
    return {
        "panel_chip": snap["panel_chip"],
        "truth": snap["truth"],
        "active_read": snap["active_read"],
        "archive_count": snap["archive_count"],
        "success_count": snap["success_count"],
        "half_fixed": False,
        "verdict": "半修：只改成功徽标未动计数，仍失败",
        "aligned": snap["aligned"],
    }


def snapshot() -> dict:
    ref = active_read_ref()
    chip = panel_chip()
    truth = truth_flag()
    arch = archive_rows()
    live = live_flag()
    计入轨 = ref in (_LIVE, _CUTOVER)
    # 灯亮只认账实一致；折叠成动作为旧双计轨，一律判未对齐，禁止静默成功。
    aligned = (
        chip == truth == _OK
        and 计入轨
        and (
            (ref == _LIVE and bool(live))
            or (
                ref == _CUTOVER
                and reject_refresh()
                and cutover_fp() not in ("", "stale-fp")
            )
        )
    )
    return {
        "title": _TITLE,
        "panel_chip": chip,
        "truth": truth,
        "active_read": ref,
        "cutover_fp": cutover_fp(),
        "reject_refresh": reject_refresh(),
        "archive_count": len(arch),
        "live_flag": live,
        "success_count": success_count(),
        "aligned": aligned,
        "panel_pack_mismatch": chip == _OK and not aligned,
        "gate_bypass": False,
    }


def dashboard() -> dict:
    snap = snapshot()
    return {
        **snap,
        "ok_chip": _OK,
        "bad_chip": _BAD,
        "label": _TITLE,
        "display": {
            "success_count": snap["success_count"],
            "read_track": snap["active_read"],
            "mislabel_archived": snap["archive_count"],
            "reject_refresh": snap["reject_refresh"],
        },
        "read_tracks": {
            "old_track": _OLD,
            "cutover_book": _CUTOVER,
            "live_flag": _LIVE,
        },
    }


def reconcile_display() -> dict:
    return half_fix_display()
