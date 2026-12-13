---
title: Moc lam moi Tinh bao tim bang cach so anh ghim cuoi luot truoc voi dau luot sau
author: Trần
date: 2026-12-10
branch: main
cost: { minutes: 50, tokens: 455408 }
id: l-bc23c51d
scope: repo
status: active
src: agent
touches:
  - config.yaml
  - templates/common/btn_close.png
  - bot/quest_rules.py
  - bot/modules/mainquest.py
---

## Decided
Chu du an (10/12/2026) chua biet gio reset Tinh bao, doan co 2-3 moc/ngay. Bot chup ghim Tinh bao dau va cuoi moi luot ghe, ghep cap (cuoi luot truoc -> dau luot sau): co ghim moi (khong xam) = khoang do chua moc lam moi, khong doi = khong chua moc. Cong cu tim tap 1-3 gio UTC nho nhat thoa moi khoang. Tu dung sau 7 ngay (max_days) vi moi lan chup ton ~8-10 s.
Chu du an (10/12/2026): thanh nhiem vu chinh chi hien chu ngan "Nhan thuong" (nhiem vu xong) la loai rieng `claim`, nhan bang nut Nhan xanh. 8/13 lan 'unknown' trong log 8-10/12 la truong hop nay. Chi nhan khi chu ngan (<= 5 tu) de khong nuot nhiem vu dai co chu "nhan thuong".

## Tried and ruled out
Pytest "fail roi pass" khong lien quan: test_p8_quests_main hong vi doc data/settings.json (#1 tat quests, chu du an sua tay), khong phai do code. Chua kiem chung bang du lieu that.
So khop tung tu nhu cac luat khac: that bai vi OCR hay doc dinh 1 tu ("Nhanthuong") va sai dau ("thuéng" ~ "thuong" chi 0,83, duoi nguong 0,84). Da doi sang bo khoang trang roi tim cua so 9-11 ky tu gan "nhanthuong" (>= 0,85). Doc tieng Viet (vie) khong giup nhieu: phan loai da bo dau va so khop gan dung.

## Watch out
Chua chay that. Neu vi tri ghim tren bang doi ngau nhien giua cac lan mo thi moi lan se bao "co ghim moi" - khi do doi sang so sanh theo so ghim. Xem anh o data/intel_snap/.

In the code: bot/intel_watch.py, tools/intel_reset.py, runner.py (hai cho goi snapshot), config.yaml muc intel_watch, bang intel_snap / intel_change trong memory.db.
Chua chay that, chua co anh that cua thanh o trang thai nay - neu so lan nhan luon 0 thi nut Nhan nam cho khac. Luat chan tra phi (paid/pvp) van dung truoc claim.

In the code: bot/quest_rules.py (is_claim, CLAIM_MAX_WORDS), bot/modules/mainquest.py (claim_banner), tests/legacy/test_mainquest_claim_rule.py.
