"""Chu du an 2026-11-29: con <= 15 phut thi dung vat pham tang toc da co (ham thuan trong bot/build.py)."""
from bot import build


def test_item_duration_parses_units():
    assert build.item_duration("Tang toc 5 phut") == 300
    assert build.item_duration("Tăng tốc 15 phút") == 900
    assert build.item_duration("1 gio") == 3600
    assert build.item_duration("60m") == 3600
    assert build.item_duration("Tang toc") is None
    assert build.item_duration("") is None


def test_pick_only_under_cap():
    items = [(400, 300, 60), (400, 400, 300)]
    assert build.pick_speedup_item(items, 901, 900) is None
    assert build.pick_speedup_item(items, None, 900) is None
    assert build.pick_speedup_item(items, 0, 900) is None


def test_pick_largest_that_fits():
    items = [(400, 300, 60), (400, 400, 300), (400, 500, 3600)]
    assert build.pick_speedup_item(items, 600, 900) == (400, 400, 300)
    assert build.pick_speedup_item(items, 120, 900) == (400, 300, 60)


def test_pick_smallest_overshoot_within_cap():
    items = [(400, 400, 300), (400, 500, 900), (400, 600, 3600)]
    assert build.pick_speedup_item(items, 100, 900) == (400, 400, 300)
    # chi con vat pham 1 gio -> khong dung (phi, vuot 15 phut)
    assert build.pick_speedup_item([(400, 600, 3600)], 100, 900) is None


def test_unreadable_duration_never_used():
    assert build.pick_speedup_item([(400, 400, None)], 300, 900) is None


def test_use_items_taps_dung_never_mua(monkeypatch):
    """Bang Tang toc gia: nut 'Dung' (5 phut) va 'Mua & Dung' -> chi bam 'Dung'; vuot 15 phut -> khong bam."""
    from types import SimpleNamespace

    from bot import buttons
    taps = []
    btns = [buttons.Button(450, 400, 100, 40, buttons.CLAIM, 86, "dung"),
            buttons.Button(450, 500, 100, 40, buttons.CLAIM, 86, "mua & dung")]
    monkeypatch.setattr(buttons, "find", lambda img, roi=None: btns)
    monkeypatch.setattr(buttons, "read_text", lambda img, b: "dung" if b.y == 400 else "mua dung")
    monkeypatch.setattr(build.ocr, "text", lambda *a, **k: "Tang toc 5 phut")
    monkeypatch.setattr(build, "free_speedup_button", lambda img, roi=None: None)
    ctx = SimpleNamespace(cfg={"build": {}}, shot=lambda: None, tap=lambda x, y, wait=0: taps.append((x, y)),
                          skip_dialogs=lambda: None)
    assert build.use_speedup_items(ctx, 1200) == 0 and taps == []
    assert build.use_speedup_items(ctx, 500) == 2 and taps == [(450, 400), (450, 400)]
