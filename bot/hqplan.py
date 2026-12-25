"""G1: cau noi giua ke hoach nha chinh (aowbot.domain.hqplan, ham thuan) va facts trong memory.db."""
import logging
import time

from aowbot.domain import hqplan as dom

log = logging.getLogger("aow")
KEY = "hq_plan"


def load(ctx):
    m = getattr(ctx, "mem", None)
    d = m.fact(ctx.dev.idx, KEY) if m else None
    return dom.HqPlan.from_json(d) if d else None


RES_KEYS = ("metal", "food", "oil", "alloy", "gold")


def res_total(ctx):
    """R3: tong tai nguyen lan quan sat gan nhat (fact 'resources') | None."""
    m = getattr(ctx, "mem", None)
    r = m.fact(ctx.dev.idx, "resources") if m else None
    if not isinstance(r, dict):
        return None
    t = sum(float(r[k]) for k in RES_KEYS if isinstance(r.get(k), (int, float)))
    return t or None


def have(ctx):
    """Tai nguyen quan sat gan nhat {loai: so} (fact 'resources') | None."""
    m = getattr(ctx, "mem", None)
    r = m.fact(ctx.dev.idx, "resources") if m else None
    return r if isinstance(r, dict) else None


def save(ctx, result, level=None, busy_s=None):
    """Ghi ket qua buoc 'upgrade' vao ke hoach; tra ve HqPlan moi (hoac None neu khong co bo nho).
    16/12: 'blocked' -> nho tai nguyen can (ctx.last_need, doc o build.upgrade_here)."""
    m = getattr(ctx, "mem", None)
    if not m:
        return None
    need = getattr(ctx, "last_need", None) if result == "blocked" else None
    new = dom.record(load(ctx), result, time.time(), level=level, busy_s=busy_s, res=res_total(ctx), need=need)
    if need:
        log.info("Ke hoach nha chinh: nho tai nguyen can %s (dang co %s)", need,
                 {k: (have(ctx) or {}).get(k) for k in need})
    m.set_fact(ctx.dev.idx, KEY, new.to_json())
    log.info("Ke hoach nha chinh: %s (thuc day %s, none lien tiep %d)", new.status.value,
             time.strftime("%H:%M", time.localtime(new.wake_at)) if new.wake_at else "-", new.none_streak)
    return new


def should_attempt(ctx):
    b = ctx.cfg.get("build", {}) if getattr(ctx, "cfg", None) else {}
    gain = b.get("nores_wait_gain_pct", 20) if b.get("nores_wait", True) else None
    return dom.should_attempt(load(ctx), time.time(), res_total(ctx), gain, have(ctx))


LAB_KEY = "research_lab_wanted"       # research.LAB_WANTED: {"at", "retry", "need", "need_at", "since"}
LAB_HOLD_S = 24 * 3600                # giu tai nguyen cho So Cong Nghe toi da N giay ke tu lan dau biet so can


def lab_state(w, have_now, now, wait_until=None):
    """(ham thuan) Chu du an 25/12 "cho nang truoc": So Cong Nghe di TRUOC nha chinh (re hon ~5 lan, moi farm het node).
    -> 'ready' (thu nang ngay, ke ca khi nha chinh dang cho tai nguyen) | 'wait' (biet so can, chac chan chua du -> giu tai
    nguyen cho no) | None (khong can / dang hen lai / giu qua lau -> luat nha chinh nhu cu)."""
    if not isinstance(w, dict):
        return None
    need = w.get("need")
    if need and now < float(w.get("need_at") or 0) + dom.NEED_MAX_S and dom.need_met(need, have_now) is False:
        return "wait" if now < float(w.get("since") or 0) + LAB_HOLD_S else None
    if now < float(w.get("retry") or 0) or (not need and wait_until and now < float(wait_until)):
        return None
    return "ready"


def lab_of(mem, idx, cfg, now=None):
    """lab_state doc tu tri nho; tat nghien cuu / xay / research.lab_first -> None."""
    cfg = cfg or {}
    mods = cfg.get("modules") or {}
    if not mem or not (cfg.get("research") or {}).get("lab_first", True) or not all(mods.get(k, True) for k in ("research", "upgrade")):
        return None
    return lab_state(mem.fact(idx, LAB_KEY), mem.fact(idx, "resources"), time.time() if now is None else now,
                     mem.fact(idx, "research_wait_lab_until"))


def lab_now(ctx):
    m = getattr(ctx, "mem", None)
    return lab_of(m, ctx.dev.idx, getattr(ctx, "cfg", None)) if m else None


def lab_need(ctx):
    """Tai nguyen So Cong Nghe dang cho (chi khi dang 'wait') | None."""
    return dict(ctx.mem.fact(ctx.dev.idx, LAB_KEY)["need"]) if lab_now(ctx) == "wait" else None


def holding(ctx):
    """16/12 ("giu dung 1 duong"): ke hoach nha chinh dang cho tai nguyen da biet so can va CHAC CHAN chua du ->
    ly do (cac duong khac - bong bong co le, nhiem vu, lam theo huong dan - khong duoc bam Tang cap) | None."""
    need = lab_need(ctx)
    if need:                          # 25/12: So Cong Nghe truoc -> nha chinh cung khong duoc tieu phan nay
        return f"giu tai nguyen cho So Cong Nghe (can {need})"
    p = load(ctx)
    if not p or p.status is not dom.Status.WAIT_RESOURCES or not p.need:
        return None
    if time.time() >= p.at + dom.NEED_MAX_S or dom.need_met(p.need, have(ctx)) is not False:
        return None
    return f"giu tai nguyen cho nha chinh (can {p.need})"


def waiting_resources(ctx):
    """R3: ke hoach dang cho tai nguyen (de upgrade.run giu luat 06/12: khong nang nha khac khi bo nha chinh vi thieu)."""
    p = load(ctx)
    return bool(p and p.status is dom.Status.WAIT_RESOURCES)


def yield_builder(ctx, step, only_hq=False):
    """Buoc xay `step` co nen bo phan xay khong? P13f-2: CHI khi moi tho dung duoc dang BAN (farm 1/2 = day, khong thue
    o 2). Tho ranh hoac khong doc duoc -> False (xay tiep). only_hq: chi bo khi tho dang lam nha chinh / tien quyet."""
    from bot import build
    idle, b = build.builder_state(ctx)
    if idle is None or idle > 0:
        return False
    hq, why = dom.reserve(load(ctx), time.time(), idle)
    if only_hq and not hq:
        return False
    log.info("Bo buoc %s: het tho xay (%d/%d, dung toi da %d)%s", step, b[0], b[1], build.max_builders(ctx, b[1]),
             f" - {why}" if hq else "")
    return True


def after_construct(ctx):
    """Buoc 'construct' vua xay xong cong trinh moi: neu nha chinh dang lui lich vi 'none' (nut Nhay dan toi cong trinh
    chua xay), bo lui lich de lan ghe sau thu lai ngay."""
    m = getattr(ctx, "mem", None)
    cur = load(ctx)
    if not m or cur is None:
        return False
    new = dom.after_construct(cur, time.time())
    if new is cur:
        return False
    m.set_fact(ctx.dev.idx, KEY, new.to_json())
    log.info("Ke hoach nha chinh: vua xay cong trinh moi -> bo lui lich, thu lai nha chinh")
    return True
