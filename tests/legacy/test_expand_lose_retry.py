import types

from bot.modules import expand


class Ctx:
    cfg = {"expand": {"lose_retries": 3}}

    def __init__(self):
        self.v = None

    def ensure_city(self):
        pass

    def shot(self):
        return None


def run(seq, monkeypatch, retries=3):
    c = Ctx()
    c.cfg = {"expand": {"lose_retries": retries}}
    hit = types.SimpleNamespace(x=100, y=200)
    out = iter(seq)
    calls = []
    monkeypatch.setattr(expand, "_fight_once", lambda ctx, h, a=False: calls.append(h) or next(out))
    monkeypatch.setattr(expand, "find_rebel", lambda v, img, b=None: types.SimpleNamespace(x=105, y=200))
    monkeypatch.setattr(expand.time, "sleep", lambda s: None)
    banned = []
    monkeypatch.setattr(expand.tapguard, "of", lambda ctx: types.SimpleNamespace(ban=lambda *a: banned.append(a)))
    return expand.fight_rebel(c, hit), len(calls), banned


def test_win_on_third_try(monkeypatch):
    r, n, b = run(["lose", "lose", "win"], monkeypatch)
    assert (r, n, b) == ("win", 3, [])


def test_gives_up_after_three_retries(monkeypatch):
    r, n, b = run(["lose"] * 4, monkeypatch)
    assert (r, n) == ("lose", 4) and len(b) == 1


def test_no_retry_when_off_or_not_lose(monkeypatch):
    assert run(["lose"], monkeypatch, retries=0)[:2] == ("lose", 1)
    assert run(["skip"], monkeypatch)[:2] == ("skip", 1)
