"""Chu du an 08/12: farm dung nha chinh o 19 - OCR doc hong / doc thap khong duoc lam lot tran."""
from types import SimpleNamespace

import pytest

from bot import build
from bot.state import Store


def _ctx(title, stored, cap=19):
    return SimpleNamespace(
        v=SimpleNamespace(find=lambda img, name, **kw: title and name == "build/title_hq"),
        cfg={"build": {"hq_max_level": cap}}, dev=SimpleNamespace(idx=2), mem=None,
        store=SimpleNamespace(inst=lambda idx: {"hq_level": stored}))


@pytest.mark.parametrize("title,stored,lv,capped", [
    (True, 11, 19, True),
    (True, 19, None, True),    # khong doc duoc cap tren man
    (True, 19, 1, True),       # doc thieu chu so
    (True, 18, 18, False),
    (True, None, None, False),
    (False, 19, 19, False),    # cong trinh khac van nang
])
def test_hq_capped(title, stored, lv, capped):
    assert build.hq_capped(_ctx(title, stored), None, lv) is capped


def test_main_account_keeps_its_own_cap():
    store = Store.__new__(Store)
    store.settings = {"global": {}, "instances": {}}
    base = {"build": {"hq_max_level": 19, "hq_max_level_by_account": {1: 30}}}
    assert [store.cfg_for(base, i)["build"]["hq_max_level"] for i in (0, 1, 3)] == [19, 30, 19]
