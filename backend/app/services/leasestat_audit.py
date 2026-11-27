"""租约台统计双计读轨审计。"""
from __future__ import annotations

from app.services import leasestat as core
from app.services import leasestat_cutover as cutover
from app.services import leasestat_dualwrite as dual


def audit_summary() -> dict:
    return {
        "title": "租约台统计双计审计",
        "core": core.dashboard(),
        "cutover": cutover.board(),
        "dualwrite": dual.dual_board(),
        "half": core.half_fix_display(),
    }
