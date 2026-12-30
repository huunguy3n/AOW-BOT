"""Cong thuc sat thuong tu bao cao tran da luu (data/battle_reports). Chi doc file, khong dung may.
  python tools/battle_formula.py list          cac tran da doc
  python tools/battle_formula.py value [TK]    moi tai khoan: nang chi so nao loi nhat
  python tools/battle_formula.py check         so cong thuc voi cac tran nguoi choi T10
  python tools/battle_formula.py crit          ti le bao kich that so voi (xac suat - muc giam cua dich)
  python tools/battle_formula.py reparse       doc lai moi anh (sau khi sua bot/battle_report.py)"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from aowbot.domain import damage as D  # noqa: E402

VN = {"atk": "Công từng loại", "def": "Thủ từng loại", "hp": "Máu từng loại",
      "all_atk": "Công toàn diện", "all_def": "Thủ toàn diện",
      "all_hp": "Máu toàn diện", "dmg": "Sát thương gây ra", "red": "Giảm sát thương"}


def reports():
    for p in sorted((ROOT / "data" / "battle_reports").glob("*/*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("ok"):
            yield p.parent.name, d


def lost(x):
    return sum(x.get(k) or 0 for k in ("dead", "wounded", "light"))


def skills(side):
    base, more, i = [0, 0, 0], [0, 0, 0], -1
    for name, hero, kills, *_ in side.get("skills", []):
        i += bool(hero)
        if not hero and 0 <= i < 3:
            (base if name.startswith("Đánh th") else more)[i] += kills or 0
    return [1 + m / b if b else 1 for b, m in zip(base, more, strict=True)]


def crits():
    """{hieu lam tron 5 %: [so don, so bao kich, so du kien]}."""
    out = {}
    for _, d in reports():
        me, foe = d["bonus"].get("me") or {}, d["bonus"].get("foe") or {}
        if not d["attacker"]:
            me, foe = foe, me
        for s, x, y in (("atk", me, foe), ("def", foe, me)):
            rows = [r for r in (d.get("stats") or {}).get(s, {}).get("skills", [])
                    if not r[1] and r[4] and r[5] is not None and r[5] <= r[4] <= D.MAX_ROUNDS + 1]
            if not rows or "crit" not in x or "crit_res" not in y:
                continue
            t = out.setdefault(5 * round((x["crit"] - y["crit_res"]) / 5), [0, 0, 0.0])
            n = sum(r[4] for r in rows)
            t[0] += n
            t[1] += sum(r[5] for r in rows)
            t[2] += n * min(100, D.crit_chance(x, y)) / 100
    return out


def check():
    for a, d in reports():
        s, me, foe = d.get("stats") or {}, d["me"], d["foe"]
        if a not in ("1", "anh") or not s.get("atk") or not s.get("def") or foe["name"].startswith("Ph"):
            continue
        if min(lost(me), lost(foe)) < 100:
            continue
        if me["power"] < 25 * lost(me) and me["power"]:
            continue                                     # linh bac thap: hang so T10 khong dung
        x, y = (s["atk"], s["def"]) if d["attacker"] else (s["def"], s["atk"])
        r = D.simulate([me["total"] / 3] * 3, d["bonus"]["me"], [foe["total"] / 3] * 3, d["bonus"]["foe"],
                       skill1=skills(x), skill2=skills(y),
                       rounds=D.MAX_ROUNDS, tiers=d.get("tiers") or ((10,) * 3, (10,) * 3))
        print(d["at"], foe["name"], f"| ta mất {lost(me)} (tính {me['total'] - sum(r[0]):.0f})",
              f"| địch mất {lost(foe)} (tính {foe['total'] - sum(r[1]):.0f})")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "reparse":
        import yaml  # noqa: PLC0415

        from bot import battle_report, ocr  # noqa: PLC0415
        ocr.init(yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["gather"]["tesseract_cmd"])
        print("da doc lai", battle_report.reparse())
    elif cmd == "crit":
        for k, (n, c, e) in sorted(crits().items()):
            print(f"xác suất - giảm ~ {k}%: {n} đòn, bạo kích {c} (dự kiến {e:.0f})")
    elif cmd == "value":
        last = {a: d for a, d in reports()
                if a.isdigit() and d["bonus"]["me"] and (len(sys.argv) < 3 or a == sys.argv[2])}
        for a, d in last.items():
            print(f"#{a} (trận {d['at']}): thêm 10 điểm % thì mạnh thêm")
            print("   " + ", ".join(f"{VN[k]} +{v:.1f}%" for k, v in D.gains(d["bonus"]["me"])))
            print(f"   thêm 10% lính: +{D.troop_gain(10):.0f}%")
    elif cmd == "check":
        check()
    else:
        for a, d in reports():
            print(f"#{a}", d["at"], "thắng" if d["win"] else "thua" if d["win"] is False else "?", d["foe"]["name"],
                  f"| ta {d['me']['total']} mất {lost(d['me'])} | địch {d['foe']['total']} mất {lost(d['foe'])}")


if __name__ == "__main__":
    main()
