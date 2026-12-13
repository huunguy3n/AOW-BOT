"""Su kien "nu than" (chu du an 13/12): hinh co gai goc trai man thanh pho (thanh tien do % + cham do) -> mo -> nut tron
"khan tam" goc phai duoi (so khan o tren nut). Co khan thi bam nut khan tung lan cho den het khan.

AN TOAN: KHONG bam nut "+" canh so khan (co the mua / ton kim cuong), khong bam gi khac ngoai nut khan.
Chi chay khi hinh co gai co CHAM DO (reddots chuyen cham do nay sang day) hoac `beauty.always` bat.
"""
import logging
import time

from bot import ocr, screens, tplneed
from bot.badges import red_dots

log = logging.getLogger("aow")
ICON = "beauty/icon"
BTN = "beauty/btn_towel"
ICON_ROI = (0, 520, 200, 130)        # hinh co gai tren man thanh pho
BTN_ROI = (380, 780, 160, 170)       # nut khan tron
COUNT_ROI = (440, 757, 60, 34)       # so khan "1" (ben trai dau +, tren nut)


def icon_dot(img, p):
    """Cham do ben phai thanh % cua hinh co gai (cach tam anh mau ~ +114, 0). -> True/False."""
    if not p:
        return False
    return any(60 <= x - p[0] <= 150 and abs(y - p[1]) <= 30 for x, y in red_dots(img, ICON_ROI))


def towels(ctx):
    """So khan doc tu man (None neu khong doc duoc)."""
    try:
        v = ocr.amount(ocr.text(ctx.shot(), COUNT_ROI, "0123456789"))
    except Exception as e:
        log.debug("beauty towels: %s", e)
        return None
    return v


def run(ctx, need_dot=True):
    bc = ctx.cfg.get("beauty", {})
    if not bc.get("enabled", True):
        return 0
    if not (tplneed.has(ctx.v, ICON, "hinh co gai su kien (goc trai thanh pho)")
            and tplneed.has(ctx.v, BTN, "nut khan tam")):
        return 0
    ctx.ensure_city()
    img = ctx.shot()
    p = ctx.v.find(img, ICON, th=0.8, roi=ICON_ROI)
    if not p:
        return 0
    if need_dot and not bc.get("always", False) and not icon_dot(img, p):
        log.info("Su kien nu than: chua co cham do - bo qua")
        return 0
    ctx.tap(p[0], p[1], wait=2.5)
    n = 0
    try:
        if not ctx.find(BTN, th=0.8, roi=BTN_ROI):
            log.info("Su kien nu than: khong thay nut khan tam sau khi mo")
            ctx.save_debug("beauty_no_btn")
            return 0
        for _ in range(bc.get("max_taps", 30)):
            left = towels(ctx)
            if left is not None and left <= 0:
                break
            b = ctx.find(BTN, th=0.8, roi=BTN_ROI)
            if not b:
                break
            before = ctx.shot()
            ctx.tap(b[0], b[1], wait=1.5)
            if screens.same(before, ctx.shot()):
                log.info("Su kien nu than: bam nut khan khong doi man - dung")
                break
            n += 1
            ctx.dismiss_reward(rounds=1)
        log.info("Su kien nu than: dung khan %d lan", n)
    finally:
        ctx.back_out()
        ctx.ensure_city()
    return n
