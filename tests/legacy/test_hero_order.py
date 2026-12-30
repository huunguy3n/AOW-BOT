"""27/12 (chu du an): chi tang cap tuong trong Tao doi, quan doan tren -> duoi; tuong truoc cham moc moi sang tuong sau."""
import types
from pathlib import Path

import cv2
import pytest

from bot import ocr
from bot.modules import hero_up, legions, teams

ROOT = Path(__file__).resolve().parents[2]
TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


def test_capped_reads_red_condition_line():
    f = ROOT / "tests" / "fixtures" / "rally" / "hero_capped.png"
    if not f.exists() or not TESS.exists():
        pytest.skip("anh / Tesseract chi co tren may chu du an")
    ocr.init(str(TESS))
    img = cv2.imread(str(f))
    assert hero_up.capped(img)
    assert not hero_up.capped(img * 0)


class Mem(dict):
    __bool__ = lambda self: True                                        # noqa: E731

    def fact(self, idx, k, d=None):
        return self.get(k, d)

    def set_fact(self, idx, k, v):
        self[k] = v


def _run(monkeypatch, results, mem=None, empty=()):
    seq, seen, card = iter(results), [], []
    monkeypatch.setattr(legions, "open_list", lambda ctx: True)
    monkeypatch.setattr(legions, "back_to_list", lambda ctx: True)
    monkeypatch.setattr(legions, "open_card", lambda ctx, k: card.append(k) or True)
    monkeypatch.setattr(teams, "plus_at", lambda img, slot: (card[-1], teams.HERO_SLOTS.index(slot)) in empty)

    def one(ctx, slot):
        seen.append((card[-1], teams.HERO_SLOTS.index(slot)))
        return next(seq)
    monkeypatch.setattr(legions, "level_one", one)
    ctx = types.SimpleNamespace(cfg={"modules": {"teams": False}}, mem=mem if mem is not None else Mem(), shot=lambda: None,
                                dev=types.SimpleNamespace(idx=4), ensure_city=lambda: None, _known_march_total=lambda: 2)
    return legions.level_heroes(ctx), seen, ctx.mem


ALL = [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2)]


@pytest.mark.parametrize("res,n", [([(3, False)], 1), ([(1, True), (0, True), (0, True), (2, False)], 4), ([(0, True)] * 6, 6)])
def test_next_hero_only_after_limit(monkeypatch, res, n):
    got, seen, mem = _run(monkeypatch, res)
    assert seen == ALL[:n] and got == sum(r[0] for r in res)
    assert mem["team_levels"]["full"] is (n == 6)


def test_empty_slot_skipped_and_recent_look_not_repeated(monkeypatch):
    mem = Mem()
    assert _run(monkeypatch, [(0, True)] * 5, mem, empty={(0, 1)})[1] == [c for c in ALL if c != (0, 1)]
    assert _run(monkeypatch, [], mem)[1] == []                          # vua xem, tat ca da cham moc
    mem["hq_level"] = 14                                                # nha chinh len cap -> moc tuong tang
    assert _run(monkeypatch, [(1, False)], mem)[1] == [(0, 0)]
