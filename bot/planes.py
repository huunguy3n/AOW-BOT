"""May bay cua quan doan (chu du an 31/12: "quan trong la buff tang thu thap khi dung may bay mau vang; neu phat hien quan doan
co may bay nhung dung loai khac thi phai doi lien").

May bay vang = "May bay van tai Hac". Doi kieu: Tru so khong quan -> nha chua may bay N -> "Cai tao" -> the may bay -> nut "Cai tao may
bay chien dau" (mien phi, cap may bay giu nguyen; chay that #1 31/12 doi sang Hac roi tra lai Hac Ung). Kieu CHUA CO ban bang
TIEN THAT ("₫1250000") -> chi bam nut khi doc ra dung chu, khong co so. Toa nha moi can cu mot noi -> vao bang duong tat
(shortcut); duong tat hong moi quet thanh pho (anh mau, cham tung cong trinh doc nhan), nho lai (fact plane_base)."""
import logging
import re
import time

import cv2
import numpy as np

from bot import build, ocr

log = logging.getLogger("aow")

BASE = "plane_base"            # fact: [nac camera x, nac camera y, x, y] cho cham Tru so khong quan
SCAN = "plane_scan"            # fact: vi tri camera ke tiep can quet (lan quet truoc het gio)
STATE = "planes_done"          # fact: {"t0", "ok", "bad", "at"}
OLD = "planes_old"             # fact: {o nha chua: ten may bay truoc khi doi}
CHANGED = "planes_changed"     # fact: {"at", "same"}: vua doi may bay -> toc do dao da hoc khong con dung
LOCKED = "planes_locked"       # fact: {"hq"}: may bay vang con khoa ("Mo khoa khi Nha May Xay Dung dat cap 15") o cap nha chinh nay
SEEN = "planes_seen"           # fact: {tab quan doan: [want | none | other, luc]}
RETRY_S, SEEN_S = 3600, 5 * 86400
SCAN_S = 150                   # moi lan quet toi da
TITLE = (105, 8, 370, 44)
NAME, MODEL = (8, 80, 440, 36), (50, 480, 440, 76)
ATTR, BTN, LOCK_TEXT = (190, 615, 350, 45), (180, 870, 180, 60), (60, 875, 420, 40)
PLANE_BOX = (8, 110, 187, 180)     # may bay tren man Cai dat Quan doan
GOLD_TH = 0.05                     # Hac 0,083-0,105; loai khac / o trong 0-0,001 (17 anh that)
REMODEL, BACK = (510, 100), (60, 28)
SLOT_Y, CARD_Y = 830, 793
POWER_UP, PLANE_GO = (470, 388), (455, 648)
POWER_TITLE, PLANE_ROW = (150, 265, 240, 42), (150, 625, 255, 44)
SLOTS = (75, 215, 360)         # nha chua 1..3; keo hang sang trai roi xem not SLOTS_END (trung nha da xem thi khong sao)
SLOTS_END = (180, 325, 470)
CHOOSE = re.compile(r"\b(chon|cai tao may)\b")      # that (#1 31/12): da co san -> "Cai tao may bay chien dau"
GRID = [(x, y) for y in range(250, 800, 90) for x in range(170, 401, 75)]


def _read(img, roi, **k):
    return " ".join((ocr.text(img, roi, vi=True, **k) or "").lower().split())


def is_base(img):
    return bool(re.search(r"kh\w{0,2}ng qu", _read(img, TITLE)))


def is_remodel(img):
    return "cai tao" in _read(img, TITLE)


def model_name(img):
    """Ten tim tren man Cai tao (chu mau tim tren nen canh -> tach theo mau)."""
    x, y, w, h = MODEL
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    m = 255 - cv2.inRange(hsv, (130, 70, 170), (160, 255, 255))
    return _read(cv2.cvtColor(m, cv2.COLOR_GRAY2BGR), (0, 0, w, h), psm=6)


def button_kind(text):
    """'on' = dang dung, 'choose' = bam de doi, 'no' = chua co / gia tien / khong ro -> khong bam."""
    t = (text or "").lower()
    if re.search(r"\d", t):
        return "no"
    if "da chon" in t or "dang " in t:
        return "on"
    return "choose" if CHOOSE.search(t) else "no"


def is_want(name, want):
    """Chiu OCR rot dau / 1 ky tu: 'van tai' ~ 'van tal'."""
    a, b = re.sub(r"[^a-z]", "", name or ""), re.sub(r"[^a-z]", "", want)
    return bool(b) and any(sum(p != q for p, q in zip(a[i:i + len(b)], b)) <= 1 for i in range(len(a) - len(b) + 1))


def ccfg(ctx):
    from bot import gather_race
    return gather_race.rcfg(ctx.cfg)


# ---------- tim toa nha ----------
def _interesting(img, x, y):
    """Cho nay co cong trinh (khong phai co / vung toi)? Khoi cham vo ich vao dat trong."""
    p = img[y - 18:y + 18, x - 18:x + 18]
    hsv = cv2.cvtColor(p, cv2.COLOR_BGR2HSV)
    grass = np.mean((hsv[..., 0] >= 28) & (hsv[..., 0] <= 48) & (hsv[..., 1] >= 60))
    return p.mean() > 35 and grass < 0.5 and p.std() > 18


def _enter(ctx, x, y):
    """Cham cong trinh; dung menu Tru so khong quan -> vao man. -> True / False (menu khac / khong co gi)."""
    ctx.tap(x, y, wait=0.9)
    p = ctx.find("planes/btn_base", th=0.8, roi=(40, 250, 460, 560))
    if not p:
        return False
    ctx.tap(int(p[0]), int(p[1]), wait=2.0)
    if is_base(ctx.settle()):
        return True
    ctx.back_out(1)
    return False


def _camera(ctx, pos):
    from bot.modules import expand, upgrade
    ctx._recenter_seq = None
    upgrade.recenter_hq(ctx)
    expand.pan(ctx, *pos)
    return ctx.settle()


def _hits(ctx, img):
    out = []
    for name, dy in (("planes/building", 0), ("planes/bubble", 90)):
        p = ctx.v.find(img, name, th=0.72, roi=(130, 190, 290, 620))
        if p:
            out.append((int(p[0]), int(p[1]) + dy))
    return out


def shortcut(ctx):
    """31/12 (chay that #1): Tao doi -> the quan doan 1 -> "Tang luc chien" -> dong "Cuong hoa may bay chien dau" -> "Den" =
    vao thang Tru so khong quan, khoi can biet toa nha o dau. Khong bam Luu / Doi hinh de xuat. -> bool."""
    from bot.modules import legions as L
    # 01/01: cham co dinh sat mep duoi the khong an (hong 20/20 lan) -> mo the nhu buoc Tao doi
    if not L.open_list(ctx) or not any(L.open_card(ctx, 0) for _ in range(2)):
        log.info("May bay: duong tat khong mo duoc the quan doan 1 ('%s')", _read(ctx._img, TITLE))
        return False
    for _ in range(2):
        ctx.tap(*POWER_UP, wait=1.5)
        if _until(ctx, lambda im: "luc chien" in _read(im, POWER_TITLE), 4):
            break
    else:
        log.info("May bay: duong tat khong mo duoc bang Tang luc chien")
        return False
    ctx.dev.swipe(250, 640, 250, 360, 700)
    time.sleep(1.0)
    if not _until(ctx, lambda im: "may bay" in _read(im, PLANE_ROW, psm=6), 3):
        log.info("May bay: bang Tang luc chien khong co dong may bay")
        return False
    ctx.tap(*PLANE_GO, wait=2.0)
    return _until(ctx, is_base, 8)


def _until(ctx, there, secs=5):
    end = time.time() + secs
    while True:
        if there(ctx.shot()):
            return True
        if time.time() > end:
            return False
        time.sleep(0.4)


def open_base(ctx, until):
    """Tu thanh pho vao man Tru so khong quan. -> bool."""
    if shortcut(ctx):
        return True
    log.info("May bay: duong tat qua Tao doi khong duoc - tim toa nha trong thanh pho")
    ctx.back_out(4)
    ctx.ensure_city()
    from bot.modules import expand
    m, idx = ctx.mem, ctx.dev.idx
    known = m.fact(idx, BASE)
    if known:
        img = _camera(ctx, known[:2])
        for x, y in [tuple(known[2:]), *_hits(ctx, img)]:
            if _enter(ctx, x, y):
                return True
            ctx.ensure_city()
        log.info("May bay: Tru so khong quan khong con o cho da nho - tim lai")
        m.set_fact(idx, BASE, None)
    until = min(until, time.time() + SCAN_S)
    spots = [(0, 0), *expand.ring_positions(2)]
    start = int(m.fact(idx, SCAN) or 0) % len(spots)
    for k in range(len(spots)):
        n = (start + k) % len(spots)
        if time.time() > until:
            m.set_fact(idx, SCAN, n)
            log.info("May bay: chua thay Tru so khong quan, het gio quet - lan sau tim tiep tu vi tri %d", n)
            return False
        pos = spots[n]
        img = _camera(ctx, pos)
        for x, y in _hits(ctx, img) + [p for p in GRID if _interesting(img, *p)]:
            if time.time() > until:
                break
            if _enter(ctx, x, y):
                m.set_fact(idx, BASE, [*pos, x, y])
                log.info("May bay: Tru so khong quan o vi tri camera %s, cham @%d,%d - da nho", pos, x, y)
                return True
            if not ctx.find("common/btn_to_world"):      # cham ra man khac -> ve lai dung cho dang quet
                ctx.back_out(2)
                _camera(ctx, pos)
    m.set_fact(idx, SCAN, 0)
    log.warning("May bay: quet het thanh pho khong thay Tru so khong quan")
    return False


# ---------- doi may bay ----------
def _remodel(ctx, want):
    """Dang o nha chua da chon -> Cai tao -> tim the `want` -> chon. -> True khi nut bao dang dung."""
    ctx.tap(*REMODEL, wait=1.6)
    if not is_remodel(ctx.settle()):
        log.info("May bay: khong mo duoc man Cai tao")
        return False
    ok = False
    ctx.dev.swipe(120, CARD_Y, 480, CARD_Y, 350)
    time.sleep(0.6)
    seen = []
    for x in (90, 298, *[470] * 7):
        ctx.tap(x, CARD_Y, wait=1.0)
        img = ctx.settle()
        name = model_name(img)
        if len(seen) > 2 and name == seen[-1]:           # da toi the cuoi
            break
        seen.append(name)
        if not is_want(name, want) and not (want == ccfg(ctx)["planes_want"] and "thu thap" in _read(img, ATTR, psm=6)):
            continue
        kind = button_kind(_read(img, BTN))
        if kind == "choose":
            ctx.tap(270, 900, wait=1.5, tpl="btn:plane_choose")
            ok = button_kind(_read(ctx.settle(), BTN)) == "on"
        else:
            ok = kind == "on"
        if not ok and "mo khoa" in _read(img, LOCK_TEXT):
            ctx.mem.set_fact(ctx.dev.idx, LOCKED, {"hq": ctx.mem.fact(ctx.dev.idx, "hq_level")})
            log.info("May bay: may bay vang con khoa o cap nha chinh nay -> khong tim nua toi khi len cap")
        elif not ok:
            build.inv_capture(ctx, "planes_btn")
        break
    log.info("May bay: Cai tao co %s -> %s", ", ".join(seen), "da doi" if ok else f"khong doi duoc sang '{want}'")
    if is_remodel(ctx.shot()):
        ctx.tap(*BACK, wait=1.5)
    return ok


def _locked(ctx, img, x):
    return bool(ctx.v.find(img, "planes/lock", th=0.8, roi=(max(0, x - 65), 780, min(130, 540 - max(0, x - 65)), 90)))


def _slots(ctx, want_of, until):
    """Di qua moi nha chua. want_of(khoa o, ten dang dung) -> ten can doi sang | None. -> (so da dung, so chua duoc, ten cu)."""
    ok = bad = 0
    old = {}
    for part, xs in (("a", SLOTS), ("b", SLOTS_END)):
        ctx.dev.swipe(*((120, SLOT_Y, 480, SLOT_Y) if part == "a" else (460, SLOT_Y, 60, SLOT_Y)), 400)
        time.sleep(0.8)
        for i, x in enumerate(xs):
            if time.time() > until:
                return ok, bad + 1, old
            if _locked(ctx, ctx.shot(), x):
                continue
            ctx.tap(x, SLOT_Y, wait=1.0)
            name = _read(ctx.settle(), NAME)
            want = want_of(f"{part}{i}", name)
            if not name or want is None:
                ok += bool(name)
                continue
            if _remodel(ctx, want) and is_want(_read(ctx.settle(), NAME), want):
                ok += 1
                old[f"{part}{i}"] = name
            else:
                bad += 1
            if not is_base(ctx.shot()):
                return ok, bad + 1, old
            if part == "b":            # vao Cai tao roi ra: hang nha chua co the nhay ve dau
                ctx.dev.swipe(460, SLOT_Y, 60, SLOT_Y, 400)
                time.sleep(0.8)
    return ok, bad, old


def prepare(ctx, t0, until=None):
    """Doi moi nha chua da mo sang may bay vang. -> True khi tat ca da dung."""
    m, idx, c = ctx.mem, ctx.dev.idx, ccfg(ctx)
    st = m.fact(idx, STATE) or {}
    if not c["planes"] or (st.get("t0") == t0 and not st.get("bad")):
        return True
    until = until or time.time() + 300
    want, ok, bad = c["planes_want"], 0, 1
    ctx.ensure_city()
    if open_base(ctx, until):
        ok, bad, old = _slots(ctx, lambda k, name: None if is_want(name, want) else want, until)
        if old:
            m.set_fact(idx, CHANGED, {"at": time.time(), "same": legions(m, idx, time.time(), "want", "none")})
            m.set_fact(idx, OLD, {**old, **(m.fact(idx, OLD) or {})})     # ten truoc cuoc dua, khong de ghi de
    m.set_fact(idx, STATE, {"t0": t0, "ok": ok, "bad": bad, "at": time.time()})
    (log.warning if bad else log.info)("May bay: %d nha chua dung '%s', %d chua doi duoc", ok, want, bad)
    ctx.ensure_city()
    return not bad


def restore(ctx):
    """Het ngay dua: tra lai may bay cu (vd Hac Ung danh Phan quan)."""
    m, idx = ctx.mem, ctx.dev.idx
    old = m.fact(idx, OLD) or {}
    until = time.time() + 240
    ctx.ensure_city()
    bad = 1
    if open_base(ctx, until):
        plan = {k: re.sub(r"^.*chien dau\s*", "", v) or v for k, v in old.items()}
        _, bad, _ = _slots(ctx, lambda k, name: plan[k] if k in plan and not is_want(name, plan[k]) else None, until)
    n = int((m.fact(idx, STATE) or {}).get("back", 0)) + 1
    m.set_fact(idx, STATE, {"back": n, "at": time.time()})
    if not bad or n >= 5:
        m.set_fact(idx, OLD, None)
    log.info("May bay: tra lai may bay cu -> %s", "xong" if not bad else f"con {bad} chua duoc (lan {n})")
    ctx.ensure_city()


def on_legion(img):
    """Man quan doan: 'want' = may bay vang Hac, 'none' = o trong (dau +), 'other' = loai khac. Nhan theo mau: chu ten hay bi
    thong bao noi de len."""
    x, y, w, h = PLANE_BOX
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    if cv2.inRange(hsv, (18, 90, 90), (30, 200, 255)).mean() / 255 >= GOLD_TH:
        return "want"
    return "none" if cv2.inRange(hsv, (45, 120, 150), (75, 255, 255)).mean() / 255 >= 0.004 else "other"


def note_legion(ctx, img, tab):
    """Man quan doan luc thu thap: ghi may bay cua tab dang chon -> biet quan doan nao dung sai loai."""
    m = getattr(ctx, "mem", None)
    if not m or img is None:
        return
    seen = m.fact(ctx.dev.idx, SEEN) or {}
    seen[str(tab)] = [on_legion(img), time.time()]
    m.set_fact(ctx.dev.idx, SEEN, seen)


def legions(mem, idx, now, *kinds):
    """Tab quan doan vua thay mang may bay thuoc `kinds`."""
    return sorted(t for t, (n, at) in (mem.fact(idx, SEEN) or {}).items() if now - at < SEEN_S and n in kinds)


def unsure(mem, idx, tab):
    """Quan doan nay vua doi may bay va chua co 2 lan do thoi gian dao moi -> du doan cu cham hon thuc te."""
    ch = mem.fact(idx, CHANGED)
    if not ch or str(tab) in (ch.get("same") or ()):       # da dung Hac tu truoc / khong co may bay -> khong doi gi
        return False
    rows = mem.query("SELECT COUNT(*) FROM gather_secs WHERE inst=? AND tab=? AND depart>?", (idx, str(tab), ch["at"]))
    return not rows or rows[0][0] < 2


def due(mem, idx, c, t0, now, out):
    """Can vao Tru so khong quan ngay luot nay? out = so quan doan dang o ngoai."""
    st = mem.fact(idx, STATE) or {}
    if now - float(st.get("at") or 0) < RETRY_S:
        return None
    if t0 is None:
        return "restore" if mem.fact(idx, OLD) else None      # het ngay dua: tra ngay, ke ca khi quan o ngoai
    if not c["planes"] or (st.get("t0") == t0 and not st.get("bad")):
        return None
    lock = mem.fact(idx, LOCKED)
    if lock and lock.get("hq") == mem.fact(idx, "hq_level"):
        return None
    # doi kieu duoc ca khi quan o ngoai (chay that #1 31/12), nhung quan dang dao thi gio xong co the lech -> cho ve het,
    # tru khi sap toi luot gui canh gio
    from bot import gather_race
    hold = mem.fact(idx, gather_race.HOLD)
    near = hold and now >= float(hold) - c["planes_min"] * 60
    return "prepare" if not out or near else None


def visit(ctx, t0):
    """Dau luot ghe tu luc bat dau chuan bi toi het ngay dua."""
    m, idx, now = getattr(ctx, "mem", None), ctx.dev.idx, time.time()
    c = ccfg(ctx)
    if not m or not (due(m, idx, c, t0, now, 0) or due(m, idx, c, t0, now, 1)):
        return
    ctx.ensure_world()
    mv = ctx.read_marches()
    what = due(m, idx, c, t0, now, mv[0] if mv else 1)
    if what == "prepare":
        wrong = legions(m, idx, now, "other")
        if wrong:
            log.info("May bay: quan doan %s dang dung may bay khac loai", ", ".join(wrong))
        prepare(ctx, t0)
    elif what == "restore":
        restore(ctx)
