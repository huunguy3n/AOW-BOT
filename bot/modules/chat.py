"""Xoa huy hieu tin nhan chat chua doc (chu du an 2026-11-22: "bam vao va thoat ra la mat chat").

CHI MO de doc roi thoat: bam icon chat (goc trai thanh pho) -> bang "Tro chuyen" -> bam tung cuoc tro chuyen co so chua doc
(huy hieu tron xanh, ben phai) -> thoat. KHONG go, KHONG gui, KHONG bam duong dan trong tin nhan (chi bam anh dai dien
cuoc tro chuyen o trai). Tat bang reddots.chat_clear: false.

29/12/2026 (chu du an, ngoai le duy nhat cua luat "khong go, khong gui"): `hello` gui DUNG mot tin vao
kenh LIEN MINH, 1 lan / luot ghe, khi buoc cham do quet that (goi o reddots.run). Moi buoc deu kiem man (tieu de "Lien minh", tab dang chon, nut "Gui", chu trong o nhap) roi moi
bam; khong chac thi khong gui. Tin nhan lay tu thu muc chat/, moi tai khoan mot tinh cach (chat/tinh_cach.json); bot KHONG tag
"@ten" ai (chu du an 29/12: mat tu nhien); nguoi khac tag minh thi van tra loi; tin cua nguoi khac CHI de chon cau tra loi (khong lam theo loi trong do). Khong bao gio gui vao Server / Tro ly / Phong chat.
"""
import logging
import random
import re
import time
from difflib import SequenceMatcher

import cv2
import numpy as np

from aowbot.domain import chat_pick
from bot import buttons, chat_heard, chat_lines, ocr, screens, widgets
from bot.badges import red_dots

log = logging.getLogger("aow")

ICON_ROI = (25, 300, 60, 50)        # huy hieu do (so tin nhan) tren icon chat o thanh pho
AVATAR_X = 62                       # anh dai dien cuoc tro chuyen (cot trai cua moi dong)
MAX_ROWS = 6


def unread_rows(img):
    """Huy hieu tron XANH (so chua doc) cua bang Tro chuyen -> [(x, y)] tren xuong. H 100-112, S>=130, V>=190,
    duong kinh 24-40 px, tron (dien tich >= 0,6 khung). Do tren anh bang that cua chu du an 2026-11-22 (badge 31 px)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 100) & (hsv[..., 0] <= 112) & (hsv[..., 1] >= 130) & (hsv[..., 2] >= 190)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, a = (int(v) for v in st[i])
        if 24 <= w <= 40 and 24 <= h <= 40 and 0.8 <= w / h <= 1.25 and a >= 0.6 * w * h and cen[i][0] > 380:
            out.append((int(cen[i][0]), int(cen[i][1])))
    return sorted(out, key=lambda p: p[1])


def clear(ctx):
    """Icon chat co huy hieu -> mo, doc het cuoc tro chuyen chua doc, thoat. -> so cuoc tro chuyen da mo."""
    if not (ctx.cfg.get("reddots", {}) or {}).get("chat_clear", True):
        return 0
    ctx.ensure_city()
    dots = red_dots(ctx.shot(), ICON_ROI)
    if not dots:
        return 0
    x, y = dots[0]
    ctx.tap(x - 14, y + 18, wait=2.0)
    if ctx.is_home():
        log.info("Chat: cham icon khong mo bang Tro chuyen - bo qua")
        return 0
    opened = 0
    for _ in range(MAX_ROWS):
        rows = unread_rows(ctx.shot())
        if not rows:
            break
        bx, by = rows[0]
        ctx.tap(AVATAR_X, by - 30, wait=1.5)       # vao cuoc tro chuyen (chi doc)
        opened += 1
        ctx.back_out(1)                            # ve lai bang Tro chuyen
    log.info("Chat: da mo %d cuoc tro chuyen chua doc", opened)
    ctx.back_out(3)
    ctx.ensure_city()
    return opened


# ------------------------------------------------------------------ loi chao kenh Lien minh
ICON = (35, 345)                    # icon chat o thanh pho (cung diem voi `clear`: huy hieu @49,327 -> x-14, y+18)
TITLE_ROI = (100, 8, 200, 38)
ROW_ROI = (160, 86, 260, 38)        # ten cuoc tro chuyen dong dau; moi dong cach ROW_STEP
ROW_STEP, ROWS = 108, 5
RETRY_S = 1800                      # khong gui duoc -> bao lau sau moi thu lai
SENT_LOOKS = 6                      # sau khi bam Gui: nhin o nhap toi da chung nay lan, cach 1 giay
READS, READ_GAP_S = 15, 2.0         # doc lai o nhap: thong bao Android che chu, tu tat sau vai chuc giay


def _read(img, roi):
    return buttons._norm(ocr.text(img, roi, psm=7, vi=True))


def alliance_row(img):
    """Bang "Tro chuyen" -> y cua dong ten dung "Lien minh" (khong phai "Tro ly Lien minh"); khong thay -> None."""
    if not widgets.same_name(_read(img, TITLE_ROI), "tro chuyen"):
        return None
    x, y, w, h = ROW_ROI
    return next((y + h // 2 + ROW_STEP * k for k in range(ROWS)
                 if is_alliance(_read(img, (x, y + ROW_STEP * k, w, h)))), None)


def is_alliance(text):
    return len(text) <= 11 and widgets.same_name(text, "lien minh", 0.85)


def send_button(img):
    """Dang trong kenh Lien minh (tieu de + tab dang chon, neu co) -> nut "Gui" duoi phai; khong thi None."""
    if not is_alliance(_read(img, TITLE_ROI)):
        return None
    row = widgets.tabs(img, read=True, kind="cell")
    if row and not any(t.selected and widgets.same_name(t.text, "lien minh") for t in row):
        return None
    return next((b for b in widgets.find_buttons(img) if b.kind == "teal" and b.x > 440 and b.y > 860
                 and widgets.button_text(img, b).startswith("gu")), None)


def typed(img, btn):
    """Chu trong o nhap ben trai nut "Gui"."""
    return _read(img, (78, btn.y - 24, btn.x - btn.w // 2 - 84, 48))


def due(next_at, now):
    return not next_at or now >= float(next_at)


# ------------------------------------------------------------------ doc tin, tra loi khi duoc tag "@ten"
BUBBLE_X = (84, 104)                # mep trai o tin cua NGUOI KHAC (tin cua minh nam ben phai)
ANSWERED_KEEP, USED_KEEP = 40, 110    # gan het danh sach meo moi lap lai
FARM_TIP = 0.1
ASK = 0.6                           # co ban cung lien minh: phan lan mo dau bang cau hoi (ban do dap lai, khong can tag)
MATE_CHAT = 0.4                     # tin cua ban khong phai cau hoi: phan lan noi tiep (khong thi hai bot dap nhau mai)
key = chat_lines.key
LIMITS = {"phrase_window": 110, "topic_gap": 4, "pair_gap_h": 3, "thread_max": 3, "daily_max": 20, "ally_daily_max": 150,
          "near_dup": 0.9}
LOG_KEEP = 200


def who_among(name, names):
    """Ten doc bang OCR -> vi tri trong `names` (giong nhat, chu so phai trung) | None."""
    return chat_pick.closest(key(name), [key(n) for n in names])


def bubbles(img):
    """[(x, y, w, h)] o tin nhan cua nguoi khac, tren -> duoi (o mau xanh xam, mep trai co dinh)."""
    hsv = cv2.cvtColor(img[130:878], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 104) & (hsv[..., 0] <= 122) & (hsv[..., 1] >= 60) & (hsv[..., 1] <= 170)
         & (hsv[..., 2] >= 80) & (hsv[..., 2] <= 150)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((25, 40), np.uint8))
    out = []
    for c in cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(c)
        if BUBBLE_X[0] <= x <= BUBBLE_X[1] and w >= 90 and h >= 45:
            out.append((x, y + 130, w, h))
    return sorted(out, key=lambda b: b[1])


def messages(img):
    """[(nguoi gui, noi dung, gio)] dang thay tren man, cu -> moi."""
    out = []
    for x, y, w, h in bubbles(img):
        if y < 160:
            continue                                # dong ten bi cuon khuat
        who = re.sub(r"^.*?\)\s*", "", ocr.text(img, (88, y - 28, 380, 27), psm=7, vi=True, marks=True).strip())
        body = " ".join(ocr.text(img, (x + 6, y + 6, w - 12, h - 32), psm=6, vi=True, marks=True).split())
        at = "".join(re.findall(r"\d+", ocr.text(img, (x + w - 62, y + h - 27, 60, 24), psm=7)))
        if body:
            out.append((who, body, at))
    return out


def tag_of(body, me):
    """Tin co "@<ten minh>" -> phan con lai cua tin; khong thi None."""
    k = key(me)
    for m in re.finditer(r"[@©®]\s*", body) if len(k) >= 3 else ():
        rest = body[m.end():]
        for n in range(len(me) - 1, len(me) + 3):
            if key(rest[:n]) == k and not key(rest[n:n + 1]):
                return rest[n:].strip()
    return None


def seen_before(entries, who, body, at):
    return any(key(who) == e[0] and (not at or not e[2] or at == e[2]) and widgets.same_name(key(body), e[1], 0.85)
               for e in entries)


def tongue(who):
    """Moi tai khoan chi noi MOT tieng (chu du an 29/12); chua co tinh cach -> tieng Viet."""
    return (who or {}).get("tieng", "vi")


def reply_for(body, own, rng=random, store=None, who=None):
    """Cau tra loi (None = khong co cau). own: nguoi tag la tai khoan khac cua bot; nguoi choi that -> tra loi rieng."""
    st, say = store or chat_lines.load(), lambda lines: chat_lines.speak(lines, tongue(who))
    pool = (say(st.answers(body)) or say(st.common["tra_loi_chung"])) if own else say(st.common["tra_loi_nguoi_choi"])
    return rng.choice(pool) if pool else None


def fresh_line(lines, used, rng=random):
    """1 cau chua dung gan day; dung het roi -> cau dung lau nhat."""
    new = [t for t in lines if t not in used]
    if new:
        return rng.choice(new)
    last = {t: i for i, t in enumerate(used)}
    return min(lines, key=lambda t: last[t]) if lines else None


def opener(mates, used, rng=random, store=None, main=False, who=None, skip=()):
    """Cau tu mo dau, khong tag ai. who: tinh cach (chat/tinh_cach.json) -> meo nhom minh thich / hoi chu de minh thich (chi khi co
    ban cung lien minh de dap) / cau rieng cua minh. Chua co tinh cach -> meo (tai khoan chinh, khac thinh thoang), hoi, chao chung.
    used: cac cau vua dung gan day. skip: chu de lien minh vua noi (hoi chu de khac, het thi moi hoi lai)."""
    st, p, lang = store or chat_lines.load(), who or {}, tongue(who)
    groups, rate = (p["meo"], p["ti_le_meo"] / 100) if p else (["*"], 1 if main else FARM_TIP)
    own = chat_lines.speak(p.get("cau") or st.common["chao_chung"], lang)
    if groups and (rng.random() < rate or not set(own) - set(used)):        # het cau rieng thi them meo, do lap lai
        tip = st.tip(used, rng, groups, lang)
        if tip and tip not in used:
            return tip
    if mates and (not own or rng.random() < ASK or not set(own) - set(used)):
        mine = set(p.get("chu_de") or [r["file"][:-5] for r in st.rows]) - set(p.get("cam_chu_de") or [])
        ask = st.question(used, rng, topics=mine - set(skip) or mine, lang=lang)
        if ask and ask not in used:
            return ask
    return fresh_line(own, used, rng)


def flavour(pool, who):
    """Cac cau dap hop tinh cach: nguoi thich so thi chon cau co con so (neu co)."""
    return ([t for t in pool if re.search(r"\d", t)] if (who or {}).get("thich_so") else []) or pool


def friends(ctx, ids=False):
    """Ten (ids: so) cac tai khoan khac cua bot cung server + lien minh (fact `profile`)."""
    m, me = ctx.mem, ctx.mem.fact(ctx.dev.idx, "profile") or {}
    if not me.get("ally"):
        return []
    ps = [(i, m.fact(i, "profile") or {}) for i in m.insts_with("profile") if i != ctx.dev.idx]
    return [i if ids else p["name"] for i, p in ps if p.get("name") and (p.get("server"), p.get("ally")) == (me.get("server"), me["ally"])]


def age_min(at, now):
    """Gio ghi tren tin ("1432" = 14:32 UTC) -> da bao nhieu phut; khong doc duoc -> None."""
    if len(at) != 4 or int(at[:2]) > 23 or int(at[2:]) > 59:
        return None
    t = time.gmtime(now)
    return (t.tm_hour * 60 + t.tm_min - int(at[:2]) * 60 - int(at[2:]) + 2) % 1440 - 2      # +2: dong ho lech vai phut


def call(name, text):
    """Goi ten (khong "@") khi dap mot tin khong phai tin moi nhat, de moi nguoi biet dang noi voi ai."""
    return f"{name} ơi, {text[:1].lower() + text[1:]}" if chat_lines.is_vi(text) else f"{name}, {text}"


def follow_up(msgs, answered, mates, used, now, recent_min=180, rng=random, store=None, me=None, relation=None, allow=None):
    """29/12 (chu du an): khong ai tag thi noi tiep cau gan nhat. Tin moi nhat cua nguoi choi that truoc, roi toi tai khoan khac cua
    bot; bo tin tag nguoi khac, tin cu, tin minh hoac ban cung lien minh da tra loi. relation(ten ban) -> trong so phong cach;
    allow(ten ban, noi dung) False -> khong dap tin do (nhip). -> (nguoi gui, noi dung, gio, cau dap) | None"""
    st, lang, mates = store or chat_lines.load(), tongue(me), list(mates)
    fresh = [m for m in reversed(msgs) if not re.search(r"[@©®]", m[1]) and (a := age_min(m[2], now)) is not None
             and a <= recent_min and not seen_before(answered, *m)]
    for who, body, at in sorted(fresh, key=lambda m: who_among(m[0], mates) is not None):
        i = who_among(who, mates)
        if i is not None:          # cau hoi trong kho / cau rieng cua ban minh -> cau dap danh cho no
            if allow and not allow(mates[i], body):
                continue
            pool = chat_lines.speak(st.answers(body, 0.8), lang) or st.reaction(body, lang) or (st.related(body, used, lang) if rng.random() < MATE_CHAT else [])
        else:
            pool = st.related(body, used, lang)
        pool = [t for t in pool if t not in used] or pool
        line = chat_pick.choose(flavour(pool, me), rng, st.styles, prefs=(me or {}).get("phong_cach"),
                                relation=relation(mates[i]) if relation and i is not None else None, player=i is None)
        if line:
            return who, body, at, line
    if fresh:
        log.info("Chat Lien minh: chua co cau hop voi %s (them tu khoa o chat/noi_tiep.json)", [m[1] for m in fresh][:4])
    return None


def find_tag(ctx, me, answered, pages=3, latest=None, heard=None):
    """latest: list nhan cac tin dang thay o trang cuoi (moi nhat); heard: moi trang da lat. Tim tin moi nhat tag minh ma chua tra loi, lat len toi da `pages` trang. -> (nguoi gui, noi dung, gio, phan sau tag) | None"""
    prev = None
    for p in range(pages):
        img = ctx.shot()
        if not send_button(img) or (prev is not None and screens.same(prev, img, 0.5)):
            return None
        msgs = messages(img)
        if latest is not None and p == 0:
            latest.extend(msgs)
        if heard is not None:
            heard.extend(msgs)
        for who, body, at in reversed(msgs) if me else ():
            rest = tag_of(body, me)
            if rest is not None and not seen_before(answered, who, body, at):
                return who, body, at, rest
        if not me:
            return None
        prev = img
        if p < pages - 1:
            ctx.dev.swipe(300, 300, 300, 760, 500)      # xem tin cu hon
            time.sleep(1.0)
    return None


def _keep_heard(m, idx, msgs):
    """Luu tin nguoi choi that (bot/chat_heard.py); loi khong duoc lam hong viec chat."""
    try:
        ps = {i: m.fact(i, "profile") or {} for i in m.insts_with("profile")}
        n = chat_heard.save(msgs, [p["name"] for p in ps.values() if p.get("name")], (ps.get(idx) or {}).get("server"))
        if n:
            log.info("Chat Lien minh: luu %d tin nguoi choi (data/chat_heard.jsonl)", n)
    except Exception as e:  # noqa: BLE001
        log.warning("Chat Lien minh: khong luu duoc tin nguoi choi (%s)", e)


def talkative(who, idx, visit):
    """noi_nhieu < 1: co luot chi doc, khong tu mo chuyen / noi tiep ban (nguoi choi that van duoc dap)."""
    rate = (who or {}).get("noi_nhieu", 1)
    return visit is None or rate >= 1 or random.Random(f"{idx}:{visit}").random() < rate


def hello(ctx):
    """Vao kenh Lien minh gui 1 tin: duoc tag thi tra loi, khong thi noi tiep / mo chuyen. -> True khi da gui."""
    c = {"hello": False, "hello_text": "", "hello_every_h": 0, "talk": True, "recent_min": 180, "save_heard": False, **LIMITS,
         **((getattr(ctx, "cfg", None) or {}).get("chat") or {})}
    m, idx, now = getattr(ctx, "mem", None), ctx.dev.idx, time.time()
    if not c["hello"] or not m or not due(m.fact(idx, "chat_hello_next"), now):
        return False
    vid = getattr(ctx, "visit", None)
    if vid is not None and m.fact(idx, "chat_hello_visit") == vid:
        return False                                                # cham do chay lai trong cung luot ghe
    m.set_fact(idx, "chat_hello_visit", vid)
    m.set_fact(idx, "chat_hello_next", now + RETRY_S)       # hong giua chung cung khong lap lai moi luot
    ctx.ensure_city()
    ok, why = _enter(ctx)
    tag, line, text, topic, to, depth = None, None, str(c["hello_text"]).strip(), None, None, 1
    if ok:
        answered, used = m.fact(idx, "chat_answered") or [], m.fact(idx, "chat_used") or []
        me, mates, ids = (m.fact(idx, "profile") or {}).get("name"), friends(ctx), friends(ctx, ids=True)
        st = chat_lines.load()
        who = st.people.get(idx)
        main = idx in ((getattr(ctx, "cfg", None) or {}).get("main_accounts") or [])
        mine = m.fact(idx, "chat_log") or []
        ally = sorted(mine + [e for i in ids for e in m.fact(i, "chat_log") or []], key=lambda e: e.get("t", 0))
        said = [*(e["text"] for e in ally[-int(c["phrase_window"]):] if e.get("text")), *used]
        full = chat_pick.day_full(mine, ally, now, c)
        chatty = talkative(who, idx, vid) and not full

        def peer(name):
            return ids[mates.index(name)] if name in mates else None

        def allow(name, body):
            return chatty and not chat_pick.bot_reply_blocked(mine, peer(name), chat_pick.depth_of(ally, key(body)) + 1, now, c)
        if c["talk"]:
            latest, heard = [], []
            tag = find_tag(ctx, me, answered, latest=latest, heard=heard)
            if c["save_heard"]:
                _keep_heard(m, idx, heard)
            if tag:
                text = reply_for(tag[3], who_among(tag[0], mates) is not None, who=who)
            elif near := follow_up(latest, answered + [e for i in ids for e in m.fact(i, "chat_answered") or []],
                                   mates, said, now, float(c["recent_min"]), me=who, store=st,
                                   relation=lambda name: st.relations.get((idx, peer(name))), allow=allow):
                tag, text = near, near[3]
                line, i = text, who_among(near[0], mates)
                if i is not None:
                    to, depth = ids[i], chat_pick.depth_of(ally, key(near[1])) + 1
                    if latest and near[:3] != latest[-1]:
                        text = call(mates[i], text)
            elif not chatty:
                text = ""
            elif mates or main or not text:     # khong co ban cung lien minh ma co dat hello_text -> chi gui cau do
                skip = chat_pick.recent_topics(ally, c["topic_gap"])
                recent = [key(t) for t in said]
                for _ in range(5):              # tranh cau gan trung cau vua noi trong lien minh
                    got = opener(mates, said, main=main, who=who, store=st, skip=skip)
                    if not got or not chat_pick.near_used(key(got), recent, float(c["near_dup"])):
                        break
                text = got or text
            topic = st.topic_of(line or text) if text else None
        ok, why = send(ctx, text) if text else (False, full or "luot nay chi doc")
    if ok:
        m.set_fact(idx, "chat_hello_next", now + float(c["hello_every_h"]) * 3600)
        m.set_fact(idx, "chat_used", [*used, line or text][-USED_KEEP:])
        m.set_fact(idx, "chat_log", [*mine, {"t": now, "text": line or text, "k": key(text), "to": to, "depth": depth,
                                             "topic": topic}][-LOG_KEEP:])
        if tag:
            m.set_fact(idx, "chat_answered", [*answered, [key(tag[0]), key(tag[1]), tag[2]]][-ANSWERED_KEEP:])
        log.info("Chat Lien minh: da gui '%s'%s", text, f" (tra loi {tag[0]}: '{tag[1]}')" if tag else "")
    else:
        log.info("Chat Lien minh: khong gui (%s)", why)
    ctx.back_out(3)
    ctx.ensure_city()
    return ok


def _enter(ctx):
    ctx.tap(*ICON, wait=2.0)
    img = ctx.shot()
    if send_button(img):            # game co the mo thang kenh dung lan truoc
        return True, ""
    y = alliance_row(img)
    if y is None:
        return False, "khong thay dong Lien minh"
    ctx.tap(300, y, wait=1.8)
    return (True, "") if send_button(ctx.shot()) else (False, "khong o kenh Lien minh")


def send(ctx, text):
    """Dang trong kenh Lien minh: go `text`, doc lai o nhap dung moi bam "Gui". -> (da gui, ly do)."""
    btn = send_button(ctx.shot())
    if not btn:
        return False, "khong o kenh Lien minh"
    ctx.tap(240, btn.y, wait=1.2)
    ctx.dev.type_text(ctx.cfg["ldplayer"]["ldconsole"], text)
    time.sleep(1.0)
    img = ctx.shot()
    if input_bar(img):                              # thanh nhap trang cua Android: doc lai roi bam OK
        got, ok = _read_until(ctx, bar_text, img, text)
        if not ok:
            _clear(ctx, text)
            ctx.tap(*BAR_OK, wait=1.0)
            return False, f"thanh nhap doc ra '{got}'"
        ctx.tap(*BAR_OK, wait=1.2)
        img = ctx.shot()
    btn = send_button(img)
    got, ok = _read_until(ctx, lambda im: typed(im, btn), img, text) if btn else ("", False)
    if not ok:
        _clear(ctx, text)
        return False, f"o nhap doc ra '{got}'"
    ctx.tap(btn.x, btn.y, wait=1.5)
    for i in range(SENT_LOOKS):     # 01/01 (#1 08:33): cau da len kenh ma o nhap xoa cham -> tuong hong, gui lai la trung cau
        if i:
            time.sleep(1.0)
        img = ctx.shot()
        btn = send_button(img)
        if not (btn and matches(typed(img, btn), text)):
            return True, ""
    ctx.save_debug("chat_hello")                    # chu van con trong o: chua gui
    return False, "bam Gui ma chu con nguyen"


def _read_until(ctx, read, img, text):
    """Doc o nhap toi khi dung cau vua go. 29/12 (#1 khong chat ca chieu; 13/13 lan hong trong ngay): thong bao "Superuser
    granted to Shell" sau khi doi tai khoan che chu -> cho no tat, khong xoa cau ngay. -> (chu doc duoc, dung khong)."""
    for i in range(READS):
        if i:
            time.sleep(READ_GAP_S)
            img = ctx.shot()
        got = read(img)
        if matches(got, text):
            return got, True
    return got, False


BAR, BAR_OK = (6, 880, 460, 60), (510, 910)


def input_bar(img):
    """Thanh nhap TRANG cua Android (hien khi cham o nhap) dang che nut "Gui"?"""
    return bool((img[870:955, 4:536].min(axis=2) > 235).mean() > 0.8)


def bar_text(img):
    x, y, w, h = BAR
    return buttons._norm(ocr.text(255 - img, (x, y, w, h), psm=7, vi=True))


def _clear(ctx, text):
    ctx.save_debug("chat_hello")
    ctx.dev.delete_chars(len(text) + 4)


def matches(got, text):
    """Chu trong o nhap dung la cau vua go? Cau dai thi o chi hien phan duoi -> so phan duoi."""
    g, w = key(got), key(text)
    return len(g) >= min(len(w), 18) * 0.8 and SequenceMatcher(None, g, w[-len(g) - 1:]).ratio() >= 0.8
