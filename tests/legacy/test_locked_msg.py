"""09/12: game bao "Chua mo khoa ..." -> nut do khong dung duoc, khong bam lai."""
import numpy as np

from aowbot.domain.blockers import BlockReason, classify
from bot.ctx import Ctx


def _screen(title=40, button=200):
    img = np.full((960, 540, 3), 30, np.uint8)
    img[20:80, 100:440] = title
    img[395:435, 410:510] = button
    return img


def test_classify_locked_messages():
    assert classify("Chưa mở khóa thẻ thông hành") is BlockReason.LOCKED
    assert classify("Chua mo khoa") is BlockReason.LOCKED
    assert classify("Khu vực tòa nhà này chưa được mở khóa, vui lòng mở khóa lô đất trước") is BlockReason.PLOT_LOCKED
    assert classify("Bạn đã trợ giúp tất cả thành viên liên minh") is None


def test_same_button_not_tapped_again():
    c = Ctx.__new__(Ctx)
    c.note_locked(457, 415, _screen())
    assert c.is_locked(460, 412, _screen())


def test_other_button_or_other_screen_still_tapped():
    c = Ctx.__new__(Ctx)
    c.note_locked(457, 415, _screen())
    assert not c.is_locked(457, 600, _screen())               # nut khac
    assert not c.is_locked(457, 415, _screen(title=220))      # man khac, cung toa do
    assert not c.is_locked(457, 415, _screen(button=90))      # nut doi (da mo khoa / hang khac)
