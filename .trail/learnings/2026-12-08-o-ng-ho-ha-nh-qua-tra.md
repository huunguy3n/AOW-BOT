---
title: "Đồng hồ hành quân đọc sai vì ô đọc cắt mất chữ số giờ, đọc chữ trắng theo kênh màu nhỏ nhất thì đúng"
author: Trần
date: 2026-12-08
branch: main
cost: { minutes: 128, tokens: 1037790 }
id: l-6d69b23b
scope: repo
status: active
src: agent
touches:
  - bot/ocr.py
  - bot/modules/observe.py
  - bot/modules/gather.py
  - bot/modules/champion.py
  - bot/modules/notify.py
  - bot/modules/tutorial.py
  - templates/build/plot_unlock.png
  - templates/tutorial/icon_unlock.png
  - config.yaml
  - bot/modules/rebels.py
---

## Decided
08/12/2026. The countdown on the march panel and on a mine is white text on a teal progress bar. Take the minimum colour channel before binarising, read a crop wide enough for the whole hh:mm:ss, and accept only six digits agreed by two configurations. Rows that still fail: tap the row, the game jumps to the mine and shows the clock there (owner's tip).
In the code: bot/ocr.py read_timer / white_clock / parse_clock; bot/modules/observe.py mine_timer / read_mine_rows.
Gathering search order is level first, then type (alloy8 > metal8 > food8 > alloy7). A legion tab is chosen by whether it shows hero cards, not by its combat power.
Chu du an 08/12: dat cuoc ve ben ty le chon cao hon. Xac nhan keo xong bang vi tri nut keo + so diem ben do trong 1..So huu.
Duong vao rieng (Hoat dong -> tab -> "Vao lich thi dau" -> tab duoi co chu "cuoc"), khong dua vao cham do.
In the code: bot/modules/champion.py (verified, open_bets, run), config champion.every_h / max_bets. Chu tren cac man nay doc bang ocr vi=True.
08/12, chu du an bao #9 khong mo duoc o dat. Bot dat cong trinh vao dat chua mo khoa roi cho toi het luot (#7, #10 cung bi).
Nay huy bang X sau 8 nhip, thay bong bong o khoa mo thi sau 2 nhip, roi bam bong bong do.
In the code: bot/modules/tutorial.py (BUILD_STUCK_WAITS, BUILD_LOCKED_WAITS, _lock_bubble).
Chu du an (08/12): dat cuoc toi khi tab "Cuoc cua toi" het cham do. Truoc do bot dung o so tran co dinh roi nghi vai gio du con tran. Chi ghi moc "da xem" khi xong that (het cham, het diem, khong co su kien); loi giua chung thi luot ghe sau vao lai.
Chu du an (08/12): tap ket thi bam toi uu roi gui, thu thap thi chi chon tab doi san co; chi danh khi du bao thang. Thay cho luat 29/11 cho tai khoan chinh giu doi tu xep va di theo tri nho cap tung quan doan.
Chu du an (08/12, sua lai y ghi o tren): tap ket thi bam toi uu roi Xuat chinh; game tu canh bao bang hop thoai di tiep hay dung, bot bam Huy.
Chu du an (08/12): keo the ra mot lan, tinh o trong tren anh roi cham vao o do. Het cho tren man thi keo ban do.

## Tried and ruled out
Otsu on grayscale with a crop starting at x=62: returned nothing for most rows and, worse, confident wrong values ("02:07:22" read as 7:22), so stored march timers were wrong, not just missing.
Doi so diem da keo == "So huu": sai, so huu 9000 nhung moi tran toi da 1000 nen khong bao gio bam cuoc.
Chi vao qua icon cham do (reddots): module chua chay lan nao trong log.
OCR goi 'eng' cho "Dat cuoc" / "So huu": ra "pat cugc", "so htru".
Luat P4 "tan thu khong bao gio bo cuoc trong che do xay": bo, chinh no gay ket (dau chan do bi cong trinh che nen
khong nhan ra, khong con gi de keo).
Anh mau tutorial/icon_unlock cho bong bong nay: chi 0,74 (bang muc khop nham); build/plot_unlock cua buoc expand 0,93.
Tran co dinh 5 tran: vong lap con hut buoc nen chay that chi dat 4. Bot "khong cuoc duoc" tren mot may that ra la luot ghe chua toi buoc cuoc; buoc quet cham do co mo man cuoc nhung khong dat.
Cho chu du doan tren man tap ket: man nay khong co (250 lan trong log khong lan nao), nen du bao la so luc chien. Giu doi tu xep: tab chi con tuong, luc chien thap hon de xuat nhieu nen tai khoan chinh bo lien tuc. Ghim Tinh bao Co giap truoc do khong theo gioi han cap.
Coi luc chien sau toi uu so voi luc chien de xuat la du bao thang (ca luat R3 cu cho farm): chu du an bac, bo.
Keo cong trinh toi tung ung vien: chay that 06-08/12 chi 7 lan xay duoc, 108 lan hong. Phan "khong thay o dat" trong cac anh xem lai la keo trung the khoa ma nhan dien o khoa bo sot.

## Watch out
Tapping a march row has not been run live yet; the right-hand button on a row recalls the troop, so only tap the middle of the row.
The yellow tutorial pointer exists in two sprites; the large template scores 0.33 on the small one.
Chua co anh man lich thi dau; tab mo "Cuoc cua toi" la doan theo chu. Khong thay thi bot luu anh champion_schedule.
Chua chay that; chua biet bam bong bong xong game hien man gi (khong co anh hop thoai nao).
Chua thay lan nao cham do tat that sau khi dat het. Neu cham con mai khi het goi y, moi luot ghe se vao lai.
In the code: bot/modules/champion.py (bet_dot, handle state "xong", MAX_BETS), config.yaml champion.
Chua chay that. Chi bam toi uu sau khi doc tab thay co quan, vi toi uu tren quan doan dang di se rut linh quan doan khac.
In the code: bot/modules/rebels.py launch_rally, bot/modules/notify.py rebels_pin.
Het the luc thi binh thuoc duoc dung truoc khi hop canh bao hien, nen co the ton binh roi van Huy.
In the code: bot/modules/rebels.py launch_rally, march_out, weak_dialog.
Chua chay that: viec cham o dat lam cong trinh nhay toi la theo loi chu du an, code co duong lui ve keo.
In the code: bot/modules/construct.py (_place, next_spot, PANS, locked_popup).
