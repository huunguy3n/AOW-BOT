"""Tu don anh log cu (chu du an 20/12: "Tu xoa anh cu"; logs/human + logs/shots tang ~1,5 GB / ngay).

Chi xoa ANH trong DUNG 2 thu muc, cu hon `log_prune.days` ngay:
  logs/human : *_after.png, *_mark.png (giu *_before.png + events.jsonl - bot/imitate.py hoc tu do)
  logs/shots : moi anh, tru loai test / cong cu dung lai (KEEP_SHOTS)
Anh co ten duoc nhac trong ma / test / tai lieu cua repo -> giu. Khong bao gio dung toi backups/, data/, poc/."""
import logging
import os
import re
import threading
import time

log = logging.getLogger(__name__)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIRST_S, EVERY_S = 300, 24 * 3600       # lan dau sau khi bat bot 5 phut, roi moi ngay 1 lan
MIN_DAYS = 2                            # go nham so nho -> van giu it nhat 2 ngay
KEEP_SHOTS = re.compile(r"build_blocked|-follow_|intel_panel_unknown")
REF = re.compile(r"\d{8}-\d{6}(?:-i\d+)?(?:-\w+)?|\d{6}-i\d+-\w+-\d{3}")
TEXT_DIRS = ("bot", "tests", "tools", "docs", "src", "web", "templates", ".trail/learnings")
TEXT_EXT = (".py", ".md", ".html", ".json", ".yaml", ".txt")
_started = threading.Lock()


def wanted(kind, name):
    """Ham thuan: anh loai nay co duoc don khi da cu khong?"""
    if kind == "human":
        return name.endswith(("_after.png", "_mark.png"))
    return kind == "shots" and name.endswith((".png", ".jpg")) and not KEEP_SHOTS.search(name)


def referenced(root=ROOT):
    """Ten anh (khong duoi) duoc nhac trong van ban cua repo -> tuple de so dau ten."""
    files = [os.path.join(root, f) for f in ("CLAUDE.md", "config.yaml", "README.md")]
    for d in TEXT_DIRS:
        for r, _, fs in os.walk(os.path.join(root, d)):
            files += [os.path.join(r, f) for f in fs if f.endswith(TEXT_EXT)]
    out = set()
    for p in files:
        if os.path.exists(p):
            with open(p, encoding="utf8", errors="ignore") as f:
                out.update(REF.findall(f.read()))
    return tuple(out)


def run(days, root=ROOT, now=None):
    """Don 1 lan -> (so anh da xoa, so byte). Khong doc duoc danh sach anh can giu -> loi, KHONG xoa gi."""
    keep = referenced(root)
    cut = (now or time.time()) - max(float(days), MIN_DAYS) * 86400
    n = size = 0
    for kind in ("human", "shots"):
        for r, _, fs in os.walk(os.path.join(root, "logs", kind)):     # os.walk khong di theo lien ket
            for name in fs:
                if not wanted(kind, name) or name.startswith(keep):
                    continue
                p = os.path.join(r, name)
                try:
                    st = os.lstat(p)
                    if st.st_mtime >= cut:
                        continue
                    os.remove(p)
                except OSError:             # dang mo / vua bi xoa -> lan sau
                    continue
                n, size = n + 1, size + st.st_size
                if n % 200 == 0:
                    time.sleep(0.05)        # nhuong o dia cho bot
    return n, size


def _loop(get_cfg):
    time.sleep(FIRST_S)
    while True:
        try:
            c = get_cfg().get("log_prune") or {}
            if c.get("enabled", True) and c.get("days", 7):
                n, size = run(c.get("days", 7))
                log.info("Don anh log cu hon %s ngay: xoa %d anh, %.2f GB", c.get("days", 7), n, size / 1e9)
        except Exception as e:              # don loi khong duoc anh huong bot
            log.warning("Don anh log: loi %s", e)
        time.sleep(EVERY_S)


def start(get_cfg):
    """Bat luong don (1 lan / tien trinh, goi lai khong sao)."""
    if _started.acquire(blocking=False):
        threading.Thread(target=_loop, args=(get_cfg,), name="log-prune", daemon=True).start()
