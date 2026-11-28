---
title: "Tan thu: mui ten vang cua game thang moi luat nhan dien man, chi thua luat an toan"
author: Trần
date: 2026-11-28
branch: p7-live-fixes
cost: { minutes: 35, tokens: 234049 }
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
Chu du an (29/11/2026, anh #6 Tank Ao Anh): tab Ky nang co cham do -> "Tang cap" ky nang (sach); tab Trang bi -> o trang bi doc quyen -> bang "Trang bi doc quyen" -> "Kich hoat" (manh). Ky nang khong co bang nen chi bam nut CO cham do; bang muc (co nut X) moi duoc bam nut khong cham do.
Bang Qua ($): luon chay 1 vong _shop_gift (gom keo hang tab ngang) truoc khi kiem "con cham do". Hop "Chu y - gia tri xe khai thac thap" (chu du an 29/11): bam "Xac nhan", khong tick "Hom nay khong hien thi lai".

## Tried and ruled out
Giu cac nhanh "theo V" rieng o man thua / lop phu "Mien phi bi khoa": bo, vi se bam lai mui ten da bi luat an toan chan.
Doc chu ca nut (psm 7) voi nut 2 dong (chu + o chi phi "55/10"): ra 'fang cap' / 'ken hoat' -> regex cu khong khop, log that 29/11 toan "0 lan bam". Sua bang regex noi long, khong doi OCR chung.
red_dots mac dinh tren o doc quyen: cham do tren nen vang H ~8, V ~150 -> truot.
Kiem cham do tren man vua mo roi moi chay vong nhan (claimloop.until_clear): tab co cham do nam ngoai man ben phai -> khong thay -> 0 vong, ham keo tab khong bao gio chay (log moi may 28-29/11 "Qua (\$): nhan 0 lan / 0 vong").

## Watch out
Test anh that follow_stuck (logs/shots, chi local) hong 24/33 KHONG do luat mui ten (ket qua giong het truoc/sau): test cu khong tinh "mapmenu" (dong menu o dat bang Back, P13l) la loi thoat. Chua chay live.

In the code: bot/modules/tutorial.py find_arrow / arrow_forbidden / _arrow_defer / decide buoc 0c; tools/check_tutorial.py (34/34); tests/legacy/test_tutorial_arrow.py; tests/legacy/test_p4_follow.py.
#0 29/11 00:46 bam nham "Doi toan bo trang bi" (khong ton tien nhung khong duoc yeu cau) -> HERO_SKIP_RX. Nguong toi (hue 8, V 150) tren tab Ky nang khop nham icon lua -> chi dung o tab Trang bi, vung o trang bi. Chua chay live sau sua. Ham ocr chi chay sau ocr.init(...) (script offline quen goi -> moi chu rong).

In the code: bot/modules/notify.py HERO_TAB_RX / HERO_SKIP_RX / HERO_EQUIP_ROI / _hero_action / _hero_tabs; tests/legacy/test_hero_tabs.py (anh tests/fixtures/hero/*_i6.png, chi local); anh that logs/inv/hero_tab*/.
Toa do hop Chu y suy tu anh cat (doi chieu nut "Xuat phat" @270,778): Xac nhan ~(383,602), o tick ~(95,527). Chua chay live.

In the code: bot/modules/reddots.py _handle kind shop_gift; bot/modules/mine_trucks.py ATTN_ROI / CHECKBOX_ROI / attention_confirm; tests/legacy/test_shop_gift_tabs.py, test_p10_mine_trucks.py (anh tests/fixtures/mine/, chi local).
