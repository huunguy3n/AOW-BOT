"""28/12: Android cua LDPlayer tu khoi dong lai giua luc doi tai khoan -> cho len lai, nap lai 1 lan; file that nguyen ven."""
import hashlib
import subprocess
import types

import pytest

from bot import accounts, runner

CFG = {"ldplayer": {"boot_timeout": 1}}


class Dev:
    def __init__(self, up=True):
        self.log, self.up = [], up

    def reconnect(self):
        self.log.append("reconnect")

    def wait_ready(self, t):
        self.log.append("wait")
        return self.up


def _run(monkeypatch, results, boots, dev=None):
    r, dev, results, boots = runner.Runner.__new__(runner.Runner), dev or Dev(), list(results), list(boots)
    monkeypatch.setattr(runner.time, "sleep", lambda s: None)
    monkeypatch.setattr(accounts, "Host", lambda d, p: types.SimpleNamespace(
        boot_id=lambda: boots.pop(0) if len(boots) > 1 else boots[0]))

    def once(host, d, vm, cfg, code):
        x = results.pop(0)
        if isinstance(x, Exception):
            raise x
        return x
    r._load_account_once = once
    return r._load_account(dev, 1, "pkg", CFG, "acc04"), dev, results


@pytest.mark.parametrize("err", [accounts.LinkError("ghi file dinh danh sai checksum"),
                                 subprocess.TimeoutExpired("adb", 30), accounts.AccountError("khong thay du lieu game")])
def test_reboot_while_loading_is_retried_once(monkeypatch, err):
    got, dev, left = _run(monkeypatch, [err, True], ["a", "b"])
    assert got is True and dev.log == ["reconnect", "wait"] and not left


def test_reboot_right_after_loading_is_checked_again(monkeypatch):
    got, dev, _ = _run(monkeypatch, [True, False], ["a", "b"])
    assert got is True and "wait" in dev.log


def test_normal_load_and_real_refusal_are_not_retried(monkeypatch):
    got, dev, _ = _run(monkeypatch, [False], ["a"])
    assert got is False and not dev.log
    with pytest.raises(accounts.AccountError, match="CHUA co trong kho"):
        _run(monkeypatch, [accounts.AccountError("tai khoan tren may CHUA co trong kho"), True], ["a"])


def test_second_failure_and_dead_machine_raise(monkeypatch):
    e = accounts.LinkError("x")
    with pytest.raises(accounts.LinkError):
        _run(monkeypatch, [e, e], ["a", "b"])
    with pytest.raises(RuntimeError, match="khong len lai"):
        _run(monkeypatch, [e, True], ["a", "b"], Dev(up=False))


def test_broken_push_never_touches_the_real_file():
    cmds = []

    class D:
        def _cmd(self, *a, **k):
            cmds.append(a)
            s = a[-1]
            if "stat -c" in s:
                return "1000:1000"
            if "ls -Zd" in s:
                return "u:r:x /dir"
            return hashlib.sha256(b"do dang").hexdigest() if "sha256sum" in s else ""
    h = accounts.Host(D(), "pkg")
    with pytest.raises(accounts.LinkError):
        h.write(b"moi")
    assert not any("cp " in a[-1] for a in cmds)
