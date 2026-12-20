"""Telegram bildirimi — yalnız telegram/giden/ kutusuna JSON yazar; gönderimi telegram/bot.py yapar.
Hiçbir zaman hata fırlatmaz (bildirim yüzünden hat durmasın).

  from asamalar.bildirim import bildir
  bildir("✅ Video hazır: ...")                         # düz metin
  bildir("Izgara", tur="foto", dosya="is/<id>/kontrol/izgara.jpg")
  bildir("...", yanit_mesaj_id=123)                     # bir mesaja yanıt (A kişisi akışı, Faz B)
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
GIDEN = KOK / "telegram" / "giden"


def bildir(metin: str, tur: str = "metin", dosya: str | os.PathLike | None = None,
           yanit_mesaj_id: int | None = None, video_id: str | None = None) -> None:
    try:
        GIDEN.mkdir(parents=True, exist_ok=True)
        ad = f"{time.strftime('%Y%m%d-%H%M%S')}-{time.perf_counter_ns() % 10**9:09d}.json"
        kayit = {"tur": tur, "metin": metin, "dosya": str(dosya) if dosya else None,
                 "yanit_mesaj_id": yanit_mesaj_id, "video_id": video_id, "zaman": time.strftime("%Y-%m-%d %H:%M:%S")}
        gecici = GIDEN / (ad + ".tmp")
        gecici.write_text(json.dumps(kayit, ensure_ascii=False), encoding="utf-8")
        gecici.replace(GIDEN / ad)
    except Exception:  # noqa: BLE001
        pass
