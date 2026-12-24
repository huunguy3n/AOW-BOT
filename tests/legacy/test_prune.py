"""20/12: tu don anh log cu - chi dung loai, dung tuoi, dung thu muc."""
import os
import time

import pytest

from bot import prune

NOW = time.time()


@pytest.fixture
def repo(tmp_path):
    def put(rel, days):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * 10)
        os.utime(p, (NOW - days * 86400,) * 2)
        return p
    put.root = tmp_path
    return put


def test_chi_xoa_dung_loai_va_tuoi(repo):
    gone = [repo("logs/human/20261201/120000-i1-a-001_after.png", 9), repo("logs/human/20261201/120000-i1-a-001_mark.png", 9),
            repo("logs/shots/20261201-120000-i1-x.png", 9)]
    keep = [repo("logs/human/20261201/120000-i1-a-001_before.png", 9), repo("logs/human/20261201/events.jsonl", 9),
            repo("logs/shots/20261201-120000-i1-build_blocked.png", 9), repo("logs/shots/20261219-120000-i1-x.png", 1),
            repo("logs/inv/a/20261201-i1.png", 90), repo("backups/accounts/acc00/playerprefs.xml", 90),
            repo("backups/a_mark.png", 90), repo("data/memory.db", 90)]
    assert prune.run(7, root=str(repo.root), now=NOW) == (3, 30)
    assert not any(p.exists() for p in gone) and all(p.exists() for p in keep)


def test_giu_anh_duoc_nhac_toi(repo):
    p = repo("logs/shots/20261124-153909-i1-loot_popup.png", 30)
    t = repo("tests/test_a.py", 0)
    t.write_text('IMG = "logs/shots/20261124-153909-i1-loot_popup.png"', encoding="utf8")
    assert prune.run(7, root=str(repo.root), now=NOW)[0] == 0 and p.exists()


def test_so_ngay_qua_nho_van_giu_2_ngay(repo):
    p = repo("logs/shots/20261219-120000-i1-x.png", 1.5)
    prune.run(0.1, root=str(repo.root), now=NOW)
    assert p.exists()


def test_khong_doc_duoc_danh_sach_giu_thi_khong_xoa(repo, monkeypatch):
    p = repo("logs/shots/20261201-120000-i1-x.png", 9)

    def boom(root):
        raise OSError
    monkeypatch.setattr(prune, "referenced", boom)
    with pytest.raises(OSError):
        prune.run(7, root=str(repo.root), now=NOW)
    assert p.exists()
