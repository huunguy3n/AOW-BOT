"""31/12: tai khoan da qua tan thu khong tang cap tuong theo huong dan (#3 tang tuong ngoai Tao doi)."""
import pytest

from bot.modules import tutorial


class Vision:
    def __init__(self, *names):
        self.pos = {n: (100 + 50 * i, 200, 0.99) for i, n in enumerate(names)}

    def find(self, img, name, **kw):
        return self.pos.get(name)


@pytest.mark.parametrize("screen", [("hero/title", "hero/arrow_up"), ("hero/btn_levelup",)])
def test_veteran_leaves_hero_screen(screen):
    act = tutorial.decide(Vision(*screen), None, state={"follow": True, "heroes": False})
    assert act == ("exit", 0, 0, tutorial.HERO_SKIP_WHY)
