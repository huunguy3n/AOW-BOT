"""12/12: hop xac nhan mua khien (mua va dung / trang thai bi thay the) nhan theo chu cau hoi."""
from bot.modules import defense


def test_buy_dialog_text_matches_noisy_ocr():
    for q in ("chi huy truong, xac nhan nan mua va dung vat phar", "chi huy truong, xac nhan may mua va ding vat phar"):
        assert defense.BUY_DLG_RX.search(q)


def test_replace_dialog_text_matches_noisy_ocr():
    assert defense.REPLACE_DLG_RX.search("cadi dung dao cu nay, trang tai truoc sebi thay th")
    assert defense.REPLACE_DLG_RX.search("tht ding dao cy nay, tang th truce sb thay the")
