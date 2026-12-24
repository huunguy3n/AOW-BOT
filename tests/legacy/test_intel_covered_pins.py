"""20/12: #1 bo sot ghim Chien dich vang / tim vi vong chan bi ghim khac de len."""
from pathlib import Path

import cv2
import pytest

from bot import intel_pins as P
from bot.vision import Vision

ROOT = Path(__file__).resolve().parents[2]


def test_covered_pin_is_added_and_tapped_away_from_cover():
    guns, skull = P.Pin(174, 346, "guns", "gold", 0.98), P.Pin(192, 393, "skull", "blue", 0.9)
    got = P.covered_pins([guns, skull], [(192, 432, 0.9)])
    assert [g[3] for g in got] == [guns]
    x, y = got[0][0], got[0][1] - 35
    assert x < 174 and y < 346 and abs(x - 174) <= 10 and abs(y - 346) <= 10
    assert P.class_at([guns, skull], got[0][0], got[0][1]) == "guns-gold"


def test_pin_with_visible_ring_or_grey_not_added():
    assert P.covered_pins([P.Pin(100, 200, "guns", "gold", 0.9)], [(101, 239, 0.8)]) == []
    assert P.covered_pins([P.Pin(100, 200, "guns", "grey", 0.9)], []) == []


@pytest.mark.parametrize("name, cls", [("20261216-064108-i2-start", "guns-gold"), ("20261216-193438-i0-start", "guns-purple")])
def test_real_screens(name, cls):
    f = ROOT / "data" / "intel_snap" / f"{name}.jpg"
    if not f.exists():
        pytest.skip("anh chi co tren may chu du an")
    img, v = cv2.imread(str(f)), Vision(str(ROOT / "templates"))
    got = P.covered_pins(P.find_pins(img, v), v.find_all(img, "intel/pin_base", th=0.6, min_dist=15))
    assert cls in [g[3].cls for g in got]
