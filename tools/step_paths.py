"""C2 (docs/strategy/ml-chinh-xac.md): ban do logic tung buoc - duong thanh cong / that bai, cho re, noi bo cuoc.

Chi doc data/memory.db. Anh vung cham (96x96) tai moi cho re chep vao logs/c2/<buoc>/ de xem.

  python tools/step_paths.py                       # 4 buoc C2 (quests rebels daily play), 3 ngay
  python tools/step_paths.py --steps play --days 1
  python tools/step_paths.py --json
"""
import argparse
import json
import os
import shutil
import sys
from collections import Counter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [BASE, os.path.join(BASE, "src")]

from aowbot.domain import stepgoal, steppath  # noqa: E402
from bot import learn  # noqa: E402
from bot.memory import Memory  # noqa: E402

C2_STEPS = ("quests", "rebels", "daily", "play")


def crops_at(runs, who, verdict, k=3):
    """Anh vung cham pho bien nhat cua cu cham `who` trong cac lan chay co nhan `verdict`."""
    c = Counter(crop for r in runs if r["verdict"] == verdict for w, crop, _ in r["seq"] if w == who and crop)
    return [h for h, _ in c.most_common(k)]


def screens_at(runs, who, verdict):
    c = Counter(scr for r in runs if r["verdict"] == verdict for w, _, scr in r["seq"] if w == who and scr)
    return dict(c.most_common(3))


def copy_crops(step, who, hashes, tag):
    out = []
    d = os.path.join(BASE, "logs", "c2", step)
    os.makedirs(d, exist_ok=True)
    for h in hashes:
        src = os.path.join(learn.CROPS, h + ".png")
        if os.path.exists(src):
            dst = os.path.join(d, f"{who.replace('/', '_').replace('<', '').replace('>', '')}-{tag}-{h}.png")
            shutil.copyfile(src, dst)
            out.append(os.path.relpath(dst, BASE).replace("\\", "/"))
    return out


def build(mem, steps, days):
    runs = learn.step_runs(mem, set(steps), days)
    rep = {}
    for step in steps:
        rs = [r for r in runs if r["step"] == step]
        a = steppath.analyze([(r["verdict"], [w for w, _, _ in r["seq"]]) for r in rs])
        a["verdicts"] = dict(Counter(r["verdict"] for r in rs))
        a["by_inst"] = {v: dict(Counter(r["inst"] for r in rs if r["verdict"] == v))
                        for v in (stepgoal.OK, stepgoal.FAIL)}
        for f in a["forks"]:
            if f["at"] != steppath.START:
                f["fail_crops"] = copy_crops(step, f["at"], crops_at(rs, f["at"], stepgoal.FAIL), "fail")
                f["ok_crops"] = copy_crops(step, f["at"], crops_at(rs, f["at"], stepgoal.OK), "ok")
                f["screens_fail"] = screens_at(rs, f["at"], stepgoal.FAIL)
        rep[step] = a
    return rep


def show(rep):
    for step, a in rep.items():
        print(f"\n== {step}: {a['verdicts']}  (that bai theo may {a['by_inst'].get('fail')})")
        print("  Duong thanh cong:")
        for p in a["ok_paths"]:
            print(f"    {p['n']:4d}  {p['path']}")
        print("  Duong that bai:")
        for p in a["fail_paths"]:
            print(f"    {p['n']:4d}  {p['path']}")
        print("  Cho re (sau cham X: that bai di Y, thanh cong di Z):")
        for f in a["forks"]:
            ok = ", ".join(f"{o['to']} x{o['n']}" for o in f["ok_to"]) or "-"
            print(f"    sau {f['at']}: that bai -> {f['fail_to']} {f['fail_n']} lan ({f['fail_share']:.0%}; "
                  f"thanh cong chi {f['ok_share']:.0%}) | thanh cong -> {ok}")
            for c in f.get("fail_crops", [])[:1] + f.get("ok_crops", [])[:1]:
                print(f"        anh: {c}")
        print("  Noi bo cuoc:", ", ".join(f"{d['at']} x{d['n']}" for d in a["dead_ends"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", nargs="*", default=list(C2_STEPS))
    ap.add_argument("--days", type=float, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = build(Memory(readonly=True), a.steps, a.days)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        show(rep)


if __name__ == "__main__":
    main()
