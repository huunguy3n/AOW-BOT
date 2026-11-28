"""Mo web trong mang LAN (--lan): mat khau (HTTP Basic) cho may khac + chan POST tu trang web la.

Trinh duyet tren chinh may chay bot (http://localhost) khong phai nhap mat khau.
HTTP khong ma hoa: chi dung trong mang nha tin cay, khong mo cong ra Internet.
"""
import hmac
import os
import secrets
import socket
import time
from urllib.parse import urlsplit

from flask import Response, request

PW_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "web_password.txt")
LOCAL_ADDRS = {"127.0.0.1", "::1"}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
WRONG_PW_DELAY_S = 1.0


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
    # kiem ca Host: trang web la tro ten mien ve 127.0.0.1 (DNS rebinding) khong duoc mien mat khau
    return request.remote_addr in LOCAL_ADDRS and urlsplit("//" + request.host).hostname in LOCAL_HOSTS


def install(app, password):
    """Gan kiem tra truoc moi request."""
    @app.before_request
    def guard():
        origin = request.headers.get("Origin")
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin and urlsplit(origin).netloc != request.host:
            return Response("Origin khong hop le", 403)
        if _is_local():
            return None
        auth = request.authorization
        if auth and auth.password is not None:
            if hmac.compare_digest(auth.password.encode(), password.encode()):
                return None
            time.sleep(WRONG_PW_DELAY_S)
        return Response("Can mat khau", 401, {"WWW-Authenticate": 'Basic realm="AOW-BOT", charset="UTF-8"'})
