---
title: "Tai khoan chat thay lap vi trung chu de chu khong trung cau, nen xoay vong chu de va them cau doi thuong"
author: Trần
date: 2026-12-30
branch: web-link-chong-do-mat-khau
cost: { minutes: 2, tokens: 155271 }
id: l-219948e1
scope: repo
status: active
src: agent
---

## Decided
Chu du an (30/12/2026) hoi sao Maxxx cu chat lap vai cau. Do log 29-30/12: 35 tin, khong cau nao trung, nhung hon nua la con so quanh T3/T4, T10, mo cap 7-8, ti le quay. Sua: meo xoay vong theo chu de lon, ti le meo cua Maxxx 75 xuong 40 %, cau rieng 11 len 50.
Chu du an 30/12/2026: bo meo so sanh linh T3 / T4, noi ve T10, suc manh S5 S6, loi, trang bi tuong, may bay, tien bac, chip may bay. Meo chi dung so da do tu bao cao tran va nha huan luyen. S5 / S6, loi, tien bac chua do duoc gi nen Maxxx chi dat cau hoi, khong noi con so.
In the code: `chat/meo.json`, `chat/tinh_cach.json`, `chat/noi_tiep.json`, doc boi `bot/chat_lines.py`.

## Tried and ruled out
Chi nho cau da dung (110 cau) la chua du: nguoi doc thay trung y, khong chi trung chu.
Tim tren web hai lan (Anh, Viet): khong co huong dan nao ve cac muc nay, chi co trang tai game.

## Watch out
Maxxx khong co tai khoan nao cua bot cung lien minh, nen gan nhu chi noi mot minh; tin nguoi choi that hay "chua co cau hop". Them cau vao chat/tinh_cach.json la bot nap ngay, doi code thi phai khoi dong lai.
Chua chac S5 / S6 la gi (mua, bo tuong hay sao). Bao cao tran co muc "Tien hoa Chien co", "Tang cuong chip", 6 thanh phan, 6 o chip nhung `bot/battle_report.py` chua doc.
