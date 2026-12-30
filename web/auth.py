"""Mo web trong mang LAN (--lan): mat khau (HTTP Basic) cho may khac + chan POST tu trang web la.

Trinh duyet tren chinh may chay bot (http://localhost) khong phai nhap mat khau.
HTTP khong ma hoa: khong mo cong thang ra Internet; muon vao tu ngoai thi di qua duong ham HTTPS
(cloudflared), khi do IP that cua khach lay o header CF-Connecting-IP.

Chong do mat khau (chi voi may khac, localhost khong tinh): moi IP toi da RATE_MAX yeu cau / phut;
sai MAX_FAILS mat khau KHAC NHAU trong FAIL_WINDOW_S thi khoa IP do BLOCK_S, tai pham khoa lau gap doi
(toi da BLOCK_MAX_S). Trang thai nam trong bo nho: khoi dong lai web la mo khoa.
"""
import hashlib
import hmac
import ipaddress
import logging
import os
import secrets
import socket
import threading
import time
from urllib.parse import urlsplit

from flask import Response, request

PW_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "web_password.txt")
LOCAL_ADDRS = {"127.0.0.1", "::1"}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
WRONG_PW_DELAY_S = 1.0

RATE_MAX = 300              # yeu cau / RATE_WINDOW_S / IP (trang tu hoi /api/state moi 3 s)
RATE_WINDOW_S = 60
MAX_FAILS = 5
FAIL_WINDOW_S = 600
BLOCK_S = 900
BLOCK_MAX_S = 86400
MAX_TRACKED = 5000          # tran so IP nho, tranh phinh bo nho

log = logging.getLogger("aow")


class Guard:
    """Dem yeu cau va mat khau sai theo IP. `check` la mot khoi co khoa: gui song song cung khong lach duoc."""

    def __init__(self, password, clock=time.monotonic):
        self.password = password.encode()
        self.clock = clock
        self.ips = {}
        self.lock = threading.Lock()

    def _entry(self, ip, now):
        e = self.ips.get(ip)
        if e is None:
            if len(self.ips) >= MAX_TRACKED:
                self._prune(now)
            e = self.ips[ip] = {"start": now, "n": 0, "fails": {}, "until": 0.0, "strikes": 0, "seen": now}
        if now - e["seen"] > BLOCK_MAX_S:
            e["strikes"] = 0
        e["seen"] = now
        return e

    def _prune(self, now):
        for ip in [k for k, e in self.ips.items() if e["until"] <= now and now - e["seen"] > FAIL_WINDOW_S]:
            del self.ips[ip]
        # van day (bi quet tu rat nhieu IP): bo IP khong bi khoa, cu nhat truoc
        free = sorted((k for k, e in self.ips.items() if e["until"] <= now), key=lambda k: self.ips[k]["seen"])
        for ip in free[:max(0, len(self.ips) - MAX_TRACKED * 9 // 10)]:
            del self.ips[ip]

    def check(self, ip, given):
        """given = mat khau gui len | None. Tra (ma HTTP | None neu cho qua, so giay cho)."""
        with self.lock:
            now = self.clock()
            e = self._entry(ip, now)
            if e["until"] > now:
                return 429, int(e["until"] - now) + 1
            if now - e["start"] >= RATE_WINDOW_S:
                e["start"], e["n"] = now, 0
            e["n"] += 1
            if e["n"] > RATE_MAX:
                return 429, int(e["start"] + RATE_WINDOW_S - now) + 1
            if given is None:
                return 401, 0
            if hmac.compare_digest(given.encode(), self.password):
                e["fails"], e["strikes"] = {}, 0
                return None, 0
            # trinh duyet gui lai cung mot mat khau cu nhieu lan chi tinh 1
            e["fails"] = {k: t for k, t in e["fails"].items() if now - t < FAIL_WINDOW_S}
            e["fails"][hashlib.sha256(given.encode()).digest()] = now
            if len(e["fails"]) < MAX_FAILS:
                return 401, 0
            wait = min(BLOCK_S * 2 ** e["strikes"], BLOCK_MAX_S)
            e["until"], e["strikes"], e["fails"] = now + wait, e["strikes"] + 1, {}
            log.warning("Web: khoa IP %s trong %d phut vi sai mat khau %d lan", ip, wait // 60, MAX_FAILS)
            return 429, wait


def load_password(path=PW_FILE):
    """Mat khau web trong data/web_password.txt (gitignore); chua co / rong thi tu sinh."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            pw = f.read().strip()
    except FileNotFoundError:
        pw = ""
    if not pw:
        pw = secrets.token_urlsafe(9)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(pw + "\n")
    return pw


def lan_ip():
    """Dia chi IP cua may trong mang LAN (khong gui goi tin nao) | None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return None


def _is_local():
    # kiem ca Host: trang web la tro ten mien ve 127.0.0.1 (DNS rebinding) khong duoc mien mat khau.
    # Co CF-Connecting-IP = di qua duong ham Cloudflare, khong bao gio coi la may nay.
    return (request.remote_addr in LOCAL_ADDRS and urlsplit("//" + request.host).hostname in LOCAL_HOSTS
            and "CF-Connecting-IP" not in request.headers)


def client_ip():
    """IP de dem. CF-Connecting-IP chi tin khi ket noi toi tu chinh may nay (cloudflared),
    may trong LAN tu dat header khong doi duoc IP. IPv6 gom theo /64."""
    ip = request.remote_addr or ""
    if ip in LOCAL_ADDRS:
        ip = request.headers.get("CF-Connecting-IP", ip).strip()
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip[:64]
    if addr.version == 6:
        if addr.ipv4_mapped:
            return str(addr.ipv4_mapped)
        return str(ipaddress.ip_network(f"{addr}/64", strict=False))
    return str(addr)


def install(app, password):
    """Gan kiem tra truoc moi request."""
    limiter = Guard(password)
    app.extensions["aow_guard"] = limiter

    @app.before_request
    def guard():
        origin = request.headers.get("Origin")
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin and urlsplit(origin).netloc != request.host:
            return Response("Origin khong hop le", 403)
        if _is_local():
            return None
        auth = request.authorization
        given = auth.password if auth else None
        code, wait = limiter.check(client_ip(), given)
        if code is None:
            return None
        if code == 429:
            return Response("Qua nhieu yeu cau hoac sai mat khau qua nhieu lan, thu lai sau", 429,
                            {"Retry-After": str(wait)})
        if given is not None:
            time.sleep(WRONG_PW_DELAY_S)
        return Response("Can mat khau", 401, {"WWW-Authenticate": 'Basic realm="AOW-BOT", charset="UTF-8"'})
