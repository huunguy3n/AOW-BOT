import numpy as np

from bot.modules import notify


def synth(n=4):
    img = np.zeros((960, 540, 3), np.uint8)
    for i in range(n):
        x0 = 22 + i * 126
        img[230:380, x0:x0 + 118] = (150, 140, 120)
    return img


def test_find_cards_four():
    c = notify.find_hero_cards(synth(4))
    assert len(c) == 4 and c[0][0] < c[3][0]
    assert 215 <= c[3][2] <= 235 and c[3][1] - c[3][0] >= 100


def test_find_cards_none_on_dark_screen():
    assert notify.find_hero_cards(np.zeros((960, 540, 3), np.uint8)) == []


def test_name_matches():
    assert notify.name_matches("Apocalypse\nTank", "apocalypse")
    assert notify.name_matches("Apocalypsc Tank", "apocalypse")
    assert not notify.name_matches("Tank Ao Anh", "apocalypse")
    assert notify.name_matches("anything", "")
