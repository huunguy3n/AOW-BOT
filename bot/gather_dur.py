"""Tri nho thoi gian THU THAP theo (loai mo, cap mo, tab quan doan) - chu du an 11/12.
Thoi gian thu thap khac nhau theo vi tri mo / cap mo / quan doan dieu dong -> chi la THAM KHAO: bot du doan gio thu thap xong
cua doi dang di toi mo (khong can ghe luc doi toi mo de doc gio) va hen ghe lai luc doi ve. Doc thuc te (observe) luon thang."""
import statistics
import time

WINDOW_S = 14 * 86400
MIN_SAMPLES = 2
SANE = (60.0, 12 * 3600.0)       # giay: ngoai khoang nay la doc sai


def sample_secs(m):
    """Ham thuan: hang quan doan DANG THU THAP da gan voi lan gui (depart_at, travel, type, level) -> thoi gian thu thap (giay)
    = gather_done - (xuat phat + thoi gian di). None neu thieu so lieu / vo ly."""
    if m.get("state") != "gathering" or m.get("link") != "sure":     # 19/12: chi hoc tu doi biet chac la lan gui nao
        return None
    done, dep, tr = m.get("gather_done"), m.get("depart_at"), m.get("travel")
    if not (done and dep and tr and m.get("type") and m.get("level")):
        return None
    secs = float(done) - (float(dep) + float(tr))
    return secs if SANE[0] <= secs <= SANE[1] else None


def tab_key(tab):
    """Tab quan doan -> khoa: so tab ('1'..'5') | 'cur' (giu doi hinh dang chon, khong biet so) | 'rec' (de xuat)."""
    if tab in (None, "keep"):
        return "cur"
    if tab == "recommended":
        return "rec"
    return str(tab)


def pick_secs(rows, rtype, level, tab):
    """Ham thuan: rows [(rtype, level, tab, secs)] -> (secs, n, co_so) | None. Khop ca 3 truoc, roi (loai, cap), roi (loai)."""
    tk = tab_key(tab)
    for label, ok in (("tab", lambda r: r[0] == rtype and r[1] == level and r[2] == tk),
                      ("cap", lambda r: r[0] == rtype and r[1] == level),
                      ("loai", lambda r: r[0] == rtype)):
        v = [r[3] for r in rows if ok(r)]
        if len(v) >= MIN_SAMPLES:
            return statistics.median(v), len(v), label
    return None


def record(mem, inst, marches, now=None):
    """Ghi moi mau thoi gian thu thap (1 lan / lan gui). Loi -> bo qua."""
    now = now or time.time()
    n = 0
    for m in marches or []:
        secs = sample_secs(m)
        if secs is None:
            continue
        cur = mem._exec("INSERT OR IGNORE INTO gather_secs(inst, at, depart, rtype, level, tab, load, secs) "
                        "VALUES (?,?,?,?,?,?,?,?)",
                        (inst, now, round(float(m["depart_at"])), m["type"], int(m["level"]), tab_key(m.get("tab")),
                         m.get("load"), round(secs)))
        n += 1 if cur is not None and cur.rowcount else 0
    return n


def predict(mem, inst, rtype, level, tab, now=None):
    """(secs, n, co_so) | None - du doan thoi gian thu thap cho lan gui cua may nay."""
    now = now or time.time()
    rows = mem.query("SELECT rtype, level, tab, secs FROM gather_secs WHERE inst=? AND at>?", (inst, now - WINDOW_S)) or []
    return pick_secs([tuple(r) for r in rows], rtype, int(level), tab)


def annotate(mem, inst, marches):
    """Hang quan doan DANG DI toi mo (da biet toi luc nao) -> them pred_done = toi + thoi gian thu thap du doan (neu co du mau).
    Lich ghe lai dung gio nay thay vi ghe luc toi mo de doc."""
    for m in marches or []:
        if m.get("state") != "marching" or not m.get("arrive_at") or not (m.get("type") and m.get("level")):
            continue
        p = predict(mem, inst, m["type"], m["level"], m.get("tab"))
        if p:
            m["pred_done"] = float(m["arrive_at"]) + p[0]
            m["pred_n"], m["pred_basis"] = p[1], p[2]
    return marches
