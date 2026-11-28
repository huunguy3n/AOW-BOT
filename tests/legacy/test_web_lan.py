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
