---
title: "Bo loc ghim Tinh bao phai ap cho moi nguon ghim, va sua trang web co hieu luc ngay tren bot dang chay"
author: Trần
date: 2026-11-30
branch: p7-live-fixes
cost: { minutes: 15, tokens: 217947 }
id: l-98200231
scope: repo
status: active
src: agent
touches:
  - bot/modules/notify.py
  - web/options.py
  - web/server.py
  - web/index.html
  - tests/legacy/test_intel_only_gold.py
  - bot/intel_pins.py
  - tests/fixtures/p13l/intel_icons_types.png
  - tests/legacy/test_p13j_intel_guide.py
---

## Decided
Che do "chi lam ghim vang / tim" la tuy chon theo tung may (panel may), khong con o trang Tuy chon chung: truoc day web chi ghi gia tri chung nen khong sua duoc may dang ghi de rieng.
Moi ghim, du tim thay bang vong chan hay bang mau dau ghim (ghim bi che), deu phai qua cung mot ham loc.

## Tried and ruled out
Khi them nhan mau xanh cho duong do dau ghim (29/11, de bat hop tiep te va ghim bi che), ghim xanh vua bi bo loc lai quay lai qua duong nay: log 30/11 may chinh van danh guns-blue du bat loc. Them mau moi vao duong do phai kiem lai bo loc.

## Watch out
Chua chot: loai ghim nao duoc lam khi bat loc (hien tai moi ghim vang va tim, ke ca sung cheo, cong hop tiep te). Dang cho chu du an chon.
Web dang chay doc trang HTML thang tu dia con Python giu ban cu toi khi khoi dong lai: trang moi phai chiu duoc API cu thieu truong. Muon xem thu ma khong dung bot: chay create_app voi runner gia tren cong khac va tat ghi dia (state._save).

In the code: bot/modules/notify.py gold_only_pin / special_pins; web/options.py INSTANCE_OPTIONS; web/server.py /api/instance/<idx>/option; khoa notify.intel_only_gold; tests/legacy/test_intel_only_gold.py.
