---
title: "Hut tai nguyen chi gui quan di thu thap, khong cam trai du phong va khong so tan khi dang hut"
author: Trần
date: 2026-12-11
branch: main
cost: { minutes: 25, tokens: 302573 }
id: l-c95dcd77
scope: repo
status: active
src: agent
touches:
  - config.yaml
  - bot/modules/siphon.py
  - bot/modules/defense.py
  - tests/legacy/test_siphon.py
  - tests/conftest.py
  - pyproject.toml
  - bot/modules/gather.py
  - bot/modules/alliance.py
---

## Decided
Chu du an (11/12/2026): hut tai nguyen chi gui quan doan di thu thap. Thu thap gui duoc 0 quan doan thi thoi, khong cam trai du phong. May dang hut cung khong chay so tan khi bi tan cong.
Chu du an (12/12/2026): ngay chien tranh khong gui quan di thu thap. Cong chan dat trong ham thu thap chung, khong chi o buoc gather cua runner, nen hut tai nguyen gui lai, so tan, mo lien minh va agent deu bi chan. Phan quan van duoc phep.
Hop xac nhan mua khien nhan theo CHU CAU HOI roi bam nut theo vi tri: hop "xac nhan muon mua va dung vat pham" co mot nut xanh duy nhat "Dung dao cu <kim cuong>"; hop "trang thai khong the cong don / se bi thay the" co Huy (trai) va Dung (phai) thi bam Dung.

## Tried and ruled out
Giu camp_fallback lam duong du phong: bi loai, #9 (tai trong 18750 khong cho het mo cap thap nhat) tu dong cam trai du chu du an muon thu thap.
Chi chan o runner (scheduler.war_blocks): bo, vi cac duong khac goi thang gather.run nen lot qua.
Doc chu tren nut: OCR nut "Dung dao cu" kem icon kim cuong tra ve rong, nen khong dung duoc. Doc so kim cuong tren nut de doi chieu gia: cung rong, bo.

## Watch out
- Test pytest fail roi pass chi vi test cu dong khung hanh vi cu (test_send_out_falls_back_to_camp); da doi thanh 2 test: mac dinh khong cam, bat camp_fallback moi cam.
- data/settings.json dat defense.evacuate_troops true, nen o #8 phong thu goi gather tim mo cap 8 -> 5 du da het quan doan. Hanh quan doc "0/1" khi khung vang, nen kiem tra march_full khong bat duoc; chi nhanh res == "siphon" chan duoc.
- #4 gui 0 quan vi tri nho tai trong (277 / 495) nho bat thuong, chua xac nhan nguon.

In the code: config.yaml siphon.camp_fallback, bot/modules/siphon.py send_out, bot/modules/defense.py _defend, tests/legacy/test_siphon.py.
Cong doc dong ho that, nen test gather chay vao thu 7 ngay chien tranh se tu fail (12/12 trung warday.anchor). Da tat cong mac dinh trong tests/conftest.py; chi test co marker war_gate dung ham that. Marker phai khai bao trong pyproject.toml, neu khong pytest bao loi.

In the code: bot/modules/gather.py war_blocked, bot/modules/alliance.py ally_mine, tests/conftest.py, tests/legacy/test_war_gather_gate.py.
- Hop thay the nghia la khien moi thay Hiep uoc hoa binh dang chay.
- Cac lan pytest fail truoc do khong lien quan: la test cu hong san (ally_mine, perception names, quests #1), khong do sua nay.
- Chua chay that sau sua; da thu tren 2 anh that logs/inv/shield (khong co trong git).

In the code: bot/modules/defense.py confirm_dialog, BUY_DLG_RX, REPLACE_DLG_RX; tests/legacy/test_shield_confirm_dialogs.py.
