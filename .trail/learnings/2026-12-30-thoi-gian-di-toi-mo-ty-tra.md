---
title: "Thoi gian di toi mo ty le gan dung voi khoang cach tu can cu, khoang 54 giay cong 6 giay moi o"
author: Trần
date: 2026-12-30
branch: web-link-chong-do-mat-khau
cost: { minutes: 5, tokens: 164893 }
id: l-fd6dcb5d
scope: repo
status: active
src: agent
---

## Decided
Do 30/12/2026 tren du lieu da ghi: thoi gian di toi mo tinh duoc tu khoang cach o (khoang cach thang). Bot van doc so that tren man quan doan truoc khi gui, cong thuc chi co gia tri khi khong co so do.
In the code: t(giay) ~ 54 + 6.21 * hypot(mo - base_xy); 61 lan gui cua tai khoan co fact base_xy, d 18..69 o: lech giua 4s, 90% <= 11s, max 37s. Log 'di mat None' 19/3786 dong. Toa do mo nam trong dispatches[].xy (data/state.json).

## Tried and ruled out
Tu suy can cu tu cac lan gui (khop bx,by,k,b): dung voi tai khoan 0,2-9 nhung hong khi it diem hoac diem thang hang (#14, #15, #10).

## Watch out
Khong do xa hon 70 o. He so k, b lech theo tai khoan (k 5.3..6.8, b 27..104). base_xy chi doc khi cam trai nen nhieu tai khoan chua co. Toa do OCR co lan sai (#10 doc x=46 thay vi ~460).
