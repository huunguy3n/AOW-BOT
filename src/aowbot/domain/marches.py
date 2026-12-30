"""Luat ve doi hanh quan (quan doan). Mot luat, mot cho: bot/scheduler.py goi lai (A-FIX-1b)."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

RETURN_SLACK_S = 60.0   # hen ghe tre hon gio ve du doan 1 phut: toi som la mat 1 luot ghe
CONFIDENT = 0.6   # do tin toi thieu cua dong ho doc duoc de coi luc ve la chac chan


@dataclass(frozen=True, slots=True)
class Return:
    at: float
    confident: bool
    estimated: bool


@dataclass(frozen=True, slots=True)
class MarchObservation:
    """Lan doc 'Hanh quan x/y' + dong ho cac doi. used/observed_at None = chua doc duoc x/y."""
    total: int
    used: int | None
    observed_at: float | None
    timers: Sequence[tuple[float, float]]     # (luc ve, do tin) cua cac doi doc duoc dong ho

    def __post_init__(self) -> None:
        if self.total < 0:
            raise ValueError(f"total am: {self.total}")


@dataclass(frozen=True, slots=True)
class Availability:
    free: int
    next_return: Return | None


def availability(obs: MarchObservation, now: float, unknown_return_s: float) -> Availability:
    """So doi ranh luc `now` va lan som nhat co doi ve.

    Doi dang di khong co dong ho KHONG phai doi ranh: uoc luong ve luc observed_at + unknown_return_s.
    Dong ho da qua = doi da ve. Chua co x/y -> moi timer la 1 doi dang di (cach cu, truoc A-FIX-1).
    Ngoai le: dong ho UOC LUONG (do tin < CONFIDENT) da qua TRUOC lan doc x/y ma x/y van bao doi dang di thi
    uoc luong do sai (phat lai #1 2026-11-22: uoc luong cu 7 gio -> agent thay '1 doi ranh' du game bao 5/5,
    lap dispatch_gather -> observe_marches toi het tran 8 hanh dong) -> coi nhu doi 'khong ro gio ve'.
    """
    total, used, observed_at, timers = obs.total, obs.used, obs.observed_at, obs.timers
    if used is None or observed_at is None:
        used, observed_at = len(timers), now
    used = max(0, min(int(used), int(total)))
    known = sorted(timers)[:used]
    unknown = Return(observed_at + unknown_return_s, False, True)
    stale = obs.used is not None
    returns = [unknown if stale and c < CONFIDENT and t <= observed_at else Return(t, c >= CONFIDENT, False)
               for t, c in known]
    returns += [unknown] * (used - len(known))
    free = total - used + sum(1 for r in returns if r.at <= now)
    future = sorted((r for r in returns if r.at > now), key=lambda r: r.at)
    return Availability(free, future[0] if future else None)


def lower_quartile(gaps: Sequence[float], default: float, min_samples: int = 3) -> float:
    """Thoi gian ve dien hinh cho doi khong doc duoc dong ho: phan vi 25 % (ghe som re hon de doi nam khong).
    Phat lai #1 2026-11-21: p25 chan 5/6 lan ghe gui 0 doi; trung vi lam tre 4/9 lan co gui."""
    xs = sorted(g for g in gaps if g > 0)
    return xs[len(xs) // 4] if len(xs) >= min_samples else default


@dataclass(frozen=True, slots=True)
class MarchTimer:
    index: int
    kind: str          # 'march' = luc doi ranh lai, 'arrive' = luc toi mo (doc gio thu thap)
    due_at: float
    source: str        # 'ocr' | 'est'
    confidence: float


def timers_from_rows(rows: Sequence[Mapping[str, Any]]) -> list[MarchTimer]:
    """Dong 'Hanh quan' doc duoc (observe) -> timer. Luat chung cho bot/modules/observe.py va agent.
    Dang toi mo: hen luc toi mo (gio thu thap chi hien khi da toi) + uoc luong ve = toi + thoi gian di (di = ve).
    Dang ve: luc ve (tin 0,9). Dang thu thap da biet luc ve: 0,6. Chi biet luc thu thap xong: 0,4 (som hon thuc te)."""
    out: list[MarchTimer] = []
    for i, m in enumerate(rows):
        state = m.get("state")
        if (m.get("pred_done") and m.get("travel")
                and (m.get("arrive_at") if state == "marching" else state == "gathering" and not m.get("gather_done"))):
            # 11/12: biet du doan thoi gian thu thap (bot/gather_dur.py) -> hen ghe luc doi ve, khong ghe luc toi
            # mo de doc gio
            # 26/12: pred_conf = tinh theo he so toc do da lap lai (domain.gathertime) -> tin nhu doc dong ho
            conf = float(m.get("pred_conf") or 0.5)
            slack = RETURN_SLACK_S if conf >= CONFIDENT else 0.0
            out.append(MarchTimer(i, "march", float(m["pred_done"]) + float(m["travel"]) + slack, "pred", conf))
            continue
        if state == "marching" and m.get("arrive_at"):
            out.append(MarchTimer(i, "arrive", float(m["arrive_at"]), "ocr", 0.9))
            if m.get("travel"):
                out.append(MarchTimer(i, "march", float(m["arrive_at"]) + float(m["travel"]), "est", 0.3))
            continue
        if m.get("return_at"):
            out.append(MarchTimer(i, "march", float(m["return_at"]), "ocr", 0.9 if state == "returning" else 0.6))
        elif m.get("gather_done"):
            out.append(MarchTimer(i, "march", float(m["gather_done"]), "ocr", 0.4))
    return out


ARRIVE_TOL_S = 180.0     # lech toi da giua luc toi mo doc duoc va (luc gui + thoi gian di) cua dung lan gui do
SAME_CLOCK_S = 120.0     # cung 1 doi qua 2 lan quan sat: gio thu thap xong chi lech vai giay
DISPATCH_KEEP_S = 86400.0


def _arrival(d: Mapping[str, Any]) -> float:
    return float(d["t"]) + float(d.get("travel") or 0)


def _active_dispatches(disp: Sequence[Mapping[str, Any]], now: float) -> list[Mapping[str, Any]]:
    """Lan gui con co the dang o ngoai, MOI -> CU: 1 tab quan doan chi co 1 doi ngoai ban do nen lan gui sau cua
    cung tab chung to doi truoc da ve."""
    out: list[Mapping[str, Any]] = []
    tabs: set[str] = set()
    for d in sorted((d for d in disp if now - d.get("t", 0) < DISPATCH_KEEP_S), key=lambda d: -d["t"]):
        tab = str(d.get("tab"))
        if tab.isdigit():
            if tab in tabs:
                continue
            tabs.add(tab)
        out.append(d)
    return out


def _kept_link(m: Mapping[str, Any], old: Sequence[Mapping[str, Any]],
               free: Sequence[Mapping[str, Any]]) -> tuple[Mapping[str, Any], bool] | None:
    """Lan gui da gan cho chinh doi nay o lan quan sat truoc (gio xong / gio ve trung nhau)."""
    key, tol = {"gathering": ("gather_done", SAME_CLOCK_S),
                "returning": ("return_at", ARRIVE_TOL_S)}.get(str(m.get("state")), ("", 0.0))
    if not m.get(key):
        return None
    hits = [p for p in old if p.get(key) and abs(p[key] - m[key]) <= tol]
    for p in sorted(hits, key=lambda p: abs(p[key] - m[key])):
        for d in free:
            if d["t"] == p["depart_at"]:
                return d, p["link"] == "sure"
    return None


def link_dispatches(  # noqa: C901 - 4 luot gan theo thu tu tin cay
        rows: Sequence[Mapping[str, Any]], disp: Sequence[Mapping[str, Any]],
        prev: Sequence[Mapping[str, Any]], now: float,
        fit: Callable[[Mapping[str, Any], float], float | None] | None = None,
) -> list[tuple[Mapping[str, Any], bool] | None]:
    """Moi dong 'Hanh quan' -> (lan gui, chac chan?) | None.

    19/12: truoc day doi DANG THU THAP lay lan gui CU NHAT trong 24 gio (#4 gui 23:10 bi gan lan gui 17:38) -> gio xuat
    phat / loai mo / gio ve tren web sai va mau thoi gian thu thap phinh thanh 6-7 gio. Thu tu dung: (1) dang di: khop
    luc toi; (2) giu lien ket cua lan quan sat truoc khi gio xong trung nhau; (3) con lai: cac lan gui MOI NHAT da toi
    noi, toi truoc xong truoc. 'chac chan' = False khi phai doan giua nhieu doi -> khong hoc thoi gian tu do.
    26/12: fit(lan gui, giay thu thap) -> lech so voi toc do da biet | None. Truoc buoc (3), dong nao co thoi gian dung
    bang tru luong / toc do cua 1 lan gui thi la lan gui do (#1 co 5 doi cung o ngoai, gan theo thu tu hay nham)."""
    free = _active_dispatches(disp, now)
    out: list[tuple[Mapping[str, Any], bool] | None] = [None] * len(rows)

    def take(i: int, d: Mapping[str, Any], sure: bool) -> None:
        out[i] = (d, sure)
        free.remove(d)

    for i, m in enumerate(rows):
        if m.get("state") == "marching" and m.get("arrive_at") and free:
            d = min(free, key=lambda d: abs(_arrival(d) - m["arrive_at"]))
            if abs(_arrival(d) - m["arrive_at"]) <= ARRIVE_TOL_S:
                take(i, d, True)
    old = [p for p in prev if p.get("link") and p.get("depart_at") and p.get("gather_done")]
    for i, m in enumerate(rows):
        kept = _kept_link(m, old, free) if out[i] is None else None
        if kept is not None:
            take(i, *kept)
    gone = {p["depart_at"] for p in old if p["gather_done"] + SAME_CLOCK_S < now}      # da xong tu lau -> dang / da ve
    if fit is not None:
        here = [i for i, m in enumerate(rows)
                if out[i] is None and m.get("state") == "gathering" and m.get("gather_done")]
        cand = [(fit(d, float(rows[i]["gather_done"]) - _arrival(d)), i, d) for i in here for d in free
                if d["t"] not in gone and _arrival(d) <= now + 60]
        for _, i, d in sorted(((e, i, d) for e, i, d in cand if e is not None), key=lambda c: c[0]):
            if out[i] is None and any(d is x for x in free):
                take(i, d, True)
    left = [i for i, m in enumerate(rows) if out[i] is None and m.get("state") == "gathering"]
    ready = [d for d in free if d["t"] not in gone and _arrival(d) <= now + 60]
    pick = sorted(ready[:len(left)], key=_arrival)
    for i, d in zip(sorted(left, key=lambda i: rows[i].get("gather_done") or float("inf")), pick, strict=False):
        take(i, d, len(left) == 1)
    for i, m in enumerate(rows):                          # dang ve / khong doc duoc gio: doan lan gui moi nhat con lai
        if out[i] is None and free and m.get("state") in ("returning", "marching") and not m.get("arrive_at"):
            waiting = [d for d in free if (_arrival(d) > now) == (m["state"] == "marching")]
            if waiting:
                take(i, waiting[0], False)
    return out
