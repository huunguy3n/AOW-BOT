"""Tu suy ra loai tai nguyen dang la NUT THAT khi khong ai noi ro thieu gi (31/12). Ham thuan.

`gather.need_first` chi biet loai thieu khi doc duoc dong do "Yeu cau" luc nang cap. Huan luyen / nghien cuu bao "thieu
tai nguyen" ma khong noi loai nao -> bot van di mo theo thu tu co dinh: 7 ngay 24-31/12 co 166/1.212 doi di lay loai
dang thua trong khi loai kia gan can (#15: 36/45 doi lay kim loai, dang co 25 trieu, luong thuc con 755).
Lap luan: loai k la nut that khi (dang co + dang tren duong ve) vua it (duoi muc dung) vua rat nho so voi loai kia.
Chi xet kim loai / luong thuc: hai loai moi viec deu tieu, cung do lon. Dau / hop kim chi theo so can da doc duoc."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

PAIR = ("metal", "food")
RATIO = 20                    # it hon loai kia tu N lan
FLOOR = 300_000               # muc dung toi thieu (khoang 1 me linh T3)
FLOOR_BLOCKED = 1_500_000     # huan luyen / nghien cuu dang dung vi thieu tai nguyen -> can nhieu hon


@dataclass(frozen=True, slots=True)
class Shortage:
    kind: str
    why: str


def incoming(marches: Iterable[Mapping[str, Any]] | None) -> dict[str, float]:
    """Tai nguyen cac doi dang mang ve / dang thu: {loai: tong tru luong mo}."""
    out: dict[str, float] = {}
    for m in marches or ():
        k, n = m.get("type"), m.get("amount")
        if isinstance(k, str) and isinstance(n, (int, float)):
            out[k] = out.get(k, 0.0) + n
    return out


def infer(have: Mapping[str, Any] | None, coming: Mapping[str, float], blocked: Iterable[str],
          allowed: Iterable[str]) -> Shortage | None:
    """blocked = cac viec dang dung vi thieu tai nguyen (ten, chi de giai thich + nang muc dung)."""
    have, blocked, allowed = have or {}, list(blocked), set(allowed)
    floor = FLOOR_BLOCKED if blocked else FLOOR
    for k, other in (PAIR, PAIR[::-1]):
        a, b = have.get(k), have.get(other)
        if k not in allowed or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
            continue
        total = a + coming.get(k, 0.0)
        if total < floor and total * RATIO < b:
            stop = f", {' + '.join(blocked)} dang dung vi thieu tai nguyen" if blocked else ""
            return Shortage(k, f"con {a:.0f} (dang ve {coming.get(k, 0.0):.0f}) trong khi {other} co {b:.0f}{stop}")
    return None
