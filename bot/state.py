"""Trang thai tung instance + tuy chon tu giao dien web (luu JSON, an toan da luong).

data/state.json    : nhung gi bot quan sat duoc (tai nguyen, hanh quan, trang thai, loi...)
data/settings.json : tuy chon nguoi dung chinh tren web, de len config.yaml
                     {"global": {...}, "instances": {"0": {...}}}
"""
import copy, json, os, threading, time

from aowbot.domain import rollout

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
_lock = threading.RLock()


def _load(name, default):
    p = os.path.join(DATA, name)
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_state(state, touched, runner_touched):
    """Ghi state.json KHONG de mat du lieu tien trinh khac (vd 2 runner chay song song, moi cai 1 may):
    doc file hien tai, chi thay cac instance tien trinh nay da sua (+ 'runner' neu da sua)."""
    disk = _load("state.json", {"instances": {}, "runner": {}})
    for k in touched:
        if k in state.get("instances", {}):
            disk.setdefault("instances", {})[k] = state["instances"][k]
        else:
            disk.get("instances", {}).pop(k, None)
    if runner_touched:
        disk["runner"] = state.get("runner", {})
    _save("state.json", disk)
    # lay lai cac may khac tu dia de lan sau khong ghi de ban cu
    for k, v in disk.get("instances", {}).items():
        if k not in touched:
            state.setdefault("instances", {})[k] = v


def _save(name, obj):
    os.makedirs(DATA, exist_ok=True)
    p = os.path.join(DATA, name)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def deep_merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


# khoa cua luat da bo: don khoi settings.json luc nap (ghi xuong o lan luu ke tiep)
# chu du an 24/12: luat da bo / gia tri co dinh trong config.yaml -> xoa ghi de cu trong settings.json
OBSOLETE = ("train.troops_per_march", "gather.max_level")
PER_ACCOUNT = ("gather.max_level",)   # 31/12: muc chung da bo nhung dat RIENG tung tai khoan duoc -> chi don o "global"


def drop_obsolete(settings):
    glob = settings.get("global")
    for data in [glob] + list((settings.get("instances") or {}).values()):
        for key in OBSOLETE:
            if key in PER_ACCOUNT and data is not glob:
                continue
            sec, leaf = key.split(".")
            v = (data or {}).get(sec)
            if isinstance(v, dict):
                v.pop(leaf, None)
                if not v:
                    data.pop(sec)
    return settings


def legion_table(levels):
    """(ham thuan) 26/12 (chu du an xoa bang rebels.legion_levels tren web: "da dat 25, 30 vi sao con can bang"): tai khoan
    chinh chi can tuy chon rebels.levels -> quan doan 1 danh toi cap cao nhat, quan doan 2-5 danh cap thap nhat."""
    lv = sorted(int(x) for x in levels)
    return {str(k): lv[-1] if k == 1 else lv[0] for k in range(1, 6)}


class Store:
    def __init__(self):
        self.state = _load("state.json", {"instances": {}, "runner": {}})
        self.settings = drop_obsolete(_load("settings.json", {"global": {}, "instances": {}}))
        # 24/12: may nao dang giu tai khoan nao (file dinh danh cuoi cung da nap) - {"may": so tai khoan}
        self.holding = {int(k): int(v) for k, v in _load("vm_accounts.json", {}).items()}
        self._touched, self._runner_touched = set(), False

    # ---------- trang thai ----------
    def inst(self, idx):
        with _lock:
            return self.state["instances"].setdefault(str(idx), {"enabled": True, "status": "idle"})

    def update(self, idx, **kw):
        with _lock:
            self.inst(idx).update(kw)
            self.inst(idx)["updated"] = time.time()
            self._touched.add(str(idx))
            _save_state(self.state, self._touched, self._runner_touched)

    def runner(self, **kw):
        with _lock:
            self.state.setdefault("runner", {}).update(kw)
            self._runner_touched = True
            _save_state(self.state, self._touched, self._runner_touched)

    def set_holding(self, vm, idx):
        """May `vm` vua nap tai khoan `idx` (None = khong biet). Mot tai khoan chi ghi o 1 may."""
        with _lock:
            self.holding = {v: i for v, i in self.holding.items() if v != vm and i != idx}
            if idx is not None:
                self.holding[vm] = idx
            _save("vm_accounts.json", {str(v): i for v, i in self.holding.items()})

    # ---------- thong ke theo buoc ----------
    HIST = 20  # so ket qua gan nhat giu lai moi buoc
    MARK = {"ok": "O", "miss": "M", "warn": "W", "err": "E", "stuck": "S"}

    def step_result(self, idx, name, result, dur, shot=None, note=None):
        """Ghi ket qua 1 lan chay buoc: ok | miss (bo qua vi thieu anh mau) | warn (co luu anh debug) | err (exception) | stuck (watchdog).
        stats[name] = {runs, ok, warn, err, stuck, hist:'OOWE..', last_*}"""
        with _lock:
            s = self.inst(idx).setdefault("stats", {}).setdefault(
                name, {"runs": 0, "ok": 0, "warn": 0, "err": 0, "stuck": 0, "hist": ""})
            s["runs"] += 1
            s[result] = s.get(result, 0) + 1
            s["hist"] = (s.get("hist", "") + self.MARK.get(result, "?"))[-self.HIST:]
            s.update(last=result, last_at=time.time(), last_dur=round(dur, 1))
            if result != "ok":
                s.update(bad_at=time.time(), bad_shot=shot, bad_note=note)
            self._touched.add(str(idx))
            _save_state(self.state, self._touched, self._runner_touched)

    def reset_stats(self):
        with _lock:
            for k, st in self.state.get("instances", {}).items():
                st.pop("stats", None)
                self._touched.add(k)
            _save_state(self.state, self._touched, self._runner_touched)

    def snapshot(self):
        with _lock:
            return copy.deepcopy(self.state)

    # ---------- tuy chon ----------
    def cfg_for(self, base_cfg, idx=None):
        """config.yaml + tuy chon chung + tuy chon rieng instance."""
        build = base_cfg.get("build") or {}
        per = build.get("hq_max_level_by_account") or {}
        with _lock:
            # chu du an 24/12: tick "Tai khoan chinh" theo may (nhieu tai khoan); chua tick gi -> siphon.main_idx
            default = (base_cfg.get("siphon") or {}).get("main_idx", 1)
            flags = {int(k): (v.get("account") or {}).get("main")
                     for k, v in (self.settings.get("instances") or {}).items() if isinstance(v, dict)}
            mains = sorted(({default} | {k for k, f in flags.items() if f}) - {k for k, f in flags.items() if f is False})
            # tran rieng trong config.yaml (bot khong ghi file nay -> khong bi de mat); tai khoan chinh mac dinh 30
            power = (base_cfg.get("mine_trucks") or {}).get("min_support_power_main")
            if idx in mains and power:      # 24/12: tai khoan chinh chi thue nguoi manh hon
                base_cfg = deep_merge(base_cfg, {"mine_trucks": {"min_support_power": power}})
            if idx in mains:
                base_cfg = deep_merge(base_cfg, {"build": {"hq_max_level": per.get(idx) or
                                                           build.get("hq_max_level_main", 30)}})
            elif idx in per and flags.get(idx) is not False:
                base_cfg = deep_merge(base_cfg, {"build": {"hq_max_level": per[idx]}})
            goal = ((base_cfg.get("train") or {}).get("goal_by_account") or {}).get(idx)
            if goal:        # chu du an 31/12: muc huan luyen mac dinh cua tai khoan, tuy chon rieng tren web de len
                base_cfg = deep_merge(base_cfg, {"train": {"goal_tier": goal["tier"], "goal_count": goal["count"]}})
            c = deep_merge(base_cfg, self.settings.get("global"))
            if idx is not None:
                c = deep_merge(c, self.settings.get("instances", {}).get(str(idx)))
            # chu du an 24/12: so may chay cung luc do nguoi dung dat (schedule.parallel), khong con tran 2
            par = (c.get("schedule") or {}).get("parallel")
            if par is not None:
                c["ldplayer"] = {**(c.get("ldplayer") or {}), "max_running": rollout.max_running(par)}
            # chu du an 24/12: bo muc "Che do" tren web, may mac dinh la Agent (agent van chi chay khi agent.enabled)
            if idx is not None and (c.get("schedule") or {}).get("mode") == "smart":
                c["schedule"] = {**c["schedule"], "mode": "agent"}
            c["main_accounts"] = mains
            if idx is not None:
                c["account"] = {**(c.get("account") or {}), "main": idx in mains}
            rb = c.get("rebels") or {}
            if idx in mains and rb.get("levels") and not rb.get("legion_levels"):
                c["rebels"] = {**rb, "legion_levels": legion_table(rb["levels"])}
            # chu du an 09/12: buoc BAT BUOC luon bat (khong co cong tac tren web, settings.json khong tat duoc)
            req = c.get("modules_required") or []
            if req and isinstance(c.get("modules"), dict):
                c["modules"] = {**c["modules"], **{n: True for n in req}}
            # chu du an 20/12: gop cong tac - buoc con theo buoc cha, gia tri rieng cu cua buoc con khong con tac dung
            if isinstance(c.get("modules"), dict):
                for parent, kids in (c.get("modules_merged") or {}).items():
                    c["modules"] = {**c["modules"], **{n: bool(c["modules"].get(parent)) for n in kids}}
            return c

    def set_settings(self, scope, data):
        with _lock:
            if scope == "global":
                self.settings["global"] = deep_merge(self.settings.get("global", {}), data)
            else:
                ins = self.settings.setdefault("instances", {})
                ins[str(scope)] = deep_merge(ins.get(str(scope), {}), data)
            _save("settings.json", self.settings)

    def unset_setting(self, idx, path):
        """Xoa 1 ghi de rieng may (vd 'schedule.mode') -> may dung lai gia tri chung. idx "global" = ghi de chung."""
        with _lock:
            d = (self.settings.get("global", {}) if idx == "global"
                 else self.settings.get("instances", {}).get(str(idx), {}))
            *head, last = path.split(".")
            for k in head:
                d = d.get(k) if isinstance(d, dict) else None
            if isinstance(d, dict) and d.pop(last, None) is not None:
                _save("settings.json", self.settings)

    def get_settings(self):
        with _lock:
            return copy.deepcopy(self.settings)
