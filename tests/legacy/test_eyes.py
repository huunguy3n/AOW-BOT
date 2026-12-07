import json

import cv2
import numpy as np

from bot import eyes as eyes_mod
from bot.eyes import Eyes
from bot.vision import Vision


def test_eyes_ghi_lan_tra_va_gan_khop(tmp_path, monkeypatch):
    e = Eyes(out=str(tmp_path / "eyes"))
    monkeypatch.setattr(eyes_mod, "EYES", e)
    rng = np.random.default_rng(1)
    img = rng.integers(0, 255, (960, 540, 3), dtype=np.uint8)
    tpl_dir = tmp_path / "tpl"
    (tpl_dir / "a").mkdir(parents=True)
    cv2.imwrite(str(tpl_dir / "a" / "x.png"), img[100:140, 200:260])
    v = Vision(str(tpl_dir), 0.82)
    e.bind(3, img)
    assert v.find(img, "a/x") is not None                      # thay
    img2 = img.copy()
    img2[100:140, 200:260] = rng.integers(0, 255, (40, 60, 3), dtype=np.uint8)   # doi han -> khong thay
    v.find(img2, "a/x", th=0.99)
    assert e.stats["a/x"][0] == 2 and e.stats["a/x"][1] == 1
    row = e.ring[3][0]
    assert row["hit"] and row["box"][2:] == [60, 40]
    e._dump(3)
    d = json.loads((tmp_path / "eyes" / "3.json").read_text())
    assert d["idx"] == 3 and len(d["rows"]) == 2 and (tmp_path / "eyes" / "3.jpg").exists()


def test_eyes_khong_lam_hong_find_khi_thieu_mau(tmp_path):
    v = Vision(str(tmp_path), 0.82)
    assert v.find(np.zeros((960, 540, 3), np.uint8), "khong/co") is None
