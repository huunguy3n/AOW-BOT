"""Chu du an 16/12: nghien cuu thieu tai nguyen -> nho so CAN tung loai, chi mo lai khi tai nguyen quan sat du."""
from bot.modules import research

NOW = 1_800_000_000.0


def test_note_keeps_need():
    e = research.note_nores(None, NOW, need={"food": 500000})
    assert e["need"] == {"food": 500000} and e["at"] == NOW and e["n"] == 1


def test_waits_until_enough():
    e = research.note_nores(None, NOW, need={"food": 500000, "metal": 100000})
    later = NOW + 3 * 3600                         # gian chu ky cu (1 gio) da het, van thieu luong thuc
    assert research.nores_until(e, later, {"food": 400000, "metal": 900000}) == NOW + research.NEED_MAX_S


def test_enough_unblocks_early():
    e = research.note_nores(None, NOW, need={"food": 500000})
    assert research.nores_until(e, NOW + 60, {"food": 600000}) is None


def test_no_need_or_no_have_keeps_backoff():
    e = research.note_nores(None, NOW)
    assert research.nores_until(e, NOW + 60, {"food": 1}) == NOW + 3600
    e = research.note_nores(None, NOW, need={"food": 500000})
    assert research.nores_until(e, NOW + 60, None) == NOW + 3600


def test_need_expires_after_cap():
    e = research.note_nores(None, NOW, need={"food": 500000})
    assert research.nores_until(e, NOW + research.NEED_MAX_S + 1, {"food": 1}) is None
