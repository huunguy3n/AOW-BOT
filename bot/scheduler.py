"""Bo lap lich (giai doan A2-A3): quyet dinh KHI NAO ghe tai khoan nao va chay BUOC nao.

Ham thuan: chi doc tri nho (bot/memory.py), khong mo game -> test offline (tools/sim_schedule.py).
Chu du an chot 2026-11-19:
  - Chi 3 viec duoc keo may len (trigger): XAY NHA (mainquest/quests), THU THAP (gather), NGHIEN CUU (research).
    Ngoai le: tai khoan dang bat 'tutorial' ma chua xong tan thu -> luon can choi tiep.
  - Moi buoc khac (cham do, qua, nhiem vu ngay, lien minh, tinh bao, huan luyen...) chi chay kem khi may da bat.
  - Tran an toan: qua schedule.max_gap_min (240) khong ghe -> van vao 1 lan, chay moi buoc bat.
  - Reset ngay 0h UTC (khong keo may, chi la ly do ghi kem).
Thu tu buoc trong 1 lan ghe van theo ORDER (runner), lich chi chon buoc nao + luc nao.
"""
import json, time
from dataclasses import dataclass, field

from aowbot.domain import builders as builders_dom, marches, warday
from bot import hqlevel, intel_watch, stepgate

DEFAULTS = {"max_gap_min": 240, "min_gap_min": 10, "batch_window_min": 5, "idle_check_min": 15,
            "gather_retry_min": 60, "unknown_return_min": 60, "build_every_min": 120, "research_every_min": 120, "extra_every_min": 180, "tutorial_every_min": 30,
            "research_hq_min": 7, "daily_reset_utc": 0, "intel_priority_hq": 15,
            "empty_cap_min": 60}


@dataclass
class Plan:
    ready: bool            # co viec ngay bay gio
    at: float = None       # lan som nhat co viec (None = khong biet / khong keo may)
    why: str = ""
    confident: bool = True  # False = uoc luong theo chu ky (khi ghe thi cu chay de kiem tra)


@dataclass
class Visit:
    idx: int
    at: float
    steps: list = field(default_factory=list)
    why: str = ""
    full: bool = False     # ghe vi tran an toan -> chay moi buoc bat


def sched_cfg(cfg):
    return {**DEFAULTS, **(cfg.get("schedule") or {})}


def _last(mem, idx, step):
    r = mem.query("SELECT started, result, ret FROM runs WHERE inst=? AND step=? ORDER BY started DESC LIMIT 1",
                  (idx, step))
    return r[0] if r else (None, None, None)


def _hhmm(t):
    return time.strftime("%H:%M", time.localtime(t))


# ---------- ban do the gioi ----------
WORLD_STEPS = ("gather", "rebels")   # buoc can ban do the gioi


def world_ready(mem, idx, cfg=None, now=None, recheck_h=6):
    """Ban do the gioi da mo chua (chu du an 2026-11-20: "o < cf6 chua the mo the gioi ngoai").
    - biet cap nha chinh < world.min_hq_level (6) -> chua mo
    - lan thu gan nhat (trong recheck_h gio) nut chuyen ban do khong co tac dung -> chua mo
    - con lai (da mo / chua biet) -> cho thu."""
    now = now or time.time()
    w = (cfg or {}).get("world", {})
    hq = mem.fact(idx, "hq_level")
    if hq is not None and hq < w.get("min_hq_level", 6):
        return False
    r = mem.query("SELECT value, seen_at FROM facts WHERE inst=? AND key='world_open'", (idx,))
    if r and r[0][0] == "false" and now - (r[0][1] or 0) < w.get("recheck_h", recheck_h) * 3600:
        return False
    return True


# ---------- plan() tung trigger ----------
def march_slots(total, used, observed_at, timers, now, unknown_return_s):
    """Doi ranh + lan som nhat co doi ve (A-FIX-1). Luat nam o aowbot.domain.marches; ham nay chi doi sang dang
    cua lich: (so ranh, (luc, ly do, tin cay) | None)."""
    a = marches.availability(marches.MarchObservation(total, used, observed_at, timers), now, unknown_return_s)
    r = a.next_return
    if r is None:
        return a.free, None
    return a.free, (r.at, f"{'uoc luong doi ve' if r.estimated else 'doi ve'} {_hhmm(r.at)}", r.confident)


def typical_return_s(mem, idx, default_s, look=60):
    """Thoi gian tu luc quan sat toi luc doi ve cua cac doi DA doc duoc dong ho o may nay (phan vi 25 %,
    aowbot.domain.marches.lower_quartile) - dung cho doi khong doc duoc dong ho."""
    gaps = []
    for at, rows in mem.query("SELECT at, marches FROM observations WHERE inst=? AND marches IS NOT NULL "
                              "ORDER BY at DESC LIMIT ?", (idx, look)):
        try:
            rows = json.loads(rows or "[]")
        except ValueError:
            continue
        gaps += [m["return_at"] - at for m in rows if isinstance(m, dict) and m.get("return_at")]
    return marches.lower_quartile(gaps, default_s)


def plan_gather(mem, idx, sc, now, cfg=None):
    g = (cfg or {}).get("gather", {})
    if not world_ready(mem, idx, cfg, now):
        return Plan(False, None, "ban do the gioi chua mo")
    hq = mem.fact(idx, "hq_level")
    if g.get("load_ge_mine", True) and hq is not None and hq < g.get("min_hq_level", 0):
        return Plan(False, None, f"nha chinh {hq} < {g.get('min_hq_level', 9)}: chua thu thap")
    total = mem.fact(idx, "march_total")
    timers = mem.timers(idx, "march:")
    if total is None:  # chua doc duoc (vd ban do the gioi chua mo) -> thu lai theo chu ky, khong ghe moi min_gap
        t, _, _ = _last(mem, idx, "gather")
        at = (t or 0) + sc["gather_retry_min"] * 60
        return Plan(at <= now, at, "chua biet so doi hanh quan", confident=False)
    free, nxt = march_slots(total, mem.fact(idx, "march_used"), mem.fact(idx, "observed_at"),
                            [(d, c) for _, d, c, _ in timers], now,
                            typical_return_s(mem, idx, sc["unknown_return_min"] * 60))
    from bot import gather_race
    held = gather_race.holding(mem, idx, cfg, now) if cfg else None
    t = _last(mem, idx, "gather")[0] if held else None
    if held and free and (now < held or (t or 0) < held):     # 31/12: giu quan de chuyen canh gio roi mo sau 0h UTC
        return Plan(held <= now, held, f"{RACE}: gui chuyen cuoi {_hhmm(held)}")
    cands = []
    keep = mem.fact(idx, "rebels_reserve") or 0      # doi de danh cho phan quan khong phai viec cua thu thap
    if free > keep:  # co doi ranh: vua gui ma van ranh (khong co mo vua tai trong / het linh) -> cho gather_retry_min
        t, _, _ = _last(mem, idx, "gather")
        # 26/12 (chu du an: "ghe ma khong co gi lam gay ton tai nguyen"): lan truoc gui 0 doi -> gian x2
        zeros = zero_streak(mem.query("SELECT ret FROM runs WHERE inst=? AND step='gather' ORDER BY started DESC LIMIT 6", (idx,)))
        gap = sc["gather_retry_min"] * 60
        if zeros:
            gap = min(max(gap, sc["min_gap_min"] * 60) * 2 ** zeros, max(gap, sc["build_every_min"] * 60))
        cands.append(((t or 0) + gap, f"{free} doi ranh" + (f", {zeros} lan truoc khong gui duoc" if zeros else ""), True))
        # 29/12 (chu du an: uu tien tai khoan chinh): doi VE SAU lan thu thap truoc la viec moi -> gui ngay, khong cho gian
        back = [d + marches.RETURN_SLACK_S for _, d, _, _ in timers if (t or 0) < d <= now - marches.RETURN_SLACK_S]
        if back and idx in ((cfg or {}).get("main_accounts") or []):
            cands.append((min(back), f"doi ve {_hhmm(min(back))}", True))
    if nxt:  # doi dang di som nhat ve thanh (dong ho that, hoac uoc luong cho doi khong doc duoc dong ho)
        cands.append(nxt)
    # 26/12: khong ghe chi de doc gio thu thap luc doi toi mo nua (truoc: luat 21/11, 109 luot / 36 gio) - gio ve lay tu
    # thoi gian thu thap da hoc (gather_dur) / uoc luong (typical_return_s)
    if not cands:
        return Plan(False, None, "khong co doi nao gui duoc")
    at, why, conf = min(cands)
    return Plan(at <= now, at, why, confident=conf)


RACE = "dua thu thap"
BUILD_STEPS = ("upgrade", "construct", "mainquest", "quests")   # P13e-3: construct cung la buoc xay (lich + chuoi 'tho ranh')


def build_slots(mem, idx, cfg):
    """P13f-1: so tho dung duoc = build.max_builders cua may, kep xuong theo so o game bao (xem domain.builders)."""
    bc = (cfg or {}).get("build") or {}
    total = mem.fact(idx, "builders_total")
    try:
        total = int(total) if total is not None else None
    except (TypeError, ValueError):
        total = None
    seen = mem.fact(idx, "builder_slots")        # doc tren bang tho xay (build.note_slots)
    return builders_dom.effective_max(seen if seen in (1, 2) else bc.get("max_builders", 1), total)


def builder_idle_now(mem, idx, cfg):
    """May dang co tho RANH theo tri nho (observe lan truoc)? -> (bool, busy, toi_da)."""
    busy = mem.fact(idx, "builders_busy")
    maxb = build_slots(mem, idx, cfg)
    try:
        busy = int(busy) if busy is not None else None
    except (TypeError, ValueError):
        busy = None
    return busy is not None and busy < maxb, busy, maxb


def build_streak(rows, since=0):
    """So LAN GHE lien tiep gan nhat (moi nhat truoc) ma moi buoc xay (mainquest/quests) deu khong bat dau duoc
    cong trinh nao (ret 0 / trong / loi - bat ke ket qua ok hay khong, A-FIX-3). Lan chay truoc `since`
    (trang thai doi: vd cap nha chinh moi) khong tinh. rows: [(visit, started, ret)] sap moi -> cu."""
    streak, cur = 0, None
    for visit, started, ret in rows:
        if started < since:
            break
        try:
            v = float(ret) if ret not in (None, "", "null") else 0.0
        except (TypeError, ValueError):
            break                       # gia tri khong phai so = co viec
        if v > 0:
            break
        if visit != cur:
            streak, cur = streak + 1, visit
    return streak


def build_gap_s(streak, sc):
    """Khoang cach giua 2 lan ghe 'tho ranh': min_gap, x2 moi lan ghe trang tay (16/12; truoc la moi 2 lan - sau 3 lan
    van 20 phut/lan), toi da build_every_min."""
    base = sc["min_gap_min"] * 60
    return min(base * 2 ** streak, max(base, sc["build_every_min"] * 60))


def build_done(mem, idx, cfg):
    """19/12: nha chinh da toi gioi han cua farm -> tai khoan dung xay (bot.build.cap_done)."""
    from bot import build
    return build.cap_done(cfg, mem.fact(idx, "hq_level"))


def hq_waiting(mem, idx, now):
    """16/12: ke hoach nha chinh dang cho tai nguyen da biet so CAN va chac chan chua du -> epoch het cho | None."""
    from aowbot.domain import hqplan as dom
    d = mem.fact(idx, "hq_plan")
    try:
        p = dom.HqPlan.from_json(d) if d else None
    except Exception:              # noqa: BLE001 - du lieu cu hong -> luat cu
        return None
    if not p or p.status is not dom.Status.WAIT_RESOURCES or not p.need:
        return None
    res = mem.fact(idx, "resources")
    end = p.at + dom.NEED_MAX_S
    if now >= end or dom.need_met(p.need, res if isinstance(res, dict) else None) is not False:
        return None
    return end


def plan_build(mem, idx, sc, now, step, cfg=None):
    # so tho dang xay (observe doc icon bua "x/y") < so tho dung duoc (farm 1, TK chinh #1: 2) -> co tho ranh: xay ngay
    busy = mem.fact(idx, "builders_busy")
    maxb = build_slots(mem, idx, cfg)
    if busy is not None and busy < maxb:
        from bot import hqplan
        lab = hqplan.lab_of(mem, idx, cfg, now)        # 25/12: So Cong Nghe truoc nha chinh
        if lab == "wait":
            w = mem.fact(idx, hqplan.LAB_KEY)
            end = min(w["need_at"] + hqplan.dom.NEED_MAX_S, w["since"] + hqplan.LAB_HOLD_S)
            return Plan(False, end, f"tho xay ranh nhung So Cong Nghe cho du tai nguyen (toi {_hhmm(end)})")
        hold = None if lab == "ready" else hq_waiting(mem, idx, now)
        if hold:      # tho ranh nhung nha chinh cho du tai nguyen -> khong keo may len (observe moi lan ghe cap nhat so)
            return Plan(False, hold, f"tho xay ranh nhung nha chinh cho du tai nguyen (toi {_hhmm(hold)})")
        t, _, _ = _last(mem, idx, step)
        gap = sc["min_gap_min"] * 60
        if sc.get("build_backoff", True):
            # 2026-11-21: 111 lan ghe / 13,3 h vi 'tho ranh' ma khong xay duoc -> lan thu truoc trang tay thi gian
            # chu ky; doi cap nha chinh (A-FIX-2: seen_at chi doi khi gia tri doi) -> dem lai tu dau
            ph = ",".join("?" * len(BUILD_STEPS))
            rows = mem.query(f"SELECT visit, started, ret FROM runs WHERE inst=? AND step IN ({ph}) "
                             "ORDER BY started DESC LIMIT 40", (idx, *BUILD_STEPS))
            hq = mem.query("SELECT seen_at FROM facts WHERE inst=? AND key='hq_level'", (idx,))
            streak = build_streak(rows, (hq[0][0] or 0) if hq else 0)
            gap = build_gap_s(streak, sc)
        at = max((t or 0) + gap, now - 1)
        why = f"tho xay ranh ({busy}/{maxb})" + (f", {gap // 60:.0f} phut/lan sau {streak} lan khong xay duoc"
                                                 if gap > sc["min_gap_min"] * 60 else "")
        return Plan(at <= now, at, why)
    tm = mem.timers(idx, "build")
    if tm:
        return Plan(tm[0][1] <= now, tm[0][1], f"xay xong {_hhmm(tm[0][1])}")
    t, _, _ = _last(mem, idx, step)
    # 26/12: khong biet co viec thi khong keo may len chi de kiem tra - chay kem luot ghe khac (at None, confident False)
    return Plan((t or 0) + sc["build_every_min"] * 60 <= now, None, "kiem tra xay (chay kem)", confident=False)


def plan_research(mem, idx, sc, now):
    hq = mem.fact(idx, "hq_level")
    need = mem.fact(idx, "research_wait_hq")     # Q3: node can nha chinh len cap -> khong keo may toi khi HQ doi
    if need is not None and (hq is None or hq <= need):
        return Plan(False, None, f"nghien cuu cho nha chinh > {need}")
    if hq is not None and hq < sc["research_hq_min"]:
        return Plan(False, None, f"nha chinh {hq} < {sc['research_hq_min']}: chua mo nghien cuu")
    lab = mem.fact(idx, "research_wait_lab_until")      # dang nang cap Vien nghien cuu de mo node (research.upgrade_lab)
    try:
        lab = float(lab) if lab is not None else None
    except (TypeError, ValueError):
        lab = None
    if lab and lab > now:
        return Plan(False, lab, f"cho nang cap Vien nghien cuu xong {_hhmm(lab)}")
    from bot.modules.research import nores_until          # P2 + 16/12: thieu tai nguyen -> gian chu ky / cho du so CAN
    res = mem.fact(idx, "resources")
    nores = nores_until(mem.fact(idx, "research_nores"), now, res if isinstance(res, dict) else None) or 0
    if nores > now:
        return Plan(False, nores, f"nghien cuu thieu tai nguyen, thu lai {_hhmm(nores)}")
    tm = mem.timers(idx, "research")
    t, _, _ = _last(mem, idx, "research")
    if tm and not (tm[0][1] <= now and t and t > tm[0][1]):
        # 16/12: moc 'nghien cuu xong' DA QUA va buoc research da chay sau moc (khong bat dau duoc gi -> moc khong doi)
        # -> moc cu, bo qua (truoc day #1 bi keo len 327 lan vi moc 04/12)
        return Plan(tm[0][1] <= now, tm[0][1], f"nghien cuu xong {_hhmm(tm[0][1])}")
    q = mem.fact(idx, "queue_research")                  # P2: observe doc duoc "0/1" (anh chu so) -> hang ranh, lam som
    if isinstance(q, (list, tuple)) and len(q) == 2 and q[0] < q[1]:
        # lan ghe truoc khong bat dau duoc (tra 0) -> gian: min_gap x2 moi 2 lan, toi da research_every_min
        rows = mem.query("SELECT ret FROM runs WHERE inst=? AND step='research' ORDER BY started DESC LIMIT 12", (idx,))
        streak = 0
        for (ret,) in rows:
            try:
                if float(ret or 0) > 0:
                    break
            except (TypeError, ValueError):
                pass
            streak += 1
        base = sc["min_gap_min"] * 60
        gap = min(base * 2 ** streak, max(base, sc["research_every_min"] * 60))
        at = max((t or 0) + gap, now - 1)
        return Plan(at <= now, at, f"hang nghien cuu ranh ({q[0]}/{q[1]})"
                    + (f", {gap // 60:.0f} phut/lan sau {streak} lan khong bat dau duoc" if streak >= 2 else ""))
    return Plan((t or 0) + sc["research_every_min"] * 60 <= now, None, "kiem tra nghien cuu (chay kem)", confident=False)


# ---------- phan quan tap kich ----------
def rebels_done_today(mem, idx, now=None, reset_utc=0):
    """So luot Phan quan da danh tu luc reset ngay (tong gia tri buoc 'rebels' tra ve)."""
    now = now or time.time()
    n = 0
    for (ret,) in mem.query("SELECT ret FROM runs WHERE inst=? AND step='rebels' AND started>=?",
                            (idx, last_reset(now, reset_utc))):
        try:
            n += int(float(ret or 0))
        except (TypeError, ValueError):
            pass
    # Chu du an 2026-11-28: muc tieu 5 luot/ngay la TAP KET PHAN QUAN CO GIAP. So "Gui Qua Thuong x/y" (bang Qua tang
    # lien minh) dem MOI lan danh phan quan (ca phan quan thuong qua Tinh bao) -> #1 27/11 "da du 18/5" ma khong danh Co
    # giap lan nao. Khong dung so do nua; chi dem tap ket Co giap buoc rebels da mo (fact rebels_attacks_game van ghi
    # de hien tren web).
    return n


def rebels_ready(mem, idx, cfg=None, now=None):
    """Chu du an 2026-11-21: nha chinh >= rebels.min_hq_level (15) moi danh; 5 luot/ngay du thi thoi.
    -> (True|False, ly do). Chua biet cap nha chinh -> cho thu (module tu kiem tra man hinh)."""
    rc = (cfg or {}).get("rebels", {})
    hq = mem.fact(idx, "hq_level")
    if hq is not None and hq < rc.get("min_hq_level", 0):
        return False, f"nha chinh {hq} < {rc.get('min_hq_level', 0)}"
    done = rebels_done_today(mem, idx, now, sched_cfg(cfg or {})["daily_reset_utc"])
    if done >= rc.get("daily_target", 5):
        return False, f"da du {done}/{rc.get('daily_target', 5)} luot hom nay"
    return True, f"{done}/{rc.get('daily_target', 5)} luot hom nay"


def plan_intel(mem, idx, now, cfg=None):
    """26/12: bang Tinh bao da lam het, biet gio lam moi (fact intel_empty_until) -> do la lich that: ghe dung luc do.
    None = chua biet / da ghe sau moc -> chay kem nhu cu."""
    at = _fnum(mem.fact(idx, "intel_empty_until"))
    t, _, _ = _last(mem, idx, "intel")
    if at is None or (t and t >= at):
        return None
    # 27/12: dang cho moc ma da qua intel_recheck_min tu lan nhin gan nhat -> chay KEM luot ghe da co (confident False)
    every = ((cfg or {}).get("notify") or {}).get("intel_recheck_min", 60) * 60
    return Plan(at <= now, at, f"Tinh bao co ghim moi {_hhmm(at)}", confident=not intel_watch.recheck_due(mem, idx, now, every))


def plan_rebels(mem, idx, sc, now, cfg=None):
    ok, why = rebels_ready(mem, idx, cfg, now)
    if not ok:
        if "luot hom nay" in why:      # du luot -> lan toi sau reset ngay
            return Plan(False, last_reset(now, sc["daily_reset_utc"]) + 86400, why)
        return Plan(False, None, why)
    if not world_ready(mem, idx, cfg, now):
        return Plan(False, None, "ban do the gioi chua mo")
    t, _, _ = _last(mem, idx, "rebels")
    rc = (cfg or {}).get("rebels", {})
    base = rc.get("every_min", 60) * 60
    # 16/12: lan ghe truoc khong mo duoc tap ket (tra 0) -> gian x2 moi lan, toi da idle_cap_min (truoc day moi gio 1 lan)
    rows = mem.query("SELECT ret FROM runs WHERE inst=? AND step='rebels' AND started>=? ORDER BY started DESC LIMIT 8",
                     (idx, last_reset(now, sc["daily_reset_utc"])))
    streak = zero_streak(rows)
    gap = min(base * 2 ** streak, max(base, rc.get("idle_cap_min", 240) * 60))
    at = (t or 0) + gap
    # 25/12: het the luc tap ket (30 / lan) -> hen dung luc hoi du, khong gian theo so lan khong danh duoc
    st = (mem.fact(idx, "rebels_stamina") or {}).get("ready") if rc.get("legion_levels") else None
    if st and st > (t or 0):
        return Plan(st <= now, st, f"phan quan {why}, cho hoi the luc", confident=True)
    # 18/12 (#1): may co bang legion_levels - qua every_min thi chay KEM luot ghe da co (confident False), khong keo may
    ride = bool(rc.get("legion_levels")) and now - (t or 0) >= base
    return Plan(at <= now, at, f"phan quan {why}" + (f", {gap // 60:.0f} phut/lan sau {streak} lan khong danh duoc"
                                                      if streak else ""), confident=not ride)


def zero_streak(rows):
    """So lan chay lien tiep gan nhat (moi -> cu) tra 0 / rong. rows: [(ret,)]"""
    n = 0
    for (ret,) in rows:
        try:
            if float(ret or 0) > 0:
                break
        except (TypeError, ValueError):
            break
        n += 1
    return n


# ---------- ngay chien tranh + moc the luc ----------
def war_cfg(cfg):
    """Cau hinh warday day du (aowbot.domain.warday.wcfg: lich tuan, cong tac tay, khien)."""
    return warday.wcfg((cfg or {}).get("warday"))


def _fnum(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def war_days(mem, idx, cfg, now=None):
    """Ngay chien tranh: lich tuan + cong tac tay + bang thong bao / banner + ngay khai tay (chu du an 2026-11-23)."""
    return warday.resolve_days(war_cfg(cfg), _fnum(mem.fact(idx, "war_notice_seen")), now or time.time(),
                               _fnum(mem.fact(idx, "war_banner_seen")))


def war_window(mem, idx, cfg, now):
    c = war_cfg(cfg)
    return warday.active_window(now, war_days(mem, idx, cfg, now), c["lead_h"], c["tail_min"])


HOME_KEY = "troops_home_until"


def home_until(mem, idx, now):
    """30/12 (chu du an): bi tan cong ma da co khien -> quan o nha toi het khien. -> moc con hieu luc | None."""
    t = _fnum(mem.fact(idx, HOME_KEY)) if mem else None
    return t if t is not None and t > now else None


def war_blocks(mem, idx, step, cfg, now):
    """Buoc dua quan ra ngoai thu thap bi cam trong cua so chien tranh (phan quan duoc phep)."""
    return war_cfg(cfg)["enabled"] and step in warday.BLOCK_STEPS and war_window(mem, idx, cfg, now) is not None


def timed_login_due(mem, idx, cfg, now):
    """P7-11: dang trong khung "Dang nhap hen gio" (18-19h / 8-9h UTC) ma chua ghe nhan."""
    c = war_cfg(cfg)
    return bool(c["enabled"] and c["timed_login"] and warday.timed_login_due(
        now, _fnum(mem.fact(idx, "timed_login_at")), c["timed_login_windows_utc"], c["timed_login_delay_min"]))


def stamina_due(mem, idx, cfg, now):
    """Moc the luc 0h/8h/15h UTC hoac khung Dang nhap hen gio (P7-11) -> notify/rewards chay kem de nhan."""
    c = war_cfg(cfg)
    return bool(c["enabled"] and c["stamina"] and warday.stamina_due(now, mem.fact(idx, "stamina_claim_at"),
                                                                      c["stamina_delay_min"])) \
        or timed_login_due(mem, idx, cfg, now)


WAR_RETRY_S = 120      # ngay chien tranh, khien da / sap het ma lan ghe truoc khong bat duoc -> ghe lai sau N giay


def shield_until(mem, idx, c):
    """Han khien dang biet (doc man hinh / ghi luc bat), da tinh viec Hiep uoc chuan bi xong thi ghi de. None = chua biet."""
    peace_at, out = _fnum(mem.fact(idx, "peace_at")), []
    for key in ("shield_until", "war_shield_until"):
        t = _fnum(mem.fact(idx, key))
        if t is not None:
            seen = mem.query("SELECT seen_at FROM facts WHERE inst=? AND key=?", (idx, key))
            out.append(warday.peace_override(c, t, seen[0][0] if seen else None, peace_at))
    return max(out, default=None)


def war_uncovered(mem, idx, cfg, now):
    """Ngay chien tranh ma khien da het / sap het -> True: khong cho min_gap (26/12 #11 ho khien, hen lai 10 phut sau)."""
    c = war_cfg(cfg)
    if not c["enabled"]:
        return False
    sp = warday.shield_plan(now, war_days(mem, idx, cfg, now), shield_until(mem, idx, c), c, _fnum(mem.fact(idx, "peace_at")))
    return sp.action is not None and war_window(mem, idx, cfg, now) is not None


def plan_warday(mem, idx, sc, now, cfg=None):
    """Keo may len dung moc the luc (0h/8h/15h UTC) va dung gio can bat/gia han khien ngay chien tranh."""
    c = war_cfg(cfg)
    if not c["enabled"]:
        return None
    cands = []
    if c["stamina"]:
        at = warday.stamina_next_at(now, mem.fact(idx, "stamina_claim_at"), c["stamina_delay_min"])
        cands.append((at, "moc the luc " + _hhmm_utc(warday.last_stamina_mark(max(at, now)))))
    if c["timed_login"]:    # P7-11: hen gio co dinh - ghe moi may trong khung Dang nhap hen gio
        at = warday.timed_login_next_at(now, _fnum(mem.fact(idx, "timed_login_at")), c["timed_login_windows_utc"],
                                        c["timed_login_delay_min"])
        if at is not None:
            cands.append((at, "dang nhap hen gio " + _hhmm_utc(at)))
    until = shield_until(mem, idx, c)
    sp = warday.shield_plan(now, war_days(mem, idx, cfg, now), until, c, _fnum(mem.fact(idx, "peace_at")))
    if sp.at is not None:
        cands.append((sp.at, sp.why))
    if not cands:
        return None
    at, why = min(cands)
    return Plan(at <= now, at, why)


def plan_shield(mem, idx, now, cfg):
    """18/12 (#1 ho khien 23 h du Hiep uoc mien phi da hoi): hen buoc shield dung luc Hiep uoc hoi xong. None = de buoc
    chay kem nhu cu (chua tung biet khien / trong cua so ngay chien tranh - buoc warday lo)."""
    if war_window(mem, idx, cfg, now) is not None:
        return None
    t, _, _ = _last(mem, idx, "shield")
    retry = float(((cfg or {}).get("shield") or {}).get("retry_min", 180)) * 60
    at = warday.peace_next_at(war_cfg(cfg), _fnum(mem.fact(idx, "peace_at")), _fnum(mem.fact(idx, "shield_until")),
                              t, retry)
    if at is None:
        return None
    return Plan(at <= now, at, f"Hiep uoc hoa binh hoi xong {_hhmm(at)}")


def _hhmm_utc(t):
    return time.strftime("%H:%M UTC", time.gmtime(t))


def plan_step(mem, idx, step, sc, now, enabled, cfg=None):
    if step == "warday":
        return plan_warday(mem, idx, sc, now, cfg)
    if step == "shield":
        return plan_shield(mem, idx, now, cfg)
    home = home_until(mem, idx, now) if step in ("gather", "rebels") else None
    if home:
        return Plan(False, home, "giu quan o nha (vua bi tan cong)")
    if step in warday.BLOCK_STEPS and war_blocks(mem, idx, step, cfg, now):
        w = war_window(mem, idx, cfg, now)
        from bot import war_recall     # 26/12: doi o mo ve sau gio G -> ghe de goi ve
        last = _fnum(mem.fact(idx, war_recall.AT_FACT)) or 0
        if war_recall.late_marches(war_recall.seen_marches(mem, idx), now, w.day - 60 * war_cfg(cfg)["recall_margin_min"]):
            at = max(now, last + war_recall.RETRY_S)
            return Plan(at <= now, at, "ngay chien tranh: goi quan thu thap ve")
        return Plan(False, w.end, "ngay chien tranh: cam thu thap")
    if step == "intel":
        return plan_intel(mem, idx, now, cfg)
    if step == "rebels":
        return plan_rebels(mem, idx, sc, now, cfg)
    if step == "gather":
        if enabled.get("tutorial") and not mem.fact(idx, "tutorial_done"):
            # dang tan thu: ban do the gioi chua mo, nha chinh < min_hq_level -> khong keo may moi gio (#4 2026-11-19)
            return Plan(False, None, "dang tan thu: chua thu thap")
        return plan_gather(mem, idx, sc, now, cfg)
    if step == "upgrade":       # Q2: xay theo nha chinh - HQ da toi gioi han (30 = toi da) thi bo muc tieu xay
        hq, cap = mem.fact(idx, "hq_level"), ((cfg or {}).get("build") or {}).get("hq_max_level", 30)
        if hq is not None and hq >= cap:
            return None
        return plan_build(mem, idx, sc, now, step, cfg)
    if step in ("mainquest", "quests", "construct"):
        if build_done(mem, idx, cfg):      # chu du an 19/12: het viec xay -> khong keo may vi tho ranh, chi chay kem
            return None
        return plan_build(mem, idx, sc, now, step, cfg)
    if step == "research":
        return plan_research(mem, idx, sc, now)
    if step == "teams":
        return plan_teams(mem, idx, cfg, now)
    if step == "train":
        return plan_train(mem, idx, cfg, now)
    if step == "tutorial" and enabled.get("tutorial") and not mem.fact(idx, "tutorial_done"):
        newbie = hqlevel.unfinished(None, mem.fact(idx, "hq_level"))     # P14: tan thu khong bi treo nhieu gio
        if not newbie and (mem.fact(idx, "tutorial_need_power") or (mem.fact(idx, "tutorial_wait_until") or 0) > now):
            return None  # thua lien, dang cho tang luc chien -> khong keo may, chi chay kem (extra_every_min)
        # chu ky rieng: neu khong 4 may dang bat tan thu se duoc ghe moi min_gap phut (ke ca may dang ket, #4 2026-11-19)
        t, _, _ = _last(mem, idx, "tutorial")
        at = (t or 0) + sc["tutorial_every_min"] * 60
        return Plan(at <= now, at, "tan thu chua xong")
    return None  # khong phai trigger


def plan_teams(mem, idx, cfg, now):
    """28/12 (chu du an): me T3 cua loai doi dang thieu luyen xong -> ghe de them vao doi va luyen tiep. Hai lan cach nhau
    it nhat teams.t3_batch_gap_min (me ngan khong keo may lien tuc)."""
    from bot.modules import legions
    ends = legions.batches(mem, idx)
    if not ends:
        return None
    gap = float(((cfg or {}).get("teams") or {}).get("t3_batch_gap_min", 60)) * 60
    last = max(float((mem.fact(idx, "t3_fill") or {}).get("at") or 0), 0)
    t, _, _ = _last(mem, idx, "teams")
    if t and t > ends[0]:               # da chay sau khi luyen xong ma chua them duoc -> cach ra, khong keo may lien tuc
        last = max(last, t)
    at = max(ends[0], last + gap)
    return Plan(at <= now, at, f"luyen xong linh T3 {_hhmm(ends[0])}")


def plan_train(mem, idx, cfg, now):
    """31/12: tai khoan co muc huan luyen rieng -> ghe dung luc me linh luyen xong de nha linh khong dung. Khac: chay kem.
    01/01 (chu du an: "dao tao xong thi phai ghe de train tiep, toi khi dat muc tieu"): con loai chua du thi luon co hen -
    me xong, het han cho tai nguyen, hoac khong biet gio xong (me bam tay, khong doc duoc dong ho) -> xem lai sau
    train.goal_recheck_min. Du ca 3 loai -> thoi hen."""
    from bot.modules import legions, train
    want = train.goal(cfg)
    if not want:
        return None
    pending = train.goal_pending(mem, idx, want, now)
    if not pending:
        return None
    t = _last(mem, idx, "train")[0] or 0
    nores = float((mem.fact(idx, train.NORES_FACT) or {}).get("until") or 0)
    if nores > now:                                      # buoc train khong mo nha linh truoc moc nay
        return Plan(False, nores, f"cho tai nguyen luyen linh toi {_hhmm(nores)}")
    busy = mem.fact(idx, legions.BUSY_FACT) or {}
    ends = [(e, f"luyen xong me linh {_hhmm(e)}") for e in legions.batch_ends(mem, idx) if e > t]
    if any(float((busy.get(str(k)) or {}).get("until") or 0) <= t for k in pending):
        at = t + ((cfg.get("train") or {}).get("goal_recheck_min", 60)) * 60 if t else now
        ends.append((at, "chua ro gio xong me linh, chua dat muc tieu"))
    if nores > t:
        ends.append((nores, "het han cho tai nguyen luyen linh"))
    if not ends:
        return None
    at, why = min(ends)
    return Plan(at <= now, at, why)


DAILY = ("daily", "rewards", "notify", "play")   # play: 3 luot dau truong mien phi + cuop boc theo ngay
STAMINA_STEPS = ("notify", "rewards")   # moc the luc: nhan qua online/phuc loi
# xep vao moi lan ghe; tu gioi han ben trong: reddots (tan suat/thoi gian - A-OPT-1, PM 2026-11-23), heal (bot/modules/heal.py)
ALWAYS = ("reddots", "heal")


def last_reset(now, hour_utc):
    day = 86400
    t = (now // day) * day + hour_utc * 3600
    return t if t <= now else t - day


NO_IDLE_STRETCH = ("intel", "shield")   # P13l: tra 0 vi bam hut / het quan -> KHONG gian chu ky (x2/x4 = toi 12 gio khong lam)


def intel_priority(mem, idx, cfg):
    """P13l (chu du an t98u: dau game Tinh bao la nguon tai nguyen chinh): nha chinh < schedule.intel_priority_hq (15)
    hoac CHUA BIET cap -> Tinh bao vao MOI luot ghe va chay som. 0 = tat."""
    need = sched_cfg(cfg or {}).get("intel_priority_hq", 15)
    if not need:
        return False
    try:
        return int(mem.fact(idx, "hq_level")) < int(need)
    except (TypeError, ValueError):
        return True


def with_intel_step(mem, idx, steps, names, order, cfg, now):
    """P13l: may uu tien Tinh bao -> them 'intel' vao luot du chua toi chu ky chay kem (buoc loi/ket dang tam bo van
    bo). Giu thu tu `order`."""
    if ("intel" not in names or "intel" in steps or mem.backoff_until(idx, "intel") > now
            or not intel_priority(mem, idx, cfg)):
        return steps
    pos = {n: i for i, n in enumerate(order)}
    return sorted({*steps, "intel"}, key=lambda n: pos.get(n, 99))


def loot_pending(mem, idx, step, cfg, now):
    """Chu du an 2026-11-27: moi luot ghe deu di cuop (lam moi toi khi cuop duoc 1 xe) khi con luot -> 'play' vao moi
    luot. Chua tung doc so luot (may chua mo Loi choi) -> theo chu ky thuong."""
    lc = (cfg or {}).get("loot") or {}
    if step != "play" or not lc.get("enabled", True) or not lc.get("every_visit", True):
        return False
    f = mem.fact(idx, "loot_left")
    if not isinstance(f, dict):
        return False
    if f.get("at", 0) < last_reset(now, lc.get("reset_utc", 4)):
        return True                                     # qua gio reset -> co luot moi
    return f.get("left", 0) > 0


def rally_due(mem, idx, step, cfg, now):
    """24/12: tu dong gia nhap tap ket het 8 gio -> luot ghe nay chay kem buoc lien minh."""
    from bot.modules import autorally
    return step == "alliance" and autorally.due(mem, idx, cfg, now)


def mine_due(mem, idx, step, now):
    """24/12: xe SR/SSR dang cho nguoi ho tro ranh va da toi gio thu lai -> luot ghe nay chay kem 'play'."""
    w = mem.fact(idx, "mine_wait") if step == "play" else None
    return isinstance(w, dict) and any(0 < float((v or {}).get("until", 0)) <= now for v in w.values())


def extra_due(mem, idx, step, sc, now):
    """Buoc chay kem: chi chay neu lan chay cuoi da qua extra_every_min, hoac (buoc theo ngay) chua chay tu luc reset."""
    t, _, _ = _last(mem, idx, step)
    if t is None:
        return True
    if step in ("teams", "train"):      # tuong len cap / Sanh chien tranh xong / luyen xong T3 -> them linh ngay luot nay
        from bot.modules import legions
        if (legions.troops_grew(mem, idx, now) if step == "teams" else any(t < e <= now for e in legions.batches(mem, idx))):
            return True
    if step == "train":
        from bot.modules import legions
        if any(t < e <= now for e in legions.batch_ends(mem, idx)):
            return True
    if step in DAILY and t < last_reset(now, sc["daily_reset_utc"]):
        return True
    factor = 1 if step in NO_IDLE_STRETCH else value_factor(mem, idx, step)
    return now - t >= sc["extra_every_min"] * 60 * factor


def value_factor(mem, idx, step, look=4, cap=4):
    """H3: buoc chay kem lien tiep TRANG TAY (ket qua ok nhung tra ve 0) o may nay -> gian chu ky x2, x4 (toi da cap).
    Buoc vua co viec -> chu ky binh thuong. Gia tri tra ve khong phai so (dict...) coi nhu co viec."""
    zeros = 0
    for res, ret in mem.query("SELECT result, ret FROM runs WHERE inst=? AND step=? ORDER BY started DESC LIMIT ?",
                              (idx, step, look)):
        try:
            v = float(ret) if ret not in (None, "", "null") else 0.0
        except (TypeError, ValueError):
            break
        if res != "ok" or v != 0:
            break
        zeros += 1
    return min(cap, 2 ** (zeros // 2)) if zeros >= 2 else 1


def last_visit_end(mem, idx):
    r = mem.query("SELECT MAX(COALESCE(ended, started)) FROM visits WHERE inst=? "
                  "AND COALESCE(result, '') <> 'yielded'", (idx,))
    return r[0][0] if r and r[0][0] else None


FORCE_BUILD = ("construct", "upgrade", "mainquest")   # P13e-3: tho ranh -> 3 buoc nay luon vao luot (neu may bat chung)


def with_build_steps(mem, idx, steps, names, order, cfg, now):
    """P13e-3: may dang co tho RANH (tri nho) -> them construct/upgrade/mainquest vao luot du bi stepgate gian chu ky /
    thieu trigger (lan 02:15, 04:51, 07:35 #5: construct+mainquest bi tat). Buoc bi loi-backoff (watchdog) van bo qua.
    Giu thu tu `order`."""
    idle, _, _ = builder_idle_now(mem, idx, cfg)
    if not idle or build_done(mem, idx, cfg):
        return steps
    add = [n for n in FORCE_BUILD if n in names and n not in steps and mem.backoff_until(idx, n) <= now]
    if not add:
        return steps
    pos = {n: i for i, n in enumerate(order)}
    return sorted(set(steps) | set(add), key=lambda n: pos.get(n, 99))


NOT_WORK = ("observe", "reddots", "heal", "warday")   # tra > 0 khong chung to luot ghe co viec
URGENT = ("warday", "shield")                          # khien / moc co dinh: khong bi gian


MAIN_NOW = ("gather", "intel", "rebels", "mainquest", "quests", "daily", "train")   # tai khoan chinh: toi gio la ghe ngay (29/12)


def visit_gap_s(mem, idx, sc):
    """26/12 (chu du an: "ghe ma khong co gi lam gay ton tai nguyen"): k luot ghe lien tiep gan nhat khong lam duoc viec gi
    -> cach min_gap x 2^k, toi da empty_cap_min. Chan chung cho moi loai lich hen sai, luot nao co viec thi ve min_gap."""
    done = {}
    for visit, step, ret in mem.query("SELECT visit, step, ret FROM runs WHERE inst=? ORDER BY started DESC LIMIT 150", (idx,)):
        try:
            v = float(ret) if ret not in (None, "", "null") else 0.0
        except (TypeError, ValueError):
            v = 0.0 if step in NOT_WORK or ret == "{}" else 1.0
        done[visit] = done.get(visit, False) or (v > 0 and step not in NOT_WORK)
    k = next((i for i, ok in enumerate(done.values()) if ok), len(done))
    base = sc["min_gap_min"] * 60
    return min(base * 2 ** min(k, 6), max(base, sc["empty_cap_min"] * 60))


def decide_one(mem, idx, order, enabled, cfg, now):
    """-> Visit (at co the > now = chua toi luc)."""
    sc = sched_cfg(cfg)
    names = [n for n in order if enabled.get(n)]
    backoff = {n for n in names if mem.backoff_until(idx, n) > now}
    # P1: buoc dang gian chu ky / chua du dieu kien (bot.stepgate) -> khong chay; trigger da toi han cua no khong keo
    # may (truoc day mainquest tra 0 van keo may moi min_gap); hen tuong lai (vd moc the luc cua warday) van giu
    backoff |= {n for n in names if stepgate.planned_skip(mem, idx, n, cfg, now)}
    last = last_visit_end(mem, idx)
    plans = {n: plan_step(mem, idx, n, sc, now, enabled, cfg) for n in names}
    trig = {n: p for n, p in plans.items() if p is not None
            and (n not in backoff or (mem.backoff_until(idx, n) <= now and p.at is not None and p.at > now))}
    cap = (last or 0) + sc["max_gap_min"] * 60
    soon = now + sc["batch_window_min"] * 60
    nexts = [p.at for p in trig.values() if p.at is not None]
    boss_at = None
    if "alliance" in names and "alliance" not in backoff:   # 31/12: gio cuoi cua BOSS lien minh
        from bot.modules import boss_rally
        boss_at = boss_rally.visit_at(mem, idx, cfg, now)
        if boss_at is not None:
            nexts.append(boss_at)
    from bot import gather_race
    race_at = gather_race.visit_at(mem, idx, cfg, now) if "gather" in names else None
    if race_at is not None:                                 # 31/12: tai khoan chinh phai co mat quanh 0h UTC thu 2 tuan SVS
        nexts.append(race_at)
    hire_at = None
    if "play" in names and "play" not in backoff:          # 01/01: xe SR/SSR dang cho doi ho tro ranh
        from bot.modules import mine_trucks
        hire_at = mine_trucks.next_retry(mem, idx, now)
        if hire_at is not None and hire_at <= (last or 0):
            hire_at = None
        if hire_at is not None:
            nexts.append(hire_at)
    at = min(nexts + [cap])
    why = [f"{n}: {p.why}" for n, p in trig.items() if p.at is not None and p.at <= max(at, soon)]
    full = cap <= max(at, now) and not why
    if last is not None:
        fast = [p.at for n, p in trig.items() if p.at is not None and (n in URGENT or "goi quan" in p.why or RACE in p.why)]
        gap = visit_gap_s(mem, idx, sc)
        if idx in (cfg.get("main_accounts") or []) and any(
                n in MAIN_NOW and p.confident and p.at is not None and last < p.at <= at for n, p in trig.items()):
            gap = sc["min_gap_min"] * 60        # tai khoan chinh co viec MOI tu sau lan ghe truoc -> khong gian
        at = max(at, last + gap)
        if fast:
            floor = WAR_RETRY_S if "warday" in trig and war_uncovered(mem, idx, cfg, now) else sc["min_gap_min"] * 60
            at = min(at, max(min(fast), last + floor))
        if boss_at is not None:                 # gian nhip khong duoc lam lo gio BOSS
            at = min(at, max(boss_at, last + sc["min_gap_min"] * 60))
        if hire_at is not None:
            at = min(at, max(hire_at, last + sc["min_gap_min"] * 60))
        if race_at is not None:                 # 01/01: nam nham trong nhanh BOSS -> #1 bi gian nhip, vao 07:05 thay vi 06:50
            at = min(at, max(race_at, last + 60))
    if boss_at is not None and boss_at <= max(at, soon):
        why.append("alliance: gio cuoi BOSS lien minh")
    if hire_at is not None and hire_at <= max(at, soon):
        why.append("play: thue ho tro xe SR/SSR")
        full = False
    if race_at is not None and race_at <= max(at, soon):
        why.append(f"{RACE}: truc quanh 0h UTC / xin buff")
        full = False
    if full:
        why = [f"tran an toan {sc['max_gap_min']} phut khong ghe"]
        steps = [n for n in names if n not in backoff]
    else:
        ready_at = max(at, now) + sc["batch_window_min"] * 60
        steps = []
        for n in names:
            if n in backoff:
                continue
            p = plans[n]
            if n == "alliance" and boss_at is not None and boss_at <= ready_at:
                steps.append(n)
            elif p is None:
                if (n in ALWAYS or loot_pending(mem, idx, n, cfg, now) or rally_due(mem, idx, n, cfg, now) or mine_due(mem, idx, n, now)
                    or extra_due(mem, idx, n, sc, now)
                        or (n in STAMINA_STEPS and stamina_due(mem, idx, cfg, now))):
                    steps.append(n)  # buoc chay kem (theo chu ky rieng / sau reset ngay / moc the luc)
            elif p.ready or (p.at is not None and p.at <= ready_at) or not p.confident:
                steps.append(n)  # trigger toi han / uoc luong theo chu ky (ghe thi kiem tra luon)
        if steps:
            steps = with_build_steps(mem, idx, steps, names, order, cfg, now)   # P13e-3
        steps = with_intel_step(mem, idx, steps, names, order, cfg, now)        # P13l
    return Visit(idx, at, steps, "; ".join(why) or "khong ro", full)


def pick_due(due, ends, newbies, host_of, mains=(), exposed=()):
    """29/12 (chu du an): tai khoan chinh (`mains`) den han thi luon di truoc farm; chi nhuong tai khoan ho khien trong ngay
    chien tranh (`exposed`). Trong moi nhom giu luat P15 duoi day.

    Ham thuan P15. due: [Visit] da den han, sap theo at. Dau hang la tai khoan MOI (luot ghe giu may rat lau) ma
    cung may con tai khoan den han da CHO LAU HON (lan ghe cuoi cu hon) -> chon tai khoan cho lau nhat. Ly do: han
    'tho ranh' duoc keo ve hien tai (plan_build), nen sap theo at khong phan anh ai cho lau. Con lai: giu due[0]."""
    due = next((g for g in ([v for v in due if v.idx in exposed], [v for v in due if v.idx in mains]) if g), due)
    first = due[0]
    if first.idx not in newbies:
        return first
    older = [v for v in due if host_of(v.idx) == host_of(first.idx) and ends.get(v.idx, 0) < ends.get(first.idx, 0)]
    return min(older, key=lambda v: ends.get(v.idx, 0)) if older else first


def decide(mem, insts, order, enabled_for, cfg_for, now=None):
    """insts: list idx dang bat auto. enabled_for(idx)/cfg_for(idx) -> dict. Tra ve Visit sap theo at."""
    now = now or time.time()
    out = [decide_one(mem, i, order, enabled_for(i), cfg_for(i), now) for i in insts]
    return sorted(out, key=lambda v: v.at)
