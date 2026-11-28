---
title: "Doc sai luc chien lam bot khong danh quai mo rong lanh tho, nha chinh ket o nut Nhay"
author: Trần
date: 2026-11-27
branch: p7-live-fixes
cost: { minutes: 173, tokens: 1327410 }
id: l-f248bab7
scope: repo
status: active
src: agent
touches:
  - bot/modules/expand.py
  - tests/legacy/test_expand_after_jump.py
  - tests/legacy/test_steer_bolts.py
  - bot/ocr.py
  - bot/modules/quests.py
  - bot/build.py
  - bot/guide_tile.py
  - bot/modules/tutorial.py
  - bot/steer.py
  - bot/touch.py
---

## Decided
Chu du an (27/11/2026): nha chinh "Nhay" toi con quai dung tren o do trong thanh thi phai danh ngay (chi khi du doan
"Thang toan dien") roi nhat vat pham. Nguyen nhan may #2 khong xay: thanh tren doc dinh icon toa nha thanh chu so
(976494 -> 1976494 / 7909604), nguong "chi danh lai khi luc chien >= 8,3 trieu" khong bao gio dat nen bot khong danh
quai, nha chinh ket o nut "Nhay". Sua: cat o doc luc chien sat chu so (do khe giua icon va so), tu bo nguong vo ly,
mo rong lanh tho khong bi khoa boi tran thua cu (da co cong du doan thang rieng).

In the code: bot/ocr.py power_digits_roi; bot/modules/quests.py BOGUS_NEED; bot/modules/expand.py clear_after_jump,
collect_drops; bot/build.py upgrade_here tra 'expanded'; bot/guide_tile.py beam_x (diem cham theo cot sang vi tam o
lech ~30 px).
Chu du an (27/11/2026): lai quan phai ne trai phai nhanh hon va ne tia dan cua boss cuoi bang cach do goc va du doan
diem den. Co hai kieu boss: nhen may ban vien dan xanh ngan, robot xanh quet tia dai xien. Nhan dien: loi trang kep
giua vien xanh dam, thuon dai; diem den = keo dai truc toi hang doi quan; nho 0,7 s; ne uu tien cao nhat.
Vong lai cham chu yeu do so anh mau man ket qua / HUD (~0,3-0,4 s moi khung) -> chuyen sang luong rieng.
Uoc luong vi tri doi quan troi toi 200 px ca tran vi bo moi lan do lech > 70 px -> 3 lan lech khop nhau thi tin anh.

In the code: bot/steer.py find_bolts, BoltTrack, HudWatch, SquadEstimate, restart_x, DODGE_STEP; bot/touch.py drag_by
(khong gui lai Y, buoc 15 px). Do offline bang logs/steer/*.jpg.
Chu du an (27/11/2026): bang benh vien phai bam nut "Hoi phuc" (tai nguyen). Nut co 2 dong (chu + dong ho) nen OCR ca
nut ra rong -> doc rieng dong tren cua nut xanh ngoc.

In the code: bot/modules/heal.py heal_buttons, TITLE_H. Anh that: logs/inv/heal_panel.
Chu du an (27/11/2026): cuop boc - moi luot ghe bam nut lam moi toi khi cuop duoc 1 xe hoac 50 lan; con luot cuop thi
buoc loi choi vao moi luot ghe. So o giua nut lam moi la dem nguoc -> cho het roi moi bam.

In the code: bot/modules/play.py refresh_cooling, _wait_refresh, loot_left fact; bot/scheduler.py loot_pending;
config.yaml loot.refresh_max / every_visit, learn.skip_exempt play/btn_refresh.

## Tried and ruled out
Hai o doc co dinh (hep / rong): khong chon duoc vi may chinh so 8 chu so can o rong, farm so 6 chu so o rong dinh icon.
Gate tran quai bang nguong luc chien cu: bo, chinh no lam ket vinh vien khi doc sai mot lan.
Chi khop vien xanh roi dong hinh thai: loi trang rong ~25 px nen tia tach doi, gan nhu khong thay (7/15173 khung).
Gioi han chieu dai tia: bo sot tia quet cua robot. Laser cua doi quan phan biet bang goc gan thang, con noi tiep phia
tren, va vung lua cam di kem (>= 0,08 so voi <= 0,03 quanh tia boss).
Do khong phai bong bong sai cho: anh heal_bubble_no_panel cho thay bang da mo dung, chi khong doc ra nut.

## Watch out
Chua co khung hinh man sau khi thang quai nen "nhat vat pham" chi dua vao huong dan game (tutorial.follow); xem
logs/inv/expand_after_fight va expand_after_collect sau lan chay that dau tien.
Chua chay tran that: toc do keo moi (buoc 15 px, nghi 0,01 s) chua kiem game co bo qua cu keo khong; xem dong
"Keo khong co hieu luc" va cot t trong logs/steer/*_trace.csv. Toc do vien dan chua do duoc (khung thua).
Con phat hien nham thinh thoang (laser cua minh, bieu tuong "+5").
Chua chay live: chua biet man sau khi bam. Nut 2 dong o man khac dung buttons.with_text cung co the doc rong.
Chua chay live; "so giua nut = dem nguoc" suy tu 2 anh. Bo loc xe (SR/SSR cho pha le, ho ve yeu hon) giu nguyen nen
co the het 50 lan ma khong cuop duoc xe nao.
