"""Phong thu khi bi tan cong: bat khien (Bao Ho Chien Tranh) va/hoac so tan quan di thu thap.

Kich hoat: (1) anh mau canh bao bi tan cong defense/alert_attack.png xuat hien (CAN CAT khi bi danh that),
           (2) nut "Bat khien" tren web (ep chay ngay cho 1 may).
Khien: dang con bao ho -> khong lam gi. Con vat pham -> dung. Het -> mua bang kim cuong neu cho phep VA
khong vuot tran kim cuong/ngay/tai khoan (dem trong data/state.json). Gia co dinh lay tu config.
Gioi han: bot chay lan luot tung may, may dang tat thi khong phan ung duoc.
"""
import re, time, logging
import cv2
from bot import ocr, tplneed
from bot.ctx import no_break
from aowbot.domain import policy
from aowbot.domain import warday as W
from aowbot.domain.policy import SHIELD_TAP as TAP, shield_spend as spent_amount

log = logging.getLogger("aow")
ROWS = {1: "defense/row_1h", 8: "defense/row_8h", 12: "defense/row_12h", 24: "defense/row_24h", 72: "defense/row_3d"}
ROW_STEP = 105             # khoang cach doc giua 2 dong khien (anh bang 28/11/2026: 1h, 12h, 24h, 3d cach ~105 px)
PRICE = dict(W.PRICE)   # 1h 500, 12h 4800, 3d 25200 kim cuong. Dong 8h = Hiep uoc hoa binh (mien phi) -> peace()
PEACE_LABEL_DY = (-15, 24)  # chu "Mien phi" phia tren nut Dung cua dong Hiep uoc (y dong - 15, cao 24)
FREE_RX = re.compile(r"mi\w{0,2}n\s*ph")
_CAP_CFG = object()        # shield(cap=...) mac dinh: lay defense.gem_cap_daily
TAP_WAIT_FAST = 0.7      # 04/12: cho sau cham khi dang bi tan cong (thuong 1,5 s)
QUIET_OK_S, QUIET_FAIL_S = 300, 30   # 04/12: sau phong thu khong ngat buoc lai trong ngan nay giay (ok / that bai)
HOME_MIN_S = 3600          # co khien ma khong biet han -> van giu quan o nha it nhat 1 gio
ACTIVE_ROI = (130, 79, 280, 17)   # "Thoi gian co hieu luc 2d:05:54:58"


def edge_red(img):
    """Ti le diem DO o 2 mep trai/phai (y 150-850) -> (trai, phai). 02/12 (#1 bi danh that): mep nhay nga cam
    (hue 8-14) -> nguong hue cu <= 8 chi ra 49 % / 25 %; noi hue <= 16, S >= 110, V >= 100 (quet 4500 anh
    logs/shots: chi anh bi danh that vuot nguong)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    def frac(x0, x1):
        r = hsv[150:850, x0:x1]
        return float((((r[..., 0] <= 16) | (r[..., 0] >= 170)) & (r[..., 1] >= 110) & (r[..., 2] >= 100)).mean())
    return frac(0, 10), frac(530, 540)


def edge_hit(lr):
    """Mot khung 'mep nhay do': ca 2 mep do, it nhat 1 mep >= 60 % (nhay loang nen 2 mep khong deu)."""
    return max(lr) >= EDGE_MAX and min(lr) >= EDGE_MIN


EDGE_MAX, EDGE_MIN = 0.6, 0.4
JETS_TPL = "templates/defense/attack_jets_mask.png"   # 3 may bay do tren vong radar (chu du an 02/12)
JETS_TH = 0.6
_jets = []


def red_mask(img):
    """Diem DO THUAN (may bay icon bi tan cong): R cao, G/B thap -> nhi phan 0/255."""
    b, g, r = (img[..., i].astype("int16") for i in range(3))
    return (((r >= 190) & (g <= 80) & (b <= 80) & (r - g >= 130)) * 255).astype("uint8")


def attack_icon(img):
    """Icon 'bi tan cong' (vong radar + 3 may bay do, ban trong suot nen khong dung anh mau mau thuong):
    so mat na diem do thuan voi mat na mau. -> (x, y, diem) tam icon | None."""
    if not _jets:
        import os
        t = cv2.imread(JETS_TPL, cv2.IMREAD_GRAYSCALE) if os.path.exists(JETS_TPL) else None
        _jets.append(t)
    t = _jets[0]
    if t is None or getattr(img, "ndim", 0) != 3:
        return None
    m = red_mask(img)
    if int((m > 0).sum()) < int((t > 0).sum()) // 2:
        return None
    res = cv2.matchTemplate(m, t, cv2.TM_CCOEFF_NORMED)
    _, mx, _, loc = cv2.minMaxLoc(res)
    if mx < JETS_TH:
        return None
    return loc[0] + t.shape[1] // 2, loc[1] + t.shape[0] // 2, float(mx)


def quick_attack(img):
    """04/12: kiem 1 khung, re (chay tren MOI lan chup cua Ctx): mep do 2 ben + icon radar 3 may bay do -> (x, y,
    diem), khong thi None. Icon chi tinh khi mep dang do (icon mot minh khong du, xem under_attack)."""
    if getattr(img, "ndim", 0) != 3 or not edge_hit(edge_red(img)):
        return None
    return attack_icon(img)


def red_flash(ctx, img=None):
    """Chu du an 2026-11-21: "man hinh nhay do = can cu dang bi tan cong". Chi tin khi dang o THANH PHO / BAN DO
    (bang TT phuc loi nen do cung lam mep do 49 %) va 2/3 khung lien tiep 2 mep deu >= 60 % do."""
    from bot import screens
    img = img if img is not None else ctx.shot()
    if screens.identify(img, ctx.v)[0] not in ("city", "world"):
        return False
    hits = 0
    for k in range(3):
        f = img if k == 0 else ctx.shot()
        hits += edge_hit(edge_red(f))
        if k < 2:
            time.sleep(0.35)
    return hits >= 2


def under_attack(ctx, img=None):
    img = img if img is not None else ctx.shot()
    # P5-4: chua co anh mau canh bao -> chi dua vao mep do nhay (red_flash); log 'thieu anh mau' toi da 1 lan/gio
    if tplneed.has(ctx.v, "defense/alert_attack", "canh bao bi tan cong") and ctx.v.find(img, "defense/alert_attack"):
        return True
    if not ctx.cfg.get("defense", {}).get("red_flash", True):
        return False
    if edge_hit(edge_red(img)):
        # Chu du an 02/12: vien nhay do + icon radar 3 may bay do = bi tan cong -> tin ngay 1 khung. Icon MOT MINH
        # khong du: logs/shots #1 21/11 14:02-19:22 icon dung yen tren cung cong trinh, mep do chi 1-3 %.
        icon = attack_icon(img)
        if icon:
            log.warning("Vien nhay do + icon bi tan cong @%d,%d (%.2f) -> can cu dang bi tan cong", *icon)
            _mark(ctx)
            return True
        if red_flash(ctx, img):
            log.warning("Man hinh nhay do o 2 mep -> can cu dang bi tan cong")
            _mark(ctx)
            return True
    return False


def _mark(ctx):
    if getattr(ctx, "store", None):
        ctx.store.update(ctx.dev.idx, last_attack=time.time())


def _day(now=None):
    """Ngay tinh tran kim cuong = ngay cua server game (reset 0h UTC), khong theo gio may."""
    return time.strftime("%Y-%m-%d", time.gmtime(now))


def spent_today(gems_spent, now=None):
    """Kim cuong da tieu trong ngay. Lay max voi khoa ngay theo gio may: du lieu ghi truoc 2026-11-21 dung ngay
    dia phuong -> luc chuyen doi khong duoc dem thieu (dem thua thi chi la khong mua, an toan)."""
    d = gems_spent or {}
    return max(d.get(_day(now), 0), d.get(time.strftime("%Y-%m-%d", time.localtime(now)), 0))


def _spent_today(ctx):
    st = ctx.store.inst(ctx.dev.idx) if getattr(ctx, "store", None) else {}
    return spent_today(st.get("gems_spent"))


WAR_SRC = "shield_war"


def counts_toward_cap(src):
    """P7-12 (chu du an 2026-11-24): kim cuong mua khien NGAY CHIEN TRANH khong gioi han va KHONG an vao tran 2000/ngay
    ngoai chien tranh (cua so keo sang 00:30 chu nhat -> truoc day bi bot mat tran cua ngay thuong)."""
    return src != WAR_SRC


def _add_spent(ctx, n, src="shield"):
    """Cong kim cuong da tieu vao tran ngay (state.json) + so kim cuong memory.db (gem_ev, report_ro P6).
    Mua ngay chien tranh (src shield_war): chi ghi gem_ev + gems_spent_war, khong tinh vao tran ngay thuong."""
    log.warning("KIM CUONG: may #%s tieu %d (nguon %s)", ctx.dev.idx, n, src)
    if getattr(ctx, "mem", None):
        ctx.mem.log_gem(ctx.dev.idx, src, n)
    if not getattr(ctx, "store", None):
        return
    st = ctx.store.inst(ctx.dev.idx)
    day = _day()
    if not counts_toward_cap(src):
        w = dict(st.get("gems_spent_war") or {})
        ctx.store.update(ctx.dev.idx, gems_spent_war={day: (w.get(day) or 0) + n})
        return
    d = {day: spent_today(st.get("gems_spent")) + n}  # chi giu hom nay
    ctx.store.update(ctx.dev.idx, gems_spent=d)


def shield_choice(owned, gems, price, spent, cap, allow_buy):
    """Luat o aowbot.domain.policy.shield_decision (POL: mot luat mot cho); giu ten cu cho ma goi hien co."""
    return policy.shield_decision(policy.ShieldInputs(owned, gems, price, spent, cap, allow_buy))


def parse_owned(text):
    """So vat pham khien dang co -> int, hoac None neu OCR khong ra so (KHONG doan la 0)."""
    t = (text or "").strip()
    return int(t) if t.isdigit() else None


def missing_tpls(v, hours):
    """Anh mau can de bat khien `hours` gio ma chua co (moi ten log 'thieu anh mau' qua tplneed, 1 lan/gio)."""
    need = [("defense/btn_shield_icon", "icon khien thanh pho"), ("defense/title", "tieu de Bao Ho Chien Tranh")]
    if hours == 24 and not tplneed.has(v, ROWS[24], "dong khien 24h (tam tim bang OCR duoi dong 12h)"):
        need.append((ROWS[12], "dong khien 12h (moc de tim dong 24h)"))
    else:
        need.append((ROWS[hours], f"dong khien {hours}h trong bang Bao Ho Chien Tranh"))
    return [n for n, why in need if not tplneed.has(v, n, why)]


def row24_y(y12, y3d, title_text):
    """Ham thuan: y dong khien 24h khi chua co anh mau -> giua dong 12h va 3 ngay (hoac 12h + ROW_STEP), chi nhan
    khi chu tieu de doc duoc o do co '24'. title_text(y) -> chu OCR tieu de quanh y. -> y | None."""
    if y12 is None:
        return None
    y = (y12 + y3d) // 2 if y3d is not None and y3d - y12 > ROW_STEP * 1.5 else y12 + ROW_STEP
    return y if re.search(r"24", title_text(y) or "") else None


def no_row24(ctx, img):
    """Bang khong co dong 24h: dong chi hien khi con vat pham, luc do "3 ngay" nam sat ngay duoi "12h" (anh that
    05-06/12) -> True."""
    r12, r3 = ctx.v.find(img, ROWS[12], th=0.9), ctx.v.find(img, ROWS[72], th=0.85)
    return bool(r12 and r3 and 0 < r3[1] - r12[1] <= ROW_STEP * 1.5)


def find_row(ctx, img, hours):
    """-> (x, y, score) dong khien `hours` | None. Dong 24h chua co anh mau -> tim bang OCR (row24_y)."""
    if hours != 24 or tplneed.has(ctx.v, ROWS[24], ""):
        return ctx.v.find(img, ROWS[hours], th=0.95)
    r12 = ctx.v.find(img, ROWS[12], th=0.9)
    if not r12:
        return None
    r3 = ctx.v.find(img, ROWS[72], th=0.85)
    y = row24_y(r12[1], r3[1] if r3 else None,
                lambda yy: ocr.text(img, (90, max(0, int(yy) - 14), 330, 28)))
    if y is None:
        return None
    log.info("Dong khien 24h tim bang OCR @y=%d (chua co anh mau defense/row_24h)", y)
    return (r12[0], int(y), 0.0)


ACTIVE_RX = re.compile(r"(?:(\d{1,2})d:?)?(\d{1,2}):(\d{2}):(\d{2})")


def active_left(text):
    """Chu dong 'Thoi gian co hieu luc' ('2d:05:54:58' / '05:54:58' / '00:00:00') -> giay | None (khong doc duoc).
    27/12: chu 'd' hay bi doc thanh so ('1d:23:17:01' -> '14:23:17:01', tung bi hieu la 14 gio) va truoc no hay dinh so rac
    ('62d') -> 4 nhom so = co ngay, so ngay la MOT chu so (khien dai nhat 3 ngay)."""
    t = (text or "").replace(" ", "")
    m = re.search(r"(\d{1,3})(d?):(\d{2}):(\d{2}):(\d{2})", t)
    if m:
        n = m.group(1)
        d = int(n[-1] if m.group(2) or len(n) == 1 else n[-2])
        h, mi, s = (int(g) for g in m.groups()[2:])
        if d > 3 or h > 23 or mi > 59 or s > 59:
            return None
        return d * 86400 + h * 3600 + mi * 60 + s
    m = ACTIVE_RX.search(t)
    if not m:
        return None
    d, h, mi, s = (int(g) if g else 0 for g in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


KEEP_SLACK_S = 300
COVERED = -1        # war_shield: khien dang co dai hon moi dong khien dinh dung


def keeps_longer(left, hours):
    """Ham thuan: khien moi THAY khien cu (khong cong don) -> khien dang co con >= `hours` gio thi dung chi lam NGAN di."""
    return left is not None and left + KEEP_SLACK_S >= hours * 3600


def verified(left_before, left_after, hours, gems_before, gems_after, price):
    """Ham thuan: bat khien `hours` gio co THAT khong. Da mua va kim cuong giam >= 90 % gia -> co (xet truoc: OCR thoi
    gian sai khong duoc dan toi mua lap). Con lai: thoi gian hieu luc tang >= nua so gio khien -> co."""
    if price and gems_before is not None and gems_after is not None and gems_before - gems_after >= price * 0.9:
        return True             # kim cuong bi tru that -> da mua (khong mua lap vi OCR thoi gian sai)
    if left_after is not None:
        before = left_before or 0
        # 26/12: khien moi THAY khien cu (khong cong don) -> con dung bang so gio cua khien moi cung la thanh cong
        # 27/12: doc `before` sai (51797 thay vi 170 nghin) -> dung 1h xong bao hong roi dung them cai nua. Con dung N gio
        # sau khi bam la da dung duoc (truoc khi bam da chan khien cu >= N gio: keeps_longer)
        replaced = abs(left_after - hours * 3600) <= 300 and abs(left_after - before) > 60
        return replaced or left_after - before >= hours * 3600 // 2
    return False


def recheck_left(ctx):
    """Mo lai bang Bao Ho Chien Tranh, doc thoi gian hieu luc con lai -> giay | None, roi dong bang."""
    ctx.ensure_city()
    if not ctx.tap_tpl("defense/btn_shield_icon", wait=1.5) or not ctx.wait_for("defense/title", timeout=3):
        return None
    img = ctx.shot()
    left = active_left(ocr.text(img, ACTIVE_ROI, "0123456789d:"))
    ctx.back_out()
    return left


CONFIRM_RX = re.compile(r"x\w{0,2}c nh\w{0,2}n|\bdong y\b|\bok\b")


BUY_DLG_RX = re.compile(r"mua va|xac nhan \w{0,4} ?mua|vat ph")         # "Chi huy truong, xac nhan muon mua va dung vat pham nay?"
REPLACE_DLG_RX = re.compile(r"c\wng ?d\wn|thay th|dao cu nay|trang th")     # "trang thai nay khong the cong don ... se bi thay the"


DLG_WAITS = 3


def confirm_dialog(ctx):
    """Hop xac nhan mua khien khong khop anh mau common/btn_confirm (nghi ngo 29/11) -> nut xanh co chu 'Xac nhan' /
    'Dong y' / 'OK' giua man. 12/12 (chu du an: "ket o buoc mua, thanh toan bang gems, khong bam tiep"; anh
    logs/inv/shield 12/12 #9): game con 2 hop khac, bot truoc day khong bam cai nao:
      (a) "xac nhan muon mua va dung vat pham nay?" - MOT nut xanh "Dung dao cu <kim cuong>" (OCR nut rong) -> bam nut do;
      (b) "trang thai nay khong the cong don ... trang thai truoc se bi thay the" - nut Huy (trai) / Dung (phai) -> bam Dung.
    Nhan hop theo CHU CAU HOI (khong theo nut). Chi goi sau khi shield_choice da cho phep mua. Lap toi 3 hop lien tiep."""
    from bot import buttons
    pressed, waits = False, 0
    for _ in range(3 + DLG_WAITS):
        img = ctx.shot()
        if img is None:
            break
        done = False
        for b in buttons.find(img, (40, 250, 460, 550)):
            t = buttons.read_text(img, b)
            if CONFIRM_RX.search(t):
                log.info("Khien: bam '%s' @%d,%d (hop xac nhan)", t, b.x, b.y)
                ctx.tap(b.x, b.y, wait=1.5)
                done = True
                break
        if not done:
            q = ocr.text(img, (40, 420, 430, 70), vi=True).lower()
            btns = sorted(buttons.find(img, (40, 520, 460, 130)), key=lambda b: b.x)
            if btns and REPLACE_DLG_RX.search(q) and len(btns) >= 2:
                b = btns[-1]                      # nut phai = "Dung" (trai = "Huy")
                log.info("Khien: hop 'trang thai bi thay the' -> bam 'Dung' @%d,%d", b.x, b.y)
            elif btns and BUY_DLG_RX.search(q) and len(btns) == 1:
                b = btns[0]                       # nut duy nhat "Dung dao cu <kim cuong>"
                log.info("Khien: hop 'xac nhan mua va dung' (%r) -> bam 'Dung dao cu' @%d,%d", q[:40], b.x, b.y)
            elif btns and waits < DLG_WAITS:      # 27/12 (#11 khien 12h hong 3 lan): hop dang hien dan, chu con mo -> doc lai
                waits += 1
                time.sleep(0.5)
                continue
            else:
                break
            ctx.tap(b.x, b.y, wait=1.5)
            done = True
        pressed = pressed or done
        if not done:
            break
    return pressed


def _snap(ctx, tag):
    """Anh tung buoc mua / dung khien -> logs/inv/shield/ (chua co anh that luong mua, 29/11)."""
    try:
        import os
        img = ctx.shot()
        if img is None:
            return
        os.makedirs("logs/inv/shield", exist_ok=True)
        cv2.imwrite(f"logs/inv/shield/{time.strftime('%Y%m%d-%H%M%S')}-i{ctx.dev.idx}-{tag}.png", img)
    except Exception as e:     # anh chan doan khong duoc lam hong viec bat khien
        log.debug("luu anh khien loi: %s", e)


@no_break
def shield(ctx, force=False, hours=None, allow_buy=None, extend=False, cap=_CAP_CFG, src="shield"):
    """hours/allow_buy: ghi de cau hinh. extend=True: bat them khi van con khien (gia han truoc khi het) thay vi coi
    la 'active'. cap: tran kim cuong/ngay (mac dinh defense.gem_cap_daily; None = khong gioi han - CHI ngay chien
    tranh, chu du an 2026-11-23). src: nguon ghi so kim cuong (shield | shield_war)."""
    d = ctx.cfg.get("defense", {})
    hours = int(hours if hours is not None else d.get("shield_hours", 1))
    buy = bool(d.get("shield_buy_gems")) if allow_buy is None else bool(allow_buy)
    cap = d.get("gem_cap_daily", 0) if cap is _CAP_CFG else cap
    if hours == 8:
        return peace(ctx)
    if hours not in PRICE and hours not in W.ITEM_ONLY:
        log.error("defense.shield_hours = %s khong hop le (chi %s) - khong bat khien", hours, sorted(ROWS))
        return "error"
    missing = missing_tpls(ctx.v, hours)
    if missing:   # P5-4: thieu anh mau -> KHONG mo bang / khong bam mo (dong khien bam theo toa do cua dong)
        log.warning("Khong bat khien %dh: thieu anh mau %s", hours, ", ".join(missing))
        return "missing_tpl"
    ctx.ensure_city()
    gems_before = ocr.topbar(ctx.shot()).get("gems")
    tw = TAP_WAIT_FAST if getattr(ctx, "defending", False) else 1.5   # 04/12: dang bi danh -> cho ngan, wait_for lo phan con lai
    if not ctx.tap_tpl("defense/btn_shield_icon", wait=tw) or not ctx.wait_for("defense/title", timeout=3):
        log.warning("Khong mo duoc bang Bao Ho Chien Tranh")
        return "error"
    img = ctx.shot()
    digits = re.findall(r"\d", ocr.text(img, ACTIVE_ROI, "0123456789d:"))
    if not extend and any(c != "0" for c in digits):  # con thoi gian bao ho (00:00:00 / trong = khong con)
        log.info("Dang con bao ho (%s) - khong can bat khien", ocr.text(img, ACTIVE_ROI))
        ctx.back_out()
        return "active"
    left_before = active_left(ocr.text(img, ACTIVE_ROI, "0123456789d:"))
    if keeps_longer(left_before, hours):     # 26/12 #12: khien 1h de mat khien 3 ngay
        log.warning("KHONG dung khien %dh: khien dang co con %dh%02d, dung se bi thay bang khien ngan hon", hours,
                    left_before // 3600, left_before % 3600 // 60)
        ctx.back_out()
        return "active"
    row = find_row(ctx, img, hours)
    if not row and hours == 24 and no_row24(ctx, img):
        log.info("Khong co vat pham khien 24h (bang khong co dong 24h)")
        ctx.back_out()
        return "no_item"
    if not row:
        log.warning("Khong thay dong khien %dh", hours)
        ctx.back_out()
        return "error"
    owned = parse_owned(ocr.text(img, (64, row[1] + 53, 22, 16), "0123456789", psm=8))
    btn = (469, row[1] + 27)
    price = PRICE.get(hours)
    if price is None:               # dong chi co vat pham (24h): khong bao gio mua
        buy = False
        price = 10 ** 9
    act, why = shield_choice(owned, gems_before, price, _spent_today(ctx), cap, buy)
    if act not in TAP:
        log.warning("Khong bat khien %dh: %s", hours, why)
        ctx.back_out()
        return act
    if act == "buy":
        log.warning("MUA khien %dh bang %d kim cuong (nguon %s, kim cuong dang co %s): %s", hours, price, src,
                    gems_before, why)
    else:
        log.info("Bat khien %dh: %s", hours, why)
    ctx.tap(*btn, wait=tw)
    _snap(ctx, f"{hours}h-{act}-1tap")
    # 26/12 (#11 ho khien 18:12, Hiep uoc dang chuan bi): game hoi HAI hop lien tiep - "bao ho moi se tu ghi de" (Xac
    # nhan) roi "trang thai truoc se bi thay the" (Dung). Truoc day bam duoc hop dau la thoi -> khien khong duoc dung.
    ctx.tap_tpl("common/btn_confirm", wait=tw)
    confirm_dialog(ctx)
    _snap(ctx, f"{hours}h-{act}-2confirm")
    ctx.back_out()
    gems_after = ocr.topbar(ctx.shot()).get("gems")
    # 29/11 (#4 #5 #6 ngay chien tranh): log "Da bat khien" + gem_ev ghi tieu 4800/500 nhung kim cuong KHONG giam va
    # man hinh "chua bao ho" -> lich tuong con khien, khong ghe lai. -> KIEM LAI tren bang truoc khi bao thanh cong.
    left_after = recheck_left(ctx)
    ok = verified(left_before, left_after, hours, gems_before, gems_after, price if act == "buy" else 0)
    if not ok:
        _snap(ctx, f"{hours}h-{act}-3fail")
        log.error("Bat khien %dh (%s) KHONG thanh cong: hieu luc %s -> %s, kim cuong %s -> %s - anh logs/inv/shield/",
                  hours, "mua" if act == "buy" else "vat pham", left_before, left_after, gems_before, gems_after)
        if act == "buy" and gems_before is not None and gems_after is not None and gems_after < gems_before:
            _add_spent(ctx, gems_before - gems_after, src)   # kim cuong giam that -> van tinh
        return "unverified"
    if act == "buy":
        _add_spent(ctx, spent_amount(gems_before, gems_after, price), src)
    elif gems_before is not None and gems_after is not None and gems_after < gems_before:
        # 'use' nhung kim cuong giam: OCR doc nham so vat pham (vd 0 -> 1) va nut da MUA -> van tinh vao tran
        log.warning("Dung vat pham khien nhung kim cuong giam %d -> %d: tinh vao tran ngay", gems_before, gems_after)
        _add_spent(ctx, gems_before - gems_after, src)
    log.info("Da bat khien %dh (%s; kim cuong %s -> %s)", hours,
             "vat pham" if act == "use" else "mua", gems_before, gems_after)
    if hasattr(ctx, "goal"):
        ctx.goal("shield")             # C1: muc tieu buoc khien / warday / phong thu
    return "shielded"


def peace_free(text):
    """Chu OCR phia tren nut dong Hiep uoc co 'Mien phi' (mat dau) -> True. Khong doc duoc -> False (khong bam)."""
    return bool(FREE_RX.search((text or "").lower()))


PREP_RX = re.compile(r"chu\w{0,2}n\s*b|prepar")


def peace_label_status(text):
    """P12-1: chu OCR phia tren nut dong Hiep uoc -> 'ready' (Mien phi) | 'preparing' (Chuan bi / Preparing) |
    'cooldown' (con lai: dong ho hoi chieu / khong doc duoc - an toan: khong bam)."""
    t = (text or "").lower()
    if FREE_RX.search(t):
        return "ready"
    if PREP_RX.search(t):
        return "preparing"
    return "cooldown"


def panel_active(img):
    """Bang Bao Ho Chien Tranh dang mo: dong 'Thoi gian co hieu luc' co so khac 0 -> dang con bao ho."""
    digits = re.findall(r"\d", ocr.text(img, ACTIVE_ROI, "0123456789d:"))
    return any(c != "0" for c in digits)


PEACE_SPAN_H = 9        # chuan bi 1h + bao ho 8h


@no_break
def peace(ctx, skip_if_active=False):
    """Hiep uoc hoa binh (dong 8h, chu du an 2026-11-23 dong y dung): MIEN PHI, chuan bi 1h roi bao ho 8h, hoi 14h.
    Chi bam 'Dung' khi phia tren nut co chu 'Mien phi' (dang hoi / khong doc duoc -> khong bam). Kiem lai: sau khi
    bam chu 'Mien phi' phai mat. -> 'peace' | 'cooldown' | 'preparing' | 'missing_tpl' | 'error'."""
    missing = missing_tpls(ctx.v, 8)
    if missing:
        log.warning("Khong dung Hiep uoc: thieu anh mau %s", ", ".join(missing))
        return "missing_tpl"
    ctx.ensure_city()
    if not ctx.tap_tpl("defense/btn_shield_icon", wait=1.5) or not ctx.wait_for("defense/title", timeout=3):
        log.warning("Khong mo duoc bang Bao Ho Chien Tranh")
        return "error"

    def label(img, row):
        return ocr.text(img, (400, row[1] + PEACE_LABEL_DY[0], 130, PEACE_LABEL_DY[1]))
    img = ctx.shot()
    if skip_if_active and panel_active(img):   # P9-2 khien som: dang con bao ho -> khong dung Hiep uoc
        log.info("Dang con bao ho (%s) - khong dung Hiep uoc", ocr.text(img, ACTIVE_ROI))
        ctx.back_out()
        return "active"
    left = active_left(ocr.text(img, ACTIVE_ROI, "0123456789d:"))
    if keeps_longer(left, PEACE_SPAN_H):     # chuan bi xong Hiep uoc tu ghi de khien dang co -> mat khien dai hon
        log.warning("KHONG dung Hiep uoc: khien dang co con %dh%02d, Hiep uoc se ghi de", left // 3600, left % 3600 // 60)
        ctx.back_out()
        return "active"
    row = ctx.v.find(img, ROWS[8], th=0.9)
    if not row:
        log.warning("Khong thay dong Hiep uoc hoa binh")
        ctx.back_out()
        return "error"
    st = peace_label_status(label(img, row))
    if st != "ready":
        log.info("Hiep uoc hoa binh: trang thai %s (khong thay chu 'Mien phi') - khong bam",
                 "CHUAN BI" if st == "preparing" else "HOI CHIEU")
        ctx.back_out()
        return st
    log.info("Dung Hiep uoc hoa binh (mien phi, chuan bi 1h)")
    ctx.tap(469, row[1] + 27, wait=1.5)
    ctx.tap_tpl("common/btn_confirm", wait=1.5)   # hop thoai xac nhan (neu co) - dong mien phi
    img = ctx.shot()
    row2 = ctx.v.find(img, ROWS[8], th=0.9)
    ok = bool(row2) and not peace_free(label(img, row2))
    ctx.back_out()
    if not ok:
        log.warning("Hiep uoc hoa binh: bam 'Dung' nhung chu 'Mien phi' van con / mat bang -> coi nhu chua dung")
        return "error"
    return "peace"


def war_shield(ctx, need_s, buy=True, cap=None):
    """Ngay chien tranh: thu lan luot cac dong khien (W.shield_options: vat pham truoc, roi mua) toi khi bat duoc.
    -> so gio khien da bat | 0 | COVERED (khien dang co dai hon). Mua bang kim cuong khong gioi han khi cap None (chu du an 2026-11-23)."""
    for hours, may_buy in W.shield_options(need_s, buy):
        res = shield(ctx, hours=hours, allow_buy=may_buy, extend=True, cap=cap, src=WAR_SRC)
        if res == "shielded":
            return hours
        if res == "active":       # khien dang co dai hon dong nay -> dung, KHONG thu dong dai hon (se thay khien dang co)
            return COVERED
        log.info("Khien %dh (%s): %s -> thu dong khac", hours, "mua" if may_buy else "vat pham", res)
    return 0


ITEM_ROWS = (1, 12, 24, 72)   # thu vat pham khien da co, ngan truoc (it phi nhat), 8h = Hiep uoc rieng


def attack_shield(ctx):
    """Ngay thuong DANG BI TAN CONG (chu du an 02/12, ghi de P13-4 cho truong hop nay; #1 bi dot nha vi Hiep uoc
    hoi chieu -> khong khien): 1) vat pham khien san co (1h, 12h, 24h, 3d); 2) het -> MUA dong defense.shield_hours
    bang kim cuong neu defense.shield_buy_gems, trong tran defense.gem_cap_daily (ghi gem_ev); 3) khong duoc -> Hiep
    uoc mien phi (chuan bi 1h, khong bao ho ngay - nen de cuoi). Dang con bao ho -> 'active', dung."""
    d = ctx.cfg.get("defense", {})
    for h in ITEM_ROWS:
        if missing_tpls(ctx.v, h):
            continue
        res = shield(ctx, hours=h, allow_buy=False)
        if res in ("shielded", "active"):
            return res
        log.info("Bi tan cong: vat pham khien %dh -> %s", h, res)
    if d.get("shield_buy_gems"):
        res = shield(ctx, allow_buy=True)
        if res in ("shielded", "active"):
            return res
        log.warning("Bi tan cong: mua khien %sh bang kim cuong -> %s", d.get("shield_hours", 1), res)
    return peace(ctx)


def hold_home(ctx):
    """Co khien sau khi bi danh: khong gui quan di dau toi het khien (khong doc duoc han -> 1 gio)."""
    mem = getattr(ctx, "mem", None)
    if not mem:
        return
    from bot import scheduler
    from bot.modules import warday
    now = time.time()
    until = warday.recorded_until(ctx, warday.wcfg(ctx.cfg))
    until = until if until and until > now else now + HOME_MIN_S
    mem.set_fact(ctx.dev.idx, scheduler.HOME_KEY, until)
    log.info("Bi tan cong, da co khien: giu quan o nha toi %s", time.strftime("%d/%m %H:%M", time.localtime(until)))


def release_home(ctx):
    mem = getattr(ctx, "mem", None)
    if mem:
        from bot import scheduler
        mem.set_fact(ctx.dev.idx, scheduler.HOME_KEY, 0)


def evacuate(ctx):
    """Gui moi doi hanh quan ranh di thu thap de quan khong o trong thanh.
    14/12 (chu du an, #6 so tan doi tai 327.687 toi mo kim loai cap 8 con 1.320.000, di 24 phut): so tan VAN giu luat
    tai trong doi >= tru luong mo; chi tim mo cap thap (defense.evacuate_max_level, mac dinh 2) -> gan, nhanh, it cap
    phai do (truoc day do cap 8 -> 2, mat 7 phut ngay luc bi danh)."""
    from bot.modules import gather
    g = ctx.cfg["gather"]
    saved = dict(g)
    top = int((ctx.cfg.get("defense") or {}).get("evacuate_max_level", 2))
    g.update(load_ge_mine=True, only_full=False, min_level=1, max_level=max(1, min(top, int(g.get("max_level", 8)))))
    try:
        return gather.run(ctx)
    finally:
        g.clear()
        g.update(saved)


def run(ctx, force=False, detected=False):
    """detected=True: runner VUA thay bi tan cong -> khong kiem lai. 02/12 #1 20:01: mep nhay do da bat duoc,
    run() kiem lai bang anh moi dung luc mep tat nhay -> False -> khong bat khien."""
    d = ctx.cfg.get("defense", {})
    if not (force or detected or under_attack(ctx)):
        return None
    log.warning("BI TAN CONG%s - xu ly phong thu", " (bam tay tu web)" if force else "")
    res = "error"
    ctx.defending = True        # 04/12: dang bat khien -> canh gac tren moi khung chup khong ngat chinh minh
    try:
        res = _defend(ctx, d, force)
    finally:
        ctx.defending = False
        if hasattr(ctx, "attack_quiet"):   # da co khien / dang hut -> mep van nhay mot luc, khong ngat buoc lai
            ctx.attack_quiet(QUIET_OK_S if res in ("shielded", "active", "siphon") else QUIET_FAIL_S)
    if getattr(ctx, "store", None):
        ctx.store.update(ctx.dev.idx, last_defense={"t": time.time(), "shield": res})
    return res


def _defend(ctx, d, force):
    res = None
    from bot.modules import siphon
    if not force and siphon.suppress_shield(ctx):   # chu du an 03/12: dang hut tai nguyen -> #1 dang danh, khong khien
        res = "siphon"
    elif d.get("shield_on_attack", True):
        from bot.modules import warday
        c = warday.wcfg(ctx.cfg)
        now = time.time()
        w = warday.window(getattr(ctx, "mem", None), ctx.dev.idx, ctx.cfg, now)
        if w is not None:   # ngay chien tranh: moi loai khien, mua khong gioi han (chu du an 2026-11-23)
            hours = war_shield(ctx, max(w.end - now, 3600), bool(c["buy_gems"]), c["gem_cap"])
            res = "shielded" if hours else "error"
        else:
            res = attack_shield(ctx)
            log.info("Bi tan cong ngay thuong -> %s", res)
    # 11/12 (chu du an: #8 het quan doan van di tim mo): may dang hut (res == "siphon") quan da ra ngoai het ->
    # khong so tan; hanh quan day cung khong gui them
    # 30/12 (chu du an): "so tan khi khong khien, con khien roi phai giu quan o nha"
    if res in ("shielded", "active"):
        if not force:           # bam tay tu web khong phai bi danh
            hold_home(ctx)
        return res
    if res != "siphon":
        release_home(ctx)
    if d.get("evacuate_troops") and res != "siphon":
        try:
            full = bool(ctx.march_full())
        except Exception:     # noqa: BLE001 - khong doc duoc thi cu so tan nhu cu
            full = False
        if full:
            log.info("Bi tan cong: hanh quan da day - khong so tan them")
        else:
            evacuate(ctx)
    return res
