"""C1 (docs/strategy/ml-chinh-xac.md, chu du an duyet 2026-11-29): do THANH CONG CUA BUOC, khong phai cua cu cham.

Ham thuan. Moi lan chay 1 buoc (1 dong bang runs) duoc cham 1 trong 4 nhan:
  ok    - dat muc tieu: buoc tra ve so viec > 0, HOAC trong luc chay co su kien muc tieu (qua nhan duoc, cham do mat
          sau cu cham, cong trinh bat dau, quan doan xuat chinh, khien kiem lai duoc ... - `goals`)
  idle  - khong co viec: khong dat muc tieu va khong cham gi ngoai dieu huong / dong popup (NAV_TAPS) / mo, xem
          (PROBE_RX), hoac buoc chi kiem tra (CHECK_STEPS)
  fail  - da cham (co mo man, thu lam) nhung khong dat muc tieu nao -> cho C2 tim "cho re that bai"
  err   - buoc loi / ket (runner bat exception, watchdog)

Ti le thanh cong cua buoc = ok / (ok + fail): chi tinh lan co thu lam, khong phat buoc vi "khong co viec".
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from types import MappingProxyType

OK, IDLE, FAIL, ERR = "ok", "idle", "fail", "err"
VERDICTS = (OK, IDLE, FAIL, ERR)

# buoc chi doc / kiem tra: cham de mo bang doc so ma khong lam gi la binh thuong (khong phai that bai)
CHECK_STEPS = frozenset({"observe", "shield", "teams", "warday"})

# cham chi DIEU HUONG / DONG (ve thanh pho, ra the gioi, Back, dong popup): khong tinh la "da thu lam viec"
NAV_TAPS = frozenset({"common/btn_to_world", "common/btn_to_city", "common/btn_back", "key_back", "back_out",
                      "common/btn_close", "common/btn_x", "common/btn_x_small", "common/btn_x_red",
                      "common/tap_to_continue", "common/tap_to_close", "common/btn_cancel_exit"})
NAV_CALLERS = ("ctx.", "runner.", "nav.")


def is_nav(who: str | None) -> bool:
    """Cham dieu huong / dong popup (ten anh mau hoac 'module.ham' goi cham)."""
    if not who:
        return False
    if who in NAV_TAPS or who.startswith(NAV_CALLERS):
        return True
    return who.endswith((".ensure_city", ".close_popups", ".back_out"))


# C2 (30/11): cham chi MO / XEM (mo bang, chuyen tab, mo the tinh nang, tim kiem) cung khong phai "thu lam viec":
# mo bang nhiem vu thay khong co gi nhan = khong co viec (truoc day 278/472 lan "that bai" cua quests la vay)
PROBE_RX = re.compile(r"^(btn_)?(open|tab|card|search|select_tab|type_level)")


def is_probe(who: str | None) -> bool:
    """Cham mo / xem: doan cuoi cua ten anh mau ('daily/open_1', 'play/btn_open', 'gather/btn_search_go') hoac ham
    ('gather.select_tab', 'play.open_menu')."""
    if not who:
        return False
    return bool(PROBE_RX.match(re.split(r"[/.]", who)[-1]))


def is_work(who: str | None) -> bool:
    """Cham THU LAM VIEC = khong phai dieu huong / dong popup, khong phai mo / xem."""
    return bool(who) and not is_nav(who) and not is_probe(who)


# su kien muc tieu Ctx tu ghi (ctx.goal) - ten hien tren web
GOAL_NAMES = MappingProxyType({
    "reward": "quà nhận được",
    "dot": "chấm đỏ mất",
    "build": "công trình bắt đầu",
    "march": "quân đoàn xuất chinh",
    "research": "nghiên cứu bắt đầu",
    "train": "huấn luyện bắt đầu",
    "shield": "khiên kiểm lại được",
    "hero": "tướng được nâng",
})


_ZERO = frozenset({"", "0", "0.0", "none", "null", "false", "skip", "skipped"})


def _work_str(s: str) -> int:
    s = s.strip()
    if s[:1] in "{[":
        try:
            return work(json.loads(s))
        except ValueError:
            return 0
    if s.lower() in _ZERO:
        return 0
    try:
        return max(0, int(float(s)))
    except ValueError:
        return 1           # chuoi khac ("true", ten ket qua) = co lam gi do


def work(ret: object) -> int:
    """So viec buoc tu bao (gia tri tra ve cua run, hoac chuoi JSON trong bang runs). Dict -> tong cac so > 0."""
    if ret is None or isinstance(ret, bool):
        n = int(bool(ret))
    elif isinstance(ret, (int, float)):
        n = max(0, int(ret))
    elif isinstance(ret, Mapping):
        n = sum(work(v) for v in ret.values() if not isinstance(v, (Mapping, list, tuple)))
    elif isinstance(ret, (list, tuple, set)):
        n = len(ret)
    else:
        n = _work_str(str(ret))
    return n


def judge(step: str, result: str | None, ret: object, taps: int, goals: Mapping[str, int] | None = None) -> str:
    """-> OK / IDLE / FAIL / ERR cho 1 lan chay buoc. taps = so cham THU LAM VIEC (is_work)."""
    if result in ("err", "stuck"):
        return ERR
    if work(ret) + sum(max(0, int(v or 0)) for v in (goals or {}).values()) > 0:
        return OK
    if taps <= 0 or step in CHECK_STEPS:
        return IDLE
    return FAIL


def summarize(rows: Iterable[tuple[str, str | None]]) -> list[dict]:
    """rows: (buoc, nhan). -> moi buoc: so lan theo nhan + ti le thanh cong ok/(ok+fail), thap nhat truoc."""
    acc: dict[str, dict[str, int]] = {}
    for step, v in rows:
        if not step or step.startswith("_") or v not in VERDICTS:
            continue
        a = acc.setdefault(step, dict.fromkeys(VERDICTS, 0))
        a[v] += 1
    out = []
    for step, a in acc.items():
        tried = a[OK] + a[FAIL]
        out.append({"step": step, "runs": sum(a.values()), **a,
                    "success_pct": round(100.0 * a[OK] / tried, 1) if tried else None})
    return sorted(out, key=lambda r: (r["success_pct"] is None, r["success_pct"] if r["success_pct"] is not None
                                      else 0.0, -r["runs"]))
