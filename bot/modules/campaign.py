"""Chien dich (nhiem vu "Hoan tat Chien dich N"): danh cac man ke tiep + nhan Loi ich treo may.

Luong (540x960): icon "Chien dich" ben trai thanh pho -> "Khieu chien" -> bang man (du doan ket qua)
-> "Tan cong" -> doi hinh -> "Chien dau" -> tran tu danh (~35s) -> "Thang toan dien" -> "Dong".
An toan: chi danh khi bang man du doan "Thang toan dien" (campaign.only_predicted_win) - TRU khi chua thua lien tiep
campaign.hard_retry_losses (3) lan: man "Kho danh thang loi" van danh (chu du an 2026-11-29).
"""
import cv2
import time, logging

log = logging.getLogger("aow")


def claim_idle(ctx):
    """-> True neu da nhan Loi ich treo may (P4: tinh la lam duoc viec, truoc chi dem tran thang -> 14/14 lan tra 0)."""
    got = False
    if ctx.tap_tpl("campaign/btn_idle_claim", wait=1.5, dy=-60):  # chu "Nhan" duoi ruong treo may
        if ctx.tap_tpl("campaign/btn_idle_get", wait=1.5):
            ctx.dismiss_reward()
            log.info("Da nhan Loi ich treo may")
            got = True
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
    return got


# P4 (anh logs/shots/*campaign_no_fight* 22/11: 8/8 anh): sau "Tan cong" game mo man "Cai dat quan doan" kieu moi -
# nut xanh "Doi hinh de xuat" (166,921) + nut do "Chien dau" (373,921), giong Dau truong/Cuop boc. Anh mau cu
# campaign/btn_fight chi khop 0,77 -> bot cho 12 s roi 'error'. Dung lai anh mau cua play (khop 1,00 tren ca 8 anh).
LEGION_FIGHT = "play/btn_arena_fight"
LEGION_RECOMMEND = "play/btn_arena_recommend"
LEGION_ROI = (0, 860, 540, 100)


def legion_screen(v, img):
    """Man "Cai dat quan doan" (Doi hinh de xuat + Chien dau do)? -> toa do nut Chien dau hoac None. Ham thuan."""
    return v.find(img, LEGION_FIGHT, th=0.85, roi=LEGION_ROI)


def legion_fight(ctx):
    """Man quan doan kieu moi: LUON bam "Doi hinh de xuat" truoc roi "Chien dau". -> True neu da bam Chien dau."""
    from bot import tplneed
    if not tplneed.has(ctx.v, LEGION_FIGHT, "man Cai dat quan doan cua Chien dich"):
        return False
    if not legion_screen(ctx.v, ctx.shot()):
        return False
    if ctx.tap_tpl(LEGION_RECOMMEND, wait=1.5, th=0.85, roi=LEGION_ROI, fresh=False):
        log.info("Doi hinh: bam Doi hinh de xuat")
    return bool(ctx.tap_tpl(LEGION_FIGHT, wait=0.5, th=0.85, roi=LEGION_ROI))


def predicted_win(v, img):
    """Man doi hinh co du doan "Thang toan dien" (chu XANH tren nut Chien dau)?
    Anh mau chi khop 0,77-0,79 tren #1 (2026-11-21) < nguong 0,82 -> bot tuong "khong du doan thang" va THOAT ra
    du da thang ("vi sao he thong luon out ra?"). Nay: anh mau >= 0,7 HOAC >= 60 diem chu xanh trong vung chu."""
    b = v.best(img, "campaign/pred_win", roi=(100, 820, 340, 100))
    if b and b[2] >= 0.7:
        return True
    hsv = cv2.cvtColor(img[850:900, 140:400], cv2.COLOR_BGR2HSV)
    g = (hsv[..., 0] >= 45) & (hsv[..., 0] <= 75) & (hsv[..., 1] >= 150) & (hsv[..., 2] >= 150)
    return int(g.sum()) >= 60


PRED_BAND = (862, 896, 150, 390)     # y0, y1, x0, x1: dong chu du doan ngay tren nut "Chien dau"
PRED_MIN_PX = 60


def pred_color(img):
    """(ham thuan) Mau dong chu du doan tren nut "Chien dau": 'red' | 'yellow' ("The luc can bang") | 'green' ("Thang toan
    dien") | None (chua hien / khong ro)."""
    y0, y1, x0, x1 = PRED_BAND
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    h, on = hsv[..., 0], (hsv[..., 1] >= 130) & (hsv[..., 2] >= 150)
    n = {"red": int((on & ((h <= 12) | (h >= 170))).sum()), "yellow": int((on & (h >= 18) & (h <= 38)).sum()),
         "green": int((on & (h >= 45) & (h <= 75)).sum())}
    best = max(n, key=n.get)
    return best if n[best] >= PRED_MIN_PX else None


def battle_unless_red(ctx):
    """Tinh bao -> tran kieu Chien dich. Chu du an 19/12 (anh "The luc can bang" chu vang): CHI bo khi dong chu du doan mau
    DO; xanh / vang / khong ro mau -> van danh. -> 'win' | 'lose' | 'skip' | 'error'"""
    auto_formation(ctx)              # du doan tinh theo doi hinh da toi uu
    color = None
    for _ in range(3):               # chu hien cham hon nut
        color = pred_color(ctx.shot())
        if color:
            break
        time.sleep(0.5)
    if color == "red":
        log.info("Tinh bao: du doan chu DO - khong danh")
        ctx.save_debug("intel_pred_red")
        ctx.back_out(2)
        return "skip"
    log.info("Tinh bao: du doan chu %s -> danh", {"yellow": "vang", "green": "xanh"}.get(color, "khong ro mau"))
    return battle(ctx, only_win=False)


def auto_formation(ctx):
    """Bam "Tu xep doi hinh" (goc duoi phai) neu co -> True."""
    if ctx.tap_tpl("tutorial/btn_auto_formation", wait=1.5, th=0.8, roi=(440, 860, 100, 100)):
        log.info("Doi hinh: bam tu xep (toi uu)")
        return True
    return False


def fight_one(ctx, only_win):
    """'win' | 'lose' | 'skip' (du doan khong thang) | 'error'"""
    if not ctx.tap_tpl("campaign/btn_challenge", wait=1.5):
        # khong co nut "Thach dau" = man ke tiep chua mo / dang cho dieu kien -> khong phai loi, bo qua (2026-11-22:
        # 'Chien dich: error' ~8 lan/dem tren #0,#2,#3,#4,#6); luu anh 1 lan / may de xem
        log.info("Chien dich: khong thay nut Thach dau (man ke tiep chua mo) - bo qua")
        ctx.save_debug("campaign_no_challenge")
        return "skip"
    if not ctx.wait_for("campaign/btn_attack", timeout=4):
        return "error"
    auto_formation(ctx)
    if only_win and not predicted_win(ctx.v, ctx.shot()):
        log.info("Man ke tiep khong du doan thang - dung")
        ctx.save_debug("campaign_pred")
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
        return "skip"
    ctx.tap_tpl("campaign/btn_attack", wait=2.0, fresh=False)
    return battle(ctx, only_win=only_win, pre_checked=only_win)


SKIP_ROI = (430, 720, 110, 180)     # nut thoat/bo qua tran (goc phai duoi, duoi nut x2) - anh chien_dich_nut_bo_qua.png
CONTINUE_ROI = (270, 420, 270, 130)  # man 'Thang loi': nut 'Tiep tuc Chien dich' (phai) - anh chien_dich_tiep_tuc.png


def skip_turn_battle(ctx, wait_s=5.0):
    """P13-10 (chu du an): tran 'Luot n/25' - bam nut thoat/bo qua goc phai duoi thay vi ngoi xem du 25 luot.
    Cho toi wait_s giay de nut hien; khong thay (tran chay duong / khong co nut) -> False. -> True neu da bam."""
    if not ctx.cfg.get("campaign", {}).get("skip_battle", True) or not ctx.v.has("campaign/btn_skip_battle"):
        return False
    t0 = time.time()
    while time.time() - t0 < wait_s:
        img = ctx.shot()
        if ctx.v.find(img, "campaign/btn_skip_battle", th=0.8, roi=SKIP_ROI):
            ctx.tap_tpl("campaign/btn_skip_battle", wait=1.5, th=0.8, roi=SKIP_ROI, fresh=False)
            log.info("Chien dich: bam nut thoat/bo qua tran (khong xem du 25 luot)")
            return True
        if ctx.v.find(img, "campaign/btn_done") or ctx.v.find(img, "campaign/btn_continue"):
            return False
        time.sleep(0.5)
    return False


def continue_campaign(ctx):
    """P13-10: man 'Thang loi' -> bam 'Tiep tuc Chien dich' (KHONG bam 'Tro lai'). -> True neu da bam."""
    if not ctx.v.has("campaign/btn_continue"):
        return False
    if ctx.tap_tpl("campaign/btn_continue", wait=1.5, th=0.85, roi=CONTINUE_ROI):
        log.info("Chien dich: Thang loi -> bam 'Tiep tuc Chien dich'")
        return True
    return False


def close_result(ctx):
    """Dong man ket qua tran (thang: 'Dong' giua; thua: 'Dong' trai - KHONG bam 'Bat dau lai').
    P13-10: man 'Thang loi' kieu moi co 'Tro lai' | 'Tiep tuc Chien dich' -> bam 'Tiep tuc Chien dich'."""
    if continue_campaign(ctx):
        return
    for _ in range(4):
        time.sleep(1.2)  # man ket qua con hieu ung -> nut chua nhan cham ngay
        if not ctx.tap_first(["campaign/btn_done", "campaign/btn_done_lose"], wait=1.5):
            break
    ctx.dismiss_reward()


def battle(ctx, only_win=True, pre_checked=False):
    """Tu man doi hinh (nut "Chien dau") -> danh -> dong man ket qua. Dung chung cho Tinh bao.
    pre_checked: nguoi goi DA thay du doan "Thang toan dien" o bang man (fight_one) -> man quan doan kieu moi (khong
    hien du doan) duoc danh. Khong pre_checked + only_win + man kieu moi -> khong danh (khong biet du doan)."""
    # nut "Tu xep doi hinh" (goc duoi phai) LUON bam truoc khi danh (chu du an 2026-11-21 #1: "chua bam toi uu!!!",
    # doi hinh chi 3 tuong, 1 tuong Lv.1) -> du doan thang/thua tinh theo doi hinh da toi uu
    auto_formation(ctx)
    seen = ctx.find("campaign/btn_fight") if only_win else None
    if seen and not predicted_win(ctx.v, ctx._img):
        log.info("Doi hinh khong du doan thang - bo")
        ctx.back_out(2)
        return "skip"
    # P13l: nut chua hien luc kiem du doan (man tai cham) -> khong cham ngay, vong cho ben duoi kiem du doan truoc
    if (only_win and not seen) or not ctx.tap_tpl("campaign/btn_fight", wait=0.5):
        if legion_screen(ctx.v, ctx._img) and only_win and not pre_checked:
            log.info("Man quan doan khong hien du doan - khong danh")
            ctx.back_out(2)
            return "skip"
        if not legion_fight(ctx):
            t0, ok = time.time(), False
            while time.time() - t0 < 12 and not ok:   # man doi hinh tai cham tren may yeu (#0 2026-11-22: 'error' sau 9 s)
                time.sleep(1.5)
                if only_win and ctx.find("campaign/btn_fight") and not predicted_win(ctx.v, ctx._img):
                    log.info("Doi hinh khong du doan thang - bo")
                    ctx.back_out(2)
                    return "skip"
                if ctx.tap_tpl("campaign/btn_fight", wait=0.5):
                    ok = True
                elif legion_screen(ctx.v, ctx._img) and (pre_checked or not only_win):
                    ok = legion_fight(ctx)
            if not ok:
                ctx.save_debug("campaign_no_fight")
                return "error"
    skipped = skip_turn_battle(ctx, ctx.cfg.get("campaign", {}).get("skip_wait_s", 5.0))
    if not skipped and ctx.cfg.get("battle", {}).get("steer", True):
        # tran kieu chay duong: giu ngon tay tren doi quan, nhat buff / ne nerf / ne vung tan cong
        from bot import steer
        bc = ctx.cfg.get("battle", {})
        # P7-9: nhan tran rong hon + cho vao tran lau hon (live #1: khong xac nhan duoc tran -> khong lai, thua)
        r = steer.run_battle(ctx.dev.adb, ctx.dev.serial, ctx.v, debug_dir=bc.get("debug_dir"),
                             is_battle=steer.campaign_battle, enter_wait=bc.get("enter_wait_s", steer.ENTER_WAIT_S),
                             scale=getattr(ctx.dev, "scale", 1.0),
                             opts=dict(abort=getattr(ctx, "must_yield", None), **steer.battle_opts(bc, ml=ctx.cfg.get("steer_ml"), fast=getattr(ctx.dev, "fast", None), inst=ctx.dev.idx,
                                                    step=getattr(ctx, "step", None))))
        if hasattr(ctx, "check_yield"):
            ctx.check_yield()
        if r in ("win", "lose"):
            if r == "lose":
                ctx.save_debug("campaign_result")
            close_result(ctx)
            return r
    t0 = time.time()
    while time.time() - t0 < 180:  # tran tu danh
        img = ctx.shot()
        if (ctx.v.find(img, "campaign/btn_done") or ctx.v.find(img, "campaign/btn_done_lose")
                or ctx.v.find(img, "campaign/btn_continue")):
            from bot.steer import result_of
            win = result_of(ctx.v, img) == "win"
            if not win:
                ctx.save_debug("campaign_result")
            close_result(ctx)
            return "win" if win else "lose"
        time.sleep(3)
    ctx.save_debug("campaign_timeout")
    return "error"


def run(ctx):
    cc = ctx.cfg.get("campaign", {})
    ctx.ensure_city()
    if not ctx.tap_tpl("campaign/btn_open", wait=2.5) or not ctx.wait_for("campaign/title", timeout=4):
        log.info("Khong mo duoc Chien dich")
        return 0
    claimed = 1 if claim_idle(ctx) else 0
    m, idx = getattr(ctx, "mem", None), ctx.dev.idx
    if m:
        m.set_fact(idx, "campaign_idle_at", time.time())
    wins, r = 0, None
    streak = int((m.fact(idx, "campaign_lose_streak") or 0) if m else 0)
    hard = int(cc.get("hard_retry_losses", 3))
    for _ in range(cc.get("max_fights", 5)):
        # chu du an 2026-11-29 (anh "Chien dich 365 - Kho danh thang loi"): man kho VAN danh (lai quan + ML sua sai),
        # chi chap nhan thua khi thua LIEN TIEP `hard_retry_losses` lan -> sau do moi quay ve luat du doan thang
        only_win = only_win_now(cc, streak, hard)
        need, p = power_need(m, idx, streak, hard)
        if need and not only_win:    # 20/12 (#0 thua 5/3 roi 6/3 trong CUNG luot ghe): tat only_predicted_win tren web khong
            only_win = True          # duoc lam mat luat "thua du `hard` lan -> cho luc chien, chi danh khi du doan thang"
            log.info("Chien dich: thua lien tiep %d lan, luc chien %.0f < %.0f - chi danh khi du doan thang", streak, p, need)
        if not only_win:
            log.info("Chien dich: danh ca khi khong du doan thang (thua lien tiep %d/%d)", streak, hard)
        r = fight_one(ctx, only_win)
        log.info("Chien dich: %s", r)
        if r == "win":
            wins, streak = wins + 1, 0
            continue
        if r == "lose":
            streak += 1
        break
    if m:
        m.set_fact(idx, "campaign_lose_streak", streak)
        note_power(m, idx, cc, wins, r, streak, hard)
    ctx.back_out()
    ctx.ensure_city()
    return wins + claimed


def power_need(m, idx, streak, hard):
    """(luc chien can, luc chien dang co) khi da thua lien tiep du `hard` lan va luc chien CHUA tang du -> chi
    danh khi du doan thang; (None, None) = duoc danh ca man kho. Dung ca khi campaign.only_predicted_win tat tren web."""
    if not m or hard <= 0 or streak < hard:
        return None, None
    need, r = m.fact(idx, "campaign_need_power"), m.fact(idx, "resources")
    p = r.get("power") if isinstance(r, dict) else None
    return (need, p) if need and p and p < need else (None, None)


def only_win_now(cc, streak, hard):
    """Ham thuan: chi danh khi du doan "Thang toan dien"? Chua thua lien tiep du `hard` lan -> danh ca man kho."""
    if not cc.get("only_predicted_win", True):
        return False
    return hard <= 0 or streak >= hard


def note_power(m, idx, cc, wins, last, streak=None, hard=0):
    """P1 (stepgate): man ke tiep khong du doan thang / thua -> nho luc chien can (+power_gain_pct %); lan sau chi mo
    Chien dich khi luc chien tang du (hoac toi han nhan Loi ich treo may). Thang -> xoa.
    29/11: thua khi CHUA du `hard` lan lien tiep -> khong cho luc chien (lan ghe sau danh lai)."""
    if wins:
        m.set_fact(idx, "campaign_need_power", None)
        return
    if last not in ("skip", "lose"):
        return
    if last == "lose" and streak is not None and hard > 0 and streak < hard:
        log.info("Chien dich: thua %d/%d lan lien tiep - lan sau danh lai", streak, hard)
        return
    p = (m.fact(idx, "resources") or {}).get("power") if isinstance(m.fact(idx, "resources"), dict) else None
    if p:
        need = int(p * (1 + cc.get("power_gain_pct", 5) / 100))
        m.set_fact(idx, "campaign_need_power", need)
        log.info("Chien dich: cho luc chien >= %d moi mo lai (tru khi toi han nhan treo may)", need)
