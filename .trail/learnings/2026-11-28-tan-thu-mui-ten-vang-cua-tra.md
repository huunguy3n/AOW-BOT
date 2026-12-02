---
title: "Tan thu: mui ten vang cua game thang moi luat nhan dien man, chi thua luat an toan"
author: Trần
date: 2026-11-28
branch: p7-live-fixes
cost: { minutes: 132, tokens: 1435179 }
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
29/11 (#4 #5 #6, thu 7 UTC): log "MUA khien ... Da bat khien" va gem_ev ghi 4800/500 nhung kim cuong khong giam, man hinh "chua bao ho". Bat khien gio chi tinh thanh cong khi kiem lai duoc (mo lai bang: thoi gian hieu luc tang >= nua so gio, hoac kim cuong tru >= 90 % gia - xet truoc de OCR sai khong gay mua lap). observe thay "chua bao ho" ma tri nho con han khien (ngoai luc Hiep uoc chuan bi) -> xoa han de lich ghe lai.
Chu du an (02/12/2026) duyet 6 luat C2 rut tu ban do chuoi cham (tools/step_paths.py), R3 chon phuong an (a):
- R3: may khong co legion_levels (farm #0, #2-#6) 3 ngay khong tap ket lan nao vi bot cho chu "Thang toan dien" ma man tap ket khong bao gio hien chu nay. Nay so luc chien doi (man Cai dat Quan doan) voi luc chien de xuat cua popup Phan quan; >= de xuat x (1 + bien) moi Xuat chinh. Nho de xuat tung cap de thang cap bo cap qua suc.
- R4: #1 tim Lv.25 trong khi quan doan du cap deu dang di -> nho quan doan ban / yeu theo cap 30 phut, bo cap ma moi quan doan du cap deu vay.
- R1: dong nhiem vu tuong "Den" mo danh sach Tuong -> nang tuong co cham do / mui ten; khong duoc thi chan toi khi chu nhiem vu doi (khoa = dau van tay tieu de dong).
- R2: "Tang cap" thieu tai nguyen -> chan dong toi khi tai nguyen observe tang >= 20 % hoac 6 gio.
- R5: ruong moc da nhan van mau tim -> nho moc trong ngay game.
- R6: Loi choi chua mo khoa -> nho toi khi nha chinh doi cap, sau 2 lan hut, toi da 24 gio.

## Tried and ruled out
Giu cac nhanh "theo V" rieng o man thua / lop phu "Mien phi bi khoa": bo, vi se bam lai mui ten da bi luat an toan chan.
Doc chu ca nut (psm 7) voi nut 2 dong (chu + o chi phi "55/10"): ra 'fang cap' / 'ken hoat' -> regex cu khong khop, log that 29/11 toan "0 lan bam". Sua bang regex noi long, khong doi OCR chung.
red_dots mac dinh tren o doc quyen: cham do tren nen vang H ~8, V ~150 -> truot.
Kiem cham do tren man vua mo roi moi chay vong nhan (claimloop.until_clear): tab co cham do nam ngoai man ben phai -> khong thay -> 0 vong, ham keo tab khong bao gio chay (log moi may 28-29/11 "Qua (\$): nhan 0 lan / 0 vong").
Nguyen nhan goc mua hong CHUA biet (khong co anh luong mua). Gia thuyet: hop xac nhan khong khop anh mau common/btn_confirm, back_out huy giao dich. Da them bam nut xanh chu "Xac nhan/Dong y/OK" va luu anh tung buoc logs/inv/shield/ de lan sau thay.
- Doc so tai nguyen can tren dong do (R2): so + bieu tuong OCR chua tin cay, dung moc tai nguyen tang thay.
- R6 nho ngay sau 1 lan hut va khong co han: #1 cap 30 khong bao gio doi cap -> mot lan mo hut se tat cuop xe / dau truong mai mai.
- R5 nho ca ruong khong co nut khi khong doc duoc diem: co the la ruong CHUA DU diem, nho se bo lo ruong trong ngay.

## Watch out
Test anh that follow_stuck (logs/shots, chi local) hong 24/33 KHONG do luat mui ten (ket qua giong het truoc/sau): test cu khong tinh "mapmenu" (dong menu o dat bang Back, P13l) la loi thoat. Chua chay live.

In the code: bot/modules/tutorial.py find_arrow / arrow_forbidden / _arrow_defer / decide buoc 0c; tools/check_tutorial.py (34/34); tests/legacy/test_tutorial_arrow.py; tests/legacy/test_p4_follow.py.
#0 29/11 00:46 bam nham "Doi toan bo trang bi" (khong ton tien nhung khong duoc yeu cau) -> HERO_SKIP_RX. Nguong toi (hue 8, V 150) tren tab Ky nang khop nham icon lua -> chi dung o tab Trang bi, vung o trang bi. Chua chay live sau sua. Ham ocr chi chay sau ocr.init(...) (script offline quen goi -> moi chu rong).

In the code: bot/modules/notify.py HERO_TAB_RX / HERO_SKIP_RX / HERO_EQUIP_ROI / _hero_action / _hero_tabs; tests/legacy/test_hero_tabs.py (anh tests/fixtures/hero/*_i6.png, chi local); anh that logs/inv/hero_tab*/.
Toa do hop Chu y suy tu anh cat (doi chieu nut "Xuat phat" @270,778): Xac nhan ~(383,602), o tick ~(95,527). Chua chay live.

In the code: bot/modules/reddots.py _handle kind shop_gift; bot/modules/mine_trucks.py ATTN_ROI / CHECKBOX_ROI / attention_confirm; tests/legacy/test_shop_gift_tabs.py, test_p10_mine_trucks.py (anh tests/fixtures/mine/, chi local).
Ham shield doc dong hieu luc 3 lan (kiem dau, truoc bam, sau mo lai) - test gia phai cap du 3 gia tri. Chua chay live; bot dang chay code cu toi khi khoi dong lai.

In the code: bot/modules/defense.py active_left / verified / recheck_left / confirm_dialog / _snap / shield; bot/modules/observe.py shield_contradicts / stale_shield; tests/legacy/test_shield_verify.py.
Chua chay that. De xuat luc chien OCR o popup (rec_pw) moi thay chay tren #1; may farm khong doc duoc so thi van khong xuat chinh (an toan, nhung farm van 0 tap ket) - xem log "luc chien ta ... / de xuat ...".

In the code: bot/modules/rebels.py power_ok, too_strong, mark_busy, level_blocked; bot/modules/quests.py release_nores, R1 nhanh hero/title; bot/modules/daily.py claim_chests mem_key; bot/modules/play.py locked_skip; config rebels.power_margin, rebels.busy_ttl_min, quests.nores_retry_h, quests.nores_gain_pct; docs/strategy/c2-ban-do-logic.md.
