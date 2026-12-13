import pytest

from bot import quest_rules as Q


@pytest.mark.parametrize("t", ["Nhan thuong", "Nhanthuong", "Nhan thuéng", "Nhận thưởng", "Nhan thuong aes ¥"])
def test_short_claim_text(t):
    assert Q.classify(t) == ("claim", None)


def test_long_quest_with_claim_words_not_swallowed():
    assert Q.classify("Tang 5 Xuong Thuc Pham den cap 26 de nhan thuong lon")[0] != "claim"


def test_forbidden_still_wins():
    assert Q.classify("Mua goi nhan thuong")[0] == "paid"


def test_claim_is_not_delegated_or_forbidden():
    assert not Q.delegated("claim") and not Q.forbidden("claim")
