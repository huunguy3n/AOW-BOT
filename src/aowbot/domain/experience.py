"""Kinh nghiem cua agent (31/12): uoc luong kha nang thanh cong cua 1 viec tu chinh lich su cua tai khoan do. Ham thuan.

Do 7 ngay 24-31/12: agent ra ~6.700 quyet dinh hong / ~300 thanh cong, vi diem utility coi moi viec deu chac chan duoc.
Da hong >= 12 lan lien tiep thi lan sau chi an 2 % (thu thap 4/192, huan luyen 28/1.638, nghien cuu 7/899).
Cach tinh: moi lan thu la 1 bang chung, giam dan theo thoi gian (half_life) va theo TINH HUONG (sig, vd "1/3 doi ranh"):
bang chung o tinh huong khac chi tinh other_sig phan. Khong co bang chung -> tin prior. Khong bao gio cam han:
bang chung cu mo dan nen viec do duoc thu lai, chi thua hon."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Attempt:
    at: float
    ok: bool
    sig: str = ""


@dataclass(frozen=True, slots=True)
class LearnSettings:
    prior: float = 1.0             # chua co bang chung -> diem nhu luat cu (khong doi thu tu cac viec)
    strength: float = 1.0          # prior nang bang may lan thu
    half_life_s: float = 12 * 3600.0
    other_sig: float = 0.0         # trong so bang chung o tinh huong khac (phat lai that: 0 mat it viec lam duoc nhat)

    def __post_init__(self) -> None:
        if not 0 < self.prior <= 1 or self.strength <= 0 or self.half_life_s <= 0 or not 0 <= self.other_sig <= 1:
            raise ValueError("LearnSettings khong hop le")


@dataclass(frozen=True, slots=True)
class Chance:
    p: float
    ok: int
    n: int

    @property
    def reason(self) -> str:
        return f"kha nang {self.p:.0%} ({self.ok}/{self.n} lan gan day)" if self.n else "chua co kinh nghiem"


def evidence(outcome: str | None) -> bool | None:
    """Ket qua ghi trong bang decisions -> True / False, None = khong phai bang chung (viec chua thuc su duoc thu)."""
    o = outcome or ""
    if o.startswith(("failed: buoc ", "failed: giu tai nguyen")) or "da day" in o:
        return None                # buoc vua chay / dang tat / dang giu tai nguyen / hanh quan day
    if o.startswith(("ok", "unverified")):
        return True
    return False if o.startswith("failed") else None


def chance(history: Iterable[Attempt], now: float, sig: str, s: LearnSettings) -> Chance:
    good, total = s.prior * s.strength, s.strength
    ok = n = 0
    for a in history:
        w = 0.5 ** (max(0.0, now - a.at) / s.half_life_s) * (1.0 if a.sig == sig else s.other_sig)
        total += w
        n += 1
        if a.ok:
            good += w
            ok += 1
    return Chance(good / total, ok, n)
