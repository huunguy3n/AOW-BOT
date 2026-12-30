---
title: "Giao dien web quan ly theo thiet ke Stitch, dieu khien Stitch bang trinh duyet va doi font vi font thiet ke khong co tieng Viet"
author: Trần
date: 2026-12-29
branch: main
cost: { minutes: 44, tokens: 489740 }
id: l-2729a6ac
scope: repo
status: active
replaces: l-6e455603
src: agent
touches:
  - web/index.html
  - web/options.py
  - web/server.py
  - web/auth.py
  - tests/legacy/test_web_lan.py
---

## Decided
Chu du an (29/12/2026) nho ve bang Stitch roi dung lai trang web theo do. Tab May: the tong, danh sach Can chu y, the dang chay, luoi tai khoan, chi tiet nam duoi. Luoi giu dung thu tu tai khoan chu du an da xep, may loi chi noi bang vien do va danh sach Can chu y. Chi hien so lieu server co that. Doi font vi font cua thiet ke thieu bo chu tieng Viet.
Chu du an (29/12/2026) phan hoi hai lan sau khi dung lai trang theo Stitch: thieu icon, roi chi tiet tai khoan khong giong. Phan chi tiet nay theo thiet ke: mot the lon, dong dau toan the nho, bon o gon, ba cot voi hang gon; chu giai thich dai chuyen vao chu hien khi re chuot.
The dashboard is reachable from outside through a free workers.dev address: a small Worker forwards to a Workers VPC service (beta, free while in beta) that goes through the existing tunnel to the local web. Chosen because the owner wanted a free Cloudflare address and the account has no domain. The owner also required per-IP rate limiting and lockout for password guessing.
In the code: web/auth.py (Guard), Worker aowbot, VPC service aow-web -> 127.0.0.1:8080, Windows service cloudflared, tunnel AOWBOT. The Worker is edited only in the Cloudflare dashboard, it is not in the repo.

## Tried and ruled out
Ve va sua man qua ket noi MCP cua Stitch bi tu choi "Precondition check failed" (chua biet nguyen nhan); dan lenh vao o chat tren web Stitch thi chay duoc. Doc du an qua MCP van duoc.
Doi mau, font va xep lai cac khoi cu roi coi la xong: bi che. Xem lai tung khu cua thiet ke (phong to, keo toi dung cho) truoc khi dung.
Quick tunnel (trycloudflare.com): connected fine, but two issued hostnames never appeared in public DNS. A named tunnel public hostname needs a domain in the account.

## Watch out
Web that doc index.html tu dia moi lan tai, sua file la trang dang chay doi ngay: sua tren ban nhap, thu voi web gia roi moi chep.

In the code: web/index.html; du an Stitch 10014563404083543736; loai khien va gia that o web/options.py.
Thiet ke co thu web khong co du lieu hoac lenh (nut goi quan ve, thanh tien do khien va nghien cuu): khong ve gia. Dien thoai khong re chuot duoc nen khong doc duoc phan giai thich da giau.

In the code: web/index.html (detailHTML, progCards, marchHTML); man chinh cua du an Stitch 10014563404083543736.
The web skips the password for requests that look local. The Worker must keep the public Host and set CF-Connecting-IP; otherwise every visitor is treated as this machine. Lockouts live in memory, restarting the web clears them. Testing the lockout from home blocks the home public IP for 15 minutes.
