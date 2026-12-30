"""Dua thu thap thu 2 cua tuan SVS (chu du an 31/12): diem tinh cho chuyen ROI MO SAU 0h UTC -> canh gio gui de nhieu quan
doan nhat dao xong trong [0h, 0h + 20 phut]. Luat thuan o aowbot.domain.gatherrace. O day:
  - arrange / at_panel: gather.run hoi truoc khi tim mo va ngay truoc khi bam Xuat chinh (luc do biet dung thoi gian di, tuong).
  - send_due / visit_at / holding: toi gio gui thi gui, lich ghe.
  - session: quanh 0h o trong game - xin buff o kenh Lien minh truoc khi doi dau tien ve, quan ve thi gui di tiep.
May bay vang (bot/planes.py) doi TRUOC luot gui canh gio, luc quan con o nha. Trong ngay dua chon mo theo DIEM (tai trong)."""
import calendar
import logging
import statistics
import time

from aowbot.domain import gatherrace as D
from aowbot.domain import marches as M
from aowbot.domain import warday
from bot import gather_dur, gather_rules, minebook, ocr, planes, rebelmap, scheduler, war_recall

log = logging.getLogger("aow")

HOLD = "race_hold"             # fact: gio nen quay lai gui chuyen canh gio (moi lua chon hien tai deu dao xong truoc 0h)
DONE = "race_done"             # fact: t0 cua cuoc dua da xong phan quanh 0h
BASE = "race_base"             # fact: [server, x, y] can cu doc tren thanh toa do
NEW_PLANE = 0.2                # vua doi sang may bay vang, chua do lai toc do -> phong dao nhanh hon toi 20 %
TAIL_S = 900                   # doi dao xong cuoi khung con can chung nay de ve nha
TRAVEL_S = 400                 # chua co lan gui nao -> thoi gian di 1 chieu
RESULT = "race_result"         # fact: {"t0", "on_time", "legions", "asked"} cua lan truc 0h gan nhat
ASKED = "race_asked"           # fact: t0 cua cuoc dua da xin buff (chi ghi khi da gui duoc)
ASK_TRIES = 3
DAY_S = 86400
DEFAULTS = {"enabled": True, "every": "svs", "gap_min": 10, "planes": True, "planes_want": "van tai", "planes_min": 15,
            "window_min": 20, "aim_min": 6, "prep_h": 12, "full_h": 5, "hold_max_s": 240, "lead_min": 15,
            "keep_vm_min": 40, "test_at": [], "book_tries": 4, "scan_s": 90, "visit_s": 150,
            "ask_buff": True, "ask_lead_min": 3,
            "text_vi": "Quân đoàn thu thập sẽ về trong {x} phút, kính xin Tổng thống phong chức Đệ Nhất phu nhân. {toa_do}",
            "text_en": "First Lady buff, pls. {toa_do}"}


def rcfg(cfg):
    return {**DEFAULTS, **((cfg or {}).get("gather_race") or {})}


def rules(c):
    return D.Rules(window_s=c["window_min"] * 60, aim_s=c["aim_min"] * 60, hold_max_s=c["hold_max_s"])


def passed(mem, cfg, t0):
    """Cuoc dua t0 on ca? Moi tai khoan chinh: >= 80 % doi roi mo trong khung va da xin buff (tru khi tat chat)."""
    for i in (cfg or {}).get("main_accounts") or []:
        r = mem.fact(i, RESULT) or {}
        if r.get("t0") != t0 or not r.get("on_time") or r["on_time"] < 0.8 * r.get("legions", 0) or not r.get("asked"):
            return False
    return True


def tests(mem, cfg, now):
    """Gio dua GIA LAP (test_at, UTC): muc dau luon chay; muc sau chi chay khi muc truoc da xong ma chua on."""
    out = []
    for s in rcfg(cfg)["test_at"] or []:
        if out and (now < out[-1] + rules(rcfg(cfg)).window_s + TAIL_S or passed(mem, cfg, out[-1])):
            break
        out.append(float(calendar.timegm(time.strptime(str(s)[:16], "%Y-%m-%d %H:%M"))))
    return out


def all_starts(mem, idx, cfg, now):
    c = rcfg(cfg)
    days = scheduler.war_days(mem, idx, cfg, now) if c["every"] == "svs" else []
    return sorted({*D.starts(days, c["every"], now, warday.reset_s(scheduler.war_cfg(cfg))), *tests(mem, cfg, now)})


def race(mem, idx, cfg, now):
    """0h UTC cua cuoc dua dang chuan bi / dang trong khung | None."""
    c = rcfg(cfg)
    if not c["enabled"] or not mem or not ((cfg or {}).get("modules") or {}).get("gather", True):
        return None
    return D.current(all_starts(mem, idx, cfg, now), now, c["prep_h"] * 3600, rules(c))


def day(mem, idx, cfg, now):
    """0h UTC cua cuoc dua khi dang TRONG ngay dua | None."""
    c = rcfg(cfg)
    if not c["enabled"] or not mem or not ((cfg or {}).get("modules") or {}).get("gather", True):
        return None
    t0 = max((t for t in all_starts(mem, idx, cfg, now) if t <= now < t + DAY_S), default=None)
    ahead = race(mem, idx, cfg, now)
    return None if ahead and t0 is not None and ahead > t0 else t0       # lan gia lap ke tiep dang chuan bi -> canh gio cho no


def racing(ctx):
    """Dang canh gio truoc 0h hoac trong ngay dua (khong tinh luot hut tai nguyen)."""
    mem, now = getattr(ctx, "mem", None), time.time()
    if not mem or getattr(ctx, "no_reserve", False):
        return False
    return (race(mem, ctx.dev.idx, ctx.cfg, now) or day(mem, ctx.dev.idx, ctx.cfg, now)) is not None


def stock(ctx, until):
    """Quet san toa do mo cap cao nhat doi cho duoc (va cap ngay duoi): du 3 mo moi quan doan thi thoi."""
    from bot.modules import gather
    g = ctx.cfg["gather"]
    lv = gather_rules.best_level(g.get("mine_caps"), "metal", gather.max_load(ctx, "metal"), g["max_level"], g["min_level"])
    if lv:
        if not minebook.base_of(ctx):          # chay that #1 31/12: chua biet can cu -> quet tu ria xa
            where(ctx)
        legions = int(ctx.mem.fact(ctx.dev.idx, "march_total") or 2)
        minebook.stock(ctx, [x for x in (lv, lv - 1) if x >= g["min_level"]], until, 3 * legions)


def keep_free(ctx):
    """Tai khoan chinh dang chuan bi cho 0h: khong gui doi di mo lien minh (2-17 gio, khong canh gio duoc)."""
    now, mem = time.time(), getattr(ctx, "mem", None)
    t0 = race(mem, ctx.dev.idx, ctx.cfg, now) if mem and is_main(ctx.cfg, ctx.dev.idx) else None
    return t0 is not None and now < t0


def is_main(cfg, idx):
    return idx in ((cfg or {}).get("main_accounts") or [])


# ---------- gui quan ----------
def _travel(ctx, rtype):
    st = getattr(ctx, "store", None)
    ds = (st.inst(ctx.dev.idx).get("dispatches") if st else None) or []
    v = [d["travel"] for d in ds if d.get("travel") and d.get("type") == rtype]
    v = v or [d["travel"] for d in ds if d.get("travel") and d.get("type") != war_recall.ALLY]
    return statistics.median(v) if v else TRAVEL_S


def _trip(ctx, rtype, lv, travel=None, tab=None, heroes=None, amount=None):
    p = gather_dur.rate_predict(ctx.mem, ctx.dev.idx, rtype, lv, tab, ctx.cfg["gather"].get("mine_caps"), heroes, amount)
    secs, _, conf = p or (war_recall.MINE_S.get(int(lv), war_recall.MINE_MAX_S), "bang", 0)
    # toc do chua hoc duoc: that co the nhanh hon -> le 15 % de khong dao xong truoc 0h
    extra = 0 if conf >= gather_dur.RATE_CONF else 0.15 * secs
    if tab is not None and planes.unsure(ctx.mem, ctx.dev.idx, tab):
        extra = max(extra, NEW_PLANE * secs)
    # 31/12 (chu du an): ban do 2 chieu -> biet toa do mo gan nhat trong so thi tinh dung thoi gian di toi no
    return D.Trip(secs, travel or minebook.travel(ctx, rtype, lv) or _travel(ctx, rtype), extra)


def arrange(ctx, order, usable, now=None, fits=None):
    """order [(loai, cap)] cua gather.run -> thu tu cho cuoc dua. Ngoai cuoc dua: giu nguyen. usable(loai, cap): mo con thu
    duoc (chua bi bo). fits(loai, cap): doi cho het mo - lam moc 'chuyen dai nhat' ke ca khi luc nay chua tim thay mo do."""
    ctx._race = None
    now = now or time.time()
    mem = getattr(ctx, "mem", None)
    if getattr(ctx, "no_reserve", False):
        return order
    c, idx = rcfg(ctx.cfg), ctx.dev.idx
    today = day(mem, idx, ctx.cfg, now)
    if today is not None:
        return by_points(ctx, order, usable, today + DAY_S - now, c)
    t0 = race(mem, idx, ctx.cfg, now)
    if t0 is None:
        return order
    opts = [(k, _trip(ctx, *k)) for k in order if usable(*k)]
    longest = max((_trip(ctx, *k).leave for k in order if (fits or usable)(*k)), default=0)
    out, back_at = D.arrange(opts, now, t0, rules(c), longest)
    ctx._race = {"t0": t0, "longest": longest, "hold": back_at}
    if back_at and not out:
        log.info("Dua thu thap: gui bay gio se dao xong truoc 0h UTC -> giu quan, gui luc %s",
                 time.strftime("%H:%M", time.localtime(back_at)))
    return out


def priority(ctx, types):
    """Trong ngay dua: thu ca loai khong nam trong uu tien thuong (dau) - "co gi thu cai do"."""
    if getattr(ctx, "no_reserve", False) or day(getattr(ctx, "mem", None), ctx.dev.idx, ctx.cfg, time.time()) is None:
        return types
    return [*types, *(t for t in D.LOAD if t not in types)]


def by_points(ctx, order, usable, left, c):
    """Trong ngay dua: "co gi thu cai do, mien thu nhieu nhat" -> xep theo diem kiem duoc toi het ngay."""
    caps = ctx.cfg["gather"].get("mine_caps")
    opts, rest = [], []
    for k in order:
        cap = gather_rules.table_cap(caps, *k)
        if cap and usable(*k):
            opts.append((k, _trip(ctx, *k), D.points(k[0], cap)))
        else:
            rest.append(k)
    out = D.best_order(opts, left, c["gap_min"] * 60)
    if out:
        log.info("Dua thu thap: con %.1f gio, uu tien %s", left / 3600, " > ".join(f"{t}{lv}" for t, lv in out[:5]))
    return out + rest


def _hold(ctx, at):
    ctx.mem.set_fact(ctx.dev.idx, HOLD, at)
    if at:                     # agent cuoi luot cung khong gui
        ctx.mem.set_fact(ctx.dev.idx, "gather_war_until", at - rcfg(ctx.cfg)["visit_s"])


def at_panel(ctx, rtype, lv, travel, tab, heroes, amount):
    """Man quan doan, ngay truoc Xuat chinh. -> True = bam di (co the da cho them it phut), False = quay ra."""
    r = getattr(ctx, "_race", None)
    if not r:
        return True
    c = rcfg(ctx.cfg)
    trip = _trip(ctx, rtype, lv, travel, tab, heroes, amount)
    v = D.judge(time.time(), r["t0"], trip, r["longest"], rules(c))
    log.info("  dua thu thap: %s, dao xong %s%s", v.kind.value, time.strftime("%H:%M:%S", time.localtime(v.leave)),
             f", can cho {v.wait:.0f} s" if v.wait else "")
    if v.kind is not D.Kind.EARLY:
        return True
    if v.wait > c["hold_max_s"]:
        at, old = time.time() + v.wait, r.get("hold")
        r["hold"] = min(at, old) if old else at
        return False
    end = time.time() + v.wait
    while time.time() < end:
        time.sleep(min(15, max(0.1, end - time.time())))
        ctx.shot()             # van canh bi tan cong
        ctx.wd_reset(getattr(ctx, "step_limit", None))
    return True


def after_run(ctx, stuck):
    """Cuoi gather.run: con doi ranh ma khong gui duoc (stuck) -> hen dung gio gui; gui duoc het -> bo hen."""
    r = getattr(ctx, "_race", None)
    if r:
        _hold(ctx, r.get("hold") if stuck else None)
    ctx._race = None


def full_send(ctx):
    """Trong cac gio cuoi truoc 0h: khong de danh quan doan cho phan quan."""
    now = time.time()
    t0 = race(getattr(ctx, "mem", None), ctx.dev.idx, ctx.cfg, now)
    return t0 is not None and now >= t0 - rcfg(ctx.cfg)["full_h"] * 3600


# ---------- lich ----------
def ask_at(mem, idx, cfg, now, back):
    """Du phong: quanh 0h khong co doi nao ve nen chua xin buff -> gio vao game de xin truoc khi doi ke tiep ve
    (back = gio ve som nhat) | None. Chi tai khoan chinh."""
    c = rcfg(cfg)
    if not c["ask_buff"] or not back or back <= now + 60 or not is_main(cfg, idx):
        return None
    if not ((cfg or {}).get("chat") or {}).get("hello", True):
        return None
    t0 = day(mem, idx, cfg, now)
    if t0 is None or (scheduler._fnum(mem.fact(idx, ASKED)) or 0) >= t0 or (scheduler._fnum(mem.fact(idx, DONE)) or 0) < t0:
        return None
    return back - c["ask_lead_min"] * 60 - c["visit_s"]


def holding(mem, idx, cfg, now):
    """Gio nen ghe de gui chuyen cuoi (da tru thoi gian mo game) | None. Qua gio ma chua chay lai -> van tra ve gio do."""
    at = scheduler._fnum(mem.fact(idx, HOLD))
    t0 = race(mem, idx, cfg, now) if at else None
    c = rcfg(cfg)
    if not t0 or at >= t0 + rules(c).window_s:
        return None
    early = c["planes_min"] * 60 if planes.due(mem, idx, c, t0, now, 0) in ("find", "prepare") else 0     # doi may bay truoc
    return at - c["visit_s"] - early


def pending(mem, idx, cfg, now):
    """t0 khi tai khoan chinh con phai co mat quanh 0h."""
    t0 = race(mem, idx, cfg, now) if is_main(cfg, idx) else None
    return t0 if t0 and (scheduler._fnum(mem.fact(idx, DONE)) or 0) < t0 else None


def visit_at(mem, idx, cfg, now):
    t0 = pending(mem, idx, cfg, now)
    if t0:
        return t0 - rcfg(cfg)["lead_min"] * 60
    if not is_main(cfg, idx) or day(mem, idx, cfg, now) is None:
        return None
    back = [m["return_at"] for m in war_recall.seen_marches(mem, idx) if (m.get("return_at") or 0) > now]
    return ask_at(mem, idx, cfg, now, min(back, default=None))


def waiting_mains(mem, insts, cfg_for, now):
    """Tai khoan chinh phai co mat quanh 0h (tu 0h - keep_vm_min toi khi xong) -> moi tai khoan can 1 may trong san."""
    out = set()
    for i in insts:
        c = cfg_for(i)
        t0 = pending(mem, i, c, now)
        if t0 and now >= t0 - rcfg(c)["keep_vm_min"] * 60:
            out.add(i)
    return out


# ---------- quanh 0h ----------
def visit_start(ctx):
    """Dau luot ghe: dang giu quan cho dung gio -> gui ngay, khong doi buoc gather cuoi luot."""
    now, mem, idx, c = time.time(), getattr(ctx, "mem", None), ctx.dev.idx, rcfg(ctx.cfg)
    if not mem or guard(ctx):
        return 0
    t0 = race(mem, idx, ctx.cfg, now) or day(mem, idx, ctx.cfg, now)
    planes.visit(ctx, t0)
    if t0 and now >= t0:
        ask_return(ctx, t0)
        if is_main(ctx.cfg, idx):
            stock(ctx, time.time() + c["scan_s"])
        return 0
    at = scheduler._fnum(mem.fact(idx, HOLD)) if t0 else None
    if t0 and is_main(ctx.cfg, idx):       # moi nguoi cung gui quan quanh gio nay -> co san nhieu toa do mo thi khoi tranh 1 mo
        now = time.time()
        stock(ctx, min(now + c["scan_s"], at - 20) if at and at > now else now + c["scan_s"])
    if at and at - time.time() <= (c["planes_min"] + 5 if is_main(ctx.cfg, idx) else 4) * 60:
        _wait(ctx, at)                     # sap toi gio: dung cho, khong de buoc khac lay mat quan doan
        return send_due(ctx, t0)
    return 0


def send_due(ctx, t0):
    """Toi gio da hen (HOLD) -> gui chuyen canh gio ngay. -> so doi da gui."""
    mem, idx, now = ctx.mem, ctx.dev.idx, time.time()
    at = scheduler._fnum(mem.fact(idx, HOLD))
    if not at or not now >= at or now >= t0:
        return 0
    from bot.modules import gather
    _hold(ctx, None)                       # gather.run tu hen lai neu con doi chua gui duoc
    log.info("Dua thu thap: toi gio gui chuyen canh gio")
    return gather.run(ctx)


def guard(ctx):
    """Dau luot + truoc moi buoc: toi gio gui thi gui; tai khoan chinh tu 0h - lead_min thi chi truc (1 buoc dai co the lam lo
    gio xin buff). Farm khong truc: giu may thi tai khoan chinh khong vao duoc (01/01 #9 #15)."""
    now, mem, idx = time.time(), getattr(ctx, "mem", None), ctx.dev.idx
    t0 = race(mem, idx, ctx.cfg, now)
    if t0 is None or (scheduler._fnum(mem.fact(idx, DONE)) or 0) >= t0:
        return False
    c = rcfg(ctx.cfg)
    if not is_main(ctx.cfg, idx) or now < t0 - (c["lead_min"] + 1) * 60:
        return send_due(ctx, t0) > 0
    session(ctx, t0)
    return True


def rows_of(ctx):
    """Cac dong khung Hanh quan + thoi gian di da biet (chi tin lien ket chac chan)."""
    mv = ctx.read_marches()
    rows = ocr.marches(ctx.shot(), min(mv[0], len(war_recall.ROWS_Y))) if mv and mv[0] else []
    now, st = time.time(), getattr(ctx, "store", None)
    st = (st.inst(ctx.dev.idx) if st else None) or {}
    disp = st.get("dispatches") or []
    ms = []
    for r in rows:
        m, rem = {"state": r.get("state")}, r.get("remaining")
        if rem is not None:
            m[{"marching": "arrive_at", "gathering": "gather_done"}.get(m["state"], "return_at")] = now + rem
        ms.append(m)
    got = M.link_dispatches(ms, disp, st.get("marches") or [], now)
    known = [h[0].get("travel") for h in got if h and h[0].get("travel")]
    out = []
    for r, h in zip(rows, got, strict=True):
        travel = h[0].get("travel") if h and h[1] else min(known, default=None)
        out.append(D.Row(r.get("state") or "unknown", r.get("remaining"), travel or TRAVEL_S / 2))
    return out


def where(ctx):
    """(server, (x, y)) can cu: tu thanh pho ra ban do thi camera dung giua can cu -> doc thanh toa do, 2 lan phai trung."""
    m, idx = ctx.mem, ctx.dev.idx
    seen = []
    for _ in range(3):
        ctx.ensure_city()
        ctx.ensure_world()
        time.sleep(1.5)
        img = ctx.shot()
        xy = rebelmap.camera(img)
        if xy and xy in seen:
            no = (m.fact(idx, "profile") or {}).get("server") or rebelmap.server_no(img)
            if no:
                m.set_fact(idx, BASE, [no, *xy])
                return no, xy
        seen.append(xy)
    old = m.fact(idx, BASE)
    return (old[0], tuple(old[1:])) if old else None


def ask(ctx, arrive, base):
    """Gui dung 1 cau xin buff vao kenh Lien minh. Tat chat o tai khoan nao thi tai khoan do khong xin."""
    from bot import chat_lines
    from bot.modules import chat
    c = rcfg(ctx.cfg)
    if not c["ask_buff"] or not (ctx.cfg.get("chat") or {}).get("hello", True):
        log.info("Dua thu thap: tai khoan nay tat chat -> khong xin buff")
        return False
    if not base:
        log.warning("Dua thu thap: chua doc duoc toa do can cu -> khong xin buff")
        return False
    lang = chat.tongue(chat_lines.load().people.get(ctx.dev.idx))
    ctx.ensure_city()
    ok, why = chat._enter(ctx)
    text = D.buff_text(c["text_en" if lang == "en" else "text_vi"], arrive, time.time(), *base)
    if ok:
        ok, why = chat.send(ctx, text)
    log.info("Dua thu thap: xin buff '%s' -> %s", text, "da gui" if ok else why)
    ctx.back_out(3)
    ctx.ensure_world()
    return ok


def _wait(ctx, until, most=15):
    """Dung cho toi `until`, moi `most` giay nhin man 1 lan (canh bi tan cong, khong bi coi la treo)."""
    while (left := until - time.time()) > 0:
        time.sleep(min(most, left))
        ctx.wd_reset(getattr(ctx, "step_limit", None))
        ctx.shot()


def first_back(ctx, now):
    st = getattr(ctx, "store", None)
    v = [m["return_at"] for m in ((st.inst(ctx.dev.idx) if st else None) or {}).get("marches") or [] if m.get("return_at")]
    return min((t for t in v if t > now), default=None)


def ask_return(ctx, t0):
    """Trong ngay dua: doi dau tien sap ve -> cho toi truoc ask_lead_min phut thi xin buff (1 lan / cuoc dua)."""
    now, idx, c = time.time(), ctx.dev.idx, rcfg(ctx.cfg)
    back = first_back(ctx, now)
    at = ask_at(ctx.mem, idx, ctx.cfg, now, back)
    if at is None or now < at - 120:
        return False
    base = where(ctx)
    _wait(ctx, back - c["ask_lead_min"] * 60)
    ok = any(ask(ctx, back, base) for _ in range(ASK_TRIES) if time.time() < back - 15)
    if ok:
        ctx.mem.set_fact(idx, ASKED, t0)
    return ok


def session(ctx, t0):
    """O lai quanh 0h: xin buff truoc khi doi dau tien ve ask_lead_min phut, doi nao ve thi gui di tiep ngay."""
    from bot.modules import gather
    c, r, idx = rcfg(ctx.cfg), rules(rcfg(ctx.cfg)), ctx.dev.idx
    log.info("Dua thu thap: truc quanh 0h UTC (%s)", time.strftime("%H:%M", time.localtime(t0)))
    base = where(ctx)
    stocked = False
    chat_on = c["ask_buff"] and (ctx.cfg.get("chat") or {}).get("hello", True)
    said, legions = not chat_on, 0
    asks, sent_at, on_time = 0, None, 0         # sent_at: so doi o ngoai sau lan gui lai gan nhat
    ctx.ensure_world()
    while time.time() < t0 + r.window_s + TAIL_S:
        ctx.wd_reset(getattr(ctx, "step_limit", None))
        if not ctx.find("common/btn_to_city"):
            ctx.ensure_world()
        if time.time() < t0 - 100 and not stocked:
            stocked = True
            stock(ctx, t0 - 20)            # luc 0h ai cung gui lai -> co san toa do
        rows = rows_of(ctx)
        now = time.time()
        steps = D.finale(rows, now, t0, r)
        on_time = max(on_time, len(steps))
        if now < t0 or not legions:
            legions = max(legions, len(rows))
        first = min((s.arrive for s in steps), default=None)
        ask_t = first - c["ask_lead_min"] * 60 if first and not said and asks < ASK_TRIES else None
        if ask_t and now >= ask_t:
            asks += 1                          # hong (thong bao che o nhap, lac man) -> thu lai ngay
            base = base or where(ctx)
            if ask(ctx, first, base):
                said = True
                ctx.mem.set_fact(idx, ASKED, t0)
            continue
        if now >= t0 and len(rows) != sent_at:
            gather.run(ctx)                    # quan da ve -> gui di tiep ngay, khong cho het khung
            ctx.ensure_world()
            sent_at = len(rows_of(ctx))
            continue
        if now >= t0 and not steps:
            break
        _wait(ctx, min([now + 15, *([ask_t] if ask_t else []), *([t0] if now < t0 else [])]))
    ctx.mem.set_fact(idx, DONE, t0)
    ctx.mem.set_fact(idx, RESULT, {"t0": t0, "on_time": on_time, "legions": legions, "asked": said})
    log.info("Dua thu thap: xong quanh 0h UTC, %d/%d doi roi mo trong khung, xin buff %s", on_time, legions,
             "xong" if said else "KHONG duoc")
    ctx.ensure_city()
    return on_time
