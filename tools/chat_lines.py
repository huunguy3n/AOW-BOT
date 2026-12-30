"""Kho cau chat (thu muc chat/).
  python tools/chat_lines.py                    danh sach chu de + so cau (tu tach chat_lines.json neu vua doi)
  python tools/chat_lines.py nhap FILE.json     tach 1 file lon vao chat/ (gop, bo cau trung)
  python tools/chat_lines.py tim "cau hoi"      xem cau nay roi vao chu de nao
  python tools/chat_lines.py tinh               tinh cach tung tai khoan + vai cau mau
  python tools/chat_lines.py check              kiem cau trung, sai luat, thieu tieng Viet / Anh, du lieu sai
  python tools/chat_lines.py nghe [N]           tin nguoi choi that bot da nghe: hay gap + chua co cau dap"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
from bot import chat_heard  # noqa: E402
from bot import chat_lines as C  # noqa: E402

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["nhap"]:
        print("Đã tách %d chủ đề, thêm %d câu mới, bỏ %d câu sai luật" % C.import_file(a[1], C.DIR))
    if a[:1] == ["check"]:
        errors = C.check()
        print("\n".join(errors) or "Kho câu sạch")
        sys.exit(1 if errors else 0)
    s = C.load()
    if a[:1] == ["tim"]:
        ten = {r["file"]: r["ten"] for r in s.rows}
        print("Chủ đề theo từ khóa:", ", ".join(ten[f] for f in s.candidates(a[1])) or "-")
        print("Trả lời mẫu:", "; ".join(s.answers(a[1])[:3]) or "không nhận ra, dùng câu chung")
    elif a[:1] == ["tinh"]:
        for i, p in sorted(s.people.items()):
            print(f"#{i} {p['ten']} ({p['que']}, {p['tieng']}): {p['tinh']} ({len(p['cau'])} câu)")
            for t in p["cau"][:3]:
                print("     ", t)
    elif a[:1] == ["nghe"]:
        rows, n = chat_heard.load(), int(a[1]) if len(a) > 1 else 40
        every, unknown = chat_heard.summary(rows, s)
        print(f"Đã nghe {len(rows)} tin của người chơi, {len(every)} câu khác nhau")
        for title, lines in (("CHƯA CÓ CÂU ĐÁP (thêm vào chat/noi_tiep.json)", unknown), ("HAY GẶP", every)):
            print(f"\n{title}")
            for c, k in lines[:n]:
                print(f"{k:4d} lần  {c}")
    else:
        for r in s.rows:
            print(f"{r['so_cau_mo']:5d} mở {r['so_tra_loi']:5d} đáp  {r['ten']}  ({r['file']})")
        print(f"{len(s.rows)} chủ đề, {s.index.get('so_cau', 0)} câu")
