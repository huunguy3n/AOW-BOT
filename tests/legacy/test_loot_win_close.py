"""29/11 #1: cuop thang -> bang 'Thang loi / Nhan thuong' -> bam nut 'Dong' (campaign/btn_done)."""
from types import SimpleNamespace

from bot import steer
from bot.modules import play


def test_loot_win_taps_done_button(monkeypatch):
    taps = []
    found = {"campaign/btn_done": (270, 708, 0.99)}
    v = SimpleNamespace(find=lambda img, n, th=None, **k: found.get(n), has=lambda n: False)
    ctx = SimpleNamespace(v=v, shot=lambda: object(), save_debug=lambda *a: None,
                          tap=lambda x, y, wait=0: taps.append((x, y)),
                          dismiss_reward=lambda: None, close_popups=lambda n=1: None)
    monkeypatch.setattr(steer, "result_of", lambda v, img: "win")
    assert play._loot_result(ctx, timeout=5) == "win"
    assert taps == [(270, 708)]
