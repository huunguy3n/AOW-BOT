"""Goi thang thu vien libtesseract (C API, ctypes) thay vi mo 1 tien trinh tesseract.exe moi lan doc (25/12: 88.000 lan
/ ngay x ~0,16 s = ~4 gio may / ngay). Cung thu vien, cung goi ngon ngu nen ket qua giong ban cu; hong o dau thi tra
None -> bot.ocr tu ve cach cu (pytesseract). Moi luong 1 bo may rieng cho tung goi ngon ngu (API khong dung chung luong)."""
import ctypes
import logging
import os
import threading

log = logging.getLogger("aow")
_lib = None
_fail = False
_lock = threading.Lock()
_local = threading.local()
_dir = None


def load(cmd):
    """Nap libtesseract canh tesseract.exe. -> True neu dung duoc."""
    global _lib, _fail, _dir
    with _lock:
        if _lib is not None:
            return True
        if _fail or not cmd:
            return False
        d = os.path.dirname(cmd)
        dll = os.path.join(d, "libtesseract-5.dll")
        if not os.path.exists(dll):
            _fail = True
            return False
        try:
            os.environ.setdefault("OMP_THREAD_LIMIT", "1")      # doan chu ngan: 1 luong nhanh hon, khong tranh CPU
            os.add_dll_directory(d)
            t = ctypes.CDLL(dll, winmode=0x1100)                # tim dll phu trong cung thu muc
            p, s, i = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int
            for name, res, args in (
                    ("TessBaseAPICreate", p, []), ("TessBaseAPIInit3", i, [p, s, s]),
                    ("TessBaseAPISetVariable", i, [p, s, s]), ("TessBaseAPISetPageSegMode", None, [p, i]),
                    ("TessBaseAPISetImage", None, [p, s, i, i, i, i]), ("TessBaseAPIGetUTF8Text", p, [p]),
                    ("TessBaseAPIClear", None, [p]), ("TessBaseAPIClearAdaptiveClassifier", None, [p]),
                    ("TessDeleteText", None, [p]), ("TessBaseAPIDelete", None, [p])):
                f = getattr(t, name)
                f.restype, f.argtypes = res, args
            _dir, _lib = d, t
            return True
        except Exception as e:      # noqa: BLE001 - thieu dll / khac ban -> dung cach cu
            log.warning("OCR trong bo nho khong dung duoc (%s) -> goi tesseract.exe nhu cu", e)
            _fail = True
            return False


class _Api:
    def __init__(self, lang, data):
        self.h = _lib.TessBaseAPICreate()
        if not self.h or _lib.TessBaseAPIInit3(self.h, os.fsencode(data), lang.encode()) != 0:
            raise RuntimeError(f"khong nap duoc goi {lang} o {data}")
        _lib.TessBaseAPISetVariable(self.h, b"debug_file", b"NUL")

    def __del__(self):
        try:
            if self.h:
                _lib.TessBaseAPIDelete(self.h)
        except Exception:       # noqa: BLE001 - dang tat chuong trinh
            pass


def _api(lang, data):
    apis = getattr(_local, "apis", None)
    if apis is None:
        apis = _local.apis = {}
    k = (lang, data)
    if k not in apis:
        apis[k] = _Api(lang, data)
    return apis[k]


def read(gray, psm=7, whitelist=None, lang="eng", data=None):
    """Anh xam 8 bit -> chu (nhu pytesseract.image_to_string); None = khong dung duoc (nguoi goi ve cach cu)."""
    if _lib is None or gray is None or gray.ndim != 2 or not gray.size:
        return None
    try:
        a = _api(lang, data or os.path.join(_dir, "tessdata"))
        h, w = gray.shape
        _lib.TessBaseAPISetPageSegMode(a.h, int(psm))
        _lib.TessBaseAPISetVariable(a.h, b"tessedit_char_whitelist", (whitelist or "").encode("utf-8"))
        _lib.TessBaseAPIClearAdaptiveClassifier(a.h)            # moi lan doc doc lap nhu tien trinh moi
        _lib.TessBaseAPISetImage(a.h, gray.tobytes(), w, h, 1, w)
        ptr = _lib.TessBaseAPIGetUTF8Text(a.h)
        out = ctypes.string_at(ptr).decode("utf-8", "replace") if ptr else ""
        if ptr:
            _lib.TessDeleteText(ptr)
        _lib.TessBaseAPIClear(a.h)
        return out.strip()
    except Exception as e:      # noqa: BLE001
        log.debug("OCR trong bo nho loi: %s", e)
        return None
