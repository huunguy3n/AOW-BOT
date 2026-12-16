from bot.modules import notify


def test_custom_tab_dot_found_and_known_excluded():
    dots = [(290, 833), (472, 843), (100, 200)]
    known = [(472, 843)]
    c = notify.custom_tab_candidates(dots, known)
    assert c == [(290 - 87, 833 + 84)]


def test_no_custom_tab_when_dots_outside_strip():
    assert notify.custom_tab_candidates([(290, 500)], []) == []


def test_two_line_choose_button_read(monkeypatch):
    """16/12 #6: nut "Chon Tuong" + icon phieu "X1" (2 dong) -> doc ca nut ra rac; doc them dong tren thi khop."""
    from bot import buttons
    calls = []

    def fake_text(img, roi, *a, **k):
        calls.append(roi)
        return "ch vat" if len(calls) == 1 else "Chon Tuong"
    monkeypatch.setattr(buttons.ocr, "text", fake_text)
    b = buttons.Button(270, 723, 157, 48, buttons.CLAIM, 85.5)
    assert buttons.read_text(None, b).startswith("chon tuong")
    assert calls[1][3] == 24                      # dong tren = nua tren nut


def test_short_button_single_read(monkeypatch):
    from bot import buttons
    calls = []
    monkeypatch.setattr(buttons.ocr, "text", lambda img, roi, *a, **k: calls.append(roi) or "Nhan")
    buttons.read_text(None, buttons.Button(270, 700, 120, 36, buttons.CLAIM, 85.0))
    assert len(calls) == 1
