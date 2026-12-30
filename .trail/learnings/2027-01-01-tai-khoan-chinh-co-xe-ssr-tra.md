---
title: "Tai khoan chinh co xe SSR ma khong thue ho tro thuong la do muc luc chien toi thieu, khong phai loi doc so"
author: Trần
date: 2027-01-01
branch: main
cost: { minutes: 4, tokens: 179081 }
id: l-4529b758
scope: repo
status: active
src: agent
touches:
  - bot/modules/mine_trucks.py
  - config.yaml
  - bot/state.py
---

## Decided
01/01/2027, chua sua gi. Bot nhan dung xe SSR co tinh the va mo bang ho tro, nhung khong ai tren muc cua tai khoan chinh (500M) nen tu di, dung luat 24/12. Trang dau danh sach chi co nguoi 134M den 258M, doc so dung.

## Tried and ruled out
- Nghi OCR doc sai luc chien: loai, phat lai tren anh that doc dung.
- Chay ham doc tren anh da luu ma khong khoi tao OCR thi tra rong, de tuong nham la bot khong doc duoc.

## Watch out
Chi luu anh trang dau nen khong kiem duoc 3 trang vuot sau. Danh sach khong xep theo luc chien. Co lan anh trang dau trong tron (co the chua tai xong).

In the code:
- bot/modules/mine_trucks.py: support_depart, support_rows
- config.yaml: mine_trucks.min_support_power_main (ap trong bot/state.py); doi tung tai khoan tren web
- Anh: logs/shots/*-i1-support_list.png
- Phat lai: goi ocr.init(cfg["gather"]["tesseract_cmd"]) truoc support_rows
