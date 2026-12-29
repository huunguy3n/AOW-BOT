"""Web trong mang LAN (--lan): may khac phai co mat khau, localhost thi khong, POST tu trang la bi chan."""
import base64
import importlib.util
import os
from collections import deque
from types import SimpleNamespace

import pytest

from web import auth
from web.server import create_app, serve

_spec = importlib.util.spec_from_file_location(
    "aow_main_lan", os.path.join(os.path.dirname(__file__), "..", "..", "main.py"))
main = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(main)

LAN = {"REMOTE_ADDR": "192.168.1.50"}
URL = "http://192.168.1.10:8080"


def _client(password="mat-khau-thu"):
    runner = SimpleNamespace(base_cfg={}, start=lambda: None, stop=lambda: None)
    return create_app(runner, None, SimpleNamespace(lines=deque(["a"])), password).test_client()


def _basic(pw):
    return {"Authorization": "Basic " + base64.b64encode(f"x:{pw}".encode()).decode()}


def test_lan_needs_password(monkeypatch):
    monkeypatch.setattr(auth, "WRONG_PW_DELAY_S", 0)
    c = _client()
    r = c.get("/api/logs", base_url=URL, environ_base=LAN)
    assert r.status_code == 401 and "Basic" in r.headers["WWW-Authenticate"]
    assert c.get("/api/logs", base_url=URL, environ_base=LAN, headers=_basic("sai")).status_code == 401
    assert c.get("/api/logs", base_url=URL, environ_base=LAN, headers=_basic("mat-khau-thu")).status_code == 200


def test_localhost_needs_no_password():
    assert _client().get("/api/logs", base_url="http://localhost:8080").status_code == 200


def test_loopback_with_foreign_host_needs_password():
    assert _client().get("/api/logs", base_url="http://evil.example:8080").status_code == 401


def test_cross_origin_post_blocked():
    c = _client()
    h = {**_basic("mat-khau-thu"), "Origin": "http://evil.example"}
    r = c.post("/api/runner", base_url=URL, environ_base=LAN, headers=h, json={"action": "stop"})
    assert r.status_code == 403
    h["Origin"] = URL
    r = c.post("/api/runner", base_url=URL, environ_base=LAN, headers=h, json={"action": "stop"})
    assert r.status_code == 200


def test_serve_refuses_lan_without_password():
    with pytest.raises(ValueError):
        serve(None, None, None, host="0.0.0.0")


def test_password_generated_once_and_kept(tmp_path):
    p = str(tmp_path / "data" / "web_password.txt")
    pw = auth.load_password(p)
    assert len(pw) >= 12 and auth.load_password(p) == pw


def test_password_edited_by_notepad(tmp_path):
    p = tmp_path / "pw.txt"
    p.write_text("cua-toi\r\n", encoding="utf-8-sig")
    assert auth.load_password(str(p)) == "cua-toi"


def test_launch_web_lan(monkeypatch):
    monkeypatch.setattr(auth, "load_password", lambda: "pw")
    calls = []
    main.launch_web(None, None, None, 8080, serve_fn=lambda *a: calls.append(a[3:]), lan=True)
    main.launch_web(None, None, None, 8080, serve_fn=lambda *a: calls.append(a[3:]))
    assert calls == [(8080, "0.0.0.0", "pw"), (8080,)]
    assert main.build_parser().parse_args(["--web"]).lan is False


def _get(c, pw=None, ip="192.168.1.50", cf=None, url=URL):
    h = {**(_basic(pw) if pw else {}), **({"CF-Connecting-IP": cf} if cf else {})}
    return c.get("/api/logs", base_url=url, environ_base={"REMOTE_ADDR": ip}, headers=h)


def test_bruteforce_blocks_ip_even_with_right_password(monkeypatch):
    monkeypatch.setattr(auth, "WRONG_PW_DELAY_S", 0)
    c = _client()
    codes = [_get(c, f"sai{i}").status_code for i in range(auth.MAX_FAILS)]
    assert codes == [401] * (auth.MAX_FAILS - 1) + [429]
    r = _get(c, "mat-khau-thu")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 800
    assert _get(c, "mat-khau-thu", ip="192.168.1.51").status_code == 200


def test_same_wrong_password_counts_once(monkeypatch):
    monkeypatch.setattr(auth, "WRONG_PW_DELAY_S", 0)
    c = _client()
    for _ in range(20):
        assert _get(c, "cu").status_code == 401
        assert _get(c).status_code == 401
    assert _get(c, "mat-khau-thu").status_code == 200


def test_tunnel_counts_real_ip_and_lan_cannot_spoof(monkeypatch):
    monkeypatch.setattr(auth, "WRONG_PW_DELAY_S", 0)
    c = _client()
    tunnel = {"ip": "127.0.0.1", "url": "https://abc.trycloudflare.com"}
    for i in range(auth.MAX_FAILS):
        _get(c, f"sai{i}", cf="203.0.113.7", **tunnel)
    assert _get(c, "mat-khau-thu", cf="203.0.113.7", **tunnel).status_code == 429
    assert _get(c, "mat-khau-thu", cf="203.0.113.8", **tunnel).status_code == 200
    assert _get(c, url="http://localhost:8080", ip="127.0.0.1").status_code == 200
    assert _get(c, url="http://localhost:8080", ip="127.0.0.1", cf="203.0.113.9").status_code == 401
    for i in range(auth.MAX_FAILS):      # may LAN doi header lien tuc van bi dem chung mot IP
        _get(c, f"sai{i}", cf=f"198.51.100.{i}")
    assert _get(c, "mat-khau-thu", cf="198.51.100.99").status_code == 429


def test_block_expires_and_doubles():
    now = [0.0]
    g = auth.Guard("dung", clock=lambda: now[0])
    for wait in (auth.BLOCK_S, auth.BLOCK_S * 2):
        for i in range(auth.MAX_FAILS):
            last = g.check("a", f"sai{i}")
        assert last == (429, wait)
        now[0] += wait + 1
    assert g.check("a", "dung") == (None, 0)


def test_rate_limit_per_ip(monkeypatch):
    monkeypatch.setattr(auth, "RATE_MAX", 3)
    now = [0.0]
    g = auth.Guard("dung", clock=lambda: now[0])
    assert [g.check("a", "dung")[0] for _ in range(4)] == [None, None, None, 429]
    assert g.check("b", "dung") == (None, 0)
    now[0] += auth.RATE_WINDOW_S
    assert g.check("a", "dung") == (None, 0)


def test_tracked_ips_stay_bounded(monkeypatch):
    monkeypatch.setattr(auth, "MAX_TRACKED", 50)
    g = auth.Guard("dung")
    for i in range(500):
        g.check(str(i), None)
    assert len(g.ips) <= 50
