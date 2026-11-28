---
title: "Mo web trong mang LAN bat buoc co mat khau, trinh duyet tren may chay bot duoc mien"
author: Trần
date: 2026-11-28
branch: p7-live-fixes
cost: { minutes: 8, tokens: 112364 }
id: l-0cbe1c24
scope: repo
status: active
src: agent
touches:
  - web/auth.py
  - web/server.py
  - main.py
  - run-lan.bat
  - tests/legacy/test_web_lan.py
  - README.md
  - docs/adr/0006-web-quan-ly-flask-localhost.md
  - CLAUDE.md
  - run.bat
  - tests/legacy/test_p13d_auto_all.py
---

## Decided
Chu du an (28/11/2026) muon dung web quan ly tu mang LAN. Chon: tuy chon rieng (mac dinh van chi may nay), ra ngoai may la bat buoc co mat khau tu sinh, may chay bot khong phai nhap. Vi web dieu khien duoc bot (ke ca bat khien ton kim cuong) ma truoc day khong co xac thuc.

## Tried and ruled out
Mo thang ra moi dia chi khong mat khau: ai cung mang cung dieu khien duoc. De mat khau trong file cau hinh co trong git: lo mat khau.

## Watch out
HTTP khong ma hoa. Chua thu tu thiet bi khac; tuong lua Windows co the chan cho toi khi cho phep mang Private. Mien mat khau xet ca ten may trong dia chi (chong DNS rebinding), dung dat web sau proxy tren cung may vi moi nguoi se thanh "may nay".

In the code: `--lan` / `run-lan.bat`, web/auth.py (data/web_password.txt), docs/adr/0006.
