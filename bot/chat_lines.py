"""29/12 (chu du an): cau chat kenh Lien minh nam trong thu muc `chat/`, moi chu de 1 file, de nguoi dung tu xem / them.

  chat/chung.json          cau dung chung: chao_chung, tra_loi_chung, tra_loi_nguoi_choi
  chat/chu_de/<ten>.json   {"ten", "hoi_dap": [{"hoi": "...", "dap": ["...", ...]}]} - moi cau hoi co cau dap RIENG (29/12: kieu
                           cu cau_mo / tra_loi chung ca chu de hay lac y; van doc duoc). Them duoc: "tu_khoa": [...],
                           "gio": [21, 4] / "thu": [6, 7, 8] (8 = chu nhat) / "thang": [12, 1] = chi MO chuyen luc do
  chat/meo.json            meo / cong thuc cho tai khoan chinh chia se: {"nhom": [{"ten", "cau": [[Viet, Anh], ...]}]}. CHI ghi so da do duoc hoac
                           phep tinh chung; cong thuc sat thuong cua game khong cong bo (tra 29/12) -> khong bia
  chat/noi_tiep.json       khong ai tag: tu khoa trong tin gan nhat -> cau dap cung chu de (vi / en), kem meo chung tu khoa
  chat/tinh_cach.json      tinh cach tung tai khoan (29/12): que, MOT ngon ngu (vi / en), cau rieng, chu de hay hoi, nhom meo hay chia se;
                           tuy chon "phong_cach" {kieu: trong so}, "noi_nhieu" 0..1, "cam_chu_de" [..]
  chat/quan_he.json        quan he giua cac tai khoan: {"loai": {ten: {kieu: trong so}}, "cap": [{"tu", "toi", "loai", "do_manh"}]}
                           kieu cau: src/aowbot/domain/chat_pick.STYLES; trong hoi_dap ghi "kieu" (cau hoi), "kieu_dap" {cau dap: kieu}
  chat/index.json          bot TU TAO: danh sach chu de, so cau, tu khoa -> tim chu de ma khong mo het moi file
  chat/tam_tat/            cau da go (keu cuu, ru danh, hua dem quan; 30/12 them chuyen ngoai game), bot KHONG doc
  chat_lines.json          (goc du an) hop thu nhap: file lon nhieu chu de; doi la bot tu tach vao chat/ (gop, bo cau trung)

File doi thi nap lai o lan chat ke tiep. File hong -> bo qua file do, ghi log. Cau sai luat (dai, co "@", link) bi bo.
CLI: python tools/chat_lines.py"""
import json
import logging
import math
import os
import random
import re
import threading
import time
import unicodedata
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher

from aowbot.domain import chat_pick
from bot import buttons

log = logging.getLogger("aow")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR, INBOX = os.path.join(ROOT, "chat"), os.path.join(ROOT, "chat_lines.json")
COMMON = ("chao_chung", "tra_loi_chung", "tra_loi_nguoi_choi")
WHEN = ("gio", "thu", "thang")
MAX_LEN = 60
BAD = re.compile(r"[@<>\n]|https?:|www\.", re.I)
KEYWORDS, CANDIDATES, NEED, SURE = 40, 5, 0.6, 0.93
INBOX_QUIET_S = 60              # file nhap vua doi (co the con dang ghi) -> cho yen chung nay giay
LOOKALIKE = str.maketrans({"o": "0", "q": "0", "i": "1", "l": "1", "|": "1"})
_lock = threading.Lock()


def key(s):
    """Chu de so sanh: bo dau, chi giu chu so, chu OCR hay doc nham (O-0, l-1) coi la mot."""
    return re.sub(r"[^a-z0-9|]", "", buttons._norm(s)).translate(LOOKALIKE)


def words(s):
    return {w for w in re.findall(r"[a-z0-9]+", buttons._norm(s)) if len(w) > 1}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", buttons._norm(name)).strip("-")[:60] or "khac"


def is_vi(s):
    """Cau tieng Viet = co dau (cau tieng Viet khong dau rat hiem trong kho)."""
    return not s.isascii()


VI_MARK = re.compile("[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]", re.I)
VI_PLAIN = set("khong minh ban cai dat linh nha nhe roi duoc cho may bao nhieu cap di sao thi la nay vay hop kim loai".split())


def lang_vi(s):
    """Nguoi noi dung tieng Viet? Co dau, hoac go khong dau ma co tu Viet hay gap (is_vi chi dung cho cau trong kho)."""
    return bool(VI_MARK.search(s)) or bool(words(s) & VI_PLAIN)


def flat(s):
    return " " + " ".join(re.findall(r"[a-z0-9]+", buttons._norm(s))) + " "


def has_word(kw, s):
    """Tu khoa co trong cau? Cau co dau thi tu khoa 1 chu phai dung ca dau (khien / khiên / khiến); cum nhieu chu so bo dau."""
    if VI_MARK.search(s) and " " not in kw.strip():
        return kw.strip().lower() in re.findall(r"\w+", unicodedata.normalize("NFC", s.lower()))
    return flat(kw) in flat(s)


def repeats(line, body):
    """Cau dap chi noi lai dieu nguoi kia vua noi."""
    ws = words(line)
    return SequenceMatcher(None, key(line), key(body)).ratio() > 0.8 or len(ws & words(body)) >= 0.7 * len(ws)


def fitting(question, replies, keep=3):
    """(ham thuan) cac cau dap hop voi cau hoi nhat: chung tu (tu hiem trong chu de nang hon), cung ngon ngu.
    Khong cau nao chung tu -> moi cau cung ngon ngu; khong co nua -> tat ca."""
    same = [r for r in replies if is_vi(r) == is_vi(question)] or list(replies)
    ws, df = words(question), Counter(w for r in replies for w in words(r))
    score = {r: sum(1 / df[w] for w in ws & words(r)) for r in same}
    top = sorted((r for r in same if score[r] >= 0.2), key=lambda r: -score[r])[:keep]
    return top or same


def speak(lines, lang):
    """Chi cac cau dung ngon ngu cua tai khoan ("vi" / "en"; None = khong loc)."""
    return [t for t in lines if lang is None or is_vi(t) == (lang == "vi")]


def clean(v):
    """-> ([cau hop le, bo trung], [cau bi bo])."""
    ok, bad, seen = [], [], set()
    for t in v if isinstance(v, (list, tuple)) else []:
        t = t.strip() if isinstance(t, str) else ""
        if not t:
            continue
        if len(t) > MAX_LEN or BAD.search(t):
            bad.append(t)
        elif t.casefold() not in seen:
            seen.add(t.casefold())
            ok.append(t)
    return ok, bad


def pairs(v):
    """hoi_dap hop le: [{"hoi", "dap": [...]}]."""
    out = []
    for p in v if isinstance(v, list) else []:
        if isinstance(p, dict):
            q, a = clean([p.get("hoi")])[0], clean(p.get("dap"))[0]
            if q and a:
                out.append({"hoi": q[0], "dap": a, **{k: p[k] for k in ("kieu", "kieu_dap") if p.get(k)}})
    return out


def in_time(row, now=None):
    """Chu de co gio / thu / thang rieng: luc nay mo chuyen duoc khong."""
    now = now or datetime.now()
    h, d, m = row.get("gio"), row.get("thu"), row.get("thang")
    if isinstance(h, list) and len(h) == 2 and not (h[0] <= now.hour <= h[1] if h[0] <= h[1] else now.hour >= h[0] or now.hour <= h[1]):
        return False
    return (not d or now.weekday() + 2 in d) and (not m or now.month in m)


def _read(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def _write(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    os.replace(path + ".tmp", path)


def _sig(path):
    st = os.stat(path)
    return [st.st_size, st.st_mtime_ns]


def import_file(src, folder):
    """Tach 1 file lon (dinh dang chat_lines.json) vao `folder`: gop voi cau da co, bo cau trung. -> (so chu de, so cau moi, so bi bo).
    File sai cu phap -> ValueError, khong ghi gi."""
    d = _read(src)
    if not isinstance(d, dict):
        raise ValueError("file phai la mot doi tuong JSON { ... }")
    added = dropped = 0

    def merge(old, new):
        nonlocal added, dropped
        ok, bad = clean([*(old or []), *(new if isinstance(new, list) else [])])
        added += len(ok) - len(clean(old)[0])
        dropped += len(bad)
        return ok

    path = os.path.join(folder, "chung.json")
    cur = _read(path) if os.path.exists(path) else {}
    out = {**cur, **{k: merge(cur.get(k), d.get(k)) for k in COMMON}}
    if out != cur:
        _write(path, out)
    topics = {}
    for t in d.get("chu_de") or []:
        if isinstance(t, dict) and str(t.get("ten") or "").strip():
            topics.setdefault(slug(str(t["ten"])), []).append(t)
    for name, ts in topics.items():
        path = os.path.join(folder, "chu_de", name + ".json")
        cur = _read(path) if os.path.exists(path) else {}
        out = {"ten": cur.get("ten") or str(ts[0]["ten"]).strip(), "tu_khoa": list(cur.get("tu_khoa") or []),
               **{k: v for k, v in {**ts[0], **cur}.items() if k in WHEN}, "hoi_dap": pairs(cur.get("hoi_dap")),
               "cau_mo": list(cur.get("cau_mo") or []), "tra_loi": list(cur.get("tra_loi") or [])}
        for t in ts:
            out["tu_khoa"] += [w for w in t.get("tu_khoa") or [] if w not in out["tu_khoa"]]
            old = {key(p["hoi"]): p for p in out["hoi_dap"]}
            for p in pairs(t.get("hoi_dap")):
                if key(p["hoi"]) in old:
                    q = old[key(p["hoi"])]
                    q["dap"] = merge(q["dap"], p["dap"])
                    for k in ("kieu", "kieu_dap"):
                        if p.get(k):
                            q[k] = {**q.get(k, {}), **p[k]} if k == "kieu_dap" else p[k]
                else:
                    out["hoi_dap"].append(p)
                    added += 1 + len(p["dap"])
            out["cau_mo"], out["tra_loi"] = merge(out["cau_mo"], t.get("cau_mo")), merge(out["tra_loi"], t.get("tra_loi"))
        if out != cur:
            _write(path, out)
    return len(topics), added, dropped


def check(folder=DIR):
    """Kiem kho cau -> [loi]: trung toan cuc (bo dau cau, chu hoa), cau sai luat, cau hoi thieu cau dap tieng Viet / Anh, mo chuyen
    bang cau ca khia, kieu / chu de / quan he khong ton tai."""
    out, seen, topics = [], {}, set()

    def line(t, at):
        k = " ".join(re.findall(r"\w+", t.lower()))
        if len(t) > MAX_LEN or BAD.search(t):
            out.append(f"{at}: dai qua {MAX_LEN} / co @ / link: {t}")
        if k in seen:
            out.append(f"{at}: trung voi {seen[k]}: {t}")
        seen.setdefault(k, at)

    def styles(vals, at):
        out.extend(f"{at}: kieu la '{v}'" for v in vals if v not in chat_pick.STYLES)

    d = os.path.join(folder, "chu_de")
    for f in sorted(os.listdir(d)):
        topics.add(f[:-5])
        for p in _read(os.path.join(d, f)).get("hoi_dap") or []:
            line(p["hoi"], f)
            for a in p["dap"]:
                line(a, f)
            for lang in ("vi", "en"):
                if not speak(p["dap"], lang):
                    out.append(f"{f}: thieu cau dap tieng {lang}: {p['hoi']}")
            styles([*p.get("kieu_dap", {}).values(), *([p["kieu"]] if p.get("kieu") else [])], f)
            if p.get("kieu") in chat_pick.SHARP:
                out.append(f"{f}: mo chuyen khong duoc ca khia: {p['hoi']}")
    path = os.path.join(folder, "tinh_cach.json")
    nos = set()
    for p in _read(path)["tai_khoan"] if os.path.exists(path) else []:
        at = f"tinh_cach #{p['so']}"
        nos.add(p["so"])
        for t in p.get("cau") or []:
            line(t, at)
        styles(p.get("phong_cach") or {}, at)
        out.extend(f"{at}: khong co chu de '{t}'" for t in [*p.get("chu_de", []), *p.get("cam_chu_de", [])] if t not in topics)
    path = os.path.join(folder, "quan_he.json")
    rel = _read(path) if os.path.exists(path) else {"loai": {}, "cap": []}
    for name, w in rel["loai"].items():
        styles(w, f"quan_he {name}")
    out.extend(f"quan_he {r['tu']}->{r['toi']}: sai loai / so tai khoan" for r in rel["cap"]
               if r["loai"] not in rel["loai"] or (nos and not {r["tu"], r["toi"]} <= nos))
    return out


class Store:
    """Kho cau chat cua 1 thu muc. Chi giu index trong bo nho; file chu de mo khi can."""

    def __init__(self, folder=DIR, inbox=None):
        self.dir, self.inbox = folder, inbox
        self.index, self.common, self._common_sig, self._topics = {}, {k: [] for k in COMMON}, None, {}
        self.tips, self.tip_group, self._tips_sig = [], {}, None
        self.follow, self.quiet, self._follow_sig = [], [], None
        self.people, self._people_sig = {}, None
        self.styles, self.relations, self._rel_sig = {}, {}, None          # cau -> kieu; (tu, toi) -> {kieu: trong so}

    # ---- nap
    def refresh(self):
        with _lock:
            if not self.index:
                try:
                    self.index = _read(os.path.join(self.dir, "index.json"))
                except (OSError, ValueError):
                    self.index = {}
            self._import_inbox()
            files = self._files()
            if self.index.get("files") != files:
                self._build(files)
            self._load_common()
            self._load_tips()
            self._load_follow()
            self._load_people()
            self._load_relations()
        return self

    def _files(self):
        d = os.path.join(self.dir, "chu_de")
        return {f: _sig(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".json")} if os.path.isdir(d) else {}

    def _import_inbox(self):
        if not self.inbox or not os.path.exists(self.inbox):
            return
        sig = _sig(self.inbox)
        if self.index.get("da_nhap") == sig or time.time() - sig[1] / 1e9 < INBOX_QUIET_S:
            return
        try:
            n, new, bad = import_file(self.inbox, self.dir)
            log.info("Cau chat: tach %s -> %d chu de, them %d cau, bo %d cau sai luat", os.path.basename(self.inbox), n, new, bad)
        except (OSError, ValueError) as e:
            log.warning("Cau chat: %s khong doc duoc (%s) - giu cac cau dang co", os.path.basename(self.inbox), e)
        self.index["da_nhap"] = sig
        self._save()

    def _save(self):
        try:
            _write(os.path.join(self.dir, "index.json"), self.index)
        except OSError as e:
            log.warning("Cau chat: khong ghi duoc index (%s)", e)

    def _build(self, files):
        """Doc moi file chu de 1 lan -> index: ten, so cau, tu khoa rieng cua chu de (tu co o it chu de khac)."""
        rows, counts = [], []
        for f in files:
            t = self._parse(f, warn=True)
            if t and t["cau_mo"]:
                rows.append({"ten": t["ten"], "file": f, "so_cau_mo": len(t["cau_mo"]),
                             "so_tra_loi": len(t["tra_loi"]) + sum(len(a) for a in t["dap"].values()), **t["khi"]})
                counts.append((Counter(w for o in t["cau_mo"] for w in words(o)), sorted(set().union(*map(words, t["tu_khoa"])))))
        df = Counter(w for c, _ in counts for w in c)
        for r, (c, own) in zip(rows, counts, strict=True):
            best = sorted(c, key=lambda w: (-c[w] * math.log(1 + len(rows) / df[w]), w))
            r["tu_khoa"] = own + [w for w in best if w not in own][:KEYWORDS]
        self.index = {"_ghi_chu": "Bot tu tao tu cac file trong chu_de/ - khong can sua tay", "da_nhap": self.index.get("da_nhap"),
                      "so_chu_de": len(rows), "so_cau": sum(r["so_cau_mo"] + r["so_tra_loi"] for r in rows),
                      "chu_de": rows, "files": files}
        self._topics = {}
        self._save()

    def _parse(self, f, warn=False):
        try:
            d = _read(os.path.join(self.dir, "chu_de", f))
            if not isinstance(d, dict):
                raise ValueError("khong phai doi tuong JSON")
        except (OSError, ValueError) as e:
            log.warning("Cau chat: bo qua chu_de/%s (%s)", f, e)
            return None
        (a, bad1), (b, bad2) = clean(d.get("cau_mo")), clean(d.get("tra_loi"))
        if warn and bad1 + bad2:
            log.warning("Cau chat: chu_de/%s bo %d cau (dai qua %d ky tu / co @ / link): %s", f, len(bad1 + bad2), MAX_LEN,
                        (bad1 + bad2)[:3])
        ps = pairs(d.get("hoi_dap"))
        raw = [x for p in d.get("hoi_dap") or [] if isinstance(p, dict) for x in [p.get("hoi"), *(p.get("dap") or [])]]
        if warn and (bad3 := clean(raw)[1]):
            log.warning("Cau chat: chu_de/%s bo %d cau (dai qua %d ky tu / co @ / link): %s", f, len(bad3), MAX_LEN, bad3[:3])
        a = [p["hoi"] for p in ps] + (a if b else [])
        for p in ps:
            self.styles.update({**(p.get("kieu_dap") or {}), **({p["hoi"]: p["kieu"]} if p.get("kieu") else {})})
        return {"ten": str(d.get("ten") or f[:-5]), "cau_mo": a, "tra_loi": b, "dap": {p["hoi"]: p["dap"] for p in ps},
                "khi": {k: d[k] for k in WHEN if d.get(k)},
                "tu_khoa": [str(w) for w in d.get("tu_khoa") or []]}

    def _load_common(self):
        path = os.path.join(self.dir, "chung.json")
        try:
            sig = _sig(path)
            if sig == self._common_sig:
                return
            self._common_sig, d = sig, _read(path)
            self.common = {k: clean(d.get(k))[0] for k in COMMON}
        except (OSError, ValueError, AttributeError) as e:
            log.warning("Cau chat: chung.json khong doc duoc (%s)", e)

    def _load_tips(self):
        path = os.path.join(self.dir, "meo.json")
        try:
            if not os.path.exists(path):
                self.tips = []
            elif (sig := _sig(path)) != self._tips_sig:
                self._tips_sig = sig
                rows = [x if isinstance(x, list) else [x] for g in _read(path)["nhom"] for x in g["cau"]]
                ok, bad = clean([t for r in rows for t in r])
                ok = set(ok)
                self.tips = [r for r in rows if all(t in ok for t in r)]
                self.tip_group = {(x[0] if isinstance(x, list) else x): str(g.get("ten") or "") for g in _read(path)["nhom"] for x in g["cau"]}
                if bad:
                    log.warning("Cau chat: meo.json bo %d cau: %s", len(bad), bad[:3])
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("Cau chat: meo.json khong doc duoc (%s)", e)

    def _load_follow(self):
        path = os.path.join(self.dir, "noi_tiep.json")
        try:
            if not os.path.exists(path):
                self.follow, self.quiet = [], []
            elif (sig := _sig(path)) != self._follow_sig:
                self._follow_sig, d = sig, _read(path)
                self.quiet = [str(w) for w in d.get("im_lang") or []]
                rows = []
                for g in d["nhom"]:
                    vi, bad1 = clean(g.get("vi"))
                    en, bad2 = clean(g.get("en"))
                    if bad1 + bad2:
                        log.warning("Cau chat: noi_tiep.json bo %d cau: %s", len(bad1 + bad2), (bad1 + bad2)[:3])
                    rows.append({"tu_khoa": [str(w) for w in g["tu_khoa"]], "vi": vi, "en": en,
                                 "meo": bool(g.get("meo")), "noi_that": bool(g.get("noi_that"))})
                self.follow = rows
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            log.warning("Cau chat: noi_tiep.json khong doc duoc (%s)", e)

    def _load_people(self):
        path = os.path.join(self.dir, "tinh_cach.json")
        try:
            if not os.path.exists(path):
                self.people = {}
            elif (sig := _sig(path)) != self._people_sig:
                self._people_sig, out = sig, {}
                for p in _read(path)["tai_khoan"]:
                    ok, bad = clean(p.get("cau"))
                    if bad:
                        log.warning("Cau chat: tinh_cach.json (#%s) bo %d cau: %s", p.get("so"), len(bad), bad[:3])
                    out[int(p["so"])] = {"ten": str(p.get("ten") or ""), "tinh": str(p.get("tinh") or ""), "cau": ok,
                                         "dap": {k: clean((p.get("dap") or {}).get(k))[0] for k in ("vi", "en")},
                                         "que": str(p.get("que") or ""), "tieng": "en" if p.get("tieng") == "en" else "vi",
                                         "chu_de": [str(t) for t in p.get("chu_de") or []], "meo": [str(t) for t in p.get("meo") or []],
                                         "ti_le_meo": float(p.get("ti_le_meo") or 0), "thich_so": bool(p.get("thich_so")),
                                         "phong_cach": {str(k): float(v) for k, v in (p.get("phong_cach") or {}).items()},
                                         "noi_nhieu": float(p.get("noi_nhieu", 1)), "cam_chu_de": [str(t) for t in p.get("cam_chu_de") or []]}
                self.people = out
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            log.warning("Cau chat: tinh_cach.json khong doc duoc (%s)", e)

    def _load_relations(self):
        path = os.path.join(self.dir, "quan_he.json")
        try:
            if not os.path.exists(path):
                self.relations = {}
            elif (sig := _sig(path)) != self._rel_sig:
                self._rel_sig, d, out = sig, _read(path), {}
                for r in d["cap"]:
                    power = float(r.get("do_manh", 1))
                    out[int(r["tu"]), int(r["toi"])] = {k: 1 + (float(v) - 1) * power for k, v in d["loai"][r["loai"]].items()}
                self.relations = out
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            log.warning("Cau chat: quan_he.json khong doc duoc (%s)", e)

    def topic_of(self, line):
        """Ten file (bo .json) cua chu de co cau nay trong cac chu de da mo; khong co -> None."""
        return next((f[:-5] for f, t in self._topics.items() if line in t["cau_mo"] or any(line in a for a in t["dap"].values())), None)

    def reaction(self, body, lang):
        """`body` la cau rieng cua mot tinh cach -> cac cau dap cho nguoi do bang tieng `lang`; khong nhan ra -> []."""
        k = key(body)
        score, who = max(((SequenceMatcher(None, key(t), k).ratio(), i) for i, p in self.people.items() for t in p["cau"]), default=(0, None))
        return self.people[who]["dap"][lang] if score >= 0.8 else []

    def related(self, body, used=(), lang=None):
        """Cac cau noi tiep tin `body` (khong ai tag): nhom co tu khoa khop nhat + meo chung nhieu tu khoa nhat, bang tieng
        `lang` cua tai khoan (None = tieng nguoi noi). Khong co tu khoa nao / tin thuoc im_lang -> []."""
        vi = lang_vi(body) if lang is None else lang == "vi"
        if any(has_word(w, body) for w in self.quiet):
            return []
        hits = [(sum(map(len, ws)), g, ws) for g in self.follow if (ws := [w for w in g["tu_khoa"] if has_word(w, body)])]
        if not hits:
            return []
        if any(g["noi_that"] for _, g, _ in hits):          # hoi co phai bot: luon noi that
            said = self.common["tra_loi_nguoi_choi"]
            return [t for t in said if is_vi(t) == vi] or said
        g = max(hits, key=lambda h: h[0])[1]
        out = list(g["vi" if vi else "en"])
        if g["meo"]:
            terms = [w for _, h, ws in hits if h["meo"] for w in ws]
            tips = [(sum(any(has_word(w, t) for t in r) for w in terms), r[0 if vi else -1]) for r in self.tips
                    if not any(repeats(t, body) for t in r)]
            top = max((n for n, _ in tips), default=0)
            out += [t for n, t in tips if n == top and n]
        out = [t for t in out if not g["meo"] or not repeats(t, body)]
        return [t for t in out if t not in used] or out

    def tip(self, used=(), rng=random, groups=("*",), lang="vi"):
        """1 meo thuoc `groups` (phan dau ten nhom; "*" = tat ca). Moi meo la cap [Viet, Anh]; moi tai khoan chi noi mot tieng (chu du an 29/12) nen chi gui ban `lang`."""
        mine = [r for r in self.tips if "*" in groups or self.tip_group.get(r[0], "").startswith(tuple(groups))]
        rows = [r for r in mine if not set(r) & set(used)] or mine
        # 30/12 (chu du an: Maxxx cu nhu lap lai): khong trung cau nhung trung CHU DE (T3 / T4, mo cap 7...) -> xoay vong chu de
        last = {t: i for i, t in enumerate(used)}
        seen = {}
        for r in self.tips:
            seen[self.theme(r)] = max(seen.get(self.theme(r), -1), *(last.get(t, -1) for t in r))
        old = min((seen[self.theme(r)] for r in rows), default=-1)
        rows = [r for r in rows if seen[self.theme(r)] == old]
        return rng.choice(rows)[0 if lang == "vi" else -1] if rows else None

    def theme(self, row):
        """Chu de lon cua meo: phan truoc " - " trong ten nhom ("Sat thuong - tuong" -> "Sat thuong")."""
        return self.tip_group.get(row[0], "").split(" - ")[0]

    def topic(self, f):
        if f not in self._topics:
            self._topics[f] = self._parse(f) or {"cau_mo": [], "tra_loi": [], "dap": {}}
        return self._topics[f]

    # ---- dung
    @property
    def rows(self):
        return self.index.get("chu_de") or []

    def candidates(self, body):
        """Chu de hop voi cau `body` theo tu khoa trong index, hop nhat truoc (chua mo file nao)."""
        ws = words(body)
        df = Counter(w for r in self.rows for w in r["tu_khoa"] if w in ws)
        score = {r["file"]: sum(1 / df[w] for w in ws & set(r["tu_khoa"])) for r in self.rows}
        return sorted((f for f in score if score[f] > 0), key=lambda f: -score[f])[:CANDIDATES]

    def _best(self, files, k):
        best, out, ask = 0.0, None, ""
        sm = SequenceMatcher(None, "", k, autojunk=False)
        for f in files:
            for o in self.topic(f)["cau_mo"]:
                sm.set_seq1(key(o))
                if sm.real_quick_ratio() > best and sm.quick_ratio() > best and (r := sm.ratio()) > best:
                    best, out, ask = r, f, o
        return best, out, ask

    def answers(self, body, need=NEED):
        """Cac cau tra loi hop voi cau hoi gan giong (>= `need`) `body` nhat trong kho; khong nhan ra -> []."""
        k, first = key(body), self.candidates(body)
        hit = self._best(first, k)
        if hit[0] < SURE:               # chua chac (OCR hong / nhieu chu de cung tu) -> xem not cac chu de con lai
            hit = max(hit, self._best([r["file"] for r in self.rows if r["file"] not in first], k), key=lambda t: t[0])
        if not hit[1] or hit[0] < need:
            return []
        t = self.topic(hit[1])
        return t["dap"].get(hit[2]) or fitting(hit[2], t["tra_loi"])

    def question(self, used=(), rng=random, now=None, topics=None, lang=None):
        """1 cau mo ngau nhien: boc chu de hop gio tu index (chu de nao cung deu co hoi) roi chi mo file do. topics: chi cac chu de nay;
        lang: chi cau tieng do."""
        rows = [r for r in self.rows if in_time(r, now) and (topics is None or r["file"][:-5] in topics)]
        rng.shuffle(rows := list(rows))
        for r in rows:
            lines = speak(self.topic(r["file"])["cau_mo"], lang)
            if lines := [t for t in lines if self.styles.get(t) not in chat_pick.SHARP]:     # mo chuyen khong ca khia
                return rng.choice([o for o in lines if o not in used] or lines)
        return None


_main = Store(DIR, INBOX)


def load():
    return _main.refresh()
