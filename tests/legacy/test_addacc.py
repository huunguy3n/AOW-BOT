"""Them tai khoan tu web (21/12/2026): chon may, so tai khoan, huy an toan (bot/addacc.py, bot/accounts.py)."""
import contextlib
import copy
import time
from collections import deque
from types import SimpleNamespace

import pytest

from bot import accounts, addacc
from bot import runner as R
from bot.state import deep_merge
from web.server import create_app

CFG = {"ldplayer": {"max_running": 2}, "instances": list(range(13)),
       "accounts": {"hosts": [0, 1], "members": {i: f"acc{i:02d}" for i in range(13)}}}


def pp(jid, uuid="u"):
    return (f'<map><string name="JOY_ACCOUNT_ID">{jid}</string>'
            f'<string name="account_uuid">{uuid}</string></map>').encode()


# ---------- chon may ----------
def test_vm_choices_only_hosts_within_limit():
    rows = addacc.vm_choices(CFG, running=[0, 1])
    assert [r["vm"] for r in rows] == [0, 1] and all(r["ok"] for r in rows)
    one = {**CFG, "ldplayer": {"max_running": 1}}
    assert [r["vm"] for r in addacc.vm_choices(one, running=[0])] == [0]


def test_vm_choices_off_vm_when_slots_full():
    rows = addacc.vm_choices({**CFG, "accounts": {**CFG["accounts"], "hosts": [0, 1]}}, running=[0, 5])
    assert rows[0]["ok"] and not rows[1]["ok"] and "2 máy" in rows[1]["why"]


def test_vm_choices_busy_waits_and_one_flow_at_a_time():
    rows = addacc.vm_choices(CFG, running=[0, 1], busy_vms={1})
    assert rows[1]["ok"] and rows[1]["wait"] and not rows[0]["wait"]
    assert not any(r["ok"] for r in addacc.vm_choices(CFG, [0, 1], held=0))


def test_vm_choices_feature_off():
    assert addacc.vm_choices({"accounts": {"hosts": [0, 1], "members": {}}}, [0]) == []


# ---------- so tai khoan ----------
def test_free_numbers_are_the_smallest_unused():
    assert addacc.free_numbers(CFG) == [{"n": 13}, {"n": 14}]
    gap = {**CFG, "instances": [0, 1, 3], "accounts": {"hosts": [0, 1], "members": {0: "a", 1: "b", 3: "c"}}}
    assert addacc.free_numbers(gap) == [{"n": 2}, {"n": 4}]


@pytest.mark.parametrize("number,code,why", [
    (13, "acc13", None),
    ("14", "my_acc-1", None),
    (5, "acc99", "đã có"),
    (-1, "x", "từ 0"),
    ("1.5", "x", "phải là số"),
    ("abc", "x", "phải là số"),
    (13, "acc 13", "mã chỉ"),
    (13, "acc01", "đã có trong kho"),
    (13, "bo-1", "đã có trong kho"),
    (13, "_chua_luu", "đã có trong kho"),
])
def test_check_number(number, code, why):
    got = addacc.check_number(CFG, number, code, {"bo-1": {}})
    assert got is None if why is None else why in got


def test_code_for():
    assert addacc.code_for(13) == "acc13" and addacc.code_for(7) == "acc07"


def test_add_number_in_place():
    lst = [1, 0, 2]                 # 28/12: thu tu chu du an xep trong config phai giu nguyen
    same = addacc.add_number(lst, 13)
    addacc.add_number(lst, 13)
    assert same is lst and lst == [1, 0, 2, 13]


def test_members_from_settings_string_keys():
    cfg = {"accounts": {"hosts": [0, 1], "members": {0: "acc00", "13": "acc13"}}}
    assert accounts.members(cfg) == {0: "acc00", 13: "acc13"}
    assert accounts.vm_of(cfg, 13) == 1


# ---------- ghi / huy an toan ----------
class FakeHost:
    def __init__(self, data):
        self.data, self.writes = data, []

    @contextlib.contextmanager
    def locked(self):
        yield {"keep": False}

    def read(self):
        return self.data

    def require_root(self):
        pass

    def remove(self):
        self.data = None

    def write(self, data):
        self.writes.append(data)
        self.data = data


@pytest.fixture
def store(tmp_path):
    s = accounts.Store([str(tmp_path / "e"), str(tmp_path / "d")], str(tmp_path / "idx.json"))
    s.save("acc00", pp("A"))
    return s


def test_clear_for_new_saves_then_removes(store):
    h = FakeHost(pp("A"))
    assert accounts.clear_for_new(h, store) == "acc00" and h.data is None


def test_clear_for_new_refuses_unregistered(store):
    h = FakeHost(pp("Z"))
    with pytest.raises(accounts.AccountError):
        accounts.clear_for_new(h, store)
    assert h.data == pp("Z")


def test_put_back_parks_unregistered_on_both_dirs(store, tmp_path):
    h = FakeHost(pp("NEW"))
    assert accounts.put_back(h, store, "acc00") == "parked"
    assert h.data == pp("A")
    for d in ("e", "d"):
        parked = list((tmp_path / d / "_chua_luu").rglob("playerprefs.xml"))
        assert len(parked) == 1 and parked[0].read_bytes() == pp("NEW")
    assert "_chua_luu" not in store.accounts()


def test_put_back_registered_untouched(store):
    h = FakeHost(pp("A"))
    assert accounts.put_back(h, store, "acc00") == "registered" and h.writes == []


def test_put_back_no_prev_removes_after_park(store, tmp_path):
    h = FakeHost(pp("NEW"))
    assert accounts.put_back(h, store, None) == "parked" and h.data is None
    assert list((tmp_path / "e" / "_chua_luu").rglob("playerprefs.xml"))


# ---------- runner giu may ----------
def test_runner_hold_leaves_other_machines_usable():
    r = R.Runner.__new__(R.Runner)
    r._busy, r._held = {}, {}
    r._wake = type("W", (), {"set": lambda self: None})()
    r.base_cfg = CFG
    r.store = type("S", (), {"cfg_for": lambda self, b, i=None: CFG})()
    assert not r._blocked(4)
    r.hold_vm(0, "thêm tài khoản")
    assert not r._blocked(4) and R._pick(r, CFG, 4) == 1       # may 1 con ranh
    r.hold_vm(1, "thêm tài khoản")
    assert r._blocked(4) and r._blocked(3)
    r.release_vm(0)
    assert not r._blocked(4) and R._pick(r, CFG, 3) == 0
    r._busy, r._assigned = {3: object()}, {3: 0}
    assert r.busy_vms() == {0} and r.busy_on(0) and r._blocked(5)


# ---------- luong day du qua web (may / game gia, kho tam) ----------
class FakeDev:
    def _cmd(self, *a):
        return ""


class FakeStore:
    def __init__(self):
        self.settings, self.flags = {"global": {}}, {}

    def cfg_for(self, base, idx=None):
        return deep_merge(base, self.settings["global"])

    def set_settings(self, scope, data):
        self.settings["global"] = deep_merge(self.settings["global"], data)

    def update(self, idx, **kw):
        self.flags[idx] = kw


def _wait(c, phase):
    for _ in range(100):
        st = c.get("/api/accounts/add").get_json()
        if st["phase"] == phase:
            return st
        time.sleep(0.05)
    raise AssertionError(st)


@pytest.fixture
def web(store, monkeypatch):
    host = FakeHost(pp("A"))
    monkeypatch.setattr(accounts, "Host", lambda dev, pkg: host)
    monkeypatch.setattr(accounts, "store_from", lambda cfg: store)
    store.save("bo-1", pp("DRAFT"))
    held = {}
    cfg = copy.deepcopy(CFG)
    cfg["ldplayer"]["game_package"] = "pkg"
    runner = SimpleNamespace(base_cfg=cfg, store=FakeStore(), ld=SimpleNamespace(running=lambda: [0, 1]),
                             busy_vms=set, busy_on=lambda vm: False, open_vm=lambda vm, c: FakeDev(),
                             hold_vm=held.__setitem__, release_vm=held.pop)
    c = create_app(runner, runner.store, SimpleNamespace(lines=deque())).test_client()
    return c, host, runner, held


def test_web_flow_guest_save(web, store):
    c, host, runner, held = web
    assert c.post("/api/accounts/add", json={"action": "start", "vm": 1, "kind": "guest"}).status_code == 200
    st = _wait(c, "cho_nguoi_dung")
    assert held == {1: "thêm tài khoản"} and host.data is None and st["prev"] == "acc00"
    host.data = pp("NEW13")                       # nguoi dung vao game bang khach moi
    bad = c.post("/api/accounts/add", json={"action": "save", "number": 3, "code": ""})
    assert bad.status_code == 400 and "đã có" in bad.get_json()["error"]
    assert c.post("/api/accounts/add", json={"action": "save", "number": 13, "code": ""}).status_code == 200
    assert store.accounts()["acc13"] and held == {}
    assert accounts.members(runner.store.cfg_for(runner.base_cfg))[13] == "acc13"
    assert 13 in runner.base_cfg["instances"] and runner.store.flags[13] == {"enabled": True}
    assert c.get("/api/accounts/add").get_json()["phase"] == "xong"


def test_web_flow_link_cancel_parks(web, store, tmp_path):
    c, host, _, held = web
    assert c.post("/api/accounts/add", json={"action": "start", "vm": 0, "kind": "link"}).status_code == 200
    _wait(c, "cho_nguoi_dung")
    assert host.data == pp("DRAFT")
    host.data = pp("EMAIL")                       # da doi tai khoan trong game, roi bam Huy
    assert c.post("/api/accounts/add", json={"action": "cancel"}).status_code == 200
    assert host.data == pp("A") and held == {}
    assert list((tmp_path / "d" / "_chua_luu").rglob("playerprefs.xml"))


def test_web_flow_save_same_identity_refused(web, store):
    c, _, _, held = web
    c.post("/api/accounts/add", json={"action": "start", "vm": 0, "kind": "link"})
    _wait(c, "cho_nguoi_dung")                    # chua doi gi: van la khach nhap bo-1
    r = c.post("/api/accounts/add", json={"action": "save", "number": 14, "code": ""})
    assert r.status_code == 400 and "bo-1" in r.get_json()["error"]
    assert c.get("/api/accounts/add").get_json()["phase"] == "cho_nguoi_dung" and held == {0: "thêm tài khoản"}
