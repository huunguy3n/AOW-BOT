"""Quan sat cuoi moi luot: tai nguyen thanh tren + danh sach hanh quan -> ghi vao state cho web.

Thoi gian tuyet doi (epoch) de web tu dem nguoc:
  marching  : arrive_at   (toi mo), gather_done/return_at chua biet
  gathering : gather_done (thu thap xong), return_at = gather_done + thoi gian di (uoc tinh)
  returning : return_at
"""
import re, time, logging
import cv2, numpy as np
from bot import build, gather_dur, hqlevel, mapwait, ocr, queues, rebelmap
from bot.hqlevel import judge_hq, note_hq  # noqa: F401 - P13i: luat o bot.hqlevel, giu ten cu
from aowbot.domain import belief, marches
from aowbot.domain.marches import link_dispatches

log = logging.getLogger("aow")


def remember(mem, idx, info, now):
    """Ghi tri nho (A1): moi doi dang di -> timer march:<i> = luc doi ve thanh (ranh lai).
    Doi dang thu thap ma chua biet thoi gian di -> lay luc thu thap xong (conf thap, som hon thuc te = an toan).
    Doi dang toi mo -> chua biet bao gio ve: khong dat timer (lich dung tran max_gap)."""
    mem.clear_timers(idx, "march:")
    mem.clear_timers(idx, "arrive:")
    for t in marches.timers_from_rows(info.get("marches") or []):   # luat o aowbot.domain.marches
        mem.set_timer(idx, f"{t.kind}:{t.index}", t.due_at, t.source, t.confidence)
    for k in ("march_total", "march_used", "resources", "last_travel"):
        if info.get(k) is not None:
            mem.set_fact(idx, k, info[k])
    mem.set_fact(idx, "observed_at", now)


HQ_ROI = (160, 758, 180, 22)  # dong "Cap Xuong kien truc: N" trong man Thong tin Chi huy truong (cham avatar)


def parse_hq(text):
    # OCR hay doc sai chu ("truc" -> "tric") -> chi dua vao so sau dau ':' (lan loi #0 2026-11-19 08:43)
    m = re.search(r"[:;]\s*(\d{1,2})\b", text or "") or re.search(r"tr\S{0,2}c\s*(\d{1,2})\b", text or "", re.I)
    return int(m.group(1)) if m else None


HQ_DIGIT_ROI = (280, 758, 60, 22)  # phan "truc: N" - doc rieng chu so khi dong day du doc hong


def ocr_hq_ex(img):
    """-> (cap | None, co_nhan, text). co_nhan: dong doc duoc co chu "Xuong kien truc" (OCR hong dau van khop tu khoa gan dung);
    doc rieng chu so (khong co nhan) -> False. P13d-4: chi ghi hq_level khi chac la dong cap nha chinh."""
    text = ocr.text(img, HQ_ROI) or ""
    lv = parse_hq(text)
    labeled = bool(lv and re.search(r"x[uv]?[oa]?ng|ki[eo]n|tr\S{0,2}c", text, re.I))
    if not lv:
        d = ocr.text(img, HQ_DIGIT_ROI, "0123456789").strip()
        lv = int(d) if d.isdigit() and 0 < int(d) <= 40 else None
    return lv, labeled, text


def read_hq(ctx, every_h=6):
    """Cap nha chinh (Xuong kien truc) cho gather/research/lich. Cham avatar goc trai tren -> OCR -> quay lai.
    Chi doc khi chua biet hoac da cu hon every_h gio (ton ~5 s)."""
    m = getattr(ctx, "mem", None)
    idx = ctx.dev.idx
    st = ctx.store.inst(idx) if getattr(ctx, "store", None) else {}
    if ctx.cfg.get("modules", {}).get("tutorial") and not st.get("tutorial_done"):
        return None  # dang tan thu: huong dan che man hinh, cham avatar khong mo duoc (#2 2026-11-19 09:17)
    if m:
        r = m.query("SELECT seen_at FROM facts WHERE inst=? AND key='hq_level'", (idx,))
        if r and r[0][0] and time.time() - r[0][0] < every_h * 3600:
            return m.fact(idx, "hq_level")
    ctx.ensure_city()
    prev = hqlevel.stored(ctx)
    reads = []
    for attempt in range(3):
        ctx.tap(38, 38, wait=1.8)
        lv, lab, _txt = ocr_hq_ex(ctx.shot())
        if not lv:  # bang chua hien xong -> doc lai 1 lan, hong thi luu anh de xem (lan dau #0 2026-11-19 08:08)
            time.sleep(1.5)
            lv, lab, _txt = ocr_hq_ex(ctx.shot())
            if not lv:
                ctx.save_debug("hq_unread")
        reads.append((lv, lab))
        ctx.ensure_city()
        if not lv or judge_hq(prev, reads) is not None or attempt == 2:
            break      # doc duoc hop ly; lech bat thuong -> mo lai bang doc doc lap de xac nhan (toi da 3 lan)
    lv = hqlevel.record(ctx, reads, "bang Thong tin Chi huy truong (cham avatar)")   # P13i: cong ghi duy nhat
    if lv is None and any(r[0] for r in reads):
        log.warning("Nha chinh: doc %s (cu %s) bat thuong/khong xac nhan duoc - KHONG ghi cap (giu cap cu)",
                    [r[0] for r in reads], prev)
        ctx.save_debug("hq_suspect")
        return prev
    if lv:
        log.info("Nha chinh (Xuong kien truc) cap %d", lv)
    else:
        log.info("Khong doc duoc cap nha chinh")
    return lv


def read_builders(v, img):
    """Icon bua + co le goc trai tren thanh pho, so "dang xay/tong" (vd 1/2). -> (dang_xay, tong) | None.
    Farm hien x/2 nhung chi dung 1 tho (o thu 2 phai thue); TK chinh #1 co 2 (chu du an 2026-11-21)."""
    p = v.find(img, "build/icon_builder", th=0.8, roi=(0, 90, 120, 320))
    if not p:
        return None
    m = re.search(r"(\d)\s*/\s*(\d)", ocr.text(img, (p[0] + 31, p[1] - 14, 32, 22), "0123456789/", scale=4) or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def _link_dispatches(marches, disp, now, prev=(), fit=None):
    """Gan moi doi doc duoc voi lan gui cua no (luat thuan aowbot.domain.marches.link_dispatches) de web ve timeline va
    gather_dur hoc thoi gian. link 'sure' | 'guess'."""
    for m, hit in zip(marches, link_dispatches(marches, disp, prev, now, fit)):
        if not hit:
            continue
        d, sure = hit
        m.update(depart_at=d["t"], type=d.get("type"), level=d.get("level"), amount=d.get("amount"),
                 load=d.get("load"), travel=d.get("travel"), tab=d.get("tab"), heroes=d.get("heroes"),
                 link="sure" if sure else "guess")
        if m["state"] == "marching" and d.get("travel") and not m.get("arrive_at"):
            m["arrive_at"] = d["t"] + d["travel"]


def known_totals(ctx):
    """P2: tong cua tung hang cho tu lan doc truoc (fact queue_<loai> = [dang chay, tong]) -> lop cham do cua
    queues.read dung khi khong doc duoc so."""
    m = getattr(ctx, "mem", None)
    out = {}
    if m is None:
        return out
    for k in queues.ICONS:
        try:
            v = m.fact(ctx.dev.idx, f"queue_{k}")
            if v and len(v) == 2 and int(v[1]) >= 1:
                out[k] = int(v[1])
        except Exception:
            pass
    return out


PROFILE_RETRY_S = 6 * 3600


def parse_profile(name_txt, server_txt):
    """'[Wee] kririr9k', 'ServerID #48:Thoi khac quyet chien' -> {server, server_name, name, ally} | None. Ham thuan."""
    m = re.search(r"#\s*(\d{1,4})\s*[:;.]?\s*(.*)", server_txt or "")
    if not m or not int(m.group(1)):
        return None
    n = re.match(r"\s*(?:[\[(](\w{2,5})[\])])?\s*(.*)", name_txt or "")
    return {"server": int(m.group(1)), "server_name": m.group(2).strip() or None,
            "name": n.group(2).strip() or None, "ally": n.group(1)}


def read_profile(ctx):
    """Man Thong tin Chi huy truong (cham avatar): ten nhan vat + server. Chu du an 28/12: CHI doc 1 lan, tai khoan nao
    chua co thong tin thi doc; doc hong -> PROFILE_RETRY_S sau moi thu lai. -> dict | None"""
    m, idx = getattr(ctx, "mem", None), ctx.dev.idx
    if not m or m.fact(idx, "profile") or time.time() - (m.fact(idx, "profile_try") or 0) < PROFILE_RETRY_S:
        return None
    st = ctx.store.inst(idx) if getattr(ctx, "store", None) else {}
    if ctx.cfg.get("modules", {}).get("tutorial") and not st.get("tutorial_done"):
        return None                     # nhu read_hq: huong dan tan thu che man
    m.set_fact(idx, "profile_try", time.time())
    ctx.ensure_city()
    ctx.tap(38, 38, wait=2.5)
    img = ctx.shot()
    p = parse_profile(ocr.text(img, (157, 706, 280, 28), vi=True, marks=True),
                      ocr.text(img, (157, 733, 330, 25), vi=True, marks=True))
    ctx.ensure_city()
    if p:
        m.set_fact(idx, "profile", p)
        m.set_fact(idx, "server", p["server"])
        log.info("Tai khoan: %s, server #%d %s", p["name"], p["server"], p["server_name"] or "")
    else:
        log.info("Khong doc duoc ten / server o man Thong tin Chi huy truong")
    return p


def note_server(ctx, img):
    """So server cua tai khoan (thanh "#48 X: Y:" tren ban do, camera dang o can cu minh) -> fact "server" cho web.
    Da biet server khac -> chi doi khi 2 lan ghe lien tiep doc cung so moi (chuyen server that, khong phai doc sai)."""
    m, idx = getattr(ctx, "mem", None), ctx.dev.idx
    n = rebelmap.server_no(img) if m else None
    if not n:
        return None
    old = m.fact(idx, "server")
    if old and old != n and m.fact(idx, "server_new") != n:
        m.set_fact(idx, "server_new", n)
        return old
    if old != n:
        log.info("Tai khoan o server #%d", n)
    m.set_fact(idx, "server", n)
    m.set_fact(idx, "server_new", None)
    return n


def run(ctx):
    if ctx.cfg.get("observe", {}).get("read_hq", True):
        try:
            read_hq(ctx)
        except Exception as e:  # khong de doc cap nha chinh lam hong quan sat
            log.warning("Doc cap nha chinh loi: %s", e)
    try:
        read_profile(ctx)
    except Exception as e:      # noqa: BLE001 - doc ten / server hong khong duoc lam hong quan sat
        log.warning("Doc ten / server loi: %s", e)
    ctx.ensure_city()
    cimg = ctx.shot()
    try:
        if build.probe_slots(ctx, cimg):
            cimg = ctx.shot()
    except Exception as e:      # noqa: BLE001 - doc so o tho hong khong duoc lam hong quan sat
        log.warning("Doc so o tho xay loi: %s", e)
    qs = queues.read(ctx.v, cimg, known_totals(ctx))   # Q0/P2: tho xay / nghien cuu / huan luyen tu cot icon trai
    b = qs.get("build") or read_builders(ctx.v, cimg)
    if qs:
        log.info("Hang cho: %s", ", ".join(f"{k} {v[0]}/{v[1]}" if v else f"{k} ?" for k, v in qs.items()))
        if getattr(ctx, "store", None):
            ctx.store.update(ctx.dev.idx, queues={k: list(v) if v else None for k, v in qs.items()},
                             queues_at=time.time())
        if getattr(ctx, "mem", None):
            ctx.mem.log_queues(ctx.dev.idx, time.time(), qs)
            for k, v in qs.items():
                if v:
                    ctx.mem.set_fact(ctx.dev.idx, f"queue_{k}", list(v))
    if b and getattr(ctx, "mem", None):
        ctx.mem.set_fact(ctx.dev.idx, "builders_busy", b[0])
        if b[1] >= 1:
            ctx.mem.set_fact(ctx.dev.idx, "builders_total", b[1])   # so o game bao: chi de kep xuong (P13f-1)
        log.info("Tho xay: %d/%d dang xay (dung toi da %d)", b[0], b[1], build.max_builders(ctx, b[1]))
    base_state(ctx, cimg, b)
    world = ctx.world_ready() if hasattr(ctx, "world_ready") else True
    if world:
        ctx.ensure_world()
        time.sleep(1.0)
    else:
        ctx.ensure_city()           # ban do the gioi chua mo: chi doc tai nguyen o thanh pho, khong doc hanh quan
    img = ctx.shot()
    if world:
        try:
            note_server(ctx, img)
        except Exception as e:      # noqa: BLE001 - doc server hong khong duoc lam hong quan sat
            log.warning("Doc so server loi: %s", e)
    res = ocr.topbar(img)
    _prev = (ctx.mem.fact(ctx.dev.idx, "resources") or {}) if getattr(ctx, "mem", None) else {}
    _prev = _prev if isinstance(_prev, dict) else {}
    _pp = _prev.get("power")
    if getattr(ctx, "mem", None):       # 31/12: "277.2M" doc thanh 277, kim cuong roi 1 chu so -> sua theo lan truoc
        res, _doubt, _notes = belief.reconcile(res, _prev, ctx.mem.fact(ctx.dev.idx, "resources_doubt"))
        ctx.mem.set_fact(ctx.dev.idx, "resources_doubt", _doubt or None)
        if _notes:
            log.warning("Tai nguyen doc sai, sua theo lan truoc: %s", "; ".join(_notes))
    if res.get("power") is not None and ocr.sane_power(res["power"], _pp) is None:
        _rj = ctx.mem.fact(ctx.dev.idx, "power_reject") if getattr(ctx, "mem", None) else None
        if ocr.reject_confirmed(res["power"], _rj):        # 2 lan doc lien nhau cung so -> so that (hoac moc cu sai)
            log.warning("Luc chien %s (truoc %s): doc lai van vay -> nhan", res["power"], _pp)
            ctx.mem.set_fact(ctx.dev.idx, "power_reject", None)
        else:
            log.warning("Luc chien doc %s lech qua xa lan truoc %s -> bo lan doc", res["power"], _pp)
            if getattr(ctx, "mem", None):
                ctx.mem.set_fact(ctx.dev.idx, "power_reject", res["power"])
            res["power"] = _pp
    now = time.time()
    used_total = ctx.read_marches() if world else None
    reserve = 0
    try:
        from bot.modules import gather
        reserve = gather.rebels_reserve(ctx)  # cap nhat facts.rebels_reserve cho agent (het luot phan quan -> tra quan doan)
    except Exception as e:
        log.debug("rebels_reserve: %s", e)
    if world and getattr(ctx, "mem", None) and hasattr(ctx.mem, "log_march"):
        # P3: % lan quan sat 'Hanh quan' day (report_ro); khong doc duoc cung ghi (used/total None) de dem ti le doc hut
        ctx.mem.log_march(ctx.dev.idx, now, used_total[0] if used_total else None,
                          used_total[1] if used_total else None, reserve, getattr(ctx, "_march_src", None))
    used = used_total[0] if used_total else 0
    rows = ocr.marches(img, used) if used else []
    rows = reread_hidden_rows(ctx, rows, used)
    try:
        rows = read_mine_rows(ctx, rows)
    except Exception as e:      # noqa: BLE001 - doc gio tren mo hong khong duoc lam hong quan sat
        log.warning("Hanh quan: doc gio tren mo loi %s", e)
    st = ctx.store.inst(ctx.dev.idx) if getattr(ctx, "store", None) else {}
    travel = (getattr(ctx, "last_dispatch", None) or {}).get("travel") or st.get("last_travel")
    marches = []
    for r in rows:
        rem = r["remaining"]
        m = {"state": r["state"], "remaining": rem}
        if rem is not None:
            if r["state"] == "marching":
                m["arrive_at"] = now + rem
            elif r["state"] == "gathering":
                m["gather_done"] = now + rem
                if travel:
                    m["return_at"] = now + rem + travel
            elif r["state"] == "returning":
                m["return_at"] = now + rem
        marches.append(m)
    mem_ = getattr(ctx, "mem", None)
    caps = ctx.cfg.get("gather", {}).get("mine_caps") or {}
    fit = None
    if mem_ is not None and caps:
        try:
            fit = gather_dur.fitter(mem_, ctx.dev.idx, caps, now)
        except Exception as e:      # noqa: BLE001 - thieu tri nho -> gan doi theo thu tu nhu cu
            log.debug("gather_dur.fitter: %s", e)
    _link_dispatches(marches, st.get("dispatches") or [], now, st.get("marches") or [], fit)
    if mem_ is not None and ctx.cfg.get("gather", {}).get("duration_memory", True):
        try:          # 11/12: nho thoi gian thu thap theo (loai, cap, tab) -> du doan gio xong cua doi dang di toi mo
            gather_dur.record(mem_, ctx.dev.idx, marches, now)
            gather_dur.annotate(mem_, ctx.dev.idx, marches, caps)
        except Exception as e:      # noqa: BLE001 - tri nho khong duoc lam hong quan sat
            log.debug("gather_dur: %s", e)
    for m in marches:
        # thoi gian di ve = thoi gian di toi mo (chu du an 2026-11-21) -> dung dung thoi gian di cua CHINH doi do
        if m["state"] == "gathering" and m.get("gather_done") and m.get("travel"):
            m["return_at"] = m["gather_done"] + m["travel"]
    info = {"resources": res, "resources_at": now, "marches": marches,
            "march_used": used,
            # khung "Hanh quan x/y" chi hien khi co doi dang di -> giu tong so doi da biet
            "march_total": used_total[1] if used_total else st.get("march_total")}
    if travel:
        info["last_travel"] = travel
    if getattr(ctx, "last_dispatch", None):
        info["last_dispatch"] = ctx.last_dispatch
    if getattr(ctx, "store", None):
        ctx.store.update(ctx.dev.idx, **info)
    if getattr(ctx, "mem", None):
        remember(ctx.mem, ctx.dev.idx, info, now)
        ctx.mem.log_observation(getattr(ctx, "visit", None), ctx.dev.idx, info)
    log.info("Tai nguyen %s | hanh quan %s/%s %s", res, used, info["march_total"],
             [(m["state"], m["remaining"]) for m in marches])
    ctx.ensure_city()
    return info


# ---------- khien / thanh tien do (chu du an 2026-11-21) ----------
SHIELD_ICON = (66, 64, 26, 24)       # icon khien duoi VIP: XANH = dang bao ho, xam = "Chua bao ho"
SHIELD_TEXT = (92, 64, 110, 22)


def parse_dur(t):
    """'2d:06:46:45' / '06:46:45' (OCR hay doc 'd' thanh so: '26:06:4645') -> giay | None."""
    t = (t or "").strip()
    m = re.match(r"^\s*(\d{1,2})\s*[dD]\s*:?\s*(\d{1,2})\s*:\s*(\d{2})\s*:?\s*(\d{2})", t)
    if m:
        d, h, mi, s = map(int, m.groups())
        return d * 86400 + h * 3600 + mi * 60 + s
    s = re.sub(r"\D", "", t)
    if len(s) == 6:
        h, mi, se = int(s[:2]), int(s[2:4]), int(s[4:])
        return h * 3600 + mi * 60 + se if mi < 60 and se < 60 else None
    if len(s) in (7, 8, 9):          # ngay (1-2 so) [+ 'd' doc nham thanh 1 so] + hhmmss
        tail = s[-6:]
        head = s[:-6]
        d = int(head[:-1] or head) if len(head) >= 2 and len(s) != 7 else int(head)
        h, mi, se = int(tail[:2]), int(tail[2:4]), int(tail[4:])
        if mi < 60 and se < 60 and h < 24:
            return d * 86400 + h * 3600 + mi * 60 + se
    return None


def read_shield(img):
    """-> {'state': 'on'|'off', 'left': giay|None}. 'Chua bao ho' = off (icon xam)."""
    x, y, w, h = SHIELD_ICON
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    blue = int(((hsv[..., 0] >= 85) & (hsv[..., 0] <= 110) & (hsv[..., 1] >= 90) & (hsv[..., 2] >= 150)).sum())
    if blue < 25:
        return {"state": "off", "left": None}
    left = read_shield_left(img)
    return {"state": "on", "left": left if left is not None
            else parse_dur(ocr.text(img, SHIELD_TEXT, "0123456789d:", scale=4))}


def read_shield_left(img):
    """26/12: chu XANH NGOC tren nen TRONG SUOT (cong trinh phia sau lot qua) - doc theo anh xam ra rong gan nhu moi lan (#11,
    #12), bot khong biet han khien nen cu ghe lai de bat. Tach theo do 'xanh ngoc' = min(lam, luc) - do. 2 cach phai trung."""
    x, y, w, h = SHIELD_TEXT
    c = img[y:y + h, x:x + w].astype("int16")
    cyan = (c[..., :2].min(axis=2) - c[..., 2]).clip(0, 255).astype("uint8")
    votes = {}
    for scale, thr in ((4, 0), (5, 0), (4, 60), (6, 0), (5, 45)):
        g = cv2.resize(cyan, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        b = cv2.threshold(g, thr, 255, cv2.THRESH_BINARY_INV + (0 if thr else cv2.THRESH_OTSU))[1]
        b = cv2.cvtColor(cv2.copyMakeBorder(b, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
        v = parse_dur(ocr.text(b, (0, 0, b.shape[1], b.shape[0]), "0123456789d:", scale=1))
        if v:
            votes[v] = votes.get(v, 0) + 1
            if votes[v] >= 2:
                return v
    return None


STRICT = re.compile(r"(?:(\d{1,2})d:)?(\d{2}):(\d{2}):(\d{2})")
FOUR = re.compile(r"(\d{1,3}):(\d{2}):(\d{2}):(\d{2})")


def bar_time(img, bx, by):
    """Doc chu thoi gian tren thanh tien do: OCR nhieu khung lech nhau, chi nhan chuoi DUNG dang (Nd:)hh:mm:ss,
    lay ket qua xuat hien nhieu nhat (OCR chu nho tren nen ray rat nhieu)."""
    votes = {}
    for dx, dy, w, hh in ((7, -4, 95, 15), (5, -3, 95, 14), (2, -4, 105, 16), (0, -4, 112, 15)):
        for b in (None, 140):
            txt = ocr.text(img, (max(0, bx + dx), by + dy, w, hh), "0123456789d:", scale=5, bright=b) or ""
            f4 = FOUR.search(txt)                 # 4 nhom = co ngay; 'd' hay bi doc thanh so ("1d" -> "14")
            if f4 and "d" not in f4.group(1):
                d0 = f4.group(1)
                d = int(d0[:-1]) if len(d0) >= 2 else int(d0)
                h, mi, se = int(f4.group(2)), int(f4.group(3)), int(f4.group(4))
                if h < 24 and mi < 60 and se < 60:
                    v = d * 86400 + h * 3600 + mi * 60 + se
                    votes[v] = votes.get(v, 0) + 1
                continue
            m = STRICT.search(txt)
            if m:
                d, h, mi, se = (int(v) if v else 0 for v in m.groups())
                if h < 24 and mi < 60 and se < 60:
                    v = d * 86400 + h * 3600 + mi * 60 + se
                    votes[v] = votes.get(v, 0) + 1
    return max(votes, key=votes.get) if votes else None


def merge_march_rows(old, new):
    """(ham thuan) Gop 2 lan doc khung Hanh quan: dong nao lan dau khong doc duoc gio (None) ma lan sau doc duoc -> lay
    lan sau. Cung so dong; khac so dong -> giu lan dau."""
    if len(old) != len(new):
        return old
    return [n if o.get("remaining") is None and n.get("remaining") is not None else o for o, n in zip(old, new)]


# icon giao dien hay nam de len dong 4-5 khung Hanh quan (anh #1 / #3 29/11): (ten, cho cu, cho moi). Game cho NHAN GIU
# roi keo icon di (chu du an 2026-11-29, 2 anh truoc/sau): keo XUONG vung ban do giua-trai, duoi khung Hanh quan:
# chat (42,355) -> (200,555), Tro ly lien minh (40,420) -> (165,635). Thu that #1 29/11: nhan giu chat o (35,345)
# trung mep tren icon (sat dong 4) -> keo ban do; o tam icon (42,355) moi keo duoc. Tro ly (40,420) keo duoc ngay.
MARCH_OVERLAYS = (("chat", (42, 355), (200, 555)), ("tro_ly", (40, 420), (165, 635)))
MARCH_ROWS_Y = (175, 220, 265, 308, 352)     # tam dong 1..5 (ocr.MARCH_ROW_H)


def overlays_to_move(miss_rows, overlays=MARCH_OVERLAYS, done=(), band=40):
    """(ham thuan) Co dong khong doc duoc (so thu tu 1..5) -> moi icon chua tung keo di (chu du an keo ca chat lan
    tro ly ra khoi vung khung Hanh quan; tro ly sat duoi dong 5, khung mo rong / lech cung bi che)."""
    if not any(1 <= i <= len(MARCH_ROWS_Y) for i in miss_rows):
        return []
    return [o for o in overlays if o[0] not in done]


def move_overlays(ctx, miss_rows):
    """Nhan giu ~1 s icon de len khung Hanh quan roi keo sang cot phai (sendevent, giu ngon tay). Moi icon / may 1 lan
    (game nho vi tri; fact march_overlay_moved). -> so icon da keo."""
    oc = ctx.cfg.get("observe", {})
    if not oc.get("march_move_overlays", True):
        return 0
    m, idx = getattr(ctx, "mem", None), ctx.dev.idx
    done = list((m.fact(idx, "march_overlay_moved") or []) if m else [])
    todo = overlays_to_move(miss_rows, tuple((n, tuple(a), tuple(b)) for n, a, b in
                                             (oc.get("march_overlays") or MARCH_OVERLAYS)), done)
    if not todo:
        return 0
    from bot.touch import Finger
    fg = Finger(ctx.dev.adb, ctx.dev.serial, scale=getattr(ctx.dev, "scale", 1.0))
    n = 0
    for name, src, dst in todo:
        log.info("Hanh quan: icon %s @%d,%d de len dong %s -> nhan giu, keo sang %d,%d", name, *src, miss_rows, *dst)
        try:
            fg.down(*src)
            time.sleep(oc.get("march_hold_s", 1.2))
            fg.drag_to(*dst, step=12, dt=0.02)
            time.sleep(0.3)
        finally:
            fg.up()
        time.sleep(0.8)
        done.append(name)
        n += 1
    if m:
        m.set_fact(idx, "march_overlay_moved", done)
    return n


def reread_hidden_rows(ctx, rows, used, tries=2):
    """Chu du an 2026-11-29 (#1, 5/5 dang thu thap): khung Hanh quan trong suot, dong 4-5 bi chu / icon ban do phia sau
    che -> gio doc ra None. Keo nhe ban do (doi nen phia sau khung) roi doc lai, gop cac dong con thieu."""
    if not rows or not ctx.cfg.get("observe", {}).get("march_reread", True):
        return rows
    from bot.modules import gather
    miss = [i + 1 for i, r in enumerate(rows) if r.get("remaining") is None]
    if miss:
        try:
            if move_overlays(ctx, miss):
                rows = merge_march_rows(rows, ocr.marches(ctx.shot(), used))
        except Exception as e:      # noqa: BLE001 - keo icon hong khong duoc lam hong buoc observe
            log.warning("Hanh quan: keo icon de len khung loi %s", e)
    for k in range(tries):
        if all(r.get("remaining") is not None for r in rows):
            break
        miss = [i + 1 for i, r in enumerate(rows) if r.get("remaining") is None]
        log.info("Hanh quan: dong %s khong doc duoc gio (bi che) -> keo ban do, doc lai (lan %d)", miss, k + 1)
        gather.nudge_map(ctx, 120 if k == 0 else -240, back=False)   # lan 2 keo qua phia ben kia
        rows = merge_march_rows(rows, ocr.marches(ctx.shot(), used))
    return rows


MINE_BAR_ROI = (100, 300, 340, 340)   # vung quanh giua ban do noi game nhay toi mo
MARCH_ROW_TAP_X = 105                 # giua dong; KHONG cham nut ben phai (x ~190 = thu quan ve)


def mine_timer(img, roi=MINE_BAR_ROI):
    """(ham thuan) Thanh xanh co gio "03:27:06" duoi mo dang thu thap (anh chu du an 08/12) -> giay con lai | None.
    Thu thanh gan giua man truoc."""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 75) & (hsv[..., 0] <= 108) & (hsv[..., 1] >= 90) & (hsv[..., 2] >= 80)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 9), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    bars = [(int(x) + x0, int(y) + y0, int(w), int(h)) for x, y, w, h, a in st[1:n]
            if 9 <= h <= 17 and 8 <= w <= 130 and a >= 0.6 * w * h]
    bars.sort(key=lambda b: abs(b[0] + 48 - img.shape[1] // 2) + abs(b[1] - 500))
    for x, y, w, h in bars[:4]:
        v = ocr.vote_clock(lambda c: ocr.white_clock(img, x - 3, y - 2 + c[1] - 2, max(w, 100) + 6, h + 4, c[0], c[3]))
        if v is not None:
            return ocr.fix_tens_hour(v)
    return None


def read_mine_rows(ctx, rows):
    """Chu du an 08/12: dong dang thu thap khong doc duoc gio -> cham dong do trong khung Hanh quan, game nhay toi mo
    va hien dong ho tren mo -> doc o do."""
    if not ctx.cfg.get("observe", {}).get("march_tap_mine", True):
        return rows
    rows = list(rows)
    for i, r in enumerate(rows[:len(MARCH_ROWS_Y)]):
        if r.get("remaining") is not None or r.get("state") not in ("gathering", "unknown"):
            continue
        ctx.tap(MARCH_ROW_TAP_X, MARCH_ROWS_Y[i], wait=2.0)
        left = mine_timer(mapwait.wait(ctx, done=lambda im: mine_timer(im) is not None, timeout=4))
        if left is None:
            log.info("Hanh quan: dong %d - nhay toi mo nhung khong doc duoc gio", i + 1)
            ctx.save_debug("mine_timer_unread")
            continue
        log.info("Hanh quan: dong %d - gio thu thap tren mo con %ss", i + 1, left)
        rows[i] = {**r, "state": "gathering", "remaining": left}
    return rows


def progress_bars(img, roi=(0, 150, 540, 650)):
    """Thanh tien do tren cong trinh (xay / nghien cuu dang chay): doan XANH sang (H~105, S 255) cao 6-10 px,
    ben phai la ray toi co chu thoi gian trang. -> [(x, y, giay_con_lai | None)]"""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 95) & (hsv[..., 0] <= 115) & (hsv[..., 1] >= 200) & (hsv[..., 2] >= 150)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 5 <= h <= 11 and 3 <= w <= 110 and a >= 0.6 * w * h:
            bx, by = x + x0, y + y0
            t = bar_time(img, bx, by)
            if t is not None or w >= 20:
                out.append((int(bx), int(by), t))
    return out


def shield_contradicts(now, shield_until, war_until, peace_at, prep_s, slack_s=300):
    """Ham thuan: man hinh 'chua bao ho' ma tri nho ghi con khien -> danh sach khoa can xoa. Hiep uoc dang chuan bi
    (icon xam la binh thuong, trong prep_s sau peace_at) -> khong xoa."""
    if peace_at is not None and now < peace_at + prep_s + slack_s:
        return []
    return [k for k, v in (("shield_until", shield_until), ("war_shield_until", war_until)) if v is not None and v > now]


def stale_shield(m, idx, now, cfg):
    """29/11: #4 #5 #6 'Da bat khien' (that ra mua hong) -> war_shield_until con 9-12 h -> lich khong ghe buoc warday
    du observe moi lan deu 'chua bao ho'. Man hinh thang tri nho: xoa han khien da ghi -> lich ghe lai ngay."""
    def num(k):
        try:
            v = m.fact(idx, k)
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None
    prep = float(((cfg or {}).get("warday") or {}).get("peace_prep_min", 60)) * 60
    keys = shield_contradicts(now, num("shield_until"), num("war_shield_until"), num("peace_at"), prep)
    for k in keys:
        log.warning("Khien: tri nho ghi %s con toi %s nhung man hinh 'chua bao ho' -> xoa de bat lai", k,
                    time.strftime("%H:%M", time.localtime(num(k))))
        m.set_fact(idx, k, now)
    return keys


def base_state(ctx, img, builders=None):
    """Khien + hang cho dang chay (thanh tien do tren cong trinh) -> state.json (web) + timer (lich).
    Chu du an 2026-11-21: "web chua luu trang thai khien, thoi gian con lai; chua luu thoi gian xay / nghien cuu".
    Hiep uoc hoa binh (khien 8h mien phi) can 1 h chuan bi: luc do icon con xam -> state 'off'."""
    now = time.time()
    sh = read_shield(img)
    info = {"shield": {"state": sh["state"], "until": now + sh["left"] if sh.get("left") else None, "at": now}}
    bars = sorted(t for _, _, t in progress_bars(img) if t)
    info["queues"] = [{"until": now + t} for t in bars]
    if builders:
        info["builders"] = {"busy": builders[0], "max": build.max_builders(ctx, builders[1])}
    m = getattr(ctx, "mem", None)
    if m:
        m.clear_timers(ctx.dev.idx, "build:")
        for i, t in enumerate(bars):
            m.set_timer(ctx.dev.idx, f"build:{i}", now + t, "ocr_bar", 0.7)   # lich: ghe khi hang cho xong
        if sh.get("left"):
            m.set_fact(ctx.dev.idx, "shield_until", now + sh["left"])
        elif sh["state"] == "off":
            stale_shield(m, ctx.dev.idx, now, ctx.cfg)
    if getattr(ctx, "store", None):
        ctx.store.update(ctx.dev.idx, **info)
    log.info("Khien: %s%s | hang cho dang chay: %s", "CO" if sh["state"] == "on" else "chua bao ho",
             f" con {sh['left'] // 3600}h{sh['left'] % 3600 // 60:02d}" if sh.get("left") else "",
             [f"{t // 3600}h{t % 3600 // 60:02d}" for t in bars] or "khong thay")
    return info
