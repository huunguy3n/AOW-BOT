"""29/12 (chu du an): khong ai tag thi noi tiep cau gan nhat, dung chu de (truoc day gui meo / cau chao ngau nhien, lac de)."""
import calendar
import random

import pytest

from bot import chat_lines
from bot.modules import chat

LN = chat_lines.Store(chat_lines.DIR).refresh()
NOW = calendar.timegm((2026, 12, 29, 15, 0, 0))


def _go(msgs, answered=(), mates=(), used=()):
    return chat.follow_up(msgs, list(answered), list(mates), list(used), NOW, rng=random.Random(1), store=LN)


@pytest.mark.parametrize("body,terms", [
    ("cài đặt t3 70k", ("t3", "loại", "sức chứa")), ("cai dat t3 70k", ("t3", "loại", "sức chứa")),
    ("hợp kim = kim loại x20", ("hợp kim", "kim loại", "tải trọng")),
    ("Remember bubble up at 0utc", ("shield",)), ("Happy new year", ("new year",)),
    ("merry christmas to you and your family Ø", ("christmas",))])
def test_every_possible_reply_is_on_topic(body, terms):
    pool = LN.related(body)
    assert pool and all(any(t in p.lower() for t in terms) for p in pool), pool


def test_same_language_as_speaker():
    assert all(not chat_lines.is_vi(t) for t in LN.related("how many T3 for alloy?"))
    assert not {t for t in LN.related("t3 bao nhieu la du")} & {r[1] for r in LN.tips}


def test_silent_when_unsure_and_honest_about_bot():
    assert not LN.related("asdf qwer") and not LN.related("cứu với, bị đánh t10") and not LN.related("Cho a xin huấn luyện quân đội")
    assert set(LN.related("bạn là bot à")) <= set(LN.common["tra_loi_nguoi_choi"])


def test_player_first_then_newest():
    msgs = [("CHUOI", "cài đặt t3 70k", "1430"), ("MF005", "Happy new year", "1450")]
    assert _go(msgs, mates=["MF005"])[0] == "CHUOI" and _go(msgs)[0] == "MF005"


def test_skips_old_tagged_answered_and_cut_messages():
    m = ("CHUOI", "cài đặt t3 70k", "1430")
    assert _go([m])
    assert not _go([(*m[:2], "1000")]) and not _go([(*m[:2], "")])
    assert not _go([(m[0], "@MF009 t3 bao nhiêu?", m[2])])
    assert not _go([m], answered=[[chat.key(m[0]), chat.key(m[1]), m[2]]])


def test_mate_question_is_answered_without_a_tag():
    q = "xe của mình nên thuê hộ vệ không?"
    got = _go([("MF005", q, "1450")], mates=["MF005"])
    assert got[3] in LN.answers(q) and "@" not in got[3]


def test_own_lines_get_a_reaction_in_my_language():
    for n, p in LN.people.items():
        if n == 1:              # Maxxx: khong co ban cung lien minh
            continue
        for lang in ("vi", "en"):
            assert p["dap"][lang] == chat_lines.speak(p["dap"][lang], lang) and len(p["dap"][lang]) >= 3, n
            assert all(LN.reaction(t, lang) == p["dap"][lang] for t in p["cau"]), n
            assert not [t for t in p["dap"][lang] if LN.reaction(t, lang)], n        # cau dap khong keo theo cau dap nua
    got = _go([("MF002", LN.people[2]["cau"][0], "1450")], mates=["MF002"])
    assert got[3] in LN.people[2]["dap"]["vi"]


def test_calls_name_without_tag():
    assert chat.call("MF002", "Nghe mà đói") == "MF002 ơi, nghe mà đói" and chat.call("VI8", "Well said") == "VI8, Well said"


def test_most_messages_are_replies_in_a_busy_alliance():
    """Gia lap 10 tai khoan S32 ghe lan luot: khoang mot nua so tin phai la dap loi nhau."""
    ids, msgs, done, used, n = [0, 2, 3, 4, 5, 6, 7, 8, 9, 10], [], [], {}, 0
    rng = random.Random(5)
    for k in range(200):
        i, now = ids[k % 10] if k // 10 % 2 else rng.choice(ids), NOW + k * 360
        me, u = LN.people[i], used.setdefault(i, [])
        mates = [LN.people[j]["ten"] for j in ids if j != i]
        seen = [m for m in msgs[-6:] if m[0] != me["ten"]]
        got = chat.follow_up(seen, done, mates, u, now, rng=rng, store=LN, me=me)
        text = got[3] if got else chat.opener(mates, u, rng, LN, who=me)
        if got:
            n += 1
            done.append([chat.key(got[0]), chat.key(got[1]), got[2]])
        u.append(text)
        msgs.append((me["ten"], text, chat.time.strftime("%H%M", chat.time.gmtime(now))))
    assert n >= 80, n


def test_mates_do_not_echo_each_other_forever():
    m = [("MF005", "Happy new year", "1450")]
    n = sum(chat.follow_up(m, [], ["MF005"], [], NOW, rng=random.Random(i), store=LN) is not None for i in range(200))
    assert 50 < n < 110


def test_age_over_midnight():
    t = calendar.timegm((2026, 12, 29, 0, 10, 0))
    assert chat.age_min("2350", t) == 20 and chat.age_min("0011", t) == -1 and chat.age_min("9999", t) is None


def test_shipped_file_has_no_bad_lines():
    d = chat_lines._read(chat_lines.DIR + "/noi_tiep.json")
    for g in d["nhom"]:
        assert g.get("noi_that") or (g["vi"] and g["en"]), g["ten"]
        assert not chat_lines.clean(g.get("vi"))[1] and not chat_lines.clean(g.get("en"))[1], g["ten"]


@pytest.mark.parametrize("body", ["mai thứ mấy nhỉ", "anh em công thành lúc mấy giờ", "đếm cừu mãi không ngủ được", "bớt nói lại đi",
                                  "điều gì khiến bạn vui", "xây tường đi"])
def test_same_letters_other_meaning(body):
    assert not LN.related(body)


def test_does_not_parrot():
    assert not [t for t in LN.related("hợp kim = kim loại x20") if chat_lines.repeats(t, "hợp kim = kim loại x20")]
    assert "Lên nhà chính cấp 19 là có 3 quân đoàn" not in LN.related("Mẹo: từ nhà chính cấp 19 có 3 quân đoàn, thêm 50% số đội")


def test_hello_answers_latest_message_and_only_one_account_does(monkeypatch):
    from tests.legacy.test_chat_hello import Ctx, _mates, _screens
    msg = ("CHUOI", "cài đặt t3 70k", chat.time.strftime("%H%M", chat.time.gmtime()))
    monkeypatch.setattr(chat, "messages", lambda img: [msg])
    monkeypatch.setattr(chat, "matches", lambda got, text: got == "x")
    monkeypatch.setattr(chat.screens, "same", lambda a, b, th: True)
    _screens(monkeypatch, ["x", ""] * 2, direct=True)
    c = Ctx(every=0)
    _mates(c)
    assert chat.hello(c) and c.typed[0] in LN.related(msg[1])
    assert c.facts["chat_answered"][-1][0] == chat.key("CHUOI")
    base, done = c.mem.fact, c.facts.pop("chat_answered")           # ban cung lien minh (#0) da tra loi tin nay
    c.mem.fact = lambda i, k: done if (i, k) == (0, "chat_answered") else base(i, k)
    assert chat.hello(c) and c.typed[1] not in LN.related(msg[1])
