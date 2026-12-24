"""Them tai khoan tu web (chu du an duyet 21/12/2026): chon may -> bot nhuong may, bat may / mo game -> chu du an nap
tai khoan vao game -> "Luu" vao so tai khoan -> tra may cho bot.

Hai cach nap:
  guest - tai khoan khach MOI: luu tai khoan dang co vao kho, xoa file dinh danh, game tu tao khach moi
          (chu du an chon server S32 qua nut "Tai khoan", KHONG bam "Bat dau tro choi moi").
  link  - tai khoan lien ket email: nap khach nhap (accounts.draft, mac dinh bo-1) roi chu du an bam
          avatar -> "Doi tai khoan" -> email + ma.
Moi buoc ghi di qua bot/accounts.py (giu chot an toan: khong ghi de file chua co trong kho, khoa game, SHA-256).
Huy giua chung ma tren may la dinh danh CHUA luu -> chep vao kho cach ly `<dirs>/_chua_luu/` (2 o) truoc khi nap lai
tai khoan cu. Khong log gia tri dinh danh, chi hash ngan.

Phan dau file la ham thuan (tests/legacy/test_addacc.py); AddFlow ben duoi lam viec that.
"""
import logging
import re
import threading
import time

from aowbot.domain import rollout
from bot import accounts

log = logging.getLogger("aow")

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
MAX_NUMBER = 999
QUARANTINE = "_chua_luu"
PHASES = ("idle", "cho_may", "chuan_bi", "cho_nguoi_dung", "dang_luu", "xong", "loi")
ACTIVE = ("cho_may", "chuan_bi", "cho_nguoi_dung", "dang_luu")


# ---------- ham thuan ----------
def limit(cfg):
    """So may duoc chay cung luc (ldplayer.max_running = schedule.parallel)."""
    return rollout.max_running((cfg.get("ldplayer") or {}).get("max_running", 2))


def vm_choices(cfg, running, busy_vms=(), held=None):
    """May cho chon khi them tai khoan -> [{vm, ok, why, wait}]. Chi may dung chung (accounts.hosts), toi da
    max_running may dau. running = may dang bat (ldconsole), busy_vms = may co luot bot dang chay (wait: phai cho
    luot xong), held = may dang trong luong them tai khoan (chi 1 luong mot luc)."""
    if not accounts.members(cfg):
        return []
    run = set(running or ())
    out = []
    for vm in accounts.hosts(cfg)[:limit(cfg)]:
        row = {"vm": vm, "ok": True, "why": None, "wait": vm in set(busy_vms or ())}
        if held is not None:
            row.update(ok=False, why=f"đang thêm tài khoản trên máy #{held}")
        elif vm not in run and len(run) >= limit(cfg):
            row.update(ok=False, why=f"đã có {len(run)} máy đang chạy (tối đa {limit(cfg)})")
        out.append(row)
    return out


def taken(cfg):
    """So tai khoan da dung (instances + members)."""
    return {int(i) for i in cfg.get("instances") or []} | set(accounts.members(cfg))


def free_numbers(cfg):
    """Goi y so tai khoan trong (may chay duoc chia luc chay, khong theo so) -> [{n}], vai so nho nhat chua dung."""
    used = taken(cfg)
    free = [n for n in range(MAX_NUMBER + 1) if n not in used]
    return [{"n": n} for n in free[:max(2, len(accounts.hosts(cfg)))]]


def code_for(n):
    return f"acc{int(n):02d}"


def check_number(cfg, number, code, codes):
    """Kiem so tai khoan + ma truoc khi luu -> None (on) | ly do. codes = ma da co trong kho."""
    try:
        n = int(number)
    except (TypeError, ValueError):
        return "số tài khoản phải là số"
    if str(number).strip() != str(n) or not 0 <= n <= MAX_NUMBER:
        return f"số tài khoản phải từ 0 tới {MAX_NUMBER}"
    if n in taken(cfg):
        return f"số #{n} đã có tài khoản"
    if not isinstance(code, str) or not CODE_RE.match(code):
        return "mã chỉ gồm chữ, số, '-' và '_' (tối đa 32 ký tự)"
    if code.startswith(QUARANTINE) or code in set(codes or ()) or code in accounts.members(cfg).values():
        return f"mã '{code}' đã có trong kho"
    return None


def add_number(instances, n):
    """Them n vao danh sach so tai khoan TAI CHO (runner va web dung chung list) - giu thu tu tang dan."""
    if n not in instances:
        instances.append(n)
        instances.sort()
    return instances


# ---------- luong that ----------
class AddFlow:
    """1 luong them tai khoan mot luc. runner = bot.runner.Runner (giu may: hold_vm / release_vm)."""

    def __init__(self, runner):
        self.runner, self.store = runner, runner.store
        self._lock = threading.Lock()
        self.st = {"phase": "idle"}
        self.host = None

    def cfg(self):
        return self.store.cfg_for(self.runner.base_cfg)

    def state(self):
        with self._lock:
            st = dict(self.st)
        cfg = self.cfg()
        try:
            running = self.runner.ld.running()
        except Exception:  # noqa: BLE001 - ldconsole loi thi van tra trang thai
            running = []
        held = st.get("vm") if st.get("phase") in ACTIVE else None
        st["vms"] = vm_choices(cfg, running, self.runner.busy_vms(), held)
        st["limit"] = limit(cfg)
        st["free"] = free_numbers(cfg)
        st["draft"] = self._draft(cfg)
        return st

    def _set(self, **kw):
        with self._lock:
            self.st.update(kw)

    @staticmethod
    def _draft(cfg):
        return str((cfg.get("accounts") or {}).get("draft") or "bo-1")

    # ----- bat dau -----
    def start(self, vm, kind):
        cfg = self.cfg()
        if kind not in ("guest", "link"):
            return "cách nạp phải là guest | link"
        with self._lock:
            if self.st.get("phase") in ACTIVE:
                return f"đang thêm tài khoản trên máy #{self.st.get('vm')}"
        rows = vm_choices(cfg, self.runner.ld.running(), self.runner.busy_vms())
        row = next((r for r in rows if r["vm"] == vm), None)
        if row is None:
            return f"máy #{vm} không dùng để thêm tài khoản"
        if not row["ok"]:
            return row["why"]
        if kind == "link" and self._draft(cfg) not in accounts.store_from(cfg).accounts():
            return f"không có khách nháp '{self._draft(cfg)}' trong kho"
        self.runner.hold_vm(vm, "thêm tài khoản")
        self.st = {"phase": "cho_may", "vm": vm, "kind": kind, "since": time.time(), "prev": None,
                   "msg": "Chờ lượt bot trên máy này xong", "error": None}
        threading.Thread(target=self._prepare, daemon=True, name=f"addacc-{vm}").start()
        log.info("Them tai khoan: giu may #%d (%s)", vm, kind)
        return None

    def _prepare(self):
        vm, kind = self.st["vm"], self.st["kind"]
        try:
            while self.runner.busy_on(vm):
                if self.st.get("phase") != "cho_may":
                    return               # bi huy
                time.sleep(2)
            if self.st.get("phase") != "cho_may":
                return
            self._set(phase="chuan_bi", msg="Đang bật máy / mở game")
            cfg = self.cfg()
            dev = self.runner.open_vm(vm, cfg)
            pkg = cfg["ldplayer"].get("game_package")
            host = self.host = accounts.Host(dev, pkg)
            store = accounts.store_from(cfg)
            if kind == "guest":
                prev = accounts.clear_for_new(host, store)
            else:
                prev = accounts.current(host, store)
                accounts.switch(host, store, self._draft(cfg))
            if self.st.get("phase") != "chuan_bi":
                return
            dev._cmd("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
            self._set(phase="cho_nguoi_dung", prev=prev,
                      msg=("Game đang tạo khách mới: bấm \"Tài khoản\" (góc trên phải) → chọn S32. "
                           "Không bấm \"Bắt đầu trò chơi mới\"."
                           if kind == "guest" else
                           "Đã nạp khách nháp: bấm avatar → \"Đổi tài khoản\" → nhập email và mã."))
            log.info("Them tai khoan: may #%d san sang, tai khoan truoc %s", vm, prev or "(trong)")
        except Exception as e:  # noqa: BLE001 - bao len web, tra may
            log.error("Them tai khoan may #%d loi: %s", vm, e)
            self._finish("loi", error=str(e))

    # ----- luu -----
    def save(self, number, code):
        cfg = self.cfg()
        with self._lock:
            if self.st.get("phase") != "cho_nguoi_dung":
                return "chưa tới bước lưu"
        store = accounts.store_from(cfg)
        code = (code or "").strip() or code_for(number)
        why = check_number(cfg, number, code, store.accounts())
        if why:
            return why
        n = int(number)
        self._set(phase="dang_luu", msg="Đang lưu vào kho")
        try:
            accounts.capture(self.host, store, code)
        except Exception as e:  # noqa: BLE001 - van o buoc cho nguoi dung, thu lai duoc
            self._set(phase="cho_nguoi_dung", error=f"không lưu được: {e}")
            return f"không lưu được: {e}"
        self.store.set_settings("global", {"accounts": {"members": {str(n): code}}})
        add_number(self.runner.base_cfg["instances"], n)
        self.store.update(n, enabled=True)
        keep = getattr(self.store, "set_holding", None)
        if keep:
            keep(self.st.get("vm"), n)      # may nay dang giu dung tai khoan vua luu
        log.info("Them tai khoan: da luu %s vao so #%d, hash %s", code, n,
                 store.accounts()[code]["identity"]["JOY_ACCOUNT_ID"])
        self._finish("xong", msg=f"Đã lưu {code} vào tài khoản #{n}", number=n, code=code)
        return None

    # ----- huy -----
    def cancel(self):
        with self._lock:
            phase = self.st.get("phase")
        if phase not in ACTIVE:
            self._finish("idle")
            return None
        if phase in ("chuan_bi", "dang_luu"):
            return "đang chuẩn bị / đang lưu, chờ xong rồi hủy"
        if phase == "cho_nguoi_dung" and self.host is not None:
            try:
                what = accounts.put_back(self.host, accounts.store_from(self.cfg()), self.st.get("prev"))
                log.info("Them tai khoan: huy tren may #%s -> %s", self.st.get("vm"), what)
            except Exception as e:  # noqa: BLE001
                self._set(error=f"không trả được tài khoản cũ: {e}")
                return f"không trả được tài khoản cũ: {e}"
        self._finish("idle", msg="Đã hủy")
        return None

    def _finish(self, phase, **kw):
        vm = self.st.get("vm")
        if vm is not None:
            self.runner.release_vm(vm)
        self.host = None
        self._set(phase=phase, **kw)
