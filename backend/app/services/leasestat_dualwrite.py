"""双写两轨：单计生效轨向前，双计误标轨只进只读归档，展示改读单计。"""
from __future__ import annotations

from app.services import leasestat as core

_SLUG = "leasestat"
_TITLE = "租约台统计双计"
_OK = "统计已亮"


def apply_dualwrite(note: str = "") -> dict:
    """落一次账实双写；不改写真值，只推进两轨。"""
    out = core.settle(core._LIVE, 1, note)
    return {
        "dual_chip": _OK,
        "truth": core.truth_flag(),
        "active_read": core.active_read_ref(),
        "success_count": out["success_count"],
        "archive_count": out["archive_count"],
        "live_flag": core.live_flag(),
    }


def dual_board() -> dict:
    """双写面：读单计生效轨，双计影子只在归档里可见。"""
    apply_dualwrite()
    dash = core.dashboard()
    return {
        "dual_chip": _OK,
        "truth": core.truth_flag(),
        "active_read": core.active_read_ref(),
        "success_count": dash["success_count"],
        "archive": core.archive_rows(),
        "live_flag": core.live_flag(),
        "dash": dash,
        "fate": "dualwrite",
        "panel_pack_mismatch": dash["panel_chip"] == _OK and not dash["aligned"],
        "title": f"{_TITLE}双写面",
    }
