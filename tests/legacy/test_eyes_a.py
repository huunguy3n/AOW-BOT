import json

import numpy as np

from bot import game_msg
from bot.ctx import Ctx
from bot.eyes import Eyes


def _img():
    return np.full((960, 540, 3), 60, np.uint8)


def test_thong_bao_noi_chi_khi_dai_giua_doi():
    a, b = _img(), _img()
    b[300:345, 40:500] = 230
    assert game_msg.appeared(a, b)
    c = b.copy()
    c[500:900] = 200                      # ca man doi -> khong phai thong bao noi
    assert not game_msg.appeared(a, c)
    assert not game_msg.appeared(a, a)
    assert game_msg.useful("Khu vuc toa nha nay") and not game_msg.useful("| . ~")


def test_eyes_luu_thong_bao(tmp_path):
    e = Eyes(out=str(tmp_path))
    e.note_msg(2, "quests", "plot_locked", "Khu vuc toa nha nay chua mo")
    row = json.loads((tmp_path / "messages.jsonl").read_text(encoding="utf-8"))
    assert row["idx"] == 2 and row["reason"] == "plot_locked"
    assert e.msgs[2][0]["step"] == "quests"


class _V:
    """Anh mau 'x': khung dau gan khop, khung sau (man da doi) thi thay."""
    near_miss = False

    def find(self, img, name, **kw):
        ok = img[0, 0, 0] == 200
        self.near_miss = not ok
        return (10, 20, 0.9) if ok else None


class _Dev:
    idx = 0

    def __init__(self, frames):
        self.frames, self.taps = frames, []

    def screencap(self):
        return self.frames.pop(0) if len(self.frames) > 1 else self.frames[0]

    def tap(self, x, y):
        self.taps.append((x, y))


def _ctx(frames, **speed):
    cfg = {"screen": {"width": 540, "height": 960},
           "speed": {"reuse_frame_s": 0, "retry_near_s": 0, "wait_scale": 0, **speed}}
    dev = _Dev(frames)
    ctx = Ctx(dev, _V(), cfg)
    return ctx, dev


def test_gan_khop_thi_nhin_lai_mot_lan():
    late = np.full((960, 540, 3), 200, np.uint8)
    for call in (lambda c: c.tap_tpl("x"), lambda c: c.tap_first(["x"])):
        ctx, dev = _ctx([_img(), late])
        assert call(ctx)
        assert dev.taps == [(10, 20)]


def test_tat_hoac_man_dung_yen_thi_khong_doi():
    late = np.full((960, 540, 3), 200, np.uint8)
    ctx, dev = _ctx([_img(), late], retry_near=False)
    assert not ctx.tap_tpl("x") and not dev.taps
    ctx, dev = _ctx([_img()])
    assert not ctx.tap_tpl("x") and ctx.tap_first(["x"]) is None and not dev.taps
