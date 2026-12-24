import pytest

from bot import ocr


@pytest.fixture(autouse=True)
def _restore_ocr_flag():
    """Test OCR that (@pytest.mark.ocr) goi ocr.init -> bat Tesseract toan cuc; test sau dung anh gia se goi Tesseract
    that va vo (vd test_priority_queues). Khoi phuc co sau moi test."""
    old = ocr._ok
    yield
    ocr._ok = old


@pytest.fixture(autouse=True)
def _no_real_fastshot(monkeypatch):
    """20/12: khong cho test chup that man hinh LDPlayer dang chay (bot/ldshot.py); test cua ldshot tu tao FastShot."""
    from bot import ldshot
    monkeypatch.setattr(ldshot, "get", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def _no_real_war_window(request, monkeypatch):
    """12/12: gather.war_blocked doc dong ho that - test chay vao thu 7 ngay chien tranh se bi chan nham. Test cua chinh
    cong chan (marker war_gate) dung ham that."""
    if request.node.get_closest_marker("war_gate"):
        return
    from bot.modules import gather
    monkeypatch.setattr(gather, "war_blocked", lambda ctx: False)
