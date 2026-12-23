"""2) muzik_ayir — orijinal sesi Türkçe konuşma + fon müziği olarak ikiye ayırır (Demucs htdemucs, yerel, ücretsiz).

- muzik.wav: konuşmasız müzik/ortam sesi, RMS'i ayarlardaki hedefe getirilir (tepeler yumuşak sınırlanır).
  Normalleştirmeden 0.1/0.24 çarpanları müziği duyulmaz yapıyor (Faz 0).
- konusma.wav: müziksiz Türkçe konuşma — Whisper transkripti bunu kullanır (daha doğru).
- muzik_ayir.json: kullan (bool), neden, seviyeler. Müzikte Whisper ≥3 net kelime duyarsa ya da videoda müzik
  yoksa kullan=false → montajda müzik konmaz. Bu bir HATA değildir.
- Elle kapatma: kuyruk kaydına "muzik": false, "muzik_not": "<neden>" (ayrılan müzik cızırtılı/gürültü artığıysa — Gemini
  ses kontrolü müzik izinde "noise" der, konuşma izi temizdir). Aşama kendiliğinden yeniden çalışır.
"""
from __future__ import annotations

import numpy as np

from .ortak import Hata, Video, oku_json, rms, wav_oku, wav_sure, wav_yaz, yaz_json

AD = "muzik_ayir"
ONCEKI = ["indir"]
GIRDILER = ["kaynak/ses.wav"]
CIKTILAR = ["muzik.wav", "konusma.wav", "muzik_ayir.json"]
AYAR = ("muzik",)
SURUM = 1


def _ayir(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model

    model = get_model("htdemucs")
    model.eval()
    t = torch.from_numpy(x)
    ref = t.mean(0)
    ort, sap = ref.mean(), ref.std()
    with torch.no_grad():
        k = apply_model(model, ((t - ort) / sap)[None], device="cpu", split=True, overlap=0.25, progress=False)[0]
    k = k * sap + ort
    vi = model.sources.index("vocals")
    return (k.sum(0) - k[vi]).numpy(), k[vi].numpy()


def _konusma_sizintisi(yol, model: str) -> list[str]:
    from faster_whisper import WhisperModel

    m = WhisperModel(model, device="cpu", compute_type="int8")
    seg, _ = m.transcribe(str(yol), language="tr", vad_filter=True, word_timestamps=True)
    kelimeler = [w.word.strip() for s in seg for w in (s.words or []) if w.probability > 0.5 and w.word.strip()]
    return _halusinasyon_ayikla(kelimeler)


# Whisper'ın müzik/sessizlikte uydurduğu bilinen Türkçe kalıplar (konuşma sızıntısı sayılmaz).
# 2026-12-18 yB_rZ1r0OJA: "Altyazı M.K." yüzünden müzik yanlışlıkla atılmıştı.
_HALUSINASYON = [r"altyaz[ıi]\s*m\s*\.?\s*k\s*\.?", r"abone\s+ol(mayı|un)?(\s+unutmay[ıi]n)?",
                 r"izlediğiniz\s+için\s+teşekkür(ler| ederim)"]


def _halusinasyon_ayikla(kelimeler: list[str]) -> list[str]:
    import re

    metin = " ".join(kelimeler)
    kalan = metin
    for k in _HALUSINASYON:
        kalan = re.sub(k, " ", kalan, flags=re.IGNORECASE)
    if kalan.strip() == metin.strip():
        return kelimeler
    return [w for w in kalan.split() if any(ch.isalnum() for ch in w)]


def calistir(v: Video) -> str:
    a = v.ayar["muzik"]
    x, hiz = wav_oku(v.yol("kaynak", "ses.wav"))
    if hiz != 44100 or x.shape[0] != 2:
        raise Hata(f"ses.wav 44,1 kHz stereo olmalı ({hiz} Hz, {x.shape[0]} kanal)")
    muzik, konusma = _ayir(x)
    ham_rms = rms(muzik)
    wav_yaz(v.yol("konusma.wav"), konusma, hiz)

    bilgi = {"kullan": True, "neden": "", "ham_rms": round(ham_rms, 4), "konusma_rms": round(rms(konusma), 4)}
    if ham_rms < a["en_dusuk_rms"]:
        bilgi.update(kullan=False, neden=f"videoda müzik yok denecek kadar az (RMS {ham_rms:.4f})")
        y = muzik
    else:
        k = a["hedef_rms"] / ham_rms
        y = np.tanh(muzik * k * 1.2) / 1.2 if np.abs(muzik).max() * k > 0.95 else muzik * k
        bilgi.update(kazanc=round(k, 2), son_rms=round(rms(y), 4), tepe=round(float(np.abs(y).max()), 3))
    wav_yaz(v.yol("muzik.wav"), y, hiz)

    if v.kayit.get("muzik") is False:   # elle kapatma: kuyruk kaydında "muzik": false (+ "muzik_not")
        bilgi.update(kullan=False, neden="elle kapatıldı: " + str(v.kayit.get("muzik_not", "")))
    if bilgi["kullan"]:
        kelimeler = _konusma_sizintisi(v.yol("muzik.wav"), v.ayar["whisper"]["kontrol_model"])
        bilgi["muzikte_duyulan"] = kelimeler
        if len(kelimeler) >= 3:
            bilgi.update(kullan=False, neden="müzikte konuşma kaldı: " + " ".join(kelimeler[:12]))
    yaz_json(v.yol("muzik_ayir.json"), bilgi)
    return (f"müzik kullanılacak (ham RMS {ham_rms:.4f} → {bilgi.get('son_rms')}, müzikte 0 net kelime)"
            if bilgi["kullan"] else f"müzik KULLANILMAYACAK: {bilgi['neden']}")


def ek_iz(v: Video) -> str:
    """Kuyrukta "muzik": false yazılınca aşama yeniden çalışsın (2026-12-23, hmR: ayrılan 'müzik' gürültü artığıydı)."""
    return "muzik_kapali" if v.kayit.get("muzik") is False else ""


def dogrula(v: Video) -> None:
    bilgi = oku_json(v.yol("muzik_ayir.json"))
    if not bilgi or "kullan" not in bilgi:
        raise Hata("muzik_ayir.json yok ya da eksik")
    beklenen = wav_sure(v.yol("kaynak", "ses.wav"))
    for ad in ("muzik.wav", "konusma.wav"):
        if not v.yol(ad).exists():
            raise Hata(f"{ad} yok")
        if abs(wav_sure(v.yol(ad)) - beklenen) > 0.05:
            raise Hata(f"{ad} süresi kaynak sesle tutmuyor")
