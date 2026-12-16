"""Chu du an 15/12: #1 tat buoc xay (modules.upgrade) ma lam theo huong dan game van nang cap cong trinh."""
from bot import build


def test_build_allowed_follows_upgrade_toggle():
    assert build.build_allowed({"modules": {"upgrade": True}})
    assert not build.build_allowed({"modules": {"upgrade": False, "construct": True}})
    assert build.build_allowed({})
