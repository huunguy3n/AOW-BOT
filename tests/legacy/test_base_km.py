"""Khoang cach toi mo tren vong tron "NNN km" -> van toc hanh quan (chu du an 30/12)."""
import glob
import os

import cv2
import pytest

from bot import base_km, vision

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_speed_from_latest_sends():
    old = [{"km": 100, "travel": 900}]
    new = [{"km": 100, "travel": 300}, {"km": 200, "travel": 620}, {"km": 50, "travel": 150}]
    assert base_km.secs_per_km(old + new) == 3.0          # chi 3 lan moi nhat (buff doi van toc)
    assert base_km.travel_of(40, old + new) == 120


def test_estimated_and_incomplete_sends_are_ignored():
    assert base_km.travel_of(40, [{"km": 10, "travel": 99, "travel_est": True}, {"travel": 60}, {"km": 5}]) is None
    assert base_km.travel_of(None, [{"km": 100, "travel": 300}]) is None


@pytest.mark.parametrize("name,km", [("*132953-i17-no_march_panel_unknown.png", 172),
                                     ("*003325-i11-no_march_panel_unknown.png", 93)])
def test_reads_real_frame(name, km):
    found = glob.glob(os.path.join(ROOT, "logs", "shots", name))
    if not found:
        pytest.skip("anh that chi co tren may chay bot")
    v = vision.Vision(os.path.join(ROOT, "templates"), 0.82)
    assert base_km.read(v, cv2.imread(found[0])) == km
