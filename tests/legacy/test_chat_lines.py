"""29/12 (chu du an): cau chat tach moi chu de 1 file + index; Haiku sinh ~5000 cau vao chat_lines.json."""
import json
import os
import random
import time
from datetime import datetime

from bot import chat_lines as C


def _big(path, topics=50, each=50):
    """50 chu de x (50 cau mo + 50 cau dap) = 5000 cau."""
    d = {"chao_chung": ["hi all"], "tra_loi_chung": ["uh"], "tra_loi_nguoi_choi": ["bot day"],
         "chu_de": [{"ten": f"Chủ đề {t}", "cau_mo": [f"món lạ{t:02d} số {i} thế nào" for i in range(each)],
                     "tra_loi": [f"đáp {t} câu {i}" for i in range(each)]} for t in range(topics)]}
    path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.utime(path, (1000, 1000))


def test_inbox_split_index_and_lookup(tmp_path):
    src, d = tmp_path / "in.json", tmp_path / "chat"
    _big(src)
    s = C.Store(str(d), str(src)).refresh()
    assert len(os.listdir(d / "chu_de")) == 50 and s.index["so_cau"] == 5000
    fresh = C.Store(str(d), str(src)).refresh()
    assert not fresh._topics                                        # chi doc index, chua mo file chu de nao
    t0 = time.time()
    got = fresh.answers("mon la37 so 12 the nao")
    assert got and set(got) <= set(s.topic("chu-de-37.json")["tra_loi"])
    assert len(fresh._topics) <= C.CANDIDATES and time.time() - t0 < 2
    assert fresh.answers("zzz") == []


def test_import_again_keeps_user_edits_and_adds_only_new(tmp_path):
    src, d = tmp_path / "in.json", tmp_path / "chat"
    _big(src, 2, 3)
    C.import_file(str(src), str(d))
    p = d / "chu_de" / "chu-de-0.json"
    t = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps({**t, "tra_loi": [*t["tra_loi"], "cau tu them"]}), encoding="utf-8")
    assert C.import_file(str(src), str(d))[1] == 0
    assert "cau tu them" in json.loads(p.read_text(encoding="utf-8"))["tra_loi"]


def test_edit_topic_file_is_picked_up_and_broken_file_is_skipped(tmp_path):
    src, d = tmp_path / "in.json", tmp_path / "chat"
    _big(src, 3, 2)
    s = C.Store(str(d), str(src)).refresh()
    (d / "chu_de" / "bong-da.json").write_text(
        '{"ten": "Bóng đá", "tu_khoa": ["world cup"], "cau_mo": ["tối nay xem đá bóng không?"], "tra_loi": ["Có chứ", "@x", "%s"]}'
        % ("d" * 61), encoding="utf-8")
    assert s.refresh().answers("toi nay xem da bong khong") == ["Có chứ"]
    assert s.candidates("world cup") == ["bong-da.json"]
    (d / "chu_de" / "bong-da.json").write_text('{"ten": "hong",]', encoding="utf-8")
    assert len(s.refresh().rows) == 3


def test_half_written_or_broken_inbox_changes_nothing(tmp_path):
    src, d = tmp_path / "in.json", tmp_path / "chat"
    _big(src, 2, 2)
    s = C.Store(str(d), str(src)).refresh()
    _big(src, 9, 2)
    os.utime(src)                                                   # vua ghi: co the con dang ghi
    assert len(s.refresh().rows) == 2
    src.write_text('{"chu_de": [', encoding="utf-8")
    os.utime(src, (2000, 2000))
    assert len(s.refresh().rows) == 2 and s.common["chao_chung"] == ["hi all"]


def test_reply_fits_question():
    rs = ["Bánh mì ốp la, no cả buổi", "Salad thì chán lắm", "Sushi sounds good", "Cooking rice again"]
    assert C.fitting("ăn bánh mì sáng chưa?", rs)[0] == rs[0]
    assert C.fitting("any good sushi place?", rs) == [rs[2]]
    assert C.fitting("hello there", rs) == rs[2:]                   # khong chung tu -> cung ngon ngu
    assert C.fitting("hello", rs[:2]) == rs[:2]


def test_empty_folder(tmp_path):
    s = C.Store(str(tmp_path / "x")).refresh()
    assert s.question() is None and s.answers("hi") == [] and s.common["chao_chung"] == []


def test_pairs_answer_their_own_question_and_time_window(tmp_path):
    (tmp_path / "chu_de").mkdir()
    (tmp_path / "chu_de" / "a.json").write_text(json.dumps({"ten": "A", "gio": [21, 4], "hoi_dap": [
        {"hoi": "đi mỏ về chưa?", "dap": ["Về rồi"]}, {"hoi": "đang gom loại nào thế?", "dap": ["Hợp kim"]},
        {"hoi": "khong co dap", "dap": []}, "rac"]}), encoding="utf-8")
    s = C.Store(str(tmp_path)).refresh()
    assert s.answers("dang gom loai nao the") == ["Hợp kim"] and s.answers("di mo ve chua") == ["Về rồi"]
    assert s.question(now=datetime(2026, 12, 29, 12)) is None and s.question(now=datetime(2026, 12, 29, 23))
    assert C.in_time({"thu": [8]}, datetime(2027, 1, 3)) and not C.in_time({"thu": [8]}, datetime(2027, 1, 2))
    assert C.in_time({"thang": [12]}, datetime(2026, 12, 29)) and not C.in_time({"thang": [1]}, datetime(2026, 12, 29))
    C.import_file(str(tmp_path / "chu_de" / "a.json"), str(tmp_path))      # file 1 chu de, khong co "chu_de" -> khong loi


def test_import_merges_pairs(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps({"chu_de": [{"ten": "A", "hoi_dap": [{"hoi": "q1", "dap": ["x", "y"]}, {"hoi": "q2", "dap": ["z"]}]}]}))
    p = tmp_path / "chat" / "chu_de" / "a.json"
    C._write(str(p), {"ten": "A", "gio": [1, 2], "hoi_dap": [{"hoi": "q1", "dap": ["x"]}]})
    assert C.import_file(str(src), str(tmp_path / "chat"))[1] == 3
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["gio"] == [1, 2] and d["hoi_dap"] == [{"hoi": "q1", "dap": ["x", "y"]}, {"hoi": "q2", "dap": ["z"]}]


def test_shipped_lines():
    s = C.Store(C.DIR).refresh()
    assert s.question(rng=random.Random(1))
    for r in s.rows:
        t = s.topic(r["file"])
        d = C._read(os.path.join(C.DIR, "chu_de", r["file"]))
        assert len(t["dap"]) == len(d["hoi_dap"]), r["file"]        # khong cau nao bi bo
        for q, a in t["dap"].items():
            assert s.answers(q) == a, q
