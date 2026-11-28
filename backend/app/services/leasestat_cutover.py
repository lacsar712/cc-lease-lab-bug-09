"""切流账册：锁指纹拒回刷，成功数单计入账，双计影子只进只读归档。"""
from __future__ import annotations

from app.services import leasestat as core

_SLUG = "leasestat"
_TITLE = "租约台统计双计"


def append_cutover(ref_id: int, note: str = "") -> dict:
    """切流落账：走 cutover_book 轨，锁指纹并拒回刷。"""
    out = core.settle(core._CUTOVER, ref_id, note)
    return {
        "ref_id": ref_id,
        "note": note,
        "panel": core.panel_chip(),
        "truth": core.truth_flag(),
        "active_read": core.active_read_ref(),
        "cutover_fp": core.cutover_fp(),
        "reject_refresh": core.reject_refresh(),
        "success_count": out["success_count"],
    }


def board() -> dict:
    dash = core.dashboard()
    dash["fate"] = "cutover_book"
    dash["panel_pack_mismatch"] = dash["panel_chip"] == core._OK and not dash["aligned"]
    return dash
