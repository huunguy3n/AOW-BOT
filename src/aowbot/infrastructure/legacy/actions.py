"""ActionRunner tren Ctx cua bot cu (B4/B7): moi hanh dong goi dung module da on dinh, khong viet lai thao tac UI."""
from __future__ import annotations

import logging
import time
from types import MappingProxyType
from typing import Any

from aowbot.application.execute import ActionResult, Status
from aowbot.domain.actions import ActionName
from bot import hqplan, stepgate
from bot.modules import gather, mainquest, observe, quests, research, train, upgrade

log = logging.getLogger("aow")


class LegacyActionRunner:
    def __init__(self, ctx: Any) -> None:
        self._ctx = ctx

    def run(self, action: ActionName) -> ActionResult:
        log.info("Agent: %s", action.value)
        off = self._off(action) or self._done(action)
        if off:                             # cong tac tung buoc theo tai khoan cung ap dung cho agent
            return ActionResult(Status.FAILED, off)
        if action is ActionName.OBSERVE_MARCHES:
            return self._observe()
        if action is ActionName.DISPATCH_GATHER:
            return self._dispatch()
        if action is ActionName.LEGACY_TRAIN:
            return self._step(train.run, "bat dau huan luyen")
        if action is ActionName.LEGACY_RESEARCH:
            return self._step(research.run, "bat dau nghien cuu")
        return self._build()

    _NEEDS = MappingProxyType({
        ActionName.DISPATCH_GATHER: ("gather",), ActionName.LEGACY_TRAIN: ("train",),
        ActionName.LEGACY_RESEARCH: ("research",), ActionName.LEGACY_BUILD: ("upgrade", "mainquest", "quests")})

    def _on(self, name: str) -> bool:
        return bool(((getattr(self._ctx, "cfg", None) or {}).get("modules") or {}).get(name, True))

    def _off(self, action: ActionName) -> str | None:
        need = self._NEEDS.get(action, ())
        return f"buoc {', '.join(need)} dang tat" if need and not any(map(self._on, need)) else None

    _ONCE = MappingProxyType({ActionName.LEGACY_TRAIN: "train", ActionName.LEGACY_RESEARCH: "research",
                              ActionName.LEGACY_BUILD: "upgrade"})

    def _done(self, action: ActionName) -> str | None:
        """25/12: buoc cu cua viec nay vua chay trong CHINH luot ghe nay -> lam lai chi ton gio (tru thu thap)."""
        step = self._ONCE.get(action)
        if step and step in (getattr(self._ctx, "visit_done", None) or {}):
            return f"buoc {step} vua chay trong luot ghe nay"
        return None

    def _gate(self, step: str) -> bool:
        mem = getattr(self._ctx, "mem", None)
        if mem is None:
            return True
        return bool(stepgate.check(mem, self._ctx.dev.idx, step, self._ctx.cfg, time.time(),
                                   getattr(self._ctx, "visit_done", None)).run)

    def _step(self, run: Any, what: str) -> ActionResult:
        n = run(self._ctx) or 0
        return ActionResult(Status.OK if n else Status.FAILED, f"{what}: {n}")

    def _observe(self) -> ActionResult:
        info = observe.run(self._ctx)       # ghi facts/timers/observations nhu luot cu -> World Model doc lai
        total = (info or {}).get("march_total")
        if total is None:
            return ActionResult(Status.UNVERIFIED, "khong doc duoc 'Hanh quan x/y'")
        return ActionResult(Status.OK, f"hanh quan {(info or {}).get('march_used')}/{total}")

    def _dispatch(self) -> ActionResult:
        # "Hanh quan x/y" chi co tren ban do the gioi: doc o thanh pho (observe ket thuc o do) -> None -> FAILED
        # -> quan sat lai -> thu lai = ra vao the gioi lien tuc (#1, 2026-11-21 17:08)
        self._ctx.ensure_world()
        before = self._ctx.read_marches()
        if before is None:
            # khung "Hanh quan x/y" CHI hien khi co doi dang di (observe.py) -> khung an tren ban do = 0 doi ra ngoai.
            # Biet tong tu lan quan sat truoc thi coi la (0, tong); sau khi gui van kiem 'after' = 1 de xac nhan.
            st = self._ctx.store.inst(self._ctx.dev.idx) if getattr(self._ctx, "store", None) else {}
            total = st.get("march_total")
            if not total:
                # idempotency: khong biet tong thi khong biet con cho trong khong -> khong gui mu
                return ActionResult(Status.FAILED, "khong doc duoc x/y truoc khi gui")
            before = (0, int(total))
        if before[0] >= before[1]:
            return ActionResult(Status.OK, f"hanh quan da day {before[0]}/{before[1]} - khong gui")
        sent = gather.run(self._ctx, limit=1)
        self._ctx.ensure_world()
        after = self._ctx.read_marches()
        if sent and after and after[0] == before[0] + 1:
            return ActionResult(Status.OK, f"gui 1 doi: {before[0]} -> {after[0]}/{after[1]}")
        if sent:
            return ActionResult(Status.UNVERIFIED, f"gather bao gui {sent}, x/y {before} -> {after}")
        return ActionResult(Status.FAILED, "khong gui duoc doi nao (khong co mo hop le / het linh)")

    def _build(self) -> ActionResult:
        # Q2: nha chinh truoc (thieu dieu kien -> 'Nhay' sang cong trinh do), roi nhiem vu cho tho con lai
        hold = hqplan.holding(self._ctx)
        if hold and hqplan.lab_now(self._ctx) != "ready":
            return ActionResult(Status.FAILED, hold)
        steps = (("upgrade", upgrade), ("mainquest", mainquest), ("quests", quests))
        started = sum(m.run(self._ctx) or 0 for n, m in steps if self._on(n) and self._gate(n))
        return ActionResult(Status.OK if started else Status.FAILED, f"bat dau {started} nang cap")
