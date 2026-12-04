"""30/11: "chi lam ghim vang / tim dau lau" dat theo may tren web; ghim mau khac khong quay lai qua do dau ghim."""
import types

import cv2
import numpy as np
import pytest

from bot.modules import notify
from web import options
from web.server import create_app

KEY = "notify.intel_only_gold"
HSV = {"gold": [20, 180, 200], "purple": [137, 160, 140], "blue": [104, 195, 114], "green": [78, 195, 120]}


def _map(pins):
    """Ban do nen toi, moi ghim = dau ghim mau (elip) + icon trang; vong chan nam duoi tam dau 35 px."""
    img = np.zeros((960, 540, 3), np.uint8)
    for color, x, y in pins:
        bgr = cv2.cvtColor(np.uint8([[HSV[color]]]), cv2.COLOR_HSV2BGR)[0, 0]
        cv2.ellipse(img, (x, y), (22, 27), 0, 0, 360, tuple(int(c) for c in bgr), -1)
        cv2.circle(img, (x, y - 6), 8, (255, 255, 255), -1)
    return img


PINS = [("gold", 100, 300), ("purple", 300, 300), ("blue", 100, 600), ("green", 300, 600)]


class Ctx:
    def __init__(self, only_gold, rings):
        self.img = _map(PINS)
        self.cfg = {"notify": {"intel_only_gold": only_gold}, "modules": {"intel": True}}
        self.dev = types.SimpleNamespace(idx=1)
        found = [(x, y + 35, 0.9) for _, x, y in PINS] if rings else []
        self.v = types.SimpleNamespace(find_all=lambda *a, **k: found, find=lambda *a, **k: None,
                                       best=lambda *a, **k: None, has=lambda n: False)
        self.taps, self.POPUP_CLOSERS = [], []

    def find(self, name, **k):
        return (1, 1) if name in ("intel/title", "campaign/btn_open") else None

    def shot(self):
        return self.img.copy()

    def tap(self, x, y, **k):
        self.taps.append((x, y))

    def close_popups(self, *a, **k):
        pass

    def ensure_city(self):
        pass

    def is_home(self):
        return True

    def save_debug(self, tag):
        pass


def _run(monkeypatch, only_gold, rings):
    monkeypatch.setattr(notify, "done_ticks", lambda img: [])
    monkeypatch.setattr(notify, "energy", lambda c: 99)
    monkeypatch.setattr(notify, "intel_mission", lambda c: "skipped")
    monkeypatch.setattr(notify.time, "sleep", lambda s: None)
    ctx = Ctx(only_gold, rings)
    notify.intel(ctx, 10)
    return {color for tx, ty in ctx.taps for color, x, y in PINS if abs(tx - x) <= 30 and abs(ty - y) <= 30}


@pytest.mark.parametrize("rings", [True, False])
def test_only_gold_skips_blue_and_green(monkeypatch, rings):
    # rings False: moi ghim chi thay bang mau dau ghim (vong chan bi che) -> van phai loc
    assert _run(monkeypatch, True, rings) == {"gold", "purple"}


def test_off_takes_every_pin(monkeypatch):
    assert _run(monkeypatch, False, True) == set(HSV)


class Store:
    def __init__(self):
        self.saved = {}

    def snapshot(self):
        return {"instances": {}, "runner": {}}

    def cfg_for(self, base, idx=None):
        own = self.saved.get(idx, {})
        return {**base, "notify": {**base["notify"], **own.get("notify", {})}}

    def set_settings(self, scope, data):
        self.saved[scope] = data

    def get_settings(self):
        return {"global": {}, "instances": {str(i): d for i, d in self.saved.items()}}


def test_web_sets_option_per_instance():
    base = {"instances": [0, 1], "modules": {}, "notify": {"intel_only_gold": False}}
    store = Store()
    runner = types.SimpleNamespace(base_cfg=base, mem=None, running=False, queue=[])
    c = create_app(runner, store, types.SimpleNamespace(lines=[])).test_client()
    assert c.post("/api/instance/1/option", json={"key": KEY, "value": True}).status_code == 200
    assert store.saved == {1: {"notify": {"intel_only_gold": True}}}
    got = {i["idx"]: {o["key"]: o["value"] for o in i["options"] if o["key"] == KEY}
           for i in c.get("/api/state").get_json()["instances"]}
    assert got == {0: {KEY: False}, 1: {KEY: True}}


@pytest.mark.parametrize("url,body", [("/api/instance/1/option", {"key": "defense.gem_cap_daily", "value": True}),
                                      ("/api/instance/1/option", {"key": KEY, "value": "false"}),
                                      ("/api/instance/9/option", {"key": KEY, "value": True}),
                                      ("/api/option", {"key": KEY, "value": True})])
def test_web_rejects_wrong_instance_option(url, body):
    base = {"instances": [0, 1], "modules": {}, "notify": {}}
    store = Store()
    runner = types.SimpleNamespace(base_cfg=base, mem=None, running=False, queue=[])
    c = create_app(runner, store, types.SimpleNamespace(lines=[])).test_client()
    assert c.post(url, json=body).status_code == 400 and store.saved == {}


def test_option_only_listed_per_instance():
    assert KEY in {o["key"] for o in options.INSTANCE_OPTIONS}
    assert KEY not in {o["key"] for _, items in options.GROUPS for o in items}


def test_only_gold_drops_blue_supply_crate(monkeypatch):
    """Chu du an 04/12: #1 chi vang + tim, ke ca hop tiep te (truoc day hop tiep te moi mau deu lam -> crate-blue)."""
    monkeypatch.setattr(notify, "crate_pin", lambda ctx, img, p: True)
    monkeypatch.setattr(notify, "pin_gold", lambda img, x, y: False)
    assert notify.gold_only_pin(None, None, (100, 200)) is False
    monkeypatch.setattr(notify, "pin_gold", lambda img, x, y: True)
    assert notify.gold_only_pin(None, None, (100, 200)) is True
