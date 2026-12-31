"""10) kontrol — teslimden önce son videoyu denetler.

1. Otomatik (Whisper, çıktının kendi sesi): konuşma dili İspanyolca mı, ceviri.json metninin ne kadarı duyuluyor.
   Eşiğin altı → Hata (ses bozuk/eksik demek; Claude günlüğe bakıp düzeltir).
2. Görsel: 6 kare (altyazıların ortası, video boyunca dağılmış) → kontrol/izgara.jpg. Claude bakar:
   Türkçe yazı kalmamış mı, logo/hat duruyor mu, altyazı taşıyor mu, leke var mı.
   Onay yoksa "claude_bekliyor"; Claude `python -I hat.py onayla <id>` der. Ayarlarda gorsel_onay=false ise bu adım atlanır.
Çıktı yeniden render edilirse (cikti.mp4 değişirse) eski onay geçersiz olur.

Çıktı: kontrol/sonuc.json · kontrol/izgara.jpg · kontrol/onay.json (onayla komutu yazar)
"""
from __future__ import annotations

import re
import shutil
import unicodedata
from difflib import SequenceMatcher

import numpy as np

from .ortak import ClaudeBekliyor, Hata, Video, iz, oku_json, simdi, yaz_json

AD = "kontrol"
ONCEKI = ["montaj"]
GIRDILER = ["cikti.mp4"]
CIKTILAR = ["kontrol"]
AYAR = ("kontrol",)
SURUM = 2  # 2: ses ölçümü (asıl örnekleme hızında kırpılma + hızlanan cümlelerde ton)


_BIR = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte".split()
_ON = {30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}
_YUZ = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos", 6: "seiscientos",
        7: "setecientos", 8: "ochocientos", 9: "novecientos"}


def _sayi_yazi(n: int) -> str:
    """Whisper rakamla yazar ("137"), Charon yazıyla okur: karşılaştırmadan önce rakamı İspanyolca yazıya çevir."""
    if n <= 20:
        return _BIR[n]
    if n < 30:
        return "veinti" + _BIR[n - 20]
    if n < 100:
        return _ON[n // 10 * 10] + ("" if n % 10 == 0 else " y " + _BIR[n % 10])
    if n == 100:
        return "cien"
    if n < 1000:
        return _YUZ[n // 100] + ("" if n % 100 == 0 else " " + _sayi_yazi(n % 100))
    if n < 1000000:
        b = n // 1000
        return ("mil" if b == 1 else _sayi_yazi(b) + " mil") + ("" if n % 1000 == 0 else " " + _sayi_yazi(n % 1000))
    return str(n)


def _kelimeler(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    s = re.sub(r"\d+", lambda m: " " + _sayi_yazi(int(m.group())) + " ", s)
    return [w for w in re.sub(r"[^a-z0-9 ]", " ", s).split() if w]


def _izgara(v: Video, hedef) -> list[float]:
    import av
    from PIL import Image

    k = oku_json(v.yol("kurgu.json"))
    alt = k["altyazilar"]
    anlar = [round((alt[int(i * (len(alt) - 1) / 5)]["bas"] + alt[int(i * (len(alt) - 1) / 5)]["son"]) / 2, 2)
             for i in range(6)] if len(alt) >= 6 else [round(k["sure"] * (i + 0.5) / 6, 2) for i in range(6)]
    anlar[0] = 0.3  # ilk kare videonun en başından: Türkçe başlık kartı kalmış mı (kapak) görülsün
    kareler = []
    with av.open(str(v.yol("cikti.mp4"))) as c:
        for t in anlar:
            c.seek(int(max(0.0, t - 1) * 1e6))
            for f in c.decode(video=0):
                if f.time is not None and f.time >= t:  # pts'siz kare olabilir
                    kareler.append(f.to_image().resize((360, 640)))
                    break
    g = Image.new("RGB", (360 * 3, 640 * 2), "white")
    for i, im in enumerate(kareler):
        g.paste(im, ((i % 3) * 360, (i // 3) * 640))
    g.save(hedef, quality=88)
    return anlar


def _f0(seg: np.ndarray, sr: int) -> float:
    """Kaba temel frekans (ses tonu): 40 ms pencerelerde otokorelasyon, sesli pencerelerin medyanı (70-300 Hz)."""
    n, out = int(0.04 * sr), []
    for i in range(0, len(seg) - n, n // 2):
        p = seg[i:i + n] - seg[i:i + n].mean()
        if np.sqrt(np.mean(p ** 2)) < 0.03:
            continue
        ac = np.correlate(p, p, "full")[n - 1:]
        lo, hi = int(sr / 300), int(sr / 70)
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.3 * ac[0]:
            out.append(sr / lag)
    return float(np.median(out)) if out else float("nan")


def _ses_olcumu(v: Video) -> dict:
    """Ders (2026-12-05): (1) kırpılma ASIL örnekleme hızında ve kanallarda ölçülür — 16 kHz'e düşürmek yalancı tepe
    üretip 'kırpılma var' yanılgısı yaratmıştı. (2) Hızlandırılan cümlelerin tonu kaynağa göre ölçülür — Remotion
    playbackRate tonu yükseltiyordu (1,3x'te 110 → 150 Hz); şimdi kurgu tonu koruyarak hızlandırıyor, burada doğrulanır."""
    import av

    from .ortak import wav_oku

    parcalar, tamsayi = [], False
    with av.open(str(v.yol("cikti.mp4"))) as c:  # yeniden örnekleme YOK: kodlanmış hız ve kanallar olduğu gibi
        for f in c.decode(audio=0):
            a = f.to_ndarray()
            if not f.format.is_planar:
                a = a.reshape(-1, len(f.layout.channels)).T
            tamsayi = tamsayi or f.format.name.startswith("s")
            parcalar.append(a)
    ham = np.concatenate(parcalar, axis=1).astype(np.float32)
    if tamsayi:
        ham /= 32768
    tepe = float(np.abs(ham).max())
    kirpilan = int((np.abs(ham) > 0.999).sum())

    k = oku_json(v.yol("kurgu.json"))
    x, sr = wav_oku(v.yol("es_ses.wav"))
    x = x.mean(0)
    with av.open(str(v.yol("cikti.mp4"))) as c:
        rs = av.AudioResampler(format="flt", layout="mono", rate=sr)
        y = np.concatenate([g.to_ndarray().ravel() for f in c.decode(audio=0) for g in rs.resample(f)])
    ton = []
    for cc in sorted(k["cumleler"], key=lambda c: -c["hiz"])[:3]:
        if cc["hiz"] < 1.1:
            break
        f_k = _f0(x[int(cc["kaynakBas"] * sr):int(cc["kaynakSon"] * sr)], sr)
        s = (cc["kaynakSon"] - cc["kaynakBas"]) / cc["hiz"]
        f_c = _f0(y[int(cc["bas"] * sr):int((cc["bas"] + s) * sr)], sr)
        if f_k == f_k and f_c == f_c:  # nan değilse
            ton.append({"hiz": cc["hiz"], "kaynak_f0": round(f_k, 1), "cikti_f0": round(f_c, 1), "oran": round(f_c / f_k, 3)})
    return {"tepe": round(tepe, 3), "kirpilan": kirpilan, "ton": ton}


def calistir(v: Video) -> str:
    a = v.ayar["kontrol"]
    kd = v.yol("kontrol")
    cikti_izi = iz([v.yol("cikti.mp4")])
    sonuc = oku_json(kd / "sonuc.json")
    if not sonuc or sonuc.get("cikti_izi") != cikti_izi:  # çıktı yeni → denetimi baştan yap
        shutil.rmtree(kd, ignore_errors=True)
        kd.mkdir()
        from faster_whisper import WhisperModel

        m = WhisperModel(v.ayar["whisper"]["kontrol_model"], device="cpu", compute_type="int8")
        seg, bilgi = m.transcribe(str(v.yol("cikti.mp4")), vad_filter=True)
        duyulan = " ".join(s.text for s in seg)
        beklenen = _kelimeler(" ".join(u["es"] for u in oku_json(v.yol("ceviri.json"))["cumleler"]))
        d = _kelimeler(duyulan)
        ortusme = sum(b.size for b in SequenceMatcher(None, beklenen, d, autojunk=False).get_matching_blocks()) / len(beklenen)
        anlar = _izgara(v, kd / "izgara.jpg")
        sonuc = {"cikti_izi": cikti_izi, "dil": bilgi.language, "dil_olasilik": round(bilgi.language_probability, 3),
                 "ortusme": round(ortusme, 3), "son_duyulan": duyulan.strip()[-120:], "kare_anlari": anlar,
                 "izgara_izi": iz([kd / "izgara.jpg"]), "zaman": simdi(), **_ses_olcumu(v)}
        yaz_json(kd / "sonuc.json", sonuc)
    if sonuc["kirpilan"] > a["en_cok_kirpilan"]:
        raise Hata(f"çıktı sesinde {sonuc['kirpilan']} örnek kırpılmış (tepe {sonuc['tepe']:.2f}) — ses seviyesi yüksek")
    tonlu = [t for t in sonuc["ton"] if t["oran"] > a["en_cok_ton_orani"]]
    # Elle doğrulama (2026-12-14, R4xm): karışık çıktıda cümlenin altındaki müzik F0 ölçümünü saptırabiliyor. Müziksiz
    # es_ses_kurgu.wav'da ton korunmuşsa kontrol/ton_onay.json {"cikti_izi", "not"} yazılır; yalnız AYNI çıktı için geçerli.
    ton_onay = oku_json(kd / "ton_onay.json")
    if tonlu and ton_onay and ton_onay.get("cikti_izi") == sonuc["cikti_izi"]:
        tonlu = []
    if tonlu:
        raise Hata("hızlandırılan cümlede ses tonu yükselmiş: " + ", ".join(
            f"x{t['hiz']} {t['kaynak_f0']:.0f}→{t['cikti_f0']:.0f} Hz" for t in tonlu))
    if sonuc["dil"] != "es" or sonuc["dil_olasilik"] < a["en_az_dil"]:
        raise Hata(f"çıktının sesi İspanyolca görünmüyor: {sonuc['dil']} %{sonuc['dil_olasilik'] * 100:.0f}")
    if sonuc["ortusme"] < a["en_az_ortusme"]:
        raise Hata(f"çeviri metninin yalnız %{sonuc['ortusme'] * 100:.0f}'i seste duyuluyor (seslendirme/montaj sorunu)")
    ses_notu = f"ses es %{sonuc['dil_olasilik'] * 100:.0f} · metin %{sonuc['ortusme'] * 100:.0f}"
    if not a["gorsel_onay"]:
        return ses_notu + " · görsel onay kapalı"
    onay = oku_json(kd / "onay.json")
    if not onay or onay.get("izgara_izi") != sonuc["izgara_izi"]:
        raise ClaudeBekliyor(f"görsel kontrol → is/{v.id}/kontrol/izgara.jpg ({ses_notu}); sorun yoksa: python -I hat.py onayla {v.id}")
    return f"{ses_notu} · görsel onay: {onay.get('not') or 'tamam'}"


def dogrula(v: Video) -> None:
    sonuc = oku_json(v.yol("kontrol", "sonuc.json"))
    if not sonuc or sonuc.get("cikti_izi") != iz([v.yol("cikti.mp4")]):
        raise Hata("kontrol sonucu yok ya da eski çıktıya ait")
    if v.ayar["kontrol"]["gorsel_onay"]:
        onay = oku_json(v.yol("kontrol", "onay.json"))
        if not onay or onay.get("izgara_izi") != sonuc["izgara_izi"]:
            raise Hata("görsel onay yok")


def onayla(v: Video, not_: str = "") -> str:
    sonuc = oku_json(v.yol("kontrol", "sonuc.json"))
    if not sonuc:
        raise Hata("önce kontrol aşaması çalışmalı (kontrol/sonuc.json yok)")
    yaz_json(v.yol("kontrol", "onay.json"), {"izgara_izi": sonuc["izgara_izi"], "not": not_, "zaman": simdi()})
    return f"{v.id}: görsel kontrol onaylandı"
