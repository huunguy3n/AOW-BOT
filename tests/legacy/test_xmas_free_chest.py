"""14/12 (chu du an): cham do man "Le hoi Giang sinh" (Qua ky dieu) -> chi nhan ruong Mien phi, khong quet tab / cuon."""
import types

from bot.modules import champion, mission, notify, reddots


def test_gift_screen_only_free_chest(monkeypatch):
    calls = []

    class Ctx:
        dev = types.SimpleNamespace(idx=0)

        def tap(self, *a, **k):
            calls.append("tap")

        def is_home(self):
            return False

        def shot(self):
            return "img"

    monkeypatch.setattr(champion, "screen_of", lambda ctx, img: False)
    monkeypatch.setattr(mission, "gift_screen", lambda ctx, img: True)
    monkeypatch.setattr(mission, "free_chest", lambda ctx: calls.append("free") or 1)
    monkeypatch.setattr(notify, "hub", lambda *a, **k: calls.append("hub") or 0)
    monkeypatch.setattr(notify, "event_tiles", lambda *a, **k: calls.append("tiles") or 0)
    assert reddots._open_dot(Ctx(), 527, 298) == 1
    assert calls == ["tap", "free"]


def test_gift_screen_text_needs_chest_dot(monkeypatch):
    ctx = types.SimpleNamespace(v=types.SimpleNamespace(find=lambda *a, **k: None))
    monkeypatch.setattr(mission, "free_chest_by_text", lambda img: (50, 300))
    monkeypatch.setattr(mission, "chest_dot", lambda img, c: False)
    assert not mission.gift_screen(ctx, "img")
    monkeypatch.setattr(mission, "chest_dot", lambda img, c: True)
    assert mission.gift_screen(ctx, "img")
