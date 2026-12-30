"""Xu ly cac vung co cham do thong bao tren thanh pho.

Tim cham do bang mau (bot/badges.py) -> gan voi icon gan nhat -> xu ly:
  welfare/bubble (TT phuc loi) : vao tung tab co cham do, bam nut "Nhan" XANH (bo nut xam), cham the qua co
                                 cham do (Thuong online). KHONG bam: "Tiep tuc nhan"/"Mo khoa"/"Cap mua"/nap.
  activity (Hoat dong tro choi): tab co cham do -> nut "Nhan" xanh; "Dang nhap hen gio" -> mo ruong khi het dem nguoc.
  intel (Tinh bao)             : danh nhiem vu (dung nang luong tinh bao), chi khi du doan thang.
  recruit (Chieu mo)           : chi luot MIEN PHI; dung phieu chieu mo neu bat recruit.use_tickets.
  hero (Tuong)                 : tang cap tuong co mui ten xanh bang EXP khi nut con cham do.
Bo qua: chat, co lien minh (chi R4). Thu/chien dich/lien minh do cac buoc rieng xu ly.
"""
import re, time, logging
import cv2
import numpy as np
from bot import buttons, guide_tile, intel_pins, intel_rules as IR, map_menu, mapwait, ocr, screens, tabbook, widgets, world_target
from bot.badges import red_dots, glow_tiles, nhan_tiles, tile_locked
from bot.modules import campaign

log = logging.getLogger("aow")
ICONS = {  # ten -> anh mau icon tren thanh pho
    "welfare": "badge/welfare", "activity": "badge/activity", "bubble": "badge/bubble",
    "intel": "badge/intel", "recruit": "badge/recruit", "hero": "badge/hero",
}
TAB_STRIP = (0, 55, 540, 140)    # hang tab trong cac trung tam (TT phuc loi / Hoat dong)
CONTENT = (0, 200, 540, 700)
# 14/12 (chu du an, #0 ket man "Le hoi Giang sinh" 3 phut): nap thung dau do (8-9 px, V ~195) / hop qua do tren ruong
# bi nhan nham cham do -> cham ra tooltip "20K dau mo", tinh la "lam duoc" -> hub vao lai tab 8 vong. Cham that 15x16,
# V ~250 -> trong bang chi nhan khoi co canh >= 12 px (khong doi nguong do day: huy hieu so 22x20 day 0,6 van la that).
BODY_DOT = {"min_side": 12}
CLAIM = ["daily/claim_1",         # nut "Nhan" xanh ngoc (cung kieu nhiem vu)
         "notify/btn_claim_card"]  # nut "Nhan" lon tren the (Hoat dong > Moc cay so, Ruong ngay VIP...) - 2026-11-20


# Icon co hoat anh (Tinh bao, bong bong Nhan) khong khop anh mau on dinh -> suy vi tri tu icon ben canh
ANCHORED = {"intel": ("campaign/btn_open", -2, -56), "bubble": ("badge/recruit", 103, -8)}


def badged(ctx):
    img = ctx.shot()
    dots = red_dots(img)
    out = []
    for name, tpl in ICONS.items():
        if name in ANCHORED:
            a, dx, dy = ANCHORED[name]
            q = ctx.v.find(img, a)
            p = (q[0] + dx, q[1] + dy, q[2]) if q else None
        else:
            p = ctx.v.find(img, tpl)
        if p and any(-10 < d[0] - p[0] < 60 and -60 < d[1] - p[1] < 25 for d in dots):
            out.append((name, p))
    return out


def leave(ctx):
    for _ in range(4):
        if ctx.is_home():
            return
        if not ctx.tap_first(["campaign/btn_done", "campaign/btn_done_lose", "common/btn_back2", "common/btn_back"] + ctx.POPUP_CLOSERS, wait=1.0):
            ctx.back_out(1)


# ---------- trung tam phuc loi / hoat dong ----------
def claim_scroll(ctx, pages=6):
    """Nhan het nut "Nhan" trong danh sach DAI (vd tab "Moc cay so": nhieu the, chu du an 2026-11-20 "vuot len con nua"):
    nhan trang hien tai -> vuot len -> nhan tiep, dung khi vuot khong doi man (het danh sach)."""
    from bot import screens
    n = 0
    for page in range(pages):
        n += ctx.claim_loop(CLAIM, max_taps=15, th=0.9)
        before = ctx.shot()
        ctx.dev.swipe(270, 800, 270, 360, 600)
        time.sleep(1.0)
        if screens.same(before, ctx.shot()):
            break
    return n


EPIC_SPLIT_X = 245            # TT phuc loi > Qua dang nhap: cot "Mien phi" x < 245, cot "Su thi" (tra phi) ben phai
EPIC_Y_RANGE = (360, 900)    # vung tim dau 2 cot (Mien phi tim / Su thi vang dat)


def _frac(hsv, x0, x1, y, hlo, hhi, smin, vmin):
    row = hsv[y, x0:x1]
    m = (row[:, 0] >= hlo) & (row[:, 0] <= hhi) & (row[:, 1] >= smin) & (row[:, 2] >= vmin)
    return float(m.mean())


def epic_header(img, run=60):
    """P9-3: tab Qua dang nhap co cot "Su thi" (goi tra phi ₫25000)? Nhan theo MAU (OCR khong doc duoc chu mo "Su thi"
    tren nen vang dat): cot phai vang dat (H 15-28) + cot trai tim (H 120-145) lien tuc >= `run` dong.
    -> y dong dau tien cua 2 cot | None. Ham thuan."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    y0, y1 = EPIC_Y_RANGE
    start, count = None, 0
    for y in range(y0, min(y1, img.shape[0])):
        ok = (_frac(hsv, 270, 520, y, 15, 28, 100, 90) > 0.5 and _frac(hsv, 40, 220, y, 118, 145, 80, 90) > 0.5)
        if ok:
            start = y if start is None else start
            count += 1
            if count >= run:
                return start
        else:
            start, count = None, 0
    return None


def free_column_tiles(tiles, epic_y):
    """P9-3 (chu du an 2026-11-24, anh qua_dang_nhap_mien_phi_chua_bam): co cot "Su thi" -> CHI o phat sang o cot
    "Mien phi" (x < EPIC_SPLIT_X) va duoi dau cot (khong cham banner / nut ₫25000). Khong co cot Su thi -> giu nguyen."""
    if epic_y is None:
        return list(tiles)
    return [t for t in tiles if t[0] < EPIC_SPLIT_X and t[1] > epic_y]


GLOW_LOOKS = 4               # vien sang la den chay: ~10 % khung khong nhan ra (do #12 28/12) -> nhin lai


def _glow_now(ctx, usable):
    """Khung co o phat sang dung duoc; tab co cot "Su thi" ma chua thay thi nhin lai toi GLOW_LOOKS khung. -> [o]"""
    for k in range(GLOW_LOOKS):
        img = ctx.shot()
        tiles = usable(img)
        if tiles or epic_header(img) is None or k == GLOW_LOOKS - 1:
            return tiles
        time.sleep(0.3)
        ctx._img = None                 # khong dung lai khung vua chup


def claim_glow_tiles(ctx, max_taps=6):
    """O qua phat sang khong co nut "Nhan" rieng (tab "Qua dang nhap", "Chuc phuc tan thu", "Diem danh 30 ngay"):
    cham thang vao o. P9-3: chay TRUOC khi luot danh sach (Diem danh 30 ngay: bam o hao quang, KHONG luot)."""
    from bot import tapguard
    g = tapguard.of(ctx)
    n, seen = 0, set()
    dead = getattr(ctx, "glow_dead", None)
    if dead is None:
        dead = ctx.glow_dead = set()     # P13e-4: o bam roi van sang (o khoa / khong hieu luc) -> khong bam lai trong luot ghe

    def usable(img):
        # glow_tiles: vien xanh ngoc (Qua dang nhap); nhan_tiles: chu "Nhan" xanh la + vien vang (Diem danh 30 ngay)
        tiles = [t for t in glow_tiles(img) + nhan_tiles(img)
                 if (t[0] // 30, t[1] // 30) not in seen and (t[0] // 30, t[1] // 30) not in dead]
        tiles = g.keep("glow", free_column_tiles(tiles, epic_header(img)))   # P12-2: o bam 2 lan van sang -> bo
        return [t for t in tiles if not tile_locked(img, t[0], t[1])]        # P13-7: o co O KHOA (moc > cap) -> khong bam

    for _ in range(max_taps):
        tiles = _glow_now(ctx, usable)
        if not tiles:
            break
        x, y = tiles[0]
        seen.add((x // 30, y // 30))
        log.info("Phuc loi: o qua phat sang @%d,%d", x, y)
        ctx.tap(x, y, wait=1.2)
        # Diem danh 30 ngay: hien bang "Phan Thuong Hang Ngay" -> CHI bam "Nhan Phan Thuong Co Ban" (mien phi),
        # KHONG BAO GIO "Nang cap VIP"
        if ctx.tap_tpl("welfare/btn_basic_reward", wait=1.2, th=0.9):
            log.info("Diem danh: nhan phan thuong co ban")
        got = ctx.dismiss_reward()
        n += 1
        if got:     # 24/12: da nhan that (bang qua hien) -> dong ke tiep co the don len dung cho nay, khong coi la o hong
            seen.discard((x // 30, y // 30))
            continue
        after = ctx.shot()   # o van phat sang cung cho -> cham khong co hieu ung (live4 @139,530 bam 4-5 lan)
        still = any(abs(t[0] - x) <= 15 and abs(t[1] - y) <= 15 for t in glow_tiles(after) + nhan_tiles(after))
        g.record("glow", x, y, not still, "o van phat sang")
        if still:
            dead.add((x // 30, y // 30))
    return n


def owner_box(img, dot):
    """P13c: tim NUT/THE that so huu cham do (cham o goc tren-phai vat do): contour canh quanh cham, lay khung NHO NHAT
    co mep phai ~ x cham, mep tren ~ y cham. -> (x, y, w, h) hoac None. Khong offset mu (live6b: (x-48,y+70) roi
    xuong khoang trong duoi nut thap 'Vao lich thi dau', thau y=964 ngoai man)."""
    import cv2
    import numpy as np
    x, y = dot
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, x - 340), max(0, y - 60), min(W, x + 30), min(H, y + 440)
    if x1 - x0 < 40 or y1 - y0 < 30:
        return None
    g = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    e = cv2.dilate(cv2.Canny(g, 40, 120), np.ones((3, 3), np.uint8))
    cs, _ = cv2.findContours(e, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    for c in cs:
        bx, by, bw, bh = cv2.boundingRect(c)
        bx, by = bx + x0, by + y0
        if bw < 36 or bh < 24 or bw > 340 or bh > 440:
            continue
        if abs(bx + bw - x) > 22 or abs(by - y) > 22:
            continue
        if best is None or bw * bh < best[2] * best[3]:
            best = (bx, by, bw, bh)
    return best


def dot_tap_points(img, dot):
    """Ham thuan P13c: diem cham cho 1 cham do = TAM vat so huu that (owner_box), da kep vao 0..539 x 0..959 va nam
    TRONG khung. Khong tim duoc vat -> [] (khong doan offset; cham do bi bo qua/danh sach den)."""
    box = owner_box(img, dot)
    if box is None:
        return []
    bx, by, bw, bh = box
    cx, cy = bx + bw // 2, by + bh // 2
    return [(min(max(cx, 0), 539), min(max(cy, 0), 959))]


def dot_gone(dots_after, d, tol=14):
    """Ham thuan 14/12: cham do d con o gan cho cu trong anh SAU khi cham (va dong bang thuong / tooltip)? -> False.
    Day la NHAN "cham co ich" (thay cho "man doi": tooltip vat pham cung lam man doi - #0 Le hoi Giang sinh)."""
    return not any(abs(x - d[0]) <= tol and abs(y - d[1]) <= tol for x, y in dots_after)


def tap_red_dots(ctx, roi, scope, max_n=6):
    """Cham lan luot cac cham do trong roi. Luat chung P13b: cham 1 diem ma man khong doi (screens.same) -> thu diem
    ke tiep cua cham do do; het diem van khong doi -> DANH SACH DEN o cham do (TapGuard, het lan ghe), sang cham khac.
    Cung diem cham 2 lan khong doi cung vao danh sach den. Khong bao gio lap vo han. -> so cham do co hieu ung.
    14/12 (chu du an: "them ML cho reddots"): cham CO ICH = cham do bien mat sau khi cham + dong thuong (dot_gone);
    con nguyen -> khong tinh la lam duoc (hub khong vao lai tab vo ich) va hoc vao tri nho cho cham theo HINH vat
    (deadspots "panel_dots": o 40 px + dHash 96x96) - 2 lan vo ich lien tiep -> bo `deadspots.ttl_h` gio, xuyen luot ghe;
    cham co ich -> quen ngay."""
    from bot import deadspots, tapguard
    g = tapguard.of(ctx)
    spots = deadspots.Spots(ctx, "panel_dots")
    n, done = 0, set()
    for _ in range(max_n):
        dots = [d for d in g.keep(scope, red_dots(ctx.shot(), roi, **BODY_DOT)) if (d[0] // 30, d[1] // 30) not in done]
        if not dots:
            break
        d = dots[0]
        done.add((d[0] // 30, d[1] // 30))
        moved = False
        shot0 = ctx.shot()
        pts = dot_tap_points(shot0, d)
        if pts and spots.dead(shot0, pts[0][0], pts[0][1]):
            log.info("Cham do @%d,%d: da hoc la vo ich (cham khong mat cham do) - bo qua", d[0], d[1])
            continue
        for (x, y) in pts:
            if g.blocked("tap", x, y):
                continue
            before = shot0
            ctx.tap(x, y, wait=1.2)
            if not screens.same(before, ctx.shot()):
                g.record("tap", x, y, True)
                moved = True
                break
            g.record("tap", x, y, False, "cham man khong doi")
        if not moved:
            g.black[g.key(scope, d[0], d[1])] = "cham do: khong tim thay nut that hoac cham khong doi man"
            log.info("Cham do @%d,%d: cham khong doi man -> danh sach den, sang cho khac", d[0], d[1])
            if pts:
                spots.note(shot0, pts[0][0], pts[0][1], False)
            continue
        ctx.dismiss_reward()
        useful = dot_gone(red_dots(ctx.shot(), roi, **BODY_DOT), d)
        spots.note(shot0, x, y, useful)
        if useful:
            n += 1
        else:
            log.info("Cham do @%d,%d: cham xong cham do van con (chi mo tooltip / bang) - khong tinh, hoc la vo ich",
                     d[0], d[1])
    return n


def claim_content(ctx, cards=False, gift=True):
    n = claim_glow_tiles(ctx)          # P9-3: o phat sang truoc (khong luot), roi moi nut Nhan + luot danh sach
    n += claim_scroll(ctx)
    if cards:  # the qua co cham do (vd Thuong online 100/120 phut): cham giua the
        n += tap_red_dots(ctx, CONTENT, "card", max_n=6)
    if ctx.find("event/timed_login"):
        # "Dang nhap hen gio": "Dem nguoc nhan" = thoi gian CON LAI de nhan (khung 8-9h, 18-19h UTC).
        # Tab chi duoc vao khi co cham do (= dang nhan duoc) -> cham vao ruong.
        ctx.tap(285, 500, wait=1.5)
        ctx.dismiss_reward()
        n += 1
    if gift:   # tab 'Chieu mo han gio': icon "Qua Chieu Mo" (cot phai) co cham do (chu du an 2026-11-22: 'bam vao day')
        n += recruit_gift(ctx, ctx.shot())
    return n


def in_alliance(ctx, img=None):
    """Dang trong bang Lien minh (tieu de "Lien minh")? Chu du an 2026-11-21: tab Lanh tho co nut "Den" mang cham do
    (TT Thu Thanh, Co lien minh) -> KHONG duoc cham (di chuyen quan / bay toi cho khac)."""
    img = ctx.shot() if img is None else img
    return bool(ctx.v.find(img, "ally/title", th=0.75, roi=(80, 0, 200, 70)))


WAR_STAR_PLUS_ROI = (90, 545, 370, 55)      # hang dieu kien "Dat N sao [+]" duoi 2 the tuong
WAR_STAR_CLAIM_ROI = (150, 700, 240, 110)   # nut "Nhan" duoi khung; nut ban goi "d500000" (y ~ 884) nam NGOAI o nay
WAR_STAR_RETRY_H = 12


def war_star_plus(v, img):
    """Ham thuan 20/12: man Hoat dong > "Ngoi Sao Chien Tranh" -> cac nut "+" xanh (dieu kien "Dat N sao" chua dat, len
    sao duoc) [(x, y)]; None khi khong phai man nay. Mui ten xanh lam (chua co tuong) khong tinh."""
    if not v.find(img, "event/war_star_title", th=0.85):
        return None
    return [(p[0], p[1]) for p in v.find_all(img, "event/war_star_plus", roi=WAR_STAR_PLUS_ROI, th=0.9)]


def war_star(ctx):
    """Hoat dong > "Ngoi Sao Chien Tranh" (chu du an 20/12: "vi sao bot bo qua nhan qua hoat dong"; #4 mo tab nay 432 lan /
    5 ngay, nut "Nhan" luon xam): moc thuong can 2 tuong dat so sao. Nhan neu nut da sang; chua thi "+" -> man tuong ->
    tang sao CHI khi nut sao co cham do (_hero_star: manh tuong, khong kim cuong) -> quay lai nhan. Thu toi da 1 lan /
    WAR_STAR_RETRY_H gio; tuy chon notify.hero_upgrade tat (#1) -> khong dung vao tuong.
    -> (so lan nhan, con o trung tam Hoat dong?)"""
    plus = war_star_plus(ctx.v, ctx.shot())
    if plus is None:
        return 0, True
    n = ctx.claim_buttons(roi=WAR_STAR_CLAIM_ROI, max_taps=5)
    plus = war_star_plus(ctx.v, ctx.shot())
    if not plus or not hero_upgrade_on(ctx):
        return n, plus is not None
    m = getattr(ctx, "mem", None)
    if m and time.time() - (m.fact(ctx.dev.idx, "war_star_try", 0) or 0) < WAR_STAR_RETRY_H * 3600:
        return n, True
    if m:
        m.set_fact(ctx.dev.idx, "war_star_try", time.time())
    ctx.tap(plus[0][0], plus[0][1], wait=2.5)
    ctx.save_debug("war_star_plus")             # chua co anh man sau nut "+" -> luu de kiem / cat mau
    up = _hero_star(ctx)
    log.info("Ngoi Sao Chien Tranh: '+' @%d,%d -> tang sao %d lan", plus[0][0], plus[0][1], up)
    for _ in range(4):
        if ctx.find("event/war_star_title", th=0.85):
            got = ctx.claim_buttons(roi=WAR_STAR_CLAIM_ROI, max_taps=5) if up else 0
            return n + got, True
        if ctx.is_home():
            break
        if not ctx.tap_first(["common/btn_back2", "common/btn_back"] + ctx.POPUP_CLOSERS, wait=1.2):
            break
    return n, False


def hub(ctx, cards):
    from bot import deadspots
    from bot.modules import champion      # champion import notify (leave) -> import tai cho
    total = 0
    tabs = deadspots.Spots(ctx, "hub_tabs", ttl_h=TAB_DEAD_H)
    if in_alliance(ctx):
        log.info("Bang Lien minh: khong quet cham do kieu trung tam (tab Lanh tho co nut Den) - de buoc alliance lam")
        return 0
    # icon LICH (goc phai tren, Hoat dong tro choi) co cham do = co muc moi -> mo 1 lan cho het cham, dong lai
    img = ctx.shot()
    cal = ctx.v.find(img, "common/btn_calendar", th=0.9)
    if cal and _dot_near(img, cal, dx=18, dy=-13, tol=(10, 10)):
        ctx.tap(cal[0], cal[1], wait=1.5)
        ctx.tap_first(["common/btn_close", "common/btn_x"], wait=1.0)
        log.info("Hoat dong: xem lich tuan (xoa cham do)")
    book, visits, names = tabbook.Book(ctx, TAB_DEAD_H), {}, None
    for page in range(HUB_PAGES):
        for _ in range(12):
            # P9-3: tab con cham do sau khi nhan (con muc khac) -> vao LAI (toi da TAB_REVISIT lan, chi khi lan truoc
            # nhan duoc gi); truoc day moi tab chi vao 1 lan ("chi bam 1 cham do roi bo di", live-run-2)
            # 29/12: tab nhan bang TEN (widgets) -> nho xuyen cac trang cuon, tab o mep khong bi mo lai o trang sau
            img = ctx.shot()
            found = widgets.tabs(img, read=True, kind="icon")
            if page and names and widgets.same_row(found, names):      # cuon ma hang tab dung yen = da toi cuoi
                return total
            names = None
            todo = []
            for d in red_dots(img, TAB_STRIP):
                t = widgets.tab_of(found, d)
                k = next((n for n in visits if isinstance(n, str) and widgets.same_name(n, t.text)), t.text) if t and t.text \
                    else (page, d[0] // 40)
                rest = book.resting(k) if isinstance(k, str) else tabs.dead(img, d[0] - 30, d[1] + 40)
                if tab_open_again(visits.get(k)) and not rest:
                    todo.append((d, t, k))
            if not todo:
                names = found
                break
            (x, y), t, k = todo[0]
            tx, ty = (t.x, t.y) if t else (x - 30, y + 40)      # cham icon tab (cham do o goc tren-phai)
            t0 = time.time()
            ctx.tap(tx, ty, wait=1.5)
            from bot.modules import mission
            fest = mission.festival_tab(ctx, tx)   # 21/12: Le hoi Giang sinh (Su menh); reddots goi hub cards=True
            from bot.modules import allywar
            signed = allywar.from_tab(ctx) if fest is None else None   # "Cuoc thi Lien minh": ghi danh (chu du an 23/12)
            bets = champion.from_tab(ctx) if fest is None and signed is None else None   # tab "Quan quan tuan" (09/12)
            if bets == champion.SKIP:           # cham do cua tab nay khong tat: khong quet, khong tinh vao "cham vo ich"
                visits[k] = (TAB_REVISIT, 0)
                continue
            if bets is not None and ctx.is_home():
                return total + bets             # lo ve thanh pho: khong quet "tab" tren man thanh
            got = fest if fest is not None else signed if signed is not None else (bets or 0) + claim_content(ctx, cards)
            if not cards and fest is None and signed is None:      # Hoat dong: o/the co cham do trong tab -> chi nhan bang "Nhan"
                got += event_tiles(ctx, max_taps=8)
                star, here = war_star(ctx)
                got += star
                if not here:                    # dang o man khac: khong quet "tab" tren man do
                    return total + got
            # 20/12: vao tab ma khong nhan duoc gi va cham do con nguyen, 2 lan lien -> nghi TAB_DEAD_H gio
            useful = got > 0 or dot_gone(red_dots(ctx.shot(), TAB_STRIP), (x, y))
            if isinstance(k, str):
                book.note(k, useful, time.time() - t0)
                log.info("Tab '%s': nhan %s%s", k, got, "" if useful else " (cham do con nguyen)")
            else:
                tabs.note(img, x - 30, y + 40, useful)
            visits[k] = (visits.get(k, (0, 0))[0] + 1, got)
            total += got
        ctx.dev.swipe(460, 120, 120, 120, 500)  # cuon hang tab sang phai
        time.sleep(1.0)
    return total


HUB_PAGES = 4           # truoc 29/12: 3 trang co dinh; nay dung som khi hang tab dung yen
ROW_SKIP = re.compile(r"thong hanh|hanh trinh|su thi|\bserver\b|thuoc tinh|ky nang|trang bi")     # tra phi / chat / man Tuong


def tab_rows(ctx, max_taps=5):
    """29/12: bang bat ky co hang tab chu (widgets "cell"): vao tung tab CO CHAM DO, chi nhan nut "Nhan" xanh. Khong doc duoc
    ten tab, tab tra phi, chat, man Tuong -> khong cham. -> so lan nhan."""
    if in_alliance(ctx):
        return 0
    n, done = 0, []
    for _ in range(max_taps):
        row = widgets.tabs(ctx.shot(), read=True, kind="cell")
        if any(ROW_SKIP.search(t.text) for t in row if "thong hanh" not in t.text):
            break
        t = next((t for t in row if t.dot and not t.selected and t.text and not ROW_SKIP.search(t.text)
                  and not buttons.is_danger(t.text) and not any(widgets.same_name(t.text, d) for d in done)), None)
        if not t:
            break
        done.append(t.text)
        ctx.tap(t.x, t.y, wait=1.2)
        got = ctx.claim_buttons()
        log.info("Hang tab: '%s' co cham do -> nhan %d", t.text, got)
        n += got
    return n


TAB_REVISIT = 3
TAB_DEAD_H = 3          # ngan: qua moi trong cung tab khong phan biet duoc voi cham do cu


def tab_open_again(visit):
    """visit = (so lan da vao, so nhan duoc lan cuoi) | None. Chua vao -> vao; lan truoc nhan duoc va chua qua
    TAB_REVISIT lan -> vao lai; lan truoc 0 -> thoi (cham do khong xu ly an toan duoc)."""
    if visit is None:
        return True
    n, last = visit
    return last > 0 and n < TAB_REVISIT


TIMED_CHEST = (285, 500)   # ruong "Dang nhap hen gio" giua tab (giong claim_content)


def timed_login_chest(ctx, pages=3):
    """P8-3: luot ghe trong khung "Dang nhap hen gio" -> nhan ruong 5 the luc DAU TIEN (truoc moi buoc khac).
    Thanh pho -> icon Hoat dong tro choi (badge/activity) -> chi cham cac tab CO CHAM DO, tab nao hien ruong
    (event/timed_login) thi cham ruong + dong thuong, KHONG nhan cac tab khac (de notify lam sau neu con thoi gian).
    -> 1 da nhan | 0 khong thay (chua toi gio / da nhan / thieu anh mau)."""
    if not (ctx.v.has("badge/activity") and ctx.v.has("event/timed_login")):
        log.info("Dang nhap hen gio: thieu anh mau badge/activity hoac event/timed_login - de notify lam")
        return 0
    ctx.ensure_city()
    p = ctx.find("badge/activity")
    if not p:
        log.info("Dang nhap hen gio: khong thay icon Hoat dong")
        return 0
    ctx.tap(p[0], p[1], wait=2.5)
    try:
        for page in range(pages):
            tried = set()
            for _ in range(8):
                if ctx.find("event/timed_login"):
                    ctx.tap(TIMED_CHEST[0], TIMED_CHEST[1], wait=1.5)
                    ctx.dismiss_reward()
                    log.info("Dang nhap hen gio: da nhan ruong the luc")
                    return 1
                dots = [d for d in red_dots(ctx.shot(), TAB_STRIP) if (d[0] // 40) not in tried]
                if not dots:
                    break
                x, y = dots[0]
                tried.add(x // 40)
                ctx.tap(x - 30, y + 40, wait=1.5)
            if page + 1 < pages:
                ctx.dev.swipe(460, 120, 120, 120, 500)   # cuon hang tab sang phai
                time.sleep(1.0)
        log.info("Dang nhap hen gio: khong thay ruong (chua toi gio / da nhan)")
        return 0
    finally:
        leave(ctx)


# ---------- tinh bao ----------
ENERGY_ROI =(440, 22, 52, 22)   # nang luong tinh bao (goc phai tren man Tinh bao)
INTEL_COST = 5
LOST_CLASSES = "intel_lost_classes"   # P13l: fact {lop ghim: {power, at}} - lop ghim Tinh bao da thua
LOCKED_CLASSES = "intel_locked_classes"   # 20/12: fact {lop tiep te: {hq, at}} - mau tiep te bi khoa (nut "Den" xam)
PRED_CLASSES = "intel_pred_classes"   # R1 (13/12): fact {lop ghim: {power, at, n}} - lop ghim du doan KHONG thang


def energy(ctx):
    t = ocr.text(ctx.shot(), ENERGY_ROI, "0123456789")
    return int(t) if t.isdigit() else None


def refill_energy(ctx, need=INTEL_COST, force=False):
    """Thieu nang luong tinh bao -> dung Thuoc The Luc TUNG VIEN (nut 'Dung') toi khi du `need`.
    KHONG BAO GIO bam 'Mua' (kim cuong). Tran: notify.intel_max_potions vien / luot (dem trong ctx).
    force=True: doc khong ra nang luong ma nhiem vu vua that bai -> van thu 1 vien."""
    nc = ctx.cfg.get("notify", {})
    if not nc.get("intel_use_potions", True):
        return False
    cap = nc.get("intel_max_potions", 20)
    e = energy(ctx)
    if e is not None and e >= need:
        return True
    if e is None and not force:
        return False
    used = 0
    while getattr(ctx, "_potions", 0) < cap:
        if not ctx.tap_tpl("intel/btn_energy_plus", wait=1.5) or not ctx.wait_for("intel/potion_title", timeout=3):
            break
        if not use_potion10(ctx):
            log.info("Het thuoc the luc")
            ctx.tap_first(ctx.POPUP_CLOSERS, wait=1.0)
            break
        ctx._potions = getattr(ctx, "_potions", 0) + 1
        used += 1
        ctx.dismiss_reward()
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=1.0)      # dong bang thuoc de doc lai nang luong
        e2 = energy(ctx)
        if (e2 is not None and e2 >= need) or (e2 is None and force):
            break
    log.info("Dung %d thuoc the luc (luot nay %d/%d), nang luong %s -> %s", used, getattr(ctx, "_potions", 0), cap, e, energy(ctx))
    return used > 0


def use_potion10(ctx):
    """P7-4: bang "Thuoc The Luc" -> nut "Dung" o hang binh 10 diem (intel/potion_10). KHONG BAO GIO bam "Mua"
    (nut Dung khop trung vi tri nut Mua intel/btn_buy_potion bi loai). Thieu anh binh 10 -> nut Dung tren cung (cu)."""
    from bot import tplneed
    img = ctx.shot()
    uses = ctx.v.find_all(img, "intel/btn_use_potion")
    buys = ctx.v.find_all(img, "intel/btn_buy_potion") if tplneed.has(ctx.v, "intel/btn_buy_potion", "nut Mua bang thuoc") else []
    row = ctx.v.find(img, "intel/potion_10") if tplneed.has(ctx.v, "intel/potion_10", "binh the luc 10 diem") else None
    p = IR.pick_use_button(uses, row, buys)
    if not p:
        return False
    ctx.tap(p[0], p[1], wait=1.2)
    return True


def done_ticks(img, roi=(0, 90, 540, 770)):
    """Dau tick XANH LA SANG tren ghim tinh bao = nhiem vu da xong, cho nhan. Do 2026-11-20 (anh chu du an):
    H 67-70, S ~207, V ~222, net dai ~25x22 px dien tich ~150; nen ban do xanh toi (S 84-124). -> [(x, y)] tam."""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 60) & (hsv[..., 0] <= 78) & (hsv[..., 1] >= 170) & (hsv[..., 2] >= 190)).astype("uint8")
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    small = [st[k] for k in range(1, n) if 4 <= st[k][2] <= 14 and 4 <= st[k][3] <= 12 and 20 <= st[k][4] <= 70]
    out = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if 18 <= w <= 35 and 15 <= h <= 30 and 100 <= a <= 260:
            # hinh dau tick: net NGAN ben trai-duoi net dai (vd net dai 257,306 / net ngan 249,314)
            if any(x - 14 <= sx <= x and y + 2 <= sy <= y + 16 for sx, sy, _, _, _ in small):
                out.append((int(x0 + x + w // 2), int(y0 + y + h // 2)))
    return sorted(out, key=lambda p: p[1])


def pin_gold(img, x, y):
    """Ghim tinh bao DAC BIET (VANG hoac TIM dau lau) hay XANH thuong: mau trung vi dau ghim (tren vong pin_base
    25-60 px). Do #1 2026-11-21: vang H ~20, tim H ~137, xanh H ~103."""
    hsv = cv2.cvtColor(img[max(0, y - 60):max(1, y - 25), max(0, x - 14):x + 14], cv2.COLOR_BGR2HSV).reshape(-1, 3)
    hsv = hsv[hsv[:, 1] > 90]
    if len(hsv) < 50:
        return False
    h = float(np.median(hsv[:, 0]))
    return 8 <= h <= 35 or 125 <= h <= 155


def gold_only_pin(ctx, img, p):
    """Che do notify.intel_only_gold (theo may): ghim p (quy uoc ghim = vong chan) co duoc lam khong: CHI VANG / TIM,
    moi bieu tuong (dau lau, sung, hop tiep te). Moi nguon ghim (vong chan, dau ghim bi che) deu phai qua day.
    Chu du an 04/12 (anh #1 khoanh ghim dau lau xanh + hop tiep te xanh): bo ngoai le 30/11 "hop tiep te moi mau"
    - #1 lam hop tiep te XANH (crate-blue) luc 21:15."""
    return pin_gold(img, p[0], p[1])


PIN_CENTER_ROI = (110, 150, 320, 560)   # (x, y, w, h) ghim muc tieu sau "Di" (giua man, tranh cot icon 2 ben)


def special_pins(img, roi=(0, 90, 540, 760)):
    """Dau ghim VANG / TIM (giot nuoc co icon trang) theo mau - khong can vong pin_base (bi linh/xe che, anh #1
    2026-11-21 ghim tim dau lau). Ghim ~43-67 x 55-70 px. Ruong lua mi vang (khong icon trang) bi loai. -> [(x, y)]"""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    yellow = (((H >= 10) & (H <= 30)) & (S >= 120) & (V >= 110)).astype(np.uint8)
    purple = (((H >= 125) & (H <= 155)) & (S >= 120) & (V >= 110)).astype(np.uint8)   # tach rieng: dinh nen dat vang
    # 29/11 (#2 intel_unknown_target): ghim TIEP TE xanh luc dam (H 73-82, S ~190, V 90-180, icon thung trang) - truoc
    # day khong bat -> cham mu 3 diem co dinh, ca 3 bi bo vi gan can cu nguoi choi -> unknown_target moi lan ghe.
    # Mask RIENG: gop chung voi mau vang thi dinh vao nen dat / vien lanh tho thanh 1 khoi lon -> bi loai.
    green = (((H >= 70) & (H <= 90)) & (S >= 150) & (V >= 60)).astype(np.uint8)
    blue = (((H >= 96) & (H <= 112)) & (S >= 170) & (V >= 100)).astype(np.uint8)   # ghim dau lau xanh duong (#5 29/11)
    white = (S < 70) & (V > 200)
    out = []
    for m in (yellow, purple, green, blue):
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        n, _, st, _ = cv2.connectedComponentsWithStats(m)
        for i in range(1, n):
            x, y, w, h, a = st[i]
            if (32 <= w <= 80 and 32 <= h <= 95 and 0.6 <= w / h <= 1.3 and a >= 0.35 * w * h
                    and white[y:y + h, x:x + w].sum() >= 100):
                out.append((int(x + w // 2) + x0, int(y + h // 2) + y0))
    return out


def _pickups(ctx):
    """P7-4: hop qua tinh bao dang nhat (toi da 2 cung luc) - song qua 1 lan ghe (ctx)."""
    pk = getattr(ctx, "_intel_pickups", None)
    if pk is None:
        nc = ctx.cfg.get("notify", {})
        pk = ctx._intel_pickups = IR.Pickups(nc.get("intel_pickup_max", IR.PICKUP_MAX), nc.get("intel_pickup_s", IR.PICKUP_S))
    return pk


def open_intel(ctx, allow_city=True):
    """P9-9 (anh tinh_bao_tu_world_map): icon Tinh bao (ngay tren icon Chien dich) co ca tren BAN DO THE GIOI -> bam
    tu man hien tai (thanh pho hoac the gioi), chi ve thanh pho khi khong thay. -> True neu da bam.
    P13-5: allow_city False -> khong ve thanh pho (chi dong popup roi tim lai icon) - tranh ra/vao thanh pho lap lai."""
    q = ctx.find("campaign/btn_open")
    if not q and not allow_city:
        ctx.close_popups()
        q = ctx.find("campaign/btn_open")
    elif not q:
        ctx.ensure_city()
        q = ctx.find("campaign/btn_open")
    if not q:
        return False
    ctx.tap(q[0] - 2, q[1] - 56, wait=2.0)
    return True


def intel_stopped(ctx):
    """Tinh bao da bi dung HAN trong luot ghe nay? -> ly do | None.
    Chu du an 2026-11-28: het quan doan ranh KHONG con dung ca Tinh bao - chi ghim phan quan can quan doan; tiep te
    (toi da 2) va chien dich khong ton quan doan -> xem intel_no_legion() / LEGION_ICONS."""
    return getattr(ctx, "intel_stop", None)


LEGION_ICONS = ("skull", "badge")   # ghim phan quan (dau lau / huy hieu vang) - can quan doan ranh


def intel_no_legion(ctx):
    """Het quan doan ranh trong luot ghe nay -> bo ghim phan quan, van lam tiep te / chien dich."""
    return bool(getattr(ctx, "intel_no_legion", False))


def _dead_pins(ctx):
    """P13l: ghim bam hut / bi khoa trong luot ghe nay (song qua ca 3 duong goi) -> [(x, y)] vong chan ghim."""
    d = getattr(ctx, "_intel_dead", None)
    if d is None:
        d = ctx._intel_dead = []
    return d


def _is_dead(dead, x, y, tol=15):
    return any(abs(x - a) <= tol and abs(y - b) <= tol for a, b in dead)


def _lost_classes(ctx):
    """P13l: {lop ghim: {power, at}} da thua - theo tung may, giu trong memory.db (khong co tri nho: trong luot ghe)."""
    m = getattr(ctx, "mem", None)
    v = m.fact(ctx.dev.idx, LOST_CLASSES) if m else getattr(ctx, "_intel_lost", None)
    return dict(v) if isinstance(v, dict) else {}


def _save_lost(ctx, lost):
    ctx._intel_lost = lost
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, LOST_CLASSES, lost)


def lose_need(ctx, cls):
    """So lan thua lien tiep truoc khi bo lop ghim. Chu du an 20/12: tran kieu Chien dich (guns) "chi can nho mau da thua
    ma bo qua, cung mau la cung cap do" -> thua 1 lan la bo mau do; lop khac giu luat 29/11 (3 lan lien tiep)."""
    nc = ctx.cfg.get("notify", {})
    return nc.get("intel_guns_lose_streak", 1) if (cls or "").startswith("guns") else nc.get("intel_lose_streak", 3)


def pred_need(ctx, cls):
    nc = ctx.cfg.get("notify", {})
    return nc.get("intel_guns_lose_streak", 1) if (cls or "").startswith("guns") else nc.get("intel_pred_streak", 2)


def blocked_classes(ctx):
    """Lop ghim dang bo qua (luc chien chua tang du ke tu luc thua) -> {lop: (luc chien luc thua, nay)}. Lop da du dieu
    kien thu lai thi quen luon."""
    lost = _lost_classes(ctx)
    # 20/12: truoc day chua co tran thua nao thi thoat o day -> tri nho DU DOAN thua khong bao gio duoc dung (#4 bam lai
    # guns-gold 212 lan)
    nc = ctx.cfg.get("notify", {})
    p, now = _power(ctx), time.time()
    out, keep = {}, {}
    for cls, entry in lost.items():
        if not IR.lose_blocked(entry, lose_need(ctx, cls)):        # 29/11: chua thua lien tiep du -> van danh lop nay
            keep[cls] = entry
            continue
        skip, new = IR.lost_gate(entry, p, now, nc.get("intel_lose_power_pct", 5), nc.get("intel_lose_h", 24))
        if skip:
            keep[cls] = new
            out[cls] = (new.get("power"), p)
        else:
            log.info("Tinh bao: thu lai lop %s (thua luc chien %s, nay %s)", cls, (entry or {}).get("power"), p)
    if keep != lost:
        _save_lost(ctx, keep)
    out.update(pred_blocked(ctx, p, now))
    return out


def _pred_classes(ctx):
    m = getattr(ctx, "mem", None)
    v = m.fact(ctx.dev.idx, PRED_CLASSES) if m else getattr(ctx, "_intel_pred", None)
    return dict(v) if isinstance(v, dict) else {}


def _save_pred(ctx, pred):
    ctx._intel_pred = pred
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, PRED_CLASSES, pred)


def pred_blocked(ctx, p, now):
    """R1 (chu du an 13/12 "bot lap lai nhieu"): 3 ngay 1043 lan Tan cong -> Doi hinh de xuat -> du doan khong thang ->
    quay ra, cung lop ghim lap lai moi luot ghe. Lop du doan khong thang `intel_pred_streak` lan lien tiep -> bo qua toi
    khi luc chien tang `intel_lose_power_pct` % hoac qua `intel_pred_h` gio (khong danh tran nao, chi bot bam thu)."""
    pred = _pred_classes(ctx)
    if not pred:
        return {}
    nc = ctx.cfg.get("notify", {})
    out, keep = {}, {}
    for cls, entry in pred.items():
        if cls.startswith("guns") and not (entry or {}).get("red"):
            continue        # 19/12: nho theo luat cu (chi danh khi chu xanh) -> quen, nay chi bo khi chu do
        if not IR.lose_blocked(entry, pred_need(ctx, cls)):
            keep[cls] = entry
            continue
        # 20/12: guns chu do = mau do qua suc o luc chien nay -> chi xem lai khi luc chien tang (hoac 1 ngay)
        hours = nc.get("intel_lose_h", 24) if cls.startswith("guns") else nc.get("intel_pred_h", 6)
        if now - float((entry or {}).get("at") or 0) >= hours * 3600:
            log.info("Tinh bao: thu lai lop %s (du doan khong thang da qua %s gio)", cls, hours)
            continue
        skip, new = IR.lost_gate(entry, p, now, nc.get("intel_lose_power_pct", 5), nc.get("intel_pred_h", 6))
        if skip:
            keep[cls] = new
            out[cls] = (new.get("power"), p)
        else:
            log.info("Tinh bao: thu lai lop %s (luc chien tang tu %s len %s)", cls, (entry or {}).get("power"), p)
    if keep != pred:
        _save_pred(ctx, keep)
    return out


def note_pred(ctx, r, cls):
    """R1: ghim mo ra ma du doan khong thang (skip / lose_pred) -> dem theo lop; danh duoc (win/lose/marched) -> quen."""
    if not cls or not ctx.cfg.get("notify", {}).get("intel_pred_memory", True):
        return
    pred = _pred_classes(ctx)
    if r in ("skip", "lose_pred"):
        guns, old = cls.startswith("guns"), pred.get(cls) or {}
        n = (int(old.get("n") or 0) if old.get("red") or not guns else 0) + 1
        pred[cls] = {"power": _power(ctx), "at": time.time(), "n": n, **({"red": True} if guns else {})}
        _save_pred(ctx, pred)
        log.info("Tinh bao: lop %s du doan khong thang lan %d lien tiep", cls, n)
    elif r in ("win", "lose", "marched") and pred.pop(cls, None) is not None:
        _save_pred(ctx, pred)


def _hq(ctx):
    m = getattr(ctx, "mem", None)
    return m.fact(ctx.dev.idx, "hq_level") if m else None


def locked_classes(ctx, now=None):
    """Chu du an 20/12: "nho mau tiep te bi khoa khong can bam xem nhieu lan" -> {lop tiep te dang khoa}. Quen khi nha
    chinh doi cap hoac qua intel_locked_h gio (co the vua co binh chung / tuong moi)."""
    m, now = getattr(ctx, "mem", None), now or time.time()
    old = (m.fact(ctx.dev.idx, LOCKED_CLASSES) if m else getattr(ctx, "_intel_locked", None)) or {}
    h = ctx.cfg.get("notify", {}).get("intel_locked_h", 24)
    return {c: e for c, e in old.items() if e.get("hq") == _hq(ctx) and now - float(e.get("at") or 0) < h * 3600}


def note_locked(ctx, r, cls, busy=False):
    """Ghim TIEP TE mo ra thay khoa (nut xam) -> nho mau. busy: dang co hop nhat do -> nut xam co the vi het luot 2/2."""
    if r != IR.LOCKED or busy or not (cls or "").startswith("crate"):
        return
    locked = locked_classes(ctx)
    locked[cls] = {"hq": _hq(ctx), "at": time.time()}
    ctx._intel_locked = locked
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, LOCKED_CLASSES, locked)
    log.info("Tinh bao: nho %s bi khoa -> khong bam xem lai (toi khi nha chinh len cap / %s gio)", cls,
             ctx.cfg.get("notify", {}).get("intel_locked_h", 24))


def _power(ctx):
    m = getattr(ctx, "mem", None)
    if not m:
        return None
    from bot import stepgate
    return stepgate.power(m, ctx.dev.idx)


def note_fight(ctx, r, cls):
    """P13l (chu du an t103u; log 26/11: #3 thua 14 tran / 12 lan ghe): thua tran -> nho DUNG lop ghim `cls` (bieu tuong
    + mau) kem luc chien luc thua; cac lop khac van danh. Thang lop do -> quen."""
    if r not in ("win", "lose"):
        return
    if not cls:
        if r == "lose":
            log.info("Tinh bao: thua tran nhung khong phan loai duoc ghim -> khong nho lop")
        return
    lost = _lost_classes(ctx)
    if r == "win":
        if lost.pop(cls, None) is not None:
            _save_lost(ctx, lost)
        return
    p = _power(ctx)
    n = int((lost.get(cls) or {}).get("n") or 0) + 1
    need = lose_need(ctx, cls)
    lost[cls] = {"power": p, "at": time.time(), "n": n}
    _save_lost(ctx, lost)
    if IR.lose_blocked(lost[cls], need):
        log.info("Tinh bao: thua ghim %s %d lan lien tiep (luc chien %s) -> bo qua lop nay toi khi luc chien tang >= %s%%",
                 cls, n, p, ctx.cfg.get("notify", {}).get("intel_lose_power_pct", 5))
    else:
        log.info("Tinh bao: thua ghim %s lan %d/%s lien tiep -> van danh lop nay", cls, n, need)


def wait_pointless(rows, max_s):
    """Ham thuan (chu du an 09/12, #6 cho 600 s o buoc observe vi 2 doi vua gui di mo): cho quan doan ve vo ich khi MOI hang
    deu khong ve kip trong max_s. Doi dang DI toi mo (marching) con phai thu thap nhieu gio -> chac chan lau hon; doi dang thu
    thap / tro ve thi theo gio con lai; khong doc duoc gio / trang thai la -> chua chac -> van cho."""
    if not rows:
        return False
    for r in rows:
        st, left = r.get("state"), r.get("remaining")
        if st == "marching":
            continue
        if st in ("gathering", "returning") and left and left > max_s:
            continue
        return False
    return True


def rows_from_store(marches, now):
    """Ham thuan (chu du an 11/12, #1 cho 600 s o 5/5): hang quan doan tu state.json (observe ghi gio TUYET DOI) -> hang cho
    wait_pointless voi 'remaining' tinh lai theo `now`. Dung khi OCR khung Hanh quan khong doc duoc (state 'unknown' / khong gio)."""
    out = []
    for m in marches or []:
        st = m.get("state")
        if st == "marching" and m.get("arrive_at"):
            out.append({"state": "marching", "remaining": max(0, m["arrive_at"] - now)})
        elif st in ("gathering", "returning") and (m.get("return_at") or m.get("gather_done")):
            t = m.get("return_at") or m["gather_done"]
            out.append({"state": st, "remaining": max(0, t - now)})
        else:
            return []          # hang khong ro -> khong ket luan
    return out


def rows_unreadable(rows):
    return not rows or any(r.get("state") == "unknown" or not r.get("remaining") for r in rows)


def wait_legion(ctx, max_s=300, every=10):
    """Cho quan doan ranh ("Hanh quan x/y" x < y) toi da max_s giay; giu watchdog (dang cho co chu dich). -> True neu ranh."""
    if not hasattr(ctx, "read_marches") or max_s <= 0:
        return False
    # thu #2 29/11: man Tinh bao che khung "Hanh quan x/y" -> cho 600 s van doc 1/1 trong khi quan da ve (0/1). Dong
    # bang Tinh bao, ra ban do the gioi de doc; vong intel() tu mo lai Tinh bao khi tiep tuc.
    if hasattr(ctx, "ensure_world"):
        try:
            ctx.back_out(2)
            ctx.ensure_world()
        except Exception as e:      # noqa: BLE001
            log.debug("ra ban do truoc khi cho quan doan: %s", e)
    try:                        # doi dang THU THAP lau hon max_s (gio con lai tren khung Hanh quan) -> khong cho vo ich
        from bot import ocr as _ocr
        v0 = ctx.read_marches()
        rows = _ocr.marches(ctx.shot(), v0[0]) if v0 and v0[0] else []
        if rows and rows_unreadable(rows):   # chu du an 11/12: cham hang -> game nhay toi mo -> doc dong ho tren mo (chinh xac nhat)
            try:
                from bot.modules import observe as _obs
                rows = _obs.read_mine_rows(ctx, rows)
            except Exception as e:      # noqa: BLE001
                log.debug("doc gio tren mo truoc khi cho: %s", e)
        if rows_unreadable(rows):         # van khong doc duoc gio -> dung gio tuyet doi observe da luu
            st = getattr(ctx, "store", None)
            alt = rows_from_store(st.inst(ctx.dev.idx).get("marches"), time.time()) if st else []
            if alt:
                log.info("Tinh bao: khung Hanh quan khong doc duoc gio - dung gio observe da luu (%d doi)", len(alt))
                rows = alt
        if rows and wait_pointless(rows, max_s):
            log.info("Tinh bao: moi quan doan con lau hon %d s moi ve (dang thu thap / dang toi mo) - khong cho, de lan ghe sau", max_s)
            return False
    except Exception as e:      # noqa: BLE001 - doc khung hanh quan loi -> van cho nhu cu
        log.debug("doc hang quan truoc khi cho: %s", e)
    t0 = time.time()
    log.info("Tinh bao: con ghim phan quan - cho quan doan ve (toi da %d s)", max_s)
    while time.time() - t0 < max_s:
        v = ctx.read_marches()
        log.debug("Tinh bao: cho quan doan, doc %s", v)
        if v and v[0] < v[1]:
            log.info("Tinh bao: quan doan da ve (%d/%d) sau %d s -> lam ghim phan quan", v[0], v[1], time.time() - t0)
            return True
        if hasattr(ctx, "wd_reset"):
            ctx.wd_reset(getattr(ctx, "step_limit", None))
        time.sleep(every)
    log.info("Tinh bao: quan doan chua ve sau %d s - de lan ghe sau", max_s)
    return False


def legion_back(ctx):
    """20/12 (chu du an: "gioi han cua phan quan la so luong quan doan"): con ghim phan quan ma tri nho ghi het quan doan
    -> NHIN so that tren ban do 1 lan (khong cho). -> True neu dang co quan doan ranh."""
    c = getattr(ctx, "_march", None)
    if not hasattr(ctx, "ensure_world") or (getattr(ctx, "_intel_full_at", 0) and time.time() - ctx._intel_full_at < 60):
        return False
    try:
        ctx.back_out(2)
        ctx.ensure_world()
        v = ctx.read_marches()
    except Exception as e:      # noqa: BLE001
        log.debug("nhin lai so quan doan: %s", e)
        return False
    if v and v[0] < v[1]:
        log.info("Tinh bao: quan doan %d/%d -> con ranh, lam tiep ghim phan quan (tri nho: %s)", v[0], v[1], c and c[:2])
        return True
    ctx._intel_full_at = time.time()
    return False


def _wait_pickup(ctx, s):
    """Cho hop tiep te dang nhat (toi da 8 giay moi lan roi nhin lai dau tick xanh), giu watchdog."""
    if hasattr(ctx, "wd_reset"):
        ctx.wd_reset(getattr(ctx, "step_limit", None))
    time.sleep(min(max(s, 0.5), 8))


def intel(ctx, max_n):
    if intel_stopped(ctx):      # moi duong goi (buoc intel, cham do, notify, agent) deu qua day
        log.info("Tinh bao: da het quan doan ranh trong luot ghe nay -> bo qua (khong quet, khong chon ghim)")
        return 0
    from bot import intel_watch
    recheck = ctx.cfg.get("notify", {}).get("intel_recheck_min", 60) * 60       # 27/12: da toi day thi nhin lai bang moi gio
    wait = intel_watch.empty_until(getattr(ctx, "mem", None), ctx.dev.idx, time.time(), recheck)
    if wait:      # chu du an 16/12: lan truoc da lam het ghim -> cho toi gio "Lam moi lan sau" doc tren bang
        log.info("Tinh bao: da lam het ghim, cho lam moi luc %s - bo qua", time.strftime("%H:%M", time.localtime(wait)))
        return 0
    nc = ctx.cfg.get("notify", {})
    only_gold = nc.get("intel_only_gold", False)   # #1 (TK chinh): chi lam ghim vang
    done = 0
    refresh_read = False
    tried = set()
    done_keys = set()           # P7-4: ghim lam xong (tran thang / nhat) -> o quet lai co the la diem MOI
    rescans, done_scan = 0, 0
    city_trips = 0              # P13-5: ve thanh pho TOI DA 1 lan trong buoc (khi khong con cach nao thay icon Tinh bao)
    dead = _dead_pins(ctx)      # P13l: ghim bam hut / bi khoa trong luot ghe -> khong chon lai
    said = set()                # P13l: lop ghim da log "bo qua" trong lan goi nay
    retried = {}                # 29/11: ghim da thu lai sau khi uong thuoc (toi da 1 lan)
    legion_left, nm_pins, waits = 0, [], 0   # 29/11: ghim phan quan bo vi het quan doan -> cho quan ve roi lam
    acts, marched, waited = 0, False, 0.0    # 20/12: max_n = so ghim bam (quet lai / cho khong tinh vao)
    pk, wait_max = _pickups(ctx), nc.get("intel_pickup_wait_max_s", 120)
    for _ in range(max_n * 3 + 40):
        if acts >= max_n:
            break
        if not ctx.find("intel/title"):
            if not ctx.find("campaign/btn_open"):
                city_trips += 1         # icon khong thay tren man nay -> open_intel co the phai ve thanh pho (lan thu may)
            if not open_intel(ctx, allow_city=city_trips <= 1):
                break
        # nhiem vu da xong (dau tick xanh tren ghim) -> cham ghim de nhan thuong. Nhan theo MAU (anh mau cu chi khop
        # 0.61, chu du an 2026-11-20 "nhan het cac hop qua co tick v"); chup lai sau moi lan nhan (ghim bien mat)
        if not refresh_read:   # 16/12: "Lam moi lan sau: hh:mm:ss" tren dau bang
            refresh_read = intel_watch.note_next(ctx, ctx.shot()) is not None
        claimed = set()
        for _ in range(12):
            ticks = [t for t in done_ticks(ctx.shot()) if (t[0] // 25, t[1] // 25) not in claimed]
            if not ticks:
                break
            x, y = ticks[0]
            claimed.add((x // 25, y // 25))
            ctx.tap(x - 20, y + 18, wait=1.5)       # than ghim nam duoi-trai dau tick
            ctx.dismiss_reward()
            done += 1
            done_scan += 1
            freed = _pickups(ctx).done((x, y))      # P9-9: chi giai phong hop nhat tai ghim nay
            log.info("Tinh bao: nhan hop qua da xong @%d,%d%s", x, y, " (giai phong 1 cho nhat hop)" if freed else "")
        img = ctx.shot()
        bases = ctx.v.find_all(img, "intel/pin_base", th=0.6, min_dist=15)  # vong mo, chong nhau
        pins = [p for p in bases
                if (p[0] // 20, p[1] // 20) not in tried and not _is_dead(dead, p[0], p[1])]
        bright = [p for p in pins if not IR.faded_pin(img, p[0], p[1])]
        if len(bright) < len(pins):             # P13l: ghim mo (dang lam do) cham khong ra bang -> unknown_panel
            log.info("Tinh bao: bo %d ghim mo (dang co quan di toi)", len(pins) - len(bright))
        pins = bright
        if only_gold:   # chu du an 2026-11-21: "#1 chi lam mau vang" + "nhan them mau tim dau lau"
            pins = [p for p in pins if gold_only_pin(ctx, img, p)]
            for sx, sy in special_pins(img):            # ghim mat vong (bi che) -> them theo mau dau ghim
                q = (sx, sy + 35, 1.0)                  # quy uoc ghim = vong, cham tai y - 35 = dau ghim
                # 30/11: special_pins bat ca xanh luc / xanh duong (them 29/11) -> phai loc lai, neu khong ghim vua
                # bi bo quay lai qua duong nay (#1 van danh guns-blue du bat chi lam vang / tim)
                if all(abs(q[0] - p[0]) > 30 or abs(q[1] - p[1]) > 40 for p in pins) \
                        and (q[0] // 20, q[1] // 20) not in tried and not _is_dead(dead, q[0], q[1]) \
                        and gold_only_pin(ctx, img, q):
                    pins.append(q)
        heads = intel_pins.find_pins(img, ctx.v)     # P13l: lop = bieu tuong + mau
        for qx, qy, score, h in intel_pins.covered_pins(heads, bases):      # 20/12: vong chan bi ghim khac de len
            if only_gold and h.color not in ("gold", "purple"):
                continue
            if (qx // 20, qy // 20) in tried or _is_dead(dead, qx, qy) or IR.faded_pin(img, h.x, h.y + intel_pins.BASE_DY) \
                    or any(abs(qx - p[0]) <= 20 and abs(qy - p[1]) <= 20 for p in pins):
                continue
            log.info("Tinh bao: ghim %s bi ghim khac che chan @%d,%d -> van lam", h.cls, h.x, h.y)
            pins.append((qx, qy, score))
        lost = blocked_classes(ctx) if pins else {}
        if intel_no_legion(ctx):     # 28/11: het quan doan -> chi bo ghim phan quan
            keep = [p for p in pins if (intel_pins.class_at(heads, p[0], p[1]) or "").split("-")[0] not in LEGION_ICONS]
            legion_left = max(legion_left, len(pins) - len(keep))
            if len(keep) < len(pins) and "no_legion" not in said:
                said.add("no_legion")
                log.info("Tinh bao: het quan doan ranh -> bo %d ghim phan quan, lam tiep te / chien dich",
                         len(pins) - len(keep))
            # chu du an 2026-11-29: het quan (hanh quan 1/1) -> tiep te truoc (toi da 2 cung luc), roi tran chien dich
            pins = sorted(keep, key=lambda p: IR.no_legion_rank(intel_pins.class_at(heads, p[0], p[1])))
        if lost:
            for p in pins:
                cls = intel_pins.class_at(heads, p[0], p[1])
                if cls in lost and cls not in said:
                    said.add(cls)
                    log.info("Tinh bao: bo qua %s (thua luc chien %s, nay %s)", cls, *lost[cls])
            pins = [p for p in pins if intel_pins.class_at(heads, p[0], p[1]) not in lost]
        locked = locked_classes(ctx) if pins else {}
        if locked:
            skip = {intel_pins.class_at(heads, p[0], p[1]) for p in pins} & set(locked)
            for cls in sorted(skip - said):
                said.add(cls)
                log.info("Tinh bao: bo qua %s (da biet bi khoa)", cls)
            pins = [p for p in pins if intel_pins.class_at(heads, p[0], p[1]) not in locked]
        # 20/12 (chu du an: "vi sao khong gui 2 tiep te cung luc"): tiep te co gioi han RIENG 2/2 -> gui het cho trong truoc,
        # roi phan quan (quan doan), tran Chien dich (~60 s/tran) sau cung; dang nhat du 2 -> lam ghim khac, khong ngoi cho
        pins, busy = IR.plan_pins(pins, lambda p: intel_pins.class_at(heads, p[0], p[1]), pk.wait_s(time.time()) <= 0)
        if not pins and busy and waited < wait_max:
            w = pk.wait_s(time.time())
            log.debug("Tinh bao: chi con %d ghim tiep te, dang nhat du 2 - cho (con %.0f s)", busy, w)
            waited += min(max(w, 0.5), 8)
            _wait_pickup(ctx, w)
            continue
        if not pins:
            # P7-4: hoan thanh tinh bao co the sinh diem moi -> quet lai (cho diem hien) toi khi khong con diem
            if IR.should_rescan(done_scan, rescans, nc.get("intel_rescans", 20)):
                rescans, done_scan = rescans + 1, 0
                tried -= done_keys
                done_keys.clear()
                log.info("Tinh bao: quet lai ban do lan %d (vua lam xong nhiem vu, co the co diem moi)", rescans)
                time.sleep(nc.get("intel_rescan_wait_s", 3))
                continue
            # het quan doan -> nhin lai so that (20/12); intel_wait_march_s > 0 thi con cho quan ve (chu du an 11/12: 0 = tat)
            if intel_no_legion(ctx) and legion_left and waits < nc.get("intel_wait_march_rounds", 3) \
                    and (legion_back(ctx) or wait_legion(ctx, nc.get("intel_wait_march_s", 0))):
                waits += 1
                ctx.intel_no_legion = False
                for q in nm_pins:
                    if q in dead:
                        dead.remove(q)
                    tried.discard((q[0] // 20, q[1] // 20))
                nm_pins.clear()
                legion_left = 0
                said.discard("no_legion")
                continue
            # 20/12: tiep te dang nhat xong co the sinh ghim moi -> cho not (<= intel_pickup_s), nhan qua, quet lai
            w = pk.pending_s(time.time())
            if w > 0 and waited < wait_max:
                waited += min(max(w, 0.5), 8)
                _wait_pickup(ctx, w)
                if pk.pending_s(time.time()) <= 0:
                    done_scan = max(done_scan, 1)       # het gio uoc luong -> quet them 1 lan
                continue
            # 16/12: khong con ghim lam duoc (khong phai vi het quan doan / quan vua gui chua xong) -> cho lam moi
            # 27/12 (chu du an): nhan qua 1 nhiem vu co the moc them ghim -> con ghim mo (quan dang toi, chua nhan qua; #1
            # 08:15 bi khoa toi 15:00) hay viec dang do thi luot ghe sau phai nhin lai, khong khoa
            moving = any(IR.faded_pin(img, p[0], p[1]) for p in bases)
            if legion_left or marched or busy or w > 0 or moving:
                if intel_watch.mark_empty(ctx, pending=True):
                    log.info("Tinh bao: con nhiem vu dang do (quan dang di / cho quan) -> luot ghe sau nhin lai, nhan qua")
            else:
                left = pins_left(ctx, img, heads)
                t = intel_watch.mark_left(ctx, nc) if left else None
                if t:
                    log.info("Tinh bao: con ghim vang / tim chua lam duoc (%s) -> thu lai sau %s", ", ".join(left),
                             time.strftime("%H:%M", time.localtime(t)))
                    break
                t = intel_watch.mark_empty(ctx)
                if t:
                    log.info("Tinh bao: het ghim lam duoc -> cho moc co ghim moi %s | con lai tren ban do: %s",
                             time.strftime("%H:%M", time.localtime(t)), ", ".join(h.cls for h in heads) or "khong")
            break
        e = energy(ctx)
        if e is not None and e < INTEL_COST and not refill_energy(ctx):
            log.info("Het nang luong tinh bao (%s) va khong con thuoc", e)
            break
        x, y, _ = pins[0]
        acts += 1
        tried.add((x // 20, y // 20))
        ctx._intel_pin = (x, y - 35)               # P9-9: pickup() nho vi tri ghim hop
        ctx.tap(x, y - 35, wait=1.5)               # ghim (hinh giot nuoc) nam tren vong tron
        cls = intel_pins.class_at(heads, x, y)
        loading = pk.pending_s(time.time()) > 0
        r = intel_mission(ctx)
        log.info("Tinh bao: %s%s", r, " (%s)" % cls if cls and r in (IR.LOCKED, "picked", "marched") else "")
        if r in ("win", "lose"):
            log.info("Tinh bao: ghim lop %s -> %s", cls or "?", r)
        note_fight(ctx, r, cls)
        note_pred(ctx, r, cls)
        note_locked(ctx, r, cls, busy=loading)
        if r in IR.DONE:
            waited = 0.0
            marched = marched or r == "marched"
        if r == IR.PICKUP_BUSY:                     # chua nhat duoc (du 2) -> con lam lai duoc trong luot nay
            tried.discard((x // 20, y // 20))
        if IR.dead_pin(r):
            dead.append((x, y))
        if r in IR.DONE:
            done += 1
            done_scan += 1
            retried.pop((x // 20, y // 20), None)      # 24/12: ghim MOI o dung cho nay duoc thu lai rieng sau khi uong thuoc
            if r != "marched":          # quan doan dang di -> ghim con tren ban do toi khi xong
                done_keys.add((x // 20, y // 20))
        if r == IR.NO_MARCH:
            # chu du an 2026-11-28: phan quan can quan doan; tiep te (toi da 2 cung luc) va chien dich thi khong ->
            # chi bo ghim phan quan tu day toi het luot ghe, KHONG dung ca buoc Tinh bao
            ctx.intel_no_legion = True
            dead.append((x, y))
            nm_pins.append((x, y))
            legion_left = max(legion_left, 1)
            log.info("Tinh bao: het quan doan ranh -> bo ghim phan quan, tiep tuc tiep te / chien dich")
            if not ctx.find("intel/title"):
                ctx.close_popups()
            continue
        if r in IR.STOP:
            break
        if r == IR.RETRY and retried.get((x // 20, y // 20), 0) < 1:
            retried[(x // 20, y // 20)] = 1
            tried.discard((x // 20, y // 20))
            log.info("Tinh bao: da uong thuoc the luc -> thu lai ghim @%d,%d", x, y)
        if r in IR.SKIP:
            if not ctx.find("intel/title"):
                ctx.close_popups()      # P13-5: o lai ban do, vong sau mo lai bang tinh bao (khong ensure_city)
            continue
        # P5-1: chi khi BANG NHIEM VU khong hien (co the la bang thieu nang luong) moi thu 1 vien thuoc; truoc day moi
        # 'unknown' (ke ca nhan nham muc tieu tren ban do) deu ep dung thuoc
        if r == IR.UNKNOWN_PANEL and energy(ctx) is None and not refill_energy(ctx, force=True):
            break       # co the thieu nang luong ma khong doc duoc so -> thu 1 vien, het thuoc thi dung
        if not ctx.find("intel/title"):
            ctx.close_popups()          # P13-5: khong ensure_city o giua buoc
    return done


def pins_left(ctx, img, heads):
    """24/12 (#1 khoa Tinh bao toi 07:00 khi con skull-gold + guns-purple; 8/13 lan khoa 21-24/12 deu con): ghim vang / tim
    con tren ban do ma KHONG phai vi thua / bi khoa / dang co quan di toi -> [lop]."""
    skip = set(blocked_classes(ctx)) | set(locked_classes(ctx))
    return [h.cls for h in heads if h.color in ("gold", "purple") and h.cls not in skip
            and not IR.faded_pin(img, h.x, h.y + intel_pins.BASE_DY)]


def rebels_pin(ctx):
    """Ghim tinh bao Phan quan Co giap: popup "Tap ket tan cong" -> quan doan xuat chinh (cung luong voi buoc phan quan, khong ghi
    cap 'best'). Het quan doan / thua du doan -> bo ghim nay."""
    from bot.modules import rebels
    if ctx.march_full():
        log.info("Tinh bao: het quan doan ranh -> khong tap ket phan quan")
        ctx.back_out()
        return "no_march"
    rc = ctx.cfg.get("rebels", {})
    if not rebels.intel_rally_ok(getattr(ctx, "mem", None), ctx.dev.idx, rc):
        log.info("Tinh bao: ghim Phan quan - nha chinh < rebels.intel_rally_min_hq (%s) -> bo", rc.get("intel_rally_min_hq"))
        ctx.back_out()
        return "skipped"
    img = ctx.shot()
    title = ctx.v.find(img, "rebels/popup_title", th=0.8)
    lv = rebels.popup_level(img, title) if title else None
    _, rec = rebels._mem(ctx)
    al = rebels.allowed_levels(rc)
    if al and lv not in al:      # chu du an 08/12 (#1 chi 25 / 30): ghim tinh bao cung theo gioi han cap
        log.info("Tinh bao: ghim Phan quan Lv.%s - bo (chi duoc danh cap %s)", lv, sorted(al, reverse=True))
        ctx.back_out()
        return "skipped"
    if lv is not None and not rebels.target_ok({"fail": rec.get("fail", {})}, lv, rc.get("fail_h", 12)):
        log.info("Tinh bao: ghim Phan quan Lv.%s - bo (vua du doan thua o cap nay)", lv)
        ctx.back_out()
        return "skipped"
    if lv is None:      # P13l: OCR cap hong khong phai ly do bo nhiem vu - du doan "Thang toan dien" van chan tran thua
        log.info("Tinh bao: ghim Phan quan - khong doc duoc cap -> van thu (chi Xuat chinh khi du doan thang)")
    r = rebels.launch_rally(ctx, rc, rec, lv, rebels.popup_power(img, title) if title else "", record=False)
    return "marched" if r == 1 else "skipped"


def _intel_unknown(ctx, why):
    """P5-1: 'unknown' co ly do + 1 anh/ngay/may (logs/inv/intel_<ly do>/) - khong qua save_debug (khong doi ket qua
    buoc, khong lam ngap logs/shots)."""
    from bot import build
    build.inv_capture(ctx, "intel_" + why)
    return why


def wait_panel(ctx, timeout=IR.INTEL_PANEL_WAIT_S, interval=0.5):
    """Cho bang sau khi cham ghim: 'go' | 'locked' | 'reward' | None (het gio). Bang qua hien kem hieu ung -> 1 khung
    la khong du; nut xam xem lai 1 khung (bang dang hien dan cung nhat mau)."""
    t0 = time.time()
    while True:
        k = IR.panel_kind(ctx.shot(), ctx.v)
        if k == IR.LOCKED:
            time.sleep(interval)
            return IR.panel_kind(ctx.shot(), ctx.v)
        if k or time.time() - t0 >= timeout:
            return k
        time.sleep(interval)


def _locked(ctx, why):
    """P13l: nhiem vu khong lam duoc (nut xam / phien quan qua cap) -> dong bang bang nut X. KHONG BAO GIO bam "Den"."""
    log.info("Tinh bao: nhiem vu khoa (%s) -> dong, bo ghim", why)
    ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
    return IR.LOCKED


def potion_popup(ctx):
    """P13l: bam "Tan cong" / "Nhat" ma hien bang Thuoc The Luc (het the luc) -> "Dung" binh 10 diem (KHONG BAO GIO
    "Mua", tran intel_max_potions / luot) roi dong bang. -> True neu da dung 1 binh."""
    nc = ctx.cfg.get("notify", {})
    ok = False
    if nc.get("intel_use_potions", True) and getattr(ctx, "_potions", 0) < nc.get("intel_max_potions", 20):
        ok = use_potion10(ctx)
        if ok:
            ctx._potions = getattr(ctx, "_potions", 0) + 1
            ctx.dismiss_reward()
    if ctx.find("intel/potion_title"):
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=1.0)
    log.info("Tinh bao: bang Thuoc The Luc -> %s", "dung 1 binh, thu lai" if ok else "khong con thuoc / het tran, dung")
    return ok


def _wait_target(ctx, looks=IR.TARGET_LOOKS):
    """P13l: bang muc tieu hien tre sau khi cham tren ban do -> toi da `looks` khung -> IR.target_kind | None."""
    for k in range(looks):
        t = IR.target_kind(ctx.shot(), ctx.v)
        if t or k == looks - 1:
            return t
        time.sleep(0.6)
    return None


def legion_march(ctx):
    """P5-1: man "Cai dat Quan doan" kieu moi (nut Xuat chinh co dong ho, rebels/btn_march_out - may #1) sau "Tan cong".
    Chi Xuat chinh khi du doan "Thang toan dien" (chu xanh, rebels.pred_win) - cung luat phan quan; khong thi bo ghim."""
    from bot.modules import rebels
    if ctx.march_full():
        log.info("Tinh bao: het quan doan ranh -> khong hanh quan")
        ctx.back_out()
        return "no_march"
    if not rebels.pred_win(ctx.shot()):
        log.info("Tinh bao: man quan doan khong du doan thang -> bo ghim")
        ctx.back_out()
        return "lose_pred"
    if not ctx.find("rebels/btn_march_out"):
        ctx.back_out()
        return _intel_unknown(ctx, IR.UNKNOWN_AFTER)
    return confirm_departure(ctx, "rebels/btn_march_out")


def _marches(ctx):
    try:
        return ctx.read_marches()
    except Exception:
        return None


def march_limit_toast(ctx):
    """Thong bao "Doi ngu xuat chinh da dat gioi han ..." vua hien sau khi bam xuat phat."""
    from bot import ocr as _ocr
    from bot.buttons import _norm
    try:
        return IR.march_limit_text(_norm(_ocr.text(ctx.shot(), IR.MARCH_LIMIT_ROI, psm=6) or ""))
    except Exception as e:      # noqa: BLE001
        log.debug("doc thong bao gioi han hanh quan: %s", e)
        return False


def confirm_departure(ctx, btn, tries=2, ok="marched"):
    """P7-4 (live #1: quan doan khong di chuyen): bam nut xuat phat roi KIEM quan doan that su di - nut da bien mat
    va (neu doc duoc) 'Hanh quan x/y' tang. Khong di -> bam lai 1 lan; van khong -> log loi + anh, 'not_departed'."""
    legion = ok == "marched"        # 20/12 (chu du an): tiep te KHONG cong vao so quan doan -> khong doc / khong so x/y
    before = _marches(ctx) if legion else None
    k, drank = 0, False
    while k < tries:
        if not ctx.tap_tpl(btn, wait=2.0) and k == 0 and not drank:
            ctx.back_out()
            return _intel_unknown(ctx, IR.UNKNOWN_AFTER)
        if ctx.find("intel/potion_title"):       # P13l: het the luc -> uong thuoc roi bam lai (khong tinh lan thu)
            if drank or not potion_popup(ctx):
                ctx.back_out()
                return IR.NO_ENERGY
            drank = True
            continue
        if ctx.find("common/btn_cancel_exit"):
            # 31/12: hop thoai che nut xuat phat -> truoc day tinh la "marched" roi close_popups bam Huy (215 lan/ngay).
            # KHONG BAO GIO bam "Tiep tuc" (co the danh nhau voi nguoi choi khac). Giu anh de xem hop thoai noi gi.
            ctx.save_debug("intel_march_dialog")
            log.warning("Tinh bao: hop thoai xac nhan sau %s -> Huy, quan doan khong di", btn.split("/")[-1])
            ctx.tap_tpl("common/btn_cancel_exit", wait=1.0)
            ctx.back_out()
            return IR.CONTESTED
        gone = not ctx.find(btn)
        if gone and march_limit_toast(ctx):
            if not legion:
                log.info("Tinh bao: game bao tiep te da dat gioi han -> cho hop dang nhat xong")
                _pickups(ctx).fill(time.time())
                ctx.back_out()
                return IR.PICKUP_BUSY
            log.info("Tinh bao: game bao doi ngu xuat chinh da dat gioi han (quan doan dang di / tro ve) -> het quan doan")
            ctx.march_full_seen = True
            return IR.NO_MARCH
        after = _marches(ctx) if gone and legion else None
        if IR.departed(before, after, gone):
            # 20/12: so doc SAU khi di (vd 1/2) da gom doi vua gui; truoc day van cong them 1 -> "2/2" -> farm tuong het
            # quan doan sau doi dau tien (17-20/12: 126/317 lan bao "het quan doan" khi doc that 1/2)
            if legion and not after:
                ctx.march_sent()
            return ok
        k += 1
        log.info("Tinh bao: bam %s nhung quan doan chua di (lan %d/%d)", btn.split("/")[-1], k, tries)
    log.warning("Tinh bao: quan doan KHONG xuat phat sau %d lan bam %s", tries, btn)
    ctx.back_out()
    return _intel_unknown(ctx, IR.NOT_DEPARTED)


def _grey_pickup(ctx):
    img = ctx.shot()
    p = ctx.v.find(img, "intel/btn_pickup")
    return bool(p) and not IR.enabled_button(img, p[0], p[1])


def pickup(ctx):
    """P7-4: hop qua / tiep te tinh bao (moi mau): toi da intel_pickup_max hop dang nhat; day -> cho toi da
    intel_pickup_wait_max_s giay roi moi nhat tiep, van day -> bo ghim (lan sau). Kiem don vi that su di."""
    if _grey_pickup(ctx):
        time.sleep(0.8)                  # bang dang hien dan -> xem lai 1 khung
        if _grey_pickup(ctx):            # log 26/11: nut xam bam 2 lan -> not_departed
            return _locked(ctx, "nut 'Nhat' xam - thieu binh chung / tuong yeu cau")
    pk = _pickups(ctx)
    w = pk.wait_s(time.time())
    if w > 0:
        cap = ctx.cfg.get("notify", {}).get("intel_pickup_wait_max_s", 120)
        if w > cap:
            log.info("Tinh bao: dang nhat %d hop (toi da) - con %.0f s, bo ghim nay", len(pk.until), w)
            ctx.back_out()
            return IR.PICKUP_BUSY
        log.info("Tinh bao: dang nhat %d hop (toi da) - cho %.0f s", len(pk.until), w)
        time.sleep(w)
    r = confirm_departure(ctx, "intel/btn_pickup", ok="picked")
    if r == "picked":
        pk.add(time.time(), getattr(ctx, "_intel_pin", None))
    return r


FORMATION = ("campaign/btn_fight", "gather/btn_march", "rebels/btn_march_out")   # man doi hinh / hanh quan


ATTACK_RX = r"(?<!ket )tan cong"      # nut "Tan cong" don - KHONG khop "Tap ket tan cong"


def _attack_by_text(ctx):
    """Chu du an 2026-11-28 (anh ghim dau lau xanh tren con cho): bang phien quan co CA "Tan cong" va "Tap ket" nhung
    anh mau intel/btn_attack khong khop -> bot chi thay "Tap ket" -> nha chinh < 15 -> bo ghim. Tim nut "Tan cong" theo
    CHU (buttons.with_text da bo nut tra phi) truoc khi roi vao duong tap ket. -> True neu da bam."""
    img = ctx.shot()
    if not isinstance(img, np.ndarray) or img.ndim != 3:
        return False
    for b in buttons.with_text(img, ATTACK_RX):
        log.info("Tinh bao: bam '%s' theo chu @%d,%d (anh mau nut Tan cong khong khop)", b.text, b.x, b.y)
        ctx.tap(b.x, b.y, wait=2.5)
        return True
    return False


def intel_mission(ctx):
    """Dang mo bang nhiem vu tinh bao -> 'win'|'lose'|'marched'|'picked'|'no_march'|'no_energy'|'skipped'|'skip'
    |'lose_pred'|'locked'|'guided'|'unknown_*'."""
    kind = wait_panel(ctx)
    if kind == "reward":
        # ghim HOP QUA: cham la hien ngay bang "Chuc mung nhan duoc" (khong co nut "Di"). P5-1: 11/11 anh
        # intel_panel_unknown 22/11 la bang nay - truoc day chi xet 1 khung luc bang con dang hien -> 'unknown'
        ctx.dismiss_reward()
        return "picked"
    if kind == IR.LOCKED:
        return _locked(ctx, "nut 'Den' xam - thieu binh chung / tuong yeu cau")
    if kind != "go" or not ctx.tap_tpl("intel/btn_go", wait=3.0):
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
        return _intel_unknown(ctx, IR.UNKNOWN_PANEL)
    guided = None
    if not (ctx.wait_for("intel/btn_attack", timeout=2) or ctx.find("intel/btn_pickup", fresh=False)
            or ctx.find("rebels/btn_rally", fresh=False)):
        # 18/12: cho ban do / camera toi noi va muc tieu hien ra (truoc: ngu 1,5 s)
        t = IR.target_kind(mapwait.wait(ctx, done=lambda im: bool(IR.target_kind(im, ctx.v))), ctx.v)
        if t in (IR.LOCKED, IR.NPC_LOCKED):
            return _locked(ctx, "bang muc tieu bi khoa: %s" % t)
        # P13j: huong dan xanh trong THANH PHO (o sang + cot sang / ban tay) -> bam dung vat. None = khong phai thanh pho
        # va khong co huong dan -> logic ghim ban do the gioi ben duoi
        guided = guide_tile.follow_city(ctx)
        if guided is None:
            # muc tieu tren ban do the gioi: ghim xanh (dau sung cheo) giua man, muc tieu ngay duoi ghim.
            # Anh chu du an 2026-11-20: ghim ~263,363 (truoc do do ~267,388). P5-1: chi tim ghim GIUA MAN (MARKER_ROI) -
            # tim ca man voi nguong 0,55 khop nham goc trai duoi (cham 97,805, nhat ky cham 22/11)
            img = ctx.shot()
            m = ctx.v.find(img, "intel/marker_fight", th=IR.MARKER_TH, roi=IR.MARKER_ROI)
            # ghim tim/vang dau lau tren ban do (#1 2026-11-21) -> muc tieu ngay duoi ghim; lay ghim gan giua man nhat
            # 28/11: chi tim GIUA MAN (camera da dua muc tieu vao giua) - ca man thi icon cot trai (Chien dich @97,760,
            # Tinh bao @18,701) bi nhan nham la ghim -> cham nham (logs/inv/intel_unknown_target 28/11)
            sp = sorted(special_pins(img, roi=PIN_CENTER_ROI),
                        key=lambda p: abs(p[0] - 270) + abs(p[1] - 400))[:1]
            anchored = ([(m[0] + 5, m[1] + 45), (m[0], m[1])] if m else []) + [(x, y + 45) for x, y in sp]
            spots = anchored + [(268, 405), (268, 438), (265, 365)]
            npc = False
            for i, (x, y) in enumerate(spots):
                # P13l (t104u): khong cham can cu nguoi choi; diem co dinh (khong neo theo ghim) kiem rong hon; menu
                # vua mo tren ban do (map_menu dong ngay) -> diem do vao danh sach den
                near = (world_target.city_near(img, x, y) if i < len(anchored)
                        else not world_target.blind_tap_ok(img, ctx.v, x, y))
                if near or map_menu.blocked(ctx, x, y):
                    log.info("Tinh bao: bo diem @%d,%d (can cu nguoi choi / diem da mo menu)", x, y)
                    continue
                ctx.tap(x, y, wait=1.5)
                t = _wait_target(ctx)           # P13l: cho bang hien (wait_scale 0,55 -> 1 khung la qua som)
                if t == IR.NPC_LOCKED:          # phien quan ban do qua cap -> dong, thu diem ke
                    npc = True
                    ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
                    continue
                if t:
                    break
            else:
                if npc:
                    return _locked(ctx, "phien quan cao hon cap toi da duoc danh")
    if IR.target_kind(ctx.shot(), ctx.v) == IR.LOCKED:
        return _locked(ctx, "bang muc tieu co nut xam")
    if ctx.find("intel/btn_pickup"):     # Tiep te vat tu / hop qua: don vi tinh bao rieng, khong ton doi (P7-4: toi da 2)
        return pickup(ctx)
    if guided in ("panel", "changed") and ctx.find("common/msg_reward", th=0.75):
        ctx.dismiss_reward()             # P13j: cham vat theo huong dan ra thang bang qua
        return "picked"
    # P13j: cham vat theo huong dan mo thang man doi hinh -> khong con nut "Tan cong" de bam
    direct = guided == "panel" and any(ctx.find(n, fresh=False) for n in FORMATION)
    if not direct and not ctx.tap_tpl("intel/btn_attack", wait=2.5) and not _attack_by_text(ctx):
        if ctx.find("rebels/btn_rally", fresh=False):   # ghim Phan quan Co giap: chi co "Tap ket tan cong" (chu du an 2026-11-22)
            return rebels_pin(ctx)
        if guided == "changed":
            return IR.GUIDED
        ctx.back_out()
        return _intel_unknown(ctx, IR.UNKNOWN_TARGET)
    # man doi hinh / bang hanh quan len cham: #0 2026-11-22 (anh 0015 -> 0016) mat ~4 s sau khi bam "Tan cong"; wait_scale 0,55
    # rut cho con ~1,4 s -> khong thay nut Chien dau -> back_out -> 'unknown' (moi ghim kiem deu 'unknown')
    drank = False
    for _ in range(14):
        img = ctx.shot()
        if any(ctx.v.find(img, n) for n in FORMATION):
            break
        if ctx.v.find(img, "intel/potion_title"):    # P13l (log 26/11 #1): het the luc sau "Tan cong" -> unknown_attack
            if drank or not potion_popup(ctx):
                return IR.NO_ENERGY
            drank = True
            if not ctx.tap_tpl("intel/btn_attack", wait=2.5):
                return IR.RETRY         # 29/11: da uong thuoc, bang dong -> thu lai ghim (truoc day 'skipped' = ghim chet)
            continue
        time.sleep(0.7)
    if ctx.find("campaign/btn_fight", fresh=False):  # Chien dich Tuong: tran tu danh
        return campaign.battle_unless_red(ctx)
    if ctx.find("gather/btn_march", fresh=False):   # Quet sach phan quan: hanh quan that tren ban do
        if ctx.march_full():
            log.info("Tinh bao: het quan doan ranh -> khong hanh quan")
            ctx.back_out()
            return "no_march"
        ctx.tap_tpl("gather/btn_recommended", wait=1.0)
        return confirm_departure(ctx, "gather/btn_march")
    if ctx.find("rebels/btn_march_out", fresh=False):   # P5-1: man quan doan kieu moi (#1)
        return legion_march(ctx)
    ctx.back_out()
    return _intel_unknown(ctx, IR.UNKNOWN_AFTER)


# ---------- chieu mo ----------
def recruit_choice(free_ok, ten_dot, one_free, free_wait, use_tickets):
    """Chon nut chieu mo (ham thuan). -> 'free' | 'ten' | 'one_free' | 'one_ticket' | None.
    A-SAFE-4: nut '1 lan' chi coi la mien phi khi co BANG CHUNG (cham do o goc nut, nhu nut 'Mien phi');
    truoc day chi can KHONG thay dong ho 'free_wait' la bam -> mau khop truot thi co the tieu phieu."""
    if free_ok:
        return "free"
    if ten_dot:
        return "ten"            # chu du an 2026-11-18: cham do o '10 lan' = du phieu -> duoc dung phieu
    if one_free and not free_wait:
        return "one_free"
    if use_tickets:
        return "one_ticket"
    return None


def _gift_free(ctx, max_taps=4):
    """Bang 'Qua chieu mo han gio': nut 'Mien phi' (cham do o goc tren-phai nut, anh #4 2026-11-22) -> bam. Goi co gia kim
    cuong KHONG co cham do va khong bam; them kiem chu 'Mien phi' bang OCR cho chac (ADR-0008)."""
    from bot import buttons
    n, seen = 0, set()
    for _ in range(max_taps):
        img = ctx.shot()
        dots = [d for d in red_dots(img, (300, 60, 240, 840)) if (d[0] // 30, d[1] // 30) not in seen]
        log.info("Qua chieu mo: %d cham do", len(dots))
        if not dots:
            break
        d = dots[0]
        seen.add((d[0] // 30, d[1] // 30))
        t = buttons._norm(ocr.text(img, (max(0, d[0] - 105), d[1] - 5, 125, 45), scale=3, psm=7, bright=170))
        log.info("Qua chieu mo: cham do @%d,%d chu %r", d[0], d[1], t)
        if "phi" not in t or "mi" not in t:
            continue
        ctx.tap(d[0] - 47, d[1] + 18, wait=1.5)
        ctx.dismiss_reward()
        n += 1
        log.info("Qua chieu mo: nhan 'Mien phi' @%d,%d", d[0], d[1])
    return n


def recruit_gift(ctx, img):
    """Icon "Qua Chieu Mo" (cot phai man Tuyen dung han che, ~495,380) co cham do -> bam, nhan qua (chu du an
    2026-11-22: 'bam vao day'). Qua mien phi, khong tieu kim cuong. -> so lan nhan."""
    dots = [d for d in red_dots(img) if 450 < d[0] < 535 and 330 < d[1] < 410]
    if not dots:
        return 0
    # cham do o goc TREN-PHAI icon (anh #4 2026-11-22: cham do 510,370, icon 470-518) -> tam icon o trai-duoi.
    # Truoc day +15 chạm ra ngoai mep phai icon nen bang qua khong bao gio mo (nhan 0).
    ctx.tap(dots[0][0] - 17, dots[0][1] + 15, wait=2.0)
    ctx.save_debug("recruit_gift")          # anh bang qua de doi chieu / cat mau nut Nhan neu can
    got = _gift_free(ctx)   # truoc: claim_content cuon danh sach nen nut 'Mien phi' o dau danh sach bi troi mat
    got += (claim_content(ctx, gift=False) or 0) + ctx.claim_buttons()   # claim_buttons: nut "Mien phi" xanh (khong bam nut co gia kim cuong)
    log.info("Chieu mo: Qua Chieu Mo - nhan %s", got)
    for _ in range(3):                      # ve man Tuyen dung
        if ctx.find("recruit/title"):
            break
        ctx.back_out(1)
    return got


RECRUIT_LABEL = {"free": "1 lan (mien phi)", "ten": "10 lan (phieu)", "one_free": "1 lan (mien phi, cham do)",
                 "one_ticket": "1 lan (phieu)"}


RECRUIT_TABS = ("recruit/tab_premium", "recruit/tab_normal")
RECRUIT_TAB_DOT = (87, -84)        # cham do goc tren-phai the tab (live3 recruit_dot_left: tab thuong 385,927 -> 472,843)
FREE_BTN_ROI = (60, 690, 200, 70)  # nut trai "Mien phi" (teal, live3 recruit_dot_left 78-236 x 698-748)


def recruit_tab_dot(img, tab_pos, dots):
    """Ham thuan: the tab o `tab_pos` co cham do goc tren-phai? tab_pos None -> None (khong biet)."""
    if not tab_pos:
        return None
    dx, dy = RECRUIT_TAB_DOT
    return any(abs(d[0] - tab_pos[0] - dx) < 35 and abs(d[1] - tab_pos[1] - dy) < 30 for d in dots)


def _free_by_text(img):
    """P10-2: du phong khi anh mau recruit/btn_free khong khop - nut teal co chu 'Mien phi' o vung nut trai. -> (x, y)."""
    from bot import buttons
    for b in buttons.with_text(img, r"mi\w{0,2}n\s*ph", FREE_BTN_ROI):
        return b.x, b.y
    return None


def _recruit_once(ctx, tab, use_tickets):
    """1 lan bam o tab dang mo (cham do: Mien phi / 10 lan co cham do / Qua Chieu Mo). -> 1 neu bam duoc, 0 neu het."""
    # doi the chieu mo truot xong: chup khi chua yen thi nut chua khop -> bo qua luot mien phi
    # (#0 2026-11-20: nut "Mien phi" co cham do o tab Chieu mo thuong ma bot nhan 0)
    for _ in range(6):                  # P10-2: the truot sau khi doi tab -> cho yen (6 lan) roi moi quyet dinh
        img = ctx.shot()
        ten = ctx.v.find(img, "recruit/btn_ten")
        free = ctx.v.find(img, "recruit/btn_free", th=0.85)
        if (ten or free) and screens.same(img, ctx.shot()):
            break
        time.sleep(1.0)
    if not free:
        ft = _free_by_text(img)
        free = (ft[0], ft[1], 1.0) if ft else None       # tam nut theo chu (tap = free.y)
    if recruit_gift(ctx, img):
        return 1
    # nut "Mien phi" (luot mien phi trong ngay, nut trai) -> uu tien (do #5 2026-11-18: truoc day bi bo sot);
    # nut co cham do goc tren-phai (~+80,-23) cung tinh la mien phi du mau nut lech
    one = ctx.v.find(img, "recruit/btn_one")
    pick = recruit_choice(
        free_ok=bool(free and (ctx.is_colored(img, free[0], free[1]) or _dot_near(img, free, dx=80, dy=-23))),
        # "Chieu mo 10 lan" co cham do = du >= 10 phieu -> bam (dung phieu, khong phai kim cuong)
        ten_dot=bool(ten and any(ten[0] < d[0] < ten[0] + 110 and ten[1] - 25 < d[1] < ten[1] + 15
                                 for d in red_dots(img))),
        one_free=bool(one and _dot_near(img, one, dx=80, dy=-23)),
        free_wait=bool(ctx.v.find(img, "recruit/free_wait")),
        use_tickets=use_tickets)
    btn = {"free": free and (free[0], free[1] - 9), "ten": ten}.get(pick, one) if pick else None
    if not btn:
        return 0
    ctx.tap(btn[0], btn[1] + 9, wait=4.0)
    log.info("Chieu mo %s: %s", tab.split("_")[-1], RECRUIT_LABEL[pick])
    # man ket qua co nut "Chieu mo X1/X10" (KHONG bam lai - het phieu se hoi mua bang kim cuong) -> dong X
    for _ in range(4):
        if ctx.find("recruit/title"):
            break
        if ctx.tap_first(["common/btn_close"] + ctx.POPUP_CLOSERS, wait=1.5) is None:
            ctx.back_out(1)
    return 1


def recruit(ctx):
    """P9-3 (chu du an 2026-11-24): bam HET cham do o tab hien tai roi moi chuyen giua Chieu mo cao cap / thuong; lap toi
    khi ca vong khong con gi (live-run-2: moi tab bam 1 lan roi bo di)."""
    from bot import claimloop
    use_tickets = ctx.cfg.get("recruit", {}).get("use_tickets", False)
    rc = ctx.cfg.get("recruit", {})

    def has_dot(tab):
        img = ctx.shot()
        p = ctx.v.find(img, tab, th=0.85)
        return recruit_tab_dot(img, p, red_dots(img))

    # P10-2: tab HIEN TAI truoc (live3: mo san tab thuong co "Mien phi" ma bot sang cao cap truoc), roi tab con cham do
    n, book = claimloop.current_then_tabs(
        RECRUIT_TABS, lambda tab: ctx.tap_tpl(tab, wait=2.0), lambda tab: _recruit_once(ctx, tab, use_tickets),
        has_dot, max_per_tab=rc.get("max_per_tab", 6), max_rounds=rc.get("max_rounds", 3))
    if n:
        log.info("Chieu mo: %d lan (%s)", n, ", ".join(f"{t.split('_')[-1]} {k}" for t, k in book if k))
    try:
        n += custom_recruit(ctx)       # 10/12: tab "Chieu mo tuy chon" (chon 1 Tuong Cam bang 1 phieu)
    except (Exception,) as e:          # noqa: BLE001 - Stop / Stuck di qua; loi o day khong lam hong buoc
        log.warning("Chieu mo tuy chon: loi %s", e)
    if not n and ctx.find("recruit/title"):
        ctx.save_debug("recruit_dot_left")     # vao chieu mo vi cham do ma khong bam duoc gi -> luu anh de doi chieu
        log.info("Chieu mo: co cham do nhung khong thay luot mien phi / 10 lan (luu anh)")
    return n


CUSTOM_FAIL = "recruit_custom_fail"  # doi ten 31/12: moc cu "probe" bi dong boi loi chon nham tab
CUSTOM_STRIP = (0, 800, 540, 140)      # hang tab duoi cung man Chieu mo (anh chu du an 10/12: tab "tuy chon" o giua)
CUSTOM_BTN_ROI = (100, 640, 340, 200)  # nut "Chon Tuong" (teal, X1 phieu) - tren man chieu mo (duoi chu "Chon bat ky 1 Tuong Cam") va tren man danh sach
CUSTOM_PICK_DEFAULT = 4                # chu du an 10/12: the thu 4 tu trai sang (anh danh sach: Apocalypse Tank)
CUSTOM_NAME_DEFAULT = "apocalypse"     # ten ky vong cua the do - OCR khong khop -> KHONG chon (danh sach khac thu tu / may khac)
CARD_BAND_Y = (150, 600)               # hang the tuong tren man danh sach (anh chu du an: y 223-372; anh bi cat nen cho rong)


def custom_tab_candidates(dots, known_tab_dots):
    """Ham thuan: cham do tren hang tab duoi (CUSTOM_STRIP) khong thuoc tab cao cap / thuong -> tab 'tuy chon' co cham do.
    -> [(x_tam_tab, y_tam_tab)] (cham do goc tren-phai the: tam = cham do - RECRUIT_TAB_DOT)."""
    x0, y0, w, h = CUSTOM_STRIP
    out = []
    for d in dots:
        if not (x0 <= d[0] < x0 + w and y0 <= d[1] < y0 + h):
            continue
        if any(abs(d[0] - k[0]) < 35 and abs(d[1] - k[1]) < 30 for k in known_tab_dots):
            continue
        out.append((d[0] - RECRUIT_TAB_DOT[0], d[1] - RECRUIT_TAB_DOT[1]))
    return out


def find_hero_cards(img, band_y=CARD_BAND_Y, min_w=80):
    """Ham thuan: hang the tuong tren man danh sach 'Chieu mo tuy chon' (the sang tren nen toi, cach nhau vai px) ->
    [(x0, x1, y0, y1)] tu trai sang phai; [] neu khong thay >= 2 the. Do tren anh chu du an 10/12: 4 the x 22-139 / 148-265 /
    274-391 / 400-520, y 223-372."""
    import cv2
    import numpy as np
    if not isinstance(img, np.ndarray) or img.ndim != 3:
        return []
    v = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 2]
    ya, yb = band_y[0], min(band_y[1], v.shape[0])
    rows = (v[ya:yb] > 80).mean(1)
    ys = [ya + i for i, r in enumerate(rows) if r > 0.45]
    if not ys:
        return []
    y0, y1 = ys[0], ys[-1]
    # chi lay doan lien tuc dai nhat (tranh tieu de / dong chu phia tren lot vao)
    runs, st, pv = [], ys[0], ys[0]
    for y in ys[1:]:
        if y - pv > 6:
            runs.append((st, pv))
            st = y
        pv = y
    runs.append((st, pv))
    y0, y1 = max(runs, key=lambda r: r[1] - r[0])
    if y1 - y0 < 80:
        return []
    cols = (v[y0:y1] > 80).mean(0)
    xs = [x for x, c in enumerate(cols) if c > 0.4]
    if not xs:
        return []
    out, st, pv = [], xs[0], xs[0]
    for x in xs[1:]:
        if x - pv > 3:
            out.append((st, pv, y0, y1))
            st = x
        pv = x
    out.append((st, pv, y0, y1))
    # chieu cao the ~ 1,265 x rong (anh chu du an: rong 118, cao 149): hang sang cat ngang o dong "Lv" (dong ten toi hon)
    out = [(c[0], c[1], c[2], c[2] + int((c[1] - c[0]) * 1.265)) for c in out if c[1] - c[0] >= min_w]
    return out if len(out) >= 2 else []


def name_matches(text, expected):
    """Ham thuan: ten OCR the tuong khop ten ky vong (khong dau, chu thuong, gan dung tung tu)."""
    import difflib
    from bot import buttons
    t = buttons._norm(text or "")
    e = (expected or "").lower().strip()
    if not e:
        return True
    return any(difflib.SequenceMatcher(None, w, e).ratio() >= 0.75 for w in t.split() if len(w) >= 4) or e in t.replace(" ", "")


def _pick_custom_hero(ctx, rc):
    """Man danh sach tuong: chon the thu N (rc.custom_pick, tu trai sang), kiem ten (rc.custom_name) + the da doi (duoc chon),
    roi bam "Chon Tuong" (tieu 1 phieu, khong hoan lai). Moi kiem tra truot -> khong bam, luu anh. -> True neu da bam."""
    from bot import buttons
    pick = int(rc.get("custom_pick", CUSTOM_PICK_DEFAULT))
    want = rc.get("custom_name", CUSTOM_NAME_DEFAULT)
    img = ctx.shot()
    cards = find_hero_cards(img)
    if len(cards) < pick:
        log.info("Chieu mo tuy chon: thay %d the tuong, can the thu %d - khong chon", len(cards), pick)
        ctx.save_debug("recruit_custom_nocards")
        return False
    x0, x1, y0, y1 = cards[pick - 1]
    name = ocr.text(img, (x0, y1 - 37, x1 - x0, 38), scale=3, psm=6) or ""
    if not name_matches(name, want):
        log.info("Chieu mo tuy chon: the thu %d doc ten %r, can %r - khong chon (danh sach khac thu tu?)", pick, name, want)
        ctx.save_debug("recruit_custom_name")
        return False
    before = img[y0:y1, x0:x1].astype(int)
    ctx.tap((x0 + x1) // 2, (y0 + y1) // 2, wait=1.2)
    after_img = ctx.shot()
    diff = float(abs(after_img[y0:y1, x0:x1].astype(int) - before).mean())
    log.info("Chieu mo tuy chon: chon the %d (%r), the doi %.1f", pick, name.strip().replace("\n", " "), diff)
    ctx.save_debug("recruit_custom_picked")
    if diff < 2.0:
        log.info("Chieu mo tuy chon: the khong doi sau khi chon - khong bam Chon Tuong")
        return False
    btn = buttons.with_text(after_img, r"ch\w{0,2}n\s*tu\w{0,3}", CUSTOM_BTN_ROI)
    if not btn:
        log.info("Chieu mo tuy chon: khong thay nut Chon Tuong - khong bam")
        return False
    ctx.tap(btn[0].x, btn[0].y, wait=3.0)
    ctx.save_debug("recruit_custom_done")
    log.info("Chieu mo tuy chon: da bam Chon Tuong (the %d)", pick)
    ctx.dismiss_reward()
    return True


def _pick_button(ctx, img):
    """Nut "Chon Tuong" tren man chieu mo -> (x, y) | None. 31/12 (#17, 4 phieu): chu nut co hieu ung loe nen OCR hay rong ->
    nhan bang anh mau truoc, OCR chi la du phong."""
    from bot import buttons
    p = ctx.v.find(img, "recruit/btn_pick_hero", th=0.65)
    if p:
        return p[0], p[1] + 15              # giua nut (anh mau la dong chu tren)
    btn = buttons.with_text(img, r"ch\w{0,2}n\s*tu\w{0,3}", CUSTOM_BTN_ROI)
    return (btn[0].x, btn[0].y) if btn else None


def custom_recruit(ctx):
    """Tab "Chieu mo tuy chon" co cham do (chu du an 10/12: chon 1 Tuong Cam bang 1 phieu, the thu 4 tu trai sang): man dang mo
    da co nut "Chon Tuong" thi dung luon, khong thi bam tab co cham do -> "Chon Tuong" -> man danh sach -> `_pick_custom_hero`.
    Thieu dieu kien nao -> thoat, KHONG tieu phieu. Chon the hong thi recruit.custom_probe_h gio sau moi thu lai. Khong dung
    kim cuong. -> so lan chon duoc."""
    rc = ctx.cfg.get("recruit", {})
    if not rc.get("custom_pick", CUSTOM_PICK_DEFAULT) or not ctx.find("recruit/title"):
        return 0
    m, idx, now = getattr(ctx, "mem", None), ctx.dev.idx, time.time()
    last = m.fact(idx, CUSTOM_FAIL) if m else None
    if last and now - float(last) < rc.get("custom_probe_h", 12) * 3600:
        return 0
    img = ctx.shot()
    btn = _pick_button(ctx, img)
    if not btn:
        known = []
        for tab in RECRUIT_TABS:
            p = ctx.v.find(img, tab, th=0.85)
            if p:
                known.append((p[0] + RECRUIT_TAB_DOT[0], p[1] + RECRUIT_TAB_DOT[1]))
        # 31/12: the "cao cap" lo nua ngoai man khong khop anh mau -> cham do cua no tung bi coi la tab tuy chon (x = -24)
        cands = sorted((c for c in custom_tab_candidates(red_dots(img), known) if 40 <= c[0] <= 500),
                       key=lambda c: abs(c[0] - 270))
        for c in cands[:2]:
            ctx.tap(c[0], c[1], wait=2.5)
            btn = _pick_button(ctx, ctx.shot())
            log.info("Chieu mo tuy chon: tab @%d,%d, nut 'Chon Tuong' %s", c[0], c[1], "co" if btn else "KHONG thay")
            if btn:
                break
        if not btn:
            if cands:
                ctx.save_debug("recruit_custom_tab")
            return 0
    ctx.save_debug("recruit_custom_tab")
    ctx.tap(btn[0], btn[1], wait=2.5)
    ctx.save_debug("recruit_custom_list")
    ok = _pick_custom_hero(ctx, rc)
    if m and not ok:
        m.set_fact(idx, CUSTOM_FAIL, now)      # chon the hong -> khong thu lai ngay; thanh cong -> con phieu thi lan ghe sau tiep
    for _ in range(4):                   # ve man Chieu mo (thoat danh sach / dong bang ket qua)
        if ctx.find("recruit/title"):
            break
        ctx.back_out(1)
    return 1 if ok else 0


# ---------- tuong ----------
def _dot_near(img, p, dx=70, dy=-10, tol=(30, 25)):
    """Co cham do o vi tri (p + (dx, dy)) - cham do goc tren-phai nut."""
    return any(abs(d[0] - p[0] - dx) < tol[0] and abs(d[1] - p[1] - dy) < tol[1] for d in red_dots(img))


def hero_detail(ctx, max_rounds=6, levelup=None, upgrade=None):
    """Man chi tiet 1 tuong: 'Tang cap' khi nut co cham do (du EXP/vang), 'Tang sao' khi nut sao co cham do (du manh),
    sach Cau chuyen co cham do. Khong bao gio bam nut khong co cham do. -> so lan bam.
    LAP toi khi 1 vong khong lam them duoc gi: tang sao xong thi gioi han cap tang -> nut 'Tang cap' MOI hien cham do
    (#4 2026-11-21 17:48: tang sao 2 lan roi bo di, nut Tang cap con cham do)."""
    lv, up = hero_levelup_on(ctx), hero_upgrade_on(ctx)   # chu du an 04/12: 2 tuy chon theo may, #1 tat ca hai
    lv = lv if levelup is None else lv and levelup
    up = up if upgrade is None else up and upgrade
    n = 0
    for _ in range(max_rounds):
        got = (_hero_levelup(ctx) if lv else 0) + (_hero_star(ctx) if up else 0) + hero_story(ctx)
        if not got and lv:
            got = _hero_exp(ctx)          # P9-8: Tang cap het cham do vi THIEU EXP -> dung EXP roi tang cap tiep
        if not got and up:
            got = _hero_tabs(ctx)         # 28/11: tab Ky nang / Trang bi co cham do
        n += got
        if not got:
            break
    return n


def _hero_exp(ctx):
    """P9-8: nut Tang cap co so EXP mau do (thieu EXP) -> o EXP -> bang EXP Tuong -> Dung / Dung tat ca (khong bao gio
    'Dung dao cu' kim cuong) -> neu nut Tang cap co cham do lai thi _hero_levelup lam tiep. -> so lan bam."""
    from bot.modules import hero_up
    b = ctx.v.find(ctx.shot(), "hero/btn_levelup")
    if not b or _dot_near(ctx._img, b):
        return 0
    used = hero_up.refill_and_level(ctx, b)
    return used + (_hero_levelup(ctx) if used else 0)


def _hero_levelup(ctx):
    n = 0
    for _ in range(30):
        img = ctx.shot()
        b = ctx.v.find(img, "hero/btn_levelup")
        if not b or not _dot_near(img, b):
            break
        ctx.tap(b[0], b[1], wait=0.8)
        n += 1
    if n:
        log.info("Tuong: tang cap %d lan", n)
        m = getattr(ctx, "mem", None)
        if m:   # tuong len cap -> tai trong doi co the tang -> gather do lai mo tu cap cao nhat (gather.sync_memory)
            m.set_fact(ctx.dev.idx, "hero_ups", (m.fact(ctx.dev.idx, "hero_ups", 0) or 0) + n)
    return n


def _hero_star(ctx):
    n = 0
    for _ in range(5):          # nang sao (manh tuong) - do #5 2026-11-18
        img = ctx.shot()
        st = ctx.v.find(img, "hero/btn_star", th=0.9)
        if not st or not _dot_near(img, st, dx=19, dy=-14, tol=(14, 14)):
            break
        ctx.tap(st[0], st[1], wait=1.5)
        up = ctx.v.find(ctx.shot(), "hero/btn_star_up", th=0.9)
        if not up or not _dot_near(ctx._img, up, dx=80, dy=-26, tol=(20, 16)):
            ctx.tap_first(["common/btn_back"], wait=1.2)
            break
        ctx.tap(up[0], up[1], wait=2.5)
        log.info("Tuong: tang sao")
        n += 1
        ctx.tap(270, 900, wait=1.5)                   # dong man "Tang sao thanh cong"
        ctx.tap_first(["common/btn_back"], wait=1.2)  # man tang sao -> chi tiet tuong
    return n


HERO_TABS_ROI = (190, 880, 350, 80)   # tab "Ky nang" / "Trang bi" (anh chu du an 28/11: cham do ~352,917 / ~525,917)
HERO_TAB_ATTR = (103, 938)            # tab "Thuoc tinh" (ve lai de nut Tang cap / sao hien)
# OCR 'eng' tren nut 2 dong (chu + o chi phi "55/10"): "Tang cap" -> 'fang cap', "Kich hoat" -> 'ken hoat' (anh #6
# 2026-11-29; truoc do moi lan deu "0 lan bam")
HERO_TAB_RX = r"\w?ang cap|thang cap|trang bi|mac|hoc|\bk\w{0,3} hoat\b|tien hoa"
# KHONG bao gio: "Thao tat ca". "Doi toan bo trang bi" chi qua _hero_equip_all (tab Trang bi co cham do, nut co cham do)
HERO_SKIP_RX = re.compile(r"toan bo|thao|tat ca")
# Chu du an 2026-11-29 (anh Tank Ao Anh): tab Trang bi co cham do -> bam "Doi toan bo trang bi" (nut xanh duoi phai,
# ~404,794, co cham do) la xong. OCR 'eng': 'dsi toan bo trang bi' / 'doi toan bo trang bi'.
HERO_EQUIP_ALL_ROI = (270, 730, 270, 130)
HERO_EQUIP_ALL_RX = r"toan bo"
HERO_ITEMS_ROI = (0, 100, 540, 770)
# Tab Trang bi: cham do tren o trang bi doc quyen (nen vang) toi hon (H ~8, V ~150) -> nguong rieng, vung o trang bi
HERO_EQUIP_ROI = (0, 180, 540, 440)


def _hero_action(ctx, img, need_dot):
    """Nut hanh dong (chu khop HERO_TAB_RX, buttons.with_text da bo nut tra phi / '... ngay') -> bam 1 nut.
    need_dot: chi nut co cham do goc tren-phai."""
    for b in buttons.with_text(img, HERO_TAB_RX, roi=HERO_ITEMS_ROI if need_dot else None):
        if HERO_SKIP_RX.search(b.text):
            continue
        if need_dot and not _dot_near(img, (b.x, b.y), dx=b.w // 2, dy=-b.h // 2, tol=(30, 25)):
            continue
        log.info("Tuong: bam '%s' @%d,%d", b.text, b.x, b.y)
        ctx.tap(b.x, b.y, wait=1.5)
        ctx.dismiss_reward()
        return True
    return False


def _hero_equip_all(ctx, img):
    """Tab Trang bi: nut "Doi toan bo trang bi" CO cham do -> bam 1 lan. Khong bao gio "Thao tat ca"."""
    # cham do tren nut nay cam toi (H ~8, V 140-240, anh chu du an) -> gop nguong thuong + nguong o trang bi
    dots = red_dots(img, HERO_EQUIP_ALL_ROI) + red_dots(img, HERO_EQUIP_ALL_ROI, hue=8, min_v=130)
    for b in buttons.with_text(img, HERO_EQUIP_ALL_RX, roi=HERO_EQUIP_ALL_ROI):
        if re.search(r"thao|tat ca", b.text):
            continue
        cx, cy = b.x + b.w // 2, b.y - b.h // 2
        if not any(abs(d[0] - cx) < 30 and abs(d[1] - cy) < 25 for d in dots):
            continue
        log.info("Tuong: tab Trang bi -> bam '%s' @%d,%d", b.text, b.x, b.y)
        ctx.tap(b.x, b.y, wait=1.5)
        ctx.dismiss_reward()
        return True
    return False


# Chu du an 04/12 (anh "Linh quan dich", tab Ky nang): o ky nang co cham do -> chon o -> nut "Tang cap" (sach "48/30")
# co cham do -> bam. Nut 2 dong: OCR 'eng' doc RONG (log "Tuong: tab @343,914 -> 0 lan bam" moi may 04/12) -> nhan nut
# theo VI TRI + mau xanh ngoc + cham do goc tren-phai (do that: nut 269,823 157x49, cham 339,807), khong theo chu.
HERO_SKILL_BTN_ROI = (130, 770, 280, 110)
HERO_SKILL_COLS = ((95, 165), (455, 525))     # cot o ky nang (cham do 129 / 492), bo cham do tren hinh tuong giua
HERO_SKILL_ROWS = (150, 480)
HERO_SKILL_TAP = (-41, 41)                    # cham do goc tren-phai o -> tam o
HERO_TAB_EQUIP = (440, 937)
# Trang bi (anh chu du an 04/12 "Robot khung bo"): o trang bi co MUI TEN XANH goc tren-phai (16x22) = cuong hoa duoc
# -> cham o -> bang "Chi tiet" -> "Nang cao" -> bang cuong hoa: chon vat lieu O DAU (luoi duoi thanh cap) ->
# "Xac nhan cuong hoa". KHONG bam "Thao" / "Doi" / "Chon nhanh"; "Ren chuyen nghiep" chi qua _hero_forge.
HERO_EQUIP_ARROW_ROI = (0, 150, 540, 480)
HERO_EQUIP_TAP = (-48, 44)                    # mui ten 516,356 -> tam o 468,400
HERO_ADV_RX = r"\bn\w{0,2}ng\s*ca\w?\b"          # "Nang cao"
HERO_QUICK_RX = r"ch\w{0,2}n\s*nh\w{0,2}nh"        # "Chon nhanh" - chi dung lam moc vi tri, KHONG bam
HERO_MAT_FROM_QUICK = (-57, -200)             # o vat lieu dau tien so voi nut "Chon nhanh" (anh chu du an)
HERO_BAR_FROM_QUICK = (-10, -275, 300, 24)    # thanh "5/350" so voi nut "Chon nhanh" (x, y, w, h)


HERO_EQUIP_ICON = "hero/equip_up"               # ao giap trang + mui ten xanh nho goc phai duoi the (anh 04/12)
HERO_EQUIP_ICON_TH = 0.65                        # anh chu du an: ao giap 0,72-1,0; quyen sach (Cau chuyen) < 0,6


def equip_cards(v, img, roi=(0, 55, 540, 860)):
    """Ham thuan: the tuong co bieu tuong ao giap + mui ten -> [(x, y)] tam the (bieu tuong 510,178 -> the ~476,117)."""
    x0, y0, w0, h0 = roi
    out = []
    for t in v._tpls(HERO_EQUIP_ICON) if hasattr(v, "_tpls") else []:
        a = img[y0:y0 + h0, x0:x0 + w0]
        if t.shape[0] > a.shape[0] or t.shape[1] > a.shape[1]:
            continue
        r = cv2.matchTemplate(a, t, cv2.TM_CCOEFF_NORMED)
        ys, xs = np.where(r >= HERO_EQUIP_ICON_TH)
        for y, x in sorted(zip(ys, xs), key=lambda p: -r[p]):
            cx, cy = int(x0 + x + t.shape[1] // 2), int(y0 + y + t.shape[0] // 2)
            if all(abs(cx - p[0]) > 30 or abs(cy - p[1]) > 30 for p in out):
                out.append((cx, cy))
    return [(x - 35, y - 60) for x, y in sorted(out, key=lambda p: (p[1] // 60, p[0]))]


def hero_upgrade_on(ctx):
    """Tuy chon theo may notify.hero_upgrade: tang sao, ky nang, cuong hoa trang bi (chu du an 04/12: #1 tat). Mac dinh bat."""
    return bool(((getattr(ctx, "cfg", None) or {}).get("notify", {}) or {}).get("hero_upgrade", True))


def hero_levelup_on(ctx):
    """Tuy chon theo may notify.hero_levelup: tang cap (Lv) tuong + dung EXP Tuong (chu du an 04/12: #1 tat). Mac dinh bat."""
    return bool(((getattr(ctx, "cfg", None) or {}).get("notify", {}) or {}).get("hero_levelup", True))


def skill_up_button(img, dots=None):
    """Ham thuan: nut "Tang cap" ky nang (xanh ngoc, vung giua duoi) CO cham do goc tren-phai -> (x, y) | None.
    Chu doc duoc ma co "ngay" -> khong bam (nut kim cuong)."""
    x0, y0, w0, h0 = HERO_SKILL_BTN_ROI
    dots = red_dots(img) if dots is None else dots
    for b in buttons.find(img):
        if b.kind != buttons.CLAIM or not (x0 <= b.x <= x0 + w0 and y0 <= b.y <= y0 + h0):
            continue
        cx, cy = b.x + b.w // 2, b.y - b.h // 2
        if not any(abs(d[0] - cx) < 30 and abs(d[1] - cy) < 25 for d in dots):
            continue
        if re.search(r"ngay", buttons._norm(b.text or "")):
            continue
        return b.x, b.y
    return None


HERO_ACTIVATE_ROI = (120, 620, 300, 180)   # bang "Trang bi doc quyen": nut "Kich hoat" giua duoi bang (~269,727)


def activate_button(img, dots=None):
    """Ham thuan (chu du an 06/12, anh #6 Thap Phao Da Nang): bang "Trang bi doc quyen" -> nut "Kich hoat" 2 dong
    (chu + manh "5/5") OCR doc RONG -> truoc day 0 lan bam. Nhan nut xanh ngoc giua duoi bang CO cham do goc tren-phai
    -> (x, y) | None. Chu doc duoc ma co "ngay" / nut nguy hiem / "thao" / "toan bo" -> khong bam."""
    x0, y0, w0, h0 = HERO_ACTIVATE_ROI
    dots = red_dots(img) if dots is None else dots
    for b in buttons.find(img):
        if b.kind != buttons.CLAIM or not (x0 <= b.x <= x0 + w0 and y0 <= b.y <= y0 + h0):
            continue
        cx, cy = b.x + b.w // 2, b.y - b.h // 2
        if not any(abs(d[0] - cx) < 30 and abs(d[1] - cy) < 25 for d in dots):
            continue
        t = buttons._norm(b.text or "")
        if re.search(r"ngay|thao|toan bo", t) or buttons.is_danger(t):
            continue
        return b.x, b.y
    return None


def skill_slots(img, dots=None):
    """Ham thuan: o ky nang co cham do -> [(x, y)] diem cham (tam o), tren -> duoi, trai -> phai."""
    dots = red_dots(img) if dots is None else dots
    out = []
    for x, y in dots:
        if HERO_SKILL_ROWS[0] <= y <= HERO_SKILL_ROWS[1] and any(a <= x <= b for a, b in HERO_SKILL_COLS):
            out.append((x + HERO_SKILL_TAP[0], y + HERO_SKILL_TAP[1]))
    return sorted(out, key=lambda p: (p[1] // 60, p[0]))


def _hero_skills(ctx, max_taps=12):
    """Tab Ky nang (dang mo): bam "Tang cap" khi nut co cham do; het thi chon o ky nang co cham do ke tiep. -> so lan."""
    n, tried = 0, set()
    for _ in range(max_taps + 6):
        img = ctx.shot()
        dots = red_dots(img)
        b = skill_up_button(img, dots)
        if b:
            ctx.tap(b[0], b[1], wait=1.2)
            ctx.dismiss_reward()
            n += 1
            if n >= max_taps:
                break
            continue
        slots = [s for s in skill_slots(img, dots) if (s[0] // 40, s[1] // 40) not in tried]
        if not slots:
            break
        tried.add((slots[0][0] // 40, slots[0][1] // 40))
        ctx.tap(slots[0][0], slots[0][1], wait=1.0)
    if n:
        log.info("Tuong: ky nang tang cap %d lan", n)
    return n


def equip_arrows(img, roi=HERO_EQUIP_ARROW_ROI):
    """Ham thuan: mui ten xanh goc tren-phai o trang bi (14-18 x 19-24 px) -> [(x, y)] diem cham (tam o)."""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 45) & (hsv[..., 0] <= 85) & (hsv[..., 1] >= 150) & (hsv[..., 2] >= 150)).astype(np.uint8)
    k, _, st, cen = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, k):
        x, y, w, h, a = st[i]
        if 11 <= w <= 22 and 16 <= h <= 27 and a >= 110:
            ax, ay = int(x0 + cen[i][0]), int(y0 + cen[i][1])
            out.append((max(5, ax + HERO_EQUIP_TAP[0]), ay + HERO_EQUIP_TAP[1]))
    return sorted(out, key=lambda p: (p[1] // 60, p[0]))


def mat_cell_filled(img, quick):
    """Ham thuan: o vat lieu dau tien (so voi nut "Chon nhanh") co vat pham (mau dam) khong -> (x, y) | None."""
    x, y = quick[0] + HERO_MAT_FROM_QUICK[0], quick[1] + HERO_MAT_FROM_QUICK[1]
    if not (20 <= x <= 520 and 100 <= y <= 900):
        return None
    hsv = cv2.cvtColor(img[y - 25:y + 25, x - 25:x + 25], cv2.COLOR_BGR2HSV)
    return (x, y) if float(hsv[..., 1].mean()) >= 60 and float(hsv[..., 2].mean()) >= 70 else None


def enhance_button(img, quick):
    """Ham thuan: nut "Xac nhan cuong hoa" (2 dong, OCR 'eng' doc rong) = nut XANH NGOC cung hang, ben phai nut
    "Chon nhanh" (anh chu du an: 146,647 -> 371,647). Chu doc duoc ma la nut tra phi / "... ngay" -> None."""
    for b in buttons.find(img):
        if b.kind == buttons.CLAIM and abs(b.y - quick[1]) <= 20 and b.x - quick[0] >= 120:
            t = buttons._norm(b.text or "")
            return None if (t and (buttons.is_danger(t) or "ngay" in t)) else (b.x, b.y)
    return None


def _close_panel(ctx):
    ctx.tap_first(["common/btn_x", "common/btn_close"], wait=1.0)


def _hero_enhance(ctx, max_feeds=3):
    """Bang cuong hoa (sau "Nang cao"): chon o vat lieu dau -> thanh cap doi -> "Xac nhan cuong hoa". -> so lan."""
    from bot import build
    n = 0
    for _ in range(max_feeds):
        img = ctx.shot()
        quick = buttons.with_text(img, HERO_QUICK_RX)
        enh = quick and enhance_button(img, (quick[0].x, quick[0].y))
        if not quick or not enh:
            build.inv_capture(ctx, "hero_enhance_unknown")
            log.info("Tuong: bang cuong hoa - khong thay 'Chon nhanh' / 'Xac nhan cuong hoa' (luu anh)")
            break
        cell = mat_cell_filled(img, (quick[0].x, quick[0].y))
        if not cell:
            log.info("Tuong: cuong hoa - het vat lieu")
            break
        bx, by, bw, bh = HERO_BAR_FROM_QUICK
        bx, by = quick[0].x + bx, quick[0].y + by
        before = img[by:by + bh, bx:bx + bw].copy()
        ctx.tap(cell[0], cell[1], wait=0.8)
        after = ctx.shot()[by:by + bh, bx:bx + bw]
        if before.size == 0 or float(cv2.absdiff(before, after).mean()) < 1.5:
            build.inv_capture(ctx, "hero_enhance_nosel")
            log.info("Tuong: cuong hoa - cham vat lieu khong doi thanh cap (luu anh), dung")
            break
        ctx.tap(enh[0], enh[1], wait=1.5)
        ctx.dismiss_reward()
        n += 1
        log.info("Tuong: xac nhan cuong hoa trang bi")
    return n


def _hero_equip_up(ctx, max_slots=4):
    """Tab Trang bi: o co mui ten xanh -> Chi tiet -> "Nang cao" -> cuong hoa. Mo tab truoc khi goi. -> so lan."""
    from bot import build
    n, tried = 0, set()
    for _ in range(max_slots):
        img = ctx.shot()
        slots = [s for s in equip_arrows(img) if (s[0] // 40, s[1] // 40) not in tried]
        if not slots:
            break
        x, y = slots[0]
        tried.add((x // 40, y // 40))
        ctx.tap(x, y, wait=1.5)
        pop = ctx.shot()
        adv = [b for b in buttons.with_text(pop, HERO_ADV_RX) if not buttons.is_danger(b.text)]
        if not adv:
            build.inv_capture(ctx, "hero_equip_detail")
            log.info("Tuong: o trang bi @%d,%d - khong thay 'Nang cao' (luu anh)", x, y)
            _close_panel(ctx)
            continue
        ctx.tap(adv[0].x, adv[0].y, wait=1.5)
        got = _hero_enhance(ctx)
        n += got
        _close_panel(ctx)                                 # bang cuong hoa
        if ctx.v.find(ctx.shot(), "common/btn_x", th=0.85):
            _close_panel(ctx)                             # bang Chi tiet
        if not got:
            break
    if n:
        log.info("Tuong: cuong hoa trang bi %d lan", n)
    return n


# Chu du an 31/12 (2 anh "Dong co dem tu +89 Lv.3"): nut "Ren chuyen nghiep" co cham do ma bot bo qua (chi biet "Nang cao").
# Da ren ton da ren, khong lay lai duoc -> chi ren vao ngay `notify.forge_weekday` cua tuan SVS de tinh diem.
FORGE_TPL = "hero/btn_forge"                  # 2 bang dung cung 1 nut; phan biet bang vi tri
FORGE_OPEN_ROI = (60, 590, 420, 70)           # bang "Chi tiet": nut o trai (157) hoac giua (270) khi da +100
FORGE_DO_ROI = (60, 645, 420, 70)             # bang "Ren chuyen nghiep": nut xac nhan ~268,680
FORGE_LV = (300, 440, 150, 100)               # "Lv.3 -> Lv.4", "30% -> 40%": phai doi sau khi ren
FORGE_SLOTS = ((76, 255), (76, 398), (468, 255), (468, 398))     # 4 o thuong; o doc quyen (giua duoi) khong ren


def forge_day(ctx, now=None):
    """Hom nay co phai ngay ren trang bi khong (notify.forge, forge_weekday; null = ngay nao cung ren)."""
    from aowbot.domain import warday as W
    from bot import scheduler
    c = (getattr(ctx, "cfg", None) or {}).get("notify", {}) or {}
    if not c.get("forge", False):
        return False
    if c.get("forge_weekday") is None:
        return True
    now = time.time() if now is None else now
    if not getattr(ctx, "mem", None):
        return False                              # khong biet lich SVS -> khong tieu da ren
    days = scheduler.war_days(ctx.mem, ctx.dev.idx, ctx.cfg, now)
    return W.is_svs_weekday(days, int(c["forge_weekday"]), now, W.reset_s(scheduler.war_cfg(ctx.cfg)))


def forge_slots(img):
    """Ham thuan: o trang bi thuong dang deo do CAM (nen vang) -> [(x, y)]."""
    out = []
    for x, y in FORGE_SLOTS:
        hsv = cv2.cvtColor(img[y - 35:y + 35, x - 35:x + 35], cv2.COLOR_BGR2HSV)
        gold = (hsv[..., 0] >= 17) & (hsv[..., 0] <= 30) & (hsv[..., 1] >= 130) & (hsv[..., 2] >= 110)
        if float(gold.mean()) >= 0.5:
            out.append((x, y))
    return out


def forge_button(v, img, roi):
    """Nut "Ren chuyen nghiep" trong `roi` CO cham do goc tren-phai (du da ren) -> (x, y) | None."""
    b = v.find(img, FORGE_TPL, th=0.8, roi=roi)
    return (int(b[0]), int(b[1])) if b and _dot_near(img, b, dx=77, dy=-25, tol=(14, 14)) else None


def _forge_one(ctx, slot):
    """Mo 1 o trang bi -> ren 1 cap -> dong het bang. -> True khi cap da doi."""
    from bot import build
    ctx.tap(slot[0], slot[1], wait=1.5)
    b, ok = forge_button(ctx.v, ctx.shot(), FORGE_OPEN_ROI), False
    if b:
        ctx.tap(b[0], b[1], wait=1.5)
        img = ctx.shot()
        b = forge_button(ctx.v, img, FORGE_DO_ROI)
        if b:
            x, y, w, h = FORGE_LV
            before = img[y:y + h, x:x + w].copy()
            ctx.tap(b[0], b[1], wait=2.0)
            after = ctx.shot()
            ok = float(cv2.absdiff(before, after[y:y + h, x:x + w]).mean()) >= 1.0
        build.inv_capture(ctx, "hero_forge" if ok else "hero_forge_fail")
        log.info("Tuong: ren trang bi @%d,%d -> %s", *slot, "len 1 cap" if ok else "KHONG len cap (luu anh)")
    for _ in range(3):
        if not ctx.v.find(ctx.shot(), "common/btn_x", th=0.85):
            break
        _close_panel(ctx)
    return ok


def _hero_forge(ctx, max_forge=20):
    """Tab Trang bi dang mo, dung ngay ren: moi vong ren moi mon 1 cap (cap thap re hon), toi khi het da. -> so cap."""
    if not forge_day(ctx):
        return 0
    n, slots = 0, forge_slots(ctx.shot())
    while slots and n < max_forge:
        slots = [s for s in slots if _forge_one(ctx, s)]          # khong ren duoc -> da ren chi giam, khong thu lai
        n += len(slots)
    if n:
        log.info("Tuong: ren trang bi %d cap", n)
    return n


def _hero_tabs(ctx, max_items=4):
    """Chu du an 2026-11-28 (anh Gatling Gun): man chi tiet tuong co CHAM DO tren tab "Ky nang" / "Trang bi" ma bot
    chi lam tab Thuoc tinh -> bo di. Tab co cham do -> mo tab -> nut nang cap / trang bi co cham do; khong co thi cham
    muc co cham do (o ky nang / o trang bi) roi bam nut hanh dong trong bang hien ra. Toi da max_items lan / tab.
    Anh that #6 2026-11-29 (Tank Ao Anh): tab Ky nang = 4 o ky nang co cham do + nut "Tang cap" (sach "55/10") co cham
    do; tab Trang bi = o trang bi DOC QUYEN (khoa, cham do toi) -> bang "Trang bi doc quyen" -> "Kich hoat" (manh 11/5).
    Ky nang (khong co bang): chi bam nut CO cham do. Bang muc (co nut X): nut co cham do truoc, khong co thi nut hanh
    dong dau tien. -> so lan bam."""
    from bot import build
    if ctx.v.find(ctx.shot(), "common/btn_x", th=0.85):  # 04/12: bang "EXP Tuong" con mo -> dong truoc khi cham tab
        _close_panel(ctx)
    tabs = red_dots(ctx.shot(), HERO_TABS_ROI)
    n = 0
    for tx, ty in sorted(tabs):
        ctx.tap(tx - 76, ty + 23, wait=1.5)              # tam tab nam trai-duoi cham do
        build.inv_capture(ctx, "hero_tab")
        equip = tx >= 430                                 # tab Trang bi (cot phai)
        if equip and _hero_equip_all(ctx, ctx.shot()):
            n += 1
            log.info("Tuong: tab @%d,%d -> doi toan bo trang bi", tx, ty)
            continue                                      # chu du an: bam nut nay la xong tab Trang bi
        if not equip:
            got = _hero_skills(ctx)                       # 04/12: nut Tang cap theo vi tri + cham do
            n += got
            if got:
                log.info("Tuong: tab @%d,%d -> %d lan bam", tx, ty, n)
                continue
        seen = set()
        for _ in range(max_items):
            img = ctx.shot()
            if _hero_action(ctx, img, need_dot=True):
                n += 1
                continue
            dots = red_dots(img, HERO_ITEMS_ROI)
            if equip:
                dots = dots + [d for d in red_dots(img, HERO_EQUIP_ROI, hue=8, min_v=150)
                               if all(abs(d[0] - e[0]) > 12 or abs(d[1] - e[1]) > 12 for e in dots)]
            items = [d for d in dots if (d[0] // 40, d[1] // 40) not in seen]
            if not items:
                break
            ix, iy = items[0]
            seen.add((ix // 40, iy // 40))
            ctx.tap(max(5, ix - 25), iy + 22, wait=1.5)       # than muc nam trai-duoi cham do
            pop = ctx.shot()
            build.inv_capture(ctx, "hero_tab_item")
            popup = ctx.v.find(pop, "common/btn_x", th=0.85) or ctx.v.find(pop, "common/btn_close", th=0.85)
            act = activate_button(pop) if popup and equip else None
            if _hero_action(ctx, pop, need_dot=True) or (popup and _hero_action(ctx, pop, need_dot=False)):
                n += 1
            elif act:                                     # 06/12: "Kich hoat" OCR rong -> theo mau + cham do
                log.info("Tuong: bam 'Kich hoat' trang bi doc quyen (theo mau) @%d,%d", *act)
                ctx.tap(act[0], act[1], wait=1.5)
                ctx.dismiss_reward()
                n += 1
            if popup:
                ctx.tap_first(["common/btn_x", "common/btn_close"], wait=1.0)   # dong bang muc
        log.info("Tuong: tab @%d,%d -> %d lan bam", tx, ty, n)
    # 04/12: o trang bi co mui ten xanh -> cuong hoa, ke ca khi tab Trang bi KHONG co cham do (anh chu du an)
    ctx.tap(*HERO_TAB_EQUIP, wait=1.5)
    n += _hero_forge(ctx)
    n += _hero_equip_up(ctx)
    ctx.tap(*HERO_TAB_ATTR, wait=1.0)
    return n


STORY_TABS = (40, 690, 460, 40)   # hang tab I..IV duoi bang Cau chuyen


def hero_story(ctx):
    """Icon SACH (goc phai) co cham do -> bang "Cau chuyen": tab co cham do -> cham HOP VANG o goc tranh
    -> nhan thuong (vd 20 kim cuong). Chu du an chi 2026-11-18 (#5)."""
    img = ctx.shot()
    bk = ctx.v.find(img, "hero/btn_book", th=0.85)   # 0,87 tren man chu du an gui 2026-11-21; van can cham do
    if not bk or not _dot_near(img, bk, dx=16, dy=-18, tol=(12, 12)):
        return 0
    ctx.tap(bk[0], bk[1], wait=1.5)
    n, done = 0, set()
    for _ in range(4):
        img = ctx.shot()
        dots = [d for d in red_dots(img, STORY_TABS) if d[0] // 60 not in done]
        if dots:
            x, y = dots[0]
            done.add(x // 60)
            ctx.tap(max(STORY_TABS[0] + 6, x - 50), y + 21, wait=1.2)   # cham do o goc tren-phai tab (P13e-4: khong x am)
        elif n or done:
            break
        c = ctx.v.find(ctx.shot(), "hero/story_chest", th=0.85)
        if not c:
            break
        ctx.tap(c[0], c[1], wait=1.5)
        ctx.dismiss_reward()
        log.info("Tuong: nhan thuong cau chuyen")
        n += 1
    ctx.tap_first(["common/btn_x", "common/btn_close"], wait=1.0)   # dong bang Cau chuyen
    return n


def full_shard_cards(img, roi=(0, 55, 540, 900)):
    """The tuong "Co the doi": thanh manh XANH LA DAY (10/10) o day the (tuong chua co, du manh de mo khoa).
    The chua du manh co thanh toi (0/10). Do tren anh chu du an gui 2026-11-20: thanh y~262, chu "10/10" chia doi
    thanh thanh 2 khoi xanh H~60, cao ~12. -> [(x, y)] giua the (cham vao de mo), tren xuong."""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 40) & (hsv[..., 0] <= 80) & (hsv[..., 1] >= 150) & (hsv[..., 2] >= 150)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 31), np.uint8))   # noi 2 nua thanh bi chu "10/10" chia
    k, _, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, k):
        x, y, w, h, a = st[i]
        if 60 <= w <= 125 and 6 <= h <= 18 and a >= 0.5 * w * h:
            out.append((int(x0 + x + w // 2), int(y0 + y + h // 2) - 90))
    return sorted(out, key=lambda p: (p[1] // 60, p[0]))


def unlock_heroes(ctx, max_cards=3):
    """Mo khoa tuong moi bang manh (MIEN PHI, chu du an 2026-11-20 "khi co hinh nay thi click vao mo khoa tuong moi"):
    cham the "Co the doi" -> bam nut doi/mo khoa (anh mau hero/btn_exchange) -> dong man thuong.
    Chua co anh mau nut -> chi luu anh man sau khi cham the de bo sung, khong bam gi khac."""
    n, seen = 0, set()
    for _ in range(max_cards):
        img = ctx.shot()
        if not ctx.v.find(img, "hero/title"):
            break
        cards = [c for c in full_shard_cards(img) if (c[0] // 60, c[1] // 60) not in seen]
        if not cards:
            break
        x, y = cards[0]
        seen.add((x // 60, y // 60))
        ctx.tap(x, y, wait=2.0)
        if ctx.tap_tpl("hero/btn_exchange", wait=3.0, th=0.85):
            n += 1
            log.info("Tuong: mo khoa tuong moi bang manh @%d,%d", x, y)
            for _ in range(4):                 # hoat anh nhan tuong -> "Xac nhan" / dong
                if ctx.find("hero/title"):
                    break
                ctx.dismiss_reward()
                if not ctx.find("hero/title") and ctx.tap_first(["common/btn_confirm_hero", "common/btn_back"]
                                                                 + ctx.POPUP_CLOSERS, wait=1.5) is None:
                    ctx.back_out(1)
        else:
            ctx.save_debug("hero_unlock")      # chua co anh mau nut doi -> anh de cat hero/btn_exchange
            log.info("Tuong: the 'Co the doi' @%d,%d - chua co anh mau nut doi (luu anh)", x, y)
            if not ctx.find("hero/title"):
                ctx.tap_first(["common/btn_back"] + ctx.POPUP_CLOSERS, wait=1.5)
    return n


def heroes(ctx, max_heroes=6):
    """Danh sach Tuong: mo khoa tuong du manh truoc, roi vao lan luot the co CHAM DO (goc tren-phai the),
    lam viec trong chi tiet, quay lai. Tuy chon theo may notify.hero_levelup + notify.hero_upgrade (chu du an 04/12: #1
    tat ca hai) -> ca hai tat thi khong dung vao tuong."""
    if not hero_upgrade_on(ctx) and not hero_levelup_on(ctx):
        log.info("Tuong: may nay tat notify.hero_levelup + hero_upgrade -> khong dung vao tuong")
        return 0
    n, done = unlock_heroes(ctx), set()
    for _ in range(max_heroes if hero_upgrade_on(ctx) else 0):      # khong nang sao / ky nang -> khong mo tung the
        img = ctx.shot()
        if not ctx.v.find(img, "hero/title"):
            break
        # cham do goc tren-phai the -> tam the (x-55, y+90); P9-8: mui ten xanh LON goc phai duoi the -> tam the
        cards = [(d[0] - 55, d[1] + 90) for d in red_dots(img, (0, 55, 540, 800), min_fill=0.65, min_side=13)]   # 11/12: bo mang do tren hinh xe
        if hero_upgrade_on(ctx):                   # 04/12: bieu tuong ao giap + mui ten xanh = cuong hoa trang bi duoc
            cards += equip_cards(ctx.v, img)
        cards = [c for c in cards if (c[0] // 90, c[1] // 110) not in done]
        if not cards:
            break
        x, y = min(cards, key=lambda c: (c[1] // 110, c[0]))
        done.add((x // 90, y // 110))
        ctx.tap(x, y, wait=2.0)                    # giua the tuong
        n += hero_detail(ctx, levelup=False)       # tang cap Lv: legions.level_heroes ben duoi
        ctx.tap_first(["common/btn_back"], wait=1.5)
    if hero_levelup_on(ctx):                       # chu du an 27/12: chi tang cap tuong trong Tao doi, tren -> duoi
        from bot.modules import legions
        n += legions.level_heroes(ctx)
    return n


# ---------- su kien cot phai (vd "Su menh" - bang ghep hinh nhiem vu) ----------
EVENT_COL = (480, 340, 60, 200)    # cot icon su kien ben phai thanh pho, duoi Phuc loi (do #5 2026-11-18)
EVENT_BODY = (0, 180, 540, 720)


ZONE_TITLE_ROI = (20, 225, 500, 50)     # tieu de banner tab "Chien Khu manh nhat" (Hoat dong tro choi)
ZONE_CHESTS = (0, 560, 540, 300)        # 2 hang ruong: Tich diem ca nhan + Diem lien minh (duoi hang "Muc tieu giai doan")
ZONE_GOAL_TAB = (365, 466)              # tab con "Muc tieu giai doan" (cham do goc phai ~469,448)
ZONE_BLANK = (270, 600)                 # duoi bang "Chuc mung nhan duoc" -> cham de dong


def is_zone_title(text):
    """Ham thuan P13-9: tieu de banner OCR (mat dau, rat nhieu) co phai tab 'Chien Khu manh nhat'? Khop long 'khu'."""
    from aowbot.domain.blockers import normalize
    t = normalize(text or "")
    return "khu" in t and ("chien" in t or "manh" in t or "mah" in t or "nhat" in t)


def zone_chest_points(img):
    """Ham thuan P13-9 (chu du an, anh chien_khu_manh_nhat_ruong.png): CHI ruong co CHAM DO (da du moc) trong 2 hang ruong
    -> diem cham (giua ruong, thap-trai cham do). Ruong xam khong cham do (chua du diem) va cham do tab / tab con
    'Muc tieu giai doan' (ngoai hang ruong) bi bo."""
    dots = sorted(red_dots(img, ZONE_CHESTS), key=lambda d: (d[1] // 40, d[0]))
    return [(d[0] - 14, d[1] + 26) for d in dots]


def zone_open(img):
    return is_zone_title(ocr.text(img, ZONE_TITLE_ROI))


def zone_close(ctx, rounds=4):
    """23/12 (chu du an "6 cham do chi nhan 1"; log #5 #6 #8 moi may dung 1 ruong roi thoi): bang qua sau ruong dau khong
    dong duoc, che mat cac ruong con lai -> dong toi khi thay lai tieu de tab. -> True khi da ve tab."""
    for k in range(rounds):
        img = ctx.shot()
        if zone_open(img):
            return True
        if k == 0:
            ctx.save_debug("zone_chest_popup")          # chua co anh that cua bang nay
        if not ctx.tap_tpl("event/btn_popup_claim", wait=1.2, th=0.9):
            ctx.tap(*ZONE_BLANK, wait=1.0)
    return zone_open(ctx.shot())


def zone_chests(ctx, max_taps=8):
    """Tab Chien Khu manh nhat: nhan ruong co cham do. Khong bam mua / mo khoa. -> so ruong nhan."""
    if not zone_open(ctx.shot()):
        return 0
    if not zone_chest_points(ctx.shot()) and red_dots(ctx.shot(), (430, 430, 70, 40)):   # ruong nam o tab chua chon
        ctx.tap(*ZONE_GOAL_TAB, wait=1.5)
    n, seen = 0, set()
    for _ in range(max_taps):
        pts = [p for p in zone_chest_points(ctx.shot()) if (p[0] // 40, p[1] // 40) not in seen]
        if not pts:
            break
        x, y = pts[0]
        seen.add((x // 40, y // 40))
        ctx.tap(x, y, wait=1.5)
        ctx.tap_tpl("event/btn_popup_claim", wait=1.2, th=0.9)
        ctx.dismiss_reward()
        n += 1
        log.info("Chien Khu manh nhat: nhan ruong @%d,%d", x, y)
        if not zone_close(ctx):
            log.info("Chien Khu manh nhat: khong dong duoc bang qua - dung")
            break
    return n


def event_tiles(ctx, max_taps=12):
    """Trong 1 man su kien: cham lan luot o/vat co CHAM DO -> neu hien bang co nut "Nhan" (event/btn_popup_claim)
    thi nhan, dong bang (X). Khong bam gi khac. -> so lan nhan."""
    n, seen = 0, set()
    n += zone_chests(ctx)                   # P13-9: tab Chien Khu manh nhat - ruong co cham do
    if not ctx.find("recruit/title"):       # trang 'Chieu mo han gio' (Hoat dong) co icon "Qua Chieu Mo" ben phai
        n += 1 if recruit_gift(ctx, ctx.shot()) else 0
    from bot import deadspots
    spots = deadspots.Spots(ctx, "event_tiles")     # R1 (13/12): 3 ngay 795 lan cham o su kien khong doi man
    for _ in range(max_taps):
        img = ctx.shot()
        dots = [d for d in red_dots(img, EVENT_BODY, **BODY_DOT) if (d[0] // 40, d[1] // 40) not in seen]
        from bot.modules import champion
        go = champion.schedule_button(img) if dots and champion.skipping(ctx) else None
        if go:          # 23/12: cham do "Vao lich thi dau" luon hien du da cuoc xong
            dots = [d for d in dots if abs(d[0] - go.x) > go.w // 2 + 20 or abs(d[1] - go.y) > go.h // 2 + 20]
        for d in [d for d in dots if spots.dead(img, d[0] - 35, d[1] + 20)]:
            seen.add((d[0] // 40, d[1] // 40))
            log.info("Su kien: bo o cham do @%d,%d (cham %d+ lan khong nhan / khong mat cham do)", d[0], d[1], spots.need)
        dots = [d for d in dots if (d[0] // 40, d[1] // 40) not in seen]
        if not dots:
            break
        x, y = dots[0]
        seen.add((x // 40, y // 40))
        ctx.tap(x - 35, y + 20, wait=1.5)          # giua o (cham do o goc tren-phai)
        got = False
        if ctx.tap_tpl("event/btn_popup_claim", wait=1.5, th=0.9, fresh=False):
            ctx.dismiss_reward()
            n, got = n + 1, True
            log.info("Su kien: nhan thuong o @%d,%d", x, y)
        elif ctx.wait_for("common/btn_confirm_hero", timeout=4, th=0.9) or ctx.find("common/msg_reward", th=0.65):
            # o nhan ngay khi cham (vd Diem danh 7 ngay); thuong la TUONG -> hoat anh mo khoa ~3 s roi "Xac nhan"
            ctx.dismiss_reward()
            n, got = n + 1, True
            log.info("Su kien: nhan thuong o @%d,%d (cham truc tiep)", x, y)
        ctx.tap_first(["common/btn_close"], wait=1.0)   # dong bang nhiem vu (neu con)
        # 14/12: hoc theo KET QUA (nhan duoc / cham do mat), khong theo "man doi" (tooltip cung doi man)
        spots.note(img, x - 35, y + 20, got or dot_gone(red_dots(ctx.shot(), EVENT_BODY, **BODY_DOT), (x, y)))
    return n


def events(ctx):
    """Icon su kien cot phai co cham do -> vao, nhan cac o co cham do."""
    total = 0
    for _ in range(3):
        ctx.ensure_city()
        img = ctx.shot()
        dots = [d for d in red_dots(img, EVENT_COL)]
        if not dots:
            break
        x, y = dots.pop(0)
        ctx.tap(x - 16, y + 17, wait=2.5)
        got = event_tiles(ctx)
        total += got
        leave(ctx)
        if not got:
            break        # vao roi ma khong nhan duoc gi -> khong lap lai (tranh vong vo han voi cham "moi")
    return total


def run(ctx):
    nc = ctx.cfg.get("notify", {})
    ctx.ensure_city()
    done = {}
    for name, p in badged(ctx):
        if not nc.get(name, True):
            continue
        if name == "intel" and (ctx.cfg.get("modules", {}).get("intel") or intel_stopped(ctx)):
            continue        # buoc 'intel' rieng lo / P13j: da het quan doan ranh trong luot ghe
        if name == "activity" and getattr(ctx, "_activity_empty", False):
            log.info("Cham do activity: da mo trong luot ghe nay, khong con gi nhan duoc - bo qua")
            continue
        ctx.ensure_city()
        log.info("Cham do: %s", name)
        try:
            if name == "intel":
                ctx.tap(p[0], p[1], wait=2.0)
                done[name] = intel(ctx, nc.get("intel_max", 60))
            else:
                ctx.tap(p[0], p[1], wait=2.5)
                if name in ("welfare", "bubble", "activity"):
                    done[name] = hub(ctx, cards=name != "activity")
                    if name == "activity" and not done[name]:
                        ctx._activity_empty = True      # 20/12: #3 mo 3 lan trong 2 phut, deu 0
                elif name == "recruit":
                    done[name] = recruit(ctx)
                elif name == "hero":
                    done[name] = heroes(ctx)
        finally:
            leave(ctx)
            ctx.ensure_city()
    if nc.get("welfare", True) and nc.get("welfare_daily_check", True):
        try:
            done["welfare_daily"] = welfare_daily(ctx, done)
        finally:
            leave(ctx)
            ctx.ensure_city()
    if nc.get("events", True):
        try:
            done["events"] = events(ctx)
        finally:
            leave(ctx)
            ctx.ensure_city()
    log.info("Thong bao da xu ly: %s", done)
    return done


# ---------- P10-6 Diem Danh 30 Ngay / Qua dang nhap: kiem MOI luot ----------
def utc_day(now=None):
    return time.strftime("%Y-%m-%d", time.gmtime(now if now is not None else time.time()))


def welfare_plan(today, claim_day, check_day, handled):
    """Ham thuan (P10-6, live3: khong co dong log nao ve Diem Danh / Qua dang nhap - TT phuc loi chi vao khi icon co cham
    do va chi tab co cham do, nhan xong tu live2 10:56 nen live3 im lang). -> (hanh dong, ly do):
      'claimed'  - luot nay TT phuc loi vua nhan duoc qua (handled > 0) -> ghi nhan hom nay
      'done'     - hom nay da nhan / da kiem (reset 0h UTC) -> log 'da nhan', bo qua nhanh
      'verify'   - chua nhan / chua kiem hom nay ma icon KHONG co cham do -> mo TT phuc loi 1 lan de kiem (o phat sang /
                   tab cham do), khong luot"""
    if handled:
        return "claimed", f"TT phuc loi vua nhan {handled}"
    if claim_day == today:
        return "done", f"da nhan hom nay ({today} UTC)"
    if check_day == today:
        return "done", f"da kiem hom nay ({today} UTC), khong con qua"
    return "verify", "chua kiem hom nay - mo TT phuc loi"


def welfare_daily(ctx, done):
    """Moi luot: ghi ro trang thai Diem Danh 30 Ngay / Qua dang nhap (TT phuc loi). Luat giu nguyen: o hao quang khong
    luot (claim_glow_tiles), Qua dang nhap chi cot Mien phi (free_column_tiles), khong goi ₫. -> so lan nhan them."""
    m, idx, today = getattr(ctx, "mem", None), ctx.dev.idx, utc_day()
    claim_day = m.fact(idx, "welfare_claim_day") if m else None
    check_day = m.fact(idx, "welfare_check_day") if m else None
    act, why = welfare_plan(today, claim_day, check_day, done.get("welfare") or 0)
    if act == "claimed":
        if m:
            m.set_fact(idx, "welfare_claim_day", today)
        log.info("Diem Danh 30 Ngay / Qua dang nhap: %s -> da nhan hom nay", why)
        return 0
    if act == "done":
        log.info("Diem Danh 30 Ngay / Qua dang nhap: %s - bo qua", why)
        return 0
    ctx.ensure_city()
    p = ctx.v.find(ctx.shot(), ICONS["welfare"])
    if not p:
        log.info("Diem Danh 30 Ngay / Qua dang nhap: khong thay icon TT phuc loi - de lan sau")
        return 0
    ctx.tap(p[0], p[1], wait=2.5)
    n = claim_glow_tiles(ctx) + hub(ctx, cards=True)     # o phat sang tab dang mo + moi tab con cham do
    if m:
        m.set_fact(idx, "welfare_check_day", today)
        if n:
            m.set_fact(idx, "welfare_claim_day", today)
    log.info("Diem Danh 30 Ngay / Qua dang nhap: %s -> nhan %d%s", why, n, "" if n else " (da nhan truoc do)")
    return n


# ---------- su kien "chua thuong" (hop cuu thuong -> cham vong vang) ----------
HEAL_BTN_ROI, HEAL_CNT_ROI = (380, 800, 160, 160), (400, 770, 90, 40)


def _ring_candidates(img, smin, vmin, fill, box, zone=None):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 12) & (hsv[..., 0] <= 35) & (hsv[..., 1] >= smin) & (hsv[..., 2] >= vmin)).astype(np.uint8)
    m[760:] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, _, st, c = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        w, h, a = st[i][2], st[i][3], st[i][4]
        if box[0] <= w <= box[1] and box[0] <= h <= box[1] and 0.8 <= w / h <= 1.25 and a >= fill * w * h:
            x, y = int(c[i][0]), int(c[i][1])
            if zone is None or (zone[0] <= x <= zone[2] and zone[1] <= y <= zone[3]):
                out.append((x, y))
    return out


def heal_targets(img):
    """Vong tron VANG (tam do) hien tren nguoi sau khi dung hop cuu thuong. Do #2 2026-11-21 (chu du an cham tay):
    vong ~49x48 px, H 12-35, S >= 110, V >= 150. Bo vung nut duoi (y >= 760). -> [(x, y)]
    Du phong (chu du an 2026-11-22: 'chua bam duoc vao day', #4): vong mo tren anh nguoi sang mau, S chi ~90-110 ->
    noi nguong S >= 70 nhung chi trong vung giua man (tranh HUD / thanh pho)."""
    out = _ring_candidates(img, 110, 150, 0.45, (26, 70))
    return out or _ring_candidates(img, 70, 150, 0.15, (36, 75), zone=(90, 120, 450, 700))


def heal_event(ctx, max_uses=10):
    """Su kien chua thuong (chu du an lam mau 2026-11-21 #2): con hop cuu thuong (so != 0) -> cham nut hop
    -> cham vong vang tren nguoi -> tien do tang. Het hop (so 0) thi dung. KHONG BAO GIO cham nut '+' (mua them).
    -> so lan dung."""
    n = 0
    for _ in range(max_uses):
        img = ctx.shot()
        btn = ctx.v.find(img, "event/heal_btn", th=0.85, roi=HEAL_BTN_ROI)
        if not btn:
            return n
        if ctx.v.find(img, "event/heal_cnt0", th=0.85, roi=HEAL_CNT_ROI):
            if n == 0:
                log.info("Su kien chua thuong: het hop cuu thuong")
            return n
        ctx.tap(btn[0], btn[1], wait=1.2)
        tg = heal_targets(ctx.shot())
        for _ in range(5):            # vong vang hien tre sau hoat anh canh (chu du an 2026-11-22 #4: chup som thi khong thay)
            if tg:
                break
            time.sleep(1.0)
            tg = heal_targets(ctx.shot())
        if not tg:
            log.info("Su kien chua thuong: dung hop nhung khong thay vong vang - dung")
            ctx.save_debug("heal_no_target")
            return n
        ctx.tap(tg[0][0], tg[0][1], wait=2.0)
        n += 1
        log.info("Su kien chua thuong: dung hop cuu thuong, cham vong @%d,%d", *tg[0])
    return n
