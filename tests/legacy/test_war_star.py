"""20/12 (chu du an: "vi sao bot dang bo qua nhan qua hoat dong"): tab "Ngoi Sao Chien Tranh" can len sao tuong moi sang
nut "Nhan"; tab mo vo ich nhieu lan; luot Hut tai nguyen mat ruong hen gio."""
import inspect
import os
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from bot import runner, vision
from bot.modules import notify

V = vision.Vision("templates")
FX = "tests/fixtures/war_star/"


def _img(name):
    if not os.path.exists(FX + name):
        pytest.skip("anh chi co local")
    return cv2.imread(FX + name)


def test_nhan_ra_nut_cong():
    assert len(notify.war_star_plus(V, _img("can_len_sao_i4.png"))) == 1      # ben phai la dau tick
    assert notify.war_star_plus(V, _img("thieu_tuong_i0.png")) == []          # mui ten xanh lam: chua co tuong
    assert notify.war_star_plus(V, np.zeros((960, 540, 3), np.uint8)) is None


class Ctx:
    """Man gia: 'star' -> cham '+' -> 'hero' -> nut quay lai -> 'star'."""
    POPUP_CLOSERS = []

    def __init__(self, img, facts=None, upgrade=True):
        self.img, self.scr, self.taps, self.claims, self.facts = img, "star", [], [], facts or {}
        self.cfg = {"notify": {"hero_upgrade": upgrade}}
        self.dev, self.v = SimpleNamespace(idx=4), V
        self.mem = SimpleNamespace(fact=lambda i, k, d=None: self.facts.get(k, d),
                                   set_fact=lambda i, k, v: self.facts.__setitem__(k, v))

    def shot(self):
        return self.img if self.scr == "star" else np.zeros((960, 540, 3), np.uint8)

    def find(self, name, **kw):
        return V.find(self.shot(), name, **kw)

    def tap(self, x, y, wait=0):
        self.taps.append((x, y))
        self.scr = "hero"

    def tap_first(self, names, wait=0):
        self.scr = "star"
        return names[0]

    def claim_buttons(self, roi=None, max_taps=0):
        self.claims.append(roi)
        return 0

    def save_debug(self, tag):
        pass

    def is_home(self):
        return False


def test_len_sao_roi_quay_lai_nhan(monkeypatch):
    monkeypatch.setattr(notify, "_hero_star", lambda ctx: 1)
    c = Ctx(_img("can_len_sao_i4.png"))
    assert notify.war_star(c) == (0, True)
    assert len(c.taps) == 1 and len(c.claims) == 2     # xem nut Nhan truoc va sau khi len sao
    assert notify.war_star(c) == (0, True) and len(c.taps) == 1     # trong 12 gio khong bam lai


def test_tat_len_sao_thi_khong_dung_tuong():
    c = Ctx(_img("can_len_sao_i4.png"), upgrade=False)
    assert notify.war_star(c) == (0, True) and not c.taps


def test_o_nhan_khong_cham_nut_ban_goi():
    x, y, w, h = notify.WAR_STAR_CLAIM_ROI
    assert y + h < 860          # nut "d500000" bat dau tu y ~ 860


class HubCtx(Ctx):
    def tap(self, x, y, wait=0):
        self.taps.append((x, y))


def _hub(monkeypatch, got, dot_stays):
    monkeypatch.setattr(notify, "in_alliance", lambda c: False)
    monkeypatch.setattr(notify, "claim_content", lambda c, cards: got)
    monkeypatch.setattr(notify, "event_tiles", lambda c, max_taps: 0)
    monkeypatch.setattr(notify, "war_star", lambda c: (0, True))
    monkeypatch.setattr(notify.time, "sleep", lambda s: None)
    monkeypatch.setattr("bot.modules.champion.from_tab", lambda c: None)
    rng = np.random.default_rng(1)
    c = HubCtx(rng.integers(0, 90, (960, 540, 3), dtype=np.uint8))
    c.dev.swipe = lambda *a: None
    state = {"left": 1}

    def dots(img, roi=None, **kw):
        return [(218, 90)] if dot_stays or len(c.taps) < state["left"] else []
    monkeypatch.setattr(notify, "red_dots", dots)
    return c


def test_tab_vo_ich_hai_lan_thi_nghi(monkeypatch):
    c = _hub(monkeypatch, got=0, dot_stays=True)
    assert notify.hub(c, cards=False) == 0
    n = len(c.taps)
    assert 1 <= n <= 2          # truoc day moi trang 1 lan = 3 lan, moi lan ghe
    notify.hub(c, cards=False)
    assert len(c.taps) == 2
    notify.hub(c, cards=False)
    assert len(c.taps) == 2


def test_tab_nhan_duoc_qua_thi_khong_bi_nho(monkeypatch):
    c = _hub(monkeypatch, got=1, dot_stays=True)
    assert notify.hub(c, cards=False) > 0
    assert not c.facts.get("dead:hub_tabs")


def test_run_khong_mo_lai_hoat_dong_trong_luot(monkeypatch):
    opened = []
    monkeypatch.setattr(notify, "badged", lambda c: [("activity", (509, 189))])
    monkeypatch.setattr(notify, "hub", lambda c, cards: opened.append(1) or 0)
    monkeypatch.setattr(notify, "leave", lambda c: None)
    c = HubCtx(np.zeros((960, 540, 3), np.uint8))
    c.cfg["notify"].update(welfare=False, events=False)
    c.ensure_city = lambda: None
    notify.run(c)
    notify.run(c)
    assert len(opened) == 1


def test_luot_hut_van_nhan_ruong_hen_gio():
    src = inspect.getsource(runner)
    order = ["siphon.resend(ctx)", "hut_ok = hut and", "if short or ((hut_ok or not forced)"]
    pos = [src.index(x) for x in order]
    assert pos == sorted(pos)
