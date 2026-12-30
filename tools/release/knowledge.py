"""Tach phan bot hoc ve GAME (khong gan tai khoan) ra thu muc kien-thuc/ cua ban release.

Lay: lich su cham (exp) + anh vung cham cua cac lan cham AN, mau nhan man hinh (screen_samples), loai man da day,
bien the anh mau cho duyet, hinh tuong da gap, meta cac tran lai quan (bandit).
Bo: moi bang theo tai khoan (facts, runs, timers, gather_*, gem_ev...), so tai khoan trong moi dong, thao tac tay,
cham o chat / ho so / dang nhap (anh co the co ten nguoi choi). Nguon chi doc.
"""
import json
import os
import pathlib
import shutil
import sqlite3
import time

from bot import learn, memory

DAYS = 14                    # bot chi nap lich su cham trong learn.stats_days
CROPS_PER_KEY = 400          # nhu learn._load_targets
KNN_MAX = 6000
PRIVATE = ("chat", "observe.read_profile", "addacc", "accounts", "siphon")   # ham cham khong lay
SHARED_TABLES = ("exp", "screen_samples")
META_DROP = ("inst", "serial")


def _columns(db, table, schema="main"):
    return [r[1] for r in db.execute(f"PRAGMA {schema}.table_info({table})")]


def export_db(src, dst, now=None):
    """memory.db nguon -> ban chi co exp + screen_samples, inst = -1. -> [ten file anh vung cham can chep]."""
    mem = memory.Memory(dst)
    mem._conn().close()
    db = sqlite3.connect(pathlib.Path(dst).resolve().as_uri(), uri=True, isolation_level=None)
    try:
        db.execute("ATTACH DATABASE ? AS src", (pathlib.Path(src).resolve().as_uri() + "?mode=ro",))
        since = (time.time() if now is None else now) - DAYS * 86400
        private = " AND ".join(f"COALESCE(why, '') NOT LIKE '{p}%' AND COALESCE(tpl, '') NOT LIKE '{p}%'"
                               for p in PRIVATE)
        where = {"exp": f"at > {float(since)} AND kind NOT IN ('human', 'ml_skip') AND {private}",
                 "screen_samples": f"id IN (SELECT id FROM src.screen_samples ORDER BY id DESC LIMIT {KNN_MAX})"}
        for table in SHARED_TABLES:
            have = set(_columns(db, table, "src"))
            cols = [c for c in _columns(db, table) if c in have and c != "id"]
            fixed = {"inst": "-1", "visit": "NULL"}
            db.execute(f"INSERT INTO {table} ({', '.join(cols)}) SELECT {', '.join(fixed.get(c, c) for c in cols)} "
                       f"FROM src.{table} WHERE {where[table]}")
        per_key, crops = {}, set()
        good = ", ".join(f"'{o}'" for o in learn.GOOD_OUT)
        for key, crop in db.execute(f"SELECT COALESCE(tpl, why), crop FROM exp WHERE crop IS NOT NULL AND kind != "
                                    f"'back' AND outcome IN ({good}) ORDER BY at DESC"):
            seen = per_key.setdefault(key, set())
            if len(seen) < CROPS_PER_KEY:
                seen.add(crop)
                crops.add(crop)
        db.execute("DETACH DATABASE src")
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("VACUUM")
    finally:
        db.close()
    return sorted(crops)


def _copy(src, dst):
    if os.path.isfile(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        return 1
    return 0


def export(root, out):
    """-> {ten muc: so luong}."""
    n = {}
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    src_db = os.path.join(root, "data", "memory.db")
    dst_db = os.path.join(out, "data", "memory.db")
    crops = export_db(src_db, dst_db)
    db = sqlite3.connect(dst_db)
    try:
        for table in SHARED_TABLES:
            n[table] = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        db.close()
    n["anh vung cham"] = sum(_copy(os.path.join(root, "data", "exp", "crops", h + ".png"),
                                   os.path.join(out, "data", "exp", "crops", h + ".png")) for h in crops)
    n["loai man da day"] = _copy(os.path.join(root, "data", "learn", "screen_types.json"),
                                 os.path.join(out, "data", "learn", "screen_types.json"))
    for name, parts, ext in (("bien the cho duyet", ("data", "learn", "cand"), ""),
                             ("hinh tuong", ("data", "heroes"), ".png"),
                             ("mo hinh lai quan", ("data", "steer_verifier"), "")):
        base = os.path.join(root, *parts)
        for folder, _, files in os.walk(base):
            for f in files:
                if f.endswith(ext):
                    rel = os.path.relpath(os.path.join(folder, f), root)
                    n[name] = n.get(name, 0) + _copy(os.path.join(root, rel), os.path.join(out, rel))
    n["tran lai quan"] = 0
    rec = os.path.join(root, "logs", "steer_rec")
    for i, folder in enumerate(sorted(os.listdir(rec)) if os.path.isdir(rec) else []):
        try:
            with open(os.path.join(rec, folder, "meta.json"), encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, ValueError):
            continue
        meta = {k: v for k, v in meta.items() if k not in META_DROP}
        meta["id"] = f"{folder.split('_')[0]}_k{i}"          # ten thu muc goc co so tai khoan
        d = os.path.join(out, "logs", "steer_rec", meta["id"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f)
        n["tran lai quan"] += 1
    return n


def check(out):
    """Kiem goi kien thuc: khong dong nao gan tai khoan, khong bang tai khoan nao co du lieu. -> [loi]."""
    bad = []
    db = sqlite3.connect(os.path.join(out, "data", "memory.db"))
    try:
        for table, in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            if table.startswith("sqlite_"):
                continue
            if table not in SHARED_TABLES:
                if db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]:
                    bad.append(f"bang {table} co du lieu")
            elif db.execute(f"SELECT COUNT(*) FROM {table} WHERE inst IS NOT -1").fetchone()[0]:
                bad.append(f"bang {table} con so tai khoan")
    finally:
        db.close()
    return bad
