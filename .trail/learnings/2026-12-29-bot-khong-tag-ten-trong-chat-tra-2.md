---
title: "Bot khong tag @ten trong chat, moi tai khoan mot tinh cach, mot que va mot ngon ngu"
author: Trần
date: 2026-12-29
branch: main
cost: { minutes: 28, tokens: 158605 }
id: l-9ddd3694
scope: repo
status: active
replaces: l-82e6fa6b
src: agent
---

## Decided
Chu du an (29/12/2026): tag "@ten" lam chat mat tu nhien -> bot khong tag ai; moi tai khoan co tinh cach rieng, Maxxx (#1) me toan, cong thuc, meo. Moi tai khoan den tu mot noi: o Viet Nam noi tieng Viet, ngoai Viet Nam noi tieng Anh, va LUON chi mot tieng, ke ca khi dap nguoi noi tieng khac. Vi vay bo luat cu "gui meo tieng Viet roi lan sau gui ban Anh". Ban cung lien minh dap cau hoi trong kho ma khong can tag. Nguoi choi that tag thi van tra loi va noi that la may dang tu chay.
In the code: chat/tinh_cach.json (que, tieng), chat.opener, chat.follow_up, chat_lines.speak.
Chu du an (29/12/2026) thay chat mat tuong tac sau khi bo "@". Tag truoc day chi dinh nguoi dap, con cau rieng theo tinh cach la cau noi mot minh. Giu khong tag, nhung: moi tinh cach co san cau de tai khoan khac dap lai (hai thu tieng), hoi nhieu hon, dap tin khong phai moi nhat thi goi ten thuong ("MF002 oi").
In the code: dap trong chat/tinh_cach.json, chat_lines.Store.reaction, chat.call, chat.ASK.
Chu du an (29/12/2026): tai khoan chinh toi luot thu thap (linh ve), nhiem vu, tinh bao thi la uu tien so 1, farm xep sau. Ap dung cho moi tai khoan tick "Tai khoan chinh". Chi nhuong farm ho khien trong ngay chien tranh.
In the code: scheduler.pick_due (mains, exposed), scheduler.MAIN_NOW, plan_gather.

## Tried and ruled out
De tai khoan minh noi tiep moi tin cua nhau: hai bot dap nhau mai cung mot chu de, vi cau dap cung chua tu khoa. Nay tin khong phai cau hoi chi noi tiep 40 % so lan.
Dap theo ngon ngu nguoi noi: bo, mot tai khoan se luc Viet luc Anh.
Noi tiep 100 % tin cua nhau theo tu khoa: hai bot dap nhau mai. Cau dap trong dap khong duoc keo theo cau dap nua (co test).
Chi doi thu tu hang doi la chua du: doi ve roi van bi gian theo so lan gui 0 doi truoc do (toi 120 phut) nen tai khoan chinh chua "den han". Phai coi doi ve sau lan thu thap truoc la viec moi.
Bo han gian chu ky cho tai khoan chinh: khong lam, se ghe lien tuc khi khong con mo hop.

## Watch out
Chua chay that. Que va tinh cach la Claude tu dat, chu du an chua duyet tung cai. Cau rieng chi viet y kien / so thich, khong viet keu cuu, ru danh, hua dem quan. Meo toan phai tinh lai dung truoc khi them. Nhan tieng Viet bang dau: cau tieng Viet khong dau trong kho se bi coi la tieng Anh.
Chua chay that. Cau trong dap phai hop voi MOI cau rieng cua nguoi do; them cau rieng moi thi doc lai dap.
Chua chay that. Khong ngat farm dang chay: tai khoan chinh cho toi khi mot may xong. Sua luot ngan "Dang nhap hen gio" la vo ich vi dang tat.
