"""Ngay chien tranh: thu quan dang o mo ve truoc 0h UTC (chu du an 26/12/2026: "linh o ngoai mo se bi tan cong").

Cua so chien tranh mo truoc gio G `warday.lead_h` gio. Trong cua so, dau moi luot ghe: dong "Dang thu thap" nao tu ve sau
gio G (tru `recall_margin_min`) -> nut quay ve -> "Xac nhan". Dong "Dang tro ve" / tap ket / tinh bao: khong dung.
Ham thuan: late_rows, late_marches, too_long.
"""
import json
import logging
import re
import time

from aowbot.domain import marches
from bot import ocr, scheduler

log = logging.getLogger("aow")

RECALL_X = 173                 # nut quay ve cua moi dong (x ~190 mep phai)
ROWS_Y = (187, 231, 275, 319, 363)      # tam dong 1..5
CONFIRM_RX = re.compile(r"quay\s*v", re.I)
TRAVEL_S = 1200                # chua biet thoi gian di -> coi nhu 20 phut
RETRY_S = 600                  # lich: thu lai toi da moi 10 phut
AT_FACT = "war_recall_at"
ALLY = "ally"                  # mo lien minh: chu du an 26/12 cho di trong ngay chien tranh -> khong goi ve


def deadline(mem, idx, cfg, now):
    """Moc quan phai co mat o nha (gio G - le an toan) khi cua so chien tranh dang mo | None."""
    c = scheduler.war_cfg(cfg)
    if not c["enabled"] or not mem:
        return None
    w = scheduler.war_window(mem, idx, cfg, now)
    return w.day - float(c.get("recall_margin_min") or 0) * 60 if w else None


def ally_rows(rows, st, now):
    """Chi so cac dong la doi o Mo lien minh (gan dong voi lan gui da ghi, luat link_dispatches)."""
    ms = []
    for r in rows:
        m, rem = {"state": r.get("state")}, r.get("remaining")
        if rem is not None:
            m[{"marching": "arrive_at", "gathering": "gather_done"}.get(m["state"], "return_at")] = now + rem
        ms.append(m)
    got = marches.link_dispatches(ms, st.get("dispatches") or [], st.get("marches") or [], now)
    return {i for i, h in enumerate(got) if h and h[0].get("type") == ALLY}


def late_rows(rows, travels, now, dead):
    """rows: [{'state', 'remaining'}] doc tren man; travels: thoi gian di cua cac doi dang thu thap da biet. -> chi so dong
    dang thu thap ma tu ve sau `dead` (khong doc duoc dong ho -> coi la muon)."""
    t = max([x for x in travels if x] or [TRAVEL_S])
    return [i for i, r in enumerate(rows) if r.get("state") == "gathering"
            and (r.get("remaining") is None or now + r["remaining"] + t > dead)]


def seen_marches(mem, idx):
    """Cac doi trong lan quan sat gan nhat (memory.db) | []."""
    try:
        r = mem.query("SELECT marches FROM observations WHERE inst=? AND marches IS NOT NULL ORDER BY at DESC LIMIT 1", (idx,))
        return json.loads(r[0][0]) if r else []
    except (ValueError, TypeError, AttributeError):
        return []


def late_marches(seen, now, dead):
    """Tu lan quan sat truoc: co doi thu thap nao ve sau `dead` khong (de lich keo may len)."""
    for m in seen or []:
        if m.get("type") in (None, ALLY) or m.get("state") not in ("gathering", "marching"):
            continue
        back = m.get("return_at") or (m.get("pred_done") or 0) + (m.get("travel") or 0)
        if (back or 0) > max(dead, now):
            return True
    return False


MINE_S = {1: 1800, 2: 3600, 3: 5400, 4: 7200, 5: 11400}     # du phong: thoi gian vet can mo theo cap (gather_secs 19-26/12)
MINE_MAX_S = 18000             # cap 6-8: thuong 3,5-4,5 gio


def next_deadline(mem, idx, cfg, now):
    """Gio G ke tiep (tru le) trong 12 gio toi | None - de chan gui doi ve muon TRUOC khi cua so mo."""
    c = scheduler.war_cfg(cfg)
    if not c["enabled"] or not mem:
        return None
    days = [d for d in scheduler.war_days(mem, idx, cfg, now) if now < d <= now + 43200]
    return min(days) - float(c.get("recall_margin_min") or 0) * 60 if days else None


def too_long(level, now, dead, travel=None, secs=None):
    """Mo cap `level`: gui bay gio thi ve sau `dead`? secs: thoi gian vet mo da hoc (None -> bang du phong)."""
    if dead is None:
        return False
    return now + (secs or MINE_S.get(level, MINE_MAX_S)) + 2 * (travel or TRAVEL_S) > dead


def recall_row(ctx, y):
    """Bam nut quay ve cua dong o do cao y -> "Xac nhan". -> True khi da goi ve."""
    ctx.dev.tap(RECALL_X, y)
    time.sleep(1.5)
    img = ctx.shot()
    ok = ctx.v.find(img, "common/btn_confirm")
    if not ok or not CONFIRM_RX.search(ocr.text(img, (60, 400, 420, 80), scale=2, psm=6)):
        ctx.save_debug("war_recall_dialog")
        log.warning("Goi quan ve: bam quay ve khong ra hop thoai xac nhan - dung")
        ctx.back_out()
        return False
    ctx.tap(ok[0], ok[1], wait=2.5, tpl="common/btn_confirm")
    return True


def run(ctx, now=None):
    """-> so quan doan da goi ve."""
    now = now or time.time()
    mem, idx = getattr(ctx, "mem", None), ctx.dev.idx
    dead = deadline(mem, idx, ctx.cfg, now)
    if dead is None:
        return 0
    store = getattr(ctx, "store", None)
    st = (store.inst(idx) if store else None) or {}
    known = [m.get("travel") for m in st.get("marches") or [] if m.get("type")]
    ctx.ensure_world()
    time.sleep(1.0)
    n = 0
    for _ in range(len(ROWS_Y)):
        mv = ctx.read_marches()
        rows = ocr.marches(ctx.shot(), min(mv[0], len(ROWS_Y))) if mv and mv[0] else []
        ally = ally_rows(rows, st, time.time())
        late = [i for i in late_rows(rows, known, time.time(), dead) if i not in ally]
        if not late:
            break
        y = ROWS_Y[late[0]]
        log.info("Ngay chien tranh: doi dong %d dang thu thap (con %s s) ve sau %s -> goi ve", late[0] + 1,
                 rows[late[0]].get("remaining"), time.strftime("%H:%M", time.localtime(dead)))
        if not recall_row(ctx, y):
            break
        n += 1
    mem.set_fact(idx, AT_FACT, time.time())
    if n:
        log.info("Ngay chien tranh: da goi %d quan doan thu thap ve", n)
    ctx.ensure_city()
    return n
