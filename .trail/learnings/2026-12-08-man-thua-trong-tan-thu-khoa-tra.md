---
title: "Man thua trong tan thu khoa nut Dong, Back va cham ngoai; chi mui ten vang cua game moi go duoc"
author: Trần
date: 2026-12-08
branch: p15
cost: { minutes: 11, tokens: 309532 }
id: l-8a778b1c
scope: repo
status: active
src: agent
touches:
  - tests/legacy/test_p15_newbie_loops.py
  - bot/ctx.py
  - bot/modules/tutorial.py
  - bot/runner.py
  - bot/modules/quests.py
  - bot/scheduler.py
---

## Decided
P15 (08/12/2026). goto() ket o bang / popup sau 2 thao tac khong doi man thi cham 1 cu theo huong dan game (hoi thoai hoac vat mui ten vang chi vao, qua chot cam mua / kim cuong). Lam theo huong dan co co "dung het luot ghe" khi lap cung chu ky 4 vong ma man khong doi, hoac muc tieu da nam trong danh sach den. Nguong lap la 4 (khong phai 3) vi bang Chuong cho bam "Den" 3 lan moi dong truoc khi sang dong khac.
## Tried and ruled out
Nghi khung hoi thoai "Tong thu ky" nuot X / Back: sai. Bang exp cho thay cu cham dau da dong hoi thoai; man con lai la man thua, nut "Dong" khop mau 0.9-1.0 nhung bam khong an suot 3 phut, mot cu cham mui ten tai (269,641) la qua.
## Watch out
Chua chay that. Khong co anh cua dung man bi khoa. Buoc expand khong danh o khoa khi nhiem vu chuong chua dua no vao trang thai cho (expand_pending / chu ky).
In the code: bot/ctx.py _unstick_guide, bot/modules/tutorial.py LoopGuard + stuck_tap + follow_off, bot/runner.py NEWBIE_VISIT_MAX_MIN.
