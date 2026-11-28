"""测试共用夹具：每个用例一块全新的库，避免跨用例串账。"""
from __future__ import annotations

import tempfile
from pathlib import Path

import app.db as db
from app import seed
from app.services import 租约

生效状态 = ("生效中", "已续约")


def 新库() -> Path:
    """把连接层指向一个全新临时库，并播种基线。"""
    根 = Path(tempfile.mkdtemp(prefix="lease-stat-"))
    db.数据目录 = 根
    db.库路径 = 根 / "租约台.db"
    db.夹具目录 = Path(__file__).resolve().parents[2] / "fixtures"
    seed.初始化库()
    return 根


def 播种多条生效(条数: int = 5, 池键: str = "pool-compute") -> list[str]:
    """用夹具池键造多条立即生效租约，返回租约号。"""
    号们 = []
    for i in range(条数):
        lid = f"ls-jia-{i:02d}"
        租约.申领(
            {
                "池键": 池键,
                "租户": "fixture-jia",
                "租期分钟": 60,
                "立即生效": True,
                "租约号": lid,
            }
        )
        号们.append(lid)
    return 号们


def 实计生效() -> int:
    from app.services import 说明

    return len([r for r in 说明.租约列表() if r["状态"] in 生效状态])
