---
title: "Van toc hanh quan tinh tu khoang cach km game hien khi chon mo, khong can toa do can cu"
author: Trần
date: 2026-12-30
branch: web-link-chong-do-mat-khau
cost: { minutes: 23, tokens: 96214 }
id: l-e097e590
scope: repo
status: active
replaces: l-fd6dcb5d
src: agent
touches:
  - bot/modules/gather.py
---

## Decided
Chu du an 30/12/2026: chon mo la game da hien khoang cach ("172km" tren vong tron ve can cu), khong can doc / luu toa do can cu. Van toc = km / thoi gian "di mat", chi khac nhau do buff toc do hanh quan (diem dang chiem cua lien minh) nen lay vai lan gui moi nhat.
In the code: bot/base_km.py (SPEED_N = 3), bot/modules/gather.py try_dispatch luu dispatches[].km, templates/digits/km.png.

## Tried and ruled out
Cong thuc theo toa do (54 s + 6,21 s moi o, can base_xy): bo theo chu du an. Doc so km bang Tesseract: sai nhieu (311 -> 341, 170 -> 70). Tach chu so theo khoi lien thong: chu so ngoai cung dinh vao vien trang cua vong tron -> cat o vi tri co dinh tinh tu chu 'm' (kiem cheo 85 dung, 2 sai, 23 khong doc tren 110).

## Watch out
Chua chay that. Chua biet thoi gian di co ti le thuan voi km khong (du lieu theo o co phan co dinh ~50 s): xem log "cach N km, di Xs -> Y s/km". Gan can cu vong tron ghi "Tro ve", khong co so.
