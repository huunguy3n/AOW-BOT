"""21/12: #5 luc chien 2.948.195 doc thanh 27.179.275 -> ghim Tinh bao guns-gold bi khoa toi khi luc chien >= 28,5 trieu."""
from bot import intel_rules as IR
from bot import ocr


def test_sane_power_rejects_extra_digit():
    assert ocr.sane_power(27179275, 2948195) is None
    assert ocr.sane_power(294819, 2948195) is None
    assert ocr.sane_power(2960000, 2948195) == 2960000
    assert ocr.sane_power(2960000, None) == 2960000
    assert ocr.sane_power(None, 2948195) is None


def test_reject_confirmed_needs_same_reading_twice():
    assert not ocr.reject_confirmed(2948195, None)
    assert ocr.reject_confirmed(2948195, 2950000)
    assert not ocr.reject_confirmed(2948195, 27179275)


def test_lost_gate_forgets_misread_base():
    entry = {"power": 27179275, "at": 0, "n": 1}
    assert IR.lost_gate(entry, 2948195, 100) == (False, None)
    real = {"power": 2971572, "at": 0, "n": 1}
    assert IR.lost_gate(real, 3015950, 100) == (True, real)       # +1,5 % < 5 %: van bo nhu luat chu du an 20/12
