"""C2 (docs/strategy/ml-chinh-xac.md, chu du an duyet 2026-12-02): ban do logic tung buoc tu du lieu C1.

Ham thuan. Dau vao: moi lan chay buoc = (nhan C1, chuoi cu cham theo thu tu). Mot cu cham = ten anh mau hoac
'module.ham' goi cham. Bo cham dieu huong / dong popup (stepgoal.is_nav), gop cham lap lien tiep.

Dau ra:
  - paths: duong pho bien cua lan thanh cong / that bai
  - forks: "cho re" - sau cung mot cu cham, lan thanh cong di tiep A con lan that bai di B (hoac dung han, END).
    Xep theo so lan that bai di nhanh do x muc chenh voi lan thanh cong.
  - dead_ends: cu cham cuoi cung cua lan that bai (noi buoc bo cuoc)

Chi de chu du an doc va duyet luat; khong doi hanh vi bot.
"""
from __future__ import annotations

import itertools
from collections import Counter
from collections.abc import Iterable, Sequence
from typing import Any

from aowbot.domain import stepgoal

START, END = "<bat dau>", "<het>"


def compress(seq: Iterable[str | None]) -> list[str]:
    """Bo cham dieu huong / dong popup, gop cham lap lien tiep."""
    out: list[str] = []
    for w in seq:
        if not w or stepgoal.is_nav(w):
            continue
        if not out or out[-1] != w:
            out.append(w)
    return out


def _edges(seq: Sequence[str]) -> list[tuple[str, str]]:
    path = [START, *seq, END]
    seen, out = set(), []
    for e in itertools.pairwise(path):
        if e not in seen:            # moi canh dem 1 lan / lan chay (vong lap khong thoi phong)
            seen.add(e)
            out.append(e)
    return out


def analyze(runs: Iterable[tuple[str, Sequence[str | None]]], min_n: int = 5, top: int = 5,
            max_len: int = 8) -> dict[str, Any]:
    """runs: (nhan C1, chuoi cham). Chi dung nhan ok / fail (idle, err bo qua). -> dict paths / forks / dead_ends."""
    ok_paths: Counter[str] = Counter()
    fail_paths: Counter[str] = Counter()
    nxt: dict[str, dict[str, Counter[str]]] = {stepgoal.OK: {}, stepgoal.FAIL: {}}
    dead: Counter[str] = Counter()
    n = {stepgoal.OK: 0, stepgoal.FAIL: 0}
    for verdict, raw in runs:
        if verdict not in nxt:
            continue
        seq = compress(raw)
        n[verdict] += 1
        (ok_paths if verdict == stepgoal.OK else fail_paths)[" > ".join(seq[:max_len])] += 1
        for a, b in _edges(seq):
            nxt[verdict].setdefault(a, Counter())[b] += 1
        if verdict == stepgoal.FAIL:
            dead[seq[-1] if seq else START] += 1
    forks: list[dict[str, Any]] = []
    for a in set(nxt[stepgoal.OK]) | set(nxt[stepgoal.FAIL]):
        ok_c, fail_c = nxt[stepgoal.OK].get(a, Counter()), nxt[stepgoal.FAIL].get(a, Counter())
        ok_t, fail_t = sum(ok_c.values()), sum(fail_c.values())
        if fail_t < min_n:
            continue
        for b, fb in fail_c.items():
            share_f = fb / fail_t
            share_o = ok_c.get(b, 0) / ok_t if ok_t else 0.0
            if fb < min_n or share_f - share_o < 0.2:
                continue
            ok_go = [(k, v) for k, v in ok_c.most_common(3) if k != b]
            forks.append({"at": a, "fail_to": b, "fail_n": fb, "fail_share": round(share_f, 2),
                          "ok_share": round(share_o, 2), "ok_n_at": ok_t,
                          "ok_to": [{"to": k, "n": v} for k, v in ok_go],
                          "score": round(fb * (share_f - share_o), 1)})
    forks.sort(key=lambda f: -f["score"])
    return {"n_ok": n[stepgoal.OK], "n_fail": n[stepgoal.FAIL],
            "ok_paths": [{"path": p, "n": c} for p, c in ok_paths.most_common(top)],
            "fail_paths": [{"path": p, "n": c} for p, c in fail_paths.most_common(top)],
            "forks": forks[:top], "dead_ends": [{"at": a, "n": c} for a, c in dead.most_common(top)]}
