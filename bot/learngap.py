"""R4 (chu du an duyet 13/12 "bot tu hoc thong minh hon"): gian buoc gia tri thap theo lich su chay CUA TUNG TAI KHOAN.

Luat thuan o aowbot.domain.stepvalue.learned_gap; day chi doc bang runs + cau hinh `learned_gap`, quyet dinh cho runner.
Buoc thuoc luat cung (khien, ngay chien tranh, tan thu, thu thap, quan sat, cham do...) va buoc stepgate dang quan ly
khong bi gian. Nha chinh doi cap -> khong gian (nhiem vu / cong trinh moi). shadow: chi ghi log "lẽ ra đã giãn"."""
import logging
import time

from aowbot.domain import stepvalue

log = logging.getLogger("aow")


def check(mem, idx, step, cfg, now=None):
    """-> GapDecision (skip True = bo buoc lan nay)."""
    now = now or time.time()
    c = stepvalue.gap_cfg((cfg or {}).get("learned_gap"))
    sg = (cfg or {}).get("stepgate") or {}
    gated = sg.get("enabled", True) and step in (sg.get("steps") or [])
    if not c["enabled"] or not mem or step in c["exempt"] or gated:
        return stepvalue.GapDecision(False)
    if step == "train" and _training_due(mem, idx, cfg, now):
        return stepvalue.GapDecision(False, "me linh da xong / chua dat muc tieu")
    rows = mem.query("SELECT started, dur, verdict FROM runs WHERE inst=? AND step=? ORDER BY started DESC LIMIT ?",
                     (idx, step, int(c["window"])))
    d = stepvalue.learned_gap([tuple(r) for r in rows], now, c)
    if d.skip and _hq_changed(mem, idx, rows):
        return stepvalue.GapDecision(False, "nha chinh vua doi cap")
    if d.skip and c.get("shadow"):
        log.info("(bong) le ra da gian buoc %s: %s", step, d.why)
        return stepvalue.GapDecision(False, d.why, d.gap_min)
    return d


def _training_due(mem, idx, cfg, now):
    """01/01: me linh xong sau lan chay cuoi, hoac tai khoan con muc huan luyen chua dat -> khong gian buoc train."""
    from bot.modules import legions, train
    want = train.goal(cfg)
    if want and train.goal_pending(mem, idx, want, now):
        return True
    r = mem.query("SELECT MAX(started) FROM runs WHERE inst=? AND step='train'", (idx,))
    last = float((r[0][0] if r else 0) or 0)
    return any(last < e <= now for e in legions.batch_ends(mem, idx))


def _hq_changed(mem, idx, rows):
    """Nha chinh doi cap sau lan chay cu nhat trong cua so -> lich su cu khong con dung."""
    try:
        at = mem.fact(idx, "hq_level_changed_at")
        oldest = min(float(r[0]) for r in rows if r and r[0])
        return bool(at) and float(at) > oldest
    except (TypeError, ValueError):
        return False
