"""Cai dat may LDPlayer tu web (chu du an 24/12: doi so instance): xem may nao san sang, chon may chay tai khoan
(accounts.hosts, ghi data/settings.json), chinh man hinh / ADB / root cho may dang tat, chep them may tu may co san.

Khong dung toi du lieu game tren may va khong xoa may nao. Moi thay doi chi lam khi bot da DUNG (doi danh sach may
giua luot se lam hai tai khoan tranh nhau mot may).

Tao may moi bang CHEP may dang dung: ban chep co san game, cau hinh va dinh danh da co trong kho, nen bot doi tai
khoan tren do duoc ngay (may trong phai mo game lan dau -> sinh khach moi chua luu -> bo doi tai khoan tu choi)."""
import os
import shutil

from bot import accounts, ldconfig
from bot.addacc import ACTIVE


# ---------- ham thuan ----------
def parse_list2(text):
    """ldconsole list2 -> [{vm, name, running}]."""
    out = []
    for line in (text or "").splitlines():
        p = line.split(",")
        if len(p) > 4 and p[0].isdigit():
            out.append({"vm": int(p[0]), "name": p[1], "running": p[4].strip() == "1"})
    return out


def check(data, lc):
    """Cau hinh LDPlayer (dict) -> {display_ok, adb_ok, root}. data None (khong doc duoc) -> tat ca None."""
    if data is None:
        return {"display_ok": None, "adb_ok": None, "root": None}
    bad = ldconfig.problems(data, ldconfig.expected_display(lc))
    return {"display_ok": ldconfig.RES_KEY not in bad and ldconfig.DPI_KEY not in bad,
            "adb_ok": ldconfig.ADB_KEY not in bad, "root": data.get(ldconfig.ROOT_KEY) is True}


def hosts_error(chosen, existing):
    """Danh sach may chay tai khoan nguoi dung chon -> chuoi loi, None = on."""
    if not chosen:
        return "chọn ít nhất 1 máy"
    if len(set(chosen)) != len(chosen):
        return "máy bị trùng"
    missing = sorted(set(chosen) - set(existing))
    return f"không có máy LDPlayer #{missing[0]}" if missing else None


# ---------- thao tac ----------
def _lc(cfg, vm):
    return cfg.get("ldplayer") or {}


def _read(lc, vm):
    try:
        return ldconfig.read(ldconfig.config_path(lc, vm))[1]
    except (OSError, ValueError):
        return None


def state(runner, cfg_for, adding=False):
    """-> {vms, hosts, accounts, parallel, locked, free_gb}. cfg_for(vm=None) = cau hinh da gop."""
    cfg = cfg_for()
    hosts = accounts.hosts(cfg)
    rows = [{**r, **check(_read(_lc(cfg, r["vm"]), r["vm"]), cfg_for(r["vm"]).get("ldplayer")),
             "host": r["vm"] in hosts} for r in parse_list2(runner.ld.run("list2"))]
    try:
        free = round(shutil.disk_usage(os.path.dirname(runner.ld.exe) or ".").free / 1e9, 1)
    except OSError:
        free = None
    holding = {str(v): i for v, i in (getattr(runner, "store", None) and runner.store.holding or {}).items()}
    return {"vms": rows, "hosts": hosts, "holding": holding, "accounts": sorted(accounts.members(cfg)),
            "parallel": (cfg.get("schedule") or {}).get("parallel", 2), "locked": locked(runner, adding),
            "free_gb": free}


def locked(runner, adding=False):
    """Ly do khong duoc doi cau hinh may luc nay, None = duoc."""
    if runner.running or runner.busy_vms():
        return "Bot đang chạy: bấm Dừng và đợi lượt hiện tại xong rồi mới đổi máy."
    return "Đang thêm tài khoản: xong luồng đó trước." if adding else None


def save_hosts(runner, store, chosen, set_parallel):
    err = hosts_error(chosen, [r["vm"] for r in parse_list2(runner.ld.run("list2"))])
    if err:
        return err
    data = {"accounts": {"hosts": sorted(chosen)}}
    if set_parallel:
        data["schedule"] = {"parallel": len(chosen)}
    store.set_settings("global", data)
    return None


def fix(runner, cfg_for, vm):
    """May dang TAT: dat lai do phan giai / DPI / adbDebug va bat root."""
    if runner.ld.state(vm) != "off":
        return f"tắt máy #{vm} trước rồi mới chỉnh"
    runner.ld.check_display(vm)
    runner.ld.ensure_root(vm)
    got = check(_read(_lc(cfg_for(vm), vm), vm), cfg_for(vm).get("ldplayer"))
    bad = [n for k, n in (("display_ok", "màn hình"), ("adb_ok", "ADB"), ("root", "root")) if not got[k]]
    return f"máy #{vm} vẫn chưa đúng: {', '.join(bad)}" if bad else None


def copy(runner, src):
    """Chep may `src` thanh may moi (tat may nguon truoc). Khong xoa / sua may nao khac."""
    rows = parse_list2(runner.ld.run("list2"))
    if src not in [r["vm"] for r in rows]:
        return f"không có máy LDPlayer #{src}"
    if runner.ld.state(src) != "off" and not runner.ld.quit(src):
        return f"không tắt được máy #{src}"
    names, n = {r["name"] for r in rows}, len(rows)
    while f"AOW-{n}" in names:
        n += 1
    runner.ld.run("copy", "--name", f"AOW-{n}", "--from", src, timeout=900)
    if len(parse_list2(runner.ld.run("list2"))) <= len(rows):
        return "LDPlayer không tạo được máy mới (kiểm tra dung lượng ổ đĩa)"
    return None


__all__ = ["ACTIVE", "check", "copy", "fix", "hosts_error", "locked", "parse_list2", "save_hosts", "state"]
