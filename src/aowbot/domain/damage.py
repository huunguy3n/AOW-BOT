"""Cong thuc sat thuong uoc tinh tu bao cao tran (29/12/2026, bot/battle_report.py).
Khong phai cong thuc nha lam game cong bo.

  linh ha moi don = K x he_so_loai x so_linh^0,88 x CONG x (1 + st gay ra) / (THU x MAU x (1 + giam st))
  CONG = (1 + cong rieng loai quan) x (1 + cong toan dien); THU, MAU tinh cung cach.

Don thuong danh vao hang truoc nhat con song: tank -> xe -> linh. Ky nang danh ca hang sau (tran 29/12: tank con song
ma xe, linh da mat 74.000); simulate() don het vao hang truoc, tong so linh mat van gan dung.
Bao kich: ti le that = xac suat cua minh - muc giam cua dich, duoi 0 thi khong co (crit_chance; do tren ~1.700 don).
Do tren: 25 tran farm danh Phan quan (so mu 0,88 va he so loai), 2 tran nguoi choi (dang nhan / chia, 1 hang so).
Kiem tren 2 tran cuop mo 29/12 khong dung de tinh: dung ket qua ca hai, so linh mat lech -12% .. +24%.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

TYPES = ("tank", "car", "inf")
CLASS = (1.0, 1.9, 1.95)          # cung so linh: xe, linh ha gap ~1,9 lan tank
SIZE_POW = 0.88
K_T10 = 0.27                      # hang so khi hai ben cung bac T10
MAX_ROUNDS = 25                   # ben cong het luot ma ben thu con linh -> thu thanh cong (thay o #2 26/12)
# chi so goc 1 linh (cong, thu, mau) cua (tank, xe, linh) theo bac - doc o nha huan luyen #1 29/12/2026
BASE = (
    (),
    ((9, 11, 4), (11, 8, 4), (15, 6, 3)),  # T1
    ((13, 15, 5), (16, 11, 4), (21, 9, 3)),  # T2
    ((18, 20, 7), (21, 15, 6), (28, 13, 4)),  # T3
    ((23, 27, 8), (31, 17, 7), (37, 17, 5)),  # T4
    ((32, 33, 10), (40, 22, 9), (48, 20, 7)),  # T5
    ((38, 44, 13), (46, 32, 11), (60, 26, 8)),  # T6
    ((46, 53, 15), (61, 34, 13), (73, 34, 10)),  # T7
    ((59, 61, 17), (67, 47, 15), (89, 38, 12)),  # T8
    ((70, 73, 20), (87, 49, 18), (105, 49, 13)),  # T9
    ((77, 90, 25), (94, 65, 22), (124, 53, 17)),  # T10
)
K_BASE = 0.29                     # hang so khi dung BASE (moc = tank T10)
BASE_TOUGH_POW = 0.5              # (thu x mau) goc chi an khoang can bac hai (do tren 4 tran nguoi choi)
Bonus = Mapping[str, float]       # {"tank_atk": 532.9, "all_atk": 149.27, ...} don vi %


def _f(b: Bonus, *keys: str) -> float:
    out = 1.0
    for k in keys:
        out *= 1 + (b.get(k) or 0) / 100
    return out


def attack(b: Bonus, t: str) -> float:
    return _f(b, f"{t}_atk", "all_atk", f"{t}_dmg")


def toughness(b: Bonus, t: str) -> float:
    return _f(b, f"{t}_def", "all_def", f"{t}_hp", "all_hp", f"{t}_red")


def crit_chance(mine: Bonus, foe: Bonus) -> float:
    """Ti le bao kich that (%) cua don danh vao `foe`."""
    return max(0.0, (mine.get("crit") or 0) - (foe.get("crit_res") or 0))


def base_factors(tiers: Sequence[int]) -> tuple[list[float], list[float]]:
    """Bac cua (tank, xe, linh) -> (he so cong, he so chiu don) tung loai, so voi tank T10."""
    a0, d0, h0 = BASE[10][0]
    rows = [BASE[t][i] for i, t in enumerate(tiers)]
    return [a / a0 for a, _, _ in rows], [(d * h / (d0 * h0)) ** BASE_TOUGH_POW for _, d, h in rows]


def simulate(n1: Sequence[float], b1: Bonus, n2: Sequence[float], b2: Bonus, *,  # noqa: PLR0913
             k: float = K_T10, skill1: Sequence[float] = (1, 1, 1), skill2: Sequence[float] = (1, 1, 1),
             rounds: int = 60, tiers: tuple[Sequence[int], Sequence[int]] | None = None,
             ) -> tuple[list[float], list[float], int]:
    """-> (linh con lai ben 1, ben 2, so luot). skill = (danh thuong + ky nang) / danh thuong cua tung tuong.
    tiers = bac linh hai ben -> dung chi so goc (K_BASE) thay cho k va CLASS."""
    fac = [base_factors(t) for t in tiers] if tiers else [(CLASS, (1, 1, 1))] * 2
    k = K_BASE if tiers else k
    n = [list(map(float, n1)), list(map(float, n2))]
    b, sk = (b1, b2), (skill1, skill2)
    r = 0
    while r < rounds:
        r += 1
        start = [x[:] for x in n]
        for i, t in enumerate(TYPES):
            for w in (0, 1):
                foe = n[1 - w]
                j = next((q for q in range(3) if foe[q] > 0.5), None)
                if j is None or start[w][i] <= 0.5:
                    continue
                hit = k * fac[w][0][i] * start[w][i] ** SIZE_POW * sk[w][i]
                hit *= attack(b[w], t) / toughness(b[1 - w], TYPES[j]) / fac[1 - w][1][j]
                foe[j] = max(0.0, foe[j] - hit)
        if max(n[0]) <= 0.5 or max(n[1]) <= 0.5:
            break
    return n[0], n[1], r


def gains(b: Bonus, points: float = 10.0) -> list[tuple[str, float]]:
    """Cong them `points` diem % vao tung muc -> sat thuong (hoac suc chiu don) tang bao nhieu %. Lon truoc.
    Muc rieng loai lay trung binh 3 loai (muon tang ca 3 phai nang ca 3)."""
    out = []
    for s in ("atk", "dmg", "def", "hp", "red"):
        out.append((s, sum(points / _f(b, f"{t}_{s}") for t in TYPES) / 3))
        if s in ("atk", "def", "hp"):
            out.append((f"all_{s}", points / _f(b, f"all_{s}")))
    return sorted(out, key=lambda x: -x[1])


def troop_gain(pct: float) -> float:
    """Them pct % linh -> suc manh tong (sat thuong x tong mau) tang bao nhieu %."""
    return float(((1 + pct / 100) ** (1 + SIZE_POW) - 1) * 100)
