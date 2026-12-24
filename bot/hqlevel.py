"""P13i: CONG DUY NHAT ghi cap nha chinh (state.json `hq_level` + fact `hq_level`).

26/11: #2/#3 doc cap 7 luc 15:14/15:17, sau do man nang cap ghi thang 6 vao state (khong qua kiem tra nao, khong co
dong log). Luat (moi nguon doc deu di qua record):
  - chua biet cap cu: nhan; bang cap cu / +1: nhan (P13d);
  - nhay len > 1: can >= 2 lan doc co nhan trong cung 1 dot (P13d);
  - GIAM: khong bao gio tu 1 lan doc. Can >= 2 lan doc KHOP NHAU tu man chi tiet nha chinh (bang sau khi cham avatar co
    nhan "Xuong kien truc", hoac man nang cap co title_hq) - cung 1 dot, hoac 2 lan mo man cach nhau <= 24 gio (fact
    hq_low_pending); co lan doc >= cap cu chen vao -> dem lai. Ghi xuong thi log WARNING.
"""
import logging
import time

log = logging.getLogger("aow")
KEY = "hq_level"
PENDING = "hq_low_pending"          # {"lv", "n", "at", "src"}: cap thap hon da doc duoc, chua du 2 lan
PENDING_TTL_S = 24 * 3600
NEWBIE_HQ = 8           # nha chinh 7 -> 8 la het giai doan tan thu (bot/novice_popup.py)
MAX_HQ = 30             # cap toi da cua game: doc ra so lon hon (411, 2411) = OCR sai
# P14: thay doi KHONG HOP LY so voi cap dang luu: tut tu >= 8 xuong 1-4 ("11" doc thanh "1"), hoac nhay >= 10 cap
COLLAPSE_FROM, COLLAPSE_TO = 8, 4
LEAP_FROM, LEAP = 5, 10
COLLAPSE_READS = 4      # tut sau chi nhan khi doc lai o dot KHAC van ra y vay (1 dot toi da 3 lan doc)


def unfinished(done, hq):
    """Ham thuan: tai khoan con dang tan thu? Chua biet cap nha chinh, hoac chua xong tan thu va cap < 8."""
    return hq is None or (not done and hq < NEWBIE_HQ)


def collapse(prev, lv):
    return prev is not None and prev >= COLLAPSE_FROM and lv <= COLLAPSE_TO


def sane(prev, lv):
    """Ham thuan: 1 lan doc `lv` co dung duoc khong (so voi cap dang luu `prev`)? Tut sau xet rieng o record()."""
    if lv is None or not 1 <= lv <= MAX_HQ:
        return False
    return not (prev is not None and prev >= LEAP_FROM and lv - prev >= LEAP)


def judge_hq(prev, reads):
    """P13d-4 (live6c #5: ca luot HQ=4, cuoi luot doc 'cap 7' -> ghi 4->7 sai). Ham thuan. reads = [(cap, co_nhan), ...]
    (cac lan doc doc lap). -> cap duoc ghi | None (khong ghi, giu cap cu).
    - chua biet cap cu: nhan lan doc dau co so.
    - bang cap cu: ok. +1 cap: ok. Nhay > +1: chi nhan khi >= 2 lan doc trung nhau, deu co nhan.
    - GIAM (P13i): them dieu kien MOI lan doc trong dot deu ra dung cap do."""
    got = [(lv, lab) for lv, lab in reads if lv]
    if not got:
        return None
    for lv, _lab in got:
        if prev is None or lv in (prev, prev + 1):
            return lv
        if len([g for g in got if g[0] == lv and g[1]]) >= 2 and (lv > prev or all(g[0] == lv for g in got)):
            return lv
    return None


def note_hq(m, idx, prev, lv, targets=None):
    """P4: lich su cap nha chinh (fact 'hq_history' [[ts, cap], ...]) de do tieu chi 'moi farm len >= 1 cap / ngay'."""
    from aowbot.domain import hqplan as dom
    hist = m.fact(idx, "hq_history") or []
    if not hist or hist[-1][1] != lv:
        hist = ([*hist, [time.time(), lv]])[-60:]
        m.set_fact(idx, "hq_history", hist)
        t = dom.next_target(lv, targets or dom.DEFAULT_TARGETS)
        log.info("Nha chinh: cap %s -> %s (muc tieu ke tiep %s)", prev, lv, t or "da dat het")
    return hist


def stored(ctx):
    """Cap dang luu: lon nhat giua memory.db va state.json (hai noi lech nhau thi khong tin so thap) | None."""
    idx = ctx.dev.idx
    vals = []
    m = getattr(ctx, "mem", None)
    if m is not None:
        vals.append(m.fact(idx, KEY))
    inst = getattr(getattr(ctx, "store", None), "inst", None)
    if inst is not None:
        vals.append(inst(idx).get(KEY))
    nums = [int(v) for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool) and 1 <= v <= MAX_HQ]
    return max(nums) if nums else None


def lowers(new, old):
    """Ham thuan: ghi `new` de len `old` la HA cap?"""
    return isinstance(new, (int, float)) and isinstance(old, (int, float)) and new < old


def _pending(m, idx, lv, now):
    """So lan da doc ra dung cap `lv` (thap hon) truoc day, con han."""
    p = m.fact(idx, PENDING) if m is not None else None
    if isinstance(p, dict) and p.get("lv") == lv and now - float(p.get("at") or 0) <= PENDING_TTL_S:
        return int(p.get("n") or 0)
    return 0


def _set_pending(m, idx, value):
    if m is not None and (value is not None or m.fact(idx, PENDING) is not None):
        m.set_fact(idx, PENDING, value)


def _commit(ctx, prev, lv):
    idx = ctx.dev.idx
    store, m = getattr(ctx, "store", None), getattr(ctx, "mem", None)
    if store is not None:
        store.update(idx, hq_level=lv)
    if m is not None:
        if prev is not None and prev != lv:
            m.set_fact(idx, "hq_level_changed_at", time.time())   # R4: learngap bo lich su cu khi nha chinh doi cap
        m.set_fact(idx, KEY, lv)
        note_hq(m, idx, prev, lv, (ctx.cfg.get("build") or {}).get("hq_targets"))


def record(ctx, reads, source):
    """Xet 1 dot doc cap nha chinh tu `source` va ghi neu hop le. reads = [(cap, co_nhan)], co_nhan = chac chan la man chi
    tiet nha chinh. -> cap vua duoc ghi (hoac xac nhan lai) | None (khong ghi, giu cap cu)."""
    got = [(int(lv), bool(lab)) for lv, lab in reads if lv]
    if not got:
        return None
    idx, m, now = ctx.dev.idx, getattr(ctx, "mem", None), time.time()
    prev = stored(ctx)
    bad = sorted({lv for lv, _ in got if not sane(prev, lv)})
    if bad:
        log.warning("Nha chinh may %d: BO lan doc %s (%s) - vo ly so voi cap dang luu %s", idx, bad, source, prev)
        got = [(lv, lab) for lv, lab in got if sane(prev, lv)]
        if not got:
            return None
    if prev is not None and all(lv < prev for lv, _ in got):
        values = {lv for lv, _ in got}
        if len(values) != 1:
            _set_pending(m, idx, None)
            log.info("Nha chinh may %d: doc %s < cap dang luu %d, khong khop nhau - giu %d", idx, sorted(values), prev, prev)
            return None
        lv = values.pop()
        total = _pending(m, idx, lv, now) + sum(lab for _, lab in got)
        need = COLLAPSE_READS if collapse(prev, lv) else 2
        if total < need:
            _set_pending(m, idx, {"lv": lv, "n": total, "at": now, "src": source} if total else None)
            log.info("Nha chinh may %d: doc cap %d < cap dang luu %d (%s) - CHUA ghi (%d/%d lan doc chi tiet khop)", idx,
                     lv, prev, source, total, need)
            return None
        _set_pending(m, idx, None)
        log.warning("Nha chinh may %d: HA cap %d -> %d (%d lan doc chi tiet khop nhau, nguon cuoi: %s)", idx, prev, lv,
                    total, source)
        _commit(ctx, prev, lv)
        return lv
    if prev is not None and any(lv >= prev for lv, _ in got):
        _set_pending(m, idx, None)      # co lan doc khong thap hon -> bo bang chung 'ha cap' cu
    lv = judge_hq(prev, got)
    if lv is not None:
        _commit(ctx, prev, lv)
    return lv


HQ_CHECKED = "hq_checked"


def check_hq_once(ctx):
    """19/12 (#11 nha chinh 25 luu thanh 2 vi OCR roi chu so): moi tai khoan doc lai cap nha chinh o bang Thong tin Chi huy
    truong 1 lan, TRUOC cac buoc xay. Doc khong duoc -> lan ghe sau thu lai."""
    m = getattr(ctx, "mem", None)
    if m is None or not ctx.cfg.get("observe", {}).get("read_hq", True) or m.fact(ctx.dev.idx, HQ_CHECKED):
        return
    try:
        from bot.modules import observe
        before = stored(ctx)
        lv = observe.read_hq(ctx, every_h=0)
        if lv and (lv != before or lv >= 5):      # giu nguyen cap qua thap = chua chac, lan sau doc lai
            m.set_fact(ctx.dev.idx, HQ_CHECKED, time.time())
    except Exception as e:      # noqa: BLE001 - khong de viec doc lai lam hong luot ghe
        log.warning("Kiem lai cap nha chinh: loi %s", e)
