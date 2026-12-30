"""Bo doi tai khoan: nhieu tai khoan tren 1 instance bang cach doi DUNG file dinh danh playerprefs.

Da thu that tren #0 (07/12/2026): xoa file -> game tao tai khoan khach moi; chep lai -> ve dung tai khoan cu.
An toan (ADR-0010): file nay LA tai khoan khach.
  - Khong bao gio ghi de file cua mot tai khoan chua duoc luu trong kho.
  - Kho giu >= 2 ban tren 2 o dia, co lich su; mot ma tai khoan khong bao gio nhan dinh danh khac.
  - Ghi chi khi game bi khoa (pm disable-user) va khong con tien trinh nao; kiem SHA-256, sai thi tra ban cu.
Khong in gia tri dinh danh, chi hash ngan. Can root mode tren instance (khong tu bat).
"""
import contextlib
import hashlib
import json
import logging
import os
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET

log = logging.getLogger("aow")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ("JOY_ACCOUNT_ID", "account_uuid")   # hai khoa xac dinh mot tai khoan
FILE = "playerprefs.xml"
CREATE_TIMEOUT_S = 180


class AccountError(RuntimeError):
    pass


class LinkError(AccountError):
    """May / ADB hong giua chung (28/12: nhan Android cua LDPlayer treo roi tu khoi dong lai ngay sau khi tat game) -
    du lieu trong kho khong sao, cho may len lai roi lam lai duoc."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    """Noi dung playerprefs -> {khoa: hash 10 ky tu} (trung voi poc/ident.sh), None neu thieu khoa. Ham thuan."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    values = {e.get("name"): (e.get("value") or e.text or "") for e in root}
    if not all(values.get(k) for k in KEYS):
        return None
    return {k: sha(values[k].encode("utf-8"))[:10] for k in KEYS}


class Store:
    """Kho tai khoan: <dir>/<ma>/playerprefs.xml o MOI dir; so dang ky (chi hash) o index."""
    _lock = threading.Lock()   # 2 may doi tai khoan cung luc: ghi so dang ky phai lan luot

    def __init__(self, dirs, index, history=20):
        if len(dirs) < 2:
            raise AccountError("can it nhat 2 thu muc sao luu (accounts.dirs)")
        self.dirs, self.index, self.history = list(dirs), index, history

    def accounts(self):
        if not os.path.isfile(self.index):
            return {}
        with open(self.index, encoding="utf-8") as f:
            return json.load(f)

    def find(self, ident):
        return next((k for k, v in self.accounts().items() if v["identity"] == ident), None)

    def save(self, acc, data):
        with Store._lock:
            self._save(acc, data)

    def _save(self, acc, data):
        ident = identity(data)
        if ident is None:
            raise AccountError("file dinh danh khong doc duoc - khong luu")
        known, owner = self.accounts(), self.find(ident)
        if acc in known and known[acc]["identity"] != ident:
            raise AccountError(f"ma '{acc}' dang giu tai khoan KHAC - khong ghi de")
        if owner not in (None, acc):
            raise AccountError(f"tai khoan nay da dang ky voi ma '{owner}'")
        for d in self.dirs:
            self._write(os.path.join(d, acc), data)
        known[acc] = {"identity": ident, "sha256": sha(data), "saved": time.strftime("%Y-%m-%d %H:%M:%S")}
        os.makedirs(os.path.dirname(self.index), exist_ok=True)
        _replace(self.index, json.dumps(known, indent=1).encode("utf-8"))

    def _write(self, folder, data):
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, FILE)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                old = f.read()
            if old != data:   # giu ban truoc
                hist = os.path.join(folder, "history")
                os.makedirs(hist, exist_ok=True)
                _replace(os.path.join(hist, f"{time.strftime('%Y%m%d-%H%M%S')}-{sha(old)[:8]}.xml"), old)
                for name in sorted(os.listdir(hist))[:-self.history]:
                    os.remove(os.path.join(hist, name))
        _replace(path, data)
        with open(path, "rb") as f:
            if f.read() != data:
                raise AccountError(f"ghi sao luu hong: {path}")

    def park(self, data, tag="_chua_luu"):
        """File dinh danh CHUA dang ky (huy luong them tai khoan) -> chep vao <dir>/_chua_luu/<gio>-<hash>/ o MOI dir
        truoc khi may bi ghi de. Khong vao so dang ky (khong phai tai khoan cua bot). -> ten thu muc."""
        name = f"{time.strftime('%Y%m%d-%H%M%S')}-{sha(data)[:8]}"
        for d in self.dirs:
            self._write(os.path.join(d, tag, name), data)
        return name

    def load(self, acc):
        """Ban dung checksum dau tien trong cac thu muc."""
        info = self.accounts().get(acc)
        if not info:
            raise AccountError(f"khong co tai khoan '{acc}' trong kho")
        for d in self.dirs:
            path = os.path.join(d, acc, FILE)
            if os.path.isfile(path):
                with open(path, "rb") as f:
                    data = f.read()
                if sha(data) == info["sha256"]:
                    return data
                log.warning("Sao luu sai checksum: %s", path)
        raise AccountError(f"moi ban sao luu cua '{acc}' deu hong / mat")


def _replace(path, data):
    with open(path + ".tmp", "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".tmp", path)


class Host:
    """File dinh danh tren 1 instance dang chay, qua ADB + su. dev = bot.device.Device da wait_ready."""
    TMP = "/data/local/tmp/aow_pp.xml"

    def __init__(self, dev, pkg):
        self.dev, self.pkg = dev, pkg
        self.dir = f"/data/user/0/{pkg}/shared_prefs"
        self.path = f"{self.dir}/{pkg}.v2.playerprefs.xml"

    def su(self, cmd):
        return self.dev._cmd("shell", f"su -c '{cmd}'").replace("\r", "").strip()

    def boot_id(self):
        """Ma lan khoi dong cua Android; doi = may da tu khoi dong lai. "" khi khong hoi duoc."""
        try:
            return self.su("cat /proc/sys/kernel/random/boot_id")
        except (OSError, subprocess.SubprocessError):
            return ""

    def enable(self):
        self.su(f"pm enable --user 0 {self.pkg}")

    def require_root(self):
        if "uid=0" not in self.su("id"):
            raise AccountError("instance chua bat root mode (ldconsole modify --root 1 khi may da tat)")

    def _owner(self):
        out = self.su(f"stat -c %u:%g {self.dir}")
        if not out.replace(":", "").isdigit():
            raise AccountError("khong thay du lieu game tren may (chua mo game lan nao?)")
        return out

    def _processes(self):
        uid = self._owner().split(":")[0]
        out = self.dev._cmd("shell", "ps -A -o UID,PID").replace("\r", "")
        return [ln for ln in out.splitlines() if ln.split()[:1] == [uid]]

    @contextlib.contextmanager
    def locked(self):
        """Khoa package + tat game. Than khoi dat state['keep'] = True -> de game bi khoa (du lieu dang do)."""
        self.require_root()
        state = {"keep": False}
        self.su(f"pm disable-user --user 0 {self.pkg}")
        try:
            self.dev._cmd("shell", "am", "force-stop", self.pkg)
            for _ in range(20):
                if not self._processes():
                    break
                time.sleep(0.5)
            else:
                raise AccountError("game van con tien trinh sau force-stop - huy")
            yield state
        finally:
            if state["keep"]:
                log.error("GIU KHOA %s: khoi phuc tay roi 'pm enable'", self.pkg)
            else:
                self.enable()

    def read(self):
        """Noi dung file (None neu chua co). Con file .bak = lan ghi truoc do dang -> Android dung .bak."""
        listing = self.su(f"ls {self.dir}").split()
        name = os.path.basename(self.path)
        if name + ".bak" in listing:
            src = self.path + ".bak"
        elif name in listing:
            src = self.path
        else:
            return None
        self.su(f"cp {src} {self.TMP}; chmod 644 {self.TMP}")
        try:
            with tempfile.TemporaryDirectory() as td:
                local = os.path.join(td, FILE)
                self.dev._cmd("pull", self.TMP, local)   # pull: khong doi LF -> CRLF nhu exec-out
                if not os.path.isfile(local):
                    raise LinkError("khong lay duoc file dinh danh ve (ADB / may hong giua chung)")
                with open(local, "rb") as f:
                    data = f.read()
            want = self.su(f"sha256sum {src}")[:64]
        finally:
            self.su(f"rm -f {self.TMP}")
        if sha(data) != want:
            raise LinkError("doc file dinh danh sai checksum")
        return data

    def remove(self):
        """Chi goi khi file da nam trong kho (create)."""
        self.su(f"rm -f {self.path} {self.path}.bak")

    def write(self, data):
        owner = self._owner()
        ctx = self.su(f"ls -Zd {self.dir}").split()[0]
        try:
            with tempfile.TemporaryDirectory() as td:
                local = os.path.join(td, FILE)
                with open(local, "wb") as f:
                    f.write(data)
                self.dev._cmd("push", local, self.TMP)
            if self.su(f"sha256sum {self.TMP}")[:64] != sha(data):     # chua dung vao file that
                raise LinkError("chep file dinh danh len may bi hong (ADB / may hong giua chung)")
            self.su(f"rm -f {self.path}.bak; cp {self.TMP} {self.path}; chown {owner} {self.path}; "
                    f"chmod 660 {self.path}; chcon {ctx} {self.path}; sync")      # sync: may treo ngay sau do thi file khong rong
        finally:
            self.su(f"rm -f {self.TMP}")
        if self.su(f"sha256sum {self.path}")[:64] != sha(data):
            raise LinkError("ghi file dinh danh sai checksum")


def capture(host, store, acc):
    """Dang ky / cap nhat tai khoan dang co tren may vao kho duoi ma `acc`."""
    with host.locked():
        data = host.read()
        if data is None:
            raise AccountError("may chua co file dinh danh")
        store.save(acc, data)


def switch(host, store, acc):
    """Nap `acc` len may. Tai khoan dang co phai nam trong kho (duoc luu lai truoc). -> 'same' | 'switched'."""
    data = store.load(acc)          # doc truoc: kho hong thi khong dung vao may
    with host.locked() as state:
        cur = host.read()
        if cur is not None:
            ident = identity(cur)
            cur_acc = store.find(ident) if ident else None
            if cur_acc is None:
                raise AccountError("tai khoan tren may CHUA co trong kho - capture truoc, khong ghi de")
            store.save(cur_acc, cur)
            if cur_acc == acc:
                return "same"
        try:
            host.write(data)
        except Exception:
            if cur is not None:
                try:
                    host.write(cur)
                except Exception:  # noqa: BLE001 - tra ban cu hong kieu gi cung phai giu khoa
                    state["keep"] = True
            raise
    return "switched"


def create(host, store, acc, launch, settle=30):
    """Tao tai khoan khach MOI ma `acc`: cat file dinh danh dang co (da luu vao kho) -> game tu tao -> luu vao kho."""
    if acc in store.accounts():
        raise AccountError(f"ma '{acc}' da co tai khoan")
    with host.locked():
        cur = host.read()
        if cur is not None:
            ident = identity(cur)
            cur_acc = store.find(ident) if ident else None
            if cur_acc is None:
                raise AccountError("tai khoan tren may CHUA co trong kho - capture truoc, khong xoa")
            store.save(cur_acc, cur)
            host.remove()
    launch()
    t0 = time.time()
    while True:
        try:
            data = host.read()
        except AccountError:       # game dang ghi giua luc doc (07/12: sai checksum) -> doc lai
            data = None
        if data and identity(data):
            break
        if time.time() - t0 > CREATE_TIMEOUT_S:
            raise AccountError("game khong tao tai khoan moi")
        time.sleep(5)
    time.sleep(settle)             # cho game ghi xong
    capture(host, store, acc)


def clear_for_new(host, store):
    """Them tai khoan khach moi (web): luu tai khoan dang co (phai co trong kho) roi xoa file dinh danh -> lan mo game
    sau game tu tao khach moi. -> ma tai khoan vua cat (None = may chua co file)."""
    with host.locked():
        cur = host.read()
        if cur is None:
            return None
        ident = identity(cur)
        cur_acc = store.find(ident) if ident else None
        if cur_acc is None:
            raise AccountError("tai khoan tren may CHUA co trong kho - capture truoc, khong xoa")
        store.save(cur_acc, cur)
        host.remove()
        return cur_acc


def put_back(host, store, prev):
    """Huy them tai khoan (web). Dinh danh tren may da co trong kho -> chi luu ban moi nhat ('registered').
    Chua co -> chep vao kho cach ly truoc ('parked'), roi nap lai `prev` (None -> xoa file, game tao khach khi mo).
    Khong bao gio ghi de file chua duoc chep ra 2 o dia."""
    data = store.load(prev) if prev else None     # doc truoc: kho hong thi khong dung vao may
    with host.locked() as state:
        cur = host.read()
        ident = identity(cur) if cur else None
        acc = store.find(ident) if ident else None
        if acc is not None:
            store.save(acc, cur)
            return "registered"
        if cur is not None:
            store.park(cur)
        if data is None:
            host.remove()
            return "parked" if cur is not None else "empty"
        try:
            host.write(data)
        except Exception:
            if cur is not None:
                try:
                    host.write(cur)
                except Exception:  # noqa: BLE001 - giu khoa, khoi phuc tay
                    state["keep"] = True
            raise
        return "parked" if cur is not None else "restored"


def current(host, store):
    """Ma tai khoan dang co tren may (chi doc). None = chua co file / chua dang ky."""
    host.require_root()
    data = host.read()
    ident = identity(data) if data else None
    return store.find(ident) if ident else None


# ---------- nhieu tai khoan tren 1 may (runner) ----------
# "So tai khoan" = so trong config `instances` (tri nho, tuy chon, web giu nguyen). Chu du an 24/12: tai khoan co trong
# accounts.members KHONG gan co dinh may nao - toi luot thi lay 1 may ranh trong accounts.hosts (pick_vm); khong co trong
# members thi chay tren may cung so nhu cu.

def members(cfg):
    """{so tai khoan: ma trong kho}. Rong = tinh nang tat. Ham thuan."""
    m = (cfg.get("accounts") or {}).get("members") or {}
    return {int(k): str(v) for k, v in m.items() if v}


def hosts(cfg):
    """Cac may dung chung. Ham thuan."""
    return [int(x) for x in (cfg.get("accounts") or {}).get("hosts") or [0]]


def pick_vm(pool, idx, holding, unavailable=(), running=(), slots=None):
    """May cho tai khoan `idx` -> so may | None (khong may nao ranh). Ham thuan.
    holding: {may: tai khoan dang nam tren may do}. May dang giu san tai khoan nay duoc uu tien (khoi doi dinh danh, va
    khong bao gio co hai may ranh cung mo mot tai khoan); roi toi may dang bat; may chua giu tai khoan nao; so nho."""
    free = [v for v in pool if v not in unavailable]
    if not free:
        return None
    mine = next((v for v in free if holding.get(v) == idx), None)
    if mine is not None and (mine in running or slots is None or len(running) < slots):
        return mine
    on = [v for v in free if v in running]
    if on:
        return min(on, key=lambda v: (v in holding, v))
    return mine if mine is not None else min(free, key=lambda v: (v in holding, v))


def vm_of(cfg, idx):
    """May MAC DINH cua tai khoan `idx` khi chua ai chia may (chay thu / cong cu dong lenh). Ham thuan."""
    h = hosts(cfg)
    return h[idx % len(h)] if idx in members(cfg) else idx


def conflict(cfg, idx):
    """May dung chung giu tai khoan cua nguoi khac, ma tai khoan cung so voi no khong nam trong members -> ly do, de
    khong bao gio choi nham du lieu. None = on. Ham thuan."""
    m = members(cfg)
    if m and idx not in m and idx in hosts(cfg):
        return f"may #{idx} dang dung de doi tai khoan: them tai khoan #{idx} vao accounts.members"
    return None


def store_from(cfg):
    c = cfg.get("accounts") or {}
    dirs = [os.path.join(ROOT, d) for d in c.get("dirs", [])]   # duong dan tuyet doi giu nguyen
    return Store(dirs, os.path.join(ROOT, "data", "accounts.json"), int(c.get("history", 20)))
