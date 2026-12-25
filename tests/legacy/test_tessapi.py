"""25/12: doc chu bang thu vien trong bo nho phai ra giong tesseract.exe; hong thi tu ve cach cu."""
import threading

import cv2
import numpy as np
import pytest

from bot import ocr, tessapi

EXE = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def _img(t):
    i = np.zeros((40, 300, 3), np.uint8)
    cv2.putText(i, t, (8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    return i


@pytest.fixture
def lib():
    if not (ocr.init(EXE) and tessapi.load(EXE)):
        pytest.skip("khong co tesseract")


def test_same_as_exe(lib, monkeypatch):
    rois = [(_img("61423/111398"), "0123456789/"), (_img("Tan cong 25"), None), (_img("08:15:42"), "0123456789:")]
    new = [ocr.text(i, (0, 0, 300, 40), w) for i, w in rois]
    monkeypatch.setattr(tessapi, "read", lambda *a, **k: None)
    assert new == [ocr.text(i, (0, 0, 300, 40), w) for i, w in rois] and new[0] == "61423/111398"


def test_whitelist_not_leaking_between_calls(lib):
    i = _img("ABC")
    assert ocr.text(i, (0, 0, 300, 40), "0123456789") != "ABC" and ocr.text(i, (0, 0, 300, 40)) == "ABC"


def test_threads(lib):
    out = []
    ts = [threading.Thread(target=lambda: out.append(ocr.text(_img("12345"), (0, 0, 300, 40), "0123456789")))
          for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert out == ["12345"] * 6


def test_bad_input_returns_none():
    assert tessapi.read(None) is None and tessapi.read(np.zeros((0, 5), np.uint8)) is None
