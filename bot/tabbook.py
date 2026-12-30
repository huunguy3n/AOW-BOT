"""So nho theo TEN TAB cua cac bang co dai bieu tuong (Phuc loi, Hoat dong, Le hoi) - 29/12, cap 1 ke hoach ke thua man hinh.

Truoc day nho theo toa do + hinh: hang tab cuon di la khong nhan lai duoc, va tab o mep bi mo lai o trang sau. Ten tab doc
bang OCR (bot/widgets.py), so gan dung. Tab mo ra vo ich `need` lan lien -> nghi `rest_h` gio (giu luat 20/12). Ham thuan o
tren, lop luu fact `tabbook` theo tai khoan o duoi. Xem: python tools/learn.py tabs"""
import time

from bot import widgets

KEEP = 40


def find(entries, name):
    return next((e for e in entries if widgets.same_name(e.get("name"), name)), None)


def resting(entries, name, now, need=2, rest_h=3.0):
    e = find(entries, name)
    return bool(e and int(e.get("fails", 0)) >= need and now - float(e.get("at", 0)) < rest_h * 3600)


def update(entries, name, useful, secs, now):
    """Ham thuan -> danh sach moi (moi mo nam cuoi)."""
    if not name:
        return entries
    old = find(entries, name)
    e = dict(old or {"name": name, "opens": 0, "useful": 0, "secs": 0, "fails": 0})
    e.update(opens=e["opens"] + 1, useful=e["useful"] + int(bool(useful)), secs=round(e["secs"] + secs),
             fails=0 if useful else e["fails"] + 1, at=round(now))
    return ([x for x in entries if x is not old] + [e])[-KEEP:]


class Book:
    FACT = "tabbook"

    def __init__(self, ctx, rest_h=3.0):
        self.ctx, self.rest_h = ctx, rest_h
        m = getattr(ctx, "mem", None)
        v = m.fact(ctx.dev.idx, self.FACT) if m else getattr(ctx, "_tabbook", None)
        self.entries = v if isinstance(v, list) else []

    def resting(self, name):
        return resting(self.entries, name, time.time(), rest_h=self.rest_h)

    def note(self, name, useful, secs):
        self.entries = self.ctx._tabbook = update(self.entries, name, useful, secs, time.time())
        m = getattr(self.ctx, "mem", None)
        if m and name:
            m.set_fact(self.ctx.dev.idx, self.FACT, self.entries)
