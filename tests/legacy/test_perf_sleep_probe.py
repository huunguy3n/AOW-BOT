"""09/12: do cho co dinh theo file:dong + gom kind lenh cham."""
import time

from bot import perf
from bot.device import Device


def test_sleep_probe_records_call_site(monkeypatch):
    monkeypatch.setattr(time, "sleep", perf._real_sleep)
    perf.install_sleep_probe()
    try:
        p = perf.Perf()
        perf.bind(p)
        time.sleep(0.25)
        time.sleep(0.05)                     # ngan hon 0,2 s -> khong ghi
        perf.bind(None)
        rows = p.drain()
        assert len(rows) == 1 and rows[0][0].startswith("sleep:test_perf_sleep_probe.py:") and rows[0][2] == 1
        assert rows[0][3] >= 0.24
    finally:
        time.sleep = perf._real_sleep


def test_tap_event_commands_share_one_kind():
    assert Device._kind(["shell", "printf '\001\002' > /dev/input/event2 && echo OK"]) == "tap_event"
    assert Device._kind(["shell", "input", "tap", 1, 2]) == "tap"
