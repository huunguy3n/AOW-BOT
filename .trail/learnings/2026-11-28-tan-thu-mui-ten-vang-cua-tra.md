---
title: "Tan thu: mui ten vang cua game thang moi luat nhan dien man, chi thua luat an toan"
author: Trần
date: 2026-11-28
branch: p7-live-fixes
cost: { minutes: 24, tokens: 137303 }
id: l-acedce7a
scope: repo
status: active
src: agent
touches:
  - CLAUDE.md
  - README.md
  - bot/badges.py
  - bot/build.py
  - bot/gather_rules.py
  - bot/guide_tile.py
  - bot/modules/alliance.py
  - bot/modules/arrow.py
  - bot/modules/expand.py
  - bot/modules/gather.py
---

## Decided
Chu du an (29/11/2026): "cu thay dau mui ten vang thi lam theo, dung quan tam no la man gi" vi con nhieu huong dan chua gap. Mui ten V vang (doc/ngang) duoc xet ngay sau luat an toan (thoat game, menu can cu, popup mo khoa binh chung, chieu mo o follow), truoc moi luat nhan dien man. Mui ten chi nut cam (kim cuong khong "Mien phi", "... ngay", Mua, Nap, gia tien, "Den" mo khoa) -> khong bam, log canh bao.
Man "Mo quang": V ngang chi nut "Xay dung" thuong (3 giay, ton tai nguyen), KHONG phai "Xay dung ngay Mien phi" -> bam theo V la dung.

## Tried and ruled out
Giu cac nhanh "theo V" rieng o man thua / lop phu "Mien phi bi khoa": bo, vi se bam lai mui ten da bi luat an toan chan.

## Watch out
Test anh that follow_stuck (logs/shots, chi local) hong 24/33 KHONG do luat mui ten (ket qua giong het truoc/sau): test cu khong tinh "mapmenu" (dong menu o dat bang Back, P13l) la loi thoat. Chua chay live.

In the code: bot/modules/tutorial.py find_arrow / arrow_forbidden / _arrow_defer / decide buoc 0c; tools/check_tutorial.py (34/34); tests/legacy/test_tutorial_arrow.py; tests/legacy/test_p4_follow.py.
