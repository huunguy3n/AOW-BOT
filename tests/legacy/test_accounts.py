"""Bo doi tai khoan: khong bao gio mat tai khoan."""
import collections
import contextlib
import json

import pytest

from bot import accounts
from bot.device import Device, LDConsole
from bot.runner import Runner, _vm


def prefs(who, extra=""):
    return (f'<?xml version="1.0"?><map><string name="JOY_ACCOUNT_ID">{who}</string>'
            f'<string name="account_uuid">u-{who}</string>{extra}</map>').encode()


class FakeHost:
    def __init__(self, data, fail=()):
        self.data, self.fail, self.state = data, list(fail), None

    @contextlib.contextmanager
    def locked(self):
        self.state = {"keep": False}
        yield self.state

    def require_root(self):
        pass

    def read(self):
        return self.data

    def write(self, data):
        if self.fail and self.fail.pop(0):
            self.data = b"hong"
            raise accounts.AccountError("ghi hong")
        self.data = data


@pytest.fixture
def store(tmp_path):
    s = accounts.Store([str(tmp_path / "e"), str(tmp_path / "d")], str(tmp_path / "accounts.json"), history=2)
    s.save("a", prefs("A"))
    s.save("b", prefs("B"))
    return s


def test_identity_needs_both_keys():
    assert accounts.identity(prefs("A"))["JOY_ACCOUNT_ID"] == accounts.sha(b"A")[:10]
    assert accounts.identity(b"<map/>") is None
    assert accounts.identity(b"hong") is None


def test_switch_saves_current_then_writes_target(store):
    host = FakeHost(prefs("A", "<int name='x' value='1'/>"))
    assert accounts.switch(host, store, "b") == "switched"
    assert host.data == prefs("B")
    assert store.load("a") == prefs("A", "<int name='x' value='1'/>")


def test_switch_refuses_unregistered_account(store):
    host = FakeHost(prefs("C"))
    with pytest.raises(accounts.AccountError):
        accounts.switch(host, store, "b")
    assert host.data == prefs("C")


def test_slot_never_takes_another_identity(store):
    with pytest.raises(accounts.AccountError):
        store.save("a", prefs("C"))
    with pytest.raises(accounts.AccountError):
        store.save("c", prefs("A"))
    assert store.load("a") == prefs("A")


def test_failed_write_restores_current(store):
    host = FakeHost(prefs("A"), fail=[True])
    with pytest.raises(accounts.AccountError):
        accounts.switch(host, store, "b")
    assert host.data == prefs("A") and not host.state["keep"]


def test_failed_restore_keeps_game_locked(store):
    host = FakeHost(prefs("A"), fail=[True, True])
    with pytest.raises(accounts.AccountError):
        accounts.switch(host, store, "b")
    assert host.state["keep"]


def test_load_falls_back_to_second_copy_and_history_is_capped(store, tmp_path):
    for i in range(4):
        store.save("a", prefs("A", f"<int name='x' value='{i}'/>"))
    assert len(list((tmp_path / "e" / "a" / "history").iterdir())) == 2
    (tmp_path / "e" / "a" / accounts.FILE).write_bytes(b"hong")
    assert store.load("a") == prefs("A", "<int name='x' value='3'/>")


SHARED = {"accounts": {"hosts": [0], "members": {0: "acc00", "2": "acc02"}}}


def runner(cfg=SHARED, busy=(), queue=()):
    r = Runner.__new__(Runner)
    r.base_cfg = {}
    r.store = type("S", (), {"cfg_for": lambda self, base, idx=None: cfg})()
    r._busy = dict.fromkeys(busy)
    r.queue = collections.deque(queue)
    return r


def test_members_share_host_machine():
    assert accounts.vm_of(SHARED, 2) == 0 and accounts.vm_of(SHARED, 1) == 1
    assert accounts.vm_of({"accounts": {"members": {}}}, 2) == 2
    assert Device("adb", 2, vm=0).serial == "emulator-5554" and Device("adb", 2, vm=0).idx == 2


def test_host_account_must_be_a_member():
    cfg = {"accounts": {"hosts": [0], "members": {2: "acc02"}}}
    assert accounts.conflict(cfg, 0) and not accounts.conflict(cfg, 2) and not accounts.conflict(SHARED, 0)
    assert not accounts.conflict({}, 0)


def test_two_accounts_of_one_machine_never_run_together():
    r = runner(busy=[0], queue=[2, 1])
    r._assigned = {0: 0}                             # #0 dang chay tren may 0 (may duy nhat)
    assert r._blocked(2) and not r._blocked(1)
    assert r._take() == 1 and list(r.queue) == [2]   # 2 cho may #0 ranh, khong bi mat
    r._busy.clear()
    r._assigned.clear()
    assert r._take() == 2


def test_without_members_runner_behaves_as_before():
    r = runner({}, busy=[0], queue=[0, 2])
    assert _vm(r, 2) == 2 and not r._blocked(2)
    assert r._take() == 2 and not r.queue            # may dang chay: bo khoi hang doi nhu cu


@pytest.mark.parametrize("root,off,want", [(True, True, "ok"), (False, True, "set"), (None, True, "set"),
                                           (False, False, "running")])
def test_root_is_set_only_when_machine_is_off(tmp_path, root, off, want):
    (tmp_path / "leidian0.config").write_text(json.dumps({} if root is None else {"basicSettings.rootMode": root}))
    ld = LDConsole({"ldconsole": "x", "config_dir": str(tmp_path), "config_settle_s": 0})
    calls = []
    ld.run = lambda *a, **k: calls.append(a) or ""
    ld.is_off = lambda idx: off
    assert ld.ensure_root(0) == want
    assert calls == ([("modify", "--index", 0, "--root", 1)] if want == "set" else [])


def test_even_accounts_on_first_host_odd_on_second():
    cfg = {"accounts": {"hosts": [0, 1], "members": {i: f"acc{i:02d}" for i in range(11)}}}
    assert [accounts.vm_of(cfg, i) for i in range(11)] == [i % 2 for i in range(11)]
    assert not any(accounts.conflict(cfg, i) for i in range(11))
    del cfg["accounts"]["members"][1]
    assert accounts.conflict(cfg, 1)


def test_create_saves_current_then_registers_new_guest(store):
    host = FakeHost(prefs("A", "<int name='x' value='9'/>"))
    host.remove = lambda: setattr(host, "data", None)
    accounts.create(host, store, "n", lambda: setattr(host, "data", prefs("N")), settle=0)
    assert store.load("n") == prefs("N") and store.load("a") == prefs("A", "<int name='x' value='9'/>")


def test_create_never_removes_an_unsaved_account(store):
    host = FakeHost(prefs("C"))
    host.remove = lambda: setattr(host, "data", None)
    with pytest.raises(accounts.AccountError):
        accounts.create(host, store, "n", lambda: None, settle=0)
    assert host.data == prefs("C")


def test_pick_vm_prefers_the_machine_already_holding_the_account():
    pool, holding = [0, 1, 2], {0: 5, 1: 7}
    assert accounts.pick_vm(pool, 7, holding) == 1
    assert accounts.pick_vm(pool, 9, holding) == 2                       # may chua giu ai
    assert accounts.pick_vm(pool, 7, holding, unavailable={1}) == 2
    assert accounts.pick_vm(pool, 9, holding, unavailable={0, 1, 2}) is None
    assert accounts.pick_vm(pool, 9, holding, running=[1]) == 1          # may dang bat truoc may tat
    assert accounts.pick_vm(pool, 5, holding, running=[1, 2], slots=2) == 2   # may giu #5 dang tat, het cho bat them
    assert accounts.pick_vm(pool, 5, holding, running=[1], slots=2) == 0


def test_three_slots_spread_thirteen_accounts_over_free_machines():
    cfg = {"accounts": {"hosts": [0, 1, 2], "members": {i: f"acc{i:02d}" for i in range(13)}}}
    r = runner(cfg)
    r.ld = type("L", (), {"running": lambda self: []})()
    for i in (4, 6, 8):                       # ca 3 deu "so chan": luat cu se xep hang tren 1 may
        assert not r._blocked(i) and r._assign(i)
        r._busy[i] = None
    assert sorted(r._assigned.values()) == [0, 1, 2]
    assert r._blocked(9) and _vm(r, 4) != _vm(r, 6)
    r._busy.pop(6)
    freed = r._assigned.pop(6)
    assert not r._blocked(9) and r._assign(9) and r._assigned[9] == freed
