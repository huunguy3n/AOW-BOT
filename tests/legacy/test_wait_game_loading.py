"""31/12: game ket o man tai 0% -> mo lai 1 lan roi bo luot, khong chay cac buoc tren man tai; hop ANR -> Wait."""
import types

import pytest

from bot import runner, screens


def _setup(monkeypatch, frames):
    clock = [0.0]
    monkeypatch.setattr(runner.time, "time", lambda: clock[0])
    monkeypatch.setattr(runner.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + max(s, 1)))
    monkeypatch.setattr(screens, "identify", lambda img, v: frames(clock[0]))
    calls = []
    dev = types.SimpleNamespace(idx=1, dead=False, app_alive=lambda p: True, screencap=lambda tries=1: None,
                                force_stop=lambda p: calls.append("stop"), tap=lambda x, y: calls.append("tap"),
                                start_app=lambda p: None)
    r = runner.Runner.__new__(runner.Runner)
    r.ld = types.SimpleNamespace(runapp=lambda vm, p: calls.append("run"))
    monkeypatch.setattr(runner, "_vm", lambda self, idx: 0)
    return r, types.SimpleNamespace(dev=dev, v=None), calls


def test_stuck_loading_restarts_once_then_gives_up(monkeypatch):
    r, ctx, calls = _setup(monkeypatch, lambda t: ("loading", None))
    with pytest.raises(RuntimeError, match="man tai"):
        r._wait_game(ctx, {"ldplayer": {}}, "pkg")
    assert calls == ["stop", "run"]


def test_slow_loading_is_waited_for(monkeypatch):
    r, ctx, calls = _setup(monkeypatch, lambda t: ("city", None) if t > 80 else ("loading", None))
    r._wait_game(ctx, {"ldplayer": {}}, "pkg")
    assert calls == []


def test_anr_dialog_taps_wait(monkeypatch):
    r, ctx, calls = _setup(monkeypatch,
                           lambda t: ("city", None) if t > 20 else ("popup", ("common/anr_wait", (140, 573, 1.0))))
    r._wait_game(ctx, {"ldplayer": {}}, "pkg")
    assert calls and set(calls) == {"tap"}
