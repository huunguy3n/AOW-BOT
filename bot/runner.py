"""Chay bot nen (luong rieng) cho giao dien web va dong lenh.

Chay LAN LUOT tung instance dang bat auto: bat may -> mo game -> cac buoc -> observe -> tat may.
Dung an toan: chi dung giua 2 buoc (khong cat ngang thao tac), may van duoc tat trong finally.
"""
import collections, contextlib, json, logging, subprocess, threading, time, traceback

from bot.device import LDConsole, Device
from bot.ctx import Ctx, Stuck, UnderAttack, Yielded
from bot import accounts, battle_report, build, guide_tile, learngap, ocr, prune
from bot.memory import Memory
from bot import hang, hqlevel, hqplan, visit as visitlib, intel_watch, gather_race, perf, quest_rules, queues, scheduler, stepgate, tapguard, war_recall
from aowbot.domain import builders as builders_dom, drain, rollout
from aowbot.domain import warday as W
from bot.modules import expand, tutorial, mainquest, construct, city, rewards, alliance, quests, campaign, notify, research, train, rebels, gather, daily, observe, defense, intel, reddots, play, upgrade, heal, warday, mission, shield, teams, siphon

log = logging.getLogger("aow")
# Thu tu (chu du an 2026-11-18): tan thu -> CHAM DO (thong bao, qua, nhiem vu) -> TINH BAO -> THU THAP -> phan con lai
# Thu tu chu du an chot 2026-11-21: vao game -> HET cham do, nhan qua, tinh bao -> xay dung, dao tao linh, nghien cuu
# -> (nha chinh >= rebels.min_hq_level) tan cong Phan quan tap kich, 5 luot/ngay -> gui quan thu thap -> observe.
# Q1 - thu tu uu tien chu du an 2026-11-21: cham do -> loi choi (mo, dau truong) -> tinh bao -> phan quan -> thu thap
# (~80 % thao tac tro choi); roi cac hang cho luon phai chay: huan luyen, xay dung, nghien cuu; cuoi: phan con lai
# P7-1 (chu du an 2026-11-24, live #1): gather LUON CUOI luot moi ngay (chay som chiem 5/5 quan doan -> cuop xe, phan quan,
# mo lien minh, tinh bao bi bo). Thu 2 (ngay thu thap) van cuoi nhung gui het quan doan con lai.
# P9-2 (chu du an 2026-11-24, live-run-2): khien SOM (ngay thuong, doc lap voi warday) + lien minh TRUOC cham do /
# tinh bao (live-run-2 treo 11:11 truoc khi toi khien / lien minh); gather van CUOI (W.gather_last).
ORDER = [("warday", warday), ("tutorial", tutorial), ("shield", shield), ("alliance", alliance),
         ("reddots", reddots), ("notify", notify), ("rewards", rewards), ("mission", mission), ("collect_city", city),
         ("teams", teams), ("play", play), ("intel", intel), ("rebels", rebels), ("heal", heal),
         ("train", train), ("upgrade", upgrade), ("expand", expand), ("mainquest", mainquest), ("construct", construct), ("quests", quests),
         ("research", research),
         ("campaign", campaign), ("daily", daily), ("gather", gather)]
# buoc xa viec (drain) chay lai TRUOC buoc nay (gather cuoi luot) - neu gather tat thi truoc observe
DRAIN_AT = ("gather", "observe")


def retry_after_recover(name, res, retried):
    """Ham thuan P12-6: may vua duoc cuu (treo / ScreencapError) giua buoc `name` -> thu lai buoc do 1 lan (chi khi buoc
    loi/ket, khong phai observe, chua thu lai trong lan ghe nay)."""
    return name != "observe" and res in ("err", "stuck") and name not in retried


def with_fill(rest, fill, mods):
    """Ham thuan P13f-2: chen cac buoc `fill` len dau hang doi con lai `rest` (buoc dang cho o sau duoc keo len, khong
    chay 2 lan) -> hang doi moi. Het tho giua chung -> runner tra ve `rest` tru cac buoc da chay."""
    return [(n, mods[n]) for n in fill] + [x for x in rest if x[0] not in fill]


def step_error_line(name, e):
    """P13g-2: dong loi dau tien phai co ten va noi dung loi (truoc: 'Loi o buoc observe:' trong, loi nam o
    traceback cac dong sau)."""
    return f"Loi o buoc {name}: {type(e).__name__}: {e}"


def lost_plan(lost, rescues, rescue_max):
    """Ham thuan P13g-2: `lost` buoc lien tiep khong ve duoc thanh pho -> None | 'rescue' (tu buoc thu 2, con luot
    cuu) | 'give_up' (tu buoc thu 3, het cach)."""
    if lost >= 2 and rescues < rescue_max:
        return "rescue"
    return "give_up" if lost >= 3 else None


def _vm(runner, idx):
    """So may LDPlayer chay tai khoan `idx` (bot/accounts.py). Runner gia khong co cau hinh -> idx."""
    cfg_for = getattr(getattr(runner, "store", None), "cfg_for", None)
    if cfg_for is None:
        return idx
    cfg = cfg_for(getattr(runner, "base_cfg", {}))
    if idx not in accounts.members(cfg):
        return idx
    got = getattr(runner, "_assigned", {}).get(idx)          # dang co luot: may da chia
    if got is None:
        got = _pick(runner, cfg, idx)
    return accounts.vm_of(cfg, idx) if got is None else got


def _pick(runner, cfg, idx, running=(), slots=None):
    """May ranh cho tai khoan `idx` (accounts.pick_vm) | None."""
    taken = set(getattr(runner, "_assigned", {}).values()) | set(getattr(runner, "_held", {}))
    holding = getattr(getattr(runner, "store", None), "holding", None) or {}
    return accounts.pick_vm(accounts.hosts(cfg), idx, holding, taken, running, slots)


class Stop(Exception):
    pass


class RingLog(logging.Handler):
    """Giu N dong log gan nhat cho web."""

    def __init__(self, n=400):
        super().__init__()
        self.lines = collections.deque(maxlen=n)
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(message)s", "%H:%M:%S"))

    def emit(self, record):
        self.lines.append(self.format(record))


def _serial(cfg, idx):
    """adb_serials: {idx: 'host:port'} - khoa so (config.yaml) hoac chuoi (data/settings.json)."""
    m = cfg.get("adb_serials") or {}
    return m.get(idx) or m.get(str(idx))


def instance_names(ld):
    out = {}
    for line in ld.run("list2").splitlines():
        p = line.split(",")
        if len(p) > 1 and p[0].isdigit():
            out[int(p[0])] = p[1]
    return out


LEFTOVER_ERR = "Lan chay truoc bi ngat (bot tat giua chung)"
ROOT_TRIES = 5          # so lan hoi lai 'su -c id' (ket noi lai ADB giua cac lan) truoc khi ket luan may khong co root
# P15: may chung (accounts.hosts) - luot ghe tai khoan moi giu may toi da ngan nay, roi nhuong tai khoan khac
NEWBIE_VISIT_MAX_MIN = 22
CUT_KEEP = ("warday", "shield", "observe")     # het gio van chay: khien + ghi lai trang thai


def newbie(enabled, done, hq):
    """(ham thuan) Tai khoan con dang tan thu? Chua co thanh pho: moi lan co ve thanh pho mat ~1 phut.
    enabled = buoc tutorial duoc BAT trong cai dat may (khong phai "co nam trong luot lich nay")."""
    return bool(enabled) and hqlevel.unfinished(done, hq)


def newbie_deadline(start, done, hq):
    """(ham thuan) Han ket thuc luot ghe cua tai khoan con tan thu -> epoch | None (tai khoan da qua tan thu)."""
    return start + NEWBIE_VISIT_MAX_MIN * 60 if hqlevel.unfinished(done, hq) else None


def visit_cut(rest):
    """(ham thuan) Het gio luot ghe: hang doi con lai [(ten, module)] chi giu khien + observe."""
    return [x for x in rest if x[0] in CUT_KEEP]


def tutorial_first(names):
    """(ham thuan) Dua 'tutorial' len dau luot."""
    return ["tutorial"] + [n for n in names if n != "tutorial"] if "tutorial" in names else list(names)


class Runner:
    def __init__(self, base_cfg, store, vision, agent=None):
        self.base_cfg, self.store, self.vision = base_cfg, store, vision
        from bot import battles     # M2-1/2 (lo trinh ML): ghi moi tran vao battle_ev - boc ham tran, hanh vi khong doi
        battles.install()
        # SCH-X: aowbot.app.agent.AgentHooks (main.py tao) - may co schedule.mode = 'agent' do agent quyet dinh
        self.agent = agent
        # P13h: do phan giai / DPI ky vong theo may (settings.json instances.N.ldplayer)
        self.ld = LDConsole(base_cfg["ldplayer"], lambda i: store.cfg_for(base_cfg, i).get("ldplayer"))
        self._stop = threading.Event()
        self._wake = threading.Event()
        self.queue = collections.deque()  # instance bam "Dua len uu tien"
        self._busy = {}                   # idx -> luong dang chay may do (chay song song)
        self._held = {}                   # 21/12: may -> ly do (them tai khoan tu web) - bot khong dung may nay
        self.mem = Memory()  # tri nho lau dai (A0: chi ghi de do moc chuan)
        self.thread = None
        ocr.init(base_cfg.get("gather", {}).get("tesseract_cmd"),
                 (base_cfg.get("ocr") or {}).get("vietnamese", True),
                 (base_cfg.get("ocr") or {}).get("in_process", True))
        # trang thai "dang chay" / "stopped" con sot lai tu lan tat bot giua chung -> dat lai (khong phai nguoi dung tat)
        for k, st in self.store.snapshot().get("instances", {}).items():
            # "stopped" = luot ghe bi nut Dung tren web ngat (#1 08/12), khong phai tuy chon tat may
            if st.get("status") in ("running", "starting", "stopped") or st.get("last_error") == LEFTOVER_ERR:
                self.store.update(int(k), status="idle", step=None, last_error=None)
        self.store.runner(state="stopped")
        # 21/12: tai khoan them tu web nam trong settings.json (accounts.members) -> them vao so tai khoan (TAI CHO:
        # web dung chung list nay)
        for n in sorted(accounts.members(store.cfg_for(base_cfg))):
            if n not in base_cfg["instances"]:      # 28/12: giu thu tu chu du an xep trong config, so moi noi vao cuoi
                base_cfg["instances"].append(n)
        try:
            for idx, name in instance_names(self.ld).items():
                if idx in base_cfg["instances"]:
                    self.store.update(idx, name=name)
        except Exception as e:
            log.warning("Khong doc duoc ten instance: %s", e)

    # ---------- dieu khien ----------
    @property
    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self):
        if self.running:
            return
        self._stop.clear()
        n = self.mem.close_open_visits()  # luot do dang lan truoc (tien trinh bi tat) -> 'interrupted'
        if n:
            log.info("Dong %d lan ghe do dang tu lan chay truoc (interrupted)", n)
            try:   # may do runner cu bat ma chua kip tat (web khoi dong lai giua luot) -> tat, tranh chiem cho
                left = sorted({_vm(self, i) for i in getattr(self.mem, "open_insts", [])} & set(self.ld.running()))
                cfg = self.store.cfg_for(self.base_cfg)
                shared = set(accounts.hosts(cfg)) if accounts.members(cfg) else set()
                for i in [i for i in left if i not in shared]:   # may dung chung: de bat, chi doi dinh danh
                    log.info("Tat may #%d con bat tu luot do dang", i)
                    self.ld.quit(i)
            except Exception as e:
                log.warning("Khong tat duoc may con sot: %s", e)
        self._quiet_unknown_hosts()
        self._t_started = time.time()
        self.thread = threading.Thread(target=self._loop, daemon=True, name="runner")
        self.thread.start()
        self.store.runner(state="running", since=time.time())

    def stop(self):
        self._stop.set()
        self._wake.set()
        self.store.runner(state="stopping")

    def run_now(self, idx):
        """Auto dang chay: chen may nay len DAU hang doi. Auto dang tat: chay RIENG may nay 1 luot."""
        if self.running:
            if idx in self.queue:
                self.queue.remove(idx)
            self.queue.appendleft(idx)
            self._wake.set()
            return
        self._stop.clear()

        def once():
            self.store.runner(state="single", since=time.time())
            try:
                self.run_account(idx)
            finally:
                self.store.runner(state="stopped")
        self.thread = threading.Thread(target=once, daemon=True, name=f"once-{idx}")
        self.thread.start()

    def _check(self):
        if self._stop.is_set():
            raise Stop()

    # ---------- vong lap ----------
    # Chu du an 2026-11-20: "mo va xu ly 2 instance cung luc" -> moi may 1 luong (run_account doc lap),
    # so luong = schedule.parallel, khong vuot ldplayer.max_running (LDConsole.launch giu khoa khi bat may).
    def _parallel(self):
        cfg = self.store.cfg_for(self.base_cfg)
        return rollout.parallel_slots((cfg.get("schedule") or {}).get("parallel", 2), cfg["ldplayer"].get("max_running", 2))

    # ---------- nhieu tai khoan tren 1 may (bot/accounts.py) ----------
    def _blocked(self, idx):
        """Tai khoan nay dang chay, hoac khong may nao ranh cho no (may ban / dang duoc giu de them tai khoan)."""
        cfg_for = getattr(getattr(self, "store", None), "cfg_for", None)
        cfg = cfg_for(getattr(self, "base_cfg", {})) if cfg_for else {}
        if idx in accounts.members(cfg):
            return idx in self._busy or _pick(self, cfg, idx) is None
        return (idx in self._busy or _vm(self, idx) in getattr(self, "_held", {})
                or any(_vm(self, b) == _vm(self, idx) for b in list(self._busy)))

    # 21/12 (chu du an): "Them tai khoan" tren web giu 1 may - moi tai khoan cua may do bo qua toi khi tra may
    def hold_vm(self, vm, why):
        self.__dict__.setdefault("_held", {})[vm] = why
        self._holding(vm, None)          # luong them tai khoan se doi dinh danh tren may nay

    def _holding(self, vm, idx):
        save = getattr(getattr(self, "store", None), "set_holding", None)
        if save:
            save(vm, idx)

    def _assign(self, idx):
        """Chia may cho tai khoan dung chung `idx` truoc khi chay (giu toi het luot). -> True neu vua chia."""
        cfg = self.store.cfg_for(self.base_cfg)
        done = self.__dict__.setdefault("_assigned", {})
        if idx not in accounts.members(cfg) or idx in done:
            return False
        try:
            running = self.ld.running()
        except Exception:  # noqa: BLE001 - ldconsole loi: chia theo may dang giu tai khoan / so nho
            running = []
        lc = cfg.get("ldplayer") or {}
        vm = _pick(self, cfg, idx, running, lc.get("max_running"))
        if vm is None:
            return False
        done[idx] = vm
        log.info("Tai khoan #%d -> may #%d", idx, vm)
        return True

    def vm_now(self, idx):
        """May dang chay / dang giu tai khoan `idx` | None (chua nap vao may nao)."""
        got = getattr(self, "_assigned", {}).get(idx)
        holding = getattr(self.store, "holding", None) or {}
        return got if got is not None else next((v for v, i in holding.items() if i == idx), None)

    def _quiet_unknown_hosts(self):
        """May dung chung dang bat ma khong biet dang giu tai khoan nao (lan dau sau nang cap): tat game (force-stop,
        khong dung du lieu) de phien cu khong da tai khoan vua nap o may khac."""
        try:
            cfg = self.store.cfg_for(self.base_cfg)
            if not accounts.members(cfg):
                return
            lc, holding = cfg["ldplayer"], getattr(self.store, "holding", None) or {}
            for vm in sorted(set(accounts.hosts(cfg)) & set(self.ld.running())):
                dev = Device(lc["adb"], vm, _serial(cfg, vm)).configure(lc)
                if vm in holding:       # game cua lan chay truoc con mo -> khong ai co viec thi _close_idle_games tat
                    if lc.get("game_package"):
                        self.__dict__.setdefault("_left_open", {})[vm] = (dev, lc["game_package"])
                    continue
                if lc.get("game_package") and dev.app_alive(lc["game_package"]):
                    dev.force_stop(lc["game_package"])
                    log.info("May #%d: tat game cu (chua biet dang giu tai khoan nao)", vm)
        except Exception as e:  # noqa: BLE001
            log.warning("Khong tat duoc game cu tren may dung chung: %s", e)

    def release_vm(self, vm):
        getattr(self, "_held", {}).pop(vm, None)
        self._wake.set()

    def held(self, idx):
        """Ly do may cua tai khoan `idx` dang bi giu | None."""
        held = getattr(self, "_held", None)
        return held.get(_vm(self, idx)) if held else None

    def busy_vms(self):
        return {_vm(self, b) for b in list(self._busy)}

    def busy_on(self, vm):
        return vm in self.busy_vms()

    def open_vm(self, vm, cfg):
        """Bat may dung chung (neu tat, giu max_running), dam bao root, cho ADB -> Device cua may. Khong mo game."""
        lc = cfg["ldplayer"]
        self.ld.ensure_root(vm)
        if not self.ld.launch(vm):
            raise RuntimeError(f"Khong bat duoc may #{vm} (da du {lc.get('max_running', 2)} may chay?)")
        dev = Device(lc["adb"], vm, _serial(cfg, vm)).configure(lc)
        if not dev.wait_ready(lc.get("boot_timeout", 120)):
            raise RuntimeError(f"May #{vm}: ADB khong tra loi")
        if not self._has_root(accounts.Host(dev, lc.get("game_package")), dev):
            log.warning("May #%d dang chay khong co root -> tat va bat lai", vm)
            self.ld.quit(vm)
            self.ld.ensure_root(vm)
            if not (self.ld.launch(vm) and dev.wait_ready(lc.get("boot_timeout", 120))):
                raise RuntimeError("Khong bat lai duoc may sau khi bat root")
        return dev

    def _take(self):
        """Lay may "Chay ngay" dau hang doi co may ranh (dang chay roi thi bo). -> idx | None."""
        for i in list(self.queue):
            if i in self._busy:
                self.queue.remove(i)
            elif not self._blocked(i):
                self.queue.remove(i)
                return i
        return None

    def _spawn(self, idx, **kw):
        self._assign(idx)

        def work():
            try:
                self.run_account(idx, **kw)
            except Exception:
                log.error("Luong may %d loi: %s", idx, traceback.format_exc())
            finally:
                getattr(self, "_assigned", {}).pop(idx, None)
                self._busy.pop(idx, None)
                self._wake.set()
        th = threading.Thread(target=work, daemon=True, name=f"#{idx}")   # ten luong hien trong log
        self._busy[idx] = th
        th.start()
        # bat 2 may cung luc nang may -> lech nhau vai giay
        self._stop.wait((self.store.cfg_for(self.base_cfg).get("schedule") or {}).get("parallel_stagger_s", 20))

    def _join_all(self):
        for th in list(self._busy.values()):
            th.join()

    # ---------- P8-3: dang nhap hen gio cho ca 7 may (chu du an 2026-11-24) ----------
    TIMED_WHY = "dang nhap hen gio"

    def _timed_cfg(self, idx=None):
        return W.wcfg(self.store.cfg_for(self.base_cfg, idx).get("warday"))

    def _timed_lasts(self, ids):
        out = {}
        for i in ids:
            c = self._timed_cfg(i)
            if c["enabled"] and c["timed_login"]:
                out[i] = scheduler._fnum(self.mem.fact(i, "timed_login_at"))
        return out

    def _timed_pending(self, now=None, exclude=None):
        """May bat auto chua nhan ruong trong khung dang mo (ke ca may dang ban), sap theo idx."""
        c = self._timed_cfg()
        if not (c["enabled"] and c["timed_login"]):
            return []
        ids = [i for i in self._auto_ids() if i != exclude]
        return W.timed_login_pending(now or time.time(), self._timed_lasts(ids), c["timed_login_windows_utc"])

    def _timed_ready(self, now=None):
        """May cho nhan ma DANG RANH va chua thu qua 2 lan trong khung nay -> co the bat luot ngan."""
        now = now or time.time()
        w = W.login_window(now, self._timed_cfg()["timed_login_windows_utc"])
        tries = getattr(self, "_timed_tries", {})
        return [i for i in self._timed_pending(now) if not self._blocked(i) and w and tries.get((i, w[0]), 0) < 2]

    def _timed_spawn(self, now=None):
        """Khung dang mo: may cho nhan + ranh -> luot NGAN (ruong truoc, roi warday/notify/rewards neu con thoi gian).
        -> True neu da bat may."""
        now = now or time.time()
        if not self._timed_cfg().get("timed_login_short", True):    # 11/12 (chu du an): bo luot ngan - ruong nhan trong luot thuong
            return False
        ready = self._timed_ready(now)
        if not ready:
            return False
        i = ready[0]
        w = W.login_window(now, self._timed_cfg()["timed_login_windows_utc"])
        self._timed_tries = getattr(self, "_timed_tries", {})
        self._timed_tries[(i, w[0])] = self._timed_tries.get((i, w[0]), 0) + 1
        cfg = self.store.cfg_for(self.base_cfg, i)
        steps = [n for n in self._timed_cfg(i)["timed_login_steps"] if cfg["modules"].get(n)]
        if scheduler.builder_idle_now(self.mem, i, cfg)[0]:   # P13e-3: tho ranh -> gop xay vao luot ngan (khong cho vong sau)
            steps += [n for n in scheduler.FORCE_BUILD if cfg["modules"].get(n) and n not in steps]
        # P13l: may nha chinh thap -> Tinh bao ca trong luot ngan (cuoi hang doi, con thoi gian moi chay)
        steps = scheduler.with_intel_step(self.mem, i, steps, [n for n, on in cfg["modules"].items() if on],
                                          [*steps, "intel"], cfg, now)
        log.info("Dang nhap hen gio: ghe may %d (luot ngan: ruong -> %s), con cho %s", i, ",".join(steps) or "-",
                 ",".join(str(x) for x in ready[1:]) or "-")
        self.store.runner(state="running")
        self._spawn(i, modules=set(steps), why=self.TIMED_WHY, mode="timed")
        return True

    def _timed_report(self, now=None):
        """Khung vua dong (trong luc runner chay): may nao lo khung -> canh bao. -> [idx lo khung]."""
        now = now or time.time()
        c = self._timed_cfg()
        if not (c["enabled"] and c["timed_login"]):
            return []
        w = W.last_closed_window(now, c["timed_login_windows_utc"])
        if w is None or w[1] <= getattr(self, "_t_started", now) or getattr(self, "_timed_reported", None) == w[0]:
            return []
        self._timed_reported = w[0]
        miss = W.timed_login_missed(w[0], self._timed_lasts(self._auto_ids()))
        if miss:
            log.warning("Dang nhap hen gio: may %s LO khung %s UTC (khong nhan duoc ruong the luc)",
                        ",".join(str(i) for i in miss), time.strftime("%H:%M", time.gmtime(w[0])))
        else:
            log.info("Dang nhap hen gio: khung %s UTC du may", time.strftime("%H:%M", time.gmtime(w[0])))
        return miss

    def _timed_wait_cap(self, now, wait):
        """Ngu khong qua luc mo khung ke tiep (vong fixed nghi 30 phut co the trum dau khung)."""
        if not self._timed_cfg().get("timed_login_short", True):
            return wait
        s = W.next_window_start(now, self._timed_cfg()["timed_login_windows_utc"])
        return wait if s is None else max(1.0, min(wait, s - now + 1))

    def _timed_due(self, idx, cfg):
        return scheduler.timed_login_due(self.mem, idx, cfg, time.time())

    def _timed_claim(self, ctx, idx, cfg):
        """Nhan ruong "Dang nhap hen gio" NGAY (dau luot ngan / buoc ke tiep cua luot dai). Chua qua delay dau khung
        -> cho toi luc do. Ghi fact timed_login_at (1 lan / khung; buoc notify van quet tab Hoat dong lan nua)."""
        c = W.wcfg(cfg.get("warday"))
        now = time.time()
        w = W.login_window(now, c["timed_login_windows_utc"])
        if w is None:
            return 0
        wait = w[0] + c["timed_login_delay_min"] * 60 - now
        if wait > 0:
            self._stop.wait(min(wait, 300))
        self._check()
        n = 0
        try:
            n = notify.timed_login_chest(ctx)
        except Exception as e:   # khong lam hong luot ghe
            log.warning("Dang nhap hen gio may %d: loi %s", idx, e)
            try:
                ctx.ensure_city()
            except Exception:
                pass
        self.mem.set_fact(idx, "timed_login_at", time.time())
        log.info("Dang nhap hen gio may %d (khung %s UTC): %s", idx, time.strftime("%H:%M", time.gmtime(w[0])),
                 "da nhan ruong" if n else "khong thay ruong (notify se quet lai)")
        return n

    def effective_settings(self):
        """Gia tri DANG DUNG (config.yaml + settings.json trong bo nho tien trinh nay). A-REL-4: data/settings.json
        tren dia co the khac gia tri tien trinh web dang giu (2026-11-21: file ghi parallel 1, log ghi 2)."""
        cfg = self.store.cfg_for(self.base_cfg)
        sc = cfg.get("schedule") or {}
        return {"mode": sc.get("mode", "fixed"), "parallel": self._parallel(),
                "max_running": rollout.max_running(cfg["ldplayer"].get("max_running", 2)),
                "agent": "bat" if rollout.agent_switch(cfg) else "tat",
                "wait_scale": (cfg.get("speed") or {}).get("wait_scale", 1.0)}

    def _log_settings(self):
        cur = self.effective_settings()
        if cur != getattr(self, "_last_settings", None):
            log.info("Cau hinh hieu luc: %s", " ".join(f"{k}={v}" for k, v in cur.items()))
            self._last_settings = cur

    def _loop(self):
        log.info("Runner bat dau (%d may song song)", self._parallel())
        prune.start(lambda: self.store.cfg_for(self.base_cfg))      # 20/12: tu don anh log cu
        self._log_settings()
        if self.store.cfg_for(self.base_cfg).get("schedule", {}).get("mode", "fixed") in ("smart", "agent"):
            return self._loop_smart()
        try:
            while not self._stop.is_set():
                self._log_settings()
                t0 = time.time()
                ids = self._auto_ids()
                todo = list(ids)
                while (todo or self.queue or self._busy or self._timed_ready()) and not self._stop.is_set():
                    self.queue.extend(self._siphon_due())   # 05/12: hut tai nguyen cho gui / thu quan -> ghe ngay
                    self._timed_report()
                    while (len(self._busy) < self._parallel() and (self.queue or todo or self._timed_ready())
                           and not self._stop.is_set()):
                        if not self.queue and self._timed_spawn():   # P8-3: khung Dang nhap hen gio -> luot ngan truoc
                            continue
                        todo = [i for i in todo if i not in self._busy]
                        idx = self._take()
                        if idx is None:
                            idx = next((i for i in todo if not self._blocked(i)), None)
                        if idx is None:
                            break
                        if idx in todo:
                            todo.remove(idx)
                        self._spawn(idx)
                    self._wake.clear()
                    if self._busy and not self._stop.is_set():
                        self._wake.wait(10)
                self._join_all()
                if self._stop.is_set():
                    break
                cfg = self.store.cfg_for(self.base_cfg)
                pause = cfg["cycle"].get("pause_between_cycles_min", 30) * 60
                self.store.runner(state="waiting", cycle_done=time.time(), next_cycle=time.time() + pause,
                                  cycle_min=round((time.time() - t0) / 60, 1))
                log.info("Xong 1 vong %d tai khoan - nghi %d phut", len(ids), pause // 60)
                self._wake.clear()
                if not (self._stop.is_set() or self.queue):  # Dung / Chay ngay bam luc dang chay: khong ngu
                    self._wake.wait(self._timed_wait_cap(time.time(), pause))  # P8-3: thuc dung dau khung hen gio
                if not self._stop.is_set():
                    self.store.runner(state="running")
        finally:
            self._join_all()
            self.store.runner(state="stopped")
            log.info("Runner da dung")

    # ---------- vong lap theo lich (schedule.mode = smart) ----------
    def _auto_ids(self):
        """May trong vong tu dong: bat auto va KHONG o che do hoc mau (may hoc mau chi chay khi bam Chay ngay)."""
        from bot import demo
        shared = self.store.cfg_for(self.base_cfg)
        return [i for i in self.base_cfg["instances"] if self.store.inst(i).get("enabled", True)
                and not accounts.conflict(shared, i)
                and not demo.is_manual(self.store.cfg_for(self.base_cfg, i))
                # 05/12: may dang hut tai nguyen (quan dang cam trai cho #1 danh) tam dung toi khi bam Thu quan ve
                and not siphon.paused(self.store, getattr(self, "mem", None), self.store.cfg_for(self.base_cfg, i), i)
                and not self._main_off(i)]

    def plan_visits(self, now=None):
        ids = self._auto_ids()
        return scheduler.decide(self.mem, ids, [n for n, _ in ORDER],
                                lambda i: dict(self.store.cfg_for(self.base_cfg, i)["modules"]),
                                lambda i: self.store.cfg_for(self.base_cfg, i), now)

    def _close_idle_games(self, visits, now):
        """26/12 (chu du an): khong tai khoan nao co viec -> TAT GAME (am force-stop, khong dung du lieu, may ao de bat)
        cho toi luot ke. Chi tat game do luot ghe cua bot de mo, moi luot 1 lan (chu du an mo tay sau do thi de yen)."""
        left = getattr(self, "_left_open", None)
        if not left:
            return
        sc = self.store.cfg_for(self.base_cfg)["schedule"]
        soon = float(sc.get("idle_close_min", 3) or 0) * 60
        if not soon or self.queue:
            return
        need = sum(1 for v in visits if v.idx not in self._busy and v.at <= now + soon)
        used = self.busy_vms() | set(getattr(self, "_held", None) or {})
        for vm in sorted(set(left) - used)[need:]:
            dev, pkg = left.pop(vm)
            try:
                dev.force_stop(pkg)
                nxt = min((v.at for v in visits if v.idx not in self._busy), default=None)
                log.info("May #%d: khong tai khoan nao co viec -> tat game%s", vm,
                         time.strftime(", luot ke %H:%M", time.localtime(nxt)) if nxt else "")
            except Exception as e:      # noqa: BLE001 - tat game hong khong duoc lam chet vong lap
                log.warning("May #%d: khong tat duoc game: %s", vm, e)

    def _agent_event(self, idx):
        """Lan ghe theo lich cu cua may agent: su kien agent den han thi lam luon trong lan ghe nay."""
        if not self.agent:
            return None
        try:
            return self.agent.visit_event(idx)
        except Exception as e:
            log.warning("Agent: khong doc duoc su kien may %d: %s", idx, e)
            return None

    def _loop_smart(self):
        log.info("Lap lich theo tri nho (schedule.mode=smart)")
        try:
            while not self._stop.is_set():
                self._log_settings()
                free = len(self._busy) < self._parallel()
                if free:
                    self.queue.extend(self._siphon_due())   # 05/12: hut tai nguyen cho gui / thu quan -> ghe ngay
                idx = self._take() if free else None
                if idx is not None:  # "Chay ngay": chay du moi buoc, bo qua lich
                    self._spawn(idx, why="chay ngay")
                    continue
                now = time.time()
                self._timed_report(now)
                if free and self._timed_spawn(now):   # P8-3: khung Dang nhap hen gio -> luot ngan cho may chua nhan
                    continue
                visits = [v for v in self.plan_visits(now) if not self._blocked(v.idx)]
                for v in visits:
                    self.store.update(v.idx, next_visit=v.at, next_why=v.why)
                due = self._keep_for_mains([v for v in visits if v.at <= now], now) if free else []
                if due:
                    v = self._pick_due(due)  # tre han lau nhat truoc (tai khoan moi nhuong may cho nguoi cho lau)
                    log.info("Lich: ghe may %d (%s) - buoc %s", v.idx, v.why, ",".join(v.steps))
                    self.store.runner(state="running")
                    self._spawn(v.idx, modules=set(v.steps) if not v.full else None, why=v.why, mode="smart",
                                agent_event=self._agent_event(v.idx))
                    continue
                cfg = self.store.cfg_for(self.base_cfg)
                nxt = min((v.at for v in visits), default=now + 900)
                if free:
                    self._close_idle_games(visits, now)
                wait = max(30, min(nxt - now, scheduler.sched_cfg(cfg)["idle_check_min"] * 60))
                wait = self._timed_wait_cap(now, wait)
                if self._busy:
                    wait = min(wait, 15)  # may xong se danh thuc (_wake) - van xem lai lich thuong xuyen
                else:
                    self.store.runner(state="waiting", next_cycle=nxt, cycle_done=now)
                self._wake.clear()
                if not (self._stop.is_set() or any(not self._blocked(i) for i in self.queue)):
                    self._wake.wait(wait)
        finally:
            self._join_all()
            self.store.runner(state="stopped")
            log.info("Runner da dung")

    def _keep_for_mains(self, due, now):
        """01/01: quanh 0h UTC ngay dua chua san 1 may trong cho moi tai khoan chinh chua vao game -> farm cho."""
        cfg_for = lambda i: self.store.cfg_for(self.base_cfg, i)  # noqa: E731
        keep = gather_race.waiting_mains(self.mem, self._auto_ids(), cfg_for, now) - set(self._busy)
        if not keep or self._parallel() - len(self._busy) > len(keep):
            return due
        return [v for v in due if v.idx in keep]

    def _pick_due(self, due):
        """Chon luot ghe trong cac luot da den han (sap theo gio hen) -> scheduler.pick_due."""
        ends = {v.idx: scheduler.last_visit_end(self.mem, v.idx) or 0 for v in due}
        new = {v.idx for v in due
               if hqlevel.unfinished(self.mem.fact(v.idx, "tutorial_done"), self.mem.fact(v.idx, "hq_level"))}
        cfg = self.store.cfg_for(self.base_cfg)
        shared, now = accounts.members(cfg), time.time()
        exposed = {v.idx for v in due if scheduler.war_uncovered(self.mem, v.idx, self.store.cfg_for(self.base_cfg, v.idx), now)}
        got = scheduler.pick_due(due, ends, new, lambda i: "chung" if i in shared else i, siphon.mains(cfg), exposed)
        if got is not due[0] and got.idx in siphon.mains(cfg):
            log.info("Lich: tai khoan chinh #%d len truoc (%d tai khoan cho sau)", got.idx, len(due) - 1)
        return got

    def _builder_idle_now(self, ctx):
        """So tho dung duoc dang ranh (doc hang cho xay tren thanh pho) -> (ranh, (dang xay, tong)) | (None, None)."""
        ctx.wd_reset(120)            # ngoai vong buoc: dung de gioi han gio cua buoc truoc danh Stuck
        recent = getattr(ctx, "recent_frame", None)
        idle, b = build.builder_state(ctx, recent(1.0) if recent else None)
        if b is None:
            ctx.ensure_city()
            idle, b = build.builder_state(ctx)
        if b is not None:
            self.mem.set_fact(ctx.dev.idx, "builders_busy", b[0])
        return idle, b

    def _fill_builders(self, ctx, cfg, allowed, fs, t_visit, after, ret):
        """P13f-2: sau buoc `after` (tra `ret`) - tho RANH -> ten cac buoc xay can chay NGAY truoc buoc ke (hoac [])."""
        if time.time() - t_visit > (cfg.get("drain") or {}).get("max_visit_min", 30) * 60 + 600:
            return []
        if build.finished(ctx):      # chu du an 19/12: farm toi gioi han nha chinh -> tho ranh cung khong xay
            return []
        if hqplan.holding(ctx) and hqplan.lab_now(ctx) != "ready":      # 20/12: nha chinh cho tai nguyen (da biet so can, chua du) -> chen xay cung khong bam duoc
            return []
        try:
            idle, b = self._builder_idle_now(ctx)
            if b is None:
                return []
            gained = (after not in builders_dom.FILL_STEPS and drain.worked(ret)
                      and "upgrade" in drain.UNLOCKS.get(after, ()))
            if not fs.decide(b[0], idle, getattr(ctx, "builds_started", 0), gained):
                return []
        except (Exception, Stuck) as e:   # khong de loi doc hang cho lam hong luot ghe
            log.warning("Tho ranh: loi %s", e)
            return []
        steps = [n for n in builders_dom.FILL_STEPS if allowed.get(n)]
        if steps:
            log.info("Tho ranh sau buoc %s: %d/%d dang xay, con %d ranh -> xay NGAY (%s) [lan %d]", after, b[0], b[1],
                     idle, ",".join(steps), fs.rounds)
        return steps

    def defend_now(self, idx):
        """Nut 'Bat khien' tren web: chay rieng may nay, chi phong thu (ep) + quan sat."""
        self._forced = getattr(self, '_forced', set()) | {idx}
        self.run_now(idx)

    def _main_off(self, idx):
        """14/12: dang hut -> tai khoan chinh do chu du an dang nhap tren dien thoai -> ly do bot khong ghe | None."""
        return siphon.main_off(self.store, self.store.cfg_for(self.base_cfg, idx), idx, self.base_cfg.get("instances") or [])

    def siphon_start(self, ids):
        """Nut tong 'Hut tai nguyen' (chu du an 05/12): may chon -> go, xep ghe lan luot (gui het quan ra)."""
        go = siphon.start(self.store, self.store.cfg_for(self.base_cfg), ids)
        threading.Thread(target=self._release_main, daemon=True, name="siphon-main").start()
        self.run_many(go)
        return go

    def _release_main(self):
        """14/12 (chu du an tu dang nhap tai khoan chinh bang dien thoai): may chung dang mo game bang tai khoan chinh
        (va khong co luot ghe nao tren may do) -> tat game (am force-stop, khong dung du lieu) de khong da phien dien
        thoai. Luot dang chay tren tai khoan chinh tu dung o buoc ke tiep (run_account)."""
        cfg = self.store.cfg_for(self.base_cfg)
        for main in siphon.mains(cfg):
            code = accounts.members(cfg).get(main)
            vm = self.vm_now(main) if code else main          # 24/12: may dang giu tai khoan chinh
            if vm is None:
                continue
            try:
                if main in self._busy or vm not in self.ld.running() or vm in self.busy_vms():
                    continue
                pkg = cfg["ldplayer"].get("game_package")
                dev = Device(cfg["ldplayer"]["adb"], main, _serial(cfg, vm), **({} if vm == main else {"vm": vm})).configure(cfg["ldplayer"])
                if code and accounts.current(accounts.Host(dev, pkg), accounts.store_from(cfg)) != code:
                    continue        # may chung dang giu tai khoan khac -> khong dung
                if pkg and dev.app_alive(pkg):
                    dev.force_stop(pkg)
                    log.info("Hut tai nguyen: tat game tai khoan chinh #%d tren may #%d (chu du an dang nhap bang dien thoai)",
                             main, vm)
            except Exception as e:
                log.warning("Hut tai nguyen: khong tat duoc game tai khoan chinh: %s", e)

    def siphon_stop(self):
        """Nut tong lan 2 'Thu quan ve': may out -> back, xep ghe (thu quan ve roi chay du vong)."""
        back = siphon.stop(self.store, list(self.base_cfg["instances"]))
        self.run_many(back)
        return back

    def _siphon_due(self):
        """05/12: may cho gui quan (go) / thu quan (back) chua ban -> ghe ngay, truoc lich (lan ghe hong vi game khong
        mo thi giu trang thai, toi da siphon.GO_TRIES lan). 07/12: may out qua siphon.resend_min phut -> ghe gui lai quan
        thu thap da ve."""
        mem, out = getattr(self, "mem", None), []
        for i in self.base_cfg["instances"]:
            if i in self._busy or i in self.queue:
                continue
            if siphon.phase(self.store, i) in (siphon.GO, siphon.BACK):
                out.append(i)
            elif siphon.resend_due(self.store, mem, self.store.cfg_for(self.base_cfg, i), i):
                self.store.update(i, **{siphon.SENT_KEY: time.time()})   # may khong bat duoc cung doi resend_min
                out.append(i)
        return out

    def run_many(self, ids):
        """Nhu run_now cho nhieu may. Auto dang tat: chay LAN LUOT trong 1 luong (khong vuot 2 may cung luc)."""
        ids = list(ids)
        if not ids:
            return
        if self.running:
            for i in ids:
                self.run_now(i)
            return
        self._stop.clear()

        def seq():
            self.store.runner(state="single", since=time.time())
            try:
                for i in ids:
                    if self._stop.is_set():
                        break
                    self.run_account(i)
            finally:
                self.store.runner(state="stopped")
        self.thread = threading.Thread(target=seq, daemon=True, name="siphon-seq")
        self.thread.start()

    @staticmethod
    def _step_limit(cfg, name):
        """Gioi han thoi gian 1 buoc (giay) theo watchdog.step_max_min / step_max_override."""
        wd = cfg.get("watchdog", {})
        m = (wd.get("step_max_override") or {}).get(name, wd.get("step_max_min", 20))
        return m * 60 if m else None

    def _wait_game(self, ctx, cfg, pkg=None, retried=False):
        """Cho game vao man choi: toi thieu launch_min_wait giay, roi xem man hinh moi 2 s - thay thanh pho / ban do /
        popup / hoi thoai la lam viec ngay (truoc day ngu co dinh launch_wait 45 s). Toi da launch_wait; con o man tai thi
        cho toi load_max_s, mo lai game 1 lan, van ket -> bo luot (31/12: het gio thi lang le chay cac buoc tren man tai 0%)."""
        from bot import screens
        lc = cfg["ldplayer"]
        t0, cap = time.time(), lc.get("launch_wait", 45)
        first = min(cap, lc.get("launch_min_wait", 15))
        time.sleep(first / 3)
        if pkg and not ctx.dev.app_alive(pkg):       # 26/12: lenh runapp khong an -> biet sau 5 s, khong cho het 15 s
            log.info("Game chua mo -> mo bang ADB")
            ctx.dev.start_app(pkg)
        time.sleep(first * 2 / 3)
        relaunched, scr = 0, None
        load_max = max(cap, lc.get("load_max_s", 120))
        while time.time() - t0 < cap or (scr == "loading" and time.time() - t0 < load_max):
            if hasattr(ctx, "check_yield"):
                ctx.check_yield()
            # 2 may bat cung luc: lenh runapp den luc Android chua san sang -> game khong mo (#2, #3 2026-11-20 21:08)
            if pkg and relaunched < 3 and not ctx.dev.app_alive(pkg):
                log.info("Game chua mo sau %.0f s -> mo lai bang ADB", time.time() - t0)
                ctx.dev.start_app(pkg)
                relaunched, t0 = relaunched + 1, time.time()
                time.sleep(min(cap, lc.get("launch_min_wait", 15)))
                continue
            try:
                scr, det = screens.identify(ctx.dev.screencap(tries=1), ctx.v)
            except Exception:
                scr, det = None, None
            if getattr(ctx.dev, "dead", False):   # A-OPT-3: may treo -> khong cho het launch_wait
                raise RuntimeError("May khong phan hoi luc mo game (khong chup duoc man hinh) - bo luot may nay")
            if det and det[0] == "common/anr_wait":   # Android treo giao dien -> "Wait", chua phai game san sang
                log.warning("Android bao ung dung khong phan hoi luc mo game -> bam Wait")
                ctx.dev.tap(det[1][0], det[1][1])
            elif scr in ("city", "world", "popup", "reward", "dialog", "exit_dialog"):
                log.info("Game san sang sau %.0f s (%s)", time.time() - t0, scr)
                return
            time.sleep(2)
        if scr != "loading":
            return
        if retried or not pkg:
            raise RuntimeError("Game ket o man tai qua %.0f s (mang / may chu game) - bo luot may nay" % load_max)
        log.warning("Game ket o man tai qua %.0f s -> mo lai game 1 lan", load_max)
        ctx.dev.force_stop(pkg)
        time.sleep(3)
        self.ld.runapp(_vm(self, ctx.dev.idx), pkg)
        self._wait_game(ctx, cfg, pkg, retried=True)

    def _restart_game(self, ctx, idx, pkg, cfg):
        """Ket: dung game (force-stop, KHONG xoa du lieu) -> mo lai -> dong popup."""
        self.store.update(idx, step="khoi dong lai game", watchdog_restarts=self.store.inst(idx).get("watchdog_restarts", 0) + 1)
        ctx.dev.force_stop(pkg)
        time.sleep(3)
        self.ld.runapp(_vm(self, idx), pkg)
        self._wait_game(ctx, cfg, pkg)
        ctx.wd_reset(300)
        ctx.close_popups(rounds=10, settle=3)

    def _recover_device(self, ctx, idx, pkg, cfg, done, name):
        """P9-1: may treo (screencap hong ca sau khi do lai dia chi). ldconsole list2 -> may khong chay: bat lai;
        dang chay ma treo: quit + launch. Roi cho ADB, mo game, dong popup. KHONG pm clear / uninstall / xoa du lieu.
        -> True neu may chup duoc man hinh tro lai (runner chay tiep buoc ke tiep)."""
        rc = hang.recover_cfg(cfg)
        if not rc["enabled"]:
            return False
        try:
            running = _vm(self, idx) in self.ld.running()
        except Exception as e:
            log.warning("Cuu may #%d: ldconsole list2 loi %s", idx, e)
            running = True
        plan = hang.recover_plan(running, None, done, rc["max"])
        log.warning("May #%d treo o buoc %s (list2: %s) -> %s", idx, name, "dang chay" if running else "KHONG chay",
                    {"launch": "bat lai may", "reboot": "khoi dong lai may (khong xoa du lieu)",
                     "give_up": f"het luot cuu ({done}/{rc['max']})"}[plan])
        if plan == "give_up":
            return False
        st = self.store
        st.update(idx, step="khoi dong lai may treo", device_recovers=st.inst(idx).get("device_recovers", 0) + 1)
        try:
            if plan == "reboot":
                self.ld.quit(_vm(self, idx))
            if not self.ld.launch(_vm(self, idx)):
                log.error("Cuu may #%d: khong bat lai duoc", idx)
                return False
            boot = cfg["ldplayer"].get("boot_timeout", 120)
            if not ctx.dev.wait_ready(boot):
                log.error("Cuu may #%d: ADB khong tra loi sau %d s", idx, boot)
                return False
            ctx.dev.dead = False
            self.ld.runapp(_vm(self, idx), pkg)
            self._wait_game(ctx, cfg, pkg)
            ctx.wd_reset(300)
            ctx.close_popups(rounds=10, settle=3)
            ctx.shot()
        except (Exception, Stuck) as e:
            log.error("Cuu may #%d that bai: %s", idx, e)
            return False
        log.info("May #%d da chay lai sau khi treo -> tiep tuc (buoc %s: thu lai 1 lan neu chua thu)", idx, name)
        return True

    def _rescue_city(self, ctx, idx, pkg, cfg):
        """P13g-2: ket (khong ve duoc thanh pho) -> thu lan luot, dung o cach dau tien thanh cong: 1) Huy hop thoai
        thoat + dong popup roi di lai (goto lo phim Back / nut quay lai / ban do -> thanh pho); 2) khoi dong lai GAME
        (force-stop, KHONG xoa du lieu). -> True neu da o thanh pho."""
        ways = (("dong popup roi di lai", lambda: ctx.close_popups(rounds=6, settle=2)),
                ("khoi dong lai game", lambda: self._restart_game(ctx, idx, pkg, cfg)))
        for label, act in ways:
            try:
                ctx.wd_reset(300)
                log.warning("Cuu ket #%d: %s", idx, label)
                act()
                if ctx.goto("city", rounds=8):
                    log.info("Cuu ket #%d: da ve thanh pho (%s)", idx, label)
                    return True
            except (Exception, Stuck) as e:
                log.warning("Cuu ket #%d: %s loi %s: %s", idx, label, type(e).__name__, e)
        return False

    def _final_try(self, ctx, label, fn):
        """P13g-2: viec phu cuoi luot (khien / nhan qua / quet cham do) loi KHONG duoc lan sang buoc observe.
        May da khong chup duoc man hinh -> bo qua. -> ket qua cua fn | None."""
        if getattr(ctx.dev, "dead", False):
            return None
        try:
            return fn()
        except Exception as e:
            log.warning("%s: loi %s: %s", label, type(e).__name__, e)
        if not getattr(ctx.dev, "dead", False):
            try:
                ctx.ensure_city()
            except Exception as e:
                log.warning("%s: sau loi khong ve duoc thanh pho: %s: %s", label, type(e).__name__, e)
        return None

    def _recover_after_final(self, ctx, idx, pkg, cfg, done, name):
        """P13g-2 (#1 26/11 10:55): ADB hong luc quet cham do cuoi luot -> cuu may TRUOC roi van chay buoc `name`
        (observe) -> 1 neu da cuu duoc, 0 neu khong (buoc se loi va di theo duong P9-1 nhu cu)."""
        log.warning("May #%d khong chup duoc man hinh o viec cuoi luot -> cuu may truoc buoc %s", idx, name)
        return int(bool(self._recover_device(ctx, idx, pkg, cfg, done, name)))

    def _backoff(self, cfg, idx, name, res, note):
        """Loi/ket lien tiep -> tam bo buoc (chi co tac dung o che do smart). warn/miss khong tinh."""
        if name == "observe":
            return
        sc = cfg.get("schedule", {})
        if res in ("err", "stuck"):
            until = self.mem.step_failed(idx, name, note, sc.get("backoff_base_min", 30), sc.get("backoff_cap_h", 6))
            log.info("Buoc %s loi -> tam bo toi %s (che do smart)", name, time.strftime("%H:%M", time.localtime(until)))
        elif res == "ok":
            self.mem.step_ok(idx, name)

    def _idle_backoff(self, cfg, idx, name, res, ret):
        """P1: buoc tra 0 lien tiep -> gian chu ky (bot.stepgate, luu fact idle:<buoc> theo may + state.json)."""
        try:
            until = stepgate.record(self.mem, idx, name, res, ret, cfg)
            if until:
                log.info("Buoc %s tra 0 %d lan lien tiep -> gian chu ky toi %s", name,
                         stepgate.idle_state(self.mem, idx, name).get("zeros", 0),
                         time.strftime("%H:%M", time.localtime(until)))
            self.store.update(idx, idle_backoff=stepgate.snapshot(self.mem, idx, cfg))
        except Exception as e:   # tri nho loi khong duoc lam hong lan ghe
            log.warning("stepgate: %s", e)

    # du kien module dang ghi rai rac trong state.json -> chep sang tri nho (A1) sau moi lan ghe
    FACT_KEYS = ("hq_level", "tutorial_done", "mainquest_need_power", "mainquest_block_reason", "name",
                 "tutorial_need_power", "tutorial_wait_until")

    @staticmethod
    def facts_to_copy(state, known, keys):
        """Du kien trong state.json can chep sang memory.db: CHI khi chua co hoac gia tri khac (A-FIX-2).
        Chep lai gia tri cu se dat seen_at = bay gio -> du lieu cu bi coi la moi (vd read_hq khong bao gio doc
        lai cap nha chinh vi 'vua thay' < 6 gio)."""
        out = {}
        for k in keys:
            if k not in state:
                continue
            v = json.loads(json.dumps(state[k], default=str))   # so sanh dang da luu (JSON)
            if k == "hq_level" and hqlevel.lowers(v, known.get(k)):
                continue        # P13i: chep state -> tri nho khong duoc ha cap nha chinh (bot/hqlevel.py)
            if k not in known or known[k] != v:
                out[k] = state[k]
        return out

    def _remember_facts(self, idx):
        try:
            for k, v in self.facts_to_copy(self.store.inst(idx), self.mem.facts(idx), self.FACT_KEYS).items():
                self.mem.set_fact(idx, k, v)
        except Exception as e:
            log.warning("Khong chep duoc du kien sang tri nho: %s", e)

    @staticmethod
    def _late_popups(ctx, name):
        """Chu du an 11/12 (#3 khong tat bang "Gift Bag of First Purchase"): close_popups chi chay 1 lan luc vao game (settle 3 s),
        popup hien tre hon (Welcome Back, goi lan dau...) che icon -> intel / alliance "khong thay icon", reddots "cham khong doi
        man" nhieu buoc. Truoc moi buoc: thay nut X / dong popup ma khong phai thanh pho -> dong (toi da 4 vong)."""
        try:
            img = ctx.shot()
            if ctx.is_home(img) or not any(ctx.v.find(img, c) for c in ctx.POPUP_CLOSERS):
                return
            log.info("Popup dang che man hinh truoc buoc %s -> dong", name)
            ctx.save_debug("late_popup")
            ctx.close_popups(rounds=4, img=img)
        except Stop:
            raise
        except (Exception, Stuck) as e:
            log.debug("late popup: %s", e)

    @staticmethod
    def _follow_guide(ctx):
        """Sau 1 buoc: game dang hien huong dan (ban tay / V / o do) -> lam theo ngay (tutorial.follow), khong de
        chu du an phai cham tay. Tran thua da ghi nho -> khong danh (quests._battle_blocked)."""
        try:
            if tutorial.follow_off(ctx):
                return
            recent = getattr(ctx, "recent_frame", None)
            img = recent(0.6) if recent else None
            why = tutorial.guide_visible(ctx.v, img if img is not None else ctx.shot(), guide_tile.blocked_by(ctx))
            if not why:
                return
            from bot.modules import quests as _q
            log.info("Huong dan cua game dang hien (%s) -> lam theo", why)
            cap = tutorial.follow_cap(ctx)
            if cap > tutorial.FOLLOW_STEPS and hasattr(ctx, "wd_reset"):   # follow dai: dung gio cua buoc tan thu
                ctx.wd_reset(Runner._step_limit(ctx.cfg, "tutorial"))
            r = tutorial.follow(ctx, max_steps=cap,
                                no_battle=getattr(ctx, "tutorial_lost", False) or _q._battle_blocked(ctx))
            log.info("Lam theo huong dan: %s", r)
            ctx.ensure_city()
        except Stop:
            raise
        except (Exception, Stuck) as e:
            log.warning("Lam theo huong dan loi: %s", e)

    @staticmethod
    def _verdict(ctx, name, res, ret, b0):
        """C1 (docs/strategy/ml-chinh-xac.md): cham lan chay buoc theo muc tieu -> cot verdict / taps / goal cua runs.
        Loi -> {} (khong bao gio lam hong luot)."""
        try:
            from aowbot.domain import stepgoal
            goals, taps = ctx.goal_take()
            built = getattr(ctx, "builds_started", 0) - b0
            if built > 0:
                goals["build"] = goals.get("build", 0) + built
            return {"verdict": stepgoal.judge(name, res, ret, taps, goals), "taps": taps, "goal": goals}
        except Exception as e:
            log.debug("verdict %s: %s", name, e)
            return {}

    def _load_account(self, dev, vm, pkg, cfg, code):
        """_load_account_once + 28/12: Android cua LDPlayer thinh thoang treo roi tu khoi dong lai ngay luc doi tai khoan
        (3 lan / ngay, ca 2 may; truoc day bao "sai checksum", bo luot va tat may) -> cho may len lai, lam lai 1 lan.
        Tai khoan la / kho hong thi khong thu lai."""
        host = accounts.Host(dev, pkg)
        boot = host.boot_id()
        try:
            swapped = self._load_account_once(host, dev, vm, cfg, code)
            if not boot or host.boot_id() == boot:
                return swapped
            why = "vua nap xong"
        except Exception as e:      # noqa: BLE001 - chi nuot khi may / ADB hong
            if not isinstance(e, (accounts.LinkError, subprocess.TimeoutExpired)) and host.boot_id() == boot:
                raise
            why = str(e)[:120]
        log.warning("May #%d: Android tu khoi dong lai / mat ket noi luc doi tai khoan (%s) -> cho may len, nap lai", vm, why)
        dev.reconnect()
        if not dev.wait_ready(cfg["ldplayer"].get("boot_timeout", 120)):
            raise RuntimeError("may khong len lai sau khi tu khoi dong lai")
        time.sleep(3)               # dich vu pm / su len sau boot_completed 1 chut
        self._load_account_once(host, dev, vm, cfg, code)
        return True

    def _load_account_once(self, host, dev, vm, cfg, code):
        """May dung chung: dam bao dung tai khoan `code` dang o tren may. May de bat lien tuc: dang bat ma mat root
        (mo tay / LDPlayer xoa cau hinh) -> tat, bat root, bat lai. Dung tai khoan roi thi khong khoi dong lai game.
        -> True neu vua doi dinh danh."""
        if not self._has_root(host, dev):
            log.warning("May #%d dang chay khong co root -> tat va bat lai", vm)
            self.ld.quit(vm)
            self.ld.ensure_root(vm)
            if not (self.ld.launch(vm) and dev.wait_ready(cfg["ldplayer"].get("boot_timeout", 120))):
                raise RuntimeError("Khong bat lai duoc may sau khi bat root")
        store = accounts.store_from(cfg)
        if accounts.current(host, store) == code:
            host.enable()           # luot truoc hong giua chung co the de game bi khoa
            log.info("Tai khoan %s tren may #%d: dang co san", code, vm)
            return False
        accounts.switch(host, store, code)
        log.info("Tai khoan %s tren may #%d: da nap", code, vm)
        return True

    @staticmethod
    def _has_root(host, dev):
        """ADB chap chon lam 'su -c id' tra rong -> ket noi lai va hoi lai, khong tat may vi 1 lan hong."""
        for k in range(ROOT_TRIES):
            if "uid=0" in host.su("id"):
                return True
            if k + 1 < ROOT_TRIES:
                getattr(dev, "reconnect", lambda: None)()
                time.sleep(2)
        return False

    def run_account(self, idx, modules=None, why=None, mode="fixed", agent_event=None):
        from bot import demo
        cfg = self.store.cfg_for(self.base_cfg, idx)
        demo_mode = demo.is_demo(cfg)
        enabled = dict(cfg["modules"])
        if modules is not None:
            enabled = {k: (k in modules) for k, _ in ORDER}
        # --modules tren dong lenh (why None) = chu du an muon chay dung buoc do -> khong qua stepgate
        explicit = modules is not None and why is None
        short = mode == "timed"         # P8-3: luot NGAN trong khung Dang nhap hen gio
        tcfg = W.wcfg(cfg.get("warday"))
        t_visit0 = time.time()
        st = self.store
        st.update(idx, status="starting", step="bat may", started=time.time(), last_error=None)
        log.info("===== Instance %d =====", idx)
        visit = self.mem.visit_start(idx, why=why or ("modules" if modules else "cycle"), mode=mode)
        vres = "error"
        # A-MEAS-1: bo dem hieu nang cua lan ghe (cfg perf.enabled, mac dinh bat) -> bang perf theo buoc
        pf = perf.Perf() if (cfg.get("perf") or {}).get("enabled", True) else None
        if pf is not None and (cfg.get("perf") or {}).get("sleep_probe", True):
            perf.install_sleep_probe()          # 09/12: do cho CO DINH (time.sleep >= 0,2 s) theo file:dong
        perf.bind(pf)
        span = pf.span if pf else (lambda _k: contextlib.nullcontext())
        own = self._assign(idx)          # chay don (khong qua _spawn): tu chia may, tra o cuoi luot
        vm = _vm(self, idx)
        code = accounts.members(cfg).get(idx)       # tai khoan dung chung may -> doi dinh danh truoc khi mo game
        try:
            if self._main_off(idx):    # 14/12: dang hut -> chu du an dang nhap tai khoan chinh bang dien thoai
                log.info("Bo luot #%d: %s", idx, self._main_off(idx))
                raise Stop()           # 'stopped': khong mo may / game, khong ghi loi, may chung khong bi tat
            if self.held(idx):         # 21/12: may dang duoc giu de them tai khoan tu web
                log.info("Bo luot #%d: may #%d dang %s", idx, vm, self.held(idx))
                raise Stop()
            if code and idx not in getattr(self, "_assigned", {}):
                log.info("Bo luot #%d: khong co may ranh", idx)
                raise Stop()           # khong dung may mac dinh: may do co the dang chay tai khoan khac
            why_not = accounts.conflict(cfg, idx)
            if why_not:
                raise RuntimeError(why_not)
            if code and hasattr(self.ld, "heal_config"):
                self.ld.heal_config(vm)          # 25/12: may chung khong bao gio tat -> cau hinh mat thi khong ai sua
            root = self.ld.ensure_root(vm) if code else None
            with span("_launch"):
                launched = self.ld.launch(vm)
            if not launched:
                raise RuntimeError("Khong bat duoc instance")
            dev = Device(cfg["ldplayer"]["adb"], idx, _serial(cfg, vm), **({} if vm == idx else {"vm": vm})).configure(cfg["ldplayer"])
            dev.perf = pf
            with span("_adb_ready"):
                ready = dev.wait_ready(cfg["ldplayer"].get("boot_timeout", 120))
            if not ready and root == "set":
                # P14: lan bat dau tien sau khi bat root ADB co the cham / ket 'offline' -> ket noi lai roi cho them,
                # khong khoi dong lai may chi vi vua bat root
                log.warning("ADB #%d chua tra loi sau khi bat root -> ket noi lai, cho them", idx)
                dev.reconnect()
                with span("_adb_ready"):
                    ready = dev.wait_ready(cfg["ldplayer"].get("boot_timeout", 120))
            if not ready:
                # may 'dang chay' nhung ADB offline (#4/#0 2026-11-22: 5 lan lien tiep): khoi dong lai may 1 lan
                log.warning("ADB #%d khong tra loi sau %ds - khoi dong lai may", idx, cfg["ldplayer"].get("boot_timeout", 120))
                self.ld.quit(vm)
                if code:
                    self.ld.ensure_root(vm)
                if self.ld.launch(vm):
                    with span("_adb_ready"):
                        ready = dev.wait_ready(cfg["ldplayer"].get("boot_timeout", 120))
            if not ready:
                raise RuntimeError("ADB khong ket noi duoc")
            ctx = Ctx(dev, self.vision, cfg)
            ctx.store = st
            ctx.mem, ctx.visit = self.mem, visit
            if hasattr(ctx, "watch_yield"):      # 28/12: bam "Them tai khoan" -> ngat ngay giua buoc (Yielded)
                ctx.watch_yield(lambda: self.held(idx))
                ctx.check_yield()
            ctx.wd_enabled = cfg.get("watchdog", {}).get("enabled", True)
            # 04/12 (chu du an: bi danh chi co ~3 s): kiem tan cong tren MOI khung chup, giua buoc thi ngat ngay
            if hasattr(ctx, "arm_attack_watch"):
                ctx.arm_attack_watch(cfg.get("defense", {}).get("watch_every_shot", True))
            if demo_mode or (cfg.get("learn") or {}).get("watch_human", True):
                from bot.human import HumanWatch
                if not demo_mode:   # P9-1: chu cham tay lien tiep -> tam dung (hoc mau: bot von khong cham gi)
                    ctx.human_pause = hang.HumanPause.from_cfg(cfg)
                ctx.human = HumanWatch(ctx, cfg["ldplayer"]["adb"]).start()   # chup anh khi chu du an thao tac tay
            pkg = cfg["ldplayer"].get("game_package") or dev.find_package("warpath")
            if code:   # loi o day -> bo luot, KHONG mo game bang tai khoan khac
                st.update(idx, status="running", step="doi tai khoan")
                self._holding(vm, None)          # doi do dang thi coi nhu khong biet may dang giu gi
                with span("_switch"):
                    ctx.after_swap = self._load_account(dev, vm, pkg, cfg, code)
                self._holding(vm, idx)
            if hasattr(ctx, "check_yield"):
                ctx.check_yield()
            st.update(idx, status="running", step="mo game")
            getattr(self, "_left_open", {}).pop(vm, None)
            with span("_runapp"):
                self.ld.runapp(vm, pkg)
            with span("_wait_game"):
                self._wait_game(ctx, cfg, pkg)
            if demo_mode:              # hoc mau: bot KHONG cham gi, ke ca dong popup
                ctx.wd_enabled = False   # man dung yen la binh thuong -> watchdog khong duoc nem Stuck
                st.update(idx, step="hoc mau")
                n = demo.session(ctx, cfg, self._check, lambda t: st.update(idx, step=t))
                st.update(idx, status="idle", step=None, last_run=time.time(), last_demo=n)
                vres = "ok"
                return
            try:
                warday.sniff(ctx)    # bang thong bao phoi hop chien tranh co the bi dong popup nuot -> bat truoc
            except Exception as e:
                log.debug("warday.sniff: %s", e)
            with span("_popups"):
                ctx.close_popups(rounds=10, settle=3)
            if demo.mode_of(cfg) == demo.FOLLOW:     # lam theo mau: thay ca ORDER bang thao tac hoc tu chu du an
                from bot import imitate
                ctx.wd_enabled = False
                st.update(idx, step="lam theo mau")
                index = imitate.Index(imitate.load_demos(idx), imitate.stop_feats())
                log.info("Lam theo mau: %d thao tac mau cua may #%d", len(index), idx)
                res = imitate.follow(ctx, index, cfg, self._check, lambda t: st.update(idx, step=t))
                st.update(idx, status="idle", step=None, last_run=time.time(), last_follow=res)
                vres = "ok"
                return
            if pf:
                self.mem.log_perf(visit, idx, "_start", pf.drain())
            forced = idx in getattr(self, "_forced", set())
            if forced:
                self._forced.discard(idx)
                st.update(idx, step="phong thu")
                defense.run(ctx, force=True)
                enabled = {}  # bam tay "Bat khien": chi phong thu + quan sat
            try:          # hut tai nguyen (03/12): het cua so / can cu co khien -> thu quan trai ve truoc moi viec
                if siphon.phase(st, idx) == siphon.BACK and not ctx.dev.app_alive(pkg):
                    log.warning("Thu quan ve: game khong chay -> mo lai")
                    self._restart_game(ctx, idx, pkg, cfg)
                siphon.maybe_recall(ctx)
            except (Exception, Stuck) as e:
                log.warning("Thu quan trai: loi %s", e)
            try:          # 26/12: ngay chien tranh -> doi dang o mo ve sau 0h UTC thi goi ve ngay
                war_recall.run(ctx)
            except (Exception, Stuck) as e:
                log.warning("Goi quan ve truoc ngay chien tranh: loi %s", e)
            if not forced and not short and siphon.phase(st, idx) is None:
                try:      # 31/12: dua thu thap thu 2 tuan SVS -> gui chuyen cuoi dung gio / truc quanh 0h UTC
                    gather_race.visit_start(ctx)
                except (Exception, Stuck) as e:
                    log.warning("Dua thu thap: loi %s", e)
            hut = False
            if siphon.phase(st, idx) == siphon.GO:   # 05/12: nut tong -> may nay gui het quan ra roi tat
                forced = True
                st.update(idx, step="hut tai nguyen")
                if not ctx.dev.app_alive(pkg):   # 05/12 live #0 #2: game khong mo -> mo lai truoc (buoc thuong cung vay)
                    log.warning("Hut tai nguyen: game khong chay -> mo lai")
                    self._restart_game(ctx, idx, pkg, cfg)
                siphon.run(ctx)   # chua vao duoc game -> giu go, vong lap ghe lai (_siphon_due)
                enabled = {}  # bam tay "Hut tai nguyen": chi hut + quan sat
                hut = True
            elif siphon.phase(st, idx) == siphon.OUT:   # 07/12: may dang hut -> gui lai quan thu thap da ve
                forced = True
                st.update(idx, step="hut tai nguyen (gui lai)")
                if not ctx.dev.app_alive(pkg):
                    log.warning("Hut tai nguyen (gui lai): game khong chay -> mo lai")
                    self._restart_game(ctx, idx, pkg, cfg)
                siphon.resend(ctx)
                enabled = {}
                hut = True
            # 20/12 (#10 01:51 luot hut trong khung -> mat ruong hen gio): luot hut van nhan ruong, SAU khi da gui quan
            hut_ok = hut and siphon.phase(st, idx) == siphon.OUT
            if short or ((hut_ok or not forced) and self._timed_due(idx, cfg)):
                st.update(idx, step="dang nhap hen gio")
                with span("timed_login"):
                    self._timed_claim(ctx, idx, cfg)   # P8-3: ruong "Dang nhap hen gio" DAU TIEN
            restarts = 0
            recovers = 0  # P9-1: so lan da khoi dong lai may treo trong luot nay
            blind = 0  # so buoc lien tiep khong chup duoc man hinh (may treo du adb van 'device')
            lost = 0   # so buoc lien tiep goto() khong ve duoc thanh pho/ban do (vd canh tan thu toi den, #4 2026-11-19)
            rescues = 0  # P13g-2: so lan da cuu ket (dong popup / khoi dong lai game) trong luot nay
            queue = list(ORDER) + [("observe", observe)]
            idle0 = None
            # P14 (#10 08/12: luot lich khong xep tutorial -> chi observe): tan thu / chua biet cap nha chinh thi LUON chay
            # tan thu dau luot, ke ca luot ngan. Chi bo khi bam tay (forced) hoac chay --modules
            new_acc = (not forced and not explicit
                       and newbie(cfg["modules"].get("tutorial"), self.mem.fact(idx, "tutorial_done"),
                                  self.mem.fact(idx, "hq_level")))
            if new_acc:
                enabled["tutorial"] = True
            if not forced and not explicit:
                ctx.visit_deadline = newbie_deadline(t_visit0, self.mem.fact(idx, "tutorial_done"),
                                                     self.mem.fact(idx, "hq_level"))
            if not forced and not explicit and not short and not new_acc:
                hqlevel.check_hq_once(ctx)      # 19/12: cap nha chinh doc sai (25 -> 2) -> xac nhan lai 1 lan truoc khi xay
            if (cfg.get("priority") or {}).get("idle_first", True) and not forced and not short and not new_acc:
                try:   # o rong (tho 0/2, nghien cuu 0/1, huan luyen x/3) -> lam truoc (chu du an 2026-11-22)
                    ctx.ensure_city()
                    qs0 = queues.read(self.vision, ctx.shot(), observe.known_totals(ctx))
                    bq0 = qs0.get("build")
                    idle0 = drain.idle_slots(qs0, build.max_builders(ctx, bq0[1] if bq0 else None))   # P13e-1
                    if build.finished(ctx):
                        idle0 = [k for k in idle0 if k != "build"]
                    if idle0:
                        names = drain.prioritize([n for n, _ in ORDER], idle0, enabled)
                        by0 = dict(ORDER)
                        queue = [(n, by0[n]) for n in names] + [("observe", observe)]
                        log.info("Uu tien o rong %s: chay truoc %s", ",".join(idle0), ",".join(names[:6]))
                except Exception as e:   # khong de doc hang cho lam hong luot ghe
                    log.warning("Uu tien o rong: loi %s", e)
            byq = dict(queue)
            queue = [(n, byq[n]) for n in W.gather_last([n for n, _ in queue])]   # P7-1: gather luon cuoi luot
            if not forced and enabled.get("intel") and scheduler.intel_priority(self.mem, idx, cfg):
                # P13l: Tinh bao som (sau khien / xay khi tho ranh). Luot ngan: sau cac buoc nhan qua + xay
                names = [n for n, _ in queue]
                if short:
                    names = [n for n in names if n not in ("intel", "observe")] + ["intel", "observe"]
                else:
                    build_first = ("build" in idle0 if idle0 is not None
                                   else scheduler.builder_idle_now(self.mem, idx, cfg)[0])
                    names = drain.promote(names, "intel", build_first)
                    log.info("Uu tien Tinh bao (nha chinh %s): thu tu %s", self.mem.fact(idx, "hq_level"),
                             ",".join(n for n in names[:names.index("intel") + 1] if enabled.get(n)))
                queue = [(n, byq[n]) for n in names]
            if new_acc:   # chu du an 08/12: tan thu chay NGAY, khong de warday / doc hang cho dung truoc (~7 phut)
                queue = [(n, byq[n]) for n in tutorial_first([n for n, _ in queue])]
                log.info("Tai khoan con tan thu -> chay tan thu dau luot")
            if enabled.get("gather") and warday.gather_day(cfg) and not forced:
                log.info("Ngay thu thap: gather cuoi luot, gui het quan doan con lai")
            off = [n for n, _ in ORDER if not enabled.get(n) and n != "tutorial"]
            if off and not forced:   # P7-5: buoc tat trong cai dat may -> ghi ro (live #1: quests tat, bo qua im lang)
                # P13l: tach buoc tat that voi buoc lich khong xep vao luot (log 26/11 gop chung nen tuong bi tat)
                for label, names in (("Buoc dang tat (cai dat may / config)",
                                      [n for n in off if not cfg["modules"].get(n)]),
                                     ("Buoc khong nam trong luot nay (lich)",
                                      [n for n in off if cfg["modules"].get(n)])):
                    if names:
                        log.info("%s: %s", label, ",".join(names))
            ctx.quests_claim_only = False
            if not short and quest_rules.quests_mode(bool(enabled.get("quests")), cfg.get("quests"),
                                                     forced or explicit) == "claim":
                enabled["quests"] = True        # P7-5: tat 'quests' = khong xay theo "Den", van nhan thuong nhiem vu
                ctx.quests_claim_only = True
                log.info("Buoc quests tat -> chi nhan thuong nhiem vu (quests.claim_when_off)")
            qi, done, rerun = 0, {}, collections.Counter()
            retried = set()           # P12-6: buoc da thu lai sau khi cuu may treo
            drained = False
            # P13f-2: sau MOI buoc, tho ranh -> chen cac buoc xay truoc buoc ke (ke ca buoc khong nam trong luot lich)
            bc = cfg.get("build") or {}
            fill_state = builders_dom.FillState(int(bc.get("fill_rounds", 8)), int(bc.get("fill_retries", 2)))
            fill_on = bool(bc.get("fill_idle", True)) and not short and not forced
            fill_allowed = {n: bool(enabled.get(n) if explicit else cfg["modules"].get(n))
                            and self.mem.backoff_until(idx, n) <= time.time() for n in builders_dom.FILL_STEPS}
            if ctx.quests_claim_only:
                fill_allowed["quests"] = False
            last_ran, block, final_done = None, None, False   # block: lan chen dang chay (xem with_fill)
            cut = False   # P15: tai khoan moi da het gio luot ghe
            ctx.visit_done = done   # reddots: biet buoc nao vua chay xong ma khong lam duoc gi
            ctx.ally_mine = None   # P13b: None | 'deferred' (hoan cuoi luot) | 'sent' | 'done'
            ctx.visit_ran = {}        # 20/12: viec da lam trong luot (cham do hay buoc rieng) -> khong lam lai (bot/visit.py)
            ctx.visit_kinds = set()   # P13-2: viec reddots da xu ly trong lan ghe nay (rewards / mission khong lam lai)
            ctx.tap_guard = tapguard.TapGuard()   # P12-2: toa do cham 2 lan vo hieu -> danh sach den trong lan ghe
            dcfg = cfg.get("drain") or {}
            t_visit = time.time()
            if not short and not forced:
                with span("intel_watch"):       # 10/12: anh ghim Tinh bao DAU luot (so voi cuoi luot truoc -> moc lam moi)
                    intel_watch.snapshot(ctx, "start")
            while qi < len(queue):
                if not cut and tutorial.visit_over(ctx):
                    # P15: ket thuc luot EM (vres ok, status idle) o ranh gioi buoc - khong phai duong "Dung"
                    cut = drained = final_done = True
                    fill_on, block, last_ran = False, None, None
                    kept = visit_cut(queue[qi:])
                    log.info("Tai khoan tan thu: luot ghe qua %d phut -> ket thuc, nhuong may (bo %s)",
                             NEWBIE_VISIT_MAX_MIN,
                             ",".join(n for n, _ in queue[qi:] if n not in CUT_KEEP and enabled.get(n)) or "-")
                    queue[qi:] = kept
                    continue
                if last_ran is not None and fill_on:
                    nxt = queue[qi][0]
                    if block and nxt in block[0]:   # dang trong lan chen: het tho ranh -> tra hang doi ve thu tu cu
                        try:
                            full = self._builder_idle_now(ctx)[0] == 0
                        except (Exception, Stuck) as e:
                            log.warning("Tho ranh: loi %s", e)
                            full = False
                        if full:
                            ran = block[2] - block[0]
                            queue[qi:] = [x for x in block[1] if x[0] not in ran]
                            block, last_ran = None, None
                            continue
                    elif nxt not in drain.HEAD and nxt not in builders_dom.FILL_STEPS:
                        fill = self._fill_builders(ctx, cfg, fill_allowed, fill_state, t_visit, *last_ran)
                        if fill:
                            block = (set(fill), queue[qi:], frozenset(fill))
                            queue[qi:] = with_fill(queue[qi:], fill, dict(ORDER))
                            enabled = {**enabled, **dict.fromkeys(fill, True)}
                last_ran = None
                name, mod = queue[qi]
                qi += 1
                if not short and name != "observe" and not forced and self._timed_due(idx, cfg):
                    # P8-3: may dang chay luot dai khi khung mo -> nhan ruong NGAY o buoc ke tiep
                    st.update(idx, step="dang nhap hen gio")
                    with span("timed_login"):
                        self._timed_claim(ctx, idx, cfg)
                    others = self._timed_ready()      # may khac dang CHO luong (ranh, chua nhan)
                    if tcfg["timed_login_yield"] and W.timed_login_yield(time.time(), tcfg["timed_login_windows_utc"],
                                                                         len(others)):
                        log.info("Dang nhap hen gio: may %s con cho -> ket thuc luot som, nhuong luong (bo %s)",
                                 ",".join(str(i) for i in others), ",".join(n for n, _ in queue[qi - 1:] if n != "observe"))
                        queue[qi - 1:] = [("observe", observe)]
                        name, mod = queue[qi - 1]
                        drained = True                 # khong xa viec them - nhuong luong ngay
                        fill_on = False
                if short and name != "observe" and time.time() - t_visit0 > tcfg["timed_login_visit_max_min"] * 60:
                    log.info("-- Bo buoc %s: luot ngan dang nhap hen gio da qua %d phut", name,
                             tcfg["timed_login_visit_max_min"])
                    continue
                if name in DRAIN_AT and not drained and dcfg.get("enabled", True) and not forced and not short:
                    drained = True
                    # G2: buoc lam duoc viec co the mo khoa buoc da chay truoc no -> chay lai truoc observe
                    if time.time() - t_visit < dcfg.get("max_visit_min", 30) * 60:
                        extra = drain.followups([n for n, _ in ORDER], done, enabled, dict(rerun), dcfg.get("max_extra", 8))
                        if extra:
                            log.info("Xa viec: chay lai %s (do %s vua lam duoc viec)", ",".join(extra),
                                     ",".join(k for k, v in done.items() if drain.worked(v)))
                            rerun.update(extra)
                            by = dict(ORDER)
                            queue[qi - 1:qi - 1] = [(n, by[n]) for n in extra]
                            name, mod = queue[qi - 1]
                if block:
                    block[0].discard(name)
                if name != "observe" and not enabled.get(name):
                    continue
                hq_ = self.mem.fact(idx, "hq_level")
                if name == "research" and hq_ is not None and hq_ < scheduler.sched_cfg(cfg)["research_hq_min"]:
                    log.info("-- Bo buoc research: nha chinh cap %s < %d (chua co Vien nghien cuu)", hq_,
                             scheduler.sched_cfg(cfg)["research_hq_min"])
                    continue
                if name == "rebels":
                    ok_, why_ = scheduler.rebels_ready(self.mem, idx, cfg)
                    if not ok_:
                        log.info("-- Bo buoc rebels: %s", why_)
                        continue
                if scheduler.war_blocks(self.mem, idx, name, cfg, time.time()):
                    log.info("-- Bo buoc %s: ngay chien tranh SVS (cam thu thap)", name)
                    continue
                if name == "rebels" and rebels.no_idle(ctx):      # 18/12: ra ban do kiem so that, khong tin so cu
                    log.info("-- Bo buoc rebels: het quan doan ranh (hanh quan day)")
                    continue
                if name in scheduler.WORLD_STEPS and not ctx.world_ready():
                    log.info("-- Bo buoc %s: ban do the gioi chua mo (nha chinh < cap %d)", name,
                             cfg.get("world", {}).get("min_hq_level", 6))
                    continue
                if not forced and not explicit:
                    g_ = stepgate.check(self.mem, idx, name, cfg, time.time(), done)
                    if not g_.run:   # P1: dieu kien truoc khi chay / gian chu ky khi tra 0 lien tiep
                        log.info("-- Bo buoc %s: %s", name, g_.why)
                        continue
                    lg_ = learngap.check(self.mem, idx, name, cfg)
                    if lg_.skip:     # R4 (13/12): buoc gia tri thap tren tai khoan nay -> gian (tu hoc tu bang runs)
                        log.info("-- Bo buoc %s: %s", name, lg_.why)
                        continue
                    if name not in rerun and not (block and name in block[2]):
                        dup, r_ = visitlib.ran_lately(ctx, name, time.time())
                        if dup:      # 20/12: cham do vua lam dung viec nay trong luot ghe
                            log.info("-- Bo buoc %s: cham do da lam trong luot ghe nay", name)
                            done[name] = r_
                            continue
                self._check()
                if self._main_off(idx):      # 14/12: vua bam Hut tai nguyen giua luot tai khoan chinh -> nhuong ngay
                    log.info("Dung luot #%d: %s", idx, self._main_off(idx))
                    ctx.dev.force_stop(pkg)
                    break
                if hasattr(ctx, "check_yield"):
                    ctx.check_yield()
                ctx.human_gate(f"truoc buoc {name}")   # P9-1: chu dang thao tac tay -> cho
                if not ctx.dev.app_alive(pkg):  # game tu thoat / bi tat giua chung -> mo lai truoc khi lam buoc ke
                    log.warning("Game khong con chay truoc buoc %s -> mo lai", name)
                    st.update(idx, game_restarts=st.inst(idx).get("game_restarts", 0) + 1)
                    self._restart_game(ctx, idx, pkg, cfg)
                self._late_popups(ctx, name)    # 11/12: popup hien tre sau luc vao game (Welcome Back, Gift Bag) che icon cac buoc
                st.update(idx, step=name)
                ctx.step, ctx.nav = name, []
                log.info("-- Buoc: %s", name)
                ctx.wd_reset(self._step_limit(cfg, name))
                n0, t0, m0 = len(ctx.debug_shots), time.time(), self.vision.miss_hits
                res, shot, note, ret, seq0 = "ok", None, None, None, None
                getattr(ctx, "goal_take", dict)()           # C1: bo cham / muc tieu giua 2 buoc
                b0 = getattr(ctx, "builds_started", 0)
                ctx.step_live = True     # 04/12: chi trong khoi nay khung chup thay tan cong moi ngat buoc (UnderAttack)
                try:
                    with span("defense_check"):
                        # 04/12: khung chup truoc do (ngoai buoc) da thay tan cong -> khong cho chup lai
                        attacked = time.time() - getattr(ctx, "attack_seen", 0) < 15 or defense.under_attack(ctx)
                    if attacked:  # kiem tra canh bao truoc moi buoc
                        st.update(idx, step="phong thu")
                        defense.run(ctx, detected=True)
                        done["defense"] = 1   # P5-3: lan ghe co bi danh -> heal mo benh vien kiem (heal.FIGHT_STEPS)
                        st.update(idx, step=name)
                    if enabled.get("shield", True) and name != "shield":
                        # 2026-11-29: ngay chien tranh khien la uu tien so 1 - khien mat giua luot (#3) -> bat ngay
                        with span("war_shield_guard"):
                            self._final_try(ctx, "Khien ngay chien tranh", lambda: shield.war_guard(ctx))
                    if not forced and not short:
                        self._final_try(ctx, "Dua thu thap", lambda: gather_race.guard(ctx))
                    ctx.visit_pending = {n for n, _ in queue[qi:]}   # P10-5: reddots de cham do cho buoc con cho
                    final, claimed_end = name == "observe" and not short and not forced and not final_done, None
                    if final and enabled.get("shield"):
                        # P10-7: khien CUOI luot - tat / con < 1h -> gia han (dau luot da chay buoc shield)
                        with span("shield_end"):
                            log.info("Khien cuoi luot: kiem lai")
                            self._final_try(ctx, "Khien cuoi luot", lambda: shield.run(ctx))
                    if final and enabled.get("reddots", True):
                        # P10-5: nhan qua cuoi luot (thu bao cao moi, qua lien minh, chieu mo) truoc observe
                        with span("final_claims"):
                            claimed_end = self._final_try(ctx, "Nhan qua cuoi luot",
                                                          lambda: reddots.final_claims(ctx))
                        if reddots.rcfg(cfg)["final_sweep"]:
                            # P13d-1: quet lai 1 vong cham do cuoi luot (bo qua tan suat + tri nho vo ich)
                            with span("reddots_final"):
                                swept = self._final_try(ctx, "Quet cham do cuoi luot",
                                                        lambda: reddots.run(ctx, final=True, claimed=claimed_end or 0))
                            claimed_end = swept or claimed_end
                    if final and getattr(ctx.dev, "dead", False):
                        # P13g-2 (#1 26/11 10:55): ADB hong luc quet cham do -> cuu may TRUOC roi van quan sat
                        recovers += self._recover_after_final(ctx, idx, pkg, cfg, recovers, name)
                    if final:
                        final_done = True
                        if not forced:
                            with span("intel_watch"):   # 10/12: anh ghim Tinh bao CUOI luot (sau gather / nhan qua)
                                intel_watch.snapshot(ctx, "end")
                        # P13f-2: nhan qua cuoi luot mat vai phut -> cong trinh ngan da xong: xay tiep roi moi observe
                        fill = (self._fill_builders(ctx, cfg, fill_allowed, fill_state, t_visit, "reddots", claimed_end)
                                if fill_on else [])
                        if fill:
                            rest = [(name, mod)] + queue[qi:]
                            block = (set(fill), rest, frozenset(fill))
                            queue[qi:] = with_fill(rest, fill, dict(ORDER))
                            enabled = {**enabled, **dict.fromkeys(fill, True)}
                            continue
                        ctx.wd_reset(self._step_limit(cfg, name))
                    seq0 = getattr(ctx.dev, "act_seq", None)
                    if name in builders_dom.FILL_STEPS and not (name == "quests" and ctx.quests_claim_only):
                        fill_state.attempt(getattr(ctx, "builds_started", 0))
                    getattr(ctx, "goal_take", dict)()       # C1: chi tinh cham / muc tieu CUA buoc (bo khien, phong thu)
                    b0 = getattr(ctx, "builds_started", 0)
                    ret = mod.run(ctx)
                    done[name] = ret
                    visitlib.note_ran(ctx, name, ret, time.time())
                    if len(ctx.debug_shots) > n0:  # module tu luu anh = co cho khong on (ket, khong thay...)
                        res, shot = "warn", ctx.debug_shots[-1]
                    elif self.vision.miss_hits > m0:  # chay xong nhung co cho bo qua vi thieu anh mau
                        res, note = "miss", "thieu anh mau (python main.py --check)"
                except UnderAttack as e:
                    ctx.step_live = False
                    # 04/12: bi tan cong GIUA buoc -> bat khien ngay (truoc day doi het buoc, #3 nhan sau vai phut)
                    log.warning("BI TAN CONG giua buoc %s: %s -> bat khien ngay", name, e)
                    st.update(idx, step="phong thu")
                    t_a = time.time()
                    try:
                        ctx.wd_reset(300)
                        r_ = defense.run(ctx, detected=True)
                        log.warning("Phong thu xong sau %.1f s -> %s", time.time() - t_a, r_)
                    except (Exception, Stuck) as e2:
                        log.error("Phong thu giua buoc %s loi: %s", name, e2)
                    done["defense"] = 1
                    res, note = "attack", str(e)
                    st.step_result(idx, name, res, time.time() - t0, None, note)
                    self.mem.log_run(visit, idx, name, t0, time.time() - t0, res, note,
                                     **self._verdict(ctx, name, res, None, b0))
                    if pf:
                        self.mem.log_perf(visit, idx, name, pf.drain())
                    continue
                except Stuck as e:
                    ctx.step_live = False
                    ctx.wd_reset()
                    res, note, shot = "stuck", str(e), ctx.save_debug(f"{name}_stuck")
                    log.error("Watchdog o buoc %s: %s -> khoi dong lai game", name, e)
                    st.update(idx, last_error=f"{name}: {e} (anh {shot})")
                    restarts += 1
                    st.step_result(idx, name, res, time.time() - t0, shot, note)
                    self.mem.log_run(visit, idx, name, t0, time.time() - t0, res, note,
                                     **self._verdict(ctx, name, res, None, b0))
                    self._backoff(cfg, idx, name, res, note)
                    if pf:
                        self.mem.log_perf(visit, idx, name, pf.drain())
                    if restarts > cfg.get("watchdog", {}).get("max_restarts", 2):
                        raise RuntimeError(f"Watchdog: khoi dong lai {restarts - 1} lan van ket - bo tai khoan nay")
                    self._restart_game(ctx, idx, pkg, cfg)
                    continue
                except Exception as e:
                    log.error("%s\n%s", step_error_line(name, e), traceback.format_exc())
                    shot = ctx.save_debug(name)
                    res, note = "err", f"{type(e).__name__}: {e}"
                    st.update(idx, last_error=f"{name}: {note} (anh {shot})")
                    blind = blind + 1 if "Khong chup duoc man hinh" in str(e) else 0
                    if not blind:  # may con chup duoc -> ve thanh pho roi sang buoc ke
                        try:
                            ctx.wd_reset(120)
                            ctx.ensure_city()
                        except (Exception, Stuck):
                            pass
                else:
                    blind = 0
                ctx.step_live = False
                st.step_result(idx, name, res, time.time() - t0, shot, note)
                if name == "observe" and res in ("ok", "miss") and not short:
                    with span("battle_reports"):                    # 29/12: doc bao cao tran moi (battle_reports.every_h gio / lan / tai khoan)
                        ctx.wd_reset(battle_report.rcfg(cfg)["max_s"] + 120)
                        try:
                            self._final_try(ctx, "Bao cao tran", lambda: battle_report.maybe_run(ctx))
                        except Stuck as e:                          # da ghi xong trang thai -> ket o day khong hong luot
                            log.warning("Bao cao tran: %s", e)
                self.mem.log_run(visit, idx, name, t0, time.time() - t0, res, note, ret if name != "observe" else None,
                                 **self._verdict(ctx, name, res, ret if name != "observe" else None, b0))
                if getattr(ctx.dev, "dead", False) or blind >= 2:
                    # A-OPT-3: ADB/screencap khong cuu duoc (da do lai dia chi). P9-1: thu khoi dong lai MAY + game
                    # (ldconsole list2 -> launch/reboot; KHONG pm clear) roi chay tiep buoc KE TIEP; het luot cuu -> bo may
                    if pf:
                        self.mem.log_perf(visit, idx, name, pf.drain())
                    if self._recover_device(ctx, idx, pkg, cfg, recovers, name):
                        recovers += 1
                        blind = lost = 0
                        if retry_after_recover(name, res, retried):
                            # P12-6 (live4 #2: upgrade 0 % - ScreencapError, may treo, khoi dong lai, bo buoc): lam lai
                            # DUNG 1 lan buoc dang do
                            retried.add(name)
                            queue.insert(qi, (name, mod))
                            log.warning("May #%d chay lai sau treo -> THU LAI buoc %s (1 lan)", idx, name)
                        continue
                    raise RuntimeError(f"May khong phan hoi o buoc {name} (khong chup duoc man hinh) - bo luot may nay")
                if ctx.nav:
                    self.mem.log_nav(visit, idx, name, ctx.nav)
                # P13f-3: buoc khong cham / vuot gi -> man khong the hien huong dan moi: bo kiem (~1,5 s/lan)
                touched = seq0 is None or getattr(ctx.dev, "act_seq", None) != seq0
                if (touched and name not in ("tutorial", "mainquest", "quests", "observe") and cfg.get("guide_follow", True)
                        and not (name == "intel" and notify.intel_stopped(ctx))):   # P13j: buoc Tinh bao da dung
                    with span("follow_guide"):
                        self._follow_guide(ctx)
                try:
                    ctx.exp_flush()   # giai doan E: kinh nghiem cham cua buoc -> memory.db + thong ke hoc
                except Exception as e:
                    log.debug("exp_flush: %s", e)
                if pf:
                    self.mem.log_perf(visit, idx, name, pf.drain())
                self._backoff(cfg, idx, name, res, note)
                self._idle_backoff(cfg, idx, name, res, ret)
                last_ran = (name, ret)
                if ctx.nav and name not in ("tutorial", "observe"):
                    lost = 0 if any(a == "done" for _, a, _ in ctx.nav) else lost + 1
                plan = lost_plan(lost, rescues, int((cfg.get("nav") or {}).get("rescue_max", 1)))
                if plan and name != "observe":
                    last_scr = ctx.nav[-1][0] if ctx.nav else "?"
                    if plan == "rescue":
                        rescues += 1
                        log.warning("%d buoc lien tiep khong ve duoc thanh pho (man cuoi %s) -> cuu ket [lan %d]",
                                    lost, last_scr, rescues)
                        if self._rescue_city(ctx, idx, pkg, cfg):
                            lost = 0
                        elif not getattr(ctx.dev, "dead", False):   # may treo: buoc ke se cuu may (P9-1)
                            plan = "give_up"
                    if plan == "give_up":
                        raise RuntimeError("%d buoc lien tiep khong ve duoc thanh pho (man cuoi %s), da cuu %d lan - "
                                           "bo luot may nay" % (lost, last_scr, rescues))
                # (blind >= 2: lan dau thay o #2 2026-11-19 - P9-1 xu ly cung cho voi Device.dead o tren)
            # chu du an 24/12 (agent mac dinh): agent chay CUOI luot, sau cac buoc cu - thu thap van la buoc cuoi cua lich
            # (P7-1), agent chi lap cho trong con lai va hen lan ghe theo gio quan ve
            if agent_event is not None and self.agent and not (forced or explicit):
                st.update(idx, step="agent")
                try:
                    with span("agent"):
                        st.update(idx, agent_last=self.agent.session(ctx, idx, agent_event), agent_at=time.time())
                    ctx.ensure_city()
                except Stop:
                    raise
                except (Exception, Stuck) as e:   # agent hong khong lam hong luot da xong
                    log.error("Agent #%d loi: %s", idx, e)
                if pf:
                    self.mem.log_perf(visit, idx, "agent", pf.drain())
            sk, ck = getattr(ctx, "city_skips", 0), getattr(ctx, "city_checks", 0)
            if sk or ck:   # G3: do hieu qua bo kiem tra thanh pho
                avg = getattr(ctx, "city_check_s", 0.0) / ck if ck else 0.0
                log.info("G3: kiem tra thanh pho %d lan (TB %.2fs), bo qua %d lan -> tiet kiem ~%.0fs", ck, avg, sk, sk * avg)
            st.update(idx, status="idle", step=None, last_run=time.time())
            vres = "ok"
        except Stuck as e:  # watchdog luc mo game / phong thu ep (ngoai vong buoc)
            log.error("Instance %d ket: %s", idx, e)
            vres = "stuck"
            st.update(idx, status="error", step=None, last_error=f"Watchdog: {e}")
        except Yielded as e:      # 28/12: nhuong may ngay; luot nay khong tinh la da ghe (scheduler.last_visit_end)
            vres = "yielded"
            st.update(idx, status="idle", step=None)
            log.info("Dung giua luot #%d: may #%d dang %s", idx, vm, e)
        except Stop:
            vres = "stopped"
            st.update(idx, status="stopped", step=None)
            log.info("Dung theo yeu cau o instance %d", idx)
        except Exception as e:
            log.error("Instance %d loi: %s\n%s", idx, e, traceback.format_exc())
            st.update(idx, status="error", step=None, last_error=str(e))
        finally:
            try:
                hw = getattr(locals().get("ctx"), "human", None)
                if hw:
                    hw.stop()
            except Exception:
                pass
            try:
                # may dung chung de bat lien tuc (chu du an 07/12), chi tat khi luot hong de khoi dong sach
                keep_on = bool(code) and vres in ("ok", "stopped", "yielded")
                if keep_on and vres == "ok" and not demo_mode:
                    self.__dict__.setdefault("_left_open", {})[vm] = (dev, pkg)
                if not (keep_on or demo_mode and (cfg.get("demo") or {}).get("keep_open", True)):   # hoc mau: de may mo
                    with span("_quit"):
                        self.ld.quit(vm)
            except Exception:
                pass
            if pf:
                self.mem.log_perf(visit, idx, "_end", pf.drain())
            perf.bind(None)
            self._remember_facts(idx)
            self.mem.visit_end(visit, vres)
            time.sleep(0 if vres == "yielded" else 5)
            if own:
                self._assigned.pop(idx, None)
