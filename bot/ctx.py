"""Ngu canh cho moi tai khoan: chup man hinh, tim & cham anh mau, dieu huong chung."""
import functools, os, re, time, random, logging, threading
import cv2, numpy as np

from bot import map_menu, pay_popup, perf, resources, tessapi, unlock_popup

log = logging.getLogger("aow")
MENU_WATCH = 3          # P13l: so khung chup sau 1 lan cham duoc kiem menu can cu nguoi choi / o dat trong


class UnderAttack(BaseException):
    """Chu du an 04/12 (#3 bi danh, bot phan ung nhu rua): bi tan cong chi co vai giay -> moi khung Ctx.shot() deu kiem
    mep nhay do + icon radar; thay giua buoc thi ngat buoc ngay (BaseException: module khong nuot), runner bat khien."""


class Stuck(BaseException):
    """Watchdog: man hinh dung yen qua lau / buoc chay qua gio. Ke thua BaseException de cac
    'except Exception' trong module khong nuot mat; runner bat rieng va khoi dong lai game."""


class Yielded(BaseException):
    """Chu du an 28/12: bam "Them tai khoan" tren web -> luot dang chay tren may do ngat NGAY (moi khung Ctx.shot() deu
    kiem), khong cho xong buoc. BaseException: 'except Exception' trong module khong nuot."""


def no_break(fn):
    """Ham dang tieu kim cuong / bat khien (ctx la tham so dau): lam cho xong roi moi nhuong may."""
    @functools.wraps(fn)
    def run(ctx, *a, **kw):
        if not isinstance(ctx, Ctx):
            return fn(ctx, *a, **kw)
        n = ctx.hold_break
        ctx.hold_break = n + 1
        try:
            return fn(ctx, *a, **kw)
        finally:
            ctx.hold_break = n
    return run


OUTSIDE = (12, 480)     # P12-6: diem ngoai popup (mep trai giua man, popup thuong cach mep >= 25 px)
GUIDE_UNSTICK_MAX = 3   # P15: so cu cham theo huong dan toi da de go bang ket trong 1 lan goto
BACK_CONFIRM_S = 0.5    # 2 khung "khong o thanh pho" cach nhau it nhat ngan nay truoc khi bam Back (ban do dang truot)
POPUP_QUIET_S = 1.5     # P13f-3: dang cho popup ke tiep ma thanh pho / ban do hien lien tuc ngan nay -> khong cho nua


def popup_escape(scr, pstale):
    """Ham thuan P12-6: popup / bang khong doi sau pstale lan thao tac lien tiep -> None (lam binh thuong: cham X) |
    'back' (sau 3 lan X khong dong) | 'outside' (Back cung khong dong: lan 4, 6, ... xen ke Back / cham ngoai)."""
    if scr not in ("popup", "panel") or pstale < 3:
        return None
    return "back" if pstale % 2 else "outside"


class Ctx:
    def __init__(self, dev, vision, cfg):
        self.dev, self.v, self.cfg = dev, vision, cfg
        self.W = cfg["screen"]["width"]
        self.H = cfg["screen"]["height"]
        self._img = None
        # he so thoi gian cho sau moi lan cham (chu du an 2026-11-20: "thao tac con cham") - config speed.wait_scale
        self.wait_scale = float((cfg.get("speed") or {}).get("wait_scale", 1.0))
        self.debug_shots = []      # anh save_debug trong luot (runner dem de biet buoc co 'canh bao')
        self.nav = []              # nhat ky goto(): (man, hanh dong, man co doi) - runner ghi vao tri nho
        self.step = None
        # giai doan E: kinh nghiem cham (bot/learn.py). _pend = lan cham dang cho ket qua (do o lan chup ke tiep)
        self._pend, self._exp, self._img_t, self._probe = None, [], 0.0, None
        # C1 (docs/strategy/ml-chinh-xac.md): su kien muc tieu + so lan cham THAT trong lan chay buoc hien tai
        self._goals, self.step_taps = {}, 0
        self._c4_used = 0                # C4: so lan tu sua sai trong lan chay buoc hien tai
        # watchdog: mac dinh TAT (cong cu tools/* dung Ctx truc tiep); runner bat theo config 'watchdog'
        self.wd_enabled = False
        # 04/12: canh gac tan cong tren moi khung chup (runner bat bang arm_attack_watch; cong cu tools/* tat)
        self.attack_watch, self._atk_owner, self._atk_quiet = False, None, 0.0
        self.attack_seen, self.defending, self.step_live = 0.0, False, False
        wd = cfg.get("watchdog", {})
        self.wd_still = wd.get("still_min", 5) * 60
        self.wd_diff = wd.get("diff_th", 2.0)
        self.wd_reset()

    # ---------- watchdog ----------
    def wd_reset(self, step_limit=None):
        """Bat dau dem lai (dau moi buoc / sau khi khoi dong lai game). step_limit: giay toi da cho buoc."""
        self._wd_t = self._wd_changed = time.time()
        self._wd_thumb = None
        self.step_limit = step_limit

    def _watch(self, img):
        """So anh thu nho voi anh moc gan nhat: lech trung binh >= diff_th coi nhu man hinh da doi."""
        now = time.time()
        g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (54, 96), interpolation=cv2.INTER_AREA).astype(np.int16)
        if self._wd_thumb is None or float(np.abs(g - self._wd_thumb).mean()) >= self.wd_diff:
            self._wd_thumb, self._wd_changed = g, now
        if now - self._wd_changed > self.wd_still:
            raise Stuck(f"man hinh dung yen {(now - self._wd_changed) / 60:.1f} phut")
        if self.step_limit and now - self._wd_t > self.step_limit:
            raise Stuck(f"buoc chay qua {self.step_limit / 60:.0f} phut")

    # ---------- co ban ----------
    def shot(self):
        from bot import steer
        self.check_yield()
        if (self.cfg.get("battle") or {}).get("pause_others", False):   # 09/12: mac dinh KHONG dung may kia (truoc: cho toi 150 s)
            steer.wait_battle()   # may kia dang lai quan -> nhuong CPU
        # Tang toc (04/12): 'if find(a) or find(b)' / tap_tpl ngay sau find chup lai 0,4 s du CHUA co thao tac nao ->
        # khung vua chup (< speed.reuse_frame_s, cung act_seq, khong co cham dang cho ket qua) dung lai.
        reuse = float((self.cfg.get("speed") or {}).get("reuse_frame_s", 0.1))
        if (reuse > 0 and self._img is not None and not self._pend and time.time() - self._img_t < reuse
                and getattr(self, "_img_seq", None) == getattr(self.dev, "act_seq", None)):
            self.frames_reused = getattr(self, "frames_reused", 0) + 1
            return self._img
        self._img = self.dev.screencap()
        self._img_t = time.time()
        self._img_seq = getattr(self.dev, "act_seq", None)
        try:
            from bot.eyes import EYES
            EYES.bind(getattr(self.dev, "idx", None), self._img)     # giai doan D: quan sat 'bot thay gi'
        except Exception:
            pass
        if self._pend:
            self._exp_end(self._img)
        if self.attack_watch and not self.defending and self._img_t >= self._atk_quiet:
            self._check_attack(self._img)
        if self.wd_enabled:
            self._watch(self._img)
        if self._menu_watch > 0:        # P13l (t104u): cham vua mo menu can cu / dat trong -> dong NGAY
            self._menu_watch -= 1
            if map_menu.dismiss_if_open(self, self._img) or pay_popup.dismiss(self, self._img):   # 27/12: bang nap tien
                return self._img
        return self._img

    give_way, _give_owner, hold_break, defending = None, None, 0, False     # 28/12: nhuong may (watch_yield)

    def watch_yield(self, why):
        """why() -> ly do phai nhuong may ngay | None. Chi ngat LUONG goi ham nay (luong nen dung ctx khong bi ngat)."""
        self.give_way, self._give_owner = why, threading.get_ident()

    def must_yield(self):
        """Ly do phai nhuong may ngay | None (dang bat khien / dang mua thi de lam xong)."""
        if self.give_way is None or self.defending or self.hold_break:
            return None
        return self.give_way()

    def check_yield(self):
        if self.give_way is not None and threading.get_ident() == self._give_owner:
            why = self.must_yield()
            if why:
                raise Yielded(why)

    def arm_attack_watch(self, on=True):
        """Bat canh gac tan cong cho LUONG hien tai (luong lai quan / luong nen chup bang ctx khong bi ngat)."""
        self.attack_watch = bool(on)
        self._atk_owner = threading.get_ident() if on else None

    def attack_quiet(self, sec):
        """Sau khi da xu ly phong thu: mep van nhay mot luc -> khong ngat buoc lai trong sec giay."""
        self._atk_quiet = time.time() + sec
        self.attack_seen = 0.0

    def _check_attack(self, img):
        from bot.modules import defense
        try:
            hit = defense.quick_attack(img)
        except Exception:   # kiem phu, khong duoc lam hong lan chup
            return
        if not hit:
            return
        self.attack_seen = time.time()
        if self.step_live and threading.get_ident() == self._atk_owner:
            raise UnderAttack(f"vien nhay do + icon tan cong @{hit[0]},{hit[1]} ({hit[2]:.2f}) giua buoc {self.step}")

    def recent_frame(self, max_age=1.0):
        """P13f-3: khung vua chup (<= max_age giay, bot khong cham / vuot / Back gi tu luc do) -> dung lai, khong chup
        them (~0,3 s/lan chup); nguoc lai None."""
        seq = getattr(self.dev, "act_seq", None)
        if self._img is None or seq is None or getattr(self, "_img_seq", None) != seq:
            return None
        return self._img if time.time() - self._img_t <= max_age else None

    def wait_change(self, before, cap, step=0.15):
        """P13f-3: thay cho ngu co dinh sau thao tac chuyen man - chup toi khi man DA DOI (khac `before`) va DUNG YEN
        (2 khung lien tiep giong nhau), toi da `cap` giay -> khung cuoi (cung la self._img) | None neu chup loi."""
        from bot import screens
        seq = getattr(self.dev, "act_seq", None)
        t0, prev = time.time(), None
        time.sleep(min(step, cap))
        while True:
            try:
                img = self.dev.screencap(tries=1)
            except Exception as e:                      # noqa: BLE001 - chup loi: cho het tran, lan shot() sau xu ly
                log.debug("wait_change: %s", e)
                time.sleep(max(0.0, cap - (time.time() - t0)))
                return None
            if prev is not None and screens.same(prev, img) and (before is None or not screens.same(before, img)):
                break
            if time.time() - t0 >= cap:
                break
            prev = img
        self._img, self._img_t, self._img_seq = img, time.time(), seq
        return img

    def find(self, name, fresh=True, **kw):
        img = self.shot() if fresh or self._img is None else self._img
        return self.v.find(img, name, **kw)

    def tap_tpl(self, name, wait=1.2, fresh=True, dy=0, **kw):
        p = self.find(name, fresh=fresh, **kw)
        if not p and fresh and getattr(self.v, "near_miss", False) is True:
            img = self._look_again()
            if img is not None:
                p = self.v.find(img, name, **kw)
                self._note_retry(p)
        if not p or self.blocked_tap(p[0], p[1] + dy):
            return False
        if self.ml_skip(p[0], p[1] + dy, name, p[2]):
            return True                  # ML doan cham vo ich: coi nhu da cham (ket qua y het), khong gui
        log.debug("tap %s @%d,%d (%.2f)", name, p[0], p[1], p[2])
        self._exp_begin("tpl", p[0], p[1] + dy, name, p[2])
        self.dev.tap(p[0], p[1] + dy)
        self._tapped(p[0], p[1] + dy)
        self._after_tap(wait * self.wait_scale)
        self._self_correct(wait)
        return True

    def _look_again(self):
        """Giai doan A: anh mau 'gan khop' thuong do man dang chuyen (bang mo dan, camera truot) -> cho mot nhip,
        chup lai; man DA khac moi tra ve (man dung yen thi tim lai cung vay). speed.retry_near=false de tat."""
        sp = self.cfg.get("speed") or {}
        prev = self._img
        if not sp.get("retry_near", True) or prev is None:
            return None
        from bot import screens
        time.sleep(float(sp.get("retry_near_s", 0.35)))
        img = self.shot()
        return None if img is prev or screens.same(prev, img, 0.8) else img

    def _note_retry(self, found):
        try:
            from bot.eyes import EYES
            EYES.note_retry(found)
        except Exception:
            pass

    def _note_game_msg(self, p, before, after):
        """Giai doan A: cu cham chi lam hien thong bao noi -> doc va ghi lai (khong doi hanh vi cua buoc)."""
        try:
            from bot import game_msg
            if p.get("kind") == "human" or not game_msg.appeared(before, after):
                return
            reason, text = game_msg.read(after)
            if reason is None and not game_msg.useful(text):
                return
            from bot.eyes import EYES
            why = reason.value if reason is not None else None
            if why == "locked":
                self.note_locked(p.get("x"), p.get("y"), before)
                self._note_pass_screen(text, before)
            EYES.note_msg(p.get("inst"), p.get("step"), why, " ".join(text.split()))
            log.info("Game bao (%s%s): %r", p.get("step"), f", {why}" if why else "", " ".join(text.split())[:80])
        except Exception as e:
            log.debug("doc thong bao game: %s", e)

    # ----- "Chua mo khoa ..." (chu du an 09/12): nut do khong dung duoc -> khong bam lai trong luot ghe -----
    @staticmethod
    def _lock_look(img, x, y):
        """Dau hieu nhan lai dung nut: dau man (tieu de / hang tab) + vung quanh nut."""
        return img[:200].copy(), img[max(0, y - 40):y + 40, max(0, x - 70):x + 70].copy()

    def note_locked(self, x, y, before):
        """Cu cham (x, y) tren man `before` chi nhan duoc thong bao "Chua mo khoa"."""
        if x is None or y is None or before is None:
            return
        if getattr(self, "locked", None) is None:
            self.locked = []
        self.locked.append((int(x), int(y), self._lock_look(before, int(x), int(y))))
        log.info("Chua mo khoa: khong bam lai @%d,%d trong luot ghe nay (buoc %s)", x, y, getattr(self, "step", None))

    def _note_pass_screen(self, text, before):
        """Chu du an 13/12: "Chua mo khoa the thong hanh" = tab The thong hanh tra bang $ (khong dung duoc) -> nho DAU man
        (tieu de + hang tab) de khong bam them hang nao tren man nay trong luot ghe (truoc day thu 5 hang x 6 s)."""
        try:
            from bot import vnames
            if "thonghanh" not in vnames.fold(text):
                return
            if getattr(self, "pass_heads", None) is None:
                self.pass_heads = []
            self.pass_heads.append(self._lock_look(before, 0, 0)[0])
            log.info("The thong hanh (tra phi): khong bam them tren man nay trong luot ghe (buoc %s)", getattr(self, "step", None))
        except Exception as e:
            log.debug("note_pass_screen: %s", e)

    def is_locked(self, x, y, img=None):
        """Cho nay da bao "Chua mo khoa" va man hien tai van la nut do? (man khac cung toa do thi van bam)."""
        img = img if img is not None else getattr(self, "_img", None)
        if img is None:
            return False
        from bot import screens
        if y >= 200 and getattr(self, "pass_heads", None):          # man The thong hanh: chi cho cham hang tab / thoat (y < 200)
            h = img[:200]
            if any(h.shape == ph.shape and screens.same(ph, h, 6) for ph in self.pass_heads):
                return True
        for lx, ly, (head, patch) in getattr(self, "locked", None) or ():
            if abs(x - lx) <= 12 and abs(y - ly) <= 12:
                h, p = self._lock_look(img, lx, ly)
                if h.shape == head.shape and p.shape == patch.shape and screens.same(head, h, 6) and screens.same(patch, p, 6):
                    return True
        return False

    def tap_first(self, names, wait=1.2, img=None, **kw):
        given = img is not None
        img = img if given else self.shot()
        names = list(names)
        n, p, near = None, None, False
        for tries in (0, 1):
            for c in names:
                p = self.v.find(img, c, **kw)
                if p:
                    n = c
                    break
                near = near or getattr(self.v, "near_miss", False) is True
            if tries:
                self._note_retry(p)
            if p or tries or given or not near:
                break
            img = self._look_again()
            if img is None:
                break
        if not p:
            return None
        if self.blocked_tap(p[0], p[1], img):
            return None
        if self.ml_skip(p[0], p[1], n, p[2], img):
            return n
        self._exp_begin("first", p[0], p[1], n, p[2])
        self.dev.tap(p[0], p[1])
        self._tapped(p[0], p[1])
        self._after_tap(wait * self.wait_scale)
        self._self_correct(wait)
        return n

    def wait_for(self, name, timeout=6.0, interval=0.6, **kw):
        t0 = time.time()
        while time.time() - t0 < timeout:
            p = self.find(name, **kw)
            if p:
                return p
            time.sleep(interval)
        return None

    def settle(self, max_s=3.0, interval=0.25, th=1.5):
        """S1: chup toi khi 2 khung lien tiep gan nhu giong nhau (camera ngung truot, bang mo xong) hoac het
        max_s -> anh on dinh (cung la self._img). Vi sao: sau 'Den' game truot camera toi cong trinh; kiem tra
        sau mot khoang cho co dinh thay man dang chay -> tra 'none' du nut Tang cap hien ngay sau do."""
        from bot import screens
        t0 = time.time()
        prev = self.shot()
        while time.time() - t0 < max_s:
            time.sleep(interval)
            img = self.shot()
            if screens.same(prev, img, th):
                return img
            prev = img
        return prev

    human_pause = None   # P9-1: bot.hang.HumanPause (runner gan khi bat HumanWatch)

    def human_gate(self, why=""):
        """P9-1: chu du an dang cham tay lien tiep -> cho tay yen roi moi cham (khong giam len thao tac cua chu)."""
        hp = self.human_pause
        if hp is None:
            return 0.0
        waited = hp.wait(why or f"o buoc {self.step}", check=getattr(self, "check_yield", None))
        if waited:
            self.wd_reset(self.step_limit)   # thoi gian cho chu khong tinh vao watchdog cua buoc
            self._img = None
        return waited

    def unlock_guard(self, x, y, img=None):
        """P13k: (x, y) roi vao nut "Den" cua popup "Mo khoa Binh chung nay" (vd mau intel/btn_go khop nut do 0,92)
        -> KHONG bam; dong popup bang "Xac nhan". -> True neu da chan lan cham nay."""
        if not unlock_popup.in_go_zone(x, y):
            return False
        img = img if img is not None else getattr(self, "_img", None)
        if img is None or unlock_popup.find(img, self.v) is None:
            return False
        log.warning("Chan cham @%d,%d: nut 'Den' cua popup mo khoa binh chung (buoc %s)", x, y,
                    getattr(self, "step", None))
        unlock_popup.dismiss(self)
        return True

    _menu_watch = 0         # P13l: con bao nhieu khung can kiem menu ban do (map_menu)

    def blocked_tap(self, x, y, img=None):
        """MOI lan cham cua Ctx di qua day -> True = KHONG cham:
          - nut "Den" cua popup mo khoa binh chung (P13k);
          - menu can cu nguoi choi / o dat trong dang mo (P13l: khong bao gio bam nut tren do; menu duoc dong ngay);
          - bang nap tien that (27/12, pay_popup: chi bam X);
          - nut kim cuong cua popup "Thieu tai nguyen" / man "Bo sung tai nguyen" (P13l)."""
        if self.unlock_guard(x, y, img) or self.is_locked(x, y, img):
            return True
        img = img if img is not None else getattr(self, "_img", None)
        if img is None:
            return False
        if map_menu.dismiss_if_open(self, img):
            return True
        pay = pay_popup.find(img, self.v)
        if pay:
            log.warning("Chan cham @%d,%d: bang nap tien dang mo", x, y)
            pay_popup.dismiss(self, img)
            return True
        if resources.forbidden(img, self.v, x, y):
            log.warning("Chan cham @%d,%d: nut kim cuong khi thieu tai nguyen (buoc %s)", x, y,
                        getattr(self, "step", None))
            return True
        return False

    _ml_logged = {}         # J1: (ai cham, o luoi) -> lan log gan nhat (log 1 lan/gio)

    def ml_skip(self, x, y, tpl=None, score=None, img=None):
        """J1 + M1-1/2: bo hoc doan lan cham nay KHONG co tac dung (cho chet / anh vung cham + diem khop giong cac lan
        truot truoc) -> KHONG gui cham, tra True; ben goi coi nhu da cham (ket qua du doan y het: man khong doi).
        Ghi exp kind='ml_skip', outcome = ly do (dead / crop / score) de dem tren web. Loi -> cham binh thuong."""
        try:
            L = self.learner
            if L is None:
                return False
            why = self._caller()
            if img is None:
                img = self._img if self._img is not None and time.time() - getattr(self, "_img_t", 0) < 5 else None
            from bot import learn
            h = None
            if img is not None:
                c = learn.box(img, x, y, 48)
                h = learn.dhash(c) if c.size else None
            r = L.noop_gate(tpl, why, x, y, h, score)
            if not r:
                return False
            act, reason = r
            if not (self.cfg.get("learn") or {}).get("block_taps", False):
                # chu du an 2026-11-29: "ML la de thao tac chinh xac va dung hon, chu khong phai chan" -> KHONG BAO GIO bo
                # cham; chi ghi debug 'le ra da chan' de do (432 lan chan / 3 ngay, phan lon sai: tab Lien minh, nut doi
                # hinh, tuong, tab bang Qua)
                log.debug("ML (khong chan): le ra bo %s @%d,%d (%s, buoc %s)", tpl or why, x, y, reason, self.step)
                return False
            if act == "probe":
                log.debug("ML: cham thu (%s) %s @%d,%d (buoc %s)", reason, tpl or why, x, y, self.step)
                return False
            k = (tpl or why, reason, int(x) // learn.GRID, int(y) // learn.GRID)
            if time.time() - self._ml_logged.get(k, 0) > 3600:
                self._ml_logged[k] = time.time()
                ok, n = L.spot(tpl or why, x, y)
                log.info("ML bo qua cham vo ich (%s) %s @%d,%d (an %d/%d, buoc %s)", reason, tpl or why, x, y, ok, n,
                         self.step)
            self._exp.append({"visit": getattr(self, "visit", None), "inst": self.dev.idx, "step": self.step,
                              "at": time.time(), "kind": "ml_skip", "tpl": tpl, "why": why,
                              "x": int(x), "y": int(y), "crop": h, "score": None if score is None else round(float(score), 3),
                              "outcome": reason})
            return True
        except Exception as e:
            log.debug("ml_skip: %s", e)
            return False

    def _tapped(self, x, y):
        self._last_tap = (int(x), int(y), time.time())
        self._menu_watch = MENU_WATCH

    def tap(self, x, y, wait=1.0, tpl=None):
        seen = getattr(self, "_img", None)     # khung ben goi dua vao de quyet dinh cham
        self.human_gate()
        from bot.device import clamp_xy
        x, y = clamp_xy(x, y, "ctx.tap")   # P13c: 1 cho chac, truoc ca nhat ky hoc
        if self.blocked_tap(x, y, seen) or self.ml_skip(x, y, tpl):
            return
        self._exp_begin("tap", x, y, tpl)
        self.dev.tap(x, y)
        self._tapped(x, y)
        self._after_tap(wait * self.wait_scale)
        self._self_correct(wait)

    def _after_tap(self, wait_s):
        """H1: cho sau khi cham. Da hoc thoi gian game phan ung cua thao tac nay -> cho p80 + 0,35 s (khong vuot
        wait_s). Chua du mau (hoac 15 % lan de do lai) -> chup lien tuc toi khi man doi, ghi thoi gian phan ung."""
        p = self._pend
        L = self.learner
        if not p or not L or not (self.cfg.get("learn") or {}).get("adaptive_wait", True) or wait_s < 0.5:
            time.sleep(wait_s)
            return
        key = f"{p.get('why')}|{p.get('tpl')}"
        w = L.react_wait(key, wait_s)
        before = p.get("_before")
        if w is not None and (random.random() > 0.15 or before is None):
            time.sleep(w)
            return
        if before is None:
            time.sleep(wait_s)
            return
        from bot import screens
        t0 = time.time()
        time.sleep(0.15)
        while time.time() - t0 < wait_s:
            try:
                img = self.dev.screencap(tries=1)
            except Exception:
                break
            if not screens.same(before, img):
                r = time.time() - t0
                L.add_react(key, r)
                p["react"] = round(r, 2)
                time.sleep(0.25)                       # cho hoat anh mo bang on dinh
                return
        L.add_react(key, wait_s)
        p["react"] = round(wait_s, 2)

    # ---------- giai doan E: kinh nghiem ----------
    @property
    def learner(self):
        m = getattr(self, "mem", None)
        if m is None or not (self.cfg.get("learn") or {}).get("enabled", True):
            return None
        from bot import learn
        return learn.get(m, self.cfg)

    @staticmethod
    def _caller():
        """Ham goi thao tac (bo qua cac ham cua Ctx) -> 'module.ham' de biet ai cham."""
        import sys
        f = sys._getframe(2)
        while f and f.f_code.co_filename.endswith("ctx.py"):
            f = f.f_back
        if not f:
            return None
        return f"{os.path.splitext(os.path.basename(f.f_code.co_filename))[0]}.{f.f_code.co_name}"

    def _check_tap_mode(self, p):
        """Luoi an toan cham kieu ghi su kien (device.tap_mode 'event'): 6 cu cham NUT (ảnh mau) dau tien deu khong lam
        man doi -> game khong nhan -> quay ve 'input tap' cho may nay. 1 cu an la du tin."""
        d = self.dev
        if getattr(d, "tap_mode", None) != "event" or getattr(d, "tap_ok", False) or p.get("kind") not in ("tpl", "first"):
            return
        if p.get("outcome") != "none":
            d.tap_ok = True
            return
        d.tap_miss = getattr(d, "tap_miss", 0) + 1
        if d.tap_miss >= 6:
            d.use_input_taps("6 cu cham nut dau tien deu khong an")

    # ---------- C4: tu sua sai trong buoc ----------
    def _self_correct(self, wait=1.0):
        """C4 (chu du an "Lam tiep C4" 03/12): cu cham vua roi co mau muc tieu C3 DAT tu kiem va diem goi y lech that ->
        chup lai; man KHONG doi -> (1) cho them learn.correct_wait_s roi kiem lai, (2) cham diem goi y (qua chot an toan
        blocked_tap; nut nguy hiem / kim cuong khong bao gio). Toi da learn.correct_max lan sua / lan chay buoc.
        Khong bao gio cham lai y het diem cu. Loi -> bo qua (khong lam hong buoc)."""
        try:
            p, L = self._pend, self.learner
            lc = self.cfg.get("learn") or {}
            if not p or not L or not lc.get("self_correct", True) or p.get("kind") in ("human", "back", "c4"):
                return
            key = p.get("tpl") or p.get("why")
            from bot import buttons, learn
            plan = learn.correct_plan(L.targets().get(key), p.get("sx"), p.get("sy"), p.get("sconf"), p.get("x"),
                                      p.get("y"), lc)
            cap = int(lc.get("correct_max", 3))
            if not plan or getattr(self, "_c4_used", 0) >= cap or buttons.is_danger(str(key)):
                return
            before = p.get("_before")
            img = self.shot()                              # dong lan cham -> p['outcome']
            if before is None or p.get("outcome") != "none":
                return
            from bot import screens
            for alt in plan:
                if self._c4_used >= cap:
                    return
                self._c4_used += 1
                if alt == "wait":
                    time.sleep(float(lc.get("correct_wait_s", 1.0)))
                    img = self.shot()
                    if not screens.same(before, img):
                        log.info("C4: %s - man doi sau khi cho them (game cham)", key)
                        self._exp.append({"visit": getattr(self, "visit", None), "inst": self.dev.idx, "step": self.step,
                                          "at": time.time(), "kind": "c4wait", "tpl": key, "outcome": "changed"})
                        return
                    continue
                sx, sy = p["sx"], p["sy"]
                if self.blocked_tap(sx, sy, img):
                    return
                log.info("C4: %s @%d,%d khong an -> cham diem goi y @%d,%d (diem khop %.2f)", key, p["x"], p["y"],
                         sx, sy, p["sconf"])
                self._exp_begin("c4", sx, sy, key)
                self.dev.tap(sx, sy)
                self._tapped(sx, sy)
                self._after_tap(wait * self.wait_scale)
                q = self._pend
                self.shot()
                if q is not None and q.get("outcome") not in (None, "none"):
                    log.info("C4: %s - diem goi y AN", key)
                    return
        except Exception as e:
            log.debug("self_correct: %s", e)

    # ---------- C1: muc tieu buoc ----------
    def goal(self, kind, n=1):
        """Module bao 1 su kien muc tieu cua buoc (reward, dot, build, march, research, train, shield, hero - aowbot.domain.stepgoal). Khong bao gio nem loi."""
        try:
            if n:
                self._goals[kind] = self._goals.get(kind, 0) + int(n)
        except Exception:
            pass

    def goal_take(self):
        """Runner: lay + xoa su kien muc tieu va so cham cua lan chay buoc vua xong -> (goals, taps)."""
        g, n = dict(self._goals), self.step_taps
        self._goals, self.step_taps, self._c4_used = {}, 0, 0
        return g, n

    def _exp_begin(self, kind, x, y, tpl=None, score=None):
        """Ghi nhan 1 lan cham; ket qua do o lan shot() ke tiep. Loi -> bo qua (khong lam hong luot)."""
        try:
            if self.learner is None:
                return
            if self._pend:
                self._exp_end(None)        # 2 lan cham lien khong chup giua -> lan truoc khong biet ket qua
            fresh = self._img is not None and time.time() - self._img_t < 5
            self._pend = {"visit": getattr(self, "visit", None), "inst": self.dev.idx, "step": self.step,
                          "at": time.time(), "kind": kind, "tpl": tpl, "why": self._caller(),
                          "x": None if x is None else int(x), "y": None if y is None else int(y),
                          "score": None if score is None else round(float(score), 3),
                          "scr": getattr(self, "_scr_now", None), "_before": self._img if fresh else None}
            self._scr_now = None
            from aowbot.domain import stepgoal
            if kind != "human" and stepgoal.is_work(tpl or self._pend["why"]):
                self.step_taps += 1                    # C1: cham "thu lam viec" (khong dieu huong / dong popup / mo, xem)
            if self._pend["_before"] is not None and kind not in ("human", "back") and x is not None:
                sg = self.learner.snap_suggest(tpl or self._pend["why"], self._pend["_before"], x, y)
                if sg:                                 # C3 che do bong: chi ghi diem ML goi y, cu cham giu nguyen
                    self._pend["sx"], self._pend["sy"], self._pend["sconf"] = sg
            if self._pend["scr"] is None and self._pend["_before"] is not None and kind != "human":
                self.learner.label_later(self._pend, self._pend["_before"], self.v)   # C1: nhan man o luong nen
        except Exception as e:
            log.debug("exp_begin: %s", e)
            self._pend = None

    def _exp_end(self, after):
        p, self._pend = self._pend, None
        try:
            before = p.pop("_before")
            p["lat"] = round(time.time() - p["at"], 2)
            if before is not None and after is not None:
                from bot import learn
                p.update(learn.outcome(before, after, p["x"], p["y"], self.v))
                self._note_game_msg(p, before, after)
                self._check_tap_mode(p)
                if p.get("kind") != "human" and p.get("outcome") in ("reward", "dot_gone"):
                    self.goal("reward" if p["outcome"] == "reward" else "dot")   # C1: muc tieu tu ket qua cham
                if p["x"] is not None:
                    p["crop"] = learn.Learner.save_crop(before, p["x"], p["y"])
            self._exp.append(p)
            pr, self._probe = self._probe, None
            if pr and p.get("changed") is not None and self.learner:   # F2: cham thu nut 'gan khop'
                from bot import screens
                # dung = man doi VA man moi nhan ra duoc (dieu huong tien len), khong chi 'co gi do chuyen dong'
                good = bool(p["changed"]) and screens.identify(after, self.v)[0] != "unknown"
                if self.learner.candidate(pr[0], pr[1], good):
                    self.v.reload_variants()
            if len(self._exp) >= 40:
                self.exp_flush()
        except Exception as e:
            log.debug("exp_end: %s", e)

    def exp_flush(self):
        """Ghi kinh nghiem dang giu vao memory.db (runner goi cuoi moi buoc)."""
        rows, self._exp = self._exp, []
        if self._pend and time.time() - self._pend["at"] > 30:
            self._exp_end(None)
            rows, self._exp = rows + self._exp, []
        L = self.learner
        if L and rows:
            L.label_wait(rows)          # C1: cho nhan man o luong nen (co tran thoi gian) roi moi ghi
            L.record(rows)
        return len(rows)

    def save_debug(self, tag):
        os.makedirs("logs/shots", exist_ok=True)
        path = f"logs/shots/{time.strftime('%Y%m%d-%H%M%S')}-i{self.dev.idx}-{tag}.png"
        try:
            cv2.imwrite(path, self.dev.screencap())  # khong qua shot(): khong kich watchdog
        except Exception:
            pass
        self.debug_shots.append(path)
        return path

    # ---------- dieu huong chung ----------
    # btn_net_retry: "Mang ngoai le - Mang bi ngat ket noi" luc vao game -> "Thu lai" (do #5 2026-11-18)
    # btn_rebuild: "Do ben Xuong kien truc giam xuong 0 ... Xay dung lai" (bi danh khi offline) - nut duy nhat, mien phi
    # btn_x_red: X do goc phai man CONGRATULATIONS (ket qua chieu mo / nhan tuong) - ket ca luot #0 2026-11-19 07:41
    POPUP_CLOSERS = ["common/anr_wait", "common/btn_confirm_hero", "common/btn_net_retry", "common/btn_rebuild", "common/btn_x", "common/btn_close", "common/btn_x_small", "common/btn_x_red", "common/tap_to_continue", "common/tap_to_close"]

    def cancel_exit(self, img=None, why=""):
        """Hop thoai "Roi tro choi?" dang mo -> bam HUY (khong bao gio Xac nhan). Hien do phim Back o thanh pho/ban do
        (cua bot, nguoi choi hoac game). Goi truoc moi lan bam nut dong/xac nhan chung. -> True neu da Huy."""
        img = img if img is not None else self.shot()
        p = self.v.find(img, "common/btn_cancel_exit")
        if not p:
            return False
        from bot import novice_popup
        if novice_popup.find(img, self.v):   # 28/11: nut Huy cua bang het tan thu trung anh mau -> KHONG phai thoat game
            log.info("Bang het tan thu (khong phai hop thoai thoat) - khong bam Huy (%s)", why or "?")
            return False
        log.warning("Hop thoai thoat game dang mo (%s, buoc %s) -> Huy", why or "?", getattr(self, "step", "?"))
        self.tap(p[0], p[1], wait=0.8, tpl="common/btn_cancel_exit")
        return True

    def close_popups(self, rounds=5, settle=0, img=None):
        """settle>0: khi het popup thi cho toi da settle giay xem co popup moi hien tiep khong (luc vao game cac popup
        hien noi tiep nhau). img: khung vua chup (recent_frame) cho vong dau - moi vong chi chup 1 lan."""
        retried = False
        for _ in range(rounds):
            img = img if img is not None else self.shot()
            if self.cancel_exit(img, why="close_popups"):
                img = None
                continue
            if map_menu.dismiss_if_open(self, img):     # P13l: menu can cu nguoi choi khong co nut X -> Back
                retried, img = False, None
                continue
            unlock = unlock_popup.dismiss(self, img)     # P13k: "Mo khoa Binh chung nay" -> "Xac nhan"
            if unlock:
                retried, img = False, None
                continue
            if unlock is False:
                return                                   # popup khong dong (danh sach den) -> khong bam gi them
            if self.tap_first(self.POPUP_CLOSERS, wait=0.8, img=img):
                retried, img = False, None
                continue
            if self._tap_close_text(img):              # 09/12: "Bam de dong giao dien" -> bam ra cho khac
                retried, img = False, None
                continue
            if settle and not retried:
                retried = True
                img = self._await_popup(settle)
                continue
            return

    def _tap_close_text(self, img):
        try:
            from bot import tap_close
            p = (tap_close.novice_join_point(img, self.v) or tap_close.find(img)
                 or tap_close.reward_point(img, self.v))
        except Exception as e:
            log.debug("tap_close: %s", e)
            return False
        if not p:
            return False
        log.info("Popup tu dong (bam de dong / Chuc mung nhan duoc): bam ra cho khac @%d,%d", *p)
        self.tap(p[0], p[1], wait=0.8, tpl="popup/tap_close_text")
        return True

    def _await_popup(self, settle):
        """P13f-3: thay cho ngu co dinh `settle` giay: thay nut dong popup -> tra khung do ngay; thanh pho / ban do hien
        lien tuc POPUP_QUIET_S giay ma khong co popup -> thoi cho; toi da `settle` giay. -> khung cuoi."""
        t0, home_since = time.time(), None
        while True:
            img = self.shot()
            if (any(self.v.find(img, n) for n in ["common/btn_cancel_exit", *self.POPUP_CLOSERS])
                    or unlock_popup.find(img, self.v)):
                return img
            now = time.time()
            if self.is_home(img):
                home_since = home_since or now
            else:
                home_since = None
            if now - t0 >= settle or (home_since and now - home_since >= POPUP_QUIET_S):
                return img
            time.sleep(0.2)

    def back_out(self, rounds=4):
        """Thoat cac bang dang mo bang nut quay lai (hoac phim Back).
        Nut "Dong" cua man ket qua tran bam TRUOC nut "<" (chu du an 2026-11-20: "bam Dong truoc, dang bam < truoc")."""
        for _ in range(rounds):
            img = self.shot()                     # P13f-3: 1 khung cho ca 'o thanh pho?' va tim nut
            if unlock_popup.dismiss(self, img):   # P13k: popup nay de lo nut ban do -> kiem TRUOC is_home
                continue
            if self.is_home(img):
                return
            if not self.tap_first(self.back_order(img), wait=0.8, img=img):
                if not self.press_back("back_out", checked=True):
                    return                       # da ve thanh pho / ban do

    def back_dimmed(self, img):
        """Chu du an 11/12: nut "<" goc tren-trai bi MO (toi hon mau) = con bang / popup khac de len tren (vd "Trang bi doc quyen" co X
        goc phai) -> phai dong bang do truoc, bam "<" mo la bam xuyen qua. -> True neu nut quay lai thay duoc nhung dang mo."""
        try:
            for n in ("common/btn_back", "common/btn_back2"):
                p = self.v.find(img, n)
                t = self.v.load(n) if p else None
                if t is None:
                    continue
                h, w = t.shape[:2]
                x0, y0 = max(0, int(p[0] - w // 2)), max(0, int(p[1] - h // 2))
                reg = img[y0:y0 + h, x0:x0 + w]
                if reg.size and reg.max(axis=2).mean() < 0.7 * t.max(axis=2).mean():
                    return True
        except Exception as e:      # noqa: BLE001
            log.debug("back_dimmed: %s", e)
        return False

    def back_order(self, img):
        """Thu tu nut thoat cua back_out: nut "<" mo -> cac nut dong (X ...) TRUOC, "<" cuoi cung."""
        done = ["campaign/btn_done", "campaign/btn_done_lose"]
        backs = ["common/btn_back", "common/btn_back2"]
        if self.back_dimmed(img):
            return done + self.POPUP_CLOSERS + backs
        return done + backs + self.POPUP_CLOSERS

    def safe_back(self):
        """Phim Back CHI khi khong o thanh pho / ban do the gioi: o do Back chi hien hop thoai "Roi tro choi?"
        (chu du an 2026-11-20: "vi sao instance nay lien tuc muon roi tro choi"). -> True neu da bam."""
        return self.press_back("key_back")

    def press_back(self, why, checked=False):
        """MOI lan bam phim Back cua bot di qua day (chu du an 2026-11-21: bam thoat game ~130 lan/ngay).
        - Dang o thanh pho / ban do -> KHONG bam (Back o do = hop thoai "Roi tro choi?").
        - Kiem 2 khung cach nhau 0,5 s: ngay sau khi xuat chinh / chuyen ban do, ban do con truot -> is_home doc truot.
          checked=True: ben goi vua chup khung dau (self._img) va thay khong o thanh pho.
        - Sau khi bam: cho man doi xong (toi da 0,8 s). Van hien hop thoai thoat -> Huy + ghi canh bao kem ly do.
        -> True neu da bam Back."""
        if checked:
            first = getattr(self, "_img_t", 0.0)
        else:
            first = time.time()
            if self.is_home():
                return False
        time.sleep(min(BACK_CONFIRM_S, max(0.0, first + BACK_CONFIRM_S - time.time())))
        if self.is_home():
            return False
        before = getattr(self, "_img", None)
        self._exp_begin("back", None, None, why)
        self.dev.back()
        after = self.wait_change(before, 0.8)
        if self.tap_tpl("common/btn_cancel_exit", wait=0.6, fresh=after is None):
            log.warning("Phim Back (%s, buoc %s) mo hop thoai thoat game -> da Huy", why, getattr(self, "step", "?"))
        return True

    def is_home(self, img=None):
        img = img if img is not None else self.shot()
        return bool(self.v.find(img, "common/btn_to_world") or self.v.find(img, "common/btn_to_city"))

    def _world_open(self, ok):
        """Nho ban do the gioi da mo chua (scheduler.world_ready) - tranh thu lai moi buoc khi chua mo."""
        m = getattr(self, "mem", None)
        if m and (m.fact(self.dev.idx, "world_open") != ok):
            log.info("Ban do the gioi: %s", "da mo" if ok else "CHUA mo - bo cac buoc can ban do")
        if m:
            m.set_fact(self.dev.idx, "world_open", ok)
        if getattr(self, "store", None):
            self.store.update(self.dev.idx, world_open=ok)

    def world_ready(self):
        from bot import scheduler
        m = getattr(self, "mem", None)
        return scheduler.world_ready(m, self.dev.idx, self.cfg) if m else True

    def goto(self, target="city", rounds=10, guide=True):
        """Giai doan B: nhan dien man (bot/screens.py) -> hanh dong -> lap lai toi khi o man dich.
        target: city | world | home. Ghi nhat ky dieu huong (giai doan C): (man, hanh dong, hanh dong co lam man doi).
        Cham ma man khong doi 2 lan lien tiep -> doi sang phim Back. Man la -> luu logs/unknown/ de dan nhan.
        Giai doan E/F: man nhan ra -> mau kNN; man la -> hoi kNN / cham thu nut dong 'gan khop';
        nut o 'cho chet' (cham >= 8 lan hau nhu khong an) -> Back luon. Tra ve True neu toi dich."""
        from bot import screens
        L = self.learner
        prev, stale, pstale, guided, settle = None, 0, 0, 0, 0
        for _ in range(rounds):
            img = self.shot()
            scr, act, arg = screens.nav_action(img, self.v, target)
            changed = prev is None or not screens.same(prev, img)
            stale = 0 if changed else stale + 1
            pstale = 0 if changed or scr not in ("popup", "panel") else pstale + 1
            if prev is not None and self.nav:
                s0, a0, _ = self.nav[-1]
                self.nav[-1] = (s0, a0, changed)       # ket qua cua hanh dong TRUOC (truoc day ghi lech 1 dong)
            self.nav.append((scr, act, None))
            det = screens.last_detail()
            tpl = det[0] if det else None
            if L and scr not in ("unknown", "loading"):
                L.add_sample(self.dev.idx, scr, tpl, arg[0] if arg else None, arg[1] if arg else None, img)
            if act == "done":
                if target == "world":
                    self._world_open(True)
                return True
            if scr == "unknown" and settle < 2:
                # 26/12: man la dang chuyen dong (lop mo hien dan, cua mo) -> cho yen roi nhin lai, chua bam Back, chua luu
                time.sleep(0.5)
                if not screens.same(img, self.shot()):
                    settle += 1
                    self.nav[-1] = (scr, "wait", None)
                    prev = img
                    continue
            if scr == "unknown":
                screens.save_unknown(img, self.dev.idx, getattr(self, "step", "") or "")
                if guide and self._follow_unknown_guide(img):    # P14: lop phu huong dan -> lam theo roi di tiep
                    return self.goto(target, rounds, guide=False)
                act, arg, tpl = self._learned_action(img, L, act, arg)
            self._nav_last = scr
            if tpl == unlock_popup.BTN:      # P13k: lan thu / danh sach den rieng, khong Back, khong cham ra ngoai
                if unlock_popup.dismiss(self, img) is False:
                    log.warning("goto(%s): popup mo khoa binh chung khong dong - dung", target)
                    return False
                prev = img
                continue
            if scr in ("popup", "panel", "dialog") and stale >= 2 and guided < GUIDE_UNSTICK_MAX \
                    and self._unstick_guide(img):
                guided += 1
                self.nav[-1] = (scr, "guide", None)
                prev = img
                continue
            if stale >= 2 and act == "tap" and scr in ("city", "world"):
                # cham nut chuyen ban do 2 lan khong doi: ban do the gioi chua mo (TK dang chuoi nhiem vu dau, #3 2026-11-19)
                log.info("goto(%s): nut chuyen ban do khong co tac dung - dung", target)
                if target == "world":
                    self._world_open(False)
                return False
            esc = popup_escape(scr, pstale)
            if esc == "outside":
                # P12-6 (live4 #5: btn_x @488,266 cham 48 lan, goto(city) hong 10 lan, watchdog sau 5 phut): X 3 lan +
                # Back khong dong -> cham RA NGOAI popup (mep trai giua man). KHONG BAO GIO cham nut mua / gia / kim cuong.
                log.info("goto: popup khong dong sau %d lan (X / Back) -> cham ra ngoai popup @%d,%d", pstale, *OUTSIDE)
                act, arg, tpl = "tap", OUTSIDE, None
            elif esc == "back" and act == "tap":
                act = "back"
            if stale >= 2 and act == "tap" and esc != "outside":
                act = "back"  # cham hoai khong an thua -> Back
            if act == "tap" and L and scr in ("popup", "panel") and esc != "outside":
                if L.dead_spot(tpl, arg[0], arg[1]):
                    ok, n = L.spot(tpl, arg[0], arg[1])
                    log.info("goto: %s @%d,%d cham %d lan chi an %d -> dung Back (hoc tu kinh nghiem)", tpl, arg[0], arg[1], n, ok)
                    act = "back"
                elif L.choose_close(scr, tpl, arg[0], arg[1]) == "back":   # H2: Thompson tap vs Back
                    log.debug("goto: %s - bandit chon phim Back", scr)
                    act = "back"
            self.nav[-1] = (scr, act, None)            # hanh dong that su (sau khi hoc / doi sang Back)
            prev = img
            if act == "tap":
                self._scr_now = scr
                self.tap(arg[0], arg[1], wait=2.5 if scr in ("city", "world") else 0.9, tpl=tpl)
            elif act == "reward":
                self.dismiss_reward()
            elif act == "wait":
                time.sleep(2.0)
            else:
                self._scr_now = scr                    # H2: thong ke phim Back theo man
                self.safe_back()
        log.warning("goto(%s): khong toi duoc sau %d lan (man cuoi %s)", target, rounds, scr)
        return False

    def _unstick_guide(self, img):
        """P15: bang khong dong sau 2 thao tac -> 1 cu cham theo huong dan cua game (tutorial.stuck_tap: hoi thoai /
        mui ten vang). Cung dieu kien voi man la (vua doi tai khoan / con tan thu). -> True neu da cham."""
        if getattr(self, "defending", False):
            return False
        from bot import guide_tile
        from bot.modules import tutorial
        try:
            if not tutorial.guide_wanted(self):
                return False
            hit = tutorial.stuck_tap(self.v, img, guide_tile.blocked_by(self))
        except Exception as e:
            log.debug("go ket bang: %s", e)
            return False
        if not hit:
            return False
        log.info("goto: bang khong dong -> cham theo huong dan cua game @%d,%d (%s)", *hit)
        self.tap(hit[0], hit[1], wait=1.5)
        return True

    def _follow_unknown_guide(self, img):
        """P14 (#7 #8 #10 sau khi doi tai khoan: goto 'man cuoi unknown'): vua doi tai khoan / con tan thu ma man la
        dang co huong dan cua game (mui ten V, ban tay, hoi thoai) -> lam theo, khong tinh la hong. -> True neu da lam."""
        if getattr(self, "_guiding", False) or getattr(self, "defending", False):   # khong long nhau; dang bi danh: khien truoc
            return False
        from bot import guide_tile
        from bot.modules import quests, tutorial
        try:
            if tutorial.follow_off(self) or not tutorial.guide_wanted(self):
                return False
            why = tutorial.guide_visible(self.v, img, guide_tile.blocked_by(self), dialog=True)
        except Exception as e:
            log.debug("guide tren man la: %s", e)
            return False
        if not why:
            return False
        log.info("Man la co huong dan cua game (%s) -> lam theo", why)
        limit = getattr(self, "step_limit", None)
        wd = self.cfg.get("watchdog", {})
        minutes = (wd.get("step_max_override") or {}).get("tutorial", wd.get("step_max_min", 20))
        self._guiding = True
        try:
            self.wd_reset(minutes * 60 if minutes else None)
            r = tutorial.follow(self, max_steps=tutorial.follow_cap(self),
                                no_battle=getattr(self, "tutorial_lost", False) or quests._battle_blocked(self))
            log.info("Lam theo huong dan: %s", r)
        finally:
            self._guiding = False
            self.wd_reset(limit)
        return True

    def _learned_action(self, img, L, act, arg):
        """Man 'unknown' (giai doan F): 1) hang xom kNN rat giong -> cham dung nut dong/quay lai cua hang xom;
        2) nut dong/quay lai 'gan khop' (0,65-0,82) -> cham thu, ket qua quyet dinh co hoc bien the khong.
        Chi nut trong learn.LEARNABLE. -> (act, arg, tpl)"""
        if not L or not (self.cfg.get("learn") or {}).get("explore", True):
            return act, arg, None
        from bot import learn, screens
        try:
            time.sleep(0.4)
            if not screens.same(img, self.dev.screencap()):
                return act, arg, None      # man dang chuyen dong (tran danh, hoat anh) -> khong hoc, khong cham thu
            pr = L.predict(img)
            if pr:
                lab, conf, sim, (tpl, x, y) = pr
                if (lab in ("popup", "panel", "exit_dialog", "dialog") and (tpl in learn.LEARNABLE or tpl == "human")
                        and x is not None
                        and conf >= 0.8 and sim >= 0.94 and not L.dead_spot(tpl, x, y)):
                    log.info("Man la giong '%s' da gap (sim %.3f, tin %.2f) -> cham %s @%d,%d", lab, sim, conf, tpl, x, y)
                    return "tap", (x, y), tpl
                if lab in ("loading", "battle") and conf >= 0.8 and sim >= 0.94:   # tran danh: dung cham, cho
                    return "wait", None, None
            near = screens.near_miss(img, self.v, learn.LEARNABLE, lo=self.cfg.get("learn", {}).get("near_lo", 0.65))
            if near:
                tpl, (x, y, sc) = near
                if not L.dead_spot(tpl, x, y):
                    t = self.v.load(tpl)
                    h, w = t.shape[:2]
                    crop = img[max(0, y - h // 2):y - h // 2 + h, max(0, x - w // 2):x - w // 2 + w].copy()
                    self._probe = (tpl, crop if crop.shape[:2] == (h, w) else None)
                    log.info("Man la: %s gan khop %.2f @%d,%d -> cham thu (hoc bien the neu dung)", tpl, sc, x, y)
                    return "tap", (x, y), tpl
            r = self._imitate_unknown(img)
            if r:
                return "tap", (r["x"], r["y"]), "imitate"
        except Exception as e:
            log.debug("learned_action: %s", e)
        return act, arg, None

    def _imitate_unknown(self, img):
        """M1-3 (lo trinh ML): man la ma kNN / nut dong gan khop khong giup -> lam theo thao tac tay giong nhat cua MOI
        may (logs/human). Nut ton tien / kim cuong (chu quanh cho cham) -> khong cham; mau da cham ma man khong doi
        trong lan ghe nay -> khong dung lai. Cham van qua blocked_tap (popup mo khoa, menu can cu, kim cuong)."""
        if not (self.cfg.get("learn") or {}).get("imitate_unknown", False):   # M1-3 tat: do offline sai 13/16
            return None
        from bot import imitate
        blocked = self.__dict__.setdefault("_imit_blocked", set())
        r = imitate.unknown_action(img, imitate.shared_index(), blocked)
        if not r:
            return None
        blocked.add(r["key"])            # moi mau toi da 1 lan / lan ghe (chong lap vong)
        if imitate.is_danger(imitate.text_near(img, r["x"], r["y"])):
            log.warning("Man la: BO lam theo %d,%d (%s) - nut ton tien / kim cuong", r["x"], r["y"], r["key"])
            return None
        log.info("Man la: lam theo thao tac tay %s @%d,%d (giong %.3f, khop %.3f)", r["key"], r["x"], r["y"],
                 r["sim"], r["match"])
        return r

    def ensure_city(self):
        # G3: kiem lai thanh pho ngay sau 1 lan kiem truoc (khong co thao tac nao o giua, < nav.skip_recheck_s giay) la thua:
        # 8155/15806 ban ghi nav cu la 'done' ngay sau 'done' (reddots 4090, quests 1881) - moi lan ~1 s chup + quet popup
        win = float(self.cfg.get("nav", {}).get("skip_recheck_s", 3.0))
        seq = getattr(self.dev, "act_seq", None)
        ok = getattr(self, "_city_ok", None)
        if win > 0 and seq is not None and ok and ok[0] == seq and time.time() - ok[1] < win:
            self.nav.append(("city", "done", None))      # giu 'lost' (runner) dem dung: buoc nay van o thanh pho
            self.city_skips = getattr(self, "city_skips", 0) + 1
            return
        t0 = time.time()
        verified = self._ensure_city()
        self.city_checks = getattr(self, "city_checks", 0) + 1
        self.city_check_s = getattr(self, "city_check_s", 0.0) + (time.time() - t0)
        if verified and getattr(self.dev, "act_seq", None) is not None:
            self._city_ok = (self.dev.act_seq, time.time())      # chi nho khi goto xac nhan DUNG la thanh pho

    def _ensure_city(self):
        """-> True neu goto xac nhan o thanh pho (khong tap gi them sau close_popups)."""
        if self.cfg.get("nav", {}).get("smart", True):
            ok = self.goto("city")
            if ok or getattr(self, "_nav_last", None) in ("city", "world"):
                seq = getattr(self.dev, "act_seq", None)
                self.close_popups(img=self.recent_frame())   # P13f-3: khung goto vua kiem -> khong chup them 2 lan
                return bool(ok) and getattr(self.dev, "act_seq", None) == seq
        self.back_out()  # cach cu (du phong)
        if self.find("common/btn_to_city"):  # dang o ban do the gioi
            self.tap_tpl("common/btn_to_city", wait=2.5, fresh=False)
        self.close_popups()
        return False

    def ensure_world(self):
        if self.cfg.get("nav", {}).get("smart", True):
            if self.goto("world") or getattr(self, "_nav_last", None) in ("city", "world"):
                self.close_popups()
                return
        self.back_out()
        if self.find("common/btn_to_world"):
            self.tap_tpl("common/btn_to_world", wait=3, fresh=False)
        self.close_popups()

    def help_and_free(self, rounds=4, use_help=True, use_free=True):
        """Bam nut tro giup lien minh / tang toc mien phi neu dang hien. A-REL-3: tuy chon truyen vao (truoc day
        moi module ghi ctx.cfg['_use_help'/'_use_free'] -> module chay sau thua huong gia tri cua module truoc)."""
        names = []
        if use_help:
            names.append("common/btn_help")
        if use_free:
            names.append("common/btn_free")
        names = [n for n in names if self.v.has(n) and n != "common/btn_free"]   # chua cat anh mau -> bo qua im lang
        from bot.badges import free_bubbles
        for _ in range(rounds):
            if use_free:
                fb = free_bubbles(self.shot())    # bong bong "Free" (nhan theo mau + chu, 2026-11-20)
                if fb:
                    log.info("Free: hoan thanh xay mien phi @%d,%d", fb[0][0], fb[0][1])
                    self.tap(fb[0][0], fb[0][1], wait=1.5)
                    self.close_popups(1)
                    continue
            if not names or not self.tap_first(names, wait=1.0):
                return

    def skip_dialogs(self, rounds=6):
        """Hoi thoai nhan vat (khung duoi co dau tam giac, vd 'Tong thu ky: Can thoa man dieu kien tien de')
        che man hinh sau khi mo man nang cap / nhiem vu -> cham de qua. -> so lan cham."""
        n = 0
        for _ in range(rounds):
            dialog = self.find("tutorial/dialog_next", th=0.9)
            if self._img is not None and unlock_popup.dismiss(self, self._img):   # P13k
                continue
            if not dialog:
                break
            self.tap(self.W // 2, 560, wait=1.0)
            n += 1
        if n:
            log.info("Bo qua %d hoi thoai", n)
        return n

    # ---------- nhan thuong ----------
    # Khong dung nut X chung o day: se dong luon bang thu/nhiem vu dang mo.
    REWARD_CLOSERS = ["common/btn_confirm_hero", "common/btn_confirm", "common/tap_to_continue", "common/tap_to_close", "common/btn_reward_close"]

    def claim_buttons(self, roi=None, max_taps=12):
        """Bam moi nut "Nhan"/"Nhan toan bo" tren man hien tai, nhan theo MAU + CHU (bot/buttons.py) - khong can anh
        mau tung bang. Nut bam ma man khong doi -> khong bam lai. -> so lan nhan."""
        from bot import buttons, screens
        n, dead = 0, set()
        for _ in range(max_taps * 2):
            if n >= max_taps:
                break
            img = self.shot()
            todo = [b for b in buttons.claims(img, roi)
                    if (b.x // 20, b.y // 20) not in dead and not self.is_locked(b.x, b.y, img)]
            if not todo:
                break
            b = todo[0]
            self._exp_begin("tap", b.x, b.y, "btn:" + b.text)
            self.dev.tap(b.x, b.y)
            self._after_tap(1.0 * self.wait_scale)
            after = self.shot()
            if screens.same(img, after):
                dead.add((b.x // 20, b.y // 20))
                continue
            log.info("Nhan (nut '%s') @%d,%d", b.text, b.x, b.y)
            n += 1
            self.dismiss_reward()
        return n

    REWARD_MSG_ROI, REWARD_MSG_TH = (80, 195, 390, 80), 0.47   # dong "Chuc mung nhan duoc" luon nam o day

    def reward_msg(self, img):
        """Bang "Chuc mung nhan duoc" dang hien? 24/12 (#1 Phuc loi 2 dong chi nhan 1): nen sau chu doi theo man + hieu ung
        loe sang -> diem chi 0,49-0,66 < 0,75, bang khong dong, che dong con lai. Chu luon o MOT cho: tim dung cho do voi
        nguong thap (do 1.533 anh: bang that >= 0,49, man khac < 0,42)."""
        return self.v.find(img, "common/msg_reward", th=0.75) or \
            self.v.find(img, "common/msg_reward", th=self.REWARD_MSG_TH, roi=self.REWARD_MSG_ROI)

    def dismiss_reward(self, rounds=3):
        """Dong bang 'Nhan duoc phan thuong' sau khi bam Nhan. -> so lan bam dong (0 = khong thay bang)."""
        closed = 0
        time.sleep(0.6)  # bang thuong con hieu ung hien ra -> doi truoc khi nhan dien
        for _ in range(rounds):
            img = self.shot()
            if self.cancel_exit(img, "dismiss_reward"):   # REWARD_CLOSERS co 'Xac nhan' - khong duoc bam tren hop thoai thoat
                continue
            unlock = unlock_popup.dismiss(self, img)   # P13k: REWARD_CLOSERS cung khop nut nay -> di duong co gioi han
            if unlock:
                continue
            if unlock is False:
                return closed
            hit = None
            for n in self.REWARD_CLOSERS:
                if not self.v.has(n):          # btn_reward_close la tuy chon
                    continue
                hit = self.v.find(img, n)
                if hit:
                    break
            if not hit:
                p = self.reward_msg(img)
                if p and p[2] < 0.75 and closed:   # vua dong 1 lan, khop yeu: co the bang dang mo dan -> xem lai 1 khung
                    time.sleep(0.3)
                    p = self.reward_msg(self.shot())
                if p:
                    # "Chuc mung nhan duoc": khong co nut -> cham lop phu mo ben duoi khung qua
                    self.tap(self.W // 2, int(self.H * 0.62), wait=0.8)
                    closed += 1
                    continue
                return closed
            # tap_to_continue: chu nam tren lop phu ngoai hop thoai -> cham chinh dong chu de dong
            # (khong cham giua-duoi man hinh vi do la thanh menu cua game)
            self.tap(hit[0], hit[1], wait=0.8)
            closed += 1
        return closed

    @staticmethod
    def is_colored(img, x, y, min_sat=80):
        """Nut dang bam duoc co mau (xanh ngoc, sat ~220); nut bi khoa mau xam (sat ~0)."""
        hsv = cv2.cvtColor(img[max(0, y - 10):y + 10, max(0, x - 35):x + 35], cv2.COLOR_BGR2HSV)
        return float(hsv[..., 1].mean()) >= min_sat

    def claim_loop(self, names, max_taps=30, roi=None, th=None, active_only=True):
        """Bam lien tuc cac nut nhan (theo thu tu uu tien) cho den khi khong con nut nao.
        active_only: bo qua nut xam (cung hinh nhung chua nhan duoc)."""
        taps = 0
        blocked = set()      # nut bam vao lai mo bang khac (vd "Kich hoat VIP") -> khong bam lai
        for _ in range(max_taps * 2):
            if taps >= max_taps:
                break
            img = self.shot()
            hit = None
            for n in names:
                cands = self.v.find_all(img, n, roi=roi, th=th)
                cands = [p for p in cands
                         if (p[0] // 20, p[1] // 20) not in blocked and not self.is_locked(p[0], p[1], img)]
                if active_only:
                    cands = [p for p in cands if self.is_colored(img, p[0], p[1])]
                if cands:
                    hit = max(cands, key=lambda p: p[2])
                    break
            if not hit:
                break
            log.debug("nhan %s @%d,%d", n, hit[0], hit[1])
            self.tap(hit[0], hit[1], wait=1.0)
            after = self.shot()
            x = self.v.find(after, "common/btn_close", th=0.9)
            if (x and (self.cfg.get("rewards") or {}).get("use_vip_items", True) and not getattr(self, "_vip_used", False)
                    and self.v.find(after, "rewards/vip/title_activate", th=0.9)):
                # Ruong Ngay VIP -> "Kich hoat VIP": chu du an 2026-11-20 CHO PHEP dung vat pham VIP (vd "Thoi gian VIP
                # 24 tieng" -> nut "Dung"). CHI nut "Dung" (vat pham da co); KHONG BAO GIO "Den" (mua The thang).
                self._vip_used = True          # 1 lan / luot ghe
                if self.tap_tpl("rewards/vip/btn_use", wait=1.5, th=0.9):
                    log.info("Kich hoat VIP bang vat pham (Dung) -> nhan lai ruong VIP")
                    self.dismiss_reward()
                    self.tap_first(["common/btn_close"], wait=0.8, th=0.9)   # dong bang neu con
                    continue                   # bam lai "Nhan" ruong ngay VIP
            if x and not self.reward_msg(after):
                # bam "Nhan" ma hien BANG KHAC co nut X (vd "Kich hoat VIP" khi het vat pham / tat use_vip_items,
                # chi con "Den" mua The thang) -> KHONG chon gi, dong lai, danh dau nut nay, khong tinh
                log.info("Nut %s @%d,%d mo bang khac (khong phai qua) -> dong, bo qua", n, hit[0], hit[1])
                self.tap(x[0], x[1], wait=0.8)
                blocked.add((hit[0] // 20, hit[1] // 20))
                continue
            self.dismiss_reward()
            taps += 1
        return taps

    def open_route(self, prefix, timeout=4):
        """Cham lan luot <prefix>open_1.png, open_2.png... (vd icon thu -> tab). False neu buoc dau that bai."""
        steps = self.v.list(prefix + "open_")
        if not steps:
            return False
        for i, n in enumerate(steps):
            p = self.wait_for(n, timeout=timeout if i else 2)
            if not p:
                if i == 0:
                    return False
                log.info("Khong thay buoc %s - bo qua", n)
                continue
            self.tap(p[0], p[1], wait=1.5)
        return True

    # ---------- doc "Hanh quan x/y" ----------
    def read_marches(self):
        """'Hanh quan x/y' -> (dang di, tong) | None. P3: anh chu so mdigits truoc, Tesseract/digits sau, roi khung
        'Hanh quan' vang mat tren ban do the gioi = 0 doi (bot/march_count.py)."""
        from bot import march_count
        g = self.cfg["gather"]
        img = self.shot()
        x, y, w, h = g["march_counter_roi"]
        roi = img[y:y + h, x:x + w]
        mode = g.get("ocr", "auto")
        val, src = None, None
        if mode in ("auto", "glyphs"):
            val, src = march_count.read_glyphs(img), "glyphs"
        if val is None and mode in ("auto", "tesseract"):
            val, src = self._ocr_tesseract(roi, g.get("tesseract_cmd")), "tesseract"
        if val is None and mode in ("auto", "digits"):
            val, src = self._ocr_digits(roi), "digits"
        if val is None and mode in ("auto", "tesseract"):   # #1: nguong 150 doc "4/5" thanh "4S" -> Otsu, phong 4
            from bot import ocr as _ocr
            val, src = self._parse(_ocr.text(img, (x, y, w, h), "0123456789/", scale=4)), "tesseract"
        if g.get("infer_zero", True):
            got = march_count.infer(val, march_count.header_state(self.v, img), self._known_march_total())
            if got and not val:
                src = "no_header"
                log.info("Hanh quan: khong thay khung tren ban do the gioi -> 0/%d", got[1])
            val = got
        self._march_src = src if val else None
        if val:
            log.info("Hanh quan %d/%d", *val)
            self._march = (val[0], val[1], time.time())
        return val

    def _known_march_total(self):
        c = getattr(self, "_march", None)
        if c:
            return c[1]
        st = self.store.inst(self.dev.idx) if getattr(self, "store", None) else {}
        return st.get("march_total")

    def troops_home(self):
        """30/12: vua bi tan cong va da co khien -> coi nhu khong con quan doan ranh (khong gui quan di dau)."""
        from bot import scheduler
        return bool(scheduler.home_until(getattr(self, "mem", None), self.dev.idx, time.time()))

    def march_full(self):
        """Het doi hanh quan? Chu du an 2026-11-21: so quan doan toi da = so hanh dong ngoai the gioi cung luc
        (phan quan, tinh bao, thu thap, tan cong/cuop deu can 1 quan doan) -> x/y day thi DUNG moi viec the gioi.
        Doc man hien tai; khong thay o "Hanh quan" -> so doc gan nhat (<15 phut) -> state.json (<20 phut)."""
        if self.troops_home():
            return True
        v = self.read_marches()
        if v:
            return v[0] >= v[1]
        c = getattr(self, "_march", None)
        if c and time.time() - c[2] < 900:
            return c[0] >= c[1]
        st = self.store.inst(self.dev.idx) if getattr(self, "store", None) else {}
        u, t, at = st.get("march_used"), st.get("march_total"), st.get("resources_at") or 0
        if u is not None and t and time.time() - at < 1200:
            return u >= t
        return False

    def march_free(self):
        """P13b: so quan doan RANH (total - used). Doc man hien tai -> so doc gan nhat (<15 phut) -> state.json (<20 phut).
        KHONG doc duoc so nao -> 1 (coi nhu tai khoan chi con 1 quan doan ranh: cach an toan, khong gui som)."""
        if self.troops_home():
            return 0
        v = self.read_marches()
        if v:
            return max(v[1] - v[0], 0)
        c = getattr(self, "_march", None)
        if c and time.time() - c[2] < 900:
            return max(c[1] - c[0], 0)
        st = self.store.inst(self.dev.idx) if getattr(self, "store", None) else {}
        u, t, at = st.get("march_used"), st.get("march_total"), st.get("resources_at") or 0
        if u is not None and t and time.time() - at < 1200:
            return max(t - u, 0)
        return 1

    def march_sent(self):
        """Vua gui 1 quan doan ra the gioi (tinh bao, mo lien minh, phan quan, cuop) -> cong 1 vao so doc gan nhat."""
        c = getattr(self, "_march", None)
        if c:
            self._march = (min(c[0] + 1, c[1]), c[1], time.time())

    @staticmethod
    def _parse(text):
        m = re.search(r"(\d+)\s*/\s*(\d+)", text or "")
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if 0 < b <= 10 and a <= b:
                return a, b
        return None

    def _ocr_tesseract(self, roi, cmd):
        with perf.measure("ocr_march"):
            return self._ocr_tesseract_raw(roi, cmd)

    def _ocr_tesseract_raw(self, roi, cmd):
        try:
            import pytesseract
            if cmd and os.path.exists(cmd):
                pytesseract.pytesseract.tesseract_cmd = cmd
            g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            g = cv2.resize(g, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
            for img in (cv2.threshold(g, 150, 255, cv2.THRESH_BINARY)[1],
                        cv2.threshold(g, 150, 255, cv2.THRESH_BINARY_INV)[1]):
                txt = tessapi.read(img, 7, "0123456789/")
                if txt is None:
                    txt = pytesseract.image_to_string(
                        img, config="--psm 7 -c tessedit_char_whitelist=0123456789/")
                v = self._parse(txt)
                if v:
                    return v
        except Exception as e:
            log.debug("tesseract loi: %s", e)
        return None

    def _ocr_digits(self, roi):
        """Doc bang anh mau so: templates/digits/0..9.png va slash.png."""
        hits = []
        for d in list("0123456789") + ["slash"]:
            if not self.v.has(f"digits/{d}"):
                continue
            for x, y, s in self.v.find_all(roi, f"digits/{d}", th=0.85, min_dist=4):
                hits.append((x, s, "/" if d == "slash" else d))
        if not hits:
            return None
        hits.sort()
        dedup = []
        for h in hits:  # bo ky tu trung vi tri, giu diem cao nhat
            if dedup and abs(h[0] - dedup[-1][0]) < 5:
                if h[1] > dedup[-1][1]:
                    dedup[-1] = h
            else:
                dedup.append(h)
        return self._parse("".join(c for _, _, c in dedup))
