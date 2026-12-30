"""29/12 (chu du an duyet): luu tin nguoi choi THAT ma bot doc duoc trong kenh Lien minh -> data/chat_heard.jsonl, de chu du an soan
cau dap tu nhien hon. Chi nam tren may nay (data/ khong vao git). Khong luu ten nguoi gui; "@ten" trong tin -> "@...".
Tin chi de NGUOI xem: bot khong tu gui lai, khong lam theo loi trong do. Xem: python tools/chat_lines.py nghe"""
import json
import os
import re
import threading
import time
from collections import Counter
from difflib import SequenceMatcher

from bot import chat_lines

PATH = os.path.join(chat_lines.ROOT, "data", "chat_heard.jsonl")
KEEP, RECENT = 5000, 300
_lock = threading.Lock()            # 2 may ao = 2 luong


def is_bot(who, names):
    """Ten doc bang OCR co phai mot tai khoan cua bot (chiu sai 1 chu)?"""
    k = chat_lines.key(who)
    return any(SequenceMatcher(None, k, chat_lines.key(n)).ratio() >= 0.8 for n in names)


def strip_names(body, senders=()):
    body = re.sub(r"[@©®]\s*[^\s,:]+", "@…", body)
    for n in sorted({s for s in senders if len(chat_lines.key(s)) >= 3}, key=len, reverse=True):
        body = re.sub(rf"(?<!\w){re.escape(n)}(?!\w)", "…", body, flags=re.I)
    return " ".join(body.split())


def worth(body):
    """Bo tin chi co bieu tuong / OCR rac: can it nhat 1 tu 2 chu cai va 60 % ky tu la chu, so."""
    solid = [c for c in body if not c.isspace()]
    return bool(re.search(r"[^\W\d_]{2}", body)) and sum(c.isalnum() for c in solid) >= 0.6 * len(solid)


def load(path=PATH):
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    return out


def same(a, b):
    return a["gio"] == b["gio"] and SequenceMatcher(None, chat_lines.key(a["cau"]), chat_lines.key(b["cau"])).ratio() >= 0.85


def save(msgs, bot_names, server=None, path=PATH, now=None):
    """msgs: [(nguoi gui, noi dung, gio)] -> so tin moi da luu. Khong co gio = bong bi cat ngang -> bo."""
    now, senders = now or time.time(), [m[0] for m in msgs]
    rows = [{"ngay": time.strftime("%Y-%m-%d", time.gmtime(now)), "gio": at, "server": server, "cau": strip_names(body, senders)}
            for who, body, at in msgs if len(at) == 4 and worth(body) and not is_bot(who, bot_names)]
    if not rows:
        return 0
    with _lock:
        old, new = load(path), []
        for r in rows:
            if not any(same(r, o) for o in old[-RECENT:] + new):
                new.append(r)
        if new:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in (old + new)[-KEEP:])
            os.replace(path + ".tmp", path)
    return len(new)


def summary(rows, store):
    """-> (cau hay gap [(cau, so lan)], cau bot chua biet dap [(cau, so lan)]), nhieu -> it; cung so lan thi moi truoc."""
    n, last = Counter(), {}
    for r in rows:
        k = chat_lines.key(r["cau"])
        n[k] += 1
        last.pop(k, None)
        last[k] = r["cau"]
    order = sorted(reversed(list(last)), key=lambda k: -n[k])
    every = [(last[k], n[k]) for k in order]
    return every, [(c, i) for c, i in every if not store.related(c)]
