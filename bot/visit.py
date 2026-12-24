"""P13-2: nho viec da LAM TRONG LAN GHE NAY (runner tao moi dau moi lan ghe) de buoc sau khong lam lai cung viec.
Vi sao: live5 #3 - reddots mo Thu / VIP / Su menh / Qua lien minh xong, buoc rewards + mission ngay sau do mo LAI tung cai
(~1 phut / lan ghe, nhieu lan 'Ruong ... khong co nut nhan'). Ham thuan tren thuoc tinh ctx.visit_kinds (set)."""


def mark(ctx, kind):
    s = getattr(ctx, "visit_kinds", None)
    if s is None:
        s = set()
        try:
            ctx.visit_kinds = s
        except Exception:   # noqa: BLE001 - ctx gia trong test
            return
    s.add(kind)


def seen(ctx, kind):
    return kind in (getattr(ctx, "visit_kinds", None) or ())


# 20/12 (chu du an: "con rat nhieu diem lap lai"; do 24 gio moi tai khoan): cham do mo lai dung viec buoc rieng VUA LAM trong
# luot ghe (nghien cuu 160 lan vo ich = 116 phut, lien minh 62 phut, huan luyen 32 phut), va buoc rieng lam lai viec cham do
# vua lam (Chien dich danh + thua 2 tran / luot). -> moi viec duoi day toi da 1 lan / luot ghe, du cham do hay buoc rieng lam.
# Xa viec (drain) va lan chen xay van duoc chay lai: co tai nguyen moi. Tinh bao khong o day (ghim moi sinh lien tuc).
ONCE = ("alliance", "campaign", "research", "train", "play")
ONCE_MAX_S = 20 * 60        # luot ghe rat dai: qua N giay thi duoc lam lai (hang cho co the vua xong)


def note_ran(ctx, step, ret, now):
    """Buoc / cham do vua lam xong viec cua `step`."""
    r = getattr(ctx, "visit_ran", None)
    if r is None:
        r = {}
        try:
            ctx.visit_ran = r
        except Exception:   # noqa: BLE001 - ctx gia trong test
            return
    r[step] = (now, ret)


def ran_lately(ctx, step, now):
    """-> (True, ket qua lan do) khi viec nay da lam trong luot ghe, chua qua ONCE_MAX_S; khong thi (False, None)."""
    e = (getattr(ctx, "visit_ran", None) or {}).get(step) if step in ONCE else None
    return (True, e[1]) if e and now - e[0] < ONCE_MAX_S else (False, None)
