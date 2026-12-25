"""14/12: bam "Hoi phuc" chi tinh la da chua khi so "Quan bi thuong" giam."""
from bot.modules.heal import heal_verdict, wounded


def test_wounded_parse():
    assert wounded("Quan bi thuong:0/327,350") == 0
    assert wounded("Quan Di thurong:12,345/327,350") == 12345
    assert wounded("") is None


def test_verdict():
    assert heal_verdict(500, 0, True) == "ok"
    assert heal_verdict(500, 500, True) == "none"
    assert heal_verdict(None, None, True) == "unknown"
    assert heal_verdict(500, None, False) == "ok"


def test_panel_text():
    from bot.modules.heal import is_panel_text
    assert is_panel_text("Quan bi thuong:0/327,350")
    assert is_panel_text("Quan Di thurong:1,200/327,350")
    assert not is_panel_text("")
    assert not is_panel_text("Hanh quan 1/2")


def test_open_panel_taps_intermediate_button(monkeypatch):
    """Bong bong -> chi hien nut "Hoi phuc" -> bam tiep -> bang chua tri (chu du an 14/12)."""
    from bot.buttons import Button
    from bot.modules import heal

    screens = ["mid", "panel"]
    taps = []

    class Ctx:
        def tap(self, x, y, **k):
            taps.append((x, y))
            screens.pop(0)

        def settle(self):
            return screens[0]

    monkeypatch.setattr(heal.ocr, "text", lambda img, roi, **k:
                        "Quan bi thuong:500/327,350" if img == "panel" and roi == heal.WOUNDED_ROI else "")
    monkeypatch.setattr(heal, "heal_buttons", lambda img: [Button(270, 600, 120, 50, "claim", 85.0, "hoi phuc")])
    assert heal.open_panel(Ctx(), "mid") == "panel"
    assert taps == [(270, 600)]
