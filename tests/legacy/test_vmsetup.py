"""24/12 (chu du an): hop "May LDPlayer" - doi so instance: xem may, chon may chay tai khoan, chep them may."""
from bot import accounts, state, vmsetup

LIST = "0,LDPlayer,1,2,1,3,4,540,960,240\n1,LDPlayer-1,0,0,0,-1,-1,540,960,240\n"


class Ld:
    exe = "ldconsole.exe"

    def __init__(self, states=None):
        self.rows, self.calls, self.states = LIST, [], states or {}

    def run(self, *a, **k):
        if a[0] == "copy":
            self.calls.append(a)
            self.rows += f"2,{a[2]},0,0,0,-1,-1,540,960,240\n"
        return self.rows

    def state(self, vm):
        return self.states.get(vm, "off")

    def quit(self, vm):
        self.calls.append(("quit", vm))
        return True


class Runner:
    def __init__(self, running=False, busy=(), **k):
        self.running, self._b, self.ld = running, set(busy), Ld(**k)

    def busy_vms(self):
        return self._b


def test_parse_and_check():
    rows = vmsetup.parse_list2(LIST)
    assert [(r["vm"], r["running"]) for r in rows] == [(0, True), (1, False)]
    ok = {"advancedSettings.resolution": {"width": 540, "height": 960}, "advancedSettings.resolutionDpi": 240,
          "basicSettings.adbDebug": 1, "basicSettings.rootMode": True}
    assert vmsetup.check(ok, {}) == {"display_ok": True, "adb_ok": True, "root": True}
    assert vmsetup.check({}, {}) == {"display_ok": False, "adb_ok": False, "root": False}
    assert vmsetup.check(None, {}) == {"display_ok": None, "adb_ok": None, "root": None}


def test_save_hosts_validates_and_writes_settings(monkeypatch):
    saved = []
    monkeypatch.setattr(state, "_save", lambda *a: saved.append(a))
    store = state.Store.__new__(state.Store)
    store.settings = {}
    r = Runner()
    assert "ít nhất" in vmsetup.save_hosts(r, store, [], True)
    assert "#5" in vmsetup.save_hosts(r, store, [0, 5], True)
    assert not saved
    assert vmsetup.save_hosts(r, store, [1, 0], True) is None
    cfg = store.cfg_for({"accounts": {"hosts": [0], "members": {0: "a", 1: "b", 2: "c"}}, "ldplayer": {}})
    assert accounts.hosts(cfg) == [0, 1] and cfg["schedule"]["parallel"] == 2 and cfg["ldplayer"]["max_running"] == 2
    assert [accounts.vm_of(cfg, i) for i in (0, 1, 2)] == [0, 1, 0]


def test_locked_while_bot_runs_or_account_is_being_added():
    assert vmsetup.locked(Runner()) is None
    assert vmsetup.locked(Runner(running=True))
    assert vmsetup.locked(Runner(busy=[0]))
    assert vmsetup.locked(Runner(), adding=True)


def test_copy_turns_source_off_and_adds_one_machine():
    r = Runner(states={0: "on"})
    assert vmsetup.copy(r, 0) is None
    assert r.ld.calls == [("quit", 0), ("copy", "--name", "AOW-2", "--from", 0)]
    assert "#9" in vmsetup.copy(Runner(), 9)
