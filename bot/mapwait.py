"""Cho BAN DO TAI XONG sau khi nhay toi muc tieu (Tim kiem mo / Co giap / phien quan, "Di" cua Tinh bao, thanh nhiem vu) -
chu du an 18/12/2026: "tim kiem bat cu gi cung phai cho load". Cho co dinh khong du: `_after_tap` tra ve ngay khi man vua
doi, luc do co the (1) camera con o cho cu (#1 21:43) hoac (2) camera da toi, mui ten xanh da hien nhung VAT chua ve ra
(#9 21:52, #3 22:05: anh logs/inv/rebels_miss) -> cham trung o dat trong.
Tai xong = co dau hieu da toi noi (mui ten xanh / ghim giua man) VA co vat ngay duoi, o 2 khung lien tiep."""
import logging
import time

import cv2

from bot import intel_rules, map_menu, screens, tapguard, world_target

log = logging.getLogger("bot")

CENTER = (270, 452)          # game dat muc tieu tim kiem o day
NEAR = 45                    # vat lech tam toi da (do 18 anh that 16-18/12: |dx| <= 34, |dy| <= 45)
ARROW_DX, ARROW_Y = 40, (300, 440)
MIN_S = 0.8                  # khung dau co the con la cho CU (mui ten cua lan tim truoc)
NO_SIGN_S = 3.0              # ban do dung yen ma khong co dau hieu nao -> khong cho het tran


def arrival(img, v):
    """(ham thuan) Dau hieu camera da toi muc tieu -> (x, y) chan mui ten xanh / ghim | None."""
    a = world_target.find_green_chevron(img)
    if a and abs(a[0] - CENTER[0]) <= ARROW_DX and ARROW_Y[0] <= a[1] <= ARROW_Y[1]:
        return a
    m = v.find(img, "intel/marker_fight", th=intel_rules.MARKER_TH, roi=intel_rules.MARKER_ROI)
    return (int(m[0]), int(m[1])) if m else None


def loaded(img, v, at):
    """(ham thuan) Co vat (nhan ten / khoi khac nen co) ngay tam man, duoi dau hieu `at`?"""
    for t in world_target._labels(img, v, at) + world_target.objects(img, at):
        if abs(t.x - CENTER[0]) <= NEAR and abs(t.y - CENTER[1]) <= NEAR:
            return True
    return False


STAY_TPL, STAY_ROI, STAY_TH = (200, 500, 200, 180), (160, 460, 280, 260), 0.7


def camera_stayed(before, after):
    """(ham thuan) Ban do van dung o cho cu (lech toi da ~40 px)? Do 34 cap anh rebels_miss 23-25/12: cung cho >= 0,70
    (ke ca khac gio, dang nhay do), khac cho <= 0,30."""
    if before is None or after is None or before.shape != after.shape:
        return False
    x, y, w, h = STAY_TPL
    rx, ry, rw, rh = STAY_ROI
    if before.shape[0] < ry + rh or before.shape[1] < rx + rw:
        return False
    a, b = (cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in (before, after))
    t = a[y:y + h, x:x + w]
    if t.std() < 3:
        return False
    return float(cv2.matchTemplate(b[ry:ry + rh, rx:rx + rw], t, cv2.TM_CCOEFF_NORMED).max()) >= STAY_TH


def _cfg(ctx):
    return (getattr(ctx, "cfg", None) or {}).get("map_wait") or {}


def wait(ctx, done=None, timeout=None):
    """Cho ban do tai xong. `done(img)` dung -> thoi cho ngay (bang da mo, thong bao 'khong tim thay'...).
    Khong phai ban do the gioi (thanh pho, bang) -> cho man dung yen. -> khung cuoi. Het gio -> van tra khung cuoi (noi
    goi cham nhu cu)."""
    # 23/12 chay that #1: cham nham o dat trong GIUA MAN luc danh phan quan -> (270,452) bi cam ca luot ghe, ma ghim
    # Tinh bao nao game cung dua vao giua man -> bo sot het. Camera sap o cho MOI -> lenh cam toa do cu het nghia
    tapguard.of(ctx).forget(map_menu.SCOPE)
    c = _cfg(ctx)
    cap = timeout if timeout is not None else float(c.get("timeout_s", 6))
    if not c.get("enabled", True) or cap <= 0:
        return ctx.shot()
    t0, prev, ok = time.time(), None, 0
    while True:
        img = ctx.shot()
        spent = time.time() - t0
        if done and done(img):
            return img
        still = prev is not None and screens.same(prev, img)
        if ctx.v.find(img, "common/btn_to_city"):
            at = arrival(img, ctx.v)
            ok = ok + 1 if at and loaded(img, ctx.v, at) else 0
            if ok >= 2 and spent >= MIN_S:
                if spent > 2:
                    log.info("Ban do: cho %.1f s moi tai xong muc tieu", spent)
                return img
            if at is None and still and spent >= NO_SIGN_S:
                return img
        else:
            ok = 0
            if still and spent >= MIN_S:
                return img
        if spent >= cap:
            log.info("Ban do: cho %.1f s van chua thay muc tieu giua man", spent)
            return img
        prev = img
        time.sleep(0.4)


def wait_popup(ctx, names, timeout=2.0, th=None):
    """Sau khi cham muc tieu: bang hien tre -> cho toi khi thay 1 anh mau trong `names`; menu ban do vua bi dong (cham trung
    o dat trong / can cu) -> thoi cho. -> (ten, vi tri) | None."""
    menus = getattr(ctx, "_menu_closed", 0)
    kw = {} if th is None else {"th": th}
    t_end = time.time() + (timeout if _cfg(ctx).get("enabled", True) else 0)
    while True:
        img = ctx.shot()
        for n in names:
            p = ctx.v.find(img, n, **kw)
            if p:
                return n, p
        if getattr(ctx, "_menu_closed", 0) != menus or time.time() >= t_end:
            return None
        time.sleep(0.3)
