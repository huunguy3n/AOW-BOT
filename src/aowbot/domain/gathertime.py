"""Thoi gian vet can mo = tru luong / (toc do goc x he so). Luat thuan (chu du an 26/12: "chi can khi gui di la co the xac
dinh gan dung gio ve"). Do 707 lan gui 19-26/12: he so co dinh theo doi (tuong) + tai khoan, chi nhay bac khi co tang toc /
nghien cuu moi -> lay he so MOI NHAT da lap lai 2 lan; mau don le = gan nham doi / doc sai."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from types import MappingProxyType

BASE = MappingProxyType({"metal": 45.12, "food": 45.12, "alloy": 2.1, "oil": 8.607})     # don vi / giay khi he so = 1
GROUP = MappingProxyType({"metal": "mf", "food": "mf"})                                  # kim loai va luong thuc cung he so
SAME = 0.005            # 2 he so lech duoi 0,5 % = mot (cac bac that cach nhau >= 1,4 %)
SANE = (0.5, 5.0)       # he so ngoai khoang nay = gan nham doi voi mo
WINDOW = 12             # so mau gan nhat duoc xet


@dataclass(frozen=True, slots=True)
class Sample:
    rtype: str
    amount: float
    secs: float
    tab: str
    heroes: str | None = None

    @property
    def coef(self) -> float | None:
        base = BASE.get(self.rtype)
        if not base or self.secs <= 0:
            return None
        c = self.amount / self.secs / base
        return c if SANE[0] <= c <= SANE[1] else None


def group(rtype: str) -> str:
    return GROUP.get(rtype, rtype)


def settled(coefs: Sequence[float]) -> float | None:
    """coefs cu -> moi. He so moi nhat da co mau khac trung no | None (chua cai nao lap lai)."""
    v = list(coefs)[-WINDOW:]
    for i in range(len(v) - 1, 0, -1):
        if any(abs(v[i] / w - 1) < SAME for w in v[:i]):
            return v[i]
    return None


def known_coefs(samples: Iterable[Sample], rtype: str) -> list[float]:
    """Moi he so da lap lai cua tai khoan cho nhom tai nguyen nay (de nhan doi nao o mo nao)."""
    v = [s.coef for s in samples if group(s.rtype) == group(rtype)]
    c = [x for x in v if x]
    return [x for i, x in enumerate(c) if any(j != i and abs(x / y - 1) < SAME for j, y in enumerate(c))]


def predict(samples: Sequence[Sample], rtype: str, amount: float | None, tab: str,
            heroes: str | None = None) -> tuple[float, str] | None:
    """samples cu -> moi cua 1 tai khoan -> (giay, co so) | None. Co so: tuong > tab > nhom > tai khoan > goc."""
    base = BASE.get(rtype)
    if not base or not amount:
        return None
    g = group(rtype)
    tests: list[tuple[str, Callable[[Sample], bool]]] = [
        ("tab", lambda s: group(s.rtype) == g and s.tab == tab),
        ("nhom", lambda s: group(s.rtype) == g),
        ("tai khoan", lambda s: True)]
    if heroes:
        tests.insert(0, ("tuong", lambda s: group(s.rtype) == g and s.heroes == heroes))
    for label, ok in tests:
        c = settled([s.coef for s in samples if s.coef and ok(s)])
        if c:
            return amount / base / c, label
    return amount / base, "goc"


def fit_error(coefs: Iterable[float], rtype: str, amount: float | None, secs: float) -> float | None:
    """Lech (giay) giua thoi gian thu thap doc duoc va he so gan nhat da biet; None = khong he so nao giai thich duoc."""
    base = BASE.get(rtype)
    if not base or not amount or secs <= 0:
        return None
    errs = [abs(amount / base / c - secs) for c in coefs]
    e = min(errs, default=None)
    return e if e is not None and e <= 20 + SAME * secs else None
