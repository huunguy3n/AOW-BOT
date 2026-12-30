"""Giao dien quan ly: python main.py --web  ->  http://localhost:8080

Mac dinh chi nghe tren 127.0.0.1 (may nay). Xem tu dien thoai / may khac cung mang LAN: them --lan
(co mat khau, xem web/auth.py).
"""
import logging, os, threading, time
from flask import Flask, jsonify, redirect, request, send_from_directory

from aowbot.domain import rollout
from aowbot.domain import warday as warday_rules
from web import auth
from web.options import MODULES, GROUPS, INSTANCE_OPTIONS
from bot import accounts
from bot.vnames import fix_name

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(os.path.dirname(HERE), "logs", "shots")


def get_path(d, key):
    for k in key.split("."):
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def set_path(key, value):
    out = cur = {}
    parts = key.split(".")
    for k in parts[:-1]:
        cur = cur.setdefault(k, {})
    cur[parts[-1]] = value
    return out


def option_keys(o):
    """Cac khoa cau hinh 1 dong tuy chon ghi vao (khoa chinh + khoa gop 'also')."""
    return [o["key"], *o.get("also", ())]


def option_row(g, o):
    """Dong tuy chon kem gia tri dang hieu luc. Cong tac gop: bat khi moi khoa deu bat, mixed = cac khoa dang khac nhau."""
    values = [get_path(g, k) for k in option_keys(o)]
    if len(values) == 1:
        return {**o, "value": values[0]}
    return {**o, "value": all(values), "mixed": len(set(map(bool, values))) > 1}


# Gia tri trong settings.json chinh duoc o cho khac cua web (khong phai trang Tuy chon)
OWN_ELSEWHERE = {"global": ("agent.enabled", "accounts.hosts"), "instance": ("modules", "schedule.mode")}


def opt_value(o, v):
    """Kieu 'order': choices la chuoi (vd cap phan quan '30') nhung config co the luu so -> tra chuoi cho web."""
    if o["type"] == "order" and isinstance(v, list):
        return [str(x) for x in v]
    return v


def instance_value_error(o, value):
    """Kiem gia tri tuy chon rieng may theo kieu. -> loi | None."""
    if o["type"] == "bool":
        return None if isinstance(value, bool) else "value phai la true/false"
    if o["type"] == "order":
        ok = {c[0] for c in o["choices"]}
        if (not isinstance(value, list) or not value or len(set(value)) != len(value)
                or not all(isinstance(v, str) and v in ok for v in value)):
            return "value phai la danh sach loai khong trung, it nhat 1: " + ", ".join(sorted(ok))
        return None
    if o["type"] == "select":
        ok = [c[0] for c in o["choices"]]
        return None if not isinstance(value, bool) and value in ok else f"value phai la mot trong: {ok}"
    if o["type"] == "int":
        ok = isinstance(value, int) and not isinstance(value, bool) and o["min"] <= value <= o["max"]
        return None if ok else f"value phai la so nguyen {o['min']}..{o['max']}"
    return "kieu tuy chon chua ho tro"


# Ten tieng Viet cua cac khoa hay nam trong bang "Dang de" (khoa la -> hien nguyen ten khoa). choices: [gia tri, chu]
HIDDEN_META = {
    "build.max_builders": ("Số thợ xây dùng được", [[1, "1 thợ"], [2, "2 thợ"]]),
    "rebels.legion_levels": ("Cấp Cơ giáp theo từng quân đoàn (quân đoàn: cấp)", None),
    "rebels.recommend": ("Phản quân: đội hình đề xuất (đã bỏ, không còn tác dụng)", None),
    "siphon.farm": ("Cho phép hút theo máy (đã bỏ, không còn tác dụng)", None),
    "train.tier": ("Cấp lính huấn luyện", [[n, f"T{n}"] for n in range(1, 5)]),
}
ON_OFF = [[True, "Bật"], [False, "Tắt"]]


def hidden_value_error(old, new):
    """Gia tri moi phai cung kieu voi gia tri dang luu (chi sua muc da co trong bang 'Dang de'). -> loi | None."""
    def kind(v):
        if isinstance(v, bool):
            return "true/false"
        if isinstance(v, (int, float)):
            return "số"
        return {str: "chữ", list: "danh sách [..]", dict: "bảng {..}"}.get(type(v))
    return None if old is None or kind(old) == kind(new) else f"giá trị phải là {kind(old)}"


def hidden_saved(settings, base):
    """Gia tri dang luu trong data/settings.json ma web KHONG cho sua (muc da an): van de len config.yaml nen phai
    bao ro. -> [{scope: 'global' | so may, key, value, default}] ; khoa = nhom.muc (sau hon nua giu nguyen trong value)."""
    shown = {k for _, items in GROUPS for o in items for k in option_keys(o)}
    own = {o["key"] for o in INSTANCE_OPTIONS}
    per_inst = (settings.get("instances") or {})
    scopes = [("global", settings.get("global") or {}, shown | set(OWN_ELSEWHERE["global"]))]
    scopes += [(i, per_inst.get(str(i)) or {}, own | set(OWN_ELSEWHERE["instance"])) for i in base["instances"]]
    out = []
    for scope, data, skip in scopes:
        for sec, v in data.items():
            leaves = {f"{sec}.{k}": x for k, x in v.items()} if isinstance(v, dict) else {sec: v}
            out += [{"scope": scope, "key": k, "value": x, "default": get_path(base, k),
                     "label": HIDDEN_META.get(k, (k, None))[0],
                     "choices": ON_OFF if isinstance(x, bool) else HIDDEN_META.get(k, (k, None))[1]}
                    for k, x in leaves.items() if k not in skip and sec not in skip]
    return out


def rebels_info(mem, idx, cfg):
    """Tien do Phan quan tap kich hom nay cho web: luot da danh / muc tieu, nha chinh du cap chua."""
    if not mem:
        return None
    try:
        from bot import scheduler
        rc = cfg.get("rebels", {})
        done = scheduler.rebels_done_today(mem, idx, reset_utc=scheduler.sched_cfg(cfg)["daily_reset_utc"])
        hq = mem.fact(idx, "hq_level")
        return {"done": done, "target": rc.get("daily_target", 5), "min_hq": rc.get("min_hq_level", 15),
                "hq": hq, "locked": hq is not None and hq < rc.get("min_hq_level", 15)}
    except Exception:  # web khong duoc chet vi so lieu phu
        return None


def siphon_info(mem, idx, cfg, store=None):
    """Hut tai nguyen (chu du an 05/12, nut tong): hut duoc (khong phai tai khoan chinh)? + trang thai go/out/back +
    toa do can cu."""
    from bot.modules import siphon
    try:
        return {"farm": siphon.is_farm(cfg, idx), "phase": siphon.phase(store, idx),
                "base": mem.fact(idx, siphon.BASE_KEY) if mem else None}
    except Exception:  # web khong duoc chet vi so lieu phu
        return None


def timers_info(mem, idx):
    """Hen gio trong tri nho (xay / nghien cuu / khien) de web hien tien do du state.json chua co."""
    if not mem:
        return None
    try:
        t = [{"key": k, "due": d, "conf": c} for k, d, c, _ in mem.timers(idx) if k.startswith(("build", "research"))]
        return {"list": t, "shield_until": mem.fact(idx, "shield_until")}
    except Exception:
        return None


def train_info(mem, idx, now=None):
    """Dao tao 3 loai quan (0 Tank / 1 Xe tang / 2 Linh) tu tri nho cua buoc train: [{state, tier, until, at}].
    state: busy (dang luyen) | done (me da xong, cho ghe) | full (du quan) | nores (thieu tai nguyen) | None (chua ro)."""
    if not mem:
        return None
    try:
        from bot.modules import legions, train
        now = now or time.time()
        busy = mem.fact(idx, legions.BUSY_FACT) or {}
        nores = float((mem.fact(idx, train.NORES_FACT) or {}).get("until") or 0)
        out = []
        for k in range(3):
            e = busy.get(str(k)) or {}
            until = float(e.get("until") or 0)
            full_at = max(float((mem.fact(idx, f"{key}:{k}") or {}).get("at") or 0)
                          for key in (train.T3_FACT, "train_goal_full"))
            if until > now:
                out.append({"state": "busy", "tier": e.get("tier"), "until": until})
            elif full_at and full_at >= until and now - full_at < 86400:    # du quan sau me gan nhat
                out.append({"state": "full", "at": full_at})
            elif nores > now:
                out.append({"state": "nores", "until": nores})
            elif until and not _train_all_busy(mem, idx, until + 300):
                out.append({"state": "done", "tier": e.get("tier"), "until": until})
            elif until:     # me bot ghi da xong nhung sau do moi nha linh van ban -> co me moi khong biet gio (bam tay)
                out.append({"state": "other"})
            else:
                out.append({"state": None})
        return out
    except Exception:  # web khong duoc chet vi so lieu phu
        return None


def _train_all_busy(mem, idx, since):
    """Lan doc hang cho huan luyen moi nhat (icon cot trai x/y) la day va doc sau moc `since`."""
    try:
        r = mem.query("SELECT at, used, total FROM queue_obs WHERE inst=? AND kind='train' ORDER BY at DESC LIMIT 1", (idx,))
        return bool(r) and r[0][0] > since and r[0][1] >= r[0][2]
    except Exception:
        return False


def week_info(mem, idx, c, now=None):
    """Lich tuan su kien (chu du an 2026-11-23): 'war' (cua so chien tranh - giu khien) | 'gather' (thu 2) | None."""
    from bot import scheduler
    now = now or time.time()
    try:
        if mem is not None and scheduler.war_window(mem, idx, c, now) is not None:
            return "war"
    except Exception:   # noqa: BLE001 - web khong duoc chet vi tri nho hong
        return None
    return "gather" if warday_rules.is_gather_day(warday_rules.wcfg(c.get("warday")), now) else None


def create_app(runner, store, ring, password=None):
    app = Flask(__name__)
    if password:
        auth.install(app, password)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    base = runner.base_cfg

    @app.get("/")
    def index():
        return send_from_directory(HERE, "index.html")

    @app.get("/api/state")
    def state():
        snap = store.snapshot()
        g = store.cfg_for(base)
        saved_inst = store.get_settings().get("instances") or {}

        def own_cfg(i):
            return saved_inst.get(str(i)) or {}
        inst = []
        for idx in base["instances"]:
            s = snap["instances"].get(str(idx), {})
            c = store.cfg_for(base, idx)
            mem = getattr(runner, "mem", None)
            bo = [{"step": b[0], "fails": b[1], "until": b[2], "note": b[3]} for b in mem.backoffs(idx)] if mem else []
            rs = s.get("research")
            if isinstance(rs, dict) and rs.get("name") and not rs.get("vi"):   # ten cu luu truoc khi co fix_name: sua luc hien thi
                s = {**s, "research": {**rs, "name": fix_name(rs["name"])}}
            inst.append({**s, "idx": idx, "enabled": s.get("enabled", True), "backoff": bo, "rebels": rebels_info(mem, idx, c), "timers": timers_info(mem, idx),
                         "train": train_info(mem, idx),
                         "server": mem.fact(idx, "server") if mem else None, "profile": mem.fact(idx, "profile") if mem else None,      # so server doc tren ban do (observe)
                         "siphon": siphon_info(mem, idx, c, store), "main": bool((c.get("account") or {}).get("main")),
                         "smart": g.get("schedule", {}).get("mode") == "smart",
                         "mode": (c.get("schedule") or {}).get("mode"),
                         "agent": rollout.agent_status(c),     # P6: on | blocked (cong tac chung tat) | off
                         "week": week_info(mem, idx, c),       # lich tuan su kien: war | gather | None
                         "options": [{**o, "value": opt_value(o, get_path(c, o["key"])),
                                      "own": get_path(own_cfg(idx), o["key"]) is not None} for o in INSTANCE_OPTIONS],
                         "modules": {k: bool(c["modules"].get(k)) for k, _ in MODULES}})
            code = accounts.members(g).get(idx)
            if code:   # nhieu tai khoan tren 1 may: ghi ro tren the (khong phai may cung so)
                vm = runner.vm_now(idx) if hasattr(runner, "vm_now") else None
                inst[-1]["name"] = code if vm is None else f"{code} · máy #{vm}"
        opts = [{"group": name, "items": [option_row(g, o) for o in items]} for name, items in GROUPS]
        return jsonify(now=time.time(), runner={**snap.get("runner", {}), "alive": runner.running,
                       "queue": list(runner.queue)}, instances=inst, modules=MODULES,
                       merged=g.get("modules_merged") or {}, options=opts,
                       hidden_saved=hidden_saved(store.get_settings(), base), agent_switch=rollout.agent_switch(g))

    @app.post("/api/runner")
    def runner_ctl():
        act = (request.json or {}).get("action")
        if act == "start":
            runner.start()
        elif act == "stop":
            runner.stop()
        return jsonify(ok=True)

    @app.post("/api/instance/<int:idx>/unbackoff")
    def unbackoff(idx):
        step = (request.json or {}).get("step")
        if step and getattr(runner, "mem", None):
            runner.mem.step_ok(idx, step)
        return jsonify(ok=True)

    @app.post("/api/instance/<int:idx>/enable")
    def enable(idx):
        store.update(idx, enabled=bool((request.json or {}).get("enabled")))
        return jsonify(ok=True)

    @app.post("/api/instance/<int:idx>/run")
    def run_now(idx):
        runner.run_now(idx)
        return jsonify(ok=True)

    @app.post("/api/instance/<int:idx>/shield")
    def shield_now(idx):
        runner.defend_now(idx)
        return jsonify(ok=True)

    @app.post("/api/hidden")
    def hidden_edit():
        """Chu du an 24/12: sua / xoa 1 dong 'Dang de tu data/settings.json'. value null = xoa (ve config.yaml)."""
        j = request.json or {}
        scope, key, value = j.get("scope"), j.get("key"), j.get("value")
        row = next((r for r in hidden_saved(store.get_settings(), base)
                    if str(r["scope"]) == str(scope) and r["key"] == key), None)
        if not row:
            return jsonify(ok=False, error="không có khoá này"), 400
        if value is not None:
            err = hidden_value_error(row["value"], value)
            if err:
                return jsonify(ok=False, error=err), 400
        store.unset_setting(row["scope"], key)          # thay han (bang con: deep_merge khong bo duoc khoa)
        if value is not None:
            store.set_settings(row["scope"], set_path(key, value))
        return jsonify(ok=True)

    @app.post("/api/siphon")
    def siphon_ctl():
        """Chu du an 05/12: nut tong. start + insts -> cac may chon dang nhap, dung goi, gui het quan ra roi tam dung;
        stop -> cac may dang hut thu quan ve va chay tiep vong lap."""
        from bot.modules import siphon
        j = request.json or {}
        if j.get("action") == "start":
            try:
                ids = [int(i) for i in j.get("insts") or []]
            except (TypeError, ValueError):
                return jsonify(ok=False, error="danh sách máy không hợp lệ"), 400
            bad = [i for i in ids if i not in base["instances"] or not siphon.is_farm(store.cfg_for(base, i), i)]
            if not ids or bad:
                return jsonify(ok=False, error=f"máy không hút được: {bad or 'chưa chọn máy'}"), 400
            return jsonify(ok=True, started=runner.siphon_start(ids))
        if j.get("action") == "stop":
            return jsonify(ok=True, back=runner.siphon_stop())
        return jsonify(ok=False, error="action phải là start | stop"), 400

    flow = {}

    def addflow():
        if "f" not in flow:
            from bot.addacc import AddFlow
            flow["f"] = AddFlow(runner)
        return flow["f"]

    def vm_cfg(vm=None):
        return store.cfg_for(runner.base_cfg, vm)

    def adding():
        from bot.addacc import ACTIVE
        return "f" in flow and flow["f"].state().get("phase") in ACTIVE

    vm_lock = threading.Lock()

    @app.get("/api/vms")
    def vms_state():
        """24/12 (chu du an): hop "May LDPlayer" - doi so instance."""
        from bot import vmsetup
        return jsonify(vmsetup.state(runner, vm_cfg, adding()))

    @app.post("/api/vms")
    def vms_ctl():
        from bot import vmsetup
        j = request.json or {}
        act = j.get("action")
        if act not in ("hosts", "fix", "copy"):
            return jsonify(ok=False, error="action phải là hosts | fix | copy"), 400
        if not vm_lock.acquire(blocking=False):
            return jsonify(ok=False, error="đang xử lý thao tác máy trước đó"), 409
        try:
            err = vmsetup.locked(runner, adding())
            if err:
                return jsonify(ok=False, error=err), 409
            try:
                if act == "hosts":
                    err = vmsetup.save_hosts(runner, store, [int(x) for x in j.get("hosts") or []],
                                             j.get("set_parallel") is True)
                elif act == "fix":
                    err = vmsetup.fix(runner, vm_cfg, int(j.get("vm")))
                else:
                    err = vmsetup.copy(runner, int(j.get("vm")))
            except (TypeError, ValueError):
                return jsonify(ok=False, error="số máy không hợp lệ"), 400
            if err:
                return jsonify(ok=False, error=err), 400
            return jsonify(ok=True, state=vmsetup.state(runner, vm_cfg, adding()))
        finally:
            vm_lock.release()

    @app.get("/api/accounts/add")
    def add_state():
        """21/12 (chu du an): nut "Them tai khoan" - trang thai luong + may cho chon + so tai khoan trong."""
        return jsonify(addflow().state())

    @app.post("/api/accounts/add")
    def add_ctl():
        """start {vm, kind: guest|link} -> bot nhuong may, bat may / mo game; save {number, code} -> capture vao kho,
        ghi accounts.members (settings.json), tra may; cancel -> tra may (dinh danh chua luu thi cach ly truoc)."""
        j, f = request.json or {}, addflow()
        act = j.get("action")
        if act == "start":
            try:
                vm = int(j.get("vm"))
            except (TypeError, ValueError):
                return jsonify(ok=False, error="chưa chọn máy"), 400
            err = f.start(vm, j.get("kind"))
        elif act == "save":
            err = f.save(j.get("number"), j.get("code"))
        elif act == "cancel":
            err = f.cancel()
        else:
            return jsonify(ok=False, error="action phải là start | save | cancel"), 400
        if err:
            return jsonify(ok=False, error=err), 400
        return jsonify(ok=True, state=f.state())

    @app.post("/api/instance/<int:idx>/module")
    def module(idx):
        j = request.json or {}
        store.set_settings(idx, {"modules": {j["name"]: bool(j["on"])}})
        return jsonify(ok=True)

    @app.post("/api/instance/<int:idx>/option")
    def instance_option(idx):
        """Tuy chon rieng 1 may (INSTANCE_OPTIONS): ghi de instances.<idx>. value null = bo ghi de (dung gia tri chung)."""
        j = request.json or {}
        key, value = j.get("key"), j.get("value")
        known = {o["key"]: o for o in INSTANCE_OPTIONS}
        if idx not in base["instances"] or key not in known:
            return jsonify(ok=False, error="unknown option"), 400
        if value is None:
            store.unset_setting(idx, key)
            return jsonify(ok=True)
        err = instance_value_error(known[key], value)
        if err:
            return jsonify(ok=False, error=err), 400
        store.set_settings(idx, set_path(key, value))
        return jsonify(ok=True)

    @app.post("/api/instance/<int:idx>/mode")
    def set_mode(idx):
        """Che do theo may: lich chung (xoa ghi de) | agent | demo (hoc mau: bot dung yen ghi thao tac cua ban)."""
        m = (request.json or {}).get("mode")
        if m not in ("", "agent", "demo", "follow"):
            return jsonify(ok=False, error="che do khong hop le"), 400
        if m:
            store.set_settings(idx, {"schedule": {"mode": m}})
        else:
            store.unset_setting(idx, "schedule.mode")
        return jsonify(ok=True)

    @app.post("/api/option")
    def option():
        j = request.json or {}
        known = {o["key"]: o for _, items in GROUPS for o in items}
        if j.get("key") not in known:
            return jsonify(ok=False, error="unknown option"), 400
        for key in option_keys(known[j["key"]]):
            store.set_settings("global", set_path(key, j["value"]))
        return jsonify(ok=True)

    @app.post("/api/stats/reset")
    def stats_reset():
        store.reset_stats()
        return jsonify(ok=True)

    @app.get("/shots/<name>")
    def shot(name):
        # chi file anh trong logs/shots (khong cho di ra ngoai thu muc)
        if os.path.basename(name) != name or not name.endswith(".png"):
            return "", 404
        return send_from_directory(SHOTS, name)

    # ---------- giai doan I: "Bot hoc duoc gi" + chu du an day bot ----------
    ROOT = os.path.dirname(HERE)
    IMG_DIRS = {"unknown": os.path.join(ROOT, "logs", "unknown"), "human": os.path.join(ROOT, "logs", "human"),
                "cand": os.path.join(ROOT, "data", "learn", "cand"), "tpl": os.path.join(ROOT, "templates")}

    def _safe(kind, rel):
        base = IMG_DIRS.get(kind)
        if not base or not rel or ".." in rel.replace("\\", "/").split("/"):
            return None
        p = os.path.normpath(os.path.join(base, rel))
        return p if p.startswith(os.path.normpath(base)) and p.endswith(".png") and os.path.exists(p) else None

    # /hoc va /agent da gop vao tab "Học & Agent" cua trang chinh; giu URL cu de link/bookmark khong gay
    @app.get("/hoc")
    @app.get("/agent")
    def learn_agent_page():
        return redirect("/#hoc")

    @app.get("/api/agent")
    def agent_api():
        """B-UI: quyet dinh gan nhat cua agent (bang decisions) + su kien dang hen (bang events). Chi doc."""
        import json as _json
        lim = min(int(request.args.get("limit", 30)), 200)
        q = runner.mem.query
        has = {r[0] for r in q("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('decisions','events')")}
        decisions = [dict(zip(("at", "account", "action", "next_eval_at", "why", "dry_run", "outcome", "detail"), r))
                     for r in (q("SELECT at, account, action, next_eval_at, why, dry_run, outcome, detail FROM decisions "
                                 "ORDER BY id DESC LIMIT ?", (lim,)) if "decisions" in has else [])]
        for d in decisions:
            d["options"] = (_json.loads(d.pop("detail") or "{}")).get("options", [])
        events = [dict(zip(("account", "type", "due_at", "status", "note"), r))
                  for r in (q("SELECT account, type, due_at, status, note FROM events WHERE status IN ('pending','claimed') "
                              "ORDER BY due_at LIMIT 50") if "events" in has else [])]
        cfgs = {str(i): store.cfg_for(runner.base_cfg, i) for i in runner.base_cfg["instances"]}
        modes = {i: (c.get("schedule") or {}).get("mode") for i, c in cfgs.items()}
        status = {i: rollout.agent_status(c) for i, c in cfgs.items()}
        return jsonify(now=time.time(), decisions=decisions, events=events, modes=modes, status=status,
                       switch=rollout.agent_switch(store.cfg_for(runner.base_cfg)))

    @app.post("/api/agent/switch")
    def agent_switch():
        """P6: cong tac chung agent.enabled (chi nhan true/false that). Tat = dung khan cap agent tren moi may."""
        on = (request.json or {}).get("on")
        if not isinstance(on, bool):
            return jsonify(ok=False, error="on phai la true/false"), 400
        store.set_settings("global", {"agent": {"enabled": on}})
        return jsonify(ok=True, on=on)

    # ---------- giai doan D: "bot thay gi" (bot/eyes.py ghi data/eyes/<idx>.jpg|json) ----------
    EYES_DIR = os.path.join(ROOT, "data", "eyes")

    @app.get("/api/eyes")
    def eyes_api():
        import json as _json
        out = {}
        if os.path.isdir(EYES_DIR):
            for f in sorted(os.listdir(EYES_DIR)):
                if f.endswith(".json") and f[:-5].isdigit():
                    try:
                        with open(os.path.join(EYES_DIR, f), encoding="utf-8") as fh:
                            out[f[:-5]] = _json.load(fh)
                    except (OSError, ValueError):
                        pass
        return jsonify(out)

    @app.get("/api/eyes/<int:idx>.jpg")
    def eyes_img(idx):
        resp = send_from_directory(EYES_DIR, f"{idx}.jpg")
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/learn")
    def learn_api():
        from bot import learn
        try:
            s = learn.summary(runner.mem)
        except Exception as e:
            return jsonify(ok=False, error=str(e)), 500
        unk = sorted(os.listdir(IMG_DIRS["unknown"]), reverse=True) if os.path.isdir(IMG_DIRS["unknown"]) else []
        s["unknown"] = [f for f in unk if f.endswith(".png")][:40]
        hum = []
        hd = IMG_DIRS["human"]
        for day in sorted(os.listdir(hd), reverse=True)[:2] if os.path.isdir(hd) else []:
            for f in sorted(os.listdir(os.path.join(hd, day)), reverse=True):
                if f.endswith("_mark.png"):
                    hum.append(f"{day}/{f}")
        s["human"] = hum[:40]
        s["labels"] = list(learn.SCREEN_LABELS)
        from bot import screen_types
        s["types"], s["intents"] = screen_types.catalog(), screen_types.INTENTS
        try:
            from bot import human_review
            s["human_queue"] = human_review.pending(runner.vision)
        except Exception as e:      # hang cho loi khong duoc lam hong ca trang
            s["human_queue"], s["human_queue_error"] = [], str(e)
        return jsonify(s)

    @app.get("/learnimg/<kind>/<path:rel>")
    def learn_img(kind, rel):
        p = _safe(kind, rel)
        if not p:
            return "", 404
        return send_from_directory(os.path.dirname(p), os.path.basename(p))

    @app.post("/api/learn/teach")
    def learn_teach():
        """Chu du an day 1 man: loai man (goc hoac chi tiet) + cho cham + muc dich (thoat / nhan / tien trinh / mo).
        src='human': tu hang cho thao tac tay (khong xoa anh goc); mac dinh: man la (xoa khoi logs/unknown)."""
        import cv2
        from bot import human_review, screen_types
        j = request.json or {}
        human = j.get("src") == "human"
        p = human_review.path_of(j.get("file")) if human else _safe("unknown", j.get("file", ""))
        kind = j.get("type") or j.get("label")          # 'label' = ten cu (chi loai goc)
        if not p or not kind:
            return jsonify(ok=False, error="file/loai man khong hop le"), 400
        if kind != "skip":
            x, y = j.get("x"), j.get("y")
            err = screen_types.teach(runner.mem, runner.vision, cv2.imread(p), j["file"], kind, j.get("intent"),
                                     None if x is None else int(x), None if y is None else int(y),
                                     "human" if human else "unknown")
            if err:
                return jsonify(ok=False, error=err), 400
        if human:
            human_review.mark_done(j["file"], "skip" if kind == "skip" else f"taught:{kind}")
        else:
            os.remove(p)
        return jsonify(ok=True)

    @app.post("/api/learn/type")
    def learn_type():
        """Them loai man chi tiet (ten tieng Viet + loai goc + co 'bot khong lam theo')."""
        from bot import screen_types
        j = request.json or {}
        try:
            key = screen_types.add(j.get("vn"), j.get("parent"), j.get("no_follow"), j.get("note") or "")
        except ValueError as e:
            return jsonify(ok=False, error=str(e)), 400
        return jsonify(ok=True, key=key)

    @app.post("/api/learn/candidate")
    def learn_candidate():
        """Duyet bien the anh mau ung vien: approve -> hoi quy + chep vao templates/; reject -> danh dau bo."""
        from bot import learn
        j = request.json or {}
        status, res = learn.review_candidate(j.get("tpl"), j.get("hash"), j.get("action") == "approve")
        if status != "ok":
            return jsonify(ok=False), 400 if status == "bad" else 404
        if res:
            runner.vision.reload_variants()
        return jsonify(ok=True, promoted=bool(res))

    @app.post("/api/learn/variant/remove")
    def learn_variant_remove():
        """Go bien the anh mau da hoc (duyet nham) -> data/learn/removed/, bot thoi dung ngay."""
        from bot import learn
        if not learn.remove_variant((request.json or {}).get("path")):
            return jsonify(ok=False), 400
        runner.vision.reload_variants()
        return jsonify(ok=True)

    @app.get("/api/logs")
    def logs():
        n = int(request.args.get("n", 200))
        return jsonify(lines=list(ring.lines)[-n:])

    from web import perception_api
    perception_api.register(app)
    return app


def serve(runner, store, ring, port=8080, host="127.0.0.1", password=None):
    if host not in auth.LOCAL_HOSTS and not password:
        raise ValueError("Mo web ra ngoai may nay bat buoc co mat khau")
    app = create_app(runner, store, ring, password)
    print(f"Giao dien quan ly: http://localhost:{port}")
    if password:
        print(f"Trong mang LAN: http://{auth.lan_ip() or '<IP may nay>'}:{port}  "
              f"(ten dang nhap bat ky, mat khau trong {auth.PW_FILE})")
    app.run(host=host, port=port, threaded=True, use_reloader=False)
