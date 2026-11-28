"""Demo family: Hana (8) and her mum. Synthetic; seeded only into an empty database."""

from __future__ import annotations

from datetime import datetime, timedelta

from .memory import Child, Memory

HANA = Child(id="hana", name="ハナ", name_en="Hana", age=8, lang="ja", parent_name="ママ")


def seed_demo(memory: Memory, now: datetime | None = None) -> bool:
    if memory.children():
        return False
    now = now or datetime.now()
    yesterday = now - timedelta(days=1)
    memory.add_child(HANA)
    memory.add_fact("hana", "friend", "けんたくんは おなじクラスの ともだち", yesterday)
    memory.add_fact("hana", "like", "カエルの絵を かくのが すき", yesterday)
    memory.add_fact("hana", "routine", "もくようびは ピアノ", yesterday)
    memory.open_thread("hana", "けんたくんと けしゴムのことで けんかした", yesterday)
    memory.add_relay("hana", "ママ", text="プリン、たべていいよ", now=now)
    return True
