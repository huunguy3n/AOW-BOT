"""P13-11 (chu du an, anh bien_gioi_keo_vong / bien_gioi_icon_mo_khoa, t74u): MO RONG THANH PHO.

Quanh thanh pho co vien sang (ranh gioi lo dat chua mo). Moi lan dang nhap: keo camera doc vien sang (luot vong quanh
thanh pho nhu tim nha chinh); thay icon O KHOA MO (templates/build/plot_unlock.png) -> bam de lam nhiem vu mo rong.
Ngoai ra hang nhiem vu "mo rong thanh pho" tren thanh nhiem vu / bang nhiem vu (quest_rules 'expand') danh dau
`expand_pending` -> buoc nay chay ngay cung lan ghe, khong cho het khoang `expand.min_interval_min`.
An toan: hop thoai sau khi bam icon CHI bam nut co chu Den / Nhay / Mo rong / Xay dung (buttons.with_text da loc Mua / Nap /
Mo khoa tra phi / kim cuong / tang toc); khong tim thay -> luu anh logs/inv/plot_unlock_dialog va dong. Khong bao gio bam
nut co gia / kim cuong. Chua kiem tren may that (khong co khung ADB hop thoai).

P13m (chu du an t106u, anh expand_city_rebel_tile): con duong mo rong thu hai - PHIEN QUAN dung tren o do trong thanh
(linh minh o o xanh lam ben canh). Bam THAN con quan (guide_tile.find_rebel), danh qua cong du doan "Thang toan dien".
Dung chung cho buoc nay (quet vien thanh), mainquest (nhiem vu "Kich sat ... phan quan") va tutorial / follow.
"""
import logging
import os
import time

import cv2
import numpy as np

from bot import build, buttons, guide_tile, tapguard

log = logging.getLogger("aow")
LOG_REBEL = "mo rong lanh tho: danh phien quan o"
REBEL_WHY = "o do duoi chan muc tieu: phien quan (mo rong lanh tho)"      # ly do trong tutorial.decide
CITY_MARKS = (guide_tile.CITY, "build/icon_hammer")        # nut ban do / icon bua: dang o thanh pho
ATTACK_BUTTONS = ("tutorial/btn_attack_red", "campaign/btn_attack", "intel/btn_attack")
FIGHT_LOOKS = 7                                            # so khung cho bang / man doi hinh sau khi cham
REBEL_LOOKS = 3                                            # so khung tim phien quan sau "Nhay"
UNLOCK_TPL = "build/plot_unlock"
ROI = (30, 130, 480, 760)               # vung thanh pho khong bi HUD che
ACT_RX = r"\b(den|nhay|mo rong|xay dung)\b"
DIALOG_ROI = (0, 150, 540, 800)


def scfg(cfg):
    return {"enabled": True, "min_interval_min": 240, "ring": True, **((cfg or {}).get("expand") or {})}


def hq_done(hq, cap):
    """Ham thuan: chu du an 2026-11-29 (#1 nha chinh 30): cap toi da khong con buoc mo rong lanh tho / phien quan o do."""
    try:
        return hq is not None and cap is not None and int(hq) >= int(cap)
    except (TypeError, ValueError):
        return False


def due(last_at, pending_at, now, interval_min):
    """Ham thuan: co chay buoc mo rong thanh pho khong. -> (bool, ly do)."""
    if pending_at and (not last_at or pending_at > last_at):
        return True, "co nhiem vu mo rong thanh pho (thanh / bang nhiem vu)"
    if not last_at or now - last_at >= interval_min * 60:
        return True, "quet vien thanh pho dinh ky"
    return False, f"vua quet {(now - last_at) / 60:.0f} phut truoc"


UNLOCK_TH = 0.8
UNLOCK_SCALES = (1.0, 0.9, 1.1)          # 03/12: icon nhun nhay / camera zoom khac -> thu them 2 ti le


def unlock_score(v, img):
    """Ham thuan: (x, y, diem) khop cao nhat icon o khoa mo tren moi ti le | None (ghi lai khi quet hut)."""
    if not isinstance(img, np.ndarray):
        return None
    best = None
    x0, y0, w0, h0 = ROI
    area = img[y0:y0 + h0, x0:x0 + w0]
    for t in v._tpls(UNLOCK_TPL):
        for s in UNLOCK_SCALES:
            tt = t if s == 1.0 else cv2.resize(t, None, fx=s, fy=s)
            if area.shape[0] < tt.shape[0] or area.shape[1] < tt.shape[1]:
                continue
            _, mx, _, loc = cv2.minMaxLoc(cv2.matchTemplate(area, tt, cv2.TM_CCOEFF_NORMED))
            if best is None or mx > best[2]:
                best = (x0 + loc[0] + tt.shape[1] // 2, y0 + loc[1] + tt.shape[0] // 2, float(mx))
    return best


def find_unlock(v, img):
    """Ham thuan: icon o khoa MO tren thanh pho -> (x, y) | None."""
    b = unlock_score(v, img)
    return (b[0], b[1]) if b and b[2] >= UNLOCK_TH else None


def save_sweep(idx, frames):
    """03/12 (chu du an: "chua biet bam mo khoa, mo rong ban do", #2 quet 22:23 khong thay, khong luu anh): quet hut
    -> luu ghep cac khung da xem + diem khop cao nhat moi khung de biet camera co toi o khoa khong."""
    if not frames:
        return None
    d = os.path.join("logs", "inv", "expand_sweep")
    os.makedirs(d, exist_ok=True)
    tiles = []
    for img, pos, b in frames:
        t = cv2.resize(img, (180, 320))
        cv2.putText(t, f"{pos} {b[2]:.2f}" if b else f"{pos} -", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    (0, 255, 255), 1)
        tiles.append(t)
    while len(tiles) % 6:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]
    f = os.path.join(d, time.strftime("%Y%m%d-%H%M%S") + f"-i{idx}.jpg")
    cv2.imwrite(f, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return f


def find_rebel(v, img, blocked=None):
    """Ham thuan: dang o thanh pho va co phien quan tren o do -> guide_tile.Guide(than con quan, 'rebel') | None."""
    if not hasattr(img, "shape") or not any(v.find(img, n, th=0.85) for n in CITY_MARKS):
        return None
    return guide_tile.find_rebel(img, blocked)


def _formation(v, img):
    """Man doi hinh (co cong du doan thang)?"""
    from bot.modules import campaign
    return bool(v.find(img, "campaign/btn_fight", th=0.8) or v.find(img, "tutorial/btn_auto_formation", th=0.85)
                or campaign.legion_screen(v, img))


def _gated_fight(ctx, any_pred=False):
    """Man doi hinh: toi uu doi hinh -> CHI danh khi du doan "Thang toan dien". -> 'win' | 'lose' | 'skip' | 'error'.
    any_pred (chu du an 08/12, chi tai khoan con tan thu): danh ca khi khong thay du doan."""
    from bot.modules import campaign
    campaign.auto_formation(ctx)
    if campaign.legion_screen(ctx.v, ctx.shot()):
        ctx.tap_tpl(campaign.LEGION_RECOMMEND, wait=1.5, th=0.85, roi=campaign.LEGION_ROI)
    if any_pred:
        log.info("Mo rong lanh tho (tan thu): danh, khong can du doan thang")
        return campaign.battle(ctx, only_win=False)
    if not campaign.predicted_win(ctx.v, ctx.shot()):
        log.info("Mo rong lanh tho: khong du doan thang -> khong danh")
        ctx.back_out(2)
        return "skip"
    return campaign.battle(ctx, only_win=True, pre_checked=True)


def lose_retries(ctx):
    """Chu du an 11/12: thua phien quan o do -> danh them toi da N lan (game ha do kho sau moi lan thua). 0 = tat."""
    try:
        return max(0, int((ctx.cfg.get("expand") or {}).get("lose_retries", 3)))
    except (TypeError, ValueError):
        return 0


def fight_rebel(ctx, hit, any_pred=False):
    """Danh phien quan tren o do; THUA -> thu lai toi da `expand.lose_retries` (3) lan: game ha dan do kho nen lan sau de thang hon.
    Moi lan thu: ve thanh pho, tim lai phien quan (con o gan cho cu), danh lai. Tra ket qua cua lan cuoi."""
    r = _fight_once(ctx, hit, any_pred)
    for k in range(lose_retries(ctx)):
        if r != "lose":
            break
        log.info("Mo rong lanh tho: thua phien quan - thu lai %d/%d (game ha do kho)", k + 1, lose_retries(ctx))
        ctx.ensure_city()
        time.sleep(1.0)
        again = None
        for _ in range(REBEL_LOOKS):
            again = find_rebel(ctx.v, ctx.shot())
            if again:
                break
            time.sleep(0.8)
        if not again or abs(again.x - hit.x) > 2 * guide_tile.NEAR or abs(again.y - hit.y) > 2 * guide_tile.NEAR:
            log.info("Mo rong lanh tho: khong thay lai phien quan o cho cu - dung thu lai")
            break
        hit = again
        r = _fight_once(ctx, hit, any_pred)
    if r not in ("win", "opened", "sent"):          # chi cam o nay SAU lan cuoi (thua het cac lan thu lai)
        tapguard.of(ctx).ban("guide", hit.x, hit.y, "phien quan tren o do -> " + r)
    return r


def _fight_once(ctx, hit, any_pred=False):
    """Bam than phien quan tren o do -> danh qua cong du doan thang.
    -> 'win' | 'lose' | 'skip' (luat khong cho danh) | 'error' | 'sent' (man quan doan, da xuat chinh) |
    'opened' (man da doi sang thu khac: de lam theo huong dan game) | 'miss' (cham khong doi man).
    Ket qua khac 'win' / 'opened' / 'sent' -> toa do vao danh sach den toi het luot ghe."""
    from bot.modules import mainquest
    log.info(LOG_REBEL)
    ctx.tap(hit.x, hit.y, wait=2.0)
    r, pressed, still = None, False, True
    for k in range(FIGHT_LOOKS):
        img = ctx.shot()
        if _formation(ctx.v, img):
            r = _gated_fight(ctx, any_pred)
            break
        attack = mainquest.find_attack(img, ctx.v)
        if attack and mainquest.is_npc_popup(img):  # bang "Phien quan Lv.N": kiem cap / luc chien / du doan thang
            sent = mainquest.npc_engage(ctx, ctx.cfg.get("mainquest", {}), attack)
            r = {"npc_sent": "sent", "npc_none": "error"}.get(sent, "skip")
            break
        p = attack or next((q for q in (ctx.v.find(img, n, th=0.85) for n in ATTACK_BUTTONS) if q), None)
        if p and not pressed:
            ctx.tap(p[0], p[1], wait=2.0)
            pressed = True
            continue
        now = find_rebel(ctx.v, img)
        still = bool(now) and abs(now.x - hit.x) <= guide_tile.NEAR and abs(now.y - hit.y) <= guide_tile.NEAR
        if k + 1 < FIGHT_LOOKS:                     # man doi hinh tai cham: cho du so khung
            time.sleep(0.8)
    if r is None:
        r = "miss" if still and not pressed else "opened"
    log.info("Mo rong lanh tho: phien quan @%d,%d -> %s", hit.x, hit.y, r)
    return r


def try_city_rebel(ctx):
    """Man hien tai co phien quan tren o do trong thanh -> danh -> ket qua fight_rebel; khong co -> None."""
    shot = getattr(ctx, "shot", None)
    if shot is None or getattr(ctx, "v", None) is None:
        return None
    hit = find_rebel(ctx.v, shot(), guide_tile.blocked_by(ctx))
    return fight_rebel(ctx, hit) if hit else None


def clear_after_jump(ctx):
    """Chu du an 27/11: "Nhay" cua nha chinh dan toi phien quan tren o do -> lam nhiem vu mo rong ngay: danh roi nhat
    vat pham. -> True (da danh) | False (co quai nhung khong danh duoc) | None (khong co phien quan)."""
    r = None
    for look in range(REBEL_LOOKS):             # o / cot sang nhap nhay, camera con truot
        r = try_city_rebel(ctx)
        if r is not None:
            break
        if look + 1 < REBEL_LOOKS:
            time.sleep(0.8)
    if r is None:
        return None
    if r not in ("win", "sent", "opened"):
        return False
    after = collect_drops(ctx)
    return not (r == "opened" and after in ("weak", "lose"))


def collect_drops(ctx):
    """Sau khi danh: nhat vat pham theo huong dan cua game (o sang xanh, hom tiep te, o khoa mo, bang thuong) bang
    tutorial.follow. Luu anh logs/inv/ de doi chieu vi chua co khung hinh that cua man sau tran. -> ket qua follow."""
    from bot.modules import tutorial
    if getattr(ctx, "_collecting", False):      # follow -> nang cap -> "Nhay" -> quai tiep: khong long follow vao follow
        return "idle"
    build.inv_capture(ctx, "expand_after_fight")
    ctx._collecting = True
    try:
        r = tutorial.follow(ctx, scfg(ctx.cfg).get("collect_steps", 20))
    finally:
        ctx._collecting = False
    log.info("Mo rong lanh tho: nhat vat pham theo huong dan -> %s", r)
    build.inv_capture(ctx, "expand_after_collect")
    return r


PAN_DX, PAN_DY = 200, 300              # 1 nac camera (nhu build.PAN_RING)


def ring_positions(rings=2):
    """(ham thuan) Vi tri camera (nac) can xem: vong 1 (8 huong quanh nha chinh) roi vong 2 xa gap doi. Chu du an
    02/12 (#2 22:25): phien quan o do nam o goc tuong, chu du an phai keo ~450 px moi toi - vong 1 (200 x 300) khong toi."""
    out = []
    for r in range(1, max(1, rings) + 1):
        out += [(nx * r, ny * r) for nx, ny in build.PAN_RING]
    return out


def pan(ctx, dx, dy):
    """Keo camera dx, dy nac; chia thanh nhieu lan <= 1 nac de diem keo khong ra ngoai man."""
    while dx or dy:
        sx, sy = max(-1, min(1, dx)), max(-1, min(1, dy))
        ctx.dev.swipe(270, 480, 270 + sx * PAN_DX, 480 + sy * PAN_DY, 600)
        dx, dy = dx - sx, dy - sy


# ---- Chu du an 07/12: "mo rong thanh pho thi can di chuyen xung quanh theo vien tuong" ----
# Tuong thanh = khoi xam xanh (H 90-125, S 35-140, V 55-210) chay theo 2 huong isometric (+-27 do). Vong camera co dinh
# (ring_positions) phan lon khung roi vao vung toi / giua thanh -> nay men theo tuong: moi buoc tim doan tuong dai nhat,
# keo diem cuoi doan (theo huong dang di) ve giua man, lap toi khi quay ve cho cu / het so buoc.
WALL_ROI = (90, 170, 380, 620)          # (x, y, w, h) vung tim tuong (tranh HUD trai / phai / duoi)
WALL_ANGLE, WALL_TOL = 27.0, 7.0        # goc tuong (do) va sai so
WALL_MIN_LEN = 130                      # px - doan ngan hon la mai nha / duong
WALL_SAFE = (100, 200, 440, 760)        # diem bat dau keo phai nam trong vung nay (khong cham HUD)
WALL_LEAD = 160                         # px - nhin vuot qua cuoi doan tuong
WALL_STEP_MAX = 320                     # px - moi buoc keo toi da


def wall_mask(img):
    """(ham thuan) Mat na diem mau tuong trong WALL_ROI."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    m = ((H >= 90) & (H <= 125) & (S >= 35) & (S <= 140) & (V >= 55) & (V <= 210)).astype(np.uint8) * 255
    x, y, w, h = WALL_ROI
    keep = np.zeros_like(m)
    keep[y:y + h, x:x + w] = m[y:y + h, x:x + w]
    return cv2.morphologyEx(keep, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


WALL_FIND_LEN = 240     # px - CHUA bam tuong: chi tin doan dai (canh nha chinh xanh ~160-220 px cung lot qua loc mau)


def wall_segments(img, min_len=WALL_MIN_LEN):
    """(ham thuan) Doan tuong [(x1, y1, x2, y2)] (goc +-27 do, dai >= WALL_MIN_LEN), dai nhat truoc; doan gan trung
    (Hough tra nhieu duong song song cung 1 tuong) gop lai."""
    if not isinstance(img, np.ndarray):
        return []
    mask = wall_mask(img)
    lines = cv2.HoughLinesP(mask, 1, np.pi / 180, 60, minLineLength=min_len, maxLineGap=25)
    segs = []
    for x1, y1, x2, y2 in ([] if lines is None else lines.reshape(-1, 4).tolist()):
        a = abs(np.degrees(np.arctan2(y2 - y1, x2 - x1)))
        a = min(a, 180 - a)
        if abs(a - WALL_ANGLE) <= WALL_TOL and _thin_band(mask, (x1, y1, x2, y2)):
            segs.append((x1, y1, x2, y2))
    segs.sort(key=lambda q: -np.hypot(q[2] - q[0], q[3] - q[1]))
    out = []
    for q in segs:
        mx, my = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2
        if all(_line_dist(o, mx, my) > 25 or not _same_dir(o, q) for o in out):
            out.append(q)
    return out


WALL_SIDE = 45          # px vuong goc: tuong la dai hep (~30 px) - mot ben phai la co / suong, khong cung mau


def _thin_band(mask, q, side=WALL_SIDE):
    """(ham thuan) Doan nam tren dai hep: lech vuong goc +-side px, it nhat 1 ben gan nhu khong co diem mau tuong.
    Loai mai nha chinh / nha xanh (khoi rong, ca 2 ben deu cung mau)."""
    ux, uy = _unit(q)
    nx, ny = -uy, ux
    h, w = mask.shape[:2]

    def frac(off):
        hit = tot = 0
        for t in np.linspace(0.1, 0.9, 15):
            x = int(q[0] + (q[2] - q[0]) * t + nx * off)
            y = int(q[1] + (q[3] - q[1]) * t + ny * off)
            if 0 <= x < w and 0 <= y < h:
                tot += 1
                hit += bool(mask[max(0, y - 3):y + 4, max(0, x - 3):x + 4].any())
        return hit / tot if tot else 0.0
    return min(frac(side), frac(-side)) <= 0.25


def _unit(q):
    dx, dy = q[2] - q[0], q[3] - q[1]
    n = float(np.hypot(dx, dy)) or 1.0
    return dx / n, dy / n


def _same_dir(a, b):
    ua, ub = _unit(a), _unit(b)
    return abs(ua[0] * ub[0] + ua[1] * ub[1]) > 0.9


def _line_dist(q, x, y):
    ux, uy = _unit(q)
    return abs((x - q[0]) * uy - (y - q[1]) * ux)


def _clamp(p, box=WALL_SAFE):
    return (int(min(max(p[0], box[0]), box[2])), int(min(max(p[1], box[1]), box[3])))


def wall_step(segs, heading, center=(270, 480)):
    """(ham thuan) Buoc men tuong. segs: doan tuong tren man; heading: huong dang di (ux, uy) | None.
    -> (diem bat dau keo -> keo ve giua man, huong moi) | None (khong thay tuong).
    Uu tien doan cung huong dang di; khong co (goc tuong) -> doan vuong goc, chon dau xa diem vua di qua."""
    if not segs:
        return None
    back = center if heading is None else (center[0] - heading[0] * 200, center[1] - heading[1] * 200)
    best = None
    for q in segs:
        u = _unit(q)
        if heading is not None and abs(u[0] * heading[0] + u[1] * heading[1]) > 0.9:
            if u[0] * heading[0] + u[1] * heading[1] < 0:
                u = (-u[0], -u[1])
            score = 2
        else:
            # vuong goc / chua co huong: di ve dau xa diem vua di qua
            e1, e2 = (q[0], q[1]), (q[2], q[3])
            if np.hypot(e1[0] - back[0], e1[1] - back[1]) > np.hypot(e2[0] - back[0], e2[1] - back[1]):
                u = (-u[0], -u[1])
            score = 1
        if best is None or score > best[0]:
            best = (score, q, u)
    _, q, u = best
    # diem cuoi doan theo huong u, nhin vuot them WALL_LEAD
    e = (q[2], q[3]) if (q[2] - q[0]) * u[0] + (q[3] - q[1]) * u[1] > 0 else (q[0], q[1])
    tx, ty = e[0] + u[0] * WALL_LEAD, e[1] + u[1] * WALL_LEAD
    # moi buoc toi da WALL_STEP_MAX px
    dx, dy = tx - center[0], ty - center[1]
    k = min(1.0, WALL_STEP_MAX / (float(np.hypot(dx, dy)) or 1.0))
    return _clamp((center[0] + dx * k, center[1] + dy * k)), u


def _scan(ctx, img):
    """Phien quan tren o do -> Guide; icon o khoa mo du diem -> (x, y); khong -> None. Kem diem khop de luu anh."""
    foe = find_rebel(ctx.v, img, guide_tile.blocked_by(ctx))
    if foe:
        return foe, None
    b = unlock_score(ctx.v, img)
    if b and b[2] >= UNLOCK_TH:
        return (b[0], b[1]), b
    return None, b


def sweep_wall(ctx, max_steps=28, find_steps=8):
    """Men theo tuong thanh. Chua thay tuong -> di vong camera cu (ring) toi khi thay. -> Guide | (x, y) | None;
    None kem 'lost' (khong bam duoc tuong) de ben goi chuyen sang vong camera cu."""
    img = ctx.settle()
    seen, cam, start, heading, lost = [], (0, 0), None, None, 0
    spots = ring_positions(2)
    pos = (0, 0)
    for step in range(max_steps + find_steps):
        hit, b = _scan(ctx, img)
        if hit:
            return hit, False
        if isinstance(img, np.ndarray):
            seen.append((img, cam, b))
        mv = wall_step(wall_segments(img, WALL_MIN_LEN if heading else WALL_FIND_LEN), heading)
        if mv is None:
            if start is not None:
                lost += 1
                if lost >= 2:
                    break
            if start is None and step < min(find_steps, len(spots)):
                nx, ny = spots[step]                      # chua thay tuong: vong camera cu toi khi thay
                pan(ctx, nx - pos[0], ny - pos[1])
                pos = (nx, ny)
                img = ctx.settle()
                continue
            if start is None:
                break
            # mat tuong giua chung (che boi nha / suong): di tiep theo huong cu
            mv = (_clamp((270 + heading[0] * WALL_STEP_MAX, 480 + heading[1] * WALL_STEP_MAX)), heading)
        else:
            lost = 0
        (tx, ty), heading = mv
        if start is None:
            start = cam
        ctx.dev.swipe(tx, ty, 270, 480, 700)
        cam = (cam[0] + tx - 270, cam[1] + ty - 480)
        img = ctx.settle()
        if step > 6 and np.hypot(cam[0] - start[0], cam[1] - start[1]) < 220:
            log.info("Mo rong thanh pho: men tuong ve lai cho bat dau sau %d buoc", step)
            break
    top = max((x[2] for x in seen if x[2]), key=lambda q: q[2], default=None)
    f = save_sweep(ctx.dev.idx, seen)
    log.info("Mo rong thanh pho: men tuong %d khung (%s), diem khop o khoa cao nhat %s (anh %s)", len(seen),
             "thay tuong" if start is not None else "KHONG thay tuong",
             f"{top[2]:.2f} @{top[0]},{top[1]}" if top else "-", f)
    return None, start is None


def sweep(ctx, ring=True, rings=2):
    """Xem man hien tai, roi luot camera quanh thanh pho (vong 8 huong, roi vong ngoai) toi khi thay phien quan tren
    o do (-> Guide 'rebel') hoac icon o khoa mo (-> (x, y)). Khong thay -> None."""
    img = ctx.settle()
    pos = (0, 0)
    spots = ring_positions(rings) if ring else []
    seen = []
    for step in range(len(spots) + 1):
        foe = find_rebel(ctx.v, img, guide_tile.blocked_by(ctx))
        if foe:
            return foe
        b = unlock_score(ctx.v, img)
        if b and b[2] >= UNLOCK_TH:
            return (b[0], b[1])
        if isinstance(img, np.ndarray):
            seen.append((img, pos, b))
        if step >= len(spots):
            break
        nx, ny = spots[step]
        pan(ctx, nx - pos[0], ny - pos[1])
        pos = (nx, ny)
        img = ctx.settle()
    top = max((x[2] for x in seen if x[2]), key=lambda b: b[2], default=None)
    f = save_sweep(ctx.dev.idx, seen)
    log.info("Mo rong thanh pho: quet %d khung, diem khop o khoa cao nhat %s (anh %s)", len(seen),
             f"{top[2]:.2f} @{top[0]},{top[1]}" if top else "-", f)
    return None


def open_plot(ctx, p):
    """Bam icon o khoa mo -> hop thoai; chi bam nut Den / Nhay / Mo rong / Xay dung (khong gia, khong kim cuong). -> bool."""
    ctx.tap(p[0], p[1], wait=1.8)
    img = ctx.settle()
    d = os.path.join("logs", "inv", "plot_unlock_dialog")
    os.makedirs(d, exist_ok=True)
    cv2.imwrite(os.path.join(d, time.strftime("%Y%m%d-%H%M%S") + f"-i{ctx.dev.idx}.png"), img)
    for b in buttons.with_text(img, ACT_RX, DIALOG_ROI):
        log.info("Mo rong thanh pho: bam '%s' @%d,%d", b.text[:20], b.x, b.y)
        ctx.tap(b.x, b.y, wait=2.0)
        return True
    log.info("Mo rong thanh pho: hop thoai khong co nut an toan (Den / Nhay / Mo rong / Xay dung) - dong, luu anh")
    ctx.back_out(1)
    return False


def follow_guide(ctx):
    """Game dang hien huong dan (chu V / mui ten / dau X danh quai / ban tay nhan qua / chua thuong) -> lam theo bang
    chinh bo quyet dinh cua tan thu, khong xet khoang cach lan quet / cap nha chinh / tri nho. -> 1 neu da lam, 0 neu khong thay."""
    from bot import guide_tile
    from bot.modules import tutorial
    try:
        if tutorial.follow_off(ctx) or not tutorial.follow_everywhere(ctx):
            return 0
        ctx.ensure_city()
        why = tutorial.guide_visible(ctx.v, ctx.shot(), guide_tile.blocked_by(ctx))
        if not why:
            return 0
        from bot.modules import quests as _q
        log.info("Mo rong thanh pho: game dang hien huong dan (%s) -> lam theo", why)
        r = tutorial.follow(ctx, max_steps=tutorial.follow_cap(ctx),
                            no_battle=getattr(ctx, "tutorial_lost", False) or _q._battle_blocked(ctx))
        log.info("Mo rong thanh pho: lam theo huong dan -> %s", r)
        ctx.ensure_city()
        return 1
    except (Exception,) as e:        # noqa: BLE001 - Stop / Stuck la BaseException, di qua
        log.warning("Mo rong thanh pho: loi khi lam theo huong dan: %s", e)
        return 0


def run(ctx):
    c = scfg(ctx.cfg)
    if not c["enabled"]:
        return 0
    m, idx, now = getattr(ctx, "mem", None), ctx.dev.idx, time.time()
    n_guide = follow_guide(ctx)         # 10/12: mo rong lanh tho = lam theo huong dan nhu tan thu - thay dau hieu thi lam luon
    if n_guide:
        if m:
            m.set_fact(idx, "expand_last", now)
            m.set_fact(idx, "expand_pending", None)
        return n_guide
    from bot.modules.gather import hq_level
    hq, cap = hq_level(ctx), ctx.cfg.get("build", {}).get("hq_max_level", 30)
    if hq_done(hq, cap):
        log.info("Mo rong thanh pho: nha chinh cap %s = toi da %s - game khong con mo rong lanh tho, bo qua", hq, cap)
        return 0
    last = m.fact(idx, "expand_last") if m else None
    pend = m.fact(idx, "expand_pending") if m else None
    go, why = due(last, pend, now, c["min_interval_min"])
    if not go:
        log.info("Mo rong thanh pho: bo qua (%s)", why)
        return 0
    ctx.ensure_city()
    log.info("Mo rong thanh pho: %s", why)
    p, no_wall = (sweep_wall(ctx, int(c.get("wall_steps", 28))) if c.get("follow_wall", True) else (None, True))
    if p is None and no_wall:              # khong bam duoc tuong -> vong camera cu
        ctx.ensure_city()
        p = sweep(ctx, c["ring"], int(c.get("rings", 2)))
    if m:
        m.set_fact(idx, "expand_last", now)
    if not p:
        log.info("Mo rong thanh pho: khong thay icon o khoa mo tren vien thanh pho")
        ctx.back_out()
        ctx.ensure_city()
        return 0
    if isinstance(p, guide_tile.Guide):          # P13m: phien quan tren o do
        r = fight_rebel(ctx, p)
        if r == "opened":
            from bot.modules import tutorial
            tutorial.follow(ctx, 20)
        if r in ("win", "sent"):
            collect_drops(ctx)
        n = 1 if r in ("win", "sent", "opened") else 0
    else:
        log.info("Mo rong thanh pho: thay icon o khoa mo @%d,%d", p[0], p[1])
        n = 1 if open_plot(ctx, p) else 0
    ctx.back_out()
    ctx.ensure_city()
    return n
