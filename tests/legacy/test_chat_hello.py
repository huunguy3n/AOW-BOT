"""29/12 (chu du an): loi chao / tro chuyen kenh Lien minh - chi gui dung kenh, dung cau, doc lai o nhap truoc khi bam Gui."""
import os
import random
import types

import cv2
import numpy as np
import pytest

from bot import chat_lines, ocr
from bot.modules import chat

FIX = os.path.join(os.path.dirname(__file__), "..", "fixtures")
TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
HI = "AOWBot xin chào"
LN = chat_lines.Store(chat_lines.DIR).refresh()
TRUCK = LN.answers("hôm nay cướp xe chưa?")
BUILDER = LN.answers("Thợ xây đang làm gì đó?")


def _img(name):
    img = cv2.imread(os.path.join(FIX, name))
    if img is None or not os.path.exists(TESS):
        pytest.skip("thieu anh fixture / Tesseract")
    ocr.init(TESS)
    out = np.zeros((960, 540, 3), np.uint8)
    out[:img.shape[0], :min(540, img.shape[1])] = img[:960, :540]
    return out


def test_white_input_bar():
    bar = _img("chat_input_bar.png")
    assert chat.input_bar(bar) and not chat.input_bar(_img("chat_alliance.png"))
    assert chat.matches(chat.bar_text(bar), "@VI8 any tips for getting more alloy?")
    assert ("Remember bubble up at 0utc" in [m[1] for m in chat.messages(bar)])


def test_real_screens():
    lst, ally = _img("chat_list_i0.png"), _img("chat_alliance.png")
    assert abs(chat.alliance_row(lst) - 213) < 8 and chat.send_button(lst) is None
    b = chat.send_button(ally)
    assert b and abs(b.x - 491) < 6 and abs(b.y - 920) < 6 and chat.alliance_row(ally) is None
    assert not chat.matches(chat.typed(ally, b), "aowbot xin chao")         # chi co chu mo "Tin tuc"


def test_reads_typed_greeting():
    from PIL import Image, ImageDraw, ImageFont
    img = _img("chat_alliance.png")
    img[892:948, 78:444] = (24, 17, 16)
    pil = Image.fromarray(img)
    ImageDraw.Draw(pil).text((82, 906), HI, font=ImageFont.truetype("C:/Windows/Fonts/times.ttf", 22), fill=(230, 230, 230))
    img = np.array(pil)
    assert chat.matches(chat.typed(img, chat.send_button(img)), HI)


@pytest.mark.parametrize("t,ok", [("aowbot xin chao", True), ("tin tuc", False), ("", False), ("aowbot", False)])
def test_matches(t, ok):
    assert chat.matches(t, HI) is ok


@pytest.mark.parametrize("t,ok", [("lien minh", True), ("tro ly lien minh", False), ("server", False), ("phong chat", False)])
def test_only_alliance(t, ok):
    assert chat.is_alliance(t) is ok


class Ctx:
    def __init__(self, every=24, hello=True):
        self.cfg = {"chat": {"hello": hello, "hello_text": HI, "hello_every_h": every}, "ldplayer": {"ldconsole": "x"}}
        self.facts, self.taps, self.typed, self.deleted = {}, [], [], 0
        self.mem = types.SimpleNamespace(fact=lambda i, k: self.facts.get(k), set_fact=lambda i, k, v: self.facts.update({k: v}),
                                         insts_with=lambda k: [])
        self.dev = types.SimpleNamespace(idx=3, type_text=lambda exe, s: self.typed.append(s), delete_chars=self._del,
                                         swipe=lambda *a: None)

    def _del(self, n):
        self.deleted += n

    def tap(self, x, y, wait=0):
        self.taps.append((x, y))

    def shot(self):
        return np.zeros((960, 540, 3), np.uint8)

    def ensure_city(self):
        pass

    def back_out(self, n):
        pass

    def save_debug(self, tag):
        pass


BTN = types.SimpleNamespace(x=491, y=920, w=74, h=45)


def _screens(monkeypatch, texts, direct=False, alliance=True):
    """direct: icon chat mo thang kenh; alliance=False: cham dong ma khong vao duoc kenh."""
    state = {"n": 0}

    def button(img):
        state["n"] += 1
        return BTN if alliance and (direct or state["n"] > 1) else None
    monkeypatch.setattr(chat.time, "sleep", lambda s: None)
    monkeypatch.setattr(chat, "send_button", button)
    monkeypatch.setattr(chat, "alliance_row", lambda img: 213)
    monkeypatch.setattr(chat, "typed", lambda img, b: texts.pop(0))


def test_sends_once_then_waits(monkeypatch):
    _screens(monkeypatch, ["aowbot xin chao", ""])
    c = Ctx()
    assert chat.hello(c) and c.typed == [HI]
    assert c.taps == [chat.ICON, (300, 213), (240, 920), (491, 920)]
    n = len(c.taps)
    assert not chat.hello(c) and len(c.taps) == n


def test_no_hello_text_picks_a_random_greeting(monkeypatch):
    monkeypatch.setattr(chat, "matches", lambda got, text: got == "x")
    _screens(monkeypatch, ["x", ""])
    c = Ctx()
    c.cfg["chat"]["hello_text"] = ""
    assert chat.hello(c) and c.typed[0] in LN.people[3]["cau"]


def test_lines_do_not_sound_like_a_bot():
    lines = [t for r in LN.tips for t in r] + LN.common["chao_chung"]
    assert not [t for t in lines if t.startswith(("Mẹo:", "Tip:")) or "aowbot" in t.lower()]


def test_once_per_visit(monkeypatch):
    _screens(monkeypatch, ["aowbot xin chao", ""] * 2, direct=True)
    c = Ctx(every=0)
    c.visit = 7
    assert chat.hello(c) and not chat.hello(c) and len(c.typed) == 1
    c.visit = 8
    assert chat.hello(c) and len(c.typed) == 2


def test_wrong_text_is_not_sent(monkeypatch):
    _screens(monkeypatch, ["tin tuc"] * chat.READS)
    c = Ctx()
    assert not chat.hello(c) and (491, 920) not in c.taps and c.deleted >= len(HI)


def test_waits_for_android_toast_over_the_text(monkeypatch):
    _screens(monkeypatch, ["len 140%, superuser granted to shell"] * 3 + ["aowbot xin chao", ""])      # #1 17:51 29/12
    c = Ctx()
    assert chat.hello(c) and (491, 920) in c.taps and not c.deleted


def test_not_alliance_types_nothing(monkeypatch):
    _screens(monkeypatch, [], alliance=False)
    c = Ctx()
    assert not chat.hello(c) and not c.typed


def test_off(monkeypatch):
    c = Ctx(hello=False)
    assert not chat.hello(c) and not c.taps


@pytest.mark.parametrize("body,rest", [("@MF002 hôm nay thời tiết đẹp", "hôm nay thời tiết đẹp"), ("@MFO02 ăn cơm chưa?", "ăn cơm chưa?"),
                                       ("@ MF002: hi", ": hi"), ("@MF0021 hi", None), ("@MF001 hi", None), ("MF002 hi", None)])
def test_tag(body, rest):
    assert chat.tag_of(body, "MF002") == rest


def test_reply_follows_topic_and_is_open_with_players():
    rng = random.Random(1)
    assert chat.reply_for("hom nay cuop xe chua", True, rng) in TRUCK
    assert chat.reply_for("xyz 123 abc", True, rng) in LN.common["tra_loi_chung"]
    said = LN.common["tra_loi_nguoi_choi"]                                 # nguoi choi that: noi that la may dang tu chay
    assert said and all(any(w in t.lower() for w in ("tự ch", "autopilot", "on auto")) for t in said)
    assert chat.reply_for("hôm nay cướp xe chưa?", False, rng) in said


def test_never_tags_anyone():
    rng = random.Random(3)
    for who in (None, *LN.people.values()):
        used = []
        for _ in range(60):
            used.append(chat.opener(["A", "B"], used, rng, LN, who=who))
        assert not [t for t in used if "@" in t]


def test_each_account_has_its_own_voice():
    assert set(LN.people) == set(range(18))
    raw = chat_lines._read(chat_lines.DIR + "/tinh_cach.json")["tai_khoan"]
    files, groups, seen = {r["file"][:-5] for r in LN.rows}, set(LN.tip_group.values()), {}
    for d in raw:
        p = LN.people[d["so"]]
        assert p["tinh"] and p["cau"] == d["cau"] and set(p["chu_de"]) <= files         # khong cau nao bi bo
        assert all(m == "*" or any(g.startswith(m) for g in groups) for m in p["meo"])
        for t in p["cau"]:
            assert seen.setdefault(t, d["so"]) == d["so"], t
    alone = [chat.opener([], [], random.Random(i), LN, who=LN.people[2]) for i in range(20)]
    assert set(alone) <= set(LN.people[2]["cau"])               # khong co ban de dap -> khong hoi


def test_maxxx_loves_math():
    me, used = LN.people[1], []
    assert me["ten"] == "Maxxx" and any(g.startswith("Sát thương") for g in LN.tip_group.values())
    for i in range(100):
        used.append(chat.opener([], used, random.Random(i), LN, main=True, who=me))
    tips = {r[0] for r in LN.tips}
    assert len(set(used)) == 100 and 30 < len(tips & set(used)) < 70 and set(used) <= tips | set(me["cau"])
    pool = LN.related("hợp kim với kim loại cái nào lời")
    assert all(any(c.isdigit() for c in t) for t in chat.flavour(pool, me)) and chat.flavour(["a"], me) == ["a"]


def test_oldest_line_when_all_used():
    assert chat.fresh_line(["a", "b"], ["a", "b", "a"]) == "b" and chat.fresh_line([], []) is None


def _mates(c):
    prof = {3: "MF002", 0: "MF001", 5: "Other"}
    ally = {3: "LSS", 0: "LSS", 5: "LSB"}
    c.mem.insts_with = lambda k: [0, 3, 5]
    c.mem.fact = lambda i, k: ({"name": prof[i], "server": 32, "ally": ally[i]} if k == "profile" else c.facts.get(k))


def test_answers_tag_once(monkeypatch):
    monkeypatch.setattr(chat, "messages", lambda img: [("MF001", "@MF002 Thợ xây đang làm gì đó?", "1200")])
    monkeypatch.setattr(chat, "matches", lambda got, text: got == "x")
    monkeypatch.setattr(chat.screens, "same", lambda a, b, th: True)
    _screens(monkeypatch, ["x", ""] * 2, direct=True)
    c = Ctx(every=0)
    _mates(c)
    assert chat.friends(c) == ["MF001"]
    assert chat.hello(c) and c.typed[0] in BUILDER
    assert chat.hello(c) and c.typed[1] not in BUILDER      # da tra loi -> mo chuyen khac


def test_one_account_one_language():
    vi = chat_lines.is_vi
    qs = [q for r in LN.rows for q in LN.topic(r["file"])["cau_mo"]][::9] + ["bạn là bot à", "are you a bot", "how many T3 for alloy?", "xyz"]
    for n, who in LN.people.items():
        assert who["que"] and all(vi(t) == (who["tieng"] == "vi") for t in who["cau"]), n
        used, rng = [], random.Random(n)
        for _ in range(60):
            used.append(chat.opener(["A"], used, rng, LN, who=who))
        said = used + [chat.reply_for(q, own, rng, LN, who) for q in qs for own in (True, False)]
        for q in qs:
            for mates in ([], ["A"]):
                got = chat.follow_up([("A", q, "1200")], [], mates, [], 12 * 3600, rng=rng, store=LN, me=who)
                said += [got[3]] if got else []
        assert not [t for t in said if vi(t) != (who["tieng"] == "vi")], n
    assert LN.people[1]["tieng"] == "vi" and {p["tieng"] for p in LN.people.values()} == {"vi", "en"}


def test_tips_are_not_repeated():
    used = []
    for i in range(100):
        used.append(chat.opener([], used, random.Random(i), LN, main=True))
    assert all(len(r) == 2 for r in LN.tips) and len(set(used)) == 100 and set(used) <= {r[0] for r in LN.tips}


def test_answers_other_language_in_my_own():
    """Chu du an 29/12: nguoi khac noi tieng Anh thi Maxxx dap tieng Viet (va nguoc lai)."""
    for r in LN.rows:
        asked_by = {p["tieng"] for p in LN.people.values() if r["file"][:-5] in p["chu_de"]}
        for q, a in LN.topic(r["file"])["dap"].items():
            if ("vi" if chat_lines.is_vi(q) else "en") in asked_by:
                assert chat_lines.speak(a, "vi") and chat_lines.speak(a, "en"), q
    got = chat.follow_up([("Rick", "how do i increase damage?", "1200")], [], [], [], 12 * 3600, rng=random.Random(1), store=LN,
                         me=LN.people[1])
    assert chat_lines.is_vi(got[3])


def test_tips_rotate_themes():
    """30/12: Maxxx khong trung cau ma trung chu de -> 2 meo lien nhau khac chu de, moi chu de deu toi luot."""
    st, rng, used, themes = chat.chat_lines.Store().refresh(), random.Random(3), [], []
    total = {st.theme(r) for r in st.tips}
    row = {t: r for r in st.tips for t in r}
    for _ in range(len(total) * 2):
        used.append(st.tip(used, rng))
        themes.append(st.theme(row[used[-1]]))
    assert set(themes[:len(total)]) == total and len(set(used)) == len(used)
    assert all(a != b for a, b in zip(themes, themes[1:], strict=False))
