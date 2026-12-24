"""Chu du an 20/12: 3 cong tac xay (nha chinh, cong trinh moi, theo nhiem vu) gop thanh 1 cong tac `upgrade`."""
import os

import pytest
import yaml

from bot import state
from web.options import MODULES

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def base():
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def cfg_with(mods):
    s = state.Store.__new__(state.Store)
    s.settings = {"instances": {"3": {"modules": mods}}}
    return s.cfg_for(base(), 3)["modules"]


@pytest.mark.parametrize("on", [True, False])
def test_children_follow_the_one_switch(on):
    m = cfg_with({"upgrade": on, "construct": not on, "quests": not on})   # gia tri rieng cu khong con tac dung
    assert (m["upgrade"], m["construct"], m["quests"]) == (on, on, on)


def test_other_steps_untouched():
    m = cfg_with({"upgrade": False, "expand": True, "gather": False})
    assert m["expand"] is True and m["gather"] is False and m["mainquest"] is True


def test_web_shows_one_build_row():
    keys = [k for k, _ in MODULES]
    assert "upgrade" in keys and "construct" not in keys and "quests" not in keys
