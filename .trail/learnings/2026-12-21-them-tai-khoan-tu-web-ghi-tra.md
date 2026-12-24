---
title: "Them tai khoan tu web ghi vao settings.json, giu may bang cach chan moi tai khoan cua may, huy thi cach ly dinh danh chua luu"
author: Trần
date: 2026-12-21
branch: bot-bam-it-hon-r1-r4
cost: { minutes: 24, tokens: 267821 }
id: l-0d8446dd
scope: repo
status: active
src: agent
touches:
  - bot/addacc.py
  - bot/accounts.py
  - tests/legacy/test_addacc.py
  - config.yaml
  - bot/runner.py
  - web/server.py
---

## Decided
Chu du an duyet 21/12/2026 (lam theo khuyen): nut "Them tai khoan" tren web. Hai cach nap: khach moi (luu tai khoan dang tren may roi xoa file dinh danh, nguoi dung chon S32) va tai khoan lien ket email (nap khach nhap bo-1 roi nguoi dung bam "Doi tai khoan"). May dang co luot bot thi CHO luot xong, khong ngat. Tai khoan moi bat auto ngay (nhu #11, #12). So tai khoan moi ghi vao data/settings.json, khong sua config.yaml (giu comment, bot khong bao gio ghi file do).

## Tried and ruled out
Ghi thang config.yaml: bo, mat comment va trai quy uoc. Cho phep nap tren may bat ky roi bat buoc so chan/le khop may: khong can, file dinh danh chay duoc ca 2 may; chi ghi ro "se chay tren may #m".

## Watch out
Danh sach so tai khoan (base_cfg["instances"]) duoc doc truc tiep o runner va web, settings.json khong tu them vao: runner gop members tu settings luc khoi dong, va luu xong thi them TAI CHO vao cung list (web dung chung object). Trang thai luong chi trong bo nho: khoi dong lai web giua chung -> may co the giu dinh danh chua luu, luot bot bao loi "chua co trong kho" (an toan). Trong khung Browser cua app, su kien 'close' cua <dialog> khong ban (ca hop thoai cu) nen kiem giao dien phai goi API truc tiep; test that bang test client Flask.

In the code: bot/addacc.py (vm_choices, free_numbers, check_number, AddFlow), bot/accounts.py clear_for_new / put_back / Store.park (_chua_luu), bot/runner.py hold_vm / release_vm / open_vm, web/server.py /api/accounts/add, config.yaml accounts.draft, tests/legacy/test_addacc.py.
