import pytest

from bot import ocr


@pytest.fixture(autouse=True, scope="module")
def _restore_ocr_flag_module():
    """Fixture cap module goi ocr.init (test_battle_report, test_siphon_gems) chay truoc fixture tung test ben duoi,
    nen phai tra co lai sau ca module."""
    old = ocr._ok
    yield
    ocr._ok = old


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


@pytest.fixture(autouse=True)
def _no_real_weak_shots(tmp_path, monkeypatch):
    """25/12: anh doi hinh bi game che yeu (rebels.keep_weak) chi luu khi chay that, khong lan anh gia cua test."""
    from bot.modules import rebels
    monkeypatch.setattr(rebels, "WEAK_DIR", tmp_path / "rebels_weak")
