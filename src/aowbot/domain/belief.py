"""Nghi ngo so doc duoc (31/12): so tai nguyen tren thanh tren co hop ly so voi lan truoc khong? Ham thuan.

Do 7 ngay: 41 lan doc chac chan sai (lan sau tro lai so cu), vd kim loai 277,2 trieu -> 277 (roi ".2M"), kim cuong
468.631 -> 46.863 (roi 1 chu so). So sai chay thang vao ke hoach nha chinh / chon mo.
CHI sua khi so moi mang dau vet cua loi doc. Luat "tut qua xa thi nghi" da thu va BO: phat lai 14 ngay sai 51/67 lan
(farm that su tieu tu hang trieu ve gan 0)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

UNITS = (1_000, 1_000_000, 1_000_000_000)
UNIT_FROM = 1_000_000        # duoi muc nay so nho co the la that (tieu can): 549K va 549 khong phan biet duoc
KEYS = ("metal", "food", "oil", "alloy", "gold", "gems")


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0


def lost_unit(new: float, prev: float, tol: float = 0.03) -> int | None:
    """'277.2M' doc thanh 277 -> 277.000.000 khi khop so cu (phan le bi roi: so that trong [new, new+1) x don vi)."""
    if new >= 1000 or prev < UNIT_FROM:
        return None
    for u in UNITS:
        if new * u * (1 - tol) <= prev <= (new + 1) * u * (1 + tol):
            return int(new * u)
    return None


def judge(key: str, new: Any, prev: Any, rejected: Any = None) -> tuple[Any, str | None]:
    """-> (so nen tin, ly do sua | None = tin so vua doc). rejected = so bi nghi lan truoc: doc lai gan bang -> tin."""
    if not _num(new) or not _num(prev):
        return new, None
    unit = lost_unit(new, prev)
    if unit is not None:
        return unit, "roi don vi"
    if _num(rejected) and abs(new - rejected) <= 0.02 * rejected:       # 2 lan lien cung so -> that su con bay nhieu
        return new, None
    if key == "gems":             # so nguyen day du: roi 1 chu so = gan dung 1/10 so cu
        return (prev, "roi chu so") if prev >= 10_000 and abs(new * 10 - prev) <= 0.05 * prev else (new, None)
    return new, None


def reconcile(new: Mapping[str, Any], prev: Mapping[str, Any] | None, rejected: Mapping[str, Any] | None = None,
              ) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """-> (so nen tin, cac so bi nghi de doi chieu lan sau, dong log)."""
    prev, rejected = prev or {}, rejected or {}
    out, doubt, notes = dict(new), {}, []
    for k in KEYS:
        v, why = judge(k, new.get(k), prev.get(k), rejected.get(k))
        if why:
            out[k], doubt[k] = v, new.get(k)
            notes.append(f"{k} {new.get(k)} -> {v} ({why})")
    return out, doubt, notes
