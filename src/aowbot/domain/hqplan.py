"""G1 (docs/strategy/session-drain-proposal.md): trang thai ke hoach nha chinh + luat nhuong tho xay. Ham thuan.

Moi lan buoc 'upgrade' chay xong ghi ket qua vao HqPlan (luu facts 'hq_plan'). Muc dich:
  - nho "nha chinh dang cho gi" + gio thuc day (thay vi khoa mu / tu kham pha lai moi lan ghe);
  - P13f-2: khong buoc xay nao phai nhuong khi tho dang RANH; `reserve` chi dung khi tho dang BAN lam tien quyet;
  - ket qua 'none' (khong toi duoc man nang cap) lien tiep -> lui lich theo cap so nhan, khong lap vo ich.
Khong goi thiet bi, khong doc dong ho: nhan `now` tu ngoai.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

CHAIN_GRACE_S = 15 * 60        # tho vua ranh: nha chinh duoc chon truoc trong ngan nay
WAIT_RES_S = 60 * 60           # thieu tai nguyen: thu lai sau
RESERVE_RES_S = 2 * 3600       # ...va giu tai nguyen cho nha chinh toi da bay nhieu (tranh deadlock)
NEED_MAX_S = 12 * 3600         # 16/12: biet so can ma van thieu -> toi da chua nay thi van thu lai (so quan sat sai)
NONE_BASE_S = 5 * 60           # P13-1: 'none' lan 1: 5 phut, nhan doi, tran 1h
NONE_CAP_S = 3600
BUSY_DEFAULT_S = 30 * 60       # dang xay ma khong doc duoc thoi gian con lai


class Status(Enum):
    CHAIN = "chain"                    # vua bat dau 1 nut (nha chinh hoac cong trinh dieu kien)
    WAIT_BUILDER = "wait_builder"      # nha chinh/dieu kien dang xay hoac het tho
    WAIT_RESOURCES = "wait_resources"  # thieu tai nguyen / dieu kien chua xu ly duoc
    UNREACHED = "unreached"            # khong toi duoc man nang cap (none)
    MAXED = "maxed"                    # nha chinh da toi gioi han


@dataclass(frozen=True, slots=True)
class HqPlan:
    status: Status
    at: float
    wake_at: float = 0.0               # sau gio nay moi dang thu lai
    reserve_until: float = 0.0         # truoc gio nay cac buoc xay khac nhuong tho
    none_streak: int = 0
    last_level: int | None = None
    last_note: str = ""
    res_mark: float = 0.0              # R3: tong tai nguyen luc thieu (WAIT_RESOURCES) - tang du thi thu som
    need: dict[str, Any] | None = None           # 16/12: {loai: so can} doc tren man Tang cap (dong do) - du moi mo lai

    def to_json(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d

    @staticmethod
    def from_json(d: Any) -> HqPlan | None:
        try:
            return HqPlan(status=Status(d["status"]), at=float(d["at"]), wake_at=float(d.get("wake_at", 0)),
                          reserve_until=float(d.get("reserve_until", 0)), none_streak=int(d.get("none_streak", 0)),
                          last_level=d.get("last_level"), last_note=str(d.get("last_note", "")),
                          res_mark=float(d.get("res_mark") or 0),
                          need={str(k): int(v) for k, v in (d.get("need") or {}).items()} or None)
        except (KeyError, TypeError, ValueError):
            return None


def need_met(need: dict[str, Any] | None, have: Any) -> bool | None:
    """16/12: True = du moi loai can, False = chac chan thieu 1 loai, None = khong biet (khong co need / thieu so)."""
    if not need or not isinstance(have, dict):
        return None
    unknown = False
    for k, v in need.items():
        h = have.get(k)
        if not isinstance(h, (int, float)):
            unknown = True
            continue
        if h < v:
            return False
    return None if unknown else True


def record(prev: HqPlan | None, result: str, now: float, level: int | None = None,  # noqa: PLR0913, PLR0917
           busy_s: float | None = None, res: float | None = None, need: dict[str, Any] | None = None) -> HqPlan:
    """Cap nhat ke hoach sau mot lan buoc 'upgrade'. result: ket qua cua build.upgrade_here / goto_hq
    ('started' | 'busy' | 'no_builder' | 'blocked' | 'expanded' | 'none' | 'hq_cap' | 'maxed' | 'no_hq')."""
    streak = prev.none_streak if prev else 0
    lv = level if level is not None else (prev.last_level if prev else None)
    if result in ("hq_cap", "maxed"):
        return HqPlan(Status.MAXED, now, last_level=lv, last_note=result)
    if result == "expanded":
        # vua danh phien quan mo rong lanh tho (dieu kien cua nha chinh): thu lai ngay, khong lui lich
        return HqPlan(Status.CHAIN, now, wake_at=now, last_level=lv, last_note=result)
    if result == "started":
        # tho vua nhan viec: nhuong cho nha chinh khi tho ranh lai (khong biet gio -> grace tu bay gio)
        return HqPlan(Status.CHAIN, now, wake_at=now, reserve_until=now + CHAIN_GRACE_S,
                      last_level=lv, last_note=result)
    if result in ("busy", "no_builder"):
        wake = now + (busy_s if busy_s and busy_s > 0 else BUSY_DEFAULT_S)
        return HqPlan(Status.WAIT_BUILDER, now, wake_at=wake, reserve_until=wake + CHAIN_GRACE_S,
                      last_level=lv, last_note=result)
    if result == "blocked":
        return HqPlan(Status.WAIT_RESOURCES, now, wake_at=now + WAIT_RES_S, reserve_until=now + RESERVE_RES_S,
                      last_level=lv, last_note=result, res_mark=float(res or 0), need=need or None)
    # 'none' / 'no_hq' / ket qua la: khong toi duoc man nang cap
    streak += 1
    delay = min(NONE_BASE_S * 2 ** (streak - 1), NONE_CAP_S)
    return HqPlan(Status.UNREACHED, now, wake_at=now + delay, none_streak=streak, last_level=lv, last_note=result)


def should_attempt(plan: HqPlan | None, now: float, res: float | None = None,  # noqa: PLR0911
                   gain_pct: float | None = None, have: Any = None) -> tuple[bool, str]:
    """Buoc 'upgrade' co nen chay luc nay? Chan khi da biet chac chua den luc (UNREACHED dang lui lich).
    R3 (chu du an 13/12; 11-13/12 #3 #4: 'Thieu tai nguyen' ~60 s moi lan, mo lai nha chinh 3-4 lan / gio du ke hoach
    ghi 'thuc day' sau 1 gio): gain_pct dat -> WAIT_RESOURCES chua toi wake_at cung chan, tru khi tong tai nguyen `res`
    da tang >= gain_pct % so voi luc thieu."""
    if plan is None:
        return True, "chua co ke hoach"
    if plan.status is Status.MAXED:
        return False, "nha chinh da toi gioi han"
    if plan.status is Status.WAIT_RESOURCES and plan.need:
        # chu du an 16/12: nho tai nguyen can -> chi mo lai man nang cap khi DU (khong mo lai moi gio de gap "thieu")
        met = need_met(plan.need, have)
        if met:
            return True, "du tai nguyen can " + ", ".join(f"{k} {v}" for k, v in plan.need.items())
        if met is False and now < plan.at + NEED_MAX_S:
            short = {k: v - int(have.get(k) or 0) for k, v in plan.need.items()
                     if isinstance(have.get(k), (int, float)) and have[k] < v}
            return False, "cho du tai nguyen (con thieu " + ", ".join(f"{k} {v}" for k, v in short.items()) + ")"
    if gain_pct is not None and plan.status is Status.WAIT_RESOURCES and now < plan.wake_at:
        if res and plan.res_mark and res >= plan.res_mark * (1 + gain_pct / 100):
            return True, f"tai nguyen tang {plan.res_mark:.0f} -> {res:.0f}"
        return False, f"thieu tai nguyen, cho {(plan.wake_at - now) / 60:.0f} phut"
    if plan.status is Status.UNREACHED and now < plan.wake_at:
        mins = (plan.wake_at - now) / 60
        return False, f"khong toi duoc man nang cap {plan.none_streak} lan, lui lich {mins:.0f} phut"
    return True, plan.status.value


def reserve(plan: HqPlan | None, now: float, idle_builders: int | None) -> tuple[bool, str]:
    """"Nhuong tho cho nha chinh" - P13f-2 (chu du an t90u 26/11): KHONG bao gio bo qua xay khi tho dang RANH (hoac chua
    doc duoc). Chi dung khi het tho ranh va tho dang lam nha chinh / tien quyet cua no (CHAIN, WAIT_BUILDER)."""
    if idle_builders is None or idle_builders > 0 or plan is None:
        return False, ""
    if plan.status in (Status.CHAIN, Status.WAIT_BUILDER) and now < max(plan.reserve_until, plan.wake_at):
        return True, f"tho dang lam nha chinh / tien quyet ({plan.status.value})"
    return False, ""


def after_construct(plan: HqPlan, now: float) -> HqPlan:
    """Vua xay cong trinh moi. UNREACHED (nut 'Nhay' dan toi cong trinh chua co) -> het ly do lui lich: thu lai ngay."""
    if plan.status is not Status.UNREACHED:
        return plan
    return HqPlan(Status.CHAIN, now, wake_at=now, none_streak=0, last_level=plan.last_level,
                  last_note="after_construct")


# ---------- P4 (PM 2026-11-23): muc tieu nha chinh cho farm (len 9 roi 15) ----------
DEFAULT_TARGETS = (9, 15)


def next_target(level: int | None, targets: Iterable[Any] | None = DEFAULT_TARGETS) -> int | None:
    """Muc tieu nha chinh ke tiep (> cap hien tai), None neu da qua het muc tieu / chua biet cap."""
    if level is None:
        return None
    for t in sorted(int(x) for x in targets or ()):
        if level < t:
            return t
    return None


def hq_rush(level: int | None, targets: Iterable[Any] | None = DEFAULT_TARGETS) -> bool:
    """Dang 'day nha chinh' (cap < muc tieu cuoi): nhiem vu xay nha chinh duoc lam truoc, cong trinh khac sau."""
    return next_target(level, targets) is not None
