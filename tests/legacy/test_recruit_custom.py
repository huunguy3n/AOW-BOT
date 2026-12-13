from bot.modules import notify


def test_custom_tab_dot_found_and_known_excluded():
    dots = [(290, 833), (472, 843), (100, 200)]
    known = [(472, 843)]
    c = notify.custom_tab_candidates(dots, known)
    assert c == [(290 - 87, 833 + 84)]


def test_no_custom_tab_when_dots_outside_strip():
    assert notify.custom_tab_candidates([(290, 500)], []) == []
