---
title: "Ban release la thu muc kem Python va Tesseract, khong dung PyInstaller, ma chi kem ban bien dich"
author: Trần
date: 2026-12-30
branch: web-link-chong-do-mat-khau
cost: { minutes: 55, tokens: 330281 }
id: l-b76f26cd
scope: repo
status: active
src: agent
touches:
  - tools/release/boot.py
  - tools/release/launcher.cs
  - tools/build_release.py
  - tools/release/HUONG-DAN.md
  - config.yaml
  - bot/tplcheck.py
  - bot/ocr.py
  - tools/release/knowledge.py
  - bot/steerml.py
---

## Decided
30/12/2026: ban release = mot thu muc (zip) co AOW-BOT.exe nho goi Python di kem, ma nguon bien dich san, anh mau va cau hinh nam canh exe. Ly do: code tinh moi duong dan tu vi tri file, nen giu nguyen cay thu muc thi khong phai sua code bot, va khong phai tai them cong cu.
30/12/2026, chu du an: "toi quan tam su thong minh, phan lien quan toi tai khoan bo di, hoat dong trong game nen giu lai". Ban release kem thu muc rieng chua lich su cham (14 ngay) + anh vung cham cua lan cham an, mau nhan man hinh, loai man da day, hinh tuong, meta tran lai quan. Moi dong khong con so tai khoan. Bo cac bang theo tai khoan, cai dat web, thao tac tay, cham o chat / ho so.

## Tried and ruled out
PyInstaller (nhat la 1 file): may chua co, va file giai nen vao thu muc tam lam data/ va logs/ nam sai cho. Khong thu chay that PyInstaller, chi loai theo cach code dung duong dan.
Chep nguyen file bo nho: khoang 1 GB va gan voi so tai khoan, sang may khac se nho nham. Dat san vao data/: giai nen de ban moi len se ghi mat bo nho nguoi dung, nen de rieng va chi nap khi chua co.

## Watch out
Ban bien dich khong con ma nguon, nen cho nao doc file ma de quet chu (liet ke anh mau thieu) phai doc duoc ca ban bien dich. config.yaml cua may phat trien duoc doi thanh mac dinh cho may moi; them muc rieng cua chu du an vao config thi phai them vao danh sach thay. Thu muc ban release da chay co tai khoan trong do: kich ban khong xoa de dong lai. Duong dan cai dat co khoang trang hoac chu co dau thi doc chu / anh mau hong. Chua thu tren may khac va chua chay voi LDPlayer that.

In the code: tools/build_release.py (CONFIG_DEFAULTS, FORBIDDEN, TOOLS), tools/release/{boot.py,launcher.cs,HUONG-DAN.md}, bot/tplcheck.py `_texts`, bot/ocr.py `init` (abspath tesseract_cmd).
Bot chi nap lich su cham 14 ngay gan nhat nen luc cai phai doi moc thoi gian. So do: may goc 43 mau muc tieu nut (21 dat tu kiem), ban release 43 (20). Anh vung cham moi soat mat mot mau moi nguon cham, khong soat het; chua chay voi LDPlayer that.

In the code: tools/release/knowledge.py (export, check, PRIVATE, DAYS), tools/release/boot.py install_knowledge, tools/build_release.py.
