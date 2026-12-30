"""Dua thu thap thu 2 cua tuan SVS (chu du an 31/12/2026). Diem tinh cho chuyen nao ROI MO SAU 0h UTC (dao xong
roi moi ve); muon nhieu quan doan nhat dao xong trong [0h, 0h + 20 phut]. Dao xong truoc 0h du chi 1 giay = mat diem ca
chuyen. Luat thuan.

Chuyen canh gio cua moi quan doan: gio roi mo = gui + thoi gian di + thoi gian vet mo.
- ON_TIME: tu dao xong trong khung -> tot nhat, khong can bot co mat luc 0h.
- PRE: xong som ma ve nha van kip gui 1 chuyen canh gio DAY DU -> cu di.
- EARLY: xong truoc 0h ma khong con du gio cho chuyen canh gio -> khong gui, cho toi luc gui thi xong dung khung.
- LATE: xong sau khung -> van tinh diem day du, chi gui khi khong con cach nao dung khung. Khong goi ve giua chung."""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from aowbot.domain import warday

WEEK = 7 * warday.DAY


@dataclass(frozen=True, slots=True)
class Rules:
    window_s: float = 1200       # khung muon dao xong: 0h .. 0h + 20 phut
    guard_s: float = 60          # du doan phai cach 2 mep khung it nhat the nay
    aim_s: float = 360           # nham gio dao xong (sai so du doan thuong <= 1 phut, co khi vai phut)
    hold_max_s: float = 0        # cho ngay tren man quan doan toi da chung nay
    slack_s: float = 1200        # chuyen truoc phai ve som hon gio gui chuyen cuoi the nay (bot con phai ghe gui lai)


class Kind(StrEnum):
    ON_TIME = "on_time"
    LATE = "late"
    PRE = "pre"
    EARLY = "early"


ALLOWED = (Kind.ON_TIME, Kind.PRE)


@dataclass(frozen=True, slots=True)
class Trip:
    """1 lua chon mo: thoi gian vet mo + thoi gian di 1 chieu (giay); extra = le them khi toc do chua hoc duoc."""
    secs: float
    travel: float
    extra: float = 0.0

    @property
    def total(self) -> float:
        return self.secs + 2 * self.travel

    @property
    def leave(self) -> float:
        """Tu luc gui toi luc dao xong, roi mo."""
        return self.secs + self.travel


@dataclass(frozen=True, slots=True)
class Verdict:
    kind: Kind
    leave: float                 # gio dao xong du doan
    wait: float = 0.0            # EARLY: cho them bao nhieu giay roi gui thi xong dung khung


def starts(war_days: Iterable[float], every: str, now: float, reset: float = 0.0) -> list[float]:
    """0h UTC cac thu 2 co dua: 'svs' = thu 2 cua tuan co ngay chien tranh; 'weekly' = moi thu 2."""
    if every == "weekly":
        m = warday.monday(now - reset) + reset
        return [m, m + WEEK]
    return sorted({warday.monday(d - reset) + reset for d in war_days})


def current(races: Iterable[float], now: float, prep_s: float, rules: Rules) -> float | None:
    """Cuoc dua dang trong giai doan chuan bi (prep_s truoc 0h) hoac trong khung | None."""
    return next((t for t in sorted(races) if t - prep_s <= now < t + rules.window_s), None)


def judge(now: float, t0: float, trip: Trip, longest: float, r: Rules) -> Verdict:
    """longest: Trip.leave cua chuyen dai nhat dang chon duoc (chuyen canh gio day du)."""
    leave = now + trip.leave
    lo = t0 + r.guard_s + trip.extra
    hi = max(t0 + r.window_s - r.guard_s, lo + r.aim_s)
    if leave >= lo:
        return Verdict(Kind.ON_TIME if leave <= hi else Kind.LATE, leave)
    if now + trip.total + r.slack_s <= t0 + r.aim_s - longest:
        return Verdict(Kind.PRE, leave)
    return Verdict(Kind.EARLY, leave, t0 + r.aim_s + trip.extra - leave)


def arrange(options: Sequence[tuple[tuple[str, int], Trip]], now: float, t0: float, r: Rules,
            longest: float = 0.0) -> tuple[list[tuple[str, int]], float | None]:
    """options theo thu tu uu tien san co -> (cac mo duoc gui: xong dung khung truoc, roi chuyen truoc; gio nen quay lai
    gui | None). EARLY ma chi can cho <= hold_max_s giay -> coi nhu dung khung (cho ngay tren man). Khong con cach nao
    dung khung (ke ca cho) -> cac mo xong muon. longest: chuyen dai nhat doi cho duoc, ke ca mo luc nay chua tim thay
    (khong thi mo cap 8 vang mat 1 luc se lam bot gui chuyen truoc qua muon, lo gio gui mo cap 8)."""
    longest = max([longest, *(t.leave for _, t in options)])
    groups: dict[Kind, list[tuple[str, int]]] = {k: [] for k in Kind}
    waits = []
    for key, trip in options:
        v = judge(now, t0, trip, longest, r)
        if v.kind is Kind.EARLY and v.wait > r.hold_max_s:
            waits.append(v.wait)
        else:
            groups[Kind.ON_TIME if v.kind is Kind.EARLY else v.kind].append(key)
    order = [k for kind in ALLOWED for k in groups[kind]]
    if not order and not waits:
        order = groups[Kind.LATE]
    return order, (now + min(waits) if waits else None)


STEP_S = 300                     # buoc thoi gian cua best_order


def points(rtype: str, amount: float) -> float:
    """Diem = tai trong hang mang ve (chu du an 31/12: 1.320.000 kim loai = 1.320.000 diem, loai khac quy doi theo tai
    trong; bang tru luong: hop kim cap 8 82.500 x 16, dau 330.000 x 4 = cung 1.320.000)."""
    return amount * LOAD.get(rtype, 1)


LOAD = MappingProxyType({"metal": 1, "food": 1, "oil": 4, "alloy": 16})


def best_order(options: Sequence[tuple[tuple[str, int], Trip, float]], left: float,
               gap_s: float) -> list[tuple[str, int]]:
    """options (mo, chuyen, diem) -> thu tu nen gui: diem chuyen nay + diem nhieu nhat con kiem duoc trong thoi gian
    con lai (quy hoach dong; gap_s = tre giua luc ve va luc gui lai). Chi tinh diem khi ve truoc het ngay dua; chuyen
    ve muon hon xep cuoi (van gui, chi khong duoc diem). Bang nhau -> mo nhieu diem truoc, mo nho de cuoi ngay."""
    cost = [max(1, math.ceil((t.total + t.extra + gap_s) / STEP_S)) for _, t, _ in options]
    n = max(0, int((left + gap_s) // STEP_S))
    best = [0.0] * (n + 1)
    for i in range(1, n + 1):
        best[i] = max([best[i - 1]] + [p + best[i - c] for c, (_, _, p) in zip(cost, options, strict=True) if c <= i])
    ranked = [(-(p + best[n - c]) if c <= n else 0.0, -p if c <= n else 0.0, t.total, k)
              for c, (k, t, p) in zip(cost, options, strict=True)]
    return [k for *_, k in sorted(ranked, key=lambda x: x[:3])]


@dataclass(frozen=True, slots=True)
class Row:
    """1 dong khung Hanh quan. travel None = chua biet."""
    state: str
    remaining: float | None
    travel: float | None


@dataclass(frozen=True, slots=True)
class Step:
    index: int
    arrive: float                # gio ve toi nha


def finale(rows: Sequence[Row], now: float, t0: float, r: Rules) -> list[Step]:
    """Cac doi roi mo trong khung va gio ve toi nha. Dang ve ma chua toi 0h = roi mo truoc 0h -> khong tinh."""
    known = [x.travel for x in rows if x.travel]
    out = []
    for i, x in enumerate(rows):
        travel = x.travel or min(known, default=None)
        if x.remaining is None:
            continue
        if x.state == "returning" and now >= t0:
            out.append(Step(i, now + x.remaining))
        elif x.state == "gathering" and travel is not None and t0 <= now + x.remaining <= t0 + r.window_s:
            out.append(Step(i, now + x.remaining + travel))
    return out


def buff_text(template: str, arrive: float, now: float, server: int, xy: tuple[int, int]) -> str:
    """Cau xin buff: {x} = so phut con lai (it nhat 1), {toa_do} = '#32 (468,476)'."""
    mins = max(1, round((arrive - now) / 60))
    return template.replace("{x}", str(mins)).replace("{toa_do}", f"#{server} ({xy[0]},{xy[1]})")
