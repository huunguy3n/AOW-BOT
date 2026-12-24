"""Ghi danh "Cuoc thi Lien minh" (chu du an 23/12, 5 anh): Hoat dong -> tab "Cuoc thi Lien minh" -> "Bao danh" (co cham
do) -> ban do 3 duong -> "Dieu dong" -> "Doi hinh de xuat" -> "Luu" -> dong bang "Thong tin doi hinh".
Khong phai buoc rieng: notify.hub quet toi tab co cham do thi goi from_tab (nhu champion). Khong ton gi (khong kim cuong,
khong quan doan ngoai the gioi). Moi man nhan bang anh mau (templates/event/*), man la -> luu anh va dung."""
import logging
import time

log = logging.getLogger("allywar")

FACT = "ally_signup_at"
RETRY_H = 3             # da thu ghi danh ma cham do van con -> N gio sau moi thu lai
TH = 0.85


def signup_button(ctx, img):
    """(x, y) nut "Bao danh" CO cham do tren man "Cuoc thi Lien minh" | None (chua mo / da ghi danh)."""
    from bot.badges import red_dots
    if not ctx.v.find(img, "event/ally_contest_title", th=TH):
        return None
    b = ctx.v.find(img, "event/btn_signup", th=TH)
    if not b or not red_dots(img, (int(b[0]) + 50, int(b[1]) - 45, 55, 40)):
        return None
    return b


def from_tab(ctx):
    """Dang o 1 tab cua "Hoat dong tro choi" -> 1 (da ghi danh) | 0 (khong xong) | None (khong phai tab nay / khong can)."""
    b = signup_button(ctx, ctx.shot())
    if not b:
        return None
    m, idx = getattr(ctx, "mem", None), ctx.dev.idx
    if m is not None and time.time() - float(m.fact(idx, FACT) or 0) < RETRY_H * 3600:
        return None
    if m is not None:
        m.set_fact(idx, FACT, time.time())
    ctx.tap(b[0], b[1], wait=3.0)
    done = register(ctx)
    log.info("Cuoc thi Lien minh: ghi danh %s", "xong" if done else "CHUA xong")
    for _ in range(4):                       # ve lai trung tam hoat dong
        if ctx.is_home() or ctx.v.find(ctx.shot(), "event/ally_contest_title", th=TH):
            break
        ctx.back_out(1)
    return int(done)


def register(ctx, steps=10):
    """Di tiep tu sau nut "Bao danh" theo man dang hien. -> True khi da bam "Luu" hoac "Dieu dong" roi ve ban do."""
    saved = dispatched = False
    for _ in range(steps):
        img = ctx.shot()
        save = ctx.v.find(img, "event/btn_save_formation", th=TH)
        if save:
            ctx.save_debug("ally_signup_formation")
            if not ctx.tap_tpl("gather/btn_recommended", wait=1.5, th=0.8):
                log.info("Cuoc thi Lien minh: khong thay 'Doi hinh de xuat' - giu doi hinh")
            ctx.tap(save[0], save[1], wait=2.5)
            saved = True
        elif ctx.v.find(img, "event/lineup_title", th=TH):
            if not ctx.tap_tpl("common/btn_close", wait=1.5):
                return saved or dispatched
        else:
            d = ctx.v.find(img, "event/ally_dispatch", th=TH)
            if not d:
                if ctx.v.find(img, "event/ally_contest_title", th=TH):
                    return saved or dispatched        # game tu ve tab
                ctx.save_debug("ally_signup_unknown")
                return saved
            if saved or dispatched:
                return True
            ctx.save_debug("ally_signup_map")
            ctx.tap(d[0], d[1], wait=2.5)
            dispatched = True
    return saved
