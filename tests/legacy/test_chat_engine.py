"""30/12 (chu du an): chat nhieu nhan vat - dung ten, khong ca khia nguoi that, quan he, gioi han nhip, chi chuyen
trong game."""
import calendar
import random

from aowbot.domain import chat_pick
from bot import chat_lines
from bot.modules import chat
from tests.legacy.test_chat_hello import Ctx, _mates, _screens

LN = chat_lines.Store(chat_lines.DIR).refresh()
NOW = calendar.timegm((2026, 12, 30, 15, 0, 0))
MATES = [f"MF{i:03d}" for i in range(1, 11)]


def test_similar_account_names_are_not_confused():
    """Log 30/12: "MF001 oi" khi dang dap MF006."""
    for i, name in enumerate(MATES):
        assert chat.who_among(name, MATES) == i
    assert chat.who_among("MEF005", MATES) == 4 and chat.who_among("MF012", MATES) is None
    assert chat.who_among("CHUOI", MATES) is None


def test_real_player_never_gets_teasing():
    styles = {"a": "ca_khia", "b": "canh_tranh", "c": "ho_tro"}
    for i in range(50):
        heavy = {"ca_khia": 9}
        got = chat_pick.choose("abc", random.Random(i), styles, prefs=heavy, relation=heavy, player=True)
        assert got == "c"
    assert chat_pick.choose("ab", random.Random(1), styles, player=True) is None


def test_persona_and_relation_change_the_mix():
    pool, styles = ["t", "h"], {"t": "ca_khia", "h": "ho_tro"}

    def teased(prefs, rel=None):
        rng = random.Random(1)
        return sum(chat_pick.choose(pool, rng, styles, prefs=prefs, relation=rel) == "t" for _ in range(1000))
    assert teased({"ca_khia": 4}) > 700
    assert teased({"ho_tro": 4}) < 300
    assert teased({}, {"ca_khia": 5}) > teased({}) and teased({"ca_khia": 4}, {"ca_khia": 0}) == 0


def test_limits():
    lim = chat.LIMITS
    mine = [{"t": NOW - 60, "to": 3, "text": "x"}]
    blocked, full = chat_pick.bot_reply_blocked, chat_pick.day_full
    assert blocked(mine, 3, 1, NOW, lim) and not blocked(mine, 4, 3, NOW, lim)
    assert blocked(mine, 4, 4, NOW, lim) and not blocked(mine, 3, 1, NOW + 4 * 3600, lim)
    assert full(mine * 20, [], NOW, lim) and full([], mine * 150, NOW, lim)
    assert not full(mine * 19, mine * 149, NOW, lim) and not full(mine * 20, [], NOW + 90000, lim)
    assert chat_pick.depth_of([{"k": "abcdefgh", "depth": 3}], "abcdefgx") == 3
    assert chat_pick.near_used("lendcap7", ["lendcap7"]) and not chat_pick.near_used("lendcap7", ["lendcap8"])


def test_blocked_mate_is_skipped_player_is_not():
    msgs = [("CHUOI", "cài đặt t3 70k", "1430"), ("MF005", "Happy new year", "1450")]
    got = chat.follow_up(msgs[1:], [], ["MF005"], [], NOW, rng=random.Random(1), store=LN, allow=lambda n, b: False)
    assert got is None
    got = chat.follow_up(msgs, [], ["MF005"], [], NOW, rng=random.Random(1), store=LN, allow=lambda n, b: False)
    assert got[0] == "CHUOI"


def test_shipped_data_is_clean_and_about_the_game():
    assert chat_lines.check() == []
    assert not {r["file"][:-5] for r in LN.rows} & {"am-nhac", "ca-phe", "phim-anh", "thoi-tiet", "do-an"}
    lines = [t for r in LN.rows for q, a in LN.topic(r["file"])["dap"].items() for t in (q, *a)]
    assert 0.4 < sum(map(chat_lines.is_vi, lines)) / len(lines) < 0.6
    assert LN.relations[3, 0]["ca_khia"] > 1


def test_openers_never_tease():
    rng = random.Random(2)
    for _ in range(300):
        q = LN.question((), rng)
        assert LN.styles.get(q) not in chat_pick.SHARP


def test_hello_keeps_an_alliance_log_and_stops_at_daily_cap(monkeypatch):
    monkeypatch.setattr(chat, "matches", lambda got, text: got == "x")
    monkeypatch.setattr(chat.screens, "same", lambda a, b, th: True)
    monkeypatch.setattr(chat, "messages", lambda img: [])
    _screens(monkeypatch, ["x", ""] * 2, direct=True)
    c = Ctx(every=0)
    c.cfg["chat"].update({"hello_text": "", "daily_max": 1})
    _mates(c)
    assert chat.hello(c) and c.facts["chat_log"][0]["text"] == c.typed[0]
    assert not chat.hello(c) and len(c.typed) == 1
