"""Phan quan Co giap: TU MO tap ket tren ban do (attack, chu du an 2026-11-21).

attack: nhan "Co giap" quanh can cu, khong co thi o tim kiem theo cap; P5-2 (PM 2026-11-23): 1 luot thu toi
rebels.search_tries cap (cap ke tiep roi ha dan) - truoc day du doan thua 1 cap la ca luot tra 0.
THAM GIA tap ket cua lien minh: chi con 1 duong = cong tac "Tu dong gia nhap tap ket" cua game (bot/modules/autorally.py,
tuy chon rebels.join_mech_rally); cach bam tay tung dong tap ket da bo 25/12.
"""
import logging, re, time
from pathlib import Path
import cv2
from bot import game_msg, mapwait, ocr, rally_memory, rebelmap, squad, tplneed

log = logging.getLogger("aow")


# ---------- TU MO tap ket danh Phan quan (chu du an 2026-11-21, TK chinh #1) ----------
# Ban do the gioi: cham Phan quan Co giap -> popup "Phan quan Co giap Lv.N" (de xuat luc chien) -> "Tap ket tan cong"
# -> "Thoi gian tap ket" (3 phut, mac dinh) -> "Xac nhan" -> "Cai dat Quan doan": chon quan doan -> "Doi hinh de
# xuat" -> "Xuat chinh". Chu du an 08/12: man nay KHONG co du bao thang; luc chien khong dat thi game hoi di tiep hay
# dung -> luon "Huy". Tri nho: cap cao nhat da xuat chinh -> lan sau thu cap +1; bi canh bao -> nho cap do (khong thu
# lai trong fail_h gio), lui ve cap da thang.
# Tab quan doan 1..5 tren man "Cai dat Quan doan" (x, y 424). Game KHONG co ten quan doan (chu du an 2026-11-28: "#3 lam
# gi co ten Odin") - Odin/Thor/Loki/Hawk/Hulk chi la ten cu bot dat theo log #1, van nhan de khong hong tri nho cu.
LEGION_TABS = {"1": 125, "2": 215, "3": 305, "4": 395, "5": 485}
LEGION_ALIAS = {"Odin": "1", "Thor": "2", "Loki": "3", "Hawk": "4", "Hulk": "5"}


def legion_no(name):
    """Ten / so quan doan -> '1'..'5' (khong biet -> '1')."""
    k = LEGION_ALIAS.get(str(name), str(name))
    return k if k in LEGION_TABS else "1"


def pred_win(img):
    """Chu xanh "Thang toan dien" tren nut Xuat chinh."""
    hsv = cv2.cvtColor(img[830:900, 290:480], cv2.COLOR_BGR2HSV)    # anh mau cat lech ~16 px -> vung rong
    g = (hsv[..., 0] >= 45) & (hsv[..., 0] <= 75) & (hsv[..., 1] >= 150) & (hsv[..., 2] >= 150)
    return int(g.sum()) >= 150


def popup_power(img, title):
    """"De xuat luc chien" tren popup Phan quan -> chuoi so ('' = khong doc duoc)."""
    return re.sub(r"\D", "", ocr.text(img, (title[0] + 81, title[1] + 387, 95, 22), "0123456789,", scale=4) or "")


def popup_level(img, title):
    """"Phan quan Co giap Lv.N" -> N (doc phan ben phai tieu de)."""
    m = re.search(r"[Ll][vV]\.?\s*(\d{1,2})", ocr.text(img, (title[0] + 100, title[1] - 15, 120, 32)) or "")
    return int(m.group(1)) if m else None


def _mem(ctx):
    m = getattr(ctx, "mem", None)
    rec = (m.fact(ctx.dev.idx, "rebels_levels") or {}) if m else {}
    return m, {"best": rec.get("best"), "fail": rec.get("fail", {}), "legion": rec.get("legion"),
               "pw": rec.get("pw", {}), "ours": rec.get("ours"), "busy": rec.get("busy", {}), "weak": rec.get("weak", {})}


def mark_busy(rec, legion, lv=None, now=None):
    """R4: quan doan trong / dang di (lv None) hoac luc chien khong du cho cap lv -> nho thoi diem."""
    now = now or time.time()
    if lv is None:
        rec.setdefault("busy", {})[str(legion)] = now
    else:
        rec.setdefault("weak", {})[f"{legion}:{lv}"] = now


def drop_stale_busy(rec, marches, ttl_min=30, now=None):
    """(ham thuan) Ban do ghi x/y ma so quan doan dang nho 'ban' > x -> da co doi ve: tri nho sai, bo het de nhin lai.
    25/12 19:09 #1: tap ket 19:01, 19:07 doi 1 da ve (4/5) nhung bi nho 'ban' 60 phut -> 'khong con cap nao', thu thap
    lai giu doi 1 o nha -> doi 1 ngoi khong. -> True neu vua bo."""
    now = now or time.time()
    fresh = [k for k, t in (rec.get("busy") or {}).items() if now - float(t) < ttl_min * 60]
    if not marches or marches[0] is None or len(fresh) <= int(marches[0]):
        return False
    # 26/12 13:34 #1: quan doan 1 vua di 15 giay ma bi quen -> tim Lv.30 them 1 phut va ton 3 binh the luc vo ich.
    # Dang tap ket 3 phut thi chac chan chua ve -> giu.
    keep = {k: t for k, t in rec["busy"].items() if now - float(t) < 180}
    if len(keep) == len(fresh):
        return False
    rec["busy"] = keep
    return True


def fresh_weak(rec, legion, lv, ttl_min, now=None):
    """(ham thuan) Quan doan vua thieu luc chien cho cap lv trong ttl_min phut?"""
    t = (rec.get("weak") or {}).get(f"{legion}:{lv}")
    return t is not None and (now or time.time()) - float(t) < ttl_min * 60


def level_blocked(rc, rec, lv, now=None, ttl_min=30, weak_min=None):
    """(ham thuan) R4 (C2, chu du an duyet 02/12): moi quan doan du cap lv (legion_levels) vua thay trong / dang di
    hoac luc chien khong du cho cap nay trong ttl_min phut -> True (khong ton 1 vong tim kiem). Khong co bang -> False."""
    cands = legions_for(rc, lv)
    if not cands or cands[0] is None:
        return False
    now = now or time.time()
    busy, weak = rec.get("busy") or {}, rec.get("weak") or {}
    fresh = lambda t, m: t is not None and now - float(t) < m * 60   # noqa: E731
    return all(fresh(busy.get(c), ttl_min) or fresh(weak.get(f"{c}:{lv}"), weak_min or ttl_min) for c in cands)


def _save(ctx, rec):
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, "rebels_levels", {k: v for k, v in rec.items() if k != "lvmax"})


def target_ok(rec, lv, fail_h=12, now=None):
    """Co nen danh cap lv: <= best + 1 va khong vua du doan thua o cap nay (fail_h gio).
    Chu du an 2026-11-29: may co bang legion_levels (rec['lvmax'] = cap cao nhat quan doan manh nhat) -> TRI NHO quyet
    dinh: moi cap <= lvmax deu danh, bo qua 'du doan thua' cu va luat leo best + 1 (#1 ca ngay chi danh Lv.20 vi Lv.25 /
    Lv.30 bi ghi 'thua' luc 01:52 bang luat cho chu du doan - man tap ket khong co chu du doan)."""
    now = now or time.time()
    if rec.get("lvmax"):
        return lv is not None and lv <= rec["lvmax"]
    best = rec.get("best") or 0
    f = rec.get("fail", {}).get(str(lv))
    if f and now - f < fail_h * 3600:
        return False
    return best == 0 or lv <= best + 1


def target_why(rec, lv, fail_h=12, want=None, now=None):
    """Ly do bo muc tieu Lv.lv (ham thuan, de log dung)."""
    now = now or time.time()
    if lv is None:
        return "khong doc duoc cap tren popup"
    parts = []
    if want is not None and lv != want:
        parts.append(f"muon cap {want} nhung popup Lv.{lv} - o Cap khong doi")
    if rec.get("lvmax"):
        if lv > rec["lvmax"]:
            parts.append(f"cao hon cap quan doan manh nhat {rec['lvmax']} (legion_levels)")
        return "; ".join(parts) or "khong dat dieu kien"
    f = rec.get("fail", {}).get(str(lv))
    if f and now - f < fail_h * 3600:
        parts.append(f"Lv.{lv} vua du doan thua (cho {fail_h} gio)")
    best = rec.get("best") or 0
    if best and lv > best + 1:
        parts.append(f"cao hon cap da thang {best} + 1")
    return "; ".join(parts) or "khong dat dieu kien"


def intel_rally_ok(mem, idx, rc):
    """P5-2: ghim tinh bao Phan quan Co giap (tu mo tap ket) tren may nha chinh thap. rebels.intel_rally_min_hq = 0 ->
    moi cap (hanh vi tu 2026-11-22, chu du an chua quyet lai); > 0 -> chi khi biet nha chinh >= gia tri do."""
    need = int(rc.get("intel_rally_min_hq", 0) or 0)
    if need <= 0:
        return True
    hq = mem.fact(idx, "hq_level") if mem is not None else None
    return isinstance(hq, (int, float)) and hq >= need


def pick_level(rec, start=10, fail_h=12, now=None):
    """Q6: cap de tim qua o tim kiem: da thang cap N -> N+1; chua co -> start; cap do vua du doan thua -> lui dan."""
    best = rec.get("best") or 0
    lv = best + 1 if best else start
    while lv > 1 and not target_ok(rec, lv, fail_h, now):
        lv -= 1
    return lv


def search_target(ctx, level):
    """Q6: O tim kiem ban do (kinh lup, dung chung voi thu thap) -> tab Co giap -> cap -> Di toi. Camera dat muc tieu
    giua man -> tra diem cham (truoc day chi tim quanh can cu: 5/7 lan 'khong thay', 2026-11-21).
    -> (x, y) | None (cap nay khong co muc tieu) | False (o tim kiem hong: khong nut / khong tab Co giap - dung thu cap khac)."""
    from bot.modules import gather
    before = ctx.shot()
    if not ctx.tap_tpl("gather/btn_search", wait=1.5):
        return False
    if not ctx.wait_for("gather/btn_search_go", timeout=3):
        ctx.back_out()
        return False
    if not gather.select_tab(ctx, "mech", name="rebels/tab_mech"):
        log.info("Phan quan: o tim kiem khong co tab Co giap")
        ctx.back_out()
        return False
    setter = gather.type_level if ctx.cfg.get("rebels", {}).get("type_level", True) else gather.set_level
    if not setter(ctx, level):          # P7-10: go so truc tiep vao o "Cap"
        log.info("Phan quan: khong dat duoc cap %d trong o tim kiem - khong tim (tranh ra lai cap cu)", level)
        ctx.back_out()
        return None
    ctx.tap_tpl("gather/btn_search_go", wait=3.0)
    frames = []
    after = gather.wait_search(ctx, frames)
    if ctx.find("gather/msg_not_found", fresh=False) or ctx.find("gather/btn_search_go"):
        log.info("Phan quan: khong tim thay Co giap cap %d", level)
        ctx.back_out()
        return None
    if not mapwait.arrival(after, ctx.v) and mapwait.camera_stayed(before, after):
        # 25/12 (chu du an: "sua tiep"): 14/15 lan 'cham truot' gan day ban do dung nguyen o can cu -> game khong dua toi
        # dau ca, truoc day bot cham dat trong + tim lai 3 lan (~90 s)
        said = next((t for t in (game_msg.read(f)[1] for f in frames if game_msg.white_lines(f)) if game_msg.useful(t)), "")
        log.info("Phan quan: tim cap %d ma ban do khong di chuyen -> khong co Co giap cap nay (game bao: '%s')", level, said)
        _save_miss(ctx, frames[0] if frames else after, level)
        return None
    cx, cy = ctx.cfg["gather"].get("node_xy", [ctx.W // 2, 452])
    return cx, cy


def launch_rally(ctx, rc, rec, lv, rec_pw="", record=True):
    """Dang o popup "Phan quan Co giap Lv.N": Tap ket tan cong -> thoi gian -> quan doan -> toi uu -> Xuat chinh (game canh bao -> Huy).
    -> 1 da xuat chinh | 0 bo han (loi man hinh) | -1 thu muc tieu khac (game canh bao luc chien / khong co nut).
    record=False (tinh bao): khong ghi cap 'best' / quan doan, de khong lam lech tien do cap cua buoc phan quan."""
    if not ctx.tap_tpl("rebels/btn_rally", wait=1.8):
        ctx.close_popups(1)
        return -1
    if ctx.wait_for("rebels/rally_time_title", timeout=3):
        rally_ticks(ctx)
        ctx.tap_tpl("rebels/btn_rally_confirm", wait=2.0)
    if not ctx.wait_for("rebels/legion_title", timeout=4):
        ctx.save_debug("rebels_no_legion")
        ctx.back_out(3)
        return 0
    if not pick_tab(rc):
        return plain_march(ctx, rc, rec, lv, rec_pw, record)
    if use_squad(rc) and not stamina_ok(ctx, rc, lv):          # 25/12: khong mat 1 phut xep quan roi moi biet het the luc
        ctx.back_out(3)
        ctx.ensure_world()
        return 0
    tab = ctx.find("rebels/tab_odin", th=0.75)                 # hang tab quan doan (y theo anh mau)
    ty = tab[1] if tab else 424
    won = False
    cands = legions_for(rc, lv)
    legion = legion_no(rc.get("legion", 1))
    if cands and cands[0] is not None:
        # chu du an 2026-11-29: man tap ket KHONG co chu du doan "Thang toan dien" -> dung TRI NHO legion_levels (#1:
        # quan doan 1 -> 30, 2-5 -> 25). Quan doan 1 la mac dinh khi mo man. Thu that #1 10:44: quan doan 2 (Thor)
        # DANG DI THU THAP -> tab trong "Khong co quan doi nao duoc chon de xuat chinh", nut Xuat chinh khong lam gi ma
        # bot van bao da xuat chinh. -> bam Xuat chinh roi KIEM man quan doan con khong; con = quan doan ban, thu quan
        # doan ke tiep (yeu -> manh) du cap.
        lvmap = {legion_no(k): v for k, v in (rc.get("legion_levels") or {}).items()}
        weak = False
        for legion in cands:
            if use_squad(rc) and fresh_weak(rec, legion, lv, weak_ttl(rc)):    # 25/12: xep quan mat ~38 s, vua biet la yeu
                log.info("Phan quan Lv.%d: quan doan %s vua thieu luc chien -> bo qua, khong xep lai", lv, legion)
                weak = True
                continue
            # 19/12 (anh #1 22:47, 00:03): vua mo man KHONG tab nao sang - doi hinh game tu ghep, khong phai quan doan 1
            # -> luon cham tab, ke ca quan doan 1
            ctx.tap(LEGION_TABS[legion], ty, wait=1.5)
            # thu that #1 29/11: bam "Doi hinh de xuat" tren tab quan doan DANG DI (trong) -> game xep lai doi, rut linh
            # khoi quan doan 1 (con 60M, 0 linh) -> doc luc chien tab TRUOC, trong thi bo qua, khong bam de xuat
            low = rc.get("legion_min_power", 1_000_000)
            p0 = legion_power(ctx.shot())
            if p0 is not None and p0 < low:                    # tab co the chua tai xong -> doc lai 1 lan
                time.sleep(0.8)
                p0 = legion_power(ctx.shot())
            if p0 is not None and p0 < low:
                log.info("Phan quan Lv.%d: quan doan %s trong / dang di (luc chien %s) - bo qua", lv, legion, p0)
                mark_busy(rec, legion)
                continue
            # chu du an 08/12: LUON bam toi uu ("Doi hinh de xuat") roi moi gui. Man tap ket KHONG co du bao thang:
            # chi khi luc chien khong dat, sau "Xuat chinh" game hoi di tiep hay dung -> march_out bam "Huy"
            p1 = prepare(ctx, rc, rec_pw)
            if p0 and p1 and p1 < p0:                          # de xuat lam YEU di -> lay lai doi hinh da luu cua tab
                ctx.tap(LEGION_TABS[legion], ty, wait=1.5)
            log.info("Phan quan Lv.%d: quan doan %s (bang: toi cap %s), luc chien doi da luu %s, de xuat %s", lv, legion,
                     lvmap.get(legion), p0, p1)
            if use_squad(rc) and not force_weak(rc) and p1 and rec_pw and p1 < int(rec_pw):    # game se hoi va bot luon "Huy" -> bo qua luon
                log.info("Phan quan Lv.%d: quan doan %s thieu luc chien (%s < %s) - khong Xuat chinh", lv, legion, p1, rec_pw)
                r = "weak"
            else:
                r = "weak" if rally_memory.check(ctx, lv, p1) else march_out(ctx, rc, lv)     # 25/12: 3 tuong da thua
            if r == "stamina":
                ctx.back_out(3)
                ctx.ensure_world()
                return 0
            if r == "gone":
                mark_hit(ctx, lv)                              # 26/12: dung chon lai con nay
                ctx.back_out(3)
                ctx.ensure_world()
                return -3                                      # muc tieu bi nguoi khac diet -> tim lai (hunt_level)
            if r == "none":
                ctx.save_debug("rebels_no_march")
                ctx.back_out(3)
                return 0
            if r == "sent":
                break                                          # ve ban do = da xuat chinh
            if r == "weak":
                mark_busy(rec, legion, lv)
                weak = True
                continue                                       # quan doan nay yeu (linh dang di) -> thu quan doan khac
            if r == "unknown":
                log.info("Phan quan Lv.%d: sau Xuat chinh khong ve ban do, khong ro man - khong tinh la da tap ket", lv)
                ctx.save_debug("rebels_after_march")
                ctx.back_out(3)
                ctx.ensure_world()
                return 0
            log.info("Phan quan Lv.%d: quan doan %s khong xuat chinh duoc (dang ban / trong) -> thu quan doan khac",
                     lv, legion)
        else:
            _save(ctx, rec)                                    # R4: nho quan doan ban / yeu cho lan tim sau
            mark_starved(ctx)
            log.info("Phan quan Lv.%d: moi quan doan du cap (%s) %s - khong mo tap ket cap nay", lv, ",".join(cands),
                     "game canh bao luc chien khong dat -> thu cap thap hon" if weak else "dang ban")
            ctx.save_debug("rebels_legions_busy")
            ctx.back_out(3)
            ctx.ensure_world()
            # 18/12: con quan doan khac chi du cap THAP hon (bang) -> thu cap do, khong dung ca buoc
            return -1 if weak or len(cands) < len(lvmap) else 0
        return _rally_sent(ctx, rec, lv, legion, rec_pw, record)
    elif cands:
        legion = legion_no(rec.get("legion") or rc.get("legion", 1))
        ctx.tap(LEGION_TABS[legion], ty, wait=1.5)
        recommend(ctx)                                         # P9-7: "Doi hinh de xuat" TRUOC "Xuat chinh"
        r = "weak" if rally_memory.check(ctx, lv, legion_power(ctx.shot())) else march_out(ctx, rc, lv)
        if r == "sent":
            return _rally_sent(ctx, rec, lv, legion, rec_pw, record)
        if r != "weak":
            if r in ("none", "unknown"):
                ctx.save_debug("rebels_no_march")
            ctx.back_out(3)
            ctx.ensure_world()
            return 0
        won = False                                            # nho cap nay nhu thua, ha cap
        if not won:
            try:                                               # du doan thua -> luu man de doi chieu
                from bot import build
                build.inv_capture(ctx, f"rebels_pred_lv{lv}_q{legion}")
            except Exception as e:                             # anh chan doan khong duoc lam hong buoc
                log.debug("luu anh du doan phan quan loi: %s", e)
            log.info("Phan quan Lv.%d: quan doan %s luc chien khong dat", lv, legion)
    else:
        log.info("Phan quan Lv.%d: khong quan doan nao du cap theo legion_levels %s", lv, rc.get("legion_levels"))
    if not won:
        rec.setdefault("fail", {})[str(lv)] = time.time()
        _save(ctx, rec)
        log.info("Phan quan Lv.%d: quan doan %s KHONG dat luc chien -> bo, nho cap nay", lv, legion)
        ctx.back_out(3)
        ctx.ensure_world()
        return -1
    if not ctx.tap_tpl("rebels/btn_march_out", wait=2.0):
        ctx.save_debug("rebels_no_march")
        ctx.back_out(3)
        return 0
    return _rally_sent(ctx, rec, lv, legion, rec_pw, record)


def pick_tab(rc):
    """(ham thuan) Chu du an 18/12 (#1 2 ngay chi 1 tap ket): may co bang legion_levels (#1) -> chon lai tab quan doan theo
    bang + "Doi hinh de xuat" (luat truoc 16/12); farm giu luat 16/12. rebels.pick_tab true/false de ep; null = tu dong."""
    v = rc.get("pick_tab")
    return bool(rc.get("legion_levels")) if v is None else bool(v)


def busy_ttl(rc):
    """(ham thuan) Phut bo qua 1 cap khi MOI quan doan du cap vua ban / yeu. Chon tab -> table_retry_min (60, thay khoa
    fail_h 12 gio); khong -> busy_ttl_min."""
    return rc.get("table_retry_min", 60) if pick_tab(rc) else rc.get("busy_ttl_min", 30)


def weak_ttl(rc):
    """(ham thuan) Phut nho quan doan thieu luc chien. Tu xep quan: do da het suc (quan bac cao nhat) nen 1 gio sau van yeu
    -> squad_weak_min; khong -> nhu busy_ttl."""
    return rc.get("squad_weak_min", 180) if use_squad(rc) else busy_ttl(rc)


def plain_recommend(rc):
    """(ham thuan) Chu du an 18/12: #1 (may co bang legion_levels) doi hinh mac dinh khong du luc chien Lv.25 / Lv.30 ->
    van KHONG chon tab nhung bam "Doi hinh de xuat" truoc Xuat chinh. rebels.plain_recommend true/false de ep;
    null/thieu = theo co legion_levels hay khong (farm giu luat 16/12: Xuat chinh ngay)."""
    v = rc.get("plain_recommend")
    return bool(rc.get("legion_levels")) if v is None else bool(v)


def plain_march(ctx, rc, rec, lv, rec_pw="", record=True):
    """Chu du an 16/12 (ghi de 08/12 "luon bam de xuat" va chon tab theo legion_levels): man quan doan tap ket -> KHONG
    chon tab, KHONG bam "Doi hinh de xuat", bam Xuat chinh ngay. Du luc chien -> di; game bao luc chien khong du -> Huy,
    nho cap nay (fail) va tra -1 de thang cap thu cap THAP hon."""
    legion = legion_no(rc.get("legion", 1))
    if plain_recommend(rc):                                    # 18/12: #1 bam lai "Doi hinh de xuat"
        recommend(ctx)
    lost = rally_memory.check(ctx, lv, legion_power(ctx.shot()))
    r = "weak" if lost else march_out(ctx, rc, lv)
    if r == "sent":
        return _rally_sent(ctx, rec, lv, legion, rec_pw, record)
    if r == "weak":
        rec.setdefault("fail", {})[str(lv)] = time.time()
        _save(ctx, rec)
        log.info("Phan quan Lv.%d: %s -> ha cap phan quan", lv, "to hop tuong da thua" if lost else
                 "khong du luc chien, Huy")
        ctx.back_out(3)
        ctx.ensure_world()
        return -1
    if r in ("none", "unknown", "busy"):
        log.info("Phan quan Lv.%d: Xuat chinh khong di (%s) - bo luot", lv, r)
        ctx.save_debug(f"rebels_plain_{r}")
    ctx.back_out(3)
    ctx.ensure_world()
    return 0


def use_squad(rc):
    """(ham thuan) 25/12: tu xep quan tung quan doan (bot/squad.py). rebels.squad true/false; null = co legion_levels."""
    v = rc.get("squad")
    return bool(rc.get("legion_levels")) if v is None else bool(v)


def prepare(ctx, rc, rec_pw=""):
    """Tab quan doan vua chon -> doi hinh danh. 25/12: giu bo tuong S + may bay cua tab, chi doi quan (squad.arm).
    KHONG bam "Doi hinh de xuat" khi van yeu: nut do doi ca tuong lan may bay (chu du an 25/12: chi xep quan). -> luc chien | None."""
    if not use_squad(rc):
        recommend(ctx)
        return legion_power(ctx.shot())
    squad.arm(ctx, rc.get("squad_planes") or ())
    return legion_power(ctx.shot())


POTION_POINTS = 10
POTION_LOOKS = 4


def read_stamina(ctx, looks):
    """So the luc tren man quan doan | None. Vua mo man / vua dong bang thuoc game an so -> cham 1 tab moi hien (25/12)."""
    ctx.tap(LEGION_TABS["1"], 424, wait=1.5)
    for k in range(looks):
        have = squad.stamina(ctx.shot())
        if have is not None:
            return have
        if k < looks - 1:
            time.sleep(0.7)
    return None


def stamina_ok(ctx, rc, lv):
    """Man quan doan: du the luc cho 1 tap ket? Thieu -> dung binh DA CO; van thieu -> nho gio hoi du (fact
    rebels_stamina), khong xep quan. Khong doc duoc so -> True (march_out tu xu ly)."""
    have = read_stamina(ctx, 2)
    if have is None or have >= squad.STAMINA_COST:
        return True
    ctx.tap(135, 105, wait=1.6)
    used = stamina_refill(ctx, rc)
    now_has = read_stamina(ctx, 3) if used else None
    # 25/12 (chu du an: "co the dung binh, vi sao khong dung"): #1 06:27, 14:18, 16:54 da uong 2-3 binh roi moi doc khong
    # ra so -> lay so CU, bao "khong con binh" va cho 2 gio. Khong doc duoc -> tinh theo so binh da uong.
    # 25/12 19:47: man quan doan KHONG cap nhat so sau khi uong (van "12/200", that la 42) -> lay so lon hon; uong hut
    # that thi march_out van gap bang Thuoc The Luc va tu xu ly.
    have = max(now_has or 0, have + POTION_POINTS * used)
    if used:
        log.info("Phan quan Lv.%d: dung %d binh the luc -> the luc %d%s", lv, used, have,
                 "" if now_has == have else " (tinh theo so binh, man hien %s)" % now_has)
    if have >= squad.STAMINA_COST:
        return True
    ready = squad.stamina_ready_at(have, time.time())
    if getattr(ctx, "mem", None):
        ctx.mem.set_fact(ctx.dev.idx, "rebels_stamina", {"at": time.time(), "ready": ready})
    log.info("Phan quan Lv.%d: the luc %d < %d, khong du binh (khong Mua) -> cho hoi du luc %s", lv, have,
             squad.STAMINA_COST, time.strftime("%H:%M", time.localtime(ready)))
    return False


def stamina_wait(mem, idx, rc, now=None):
    """Gio du the luc cho tap ket ke tiep neu con phai cho, khong thi None (chi may tu xep quan)."""
    rec = mem.fact(idx, "rebels_stamina") if mem and use_squad(rc) else None
    ready = (rec or {}).get("ready") or 0
    return ready if ready > (now or time.time()) else None


def stamina_refill(ctx, rc):
    """Bang "Thuoc The Luc" dang mo (het the luc tap ket: 30 / lan). Dung binh 10 diem DA CO (nut "Dung", KHONG BAO GIO
    "Mua" - notify.use_potion10) toi da rebels.max_potions binh roi dong bang. -> so binh da dung."""
    from bot.modules import notify
    nc = ctx.cfg.get("notify", {})
    n = 0
    if rc.get("use_potions", nc.get("intel_use_potions", True)):
        # 25/12 19:32 (#1): dung 1 binh -> 29/30, thong bao "10 diem Thuoc The Luc co hieu luc" che nut "Dung" ~2 s -> bot
        # tuong het binh. Nhin lai toi POTION_LOOKS lan roi moi ket luan het.
        looks = 0
        while n < rc.get("max_potions", 3) and looks < POTION_LOOKS:
            if notify.use_potion10(ctx):
                n, looks = n + 1, 0
                ctx.dismiss_reward()
                continue
            looks += 1
            time.sleep(0.7)
    if ctx.find("intel/potion_title"):
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=1.0)
    return n


def force_weak(rc):
    """(ham thuan) 26/12: game canh bao luc chien khong du -> van danh? rebels.force_weak true/false; null = chi tai khoan
    chinh (co bang legion_levels); farm van Huy va ha cap."""
    v = rc.get("force_weak")
    return bool(rc.get("legion_levels")) if v is None else bool(v)


def march_out(ctx, rc, lv, tries=3):
    """Man quan doan: bam Xuat chinh -> 'sent' (roi man quan doan) | 'busy' (van o man: quan doan dang di / trong) |
    'stamina' (het the luc, khong con binh) | 'none' (khong thay nut). Thu that #1 29/11: the luc 11/200 < 30 -> game mo
    bang Thuoc The Luc che man quan doan -> truoc day bot tuong da xuat chinh."""
    if squad.target_gone(ctx.shot()):
        log.info("Phan quan Lv.%d: muc tieu da bi nguoi khac diet (the luc 0) -> khong Xuat chinh, tim lai", lv)
        return "gone"
    for _ in range(tries):
        before = ctx.shot()
        if not ctx.tap_tpl("rebels/btn_march_out", wait=2.0):
            # 19/12 00:04 #1: chu du an bam tay Xuat chinh truoc bot -> man da ve ban do, "Dang tap ket" -> da di
            if ctx.find("common/btn_to_city") and rally_started(ctx):
                log.info("Phan quan Lv.%d: khong con nut Xuat chinh nhung dang tap ket -> da di", lv)
                return "sent"
            log.info("Phan quan Lv.%d: khong thay nut Xuat chinh", lv)
            return "none"
        if ctx.find("intel/potion_title"):
            used = stamina_refill(ctx, rc)
            log.info("Phan quan Lv.%d: het the luc tap ket -> %s", lv,
                     f"dung {used} binh the luc, bam Xuat chinh lai" if used else "khong con binh (khong Mua) - bo")
            if not used:
                return "stamina"
            continue
        img = ctx.shot()
        if weak_dialog(img):
            keep_weak(img, f"{lv}-hoi")
            if force_weak(rc):
                # chu du an 26/12: "cu bam dong y di, de biet thang hay thua thi vao thu xem" (da thu tay: 5 quan doan #1
                # deu thang Lv.25 du game canh bao) - thua thi rally_memory nho to hop tuong, khong danh lai
                log.info("Phan quan Lv.%d: game canh bao luc chien khong du -> van danh (xem thang / thua trong thu)", lv)
                keep_weak(before, lv)
                ctx.tap(*WEAK_OK, wait=2.0)
                img = ctx.shot()
                if weak_dialog(img):
                    log.info("Phan quan Lv.%d: hop canh bao van con sau khi dong y -> Huy", lv)
                    ctx.tap(*WEAK_CANCEL, wait=1.0)
                    return "weak"
                if ctx.find("intel/potion_title"):
                    if not stamina_refill(ctx, rc):
                        return "stamina"
                    continue
                if ctx.wait_for("rebels/legion_title", timeout=1.5):
                    return "busy"
                if same_enemy(img):
                    log.info("Phan quan Lv.%d: con nay da co quan doan cua minh -> khong di, tim con khac", lv)
                    return "gone"
                return "sent" if ctx.find("common/btn_to_city") else "unknown"
            # farm (thu that #1 29/11): "Luc chien khong du ... Muon mien cuong khieu chien khong?" -> "Huy" (nut trai)
            log.info("Phan quan Lv.%d: game bao luc chien khong du (de nghi danh mien cuong) -> Huy", lv)
            keep_weak(before, lv)
            ctx.tap(*WEAK_CANCEL, wait=1.0)
            return "weak"
        if same_enemy(img):
            log.info("Phan quan Lv.%d: con nay da co quan doan cua minh -> khong di, tim con khac", lv)
            return "gone"
        if ctx.wait_for("rebels/legion_title", timeout=1.5):
            return "busy"
        return "sent" if ctx.find("common/btn_to_city") else "unknown"
    return "stamina"


def same_enemy_text(text):
    """(ham thuan) Thong bao "Cung mot ke dich, chi co the tao mot don vi quan doi" (that #1 26/12 13:06: doi 3 toi con
    Co giap doi 2 dang tap ket -> ve ban do, KHONG di)."""
    from bot.buttons import _norm
    t = _norm(text or "")
    return bool(re.search(r"m\w{1,2}t k\w ?d\w{1,2}ch|m\w{1,2}t d\w{1,2}n v\w", t))


def same_enemy(img):
    try:
        return same_enemy_text(game_msg.read(img)[1])
    except Exception:       # noqa: BLE001 - doc thong bao hong khong duoc lam hong buoc
        return False


WEAK_KEEP = 40
WEAK_DIR = Path("logs/inv/rebels_weak")


def keep_weak(img, lv):
    """25/12: #1 doi 90 trieu van bi game che yeu o Lv.25 (de xuat 73 trieu) con doi 84 trieu thi di duoc -> luu anh doi
    hinh NGAY TRUOC Xuat chinh de tim dieu kien that (toi da WEAK_KEEP anh)."""
    try:
        d = WEAK_DIR
        d.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(d / f"{time.strftime('%Y%m%d-%H%M%S')}-lv{lv}.png"), img)
        for old in sorted(d.glob("*.png"))[:-WEAK_KEEP]:
            old.unlink()
    except Exception as e:      # noqa: BLE001 - anh chan doan khong duoc lam hong buoc
        log.debug("luu anh doi yeu loi: %s", e)


LEGION_POWER_ROI = (60, 355, 230, 28)   # so luc chien quan doan canh dau X tren man "Cai dat Quan doan"


def legion_power(img):
    """Luc chien quan doan dang chon (OCR so). -> int | None. Anh thu #1: Odin 220474238, tab dang di thu thap '9'."""
    t = re.sub(r"\D", "", ocr.text(img, LEGION_POWER_ROI, "0123456789", scale=3, psm=7) or "")
    return int(t) if t else None


WEAK_ROI = (40, 415, 460, 90)         # chu hop thoai "Luc chien khong du..." (anh thu #1 29/11)
WEAK_CANCEL = (155, 622)              # nut "Huy" ben trai hop thoai (nut phai = WEAK_OK)
WEAK_OK = (385, 622)                  # nut "Xac nhan" ben phai = van danh


def weak_dialog_text(text):
    """(ham thuan) Chu OCR cua hop thoai luc chien khong du / danh mien cuong."""
    from bot.buttons import _norm
    t = _norm(text)
    # OCR eng meo dau: "Luc" -> "lyc", "khong" -> "kheng", "cuong" -> "cueng" -> can 2/3 dau hieu
    marks = (r"kh\w{1,3}ng du", r"mi\w{1,2}n cu\w{0,3}ng", r"khi\w{1,2}u chi\w{1,2}n")
    return sum(bool(re.search(m, t)) for m in marks) >= 2


def weak_dialog(img):
    return weak_dialog_text(ocr.text(img, WEAK_ROI, psm=6) or "")


def _rally_sent(ctx, rec, lv, legion, rec_pw="", record=True):
    """Da bam Xuat chinh va roi man quan doan -> ghi nhan tap ket. -> 1."""
    rally_memory.sent(ctx, lv)
    mark_hit(ctx, lv)
    ctx.march_sent()
    ctx.ensure_world()
    if not rally_started(ctx):
        log.info("Phan quan Lv.%d: chua thay 'Dang tap ket' tren khung Hanh quan (co the da di / khung an)", lv)
    mark_busy(rec, legion)                     # R4: quan doan vua xuat chinh -> dang di
    if record:
        rec["best"] = max(rec.get("best") or 0, lv)
        rec["legion"] = legion
        _save(ctx, rec)
    log.info("Phan quan Lv.%d (de xuat %s): tap ket 3 phut, quan doan %s xuat chinh%s",
             lv, rec_pw or "?", legion,
             (" [tinh bao]" if not record else "" if rec.get("lvmax") else f" -> lan sau thu Lv.{lv + 1}"))
    ctx.ensure_world()
    return 1


def mark_hit(ctx, lv=None):
    """Con Co giap vua cham da co quan doan cua minh -> nho toa do, khong chon lai trong rebelmap.HIT_S."""
    xy = getattr(ctx, "_rb_tile", None)
    if xy:
        data = rebelmap.load(ctx)
        rebelmap.note(data, xy, lv, time.time(), hit=True)
        rebelmap.save(ctx, data)
        log.info("Phan quan Lv.%s: con o X:%d Y:%d (o %s)", lv, *xy, rebelmap.cell_of(xy))


def tile_at(img, tap):
    """O dat cua con Co giap sap cham (diem cham = 40 px tren nhan ten) | None."""
    try:
        cam = rebelmap.camera(img)
        return rebelmap.tile_of(cam, (tap[0], tap[1] + 40)) if cam else None
    except Exception:       # noqa: BLE001 - khong biet toa do -> lam nhu cu
        return None


def use_map(rc):
    """(ham thuan) 26/12: tu nhay toa do + quet ban do tim Co giap? rebels.map_sweep true/false; null = tai khoan chinh
    (farm danh cap thap, o Tim kiem cua game quanh can cu la du)."""
    v = rc.get("map_sweep")
    return bool(rc.get("legion_levels")) if v is None else bool(v)


def tap_label(ctx, rc, rec, lv):
    """Man ban do: con Co giap cap lv gan giua nhat, chua co quan minh -> cham. -> ket qua try_target | None (khong thay)."""
    data = rebelmap.load(ctx)
    img, _ = wait_target(ctx, (270, 452), 3)
    seen = rebelmap.look(ctx, img, data)
    rebelmap.save(ctx, data)
    ok = [h for h in seen if h[0] == lv and not rebelmap.busy(data, h[1], time.time())]
    if not ok:
        return None
    _, _, (lx, ly) = min(ok, key=lambda h: abs(h[2][0] - 245) + abs(h[2][1] - 496))
    return try_target(ctx, rc, rec, (lx, ly - 40), want=lv)


def from_memory(ctx, rc, rec, lv):
    """Toa do Co giap cap lv da nho -> nhay toi (toi da rebels.map_jumps cho). -> ket qua try_target | None."""
    data = rebelmap.load(ctx)
    for xy in rebelmap.candidates(data, lv, time.time())[:int(rc.get("map_jumps", 3))]:
        log.info("Phan quan Lv.%d: nhay toi toa do da nho X:%d Y:%d (o %s)", lv, *xy, rebelmap.cell_of(xy))
        r = tap_label(ctx, rc, rec, lv) if rebelmap.jump(ctx, xy) is not None else None
        if r is not None and r >= -1:
            return r
        data = rebelmap.load(ctx)
        s = rebelmap.spot_at(data, xy)
        if r is None and s and time.time() - s["seen"] > 60:
            s["miss"] = time.time()
            rebelmap.save(ctx, data)
            log.info("Phan quan Lv.%d: X:%d Y:%d khong con Co giap", lv, *xy)
    return None


def from_sweep(ctx, rc, rec, lv):
    """Quet ban do tu trung tam ra (khong thay thi moi cap 1 lan / luot ghe). -> ket qua try_target | None."""
    done = ctx.__dict__.setdefault("_rb_swept", set())
    if lv in done:
        return None
    ctx.ensure_world()
    for _ in range(2):
        if not rebelmap.sweep(ctx, {lv}, rc.get("sweep_s", 90)):
            done.add(lv)                               # het gio ma khong thay -> luot ghe nay thoi, lan sau quet tiep
            return None
        r = tap_label(ctx, rc, rec, lv)
        if r is not None and r >= -1:
            return r
    return None


RECOMMEND_ROI = (0, 840, 300, 120)      # nut "Doi hinh de xuat" goc trai duoi man "Cai dat Quan doan" (anh rally_*)
MARCH_PANEL_ROI = (0, 120, 260, 160)    # khung "Hanh quan x/y" ben trai ban do (dong "Dang tap ket")


def recommend(ctx):
    """P9-7 (chu du an 2026-11-24, anh rally_doi_hinh_de_xuat_xuat_chinh): man "Cai dat Quan doan" -> bam "Doi hinh de
    xuat" (anh mau dung chung voi dau truong / cuop xe; khong co thi tim theo chu) roi moi "Xuat chinh"."""
    if ctx.tap_tpl("play/btn_arena_recommend", wait=1.5, th=0.85, roi=RECOMMEND_ROI):
        return True
    from bot import buttons
    bs = buttons.with_text(ctx.shot(), r"de\s*xu\w{0,2}t", RECOMMEND_ROI)
    if bs:
        ctx.tap(bs[0].x, bs[0].y, wait=1.5)
        return True
    log.info("Tap ket: khong thay 'Doi hinh de xuat' - giu doi hinh hien tai")
    return False


def rally_started_text(text):
    """Chu khung Hanh quan co 'Dang tap ket' (OCR mat dau) -> True. Ham thuan."""
    from bot import buttons
    t = buttons._norm(text)
    return bool(re.search(r"t\w{0,2}p\s*k\w{0,2}t", t))


def rally_started(ctx):
    """P9-7 (anh rally_dang_tap_ket): sau Xuat chinh, khung Hanh quan hien dong "Dang tap ket" = tap ket da xuat phat."""
    try:
        return rally_started_text(ocr.text(ctx.shot(), MARCH_PANEL_ROI, psm=6))
    except Exception:   # noqa: BLE001 - chi de log
        return False


RALLY_TICKS = (("rebels/chk_3min_off", "o tick 3Phut chua chon"),
               ("rebels/chk_full_start_off", "o tick Du thanh vien se xuat phat chua chon"))


def rally_ticks(ctx):
    """P7-10: bang "Thoi gian tap ket": tick "3Phut" + "Du thanh vien se xuat phat" (anh mau o tick CHUA chon) truoc
    "Xac nhan". Da chon (khong khop mau chua chon) -> khong cham (cham lai se bo chon). Thieu mau -> bo qua em.
    -> so o vua tick."""
    n = 0
    for name, why in RALLY_TICKS:
        if not tplneed.has(ctx.v, name, why):
            continue
        p = ctx.find(name, th=0.85)
        if p:
            ctx.tap(p[0], p[1], wait=0.8)
            n += 1
            if ctx.find(name, th=0.85):
                log.info("Tap ket: tick %s khong an", name.split("/")[-1])
    return n


def join_hq_ok(mem, idx, rc):
    """P7-10: nha chinh < rebels.min_hq_level (15) -> KHONG BAO GIO tham gia tap ket Phan quan Co giap (ke ca khi bat
    join_mech_rally). Khong biet cap nha chinh -> khong."""
    need = int(rc.get("min_hq_level", 0) or 0)
    if need <= 0:       # chu du an 2026-11-28: bo cam tap ket duoi cap 15 - lam theo tien do game
        return True
    hq = mem.fact(idx, "hq_level") if mem is not None else None
    return isinstance(hq, (int, float)) and hq >= need


LADDER = (35, 30, 25, 20, 15, 10, 5, 1)    # chu du an 2026-11-28: danh tu rb35 -> 30 -> 25 ... -> 1


def allowed_levels(rc):
    """(ham thuan) rebels.levels dat (rieng may tren web / config) -> tap cap DUOC PHEP danh; khong dat -> None
    (farm: leo cap tu start_level 1 theo lich su thang, chu du an 02/12)."""
    lv = rc.get("levels")
    return {int(x) for x in lv} if lv else None


def ladder_levels(rc, rec, fail_h=12, tries=4, now=None):
    """Chu du an 2026-11-28: cap Co giap thu lan luot = thang `rebels.levels` (mac dinh 35 30 25 ... 1) TU CAO XUONG,
    bo cap vua du doan thua trong fail_h gio. Co bang quan doan -> cap (`legion_levels`, vd #1: quan doan 1 -> 30, 2-5 -> 25) ->
    khong thu cap cao hon quan doan manh nhat. -> [cap...] (<= tries phan tu)."""
    ladder = [int(x) for x in (rc.get("levels") or LADDER)]
    ll = rc.get("legion_levels") or {}
    top = max((int(v) for v in ll.values()), default=None)
    out = []
    for lv in sorted(set(ladder), reverse=True):
        if top is not None and lv > top:
            continue
        if top is not None and level_blocked(rc, rec, lv, now, busy_ttl(rc), weak_ttl(rc)):
            continue                # R4: moi quan doan du cap nay vua ban / yeu -> khong ton luot tim
        memo = top is not None and pick_tab(rc)    # 16/12: khong chon tab -> cap vua khong du luc chien bo fail_h
        if memo or target_ok({"fail": rec.get("fail", {})}, lv, fail_h, now):
            out.append(lv)          # co legion_levels + chon tab: tri nho quyet dinh, khong loc 'du doan thua' cu
        if len(out) >= max(1, tries):
            break
    return out


def can_attack_soon(mem, idx, rc, now=None, within_s=3600):
    """24/12 (#1 21:17 Lv.30 + Lv.25 deu bi khoa 12 gio, thu thap van de danh 1 quan doan): trong within_s giay toi con cap
    nao duoc thu khong? Co bang legion_levels -> luon True (cap chi nghi table_retry_min phut; luat 19/12 giu doi manh nhat)."""
    if rc.get("legion_levels"):        # 25/12: het the luc, qua within_s moi hoi du -> khong giu doi manh nhat o nha
        return (stamina_wait(mem, idx, rc, now) or 0) <= (now or time.time()) + within_s
    rec = (mem.fact(idx, "rebels_levels") or {}) if mem else {}
    at, fail_h = (now or time.time()) + within_s, rc.get("fail_h", 12)
    if rc.get("levels"):
        return bool(ladder_levels(rc, rec, fail_h, rc.get("search_tries", 4), at))
    return bool(search_levels(rec, rc.get("start_level", 10), fail_h, rc.get("search_tries", 3), at))


def legions_for(rc, lv):
    """Quan doan dung cho cap lv: bang `legion_levels` (ten -> cap cao nhat da thang) -> quan doan YEU NHAT van du, roi
    manh dan; khong co bang -> [quan doan da nho / mac dinh] (None = dung quan doan nho trong rec)."""
    ll = rc.get("legion_levels") or {}
    if not ll:
        return [None]
    ok = [(int(v), int(legion_no(k)), legion_no(k)) for k, v in ll.items() if int(v) >= lv]
    return [k for _, _, k in sorted(ok)]


def search_levels(rec, start=10, fail_h=12, tries=3, now=None):
    """P5-2: cac cap thu lan luot trong 1 luot: cap pick_level roi ha dan (bo cap vua du doan thua). Truoc day moi
    luot chi thu 1 cap -> du doan thua Lv.10 la ca luot tra 0 (4/4 lan 21-22/11). -> [cap...] (<= tries phan tu)."""
    lv = pick_level(rec, start, fail_h, now)
    out = []
    while lv >= 1 and len(out) < max(1, tries):
        if target_ok(rec, lv, fail_h, now):
            out.append(lv)
        lv -= 1
    return out


def first_valid(levels, rec, step):
    """Ham thuan 05/12 (#4: thang cap 1 -> moi luot tim cap 2 khong ton tai): o Cap Co giap chi co 1, 5, 10...; cap
    thu thach moi (best + 1) -> cap hop le KE TIEP (2 -> 5) thay vi ha ve cap vua thang."""
    from bot.modules.gather import snap_up
    if step <= 1 or not levels:
        return list(levels)
    best = int(rec.get("best") or 0)
    lv0 = levels[0]
    if best and lv0 > best:
        return [snap_up(lv0, step)] + [lv for lv in levels[1:]]
    return list(levels)


def snap_levels(levels, step):
    """Ham thuan P12-4: cap muon tim -> cap o 'Cap' nhan duoc (boi so cua step, giu thu tu, bo trung)."""
    from bot.modules.gather import snap_level
    out = []
    for lv in levels:
        s_ = snap_level(lv, step)
        if s_ not in out:
            out.append(s_)
    return out


def no_idle(ctx):
    """Het quan doan ranh THAT (doc lai tren ban do) -> True + ghi rebels_starved: thu thap de danh 1 quan doan cho phan
    quan tu nay toi het ngay (gather.rebels_reserve). 18/12 #1 21:15: so cu trong tri nho 5/5 -> runner bo buoc, 8 s sau
    tren ban do la 4/5 va thu thap gui not quan doan 1; cho bo do cung khong ghi starved nen khong bao gio de danh."""
    ctx.ensure_world()                      # o thanh pho khong co khung Hanh quan -> march_full dung so cu
    if not ctx.march_full():
        return False
    mark_starved(ctx)
    return True


def mark_starved(ctx):
    """Phan quan thieu quan doan -> thu thap de danh 1 quan doan toi het ngay (gather.rebels_reserve)."""
    mm = getattr(ctx, "mem", None)
    if mm:
        mm.set_fact(ctx.dev.idx, "rebels_starved", time.time())


def top_legion(rc):
    """(ham thuan) Quan doan manh nhat theo bang legion_levels -> '1'..'5' | None (khong co bang)."""
    ll = rc.get("legion_levels") or {}
    if not ll:
        return None
    return str(min((-int(v), int(legion_no(k))) for k, v in ll.items())[1])


def attack(ctx):
    """Tu mo 1 tap ket danh Phan quan Co giap tren ban do. -> 1 neu da Xuat chinh, 0 neu khong."""
    rc = ctx.cfg.get("rebels", {})
    if not rc.get("attack", True) or not tplneed.has(ctx.v, "rebels/label_mech", "nhan ten Co giap tren ban do"):
        return 0
    try:
        rally_memory.settle(ctx)                       # 25/12: bao cao tran truoc -> nho to hop tuong thua
    except Exception as e:
        log.warning("Doc bao cao phan quan loi: %s", e)
    wait = stamina_wait(getattr(ctx, "mem", None), ctx.dev.idx, rc)
    if wait:
        log.info("Phan quan: chua du the luc tap ket - cho toi %s", time.strftime("%H:%M", time.localtime(wait)))
        return 0
    from bot import scheduler
    if scheduler.home_until(getattr(ctx, "mem", None), ctx.dev.idx, time.time()):
        log.info("Phan quan: vua bi tan cong - giu quan o nha")     # truoc no_idle: khong ghi rebels_starved
        return 0
    if no_idle(ctx):
        log.info("Phan quan: het quan doan ranh - khong mo tap ket")
        return 0
    m, rec = _mem(ctx)
    ll = rc.get("legion_levels") or {}
    if ll:
        rec["lvmax"] = max(int(v) for v in ll.values())
        if drop_stale_busy(rec, ctx.read_marches(), busy_ttl(rc)):
            log.info("Phan quan: da co quan doan ve -> bo tri nho 'dang ban', nhin lai tung quan doan")
            _save(ctx, rec)
    ctx.ensure_world()
    time.sleep(1.0)
    img = ctx.shot()
    near = sorted(ctx.v.find_all(img, "rebels/label_mech", th=0.75, roi=(0, 120, 540, 700)),
                  key=lambda p: abs(p[0] - 270) + abs(p[1] - 480))
    if use_map(rc) and near:
        data = rebelmap.load(ctx)                             # 26/12: con doi khac dang tap ket -> khong cham lai
        near = [p for p in near if not (tile_at(img, (p[0], p[1] - 40)) and
                                        rebelmap.busy(data, tile_at(img, (p[0], p[1] - 40)), time.time()))]
    for lx, ly, _ in near[:4]:
        r = try_target(ctx, rc, rec, (lx, ly - 40))           # than co giap nam tren nhan ten
        if r >= 0:
            return r
    if rc.get("levels") or rc.get("legion_levels"):     # 28/11: thang cap co dinh tu cao xuong
        levels = ladder_levels(rc, rec, rc.get("fail_h", 12), rc.get("search_tries", 4))
    else:
        levels = search_levels(rec, rc.get("start_level", 10), rc.get("fail_h", 12), rc.get("search_tries", 3))
    step = rec.get("step") or int(rc.get("level_step", 1) or 1)   # 11/12: o Cap Co giap chi nhan 1, 5, 10 ... 35 -> biet san, khong cho hoc
    if step > 1 and not getattr(ctx, "level_step", None):
        ctx.level_step = step
    levels = first_valid(levels, rec, getattr(ctx, "level_step", 1) or 1)
    tried = set()
    for lv in levels:
        snapped = snap_levels([lv], getattr(ctx, "level_step", 1) or 1)[0]
        if snapped in tried:       # P12-4: buoc 5 -> cap 9/8/7 deu la 5 -> khong tim lai cung cap
            log.info("Phan quan: cap %d = cap %d (buoc %s) da thu - bo", lv, snapped, ctx.level_step)
            continue
        tried.add(snapped)
        if use_map(rc):
            r = from_memory(ctx, rc, rec, lv)
            if r is not None and r >= 0:
                return r
            if r == -1:                                 # thay con cap nay nhung khong doi nao danh duoc -> cap thap hon
                continue
            ctx.ensure_world()
        r, p = hunt_level(ctx, rc, rec, lv)
        if use_map(rc) and r <= -2 and p is not False:
            r2 = from_sweep(ctx, rc, rec, lv)
            if r2 is not None and r2 >= 0:
                return r2
        if (getattr(ctx, "level_step", 1) or 1) > 1 and rec.get("step") != ctx.level_step:
            rec["step"] = ctx.level_step               # nho buoc o Cap Co giap cho lan sau
            _save(ctx, rec)
        tried.add(snap_levels([lv], getattr(ctx, "level_step", 1) or 1)[0])
        if p is False:                                  # o tim kiem hong -> cap khac cung vay
            break
        if not p:
            log.info("Phan quan: tim kiem cap %d khong ra muc tieu", lv)
            continue
        if r >= 0:
            return r
    if not near and not levels:
        log.info("Phan quan: khong con cap nao de thu (cap vua du doan thua dang cho %s gio)", rc.get("fail_h", 12))
    return 0


def label_tap(labels, p, r=110):
    """(ham thuan) Nhan ten "Co giap" gan diem giua man nhat (than nam ~40 px tren nhan) -> diem cham | None.
    18/12 (#1 4/6 lan tim xong cham diem co dinh trung o dat trong): co nhan thi cham theo nhan."""
    near = [(abs(x - p[0]) + abs(y - 40 - p[1]), x, y - 40) for x, y, *_ in labels]
    near = [q for q in near if q[0] <= r]
    return min(near)[1:] if near else None


def wait_target(ctx, p, timeout=5.0):
    """Sau "Tim kiem": cho ban do BAY TOI noi va Co giap hien ra (nhan ten gan giua man) roi moi cham. 18/12 21:43 (#1,
    anh logs/inv/rebels_miss): cham sau ~1 s khi camera con o can cu minh -> trung o dat trong. -> (khung, diem | None)."""
    t_end = time.time() + timeout
    while True:
        img = ctx.shot()
        at = label_tap(ctx.v.find_all(img, "rebels/label_mech", th=0.75, roi=(120, 340, 300, 270)), p)
        if at or time.time() >= t_end:
            return img, at
        time.sleep(0.5)


def hunt_level(ctx, rc, rec, lv):
    """Tim Co giap cap lv roi cham. -> (r, p): p = ket qua search_target (None / False = khong co / o tim hong), r nhu
    try_target. Cham trung o dat trong / roi khoi ban do -> VE LAI ban do va TIM LAI (toi miss_retries lan): truoc 18/12
    bot cham tiep tren man thanh pho."""
    from bot.modules import gather
    nudge = ctx.cfg.get("gather", {}).get("nudge_map", True)
    r, p = -2, None
    for k in range(1 + int(rc.get("miss_retries", 2))):
        if k:
            log.info("Phan quan Lv.%d: cham truot -> ve ban do, tim lai (lan %d)", lv, k)
            ctx.ensure_world()
        p = search_target(ctx, lv)
        if not p:
            return -2, p
        log.info("Phan quan: tim kiem cap %d -> toi muc tieu", lv)
        if k and nudge:
            gather.nudge_map(ctx)                    # lan truoc o trong: ban do co the chua tai vat
        before, at = wait_target(ctx, p, rc.get("target_wait_s", 5))
        if use_map(rc) and at:
            xy, data = tile_at(before, at), rebelmap.load(ctx)
            rebelmap.look(ctx, before, data)                  # nho moi con dang thay
            rebelmap.save(ctx, data)
            if xy and rebelmap.busy(data, xy, time.time()):
                log.info("Phan quan Lv.%d: con gan can cu nhat (X:%d Y:%d) da co quan minh -> tim con khac", lv, *xy)
                return -5, p
        taps = ([at] if at else []) + [p, (p[0], p[1] + 12), (p[0], p[1] - 12)]
        if nudge and not k:
            taps += [None, p, (p[0], p[1] + 12)]     # None: ban do chua tai Co giap -> keo nhe roi cham lai
        for i, tap in enumerate(taps):
            if i and not ctx.find("common/btn_to_city"):
                break                                # khong con o ban do -> khong cham mu, tim lai
            if tap is None:
                gather.nudge_map(ctx)
                mapwait.wait(ctx, timeout=3)
                continue
            r = try_target(ctx, rc, rec, tap, want=lv)
            if r >= -1:                              # -1: popup mo duoc nhung bo -> sang cap thap hon
                return r, p
            if r == -3:
                break
        _save_miss(ctx, before, lv)
    ctx.ensure_world()                               # cap ke tiep phai tim tu ban do
    return r, p


def _save_miss(ctx, img, lv):
    """Khung truoc khi cham truot -> logs/inv/rebels_miss/ (giu 40 anh) de doi chieu vi tri Co giap."""
    try:
        d = Path("logs/inv/rebels_miss")
        d.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(d / f"{time.strftime('%Y%m%d-%H%M%S')}-i{ctx.dev.idx}-lv{lv}.png"), img)
        for f in sorted(d.glob("*.png"))[:-40]:
            f.unlink(missing_ok=True)
    except Exception as e:                           # anh chan doan khong duoc lam hong buoc
        log.debug("luu anh cham truot loi: %s", e)


def try_target(ctx, rc, rec, tap, want=None):
    """Cham 1 muc tieu -> 1 xuat chinh | 0 dung han (loi man hinh) | -1 popup mo nhung bo | -2 khong mo duoc popup |
    -3 trung o dat trong / can cu (menu ban do da dong)."""
    menus = getattr(ctx, "_menu_closed", 0)
    ctx._rb_tile = tile_at(ctx.shot(), tap)
    ctx.tap(tap[0], tap[1], wait=1.8)
    mapwait.wait_popup(ctx, ("rebels/popup_title",), th=0.8)      # 18/12: bang hien tre
    img = ctx.shot()
    if getattr(ctx, "_menu_closed", 0) != menus:
        return -3
    title = ctx.v.find(img, "rebels/popup_title", th=0.8)
    if not title:
        ctx.close_popups(1)
        return -2
    return popup_target(ctx, rc, rec, img, title, want)


def popup_target(ctx, rc, rec, img, title, want=None, climb=True):
    """Popup "Phan quan Co giap Lv.N" dang mo -> 1 xuat chinh | 0 dung han | -1 bo muc tieu nay.
    P13m: bang chi co "Tim kiem" ("Toi da co the tan cong ... cap N") -> leo cap (mainquest.npc_search) toi bang co
    "Tap ket tan cong" roi xet lai (1 lan)."""
    from bot.modules import mainquest
    hit = mainquest.npc_popup(img, ctx.v)
    if hit and hit[0] == "search":
        if climb and mainquest.npc_search(ctx, goal="rally"):
            img = ctx.shot()
            title = ctx.v.find(img, "rebels/popup_title", th=0.8)
            if title:
                return popup_target(ctx, rc, rec, img, title, climb=False)
        ctx.tap_first(["common/btn_close", "common/btn_x"], wait=0.8)
        return -1
    lv = popup_level(img, title)
    al = allowed_levels(rc)
    if al and lv not in al:
        # chu du an 02/12 (#1 tap ket Lv.20 4 lan/ngay du da cho 25, 30): rebels.levels = cap DUOC PHEP, moi duong
        # (Co giap thay san tren ban do, o tim kiem, leo cap) - cap khac / khong doc duoc -> khong danh
        log.info("Phan quan Lv.%s: bo (chi duoc danh cap %s - rebels.levels)", lv, sorted(al, reverse=True))
        ctx.tap_first(["common/btn_close", "common/btn_x"], wait=0.8)
        return -1
    rec_pw = popup_power(img, title)
    if lv is None or not target_ok(rec, lv, rc.get("fail_h", 12)):
        # P10-3: ly do THAT (live3 log "cap da thang cao nhat None" gay hieu nham: thuc ra o Cap khong doi -> lai ra
        # Lv.10 vua du doan thua). Ha cap KHONG doi hoi lich su thang (target_ok: best None -> moi cap duoc).
        log.info("Phan quan Lv.%s: bo (%s)", lv, target_why(rec, lv, rc.get("fail_h", 12), want))
        ctx.tap_first(["common/btn_close", "common/btn_x"], wait=0.8)
        return -1
    r = launch_rally(ctx, rc, rec, lv, rec_pw)
    return r if r in (0, 1, -3) else -1


def rallies_left(ctx):
    """So tap ket con duoc mo trong lan ghe nay: may co bang legion_levels -> so luot con lai trong ngay (daily_target),
    toi da so quan doan trong bang; farm -> 1."""
    rc = ctx.cfg.get("rebels", {})
    ll = rc.get("legion_levels") or {}
    if not ll:
        return 1
    try:
        from bot import scheduler
        done = scheduler.rebels_done_today(ctx.mem, ctx.dev.idx, None, scheduler.sched_cfg(ctx.cfg)["daily_reset_utc"])
    except Exception as e:
        log.debug("rallies_left: %s", e)
        return 1
    return min(len(ll), max(1, int(rc.get("daily_target", 5)) - done))      # goi rieng khi da du luot -> van 1 lan


def run(ctx):
    """Tu mo tap ket (TK du manh, chu du an 2026-11-21) roi tham gia tap ket cua lien minh neu con doi."""
    n = 0
    try:
        for _ in range(rallies_left(ctx)):         # 25/12: moi lan ghe gui HET cac quan doan du suc (truoc day 1 doi)
            r = attack(ctx)
            n += max(r or 0, 0)
            if not r or r < 0:
                break
    except Exception as e:
        log.warning("Phan quan tu tap ket loi: %s", e)
        ctx.save_debug("rebels_attack_err")
    ctx.ensure_city()
    return n
