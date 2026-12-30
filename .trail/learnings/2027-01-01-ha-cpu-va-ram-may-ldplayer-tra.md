---
title: "Ha CPU va RAM may LDPlayer xuong 2 nhan 3 GB: LDPlayer mat cau hinh thi bot khong khoi phuc lai hai muc nay"
author: Trần
date: 2027-01-01
branch: main
cost: { minutes: 6, tokens: 239501 }
id: l-3c8825b6
scope: repo
status: active
src: agent
touches:
  - bot/device.py
---

## Decided
Chu du an 01/01/2027 dong y ha hai may ao tu 6 nhan / 6 GB xuong 2 nhan / 3 GB vi PC 6 luong, 16 GB bi cap du.
In the code: ldconsole modify --index N --cpu 2 --memory 3072, chi khi may da tat va vong bot da dung.

## Tried and ruled out
Ky vong CPU ca may giam ro: do ngay sau doi khong thay (trung binh ~89% truoc, ~90% sau), nhung phep do ngan, viec cua bot khac nhau va co mot tien trinh pytest chay cung luc, nen chua ket luan duoc.

## Watch out
Cung ngay, may #0 bi LDPlayer ghi mat cau hinh ngay sau khi bat. Bot tu sua do phan giai, DPI, ADB, root nhung CPU va RAM quay ve 6 nhan / 6 GB, phai dat lai tay.
In the code: LDConsole.heal_config / check_display trong bot/device.py khong dung advancedSettings.cpuCount, advancedSettings.memorySize.
