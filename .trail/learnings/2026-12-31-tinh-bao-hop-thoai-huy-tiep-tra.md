---
title: "Tinh bao: hop thoai Huy/Tiep tuc sau Xuat chinh tung bi tinh la quan da di"
author: Trần
date: 2026-12-31
branch: main
cost: { minutes: 16, tokens: 356329 }
id: l-fc35f1a7
scope: repo
status: active
src: agent
touches:
  - bot/modules/notify.py
  - bot/intel_rules.py
  - templates/common/btn_cancel_exit.png
  - bot/runner.py
---

## Decided
Sau Xuat chinh o Tinh bao, con thay nut Huy thi bam Huy va coi la KHONG di (bo ghim luot ghe nay, luu anh). Truoc day chi kiem "nut Xuat chinh bien mat", hop thoai che nut nen ghi "marched", roi close_popups bam Huy va log thanh "hop thoai thoat game".
- Het launch_wait ma con o man tai thi cho toi load_max_s, mo lai game 1 lan, van ket thi bo luot. Truoc do bot lang le chay moi buoc tren man tai 0% (31/12 15:06-15:28, ca 2 may, phien da dang nhap van chay - nguyen nhan phia mang / may chu chi la suy doan).
- Hop Android "System UI isn't responding" -> bam Wait (kho man la dem 181 lan).
- Chieu mo tuy chon: nut Chon Tuong dang hien thi dung luon; chi nho "that bai 12 gio" khi chon the hong.
- BOSS lien minh co luong rieng, khong dung march_out cua phan quan.

## Tried and ruled out
Tuong Back mo hop thoai thoat game: sai cho phan lon. Bang exp: ngay truoc cu bam Huy (y=624) la cu bam Xuat chinh; hop thoai thoat game that nam o y=582.
- Ket luan "OCR khong doc duoc nut Chon Tuong": sai, script thu quen goi ocr.init nen tra chuoi rong.
- Dung march_out cho BOSS: man BOSS ghi "Tieu hao the luc:0", luong phan quan coi la muc tieu da bi diet.

## Watch out
Chua co anh hop thoai cua Tinh bao (suy ra cung loai voi hop thoai "Chi huy truong khac" cua thu thap). Xem logs/shots/*intel_march_dialog* sau khi chay that. Khong bao gio bam Tiep tuc.

In the code: bot/modules/notify.py confirm_departure; bot/intel_rules.py CONTESTED.
Cham BOSS giua ban do va toan bo luong BOSS chua chay that; xem logs/shots/*boss_*.

In the code: bot/runner.py _wait_game; bot/modules/notify.py custom_recruit; bot/modules/boss_rally.py; templates/common/anr_wait.png.
