"""P13d-5: Quan quan tuan - chon ben % cao hon, keo het, khong kim cuong."""
import time
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from bot import ocr
from bot.modules import champion as C


def _img():
    return np.full((960, 540, 3), 30, np.uint8)


def _bar(img, left_w, right_w, x=60, y=300):
    cv2.rectangle(img, (x, y), (x + left_w - 1, y + 14), (30, 30, 190), -1)           # do (BGR)
    cv2.rectangle(img, (x + left_w, y), (x + left_w + right_w - 1, y + 14), (200, 100, 20), -1)  # xanh duong
    return img


def test_pick_side():
    assert C.pick_side(99, 1) == "left"
    assert C.pick_side(1, 99) == "right"
    assert C.pick_side(50, 50) is None
    assert C.pick_side(None, 10) is None


def test_bar_split_left_bigger():
    img = _bar(_img(), 396, 4)
    lp, r = C.bar_split(img)
    assert lp >= 98 and r <= 2 and C.pick_side(lp, r) == "left"


def test_bar_split_right_bigger():
    img = _bar(_img(), 20, 300)
    lp, r = C.bar_split(img)
    assert lp < r and C.pick_side(lp, r) == "right"


def test_handle_found_not_wide_button():
    img = _img()
    cv2.rectangle(img, (120, 500), (160, 540), (140, 140, 20), -1)        # nut keo ~40x40 xanh ngoc
    cv2.rectangle(img, (160, 700), (330, 745), (140, 140, 20), -1)        # nut "Dat cuoc" rong - khong phai nut keo
    h = C.handle_center(img)
    assert h and abs(h[0] - 140) <= 3 and abs(h[1] - 520) <= 3


def test_drag_plan_left_right_and_clamped():
    assert C.drag_plan("left", (140, 520)) == (140, 520, 2, 520)
    x2 = C.drag_plan("right", (140, 520))[2]
    assert x2 == 537 and 0 <= x2 <= 539
    assert C.drag_plan(None, (1, 1)) is None


def test_verified_end_of_slider_with_per_match_cap():
    assert C.verified("left", 270, 165, 1000, 9000)           # tran 1000 / so huu 9000 (anh chu du an 08/12)
    assert C.verified("right", 270, 380, 1000, 9000)
    assert not C.verified("left", 270, 240, 1000, 9000)       # chua keo het
    assert not C.verified("right", 270, 165, 1000, 9000)      # sai ben
    assert not C.verified("left", 270, 165, 0, 9000)
    assert not C.verified("left", 270, 165, 10004, 9000)      # doc lem so
    assert not C.verified("left", 270, 165, None, 9000)


def test_bet_text():
    assert C.is_bet_text("Dat cuoc") and C.is_bet_text("bat cuot") and C.is_bet_text("hat cugc") is False
    assert not C.is_bet_text("Vao lich thi dau")


# ---------------- anh that (fixtures local, khong co trong git) ----------------
TESS = "C:/Program Files/Tesseract-OCR/tesseract.exe"
FIX = Path(__file__).resolve().parents[1] / "fixtures" / "champion"


def _real(name):
    if not (FIX / name).exists() or not Path(TESS).exists():
        pytest.skip("thieu anh that / tesseract")
    ocr.init(TESS)
    return cv2.imread(str(FIX / name))


@pytest.mark.parametrize("name,screen", [("my_bets_with_one.png", "my_bets"), ("stage.png", "stage"),
                                         ("dialog.png", "dialog")])
def test_real_screens(name, screen):
    img = _real(name)
    assert C.screen_of(None, img) == screen
    assert C.bet_buttons(img)


def test_real_my_bets_suggestion_button_found_while_another_bet_pending():
    img = _real("my_bets_with_one.png")
    btns = C.bet_buttons(img, roi=(0, int(img.shape[0] * C.SUGGEST_Y), img.shape[1], int(img.shape[0] * 0.22)))
    assert btns and 750 <= btns[0].y <= 830 and btns[0].x > 300


def test_real_dialog_flow_values():
    a, b = _real("dialog.png"), _real("dialog_dragged.png")
    assert C.bar_split(a) == (100, 0)
    h0, h1 = C.handle_center(a), C.handle_center(b)
    assert C.owned_amount(None, a, h0[1]) == 9000
    start = C.bet_buttons(b)[0].x                      # tam hop = tam nut keo luc chua keo
    n = C.parse_amounts(ocr.text(b, C.amount_roi("left", start, h1[1]), "0123456789", scale=3, psm=7))
    assert n and C.verified("left", start, h1[0], n[0], 9000)


def test_real_hub_tab_and_schedule_button():
    img = _real("hub.png")
    assert C.schedule_button(img)


def test_gem_buttons_never_bet(monkeypatch):
    img = _img()
    cv2.rectangle(img, (100, 800), (260, 840), (140, 140, 20), -1)
    monkeypatch.setattr(C.ocr, "text", lambda *a, **k: "Mua 500")
    assert C.bet_buttons(img) == []                                   # chu khong phai "Dat cuoc"
    monkeypatch.setattr(C.ocr, "text", lambda *a, **k: "Dat cuoc 500 kim cuong tang toc")
    assert C.bet_buttons(img) == []                                   # co dau hieu tra phi


def test_bet_button_found_when_text_matches(monkeypatch):
    img = _img()
    cv2.rectangle(img, (180, 800), (340, 840), (140, 140, 20), -1)
    monkeypatch.setattr(C.ocr, "text", lambda *a, **k: "Dat cuoc")
    b = C.bet_buttons(img)
    assert b and 800 <= b[0].y <= 840


def test_dialog_flow_drags_to_larger_side_then_bets(monkeypatch):
    calls, state = [], {"handle": 260, "open": True}

    def shot():
        if not state["open"]:
            return _img()
        img = _bar(_img(), 396, 4)
        cv2.rectangle(img, (state["handle"], 500), (state["handle"] + 40, 540), (140, 140, 20), -1)
        cv2.rectangle(img, (200, 640), (360, 680), (140, 140, 20), -1)
        return img

    def swipe(*a, **k):
        calls.append(("swipe", a))
        state["handle"] = 140                                  # nut keo toi dau trai

    def tap(x, y, wait=0):
        calls.append(("tap", x, y))
        state["open"] = False

    ctx = SimpleNamespace(shot=shot, save_debug=lambda *a: None, dev=SimpleNamespace(swipe=swipe), tap=tap)

    def fake_text(im, roi, whitelist=None, **k):
        if whitelist:
            return "1000"
        return "So huu 9000" if roi[3] == 34 else "Dat cuoc"
    monkeypatch.setattr(C.ocr, "text", fake_text)
    monkeypatch.setattr(C.time, "sleep", lambda s: None)
    assert C._bet_dialog(ctx) == 1
    assert calls[0][0] == "swipe" and calls[0][1][2] == 2        # keo het ve trai
    assert calls[1][0] == "tap" and len(calls) == 2              # bam 'Dat cuoc' 1 lan, khong bam '+'



def test_no_owned_label_no_bet(monkeypatch):
    img = _bar(_img(), 396, 4)
    cv2.rectangle(img, (120, 500), (160, 540), (140, 140, 20), -1)
    ctx = SimpleNamespace(shot=lambda: img, save_debug=lambda *a: None,
                          dev=SimpleNamespace(swipe=lambda *a, **k: (_ for _ in ()).throw(AssertionError("keo"))),
                          tap=lambda *a, **k: (_ for _ in ()).throw(AssertionError("cham")))
    monkeypatch.setattr(C.ocr, "text", lambda *a, **k: "20000")        # khong co chu "So huu"
    assert C._bet_dialog(ctx) == 0


@pytest.mark.parametrize("name,screen", [("my_bets_none.png", "my_bets"), ("stage2.png", "stage"),
                                         ("dialog2.png", "dialog")])
def test_real_screens_first_bet_10000(name, screen):
    """Anh chu du an 08/12 lan 2: chua dat cuoc nao, So huu 10000."""
    img = _real(name)
    assert C.screen_of(None, img) == screen
    assert C.bet_buttons(img)


def test_real_dialog_dragged_10000():
    a, b = _real("dialog2.png"), _real("dialog2_dragged.png")
    h0, h1 = C.handle_center(a), C.handle_center(b)
    assert C.owned_amount(None, a, h0[1]) == 10000
    start = C.bet_buttons(b)[0].x
    n = C.parse_amounts(ocr.text(b, C.amount_roi("left", start, h1[1]), "0123456789", scale=3, psm=7))
    assert n == [1000] and C.verified("left", start, h1[0], n[0], 10000)


@pytest.mark.parametrize("after", [[None], ["stage", None]])
def test_handle_reopens_my_bets_after_a_bet(monkeypatch, after):
    """Chay that 08/12: dat xong popup dong -> phai mo lai 'Cuoc cua toi' de dat tran goi y ke tiep."""
    screens = ["my_bets", "stage", "dialog", *after, "my_bets", "stage", "dialog"]
    bets = []
    monkeypatch.setattr(C, "screen_of", lambda ctx, img: screens.pop(0) if screens else None)
    monkeypatch.setattr(C, "bet_buttons", lambda img, roi=None: [SimpleNamespace(x=1, y=2)])
    monkeypatch.setattr(C, "_txt", lambda ctx, img, roi: "so huu 9000")
    monkeypatch.setattr(C, "_bet_dialog", lambda ctx: bets.append(1) or 1)
    monkeypatch.setattr(C, "tap_my_bets", lambda ctx, img: True)
    ctx = SimpleNamespace(shot=_img, tap=lambda *a, **k: None, back_out=lambda n=1: None, save_debug=lambda *a: None)
    assert C.handle(ctx, 2) == 2 and len(bets) == 2


def test_real_schedule_screen_is_not_mistaken_for_match_screen():
    """#8 08/12: man lich cung co "Giai doan cuoc"; tab "Cuoc cua toi" tung doc thanh "ko cua toi"."""
    img = _real("schedule.png")
    assert C.screen_of(None, img) == "schedule"
    x, y = C.my_bets_tab(None, img)
    assert 108 <= x <= 216 and y == 915


@pytest.mark.parametrize("tab_opens", [True, False])
def test_handle_from_schedule_opens_my_bets_else_uses_bracket_button(monkeypatch, tab_opens):
    screens = ["schedule", "my_bets" if tab_opens else "schedule", "stage", "dialog"]
    monkeypatch.setattr(C, "screen_of", lambda ctx, img: screens.pop(0) if screens else None)
    monkeypatch.setattr(C, "bet_buttons", lambda img, roi=None: [SimpleNamespace(x=130, y=685)])
    monkeypatch.setattr(C, "_txt", lambda ctx, img, roi: "so huu 9000")
    monkeypatch.setattr(C, "_bet_dialog", lambda ctx: 1)
    monkeypatch.setattr(C, "tap_my_bets", lambda ctx, img: True)
    ctx = SimpleNamespace(shot=_img, tap=lambda *a, **k: None, back_out=lambda n=1: None, save_debug=lambda *a: None)
    assert C.handle(ctx, 1) == 1


def test_loop_budget_allows_max_bets(monkeypatch):
    """#0 08/12: moi tran qua 5 man, gioi han 5 tran phai dat du 5 (truoc dung o 4)."""
    seq = ["schedule", "my_bets", "stage", "dialog", "stage"]
    i = {"n": 0}

    def screen(ctx, img):
        s = seq[i["n"] % len(seq)]
        i["n"] += 1
        return s

    monkeypatch.setattr(C, "screen_of", screen)
    monkeypatch.setattr(C, "tap_my_bets", lambda ctx, img: True)
    monkeypatch.setattr(C, "_txt", lambda *a: "so huu")
    monkeypatch.setattr(C, "bet_buttons", lambda *a, **k: [SimpleNamespace(x=1, y=1)])
    monkeypatch.setattr(C, "_bet_dialog", lambda ctx: True)
    ctx = SimpleNamespace(shot=_img, tap=lambda *a, **k: None, back_out=lambda n: None)
    assert C.handle(ctx, 5) == 5


def test_real_schedule_has_bet_dot():
    img = _real("schedule_dot.png")
    tab = C.my_bets_tab(None, img)
    assert tab and C.bet_dot(img, tab)
    clean = img.copy()
    cv2.circle(clean, (209, 895), 14, (90, 50, 30), -1)
    assert not C.bet_dot(clean, tab)


def _flow(monkeypatch, dots):
    """Man gia: lich -> cuoc cua toi -> tran -> hop cuoc -> tran; dots = so tran con cham do."""
    cur = {"s": "schedule", "back": False, "left": dots}
    nxt = {"my_bets": "stage", "stage": "dialog"}

    def tap(*a, **k):
        cur["s"] = nxt.get(cur["s"], cur["s"])

    def to_my_bets(ctx, img):
        cur["s"] = "my_bets"
        return True

    def bet(ctx):
        cur["s"], cur["left"], cur["back"] = "stage", cur["left"] - 1, True
        nxt["stage"] = "dialog"
        return True

    def back(n):
        cur["s"] = "schedule"

    monkeypatch.setattr(C, "screen_of", lambda ctx, img: cur["s"])
    monkeypatch.setattr(C, "tap_my_bets", to_my_bets)
    monkeypatch.setattr(C, "my_bets_tab", lambda ctx, img: (162, 915))
    monkeypatch.setattr(C, "bet_dot", lambda img, tab: cur["left"] > 0)
    monkeypatch.setattr(C, "_txt", lambda *a: "so huu 9000")
    monkeypatch.setattr(C, "bet_buttons", lambda *a, **k: [SimpleNamespace(x=1, y=1)])
    monkeypatch.setattr(C, "_bet_dialog", bet)
    return SimpleNamespace(shot=_img, tap=tap, back_out=back)


def test_bets_until_red_dot_gone(monkeypatch):
    assert C.handle(_flow(monkeypatch, 8)) == 8


def test_stops_at_safety_cap(monkeypatch):
    assert C.handle(_flow(monkeypatch, 8), 3) == 3


def _hub_ctx(on=True):
    taps = []
    return SimpleNamespace(cfg={"modules": {"champion": on}}, shot=lambda: None, is_home=lambda: False,
                           dev=SimpleNamespace(idx=0),
                           tap=lambda x, y, wait=0: taps.append((x, y)), back_out=lambda n: taps.append("back"),
                           save_debug=lambda *a: None, taps=taps)


def test_from_tab_bets_then_returns_to_hub(monkeypatch):
    btn = SimpleNamespace(x=269, y=886)
    seen = iter([btn, None, btn])          # tab cuoc -> dang o man lich -> da ve trung tam
    monkeypatch.setattr(C, "schedule_button", lambda img: next(seen))
    monkeypatch.setattr(C, "screen_of", lambda ctx, img: "schedule")
    monkeypatch.setattr(C, "handle", lambda ctx, max_bets: 2)
    ctx = _hub_ctx()
    assert C.from_tab(ctx) == 2 and ctx.taps == [(269, 886), "back"]


def test_from_tab_ignores_other_tabs_and_switch_off(monkeypatch):
    monkeypatch.setattr(C, "schedule_button", lambda img: None)
    assert C.from_tab(_hub_ctx()) is None
    monkeypatch.setattr(C, "schedule_button", lambda img: SimpleNamespace(x=1, y=1))
    ctx = _hub_ctx(on=False)
    assert C.from_tab(ctx) is None and not ctx.taps


def test_champion_is_not_a_separate_step():
    from bot import runner
    assert "champion" not in [n for n, _ in runner.ORDER]


class _Mem:
    def __init__(self):
        self.f = {}

    def fact(self, idx, key, default=None):
        return self.f.get(key, default)

    def set_fact(self, idx, key, value):
        self.f[key] = value


def test_from_tab_backs_off_after_fruitless_visit(monkeypatch):
    """09/12: lan vao truoc khong dat duoc tran nao -> khong vao lai trong champion.retry_min phut."""
    btn = SimpleNamespace(x=269, y=886)
    monkeypatch.setattr(C, "schedule_button", lambda img: btn)
    monkeypatch.setattr(C, "screen_of", lambda ctx, img: "schedule")
    monkeypatch.setattr(C, "handle", lambda ctx, max_bets: 0)
    ctx = _hub_ctx()
    ctx.mem = _Mem()
    assert C.from_tab(ctx) == 0 and ctx.mem.f["champion_none_at"]
    ctx.taps.clear()
    assert C.from_tab(ctx) is None and not ctx.taps                 # con trong thoi gian cho
    ctx.mem.f["champion_none_at"] = time.time() - 61 * 60
    monkeypatch.setattr(C, "handle", lambda ctx, max_bets: 3)
    assert C.from_tab(ctx) == 3 and ctx.mem.f["champion_none_at"] is None
