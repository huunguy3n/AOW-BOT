"""M2-3 (lo trinh ML, chu du an 2026-11-28): gia tri moi buoc trong luot ghe tu lich su chay (bang runs).

Ham thuan. Moi buoc: so lan chay, ti le "lam duoc viec" (ret khac 0 / rong), phut trung binh, va gia tri = ti le lam
duoc viec / phut. De xuat thu tu = buoc gia tri cao truoc, NHUNG giu cac buoc bat buoc o vi tri luat cung
(warday / shield dau luot, gather + observe cuoi luot - P7-1, CLAUDE.md).

CHE DO BONG: chi tinh va hien tren web / report de so voi ORDER hien tai; runner KHONG doi thu tu. Bat thu tu dong can
chu du an duyet rieng (docs/strategy/ml-roadmap.md M2-3).
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

FIRST = ("warday", "shield", "tutorial")       # luat cung: dau luot
LAST = ("gather", "observe")                   # luat cung: cuoi luot (gather cuoi moi ngay - P7-1)
MIN_RUNS = 5


@dataclass(frozen=True, slots=True)
class StepValue:
    step: str
    runs: int
    work_rate: float      # 0..1
    mean_min: float
    value: float          # lan lam duoc viec / phut chay

    def as_dict(self) -> dict[str, Any]:
        return {"step": self.step, "runs": self.runs, "work_rate": round(self.work_rate, 3),
                "mean_min": round(self.mean_min, 2), "value": round(self.value, 3)}


def did_work(ret: object) -> bool:
    """ret cua runs: so / chuoi. 0, '0', rong, None, 'skip' -> khong lam duoc viec."""
    if ret is None:
        return False
    s = str(ret).strip().lower()
    if s in ("", "0", "none", "false", "skip", "skipped", "0.0"):
        return False
    try:
        return float(s) > 0
    except ValueError:
        return True


def values(rows: Iterable[tuple[str, float | None, object]], min_runs: int = MIN_RUNS) -> list[StepValue]:
    """rows: (buoc, thoi gian giay, ret). -> StepValue cho buoc co >= min_runs lan, gia tri giam dan."""
    acc: dict[str, list[float]] = {}
    for step, dur, ret in rows:
        if not step or step.startswith("_"):
            continue
        a = acc.setdefault(step, [0, 0, 0.0])
        a[0] += 1
        a[1] += did_work(ret)
        a[2] += max(0.0, float(dur or 0.0))
    out = []
    for step, (n, w, d) in acc.items():
        if n < min_runs:
            continue
        mean_min = d / n / 60.0
        rate = w / n
        out.append(StepValue(step, int(n), rate, mean_min, rate / max(mean_min, 0.05)))
    return sorted(out, key=lambda v: -v.value)


def suggest_order(current: Sequence[str], vals: Sequence[StepValue]) -> list[str]:
    """Thu tu de xuat: FIRST (theo ORDER hien tai) -> cac buoc khac theo gia tri (buoc chua du du lieu giu vi tri tuong
    doi cuoi nhom giua) -> LAST. Chi gom cac buoc co trong `current`."""
    val = {v.step: v.value for v in vals}
    first = [s for s in current if s in FIRST]
    last = [s for s in current if s in LAST]
    mid = [s for s in current if s not in FIRST and s not in LAST]
    known = sorted((s for s in mid if s in val), key=lambda s: -val[s])
    unknown = [s for s in mid if s not in val]
    return first + known + unknown + last


# ---------- R4 (chu du an duyet 13/12): gian buoc gia tri thap theo lich su CHINH may do ----------
GAP_DEFAULTS = MappingProxyType({
    "enabled": True, "window": 8, "min_runs": 6, "low_rate": 0.15, "min_cost_s": 10.0, "min_streak": 3,
    "base_min": 20.0, "cap_min": 180.0,
    "exempt": ("warday", "shield", "tutorial", "gather", "observe", "reddots", "defense", "siphon",
               "teams", "expand", "play", "rebels", "upgrade", "construct", "heal")})


@dataclass(frozen=True, slots=True)
class GapDecision:
    skip: bool
    why: str = ""
    gap_min: float = 0.0


def gap_cfg(cfg: dict[str, Any] | None) -> dict[str, Any]:
    return {**GAP_DEFAULTS, **(cfg or {})}


Row = tuple[float, float | None, str | None]


def learned_gap(rows: Sequence[Row], now: float, cfg: dict[str, Any] | None = None) -> GapDecision:
    """rows: (bat dau, thoi gian giay, verdict C1 'ok'|'idle'|'fail'|'err') cua 1 buoc tren 1 tai khoan, MOI NHAT TRUOC.
    Buoc chi lam duoc viec <= low_rate trong `window` lan gan nhat, moi lan ton >= min_cost_s giay, va `min_streak` lan
    gan nhat deu khong lam duoc gi -> khoang cach toi thieu giua 2 lan = base_min x so lan rong lien tiep / 2 (trong
    [base_min, cap_min]). Lan gan nhat lam duoc viec -> khong gian (hoc lai ngay)."""
    c = gap_cfg(cfg)
    win = [r for r in rows[: int(c["window"])] if r and r[0]]
    if not c["enabled"] or len(win) < int(c["min_runs"]):
        return GapDecision(False)
    ok = [r for r in win if (r[2] or "") == "ok"]
    rate = len(ok) / len(win)
    mean_s = sum(max(0.0, float(r[1] or 0.0)) for r in win) / len(win)
    streak = 0
    for r in win:
        if (r[2] or "") == "ok":
            break
        streak += 1
    if rate > c["low_rate"] or mean_s < c["min_cost_s"] or streak < int(c["min_streak"]):
        return GapDecision(False)
    gap = min(max(c["base_min"], c["base_min"] * streak / 2), c["cap_min"])
    since = (now - float(win[0][0])) / 60.0
    if since >= gap:
        return GapDecision(False, gap_min=gap)
    return GapDecision(True, f"gia tri thap: lam duoc {len(ok)}/{len(win)} lan, ~{mean_s:.0f} s/lan, rong {streak} lan "
                             f"lien tiep -> cach {gap:.0f} phut (con {gap - since:.0f})", gap)
