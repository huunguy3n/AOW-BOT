---
title: "Chữ tiếng Việt hiển thị đọc sai: phải đọc bằng gói tiếng Việt giữ dấu và cắt đúng dòng chữ trước"
author: Trần
date: 2026-12-08
branch: main
cost: { minutes: 54, tokens: 774645 }
id: l-a4245db6
scope: repo
status: active
src: agent
touches:
  - bot/modules/reddots.py
  - bot/modules/champion.py
---

## Decided
Text shown to the owner (game toasts, research names) is read with the Vietnamese pack keeping diacritics. Toasts are cut into single white-on-dark centred lines before OCR.
In the code: `game_msg.white_lines` / `read`, `ocr.text(vi=True, marks=True)`, `ocr.has_vi`.
A HUD badge touching red scenery gets a second, strict pass (pure badge red, round disc after opening). The first-pass colour thresholds were left alone so nothing previously detected changes.
When the sweep runs out of time, reward-claim dots are filtered in before picking, not checked on the top-most dot.
Weekly champion betting is part of the red-dot flow (owner, 2026-12-09), not its own step: the activity hub's tab sweep enters it.
In the code: `badges.stuck_dots`, `reddots.run` (`ready`), `notify.hub` -> `champion.from_tab`; `modules.champion` is only an on/off switch.
Chu du an (09/12/2026): thong bao "Chua mo khoa ..." nghia la tinh nang do khong dung duoc, bot khong bam lai trong luot ghe (nho theo cho cham + hinh nut, man khac cung toa do van bam).
Do 24 gio (08-09/12): chup man khoang 27% thoi gian buoc, OCR 6%, nhan man 2%; tim anh mau chi 17 ms, nen toi uu thu tu la bot cho sau cham, quet cham do lap, va anh chup thua. Cac toi uu toc do chua duoc duyet, chua lam.
In the code: Ctx.note_locked / is_locked, BlockReason.LOCKED; bang perf trong data/memory.db.

## Tried and ruled out
OCR of the whole toast band returns mostly background garbage around the real sentence. Repairing eng output with `vnames.fix_name` invents wrong words, so it is only the fallback when the vie pack is missing.
Bridging 1-row gaps when segmenting lines merges two toast lines into one block that is then rejected as too tall.
Loosening the red thresholds globally: it matched roofs and crates all over the city.
Do loi cho OpenCV: loai, do thu tren anh that (khop mau 17 ms, tim cham do 20 ms).

## Watch out
Turning the vie pack on globally broke number and zone-title reads, so it stays opt-in per call site.
Betting from the hub has not run live yet. The crossed-swords rally badge stays ignored on purpose.
Bo theo doi thao tac tay chup 1 anh ngay khi ngon tay cham xuong, ke ca cu cham cua chinh bot roi moi bo (26.590 anh thua trong 24 gio, perf kind bot_touch_seen). No cung ghi 921 "thao tac tay" va tam dung bot 30 lan ngay 08/12; chua xac nhan bao nhieu la tay that.
