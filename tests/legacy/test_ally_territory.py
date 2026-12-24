"""19/12: #1 luon bo qua Lanh tho > Tranh Doat Cu Diem vi sau khi quyen gop con 1 bang che hang tab."""
from types import SimpleNamespace

from bot.modules import alliance


class Ctx:
    POPUP_CLOSERS = ["common/btn_close"]

    def __init__(self, panels):
        self.panels, self.taps, self.page = panels, [], "main"
        self.v = SimpleNamespace(has=lambda n: True,
                                 find=lambda img, n, roi=None: (400, 380, 1) if self.page == "contest" else None)
        self.dev = SimpleNamespace(idx=1)

    def shot(self):
        return None

    def find(self, name, **k):
        return (266, 78, 1) if name == "ally/tab_territory" and not self.panels else None

    def tap_first(self, names, wait=0):
        if not self.panels:
            return None
        self.panels -= 1
        return names[0]

    def tap_tpl(self, name, **k):
        if self.panels:
            return False
        self.taps.append(name)
        if name == "ally/btn_contest":
            self.page = "contest"
        return True

    def tap(self, x, y, wait=0):
        self.taps.append((x, y))

    def dismiss_reward(self):
        pass

    def save_debug(self, n):
        self.taps.append(n)


def test_two_stacked_panels_closed_then_claimed(monkeypatch):
    monkeypatch.setattr(alliance.tplneed, "has", lambda *a: True)
    c = Ctx(panels=2)
    assert alliance.territory_claim(c) == 1
    assert c.taps == ["ally/tab_territory", "ally/btn_contest", (400, 380)]


def test_stuck_panel_gives_up_with_screenshot(monkeypatch):
    monkeypatch.setattr(alliance.tplneed, "has", lambda *a: True)
    monkeypatch.setattr(alliance, "open_alliance", lambda ctx: False)
    c = Ctx(panels=99)
    assert alliance.territory_claim(c) == 0 and c.taps == ["ally_no_tabs"]
