---
title: "Loi choi cua tai khoan chinh co the bi khoa 24 gio chi vi hai lan mo hut, khong phai vi chua mo khoa"
author: Trần
date: 2026-12-24
branch: main
cost: { minutes: 21, tokens: 229133 }
id: l-6e46ebdb
scope: repo
status: active
src: agent
touches:
  - bot/modules/play.py
  - bot/stepgate.py
  - bot/modules/observe.py
  - bot/modules/heal.py
---

## Decided
Chua sua ma (moi chan doan 25/12/2026). Huong de xuat: tai khoan da tung mo duoc Loi choi thi khong ghi "chua mo khoa"; lan hut khi nguoi dang bam tay khong duoc dem.
Chua sua ma (moi chan doan 25/12/2026). Huong de xuat: buoc chua thuong khong qua cong dieu kien nua, vi tu no da khong cham benh vien khi khong co bong bong va chua co tran.
Chu du an yeu cau sua ca hai (25/12/2026), thay cho dong "chua sua ma" o tren. Chua thuong bo cong dieu kien va gian tu hoc: no tu kiem bong bong, khong thay thi khong cham benh vien. Loi choi: tai khoan co bang chung da vao duoc thi khong bi khoa; lan hut khi vua co thao tac tay khong dem.

## Tried and ruled out
- Khong phai tat cong tac, het luot hay hong anh mau: cac ngay truoc #1 van cuop xe, dua xe, dau truong binh thuong.
- Khong phai hong nhan dien bong bong: luot ghe ngay sau moi lan bo (#1 ngay 24/12) deu thay bong bong va chua duoc.

## Watch out
- Hai lan hut lien tiep o cung cap nha chinh (cap 30 khong bao gio doi) la bo ca buoc play 24 gio: dau truong, cuop xe, xe cua toi. Log chi con dong "chua mo khoa (nho tu nha chinh cap 30)".
- Lan hut ngay 24/12 01:05: nguoi dang mo man chat lien minh (bam tay) dung luc bot tim nut Loi choi; lan truoc do 23/12 21:33 hut ngay sau khi mo game, chua ro vi sao.

In the code: bot/modules/play.py run() + locked_skip(), fact play_locked trong data/memory.db; luat R6 (C2 02/12).
- Buoc quan sat cuoi luot ghi "khong co bong bong" ngay sau khi vua chua, lan ghe sau (khoang 30 phut) tin so cu do ma bo buoc.
- Buoc nam trong cong dieu kien thi duoc mien gian chu ky tu hoc; rut ra khoi danh sach thi co the roi vao gian tu hoc, can kiem lai.

In the code: bot/stepgate.py check() nhanh heal, fact heal_bubble (bot/modules/observe.py note_heal), config stepgate.steps; bot/modules/heal.py run().
- Chua chay that. Bot phai khoi dong lai moi nhan ma va config.
- Hai test doc data/settings.json cua #1 va mot test anh ket cua tan thu dang do, khong lien quan.

In the code: bot/stepgate.py (bo nhanh heal), config stepgate.steps + learned_gap.exempt, bot/modules/play.py locked_skip(opened=) / hand_recent / OPENED_FACTS.
