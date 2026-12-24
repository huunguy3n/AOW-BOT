"""Chu du an 19/12: Tinh bao -> tran Chien dich chi bo khi dong chu du doan mau DO."""
import os
import types

import cv2
import numpy as np
import pytest

from bot.modules import campaign, notify

FIX = os.path.join(os.path.dirname(__file__), "..", "fixtures")


def screen(bgr=None):
    img = np.zeros((960, 540, 3), np.uint8)
    if bgr:
        cv2.putText(img, "The luc can bang", (200, 885), cv2.FONT_HERSHEY_SIMPLEX, 0.5, bgr, 1)
    return img


RED, YELLOW, GREEN = (40, 40, 240), (0, 240, 240), (40, 230, 40)


@pytest.mark.parametrize("bgr,color", [(RED, "red"), (YELLOW, "yellow"), (GREEN, "green"), (None, None)])
def test_pred_color(bgr, color):
    assert campaign.pred_color(screen(bgr)) == color


@pytest.mark.parametrize("name,color", [("campaign/pred_yellow.png", "yellow"), ("campaign_pred_win_i1.png", "green")])
def test_pred_color_real(name, color):
    p = os.path.join(FIX, name)
    if not os.path.exists(p):
        pytest.skip("thieu anh fixture")
    assert campaign.pred_color(cv2.imread(p)) == color


@pytest.mark.parametrize("bgr,result", [(RED, "skip"), (YELLOW, "win"), (GREEN, "win"), (None, "win")])
def test_only_red_stops(monkeypatch, bgr, result):
    monkeypatch.setattr(campaign.time, "sleep", lambda s: None)
    monkeypatch.setattr(campaign, "auto_formation", lambda ctx: True)
    seen = []
    monkeypatch.setattr(campaign, "battle", lambda ctx, only_win=True: seen.append(only_win) or "win")
    c = types.SimpleNamespace(shot=lambda: screen(bgr), save_debug=lambda n: None, back_out=lambda n: None)
    assert campaign.battle_unless_red(c) == result
    assert seen == ([] if result == "skip" else [False])


def test_old_memory_of_guns_forgotten():
    c = types.SimpleNamespace(cfg={"notify": {}}, dev=types.SimpleNamespace(idx=4), mem=None)
    import time
    now = time.time()
    c._intel_pred = {"guns-blue": {"power": 100, "at": now, "n": 194}, "skull-blue": {"power": 100, "at": now, "n": 2}}
    assert set(notify.pred_blocked(c, 100, now)) == {"skull-blue"}
    notify.note_pred(c, "skip", "guns-blue")
    c._intel_pred["guns-blue"]["power"] = 100
    assert "guns-blue" in notify.pred_blocked(c, 100, now)     # 20/12: chu do 1 lan la nho mau do
