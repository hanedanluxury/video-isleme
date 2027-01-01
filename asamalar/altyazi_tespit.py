"""3) altyazi_tespit — gömülü Türkçe altyazının bandını ve zaman aralıklarını bulur, numaralı şerit görselleri üretir.

Bulma kodu eski akıştaki altyazi_isle.py'den gelir (davranış aynı). Şeritleri ceviri aşamasında Claude okur:
özel isim ve terimleri Whisper metniyle karşılaştırmak için.

Çıktı: bant.json {"bant": [x1,y1,x2,y2] | null, "araliklar": [{"no","bas","son"}]} · seritler/seritler_N.png
Bant null → video altyazısız (hata değil; İspanyolca altyazı yine konur).
"""
from __future__ import annotations

import shutil

import cv2
import numpy as np

from .ortak import Hata, Video, oku_json, yaz_json

AD = "altyazi_tespit"
ONCEKI = ["indir"]
GIRDILER = ["@video"]
CIKTILAR = ["bant.json", "seritler"]
AYAR = ()
SURUM = 1


def ek_iz(v: Video) -> str:
    """Elle verilen bant (is/<id>/bant_elle.json {"bant": [x1,y1,x2,y2]}) değişince aşama yeniden çalışsın."""
    p = v.yol("bant_elle.json")
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def calistir(v: Video) -> str:
    from altyazi_isle import araliklari_bul, bant_bul

    video = str(v.video_yolu())
    sd = v.yol("seritler")
    shutil.rmtree(sd, ignore_errors=True)
    sd.mkdir()
    elle = oku_json(v.yol("bant_elle.json")) if v.yol("bant_elle.json").exists() else None
    # elle bant (2026-12-31, fil videosu: otomatik bulma beyaz/gri gövdeyi altyazı sandı) — Claude ilk_kareler.jpg'ye bakıp yazar
    bant = [int(c) for c in elle["bant"]] if elle and isinstance(elle.get("bant"), list) and len(elle["bant"]) == 4 else bant_bul(video)
    ar = araliklari_bul(video, bant) if bant else []
    if not ar:
        yaz_json(v.yol("bant.json"), {"bant": None, "araliklar": []})
        return "gömülü altyazı yok (İspanyolca altyazı alt üçte bire konacak)"

    w = max(a["kare"].shape[1] for a in ar)
    for g in range(0, len(ar), 10):
        parca = []
        for j, a in enumerate(ar[g:g + 10], start=g + 1):
            k = cv2.resize(a["kare"], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            et = np.zeros((k.shape[0], 70, 3), np.uint8)
            cv2.putText(et, str(j), (6, k.shape[0] // 2 + 10), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
            dolgu = np.zeros((k.shape[0], 2 * w - k.shape[1], 3), np.uint8)
            parca += [np.hstack([et, k, dolgu]), np.full((8, 2 * w + 70, 3), 128, np.uint8)]
        cv2.imwrite(str(sd / f"seritler_{g // 10 + 1}.png"), np.vstack(parca))
    bilgi = {"bant": bant,
             "araliklar": [{"no": i + 1, "bas": round(a["bas"], 3), "son": round(a["son"], 3)} for i, a in enumerate(ar)]}
    for sec in ("renkli", "tophat", "tam_bant", "kutu"):  # 2027-01-01: temizle seçenekleri (elle, bant_elle.json) → bant.json
        if elle and elle.get(sec):
            bilgi[sec] = True
    yaz_json(v.yol("bant.json"), bilgi)
    return f"bant {bant}{' (elle)' if elle else ''} · {len(ar)} altyazı aralığı · {len(list(sd.glob('*.png')))} şerit"


def dogrula(v: Video) -> None:
    b = oku_json(v.yol("bant.json"))
    if not b or "bant" not in b:
        raise Hata("bant.json yok ya da eksik")
    if b["bant"] is None:
        return
    x1, y1, x2, y2 = b["bant"]
    m = v.meta()
    if not (0 <= x1 < x2 <= m["genislik"] and 0 <= y1 < y2 <= m["yukseklik"]):
        raise Hata(f"bant görüntünün dışında: {b['bant']}")
    ar = b["araliklar"]
    if not ar or any(a["son"] <= a["bas"] for a in ar):
        raise Hata("altyazı aralıkları boş ya da ters")
    beklenen = -(-len(ar) // 10)
    if len(list(v.yol("seritler").glob("seritler_*.png"))) != beklenen:
        raise Hata(f"şerit sayısı {beklenen} olmalı")
