"""Videonun görüntü parmak izi: süre + 9 karenin (%10…%90) fark-hash'i (dHash 16x16, gri, ortadaki %80).
Yeniden sıkıştırma, çözünürlük değişikliği, WhatsApp/Telegram küçültmesi parmak izini bozmaz; mükerrer video tespiti için.

  from asamalar.parmak_izi import iz_cikar, benzerlik
  a = iz_cikar("x.mp4"); b = iz_cikar("y.mp4"); benzerlik(a, b)  → 0..1 (≥ 0.8 aynı video)
"""
from __future__ import annotations

import cv2
import numpy as np

ORANLAR = [i / 10 for i in range(1, 10)]


def _dhash(kare: np.ndarray) -> str:
    h, w = kare.shape[:2]
    k = kare[int(h * .1):int(h * .9), int(w * .1):int(w * .9)]
    g = cv2.resize(cv2.cvtColor(k, cv2.COLOR_BGR2GRAY), (17, 16), interpolation=cv2.INTER_AREA).astype(np.int16)
    bitler = (g[:, 1:] > g[:, :-1]).flatten()
    return "".join("1" if b else "0" for b in bitler)


def iz_cikar(yol: str) -> dict | None:
    c = cv2.VideoCapture(str(yol))
    n, fps = c.get(cv2.CAP_PROP_FRAME_COUNT), c.get(cv2.CAP_PROP_FPS) or 25
    if not n or n < 10:
        return None
    hashler = []
    for o in ORANLAR:
        c.set(cv2.CAP_PROP_POS_FRAMES, int(n * o))
        ok, f = c.read()
        hashler.append(_dhash(f) if ok else None)
    c.release()
    return {"sure": round(n / fps, 2), "hash": hashler}


def benzerlik(a: dict | None, b: dict | None) -> float:
    """Karelerin kaçı birbirine benziyor (Hamming ≤ %15). Süreler 3 sn'den çok farklıysa 0."""
    if not a or not b or abs(a["sure"] - b["sure"]) > 3:
        return 0.0
    tut = say = 0
    for x, y in zip(a["hash"], b["hash"]):
        if x and y:
            say += 1
            tut += sum(p != q for p, q in zip(x, y)) <= len(x) * .15
    return tut / say if say else 0.0
