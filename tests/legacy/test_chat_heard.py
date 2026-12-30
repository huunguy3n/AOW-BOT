"""29/12: luu tin nguoi choi that de soan cau dap - bo ten, bo tin cua bot, khong lap."""
from bot import chat_heard as H
from bot import chat_lines

BOTS = ["MF002", "VI8", "krir9s"]


def test_saves_players_only_without_names(tmp_path):
    p = str(tmp_path / "h.jsonl")
    msgs = [("CHUOI", "cài đặt t3 70k", "1430"), ("MF002", "Vào điểm danh cái đã", "1431"), ("VI18", "bot nói", "1432"),
            ("Bg", "@CHUOI ok chuoi, @MF002: nhớ nhé", "1433"), ("Bg", "bị cắt nga", ""), ("Bg", "® —", "1434")]
    assert H.save(msgs, BOTS, 32, p) == 2
    rows = H.load(p)
    assert [r["cau"] for r in rows] == ["cài đặt t3 70k", "@… ok …, @…: nhớ nhé"]
    assert "CHUOI" not in (tmp_path / "h.jsonl").read_text(encoding="utf-8")


def test_same_message_once_even_with_ocr_noise(tmp_path):
    p = str(tmp_path / "h.jsonl")
    assert H.save([("A1b", "chơi vui thôi đừng ham hố quá", "1036")], [], 1, p) == 1
    assert H.save([("A1b", "chơi vui thôi đừng ham hô quá", "1036")], [], 1, p) == 0
    assert H.save([("A1b", "chơi vui thôi đừng ham hố quá", "1200")], [], 1, p) == 1


def test_summary_and_broken_line(tmp_path):
    p = tmp_path / "h.jsonl"
    H.save([("A1b", "Happy new year", "1036"), ("A1b", "tối nay ăn gì", "1037"), ("Zed", "tối nay ăn gì", "1100")], [], 1, str(p))
    p.write_text(p.read_text(encoding="utf-8") + "{hong\n", encoding="utf-8")
    every, unknown = H.summary(H.load(str(p)), chat_lines.Store(chat_lines.DIR).refresh())
    assert every[0] == ("tối nay ăn gì", 2) and unknown == [("tối nay ăn gì", 2)]
