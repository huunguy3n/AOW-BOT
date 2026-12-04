---
title: Loc ghim Tinh bao giu ghim vang tim moi bieu tuong va hop tiep te; trang Tuy chon chi giu thu nguoi dung hay doi
author: Trần
date: 2026-11-30
branch: p7-live-fixes
cost: { minutes: 4, tokens: 68501 }
id: l-8a8bb67b
scope: repo
status: active
replaces: l-98200231
src: agent
touches:
  - tests/legacy/test_web_options_trim.py
  - tests/legacy/test_intel_only_gold.py
  - web/options.py
  - web/server.py
  - bot/modules/notify.py
---

## Decided
Chu du an (30/11/2026) chon: bat loc = lam moi ghim vang va tim (ke ca sung cheo, huy hieu) cong hop tiep te. Tuy chon nay dat theo tung may tren panel may. Moi nguon ghim (vong chan, mau dau ghim bi che) qua cung mot ham loc.
Cung ngay duyet gon trang Tuy chon tu 82 con 22 dong: chi giu quyet dinh cua nguoi dung. Muc an van doc tu config / settings nhu cu; gia tri dang luu ma trang khong sua duoc phai hien trong khung chi doc, de bo khoi web khong am tham doi hanh vi.

## Tried and ruled out
Chi dau lau vang / tim (co hoac khong co hop tiep te): chu du an khong chon.
Them nhan mau xanh cho duong do dau ghim (29/11) tung lam ghim xanh lot qua bo loc (may chinh danh guns-blue du bat loc).

## Watch out
Them muc moi len trang Tuy chon phai sua danh sach duyet trong test.
Web dang chay doc trang HTML thang tu dia con Python giu ban cu toi khi khoi dong lai: trang moi phai chiu duoc API cu thieu truong. Xem thu ma khong dung bot: chay create_app voi runner gia tren cong khac va tat ghi dia (state._save).

In the code: web/options.py GROUPS / INSTANCE_OPTIONS (khoa also gop 2 khoa); web/server.py hidden_saved, option_row; bot/modules/notify.py gold_only_pin; tests/legacy/test_web_options_trim.py, tests/legacy/test_intel_only_gold.py.
