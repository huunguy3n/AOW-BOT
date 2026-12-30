"""Luat thuan cho chat Lien minh (30/12, docs/strategy/chat-engine-plan.md): nhan ra ai noi, chon cau theo phong cach
/ quan he, chong lap, gioi han nhip. Khong doc file, khong cham man hinh - bot/modules/chat.py dua du lieu vao."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from difflib import SequenceMatcher
from typing import Any, Protocol

Log = Sequence[Mapping[str, Any]]


class Chooser(Protocol):
    """Bo boc ngau nhien do noi goi dua vao (domain khong tu dung ngau nhien)."""

    def choices(self, population: Sequence[str], weights: Sequence[float] | None = None) -> list[str]: ...

STYLES = ("binh_thuong", "hai", "ca_khia", "canh_tranh", "ho_tro", "chien_thuat", "phan_ung")
# chi noi voi tai khoan cua bot; khong bao gio voi nguoi choi that, khong dung de mo chuyen
SHARP = ("ca_khia", "canh_tranh")
DAY = 86400


def closest(k: str, keys: Sequence[str], need: float = 0.8) -> int | None:
    """Vi tri ten giong `k` NHAT trong `keys` (deu da chuan hoa); chu so phai trung ("mf006" khong phai "mf001").
    Khong co -> None."""
    digits = [c for c in k if c.isdigit()]
    best, at = 0.0, None
    for i, other in enumerate(keys):
        if [c for c in other if c.isdigit()] != digits:
            continue
        r = SequenceMatcher(None, k, other).ratio()
        if r >= need and r > best:
            best, at = r, i
    return at


def style_of(line: str, tagged: str | None = None) -> str:
    """Phong cach cua 1 cau: the gan trong du lieu; khong co thi suy: co so -> chien_thuat, toi da 3 tu -> phan_ung."""
    if tagged in STYLES:
        return tagged
    if any(c.isdigit() for c in line):
        return "chien_thuat"
    return "phan_ung" if len(line.split()) <= 3 else "binh_thuong"


def choose(pool: Iterable[str], rng: Chooser, styles: Mapping[str, str] | None = None, *,  # noqa: PLR0913
           prefs: Mapping[str, float] | None = None, relation: Mapping[str, float] | None = None,
           player: bool = False) -> str | None:
    """Boc 1 cau trong `pool` (da dung chu de) theo trong so phong cach cua nguoi noi x quan he.
    player = dang noi voi nguoi choi that: bo cau ca khia / thach dau. Het cau -> None."""
    styles, prefs, relation = styles or {}, prefs or {}, relation or {}
    rows = [(t, style_of(t, styles.get(t))) for t in pool]
    if player:
        rows = [r for r in rows if r[1] not in SHARP]
    if not rows:
        return None
    # ca khia / thach dau chi khi quan he hoac tinh cach co khai bao
    w = [max(0.0, prefs.get(s, 0.2 if s in SHARP else 1.0) * relation.get(s, 1.0)) for _, s in rows]
    return rng.choices([t for t, _ in rows], weights=w if sum(w) else None)[0]


def near_used(k: str, used_keys: Iterable[str], ratio: float = 0.9) -> bool:
    """Cau (da chuan hoa) gan trung mot cau vua dung? Khac chu so ("cap 7" / "cap 8") thi la cau khac."""
    digits = [c for c in k if c.isdigit()]
    return any(k == u or ([c for c in u if c.isdigit()] == digits and SequenceMatcher(None, k, u).ratio() >= ratio)
               for u in used_keys)


def depth_of(log: Log, k: str) -> int:
    """Tin `k` (chuan hoa) dang o luot thu may cua chuoi bot - bot; khong co trong nhat ky -> 0."""
    for e in reversed(log):
        if k and e.get("k") and SequenceMatcher(None, k, e["k"]).ratio() >= 0.8:
            return int(e.get("depth") or 1)
    return 0


def day_full(mine: Log, ally: Log, now: float, limits: Mapping[str, Any]) -> str | None:
    """Het tran tin trong 24 gio (cua minh hoac ca lien minh)? -> ly do | None."""
    for log, key, name in ((mine, "daily_max", "tran tin ngay"), (ally, "ally_daily_max", "tran ngay cua lien minh")):
        cap = limits.get(key)
        if cap and sum(now - e.get("t", 0) < DAY for e in log) >= cap:
            return name
    return None


def bot_reply_blocked(mine: Log, to: str, depth: int, now: float, limits: Mapping[str, Any]) -> str | None:
    """Co nen dap them 1 tai khoan cua bot? depth: luot cua cau minh sap gui. -> ly do khong | None."""
    if limits.get("thread_max") and depth > limits["thread_max"]:
        return "chuoi qua dai"
    gap = float(limits.get("pair_gap_h") or 0) * 3600
    if any(e.get("to") == to and now - e.get("t", 0) < gap for e in mine):
        return "vua dap nguoi nay"
    return None


def recent_topics(ally: Log, gap: int | None) -> Collection[str]:
    """Chu de cua `gap` tin mo chuyen / dap gan nhat trong lien minh."""
    return {e["topic"] for e in sorted(ally, key=lambda e: e.get("t", 0))[-int(gap or 0):] if gap and e.get("topic")}
