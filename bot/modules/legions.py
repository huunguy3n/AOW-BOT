"""Quan doan trong "Tao doi" (chu du an 27/12):
  * tang cap: CHI cac tuong nam trong Tao doi, quan doan tren -> duoi, tuong trai -> phai; tuong truoc cham moc roi moi
    sang tuong sau. Duong vao: cham the quan doan -> cham tuong -> "Tuong ra tran" -> nut vang "Tang cap" -> man chi tiet.
  * tuong len cap / Sanh chien tranh xong -> suc chua tang -> them linh T3 moi loai (tank / xe / linh) toi
    teams.t3_per_slot (20.000) hoac toi suc chua, roi "Luu" khi tong linh cua doi tang (better).
Nut "+": quan duoi 100k tang 1.000 / lan, tren 100k tang 10.000 / lan (chu du an 27/12) -> dat tu 0 nen ra so tron.
  * EXP het ma tuong trong doi chua cham moc -> dat lai (ve Lv.1, tra lai het EXP, khong ton gi) cac tuong NGOAI doi, roi
    tang tiep cho doi (teams.reset_outside; tai khoan chinh khong lam).
Khong bam "Doi hinh de xuat", khong doi tuong / may bay; but chi tren the la nut DOI TEN, khong bam."""
import logging
import time
from difflib import SequenceMatcher

import cv2
import numpy as np

from bot import buttons, ocr, squad
from bot.modules import hero_up, teams

log = logging.getLogger("aow")

LIMIT = 20000
CARD_TOP, CARD_STEP = 68, 254               # the quan doan 1 khi danh sach o dau
CARD_TOP_END, FIRST_AT_END = 194, 2         # cuon het xuong: the 3 o y 194, the 4, 5 ngay duoi
CARD_TAP = (420, 152)                       # vung chu "Quan doi / Tai trong" cua the
CARD_COUNTS = ((93, 102), (241, 102), (391, 102))                        # (x, rong) 3 so "dang xep/suc chua" tren the
SETUP_COUNTS = ((60, 422, 105, 26), (242, 422, 104, 26), (425, 422, 104, 26))
PLUS_X, MINUS_X = 465, 186
SAVE = (373, 920)
PANEL_LEVEL = (110, 747)                    # nut vang "Tang cap" trong bang "Tuong ra tran"
PANEL_X = (490, 157)
NUM_X = (108, 124)                          # cot chu so La Ma goc tren-phai hinh linh
MAX_PAGES = 9
TAB_HEROES, FIRST_HERO, NEXT_HERO = (163, 924), (65, 150), (484, 521)   # nut "Tuong", the dau, mui ten ">" man chi tiet
LEVEL_ROI = (236, 686, 68, 42)              # so "Cap" man chi tiet tuong
RESET_ROI = (455, 55, 80, 230)              # cot icon phai (tuong S co them 1 icon nen nut dat lai thap hon)
RESET_MIN_LV = 10                           # duoi cap nay tra lai qua it EXP
MAX_HEROES = 45


# ---------- ham thuan ----------
def card_top(k):
    """y mep tren the quan doan k (0..4) - the 4, 5 phai cuon het danh sach."""
    return CARD_TOP + CARD_STEP * k if k < 3 else CARD_TOP_END + CARD_STEP * (k - FIRST_AT_END)


def short_kinds(cs, limit=LIMIT):
    """{loai: so con thieu} toi min(suc chua, limit). Bo o trong / doc hong; lech < 1.000 so voi limit = du."""
    out = {}
    for k, c in enumerate(cs):
        if not c or not c[1]:
            continue
        done = c[0] > limit - 1000 if c[1] >= limit else squad.is_full(c)
        if not done:
            out[k] = min(c[1], limit) - c[0]
    return out


def presses(want, stock):
    """(so lan bam "+" tu 0, moi lan them bao nhieu) de dat it nhat `want`, du khong qua 1.000. None = keo het thanh."""
    if want >= stock:
        return None
    step = 10000 if stock > 100000 else 1000
    return max(1, (want + 999) // step), step


def better(before, after, limit=LIMIT, sure=True):
    """Co nen Luu? Tong linh cua doi tang va khong loai nao vuot `limit` vi minh them. 1 loai giam van duoc (28/12, #2: tank
    800 -> 280 nhung xe 150 -> 6.775; so cu tren the la linh da chet / dang di ngoai) - tru khi `sure` False (co hang doc hong
    so sau khi dat: so giam co the do dat nham)."""
    if any(b and not a for b, a in zip(before, after)):
        return False
    pairs = [(b, a) for b, a in zip(before, after) if b]
    if any(a[0] > max(b[0], limit + 999) for b, a in pairs) or (not sure and any(a[0] < b[0] for b, a in pairs)):
        return False
    return sum(a[0] for _, a in pairs) > sum(b[0] for b, _ in pairs)


def is_t3(img, y):
    """Hang linh bac III: nen xanh la + 3 net dung (IV cung nen xanh nhung chi 1 net dung; II nen xam)."""
    hsv = cv2.cvtColor(img[y - 40:y - 30, 60:66], cv2.COLOR_BGR2HSV).reshape(-1, 3).mean(axis=0)
    if not (45 <= hsv[0] <= 80 and hsv[1] > 80):
        return False
    m = img[y - 43:y - 26, NUM_X[0]:NUM_X[1]].min(axis=2) > 170
    full = np.concatenate([[False], m.mean(axis=0) >= 0.6, [False]])
    return int((np.diff(full.astype(int)) == 1).sum()) == 3


BUSY_FACT = "train_busy"       # {"0".."2" (tank / xe / linh): {"tier", "until"}}: me linh dang luyen (bot/modules/train.py)


def lacking(m, idx):
    """{loai: tong so linh T3 cac doi con thieu} theo lan them linh gan nhat (fact t3_fill)."""
    st = (m.fact(idx, "t3_fill") if m else None) or {}
    return {int(k): v for k, v in (st.get("lack") or {}).items() if v > 0}


def batch_ends(m, idx):
    """[gio xong] moi me da nho, moi bac (tai khoan co muc huan luyen rieng: xong me la ghe luyen tiep)."""
    busy = (m.fact(idx, BUSY_FACT) if m else None) or {}
    return sorted(e["until"] for e in busy.values())


def batches(m, idx):
    """[gio xong] cac me T3 thuoc loai doi dang thieu ma lan them linh truoc chua tinh toi (chu du an 28/12: luyen xong T3
    thi chinh lai doi)."""
    at = float((m.fact(idx, "t3_fill") or {}).get("at") or 0)
    busy, need = m.fact(idx, BUSY_FACT) or {}, lacking(m, idx)
    return sorted(e["until"] for k, e in busy.items() if int(k) in need and e.get("tier") == 3 and e["until"] > at)


def troops_grew(m, idx, now):
    """Sau lan them linh truoc: suc chua tang (tuong len cap / Sanh chien tranh xong) hoac luyen xong T3 -> ly do | None."""
    st = m.fact(idx, "t3_fill") or {}
    if (m.fact(idx, "hero_ups", 0) or 0) != st.get("ups", 0):
        return "tuong len cap"
    if float(st.get("at") or 0) < float(m.fact(idx, "war_hall_done") or 0) <= now:
        return "Sanh chien tranh xong"
    if any(t <= now for t in batches(m, idx)):
        return "luyen xong linh T3"
    return None


def due(m, idx, cfg, now=None):
    """Vi sao phai xem lai so linh T3 -> chuoi | None."""
    tc = cfg.get("teams", {}) or {}
    if not m or not tc.get("t3_per_slot", LIMIT):
        return None
    now = now or time.time()
    why = troops_grew(m, idx, now)
    if why:
        return why
    st = m.fact(idx, "t3_fill") or {}
    age = now - float(st.get("at") or 0)
    if st.get("short") and "lack" not in st:
        return "chua biet thieu loai nao"
    if st.get("short") and age >= float(tc.get("t3_retry_h", 3)) * 3600:
        return "lan truoc thieu linh T3"
    return "kiem dinh ky" if age >= float(tc.get("every_h", 12)) * 3600 else None


# ---------- dieu huong ----------
def _at(ctx, test):
    return test(teams._title(ctx.shot()))


def open_list(ctx):
    if _at(ctx, teams.is_list):
        return True
    ctx.ensure_city()
    ctx.tap(*teams.TAB_TEAMS, wait=2.0)
    if _at(ctx, teams.is_list):
        return True
    log.info("Quan doan: khong mo duoc man Tao doi")
    return False


def _show(ctx, k):
    """Danh sach dang mo -> cuon cho thay the k."""
    if k == 0 or k >= 3:                              # the dau: keo ve dau danh sach (lan truoc co the con o cuoi)
        y0, y1 = (300, 800) if k == 0 else (800, 300)
        for _ in range(2):
            ctx.dev.swipe(270, y0, 270, y1, 400)
            ctx.dev.act_seq = getattr(ctx.dev, "act_seq", 0) + 1
            time.sleep(0.9)
    last = None
    for _ in range(12):                               # 28/12 (#10): danh sach con troi -> cham the 2 ma vao the 1
        img = ctx.shot()
        if card_at(img, card_top(k)) and last is not None and float(cv2.absdiff(last, img).mean()) < 1.0:
            return card_top(k)
        last = img
        time.sleep(0.3)
    log.info("Quan doan: danh sach khong dung dung cho the %d", k + 1)
    return None


def card_at(img, top):
    """Vien vang tren cua 1 the nam dung o y `top` (+-6 px)?"""
    hsv = cv2.cvtColor(img[top - 6:top + 9, 30:510], cv2.COLOR_BGR2HSV)
    on = (hsv[..., 0] >= 20) & (hsv[..., 0] <= 35) & (hsv[..., 1] >= 90) & (hsv[..., 2] >= 170)
    return bool(on.mean(axis=1).max() > 0.6)


def card_counts(img, top):
    return [squad.parse_pair(ocr.text(img, (x, top + 192, w, 24), "0123456789/", scale=3, psm=7)) for x, w in CARD_COUNTS]


def setup_counts(img):
    return [squad.parse_pair(ocr.text(img, r, "0123456789/", scale=3, psm=7)) for r in SETUP_COUNTS]


def open_card(ctx, k):
    top = _show(ctx, k)
    if top is None:
        return False
    ctx.tap(CARD_TAP[0], top + CARD_TAP[1], wait=2.0)
    return teams.on_setup(ctx)


def back_to_list(ctx):
    for _ in range(3):
        if _at(ctx, teams.is_list):
            return True
        ctx.back_out(1)
    return _at(ctx, teams.is_list)


def legions(ctx):
    total = getattr(ctx, "_known_march_total", None)
    return teams.legion_limit(ctx.cfg.get("teams", {}) or {}, (total() if total else None) or 2)


# ---------- tang cap ----------
def panel_open(img):
    x, y = PANEL_LEVEL
    hsv = cv2.cvtColor(img[y - 18:y + 18, x - 60:x + 60], cv2.COLOR_BGR2HSV)
    return float(((hsv[..., 0] >= 15) & (hsv[..., 0] <= 30) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 110)).mean()) > 0.5


def close_panel(ctx):
    if panel_open(ctx.shot()):
        ctx.tap(*PANEL_X, wait=1.0)


def enter_hero(ctx, slot):
    """Man Cai dat Quan doan -> man chi tiet tuong o `slot`. -> True khi da vao."""
    ctx.tap(*slot, wait=1.5)
    if not panel_open(ctx.shot()):
        return False
    ctx.tap(*PANEL_LEVEL, wait=2.0)
    if not panel_open(ctx.shot()) and in_detail(ctx):
        return True
    close_panel(ctx)
    return False


def in_detail(ctx):
    img = ctx.shot()
    return bool(ctx.v.find(img, "hero/btn_levelup")) or hero_up.capped(img)


def level_one(ctx, slot):
    """Tang cap 1 tuong tren man Cai dat Quan doan. -> (so lan bam, da cham moc?) | None khi khong mo duoc."""
    from bot.modules import notify
    if not enter_hero(ctx, slot):
        return None
    n = notify.hero_detail(ctx, upgrade=False)
    full = hero_up.capped(ctx.shot())
    leave_hero(ctx)
    return n, full


def leave_hero(ctx):
    for _ in range(3):                                # chi tiet tuong -> bang Tuong ra tran -> man quan doan
        if panel_open(ctx.shot()):
            break
        ctx.tap_first(["common/btn_back"], wait=1.5)
    close_panel(ctx)


def team_names(ctx):
    """Ten moi tuong dang o trong doi (doc tieu de man chi tiet) -> set | None khi thieu 1 ten (khong ro ai trong doi)."""
    names = set()
    for k in range(legions(ctx)):
        if not back_to_list(ctx) or not open_card(ctx, k):
            return None
        for slot in teams.HERO_SLOTS:
            if teams.plus_at(ctx.shot(), slot):
                continue
            if not enter_hero(ctx, slot):
                return None
            t = teams._title(ctx.shot())
            leave_hero(ctx)
            if len(t) < 4:
                return None
            names.add(t)
    return names


def in_team(name, names):
    """(ham thuan) Ten trung hoac gan trung 1 ten trong doi (OCR lech vai chu) -> coi la trong doi, khong dat lai."""
    return any(SequenceMatcher(None, name, t).ratio() >= 0.75 for t in names)


def reset_button(ctx, img):
    b = ctx.v.find(img, "hero/btn_reset", th=0.74, roi=RESET_ROI)
    return b and b[:2]


def hero_level(img):
    t = ocr.text(img, LEVEL_ROI, "0123456789", scale=3, psm=7) or ""
    return int(t) if t.isdigit() else None


def reset_one(ctx):
    """Man chi tiet 1 tuong ngoai doi: nut dat lai -> "Cai lai" -> "Xac nhan". -> True khi cap ve 1."""
    p = reset_button(ctx, ctx.shot())
    if not p:
        return False
    ctx.tap(*p, wait=1.2)
    for rx in (r"cai lai", r"xac nhan"):
        b = [b for b in buttons.with_text(ctx.shot(), rx) if not any(c.isdigit() for c in b.text)]
        if not b:
            ctx.save_debug("hero_reset")
            break
        ctx.tap(b[0].x, b[0].y, wait=1.2)
    for _ in range(3):                                # het hieu ung; tuong dang xuat chinh -> bang con mo, cap giu nguyen
        if in_detail(ctx) and hero_level(ctx.shot()) == 1:
            return True
        time.sleep(0.5)
    ctx.tap_first(["common/btn_x", "common/btn_close", "common/btn_x_red"], wait=1.0)
    return False


def reset_outsiders(ctx):
    """Dat lai moi tuong ngoai doi co cap >= RESET_MIN_LV de lay EXP cho doi. -> so tuong da dat lai."""
    names = team_names(ctx)
    if not names:
        log.info("Dat lai tuong: khong doc du ten tuong trong doi - khong dat lai ai")
        return 0
    log.info("Dat lai tuong: giu %s", ", ".join(sorted(names)))
    ctx.ensure_city()
    ctx.tap(*TAB_HEROES, wait=2.0)
    if not ctx.find("hero/title"):
        log.info("Dat lai tuong: khong mo duoc danh sach Tuong")
        return 0
    ctx.tap(*FIRST_HERO, wait=2.0)
    n, seen = 0, set()
    for _ in range(MAX_HEROES):
        if not in_detail(ctx):                        # tuong chua mo khoa -> het
            break
        img = ctx.shot()
        name, lv = teams._title(img), hero_level(img)
        if name in seen:
            break
        seen.add(name)
        if len(name) >= 4 and lv and lv >= RESET_MIN_LV and not in_team(name, names):
            ok = reset_one(ctx)
            log.info("Dat lai tuong: %s Lv.%d -> %s", name, lv, "Lv.1" if ok else "khong duoc")
            n += ok
        ctx.tap(*NEXT_HERO, wait=1.3)
    log.info("Dat lai tuong: xem %d tuong, dat lai %d", len(seen), n)
    ctx.ensure_city()
    return n


def reset_due(ctx, now=None):
    tc = ctx.cfg.get("teams", {}) or {}
    m, idx = getattr(ctx, "mem", None), ctx.dev.idx
    if not m or not tc.get("reset_outside") or idx in (ctx.cfg.get("main_accounts") or []):
        return False
    return (now or time.time()) - float(m.fact(idx, "hero_reset_at") or 0) >= float(tc.get("reset_every_h", 168)) * 3600


def level_due(ctx, now=None):
    m = getattr(ctx, "mem", None)
    st = (m.fact(ctx.dev.idx, "team_levels") if m else None) or {}
    from bot.modules import gather
    if not st or st.get("hq") != gather.hq_level(ctx):
        return True
    age = (now or time.time()) - float(st.get("at") or 0)
    tc = ctx.cfg.get("teams", {}) or {}
    return age >= (float(tc.get("every_h", 12)) * 60 if st.get("full") else float(tc.get("level_every_min", 60))) * 60


def level_heroes(ctx):
    """Tang cap tuong trong Tao doi theo thu tu tren -> duoi; tuong chua cham moc (het EXP) -> dung. Sau do them linh T3
    vao cho moi. Dang o man nao cung duoc; xong thi o thanh pho. -> so lan bam tang cap."""
    if not level_due(ctx):
        log.info("Tuong Tao doi: vua xem (het EXP / da cham moc) - chua xem lai")
        return 0
    n, full = level_pass(ctx)
    if full is False and reset_due(ctx):
        ctx.mem.set_fact(ctx.dev.idx, "hero_reset_at", time.time())
        if reset_outsiders(ctx):
            more, full = level_pass(ctx)
            n += more
    m = getattr(ctx, "mem", None)
    if m:
        from bot.modules import gather
        m.set_fact(ctx.dev.idx, "team_levels", {"at": time.time(), "hq": gather.hq_level(ctx), "full": bool(full)})
    log.info("Tuong Tao doi: tang cap %d lan%s", n, ", moi tuong da cham moc" if full else "")
    if (ctx.cfg.get("modules") or {}).get("teams"):
        fill_t3(ctx)
    ctx.ensure_city()
    return n


def level_pass(ctx):
    """1 vong tang cap. -> (so lan bam, True moi tuong cham moc | False con tuong thieu EXP | None khong mo duoc man)."""
    if not open_list(ctx):
        return 0, None
    n = 0
    for k in range(legions(ctx)):
        if not back_to_list(ctx) or not open_card(ctx, k):
            log.info("Tuong Tao doi: khong mo duoc quan doan %d", k + 1)
            return n, None
        for s, slot in enumerate(teams.HERO_SLOTS):
            if teams.plus_at(ctx.shot(), slot):
                continue                               # o trong
            r = level_one(ctx, slot)
            if r is None:
                log.info("Tuong Tao doi: quan doan %d o %d khong mo duoc man tang cap", k + 1, s + 1)
                return n, None
            n += r[0]
            if not r[1]:
                log.info("Tuong Tao doi: quan doan %d o %d chua cham moc (het EXP) - khong tang tuong sau", k + 1, s + 1)
                return n, False
    return n, True


# ---------- linh T3 ----------
def _press(ctx, x, y, n):
    for _ in range(n):
        ctx.dev.tap(x, y)
        time.sleep(0.12)
    ctx.dev.act_seq = getattr(ctx.dev, "act_seq", 0) + 1
    time.sleep(0.5)


def read_row(ctx, y, looks=5):
    """So linh cua hang; ngay sau khi keo / bam so con dang chay nen doc rong -> nhin lai (28/12: dung o 1.000 vi loi nay)."""
    for _ in range(looks):
        c = squad.row_count(ctx.shot(), y)
        if c:
            return c
        time.sleep(0.3)
    return None


def set_row(ctx, y, add, full=False):
    """Them `add` linh vao hang T3 dang thay o y; full = lap toi het suc chua (keo het thanh, game tu dung o suc chua -
    nhanh va khong phu thuoc OCR so cua hang, #10 27/12 doc hong nen dung o 1.000). -> so linh cua hang | None."""
    c = read_row(ctx, y)
    if not full and (not c or not c[1]):
        return None
    p = None if full else presses(c[0] + add, c[1])
    if p is None:
        for _ in range(squad.DRAG_TRIES):
            squad.drag_row(ctx, y, True)
            if (squad.handle_x(ctx.shot(), y) or 0) >= squad.TRACK[1] - 8:
                break
    else:
        n, step = p
        for _ in range(squad.DRAG_TRIES):
            if (squad.handle_x(ctx.shot(), y) or 0) <= squad.TRACK[0] + 3:
                break
            squad.drag_row(ctx, y, False)
        _press(ctx, PLUS_X, y, n)
        for _ in range(3):                             # cu cham bi roi -> doc lai, bu phan thieu / thua
            now = read_row(ctx, y)
            miss = round((n * step - now[0]) / step) if now else 0
            if not miss:
                break
            _press(ctx, PLUS_X if miss > 0 else MINUS_X, y, min(abs(miss), 25))
    now = read_row(ctx, y)
    return now[0] if now else None


def saved_ok(ctx, k, after):
    """Sau "Luu" game ve danh sach, the ghi so moi (27/12: dong thong bao noi de len the 2 nen OCR truot 4/4 lan)."""
    img = ctx.shot()
    if not teams.is_list(teams._title(img)):
        return False
    return k >= 3 or card_counts(img, card_top(k)) == after     # the 4, 5 nam ngoai man vi danh sach ve dau


def fill_card(ctx, limit=LIMIT, k=0):
    """Man Cai dat Quan doan dang mo -> them T3 -> Luu. -> (da Luu?, {loai: so linh con thieu})."""
    before = setup_counts(ctx.shot())
    need = short_kinds(before, limit)
    if not need:
        return False, {}
    card, left, last, sure = k, dict(need), None, True
    for _ in range(MAX_PAGES):
        rows = squad.settled_rows(ctx)
        for y, _x in rows:
            img = ctx.shot()
            if not is_t3(img, y):
                continue
            k = squad.row_kind(img, y)
            if k in left:
                got = set_row(ctx, y, left.pop(k), before[k][1] <= limit)
                sure = sure and got is not None
                log.info("Linh T3: %s dat %s", squad.KINDS[k], got)
                if got is None:
                    ctx.save_debug("t3_row_unread")
        img = ctx.shot()
        if not left or (last is not None and squad.list_still(last, img)):
            break
        last = img
        squad.down(ctx)
    after = setup_counts(ctx.shot())
    text = ", ".join("%s %s -> %s" % (squad.KINDS[k], before[k] and before[k][0], after[k] and "%d/%d" % after[k])
                     for k in range(3))
    if not better(before, after, limit, sure):
        log.info("Linh T3: khong Luu (tong linh khong tang) - %s", text)
        return False, need
    ctx.tap(*SAVE, wait=0.8)
    for _ in range(4):
        if saved_ok(ctx, card, after):
            log.info("Linh T3: da Luu - %s", text)
            return True, short_kinds(after, limit)
        time.sleep(0.3)
    log.warning("Linh T3: bam Luu ma khong thay thong bao thanh cong - %s", text)
    ctx.save_debug("t3_save")
    return False, need


def fill_t3(ctx):
    """Moi quan doan con cho cho linh -> them T3 toi teams.t3_per_slot moi loai, Luu. -> so quan doan da Luu."""
    m, idx = getattr(ctx, "mem", None), ctx.dev.idx
    why = due(m, idx, ctx.cfg)
    if not why or not open_list(ctx):
        return 0
    limit = int(ctx.cfg["teams"].get("t3_per_slot", LIMIT))
    log.info("Linh T3: %s -> them toi %d moi loai", why, limit)
    ups = (m.fact(idx, "hero_ups", 0) or 0) if m else 0
    saved, short, lack, need = 0, False, {}, {}
    for k in range(legions(ctx)):
        if not back_to_list(ctx):
            short = True
            break
        top = _show(ctx, k)
        cs = card_counts(ctx.shot(), top) if top is not None else []
        log.info("Linh T3: the %d dang co %s", k + 1, " ".join("%d/%d" % c if c else "?" for c in cs))
        for j, c in enumerate(cs):
            need[j] = need.get(j, 0) + (min(c[1], limit) if c else 0)
        miss = short_kinds(cs, limit)
        if all(cs) and cs and not miss:    # doc thieu so -> cu mo the ra xem
            continue
        if open_card(ctx, k):
            log.info("Linh T3: quan doan %d", k + 1)
            s, miss = fill_card(ctx, limit, k)
            saved += s
        else:
            short = True
        for j, n in miss.items():
            lack[j] = lack.get(j, 0) + n
    short = short or bool(lack)
    if m:
        m.set_fact(idx, "t3_fill", {"at": time.time(), "ups": ups, "short": short, "lack": lack, "need": need})
    back_to_list(ctx)
    log.info("Linh T3: da Luu %d quan doan%s", saved, " (con thieu linh: %s)" % (", ".join("%s %d" % (squad.KINDS[j], n) for j, n in lack.items()) or "?") if short else "")
    return saved
