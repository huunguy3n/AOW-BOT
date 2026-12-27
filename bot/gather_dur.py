"""Tri nho thoi gian THU THAP theo (loai mo, cap mo, tab quan doan) - chu du an 11/12.
Thoi gian thu thap khac nhau theo vi tri mo / cap mo / quan doan dieu dong -> chi la THAM KHAO: bot du doan gio thu thap xong
cua doi dang di toi mo (khong can ghe luc doi toi mo de doc gio) va hen ghe lai luc doi ve. Doc thuc te (observe) luon thang."""
import statistics
import time

from aowbot.domain import gathertime

WINDOW_S = 14 * 86400
MIN_SAMPLES = 2
RATE_CONF = 0.7                  # do tin khi tinh theo he so da lap lai (>= marches.CONFIDENT)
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
        cur = mem._exec("INSERT OR IGNORE INTO gather_secs(inst, at, depart, rtype, level, tab, load, secs, heroes) "
                        "VALUES (?,?,?,?,?,?,?,?,?)",
                        (inst, now, round(float(m["depart_at"])), m["type"], int(m["level"]), tab_key(m.get("tab")),
                         m.get("load"), round(secs), m.get("heroes")))
        n += 1 if cur is not None and cur.rowcount else 0
    return n


def cap_of(caps, rtype, level):
    """Tru luong mo day (gather.mine_caps) | None."""
    row = (caps or {}).get(rtype) or []
    lv = int(level or 0)
    return row[lv - 1] if 1 <= lv <= len(row) else None


def samples(mem, inst, caps, now=None):
    """Mau cu -> moi cua tai khoan (domain.gathertime.Sample)."""
    rows = mem.query("SELECT rtype, level, tab, secs, heroes FROM gather_secs WHERE inst=? AND at>? ORDER BY depart",
                     (inst, (now or time.time()) - WINDOW_S)) or []
    return [gathertime.Sample(t, cap_of(caps, t, lv), secs, tab, h) for t, lv, tab, secs, h in rows if cap_of(caps, t, lv)]


def rate_predict(mem, inst, rtype, level, tab, caps, heroes=None, amount=None, now=None):
    """(giay, co so, do tin) | None: tru luong / toc do da hoc. 'goc' = chua biet he so -> do tin thap."""
    p = gathertime.predict(samples(mem, inst, caps, now), rtype, amount or cap_of(caps, rtype, level), tab_key(tab), heroes)
    return (p[0], p[1], 0.5 if p[1] in ("goc", "tai khoan") else RATE_CONF) if p else None


def fitter(mem, inst, caps, now=None):
    """-> ham fit cho marches.link_dispatches: (lan gui, giay thu thap) -> lech | None."""
    sm = samples(mem, inst, caps, now)
    memo = {}

    def fit(d, secs):
        t = d.get("type")
        if t not in memo:
            memo[t] = gathertime.known_coefs(sm, t)
        return gathertime.fit_error(memo[t], t, d.get("amount") or cap_of(caps, t, d.get("level")), secs)
    return fit


def predict(mem, inst, rtype, level, tab, now=None):
    """(secs, n, co_so) | None - cach cu (trung vi), chi con dung cho mo khong co trong bang tru luong."""
    now = now or time.time()
    rows = mem.query("SELECT rtype, level, tab, secs FROM gather_secs WHERE inst=? AND at>?", (inst, now - WINDOW_S)) or []
    return pick_secs([tuple(r) for r in rows], rtype, int(level), tab)


def annotate(mem, inst, marches, caps=None):
    """Doi DANG DI toi mo, hoac dang thu thap ma khong doc duoc dong ho -> them pred_done = toi mo + thoi gian thu thap
    (+ return_at de web hien). Lich ghe dung gio nay, khong ghe luc toi mo de doc."""
    for m in marches or []:
        st = m.get("state")
        if not (st == "marching" or (st == "gathering" and not m.get("gather_done"))) or not (m.get("type") and m.get("level")):
            continue
        arr = m.get("arrive_at") or (m["depart_at"] + m["travel"] if m.get("depart_at") and m.get("travel") else None)
        if not arr:
            continue
        p = rate_predict(mem, inst, m["type"], m["level"], m.get("tab"), caps, m.get("heroes"), m.get("amount"))
        if p:
            m["pred_basis"] = p[1]
            if p[2] > 0.5 and (st == "marching" or m.get("link") == "sure"):
                m["pred_conf"] = p[2]
        else:
            p = predict(mem, inst, m["type"], m["level"], m.get("tab"))
            if not p:
                from bot.war_recall import MINE_MAX_S, MINE_S
                p = (MINE_S.get(int(m["level"]), MINE_MAX_S), 0, "bang")
            m["pred_basis"] = p[2]
        m["pred_done"] = float(arr) + p[0]
        if m.get("travel"):
            m["pred_return"] = m["pred_done"] + float(m["travel"])
    return marches
