"""7) seslendir — İspanyolca metni Gemini TTS ile seslendirir (Charon, es-MX), cümle sınırlarını Whisper ile bulur.

- Video başına TEK istek (ücretsiz kota günde 10). Metin değişmedikçe istek atılmaz: ses_onbellek/google_<ses>_<özet>.wav
- Günlük sayaç kota.json'da (Pasifik saatiyle gün; kota orada gece yarısı sıfırlanır). Sayaç dolunca istek ATILMAZ.
- 🛑 Tek anahtar: GEMINI_API_KEY. Birden çok hesabın anahtarını sırayla kullanmak Google koşullarına aykırı (reddedildi).
- Metne yönerge yazılmaz (model onu da okur). Aksan languageCode ile.
- FFmpeg yok: Gemini'nin PCM/WAV çıktısı Python'la WAV'a yazılır, seviye numpy ile ayarlanır.

Çıktı: es_ses.wav (mono) · es_hizalama.json {"sure", "birimler": [{"nolar", "kaynakBas", "kaynakSon", "kelimeler": [{"w","s","e"}]}]}
Kelimelerin YAZIMI ceviri.json'dan, ZAMANI Whisper'dan gelir; eşleşmeyen kelimelerin zamanı komşularından ara değerlenir.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import time
import unicodedata
import urllib.error
import urllib.request
import wave
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from .ortak import KOK, Hata, Video, log, oku_json, rms, wav_oku, wav_sure, wav_yaz, yaz_json

AD = "seslendir"
ONCEKI = ["ceviri"]
GIRDILER = ["ceviri.json"]
CIKTILAR = ["es_ses.wav", "es_hizalama.json"]
AYAR = ("gemini",)
SURUM = 1

KOTA = KOK / "kota.json"


# ── Gemini ────────────────────────────────────────────────────────────────────

def _pasifik_gunu() -> str:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    except Exception:  # Windows'ta tzdata yoksa: PST
        return (datetime.now(timezone.utc) - timedelta(hours=8)).date().isoformat()


def _kota(artir: int = 0, doldu: bool = False, sinir: int = 10) -> int:
    k = oku_json(KOTA, {})
    gun = _pasifik_gunu()
    if k.get("gun") != gun:
        k = {"gun": gun, "istek": 0}
    k["istek"] = sinir if doldu else k["istek"] + artir
    yaz_json(KOTA, k)
    return k["istek"]


def _anahtar(env: str) -> str:
    for satir in Path(env).read_text(encoding="utf-8").splitlines():
        if satir.startswith("GEMINI_API_KEY="):
            return satir.split("=", 1)[1].strip().strip('"')
    raise Hata(f"GEMINI_API_KEY yok: {env}")


def _gemini(metin: str, g: dict) -> tuple[np.ndarray, int]:
    if _kota(sinir=g["gunluk_kota"]) >= g["gunluk_kota"]:
        raise Hata(f"Gemini günlük kotası doldu ({g['gunluk_kota']}/{g['gunluk_kota']}) — Pasifik gece yarısından sonra (TR ~11:00) tekrar")
    govde = {"contents": [{"parts": [{"text": metin}]}],
             "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                 "languageCode": g["dil"], "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": g["ses"]}}}}}
    adres = f"https://generativelanguage.googleapis.com/v1beta/models/{g['model']}:generateContent"
    for deneme in range(6):
        istek = urllib.request.Request(adres, data=json.dumps(govde).encode(), headers={
            "Content-Type": "application/json", "x-goog-api-key": _anahtar(g["env"])})
        try:
            d = json.load(urllib.request.urlopen(istek, timeout=300))
            break
        except urllib.error.HTTPError as e:
            govde_txt = e.read().decode("utf-8", "replace")
            if e.code == 429:
                bekle = re.search(r'"retryDelay":\s*"(\d+)', govde_txt)
                if ("PerDay" in govde_txt or "per day" in govde_txt.lower()) and not bekle:
                    _kota(doldu=True, sinir=g["gunluk_kota"])
                    raise Hata("Gemini günlük kotası doldu (Google 429) — yarın tekrar") from None
                sn = int(bekle.group(1)) + 3 if bekle else 65
                log(f"     Gemini 429 (dakikalık sınır) — {sn} sn bekleniyor")
                time.sleep(sn)
                continue
            raise Hata(f"Gemini HTTP {e.code}: {govde_txt[:200]}") from None
    else:
        raise Hata("Gemini: 6 denemede de dakikalık sınır")
    _kota(artir=1, sinir=g["gunluk_kota"])
    p = d["candidates"][0]["content"]["parts"][0]["inlineData"]
    ham, mime = base64.b64decode(p["data"]), p.get("mimeType", "")
    if "L16" in mime or "pcm" in mime:
        hiz = int(mime.split("rate=")[1].split(";")[0]) if "rate=" in mime else 24000
        return np.frombuffer(ham, "<i2").astype(np.float32)[None] / 32768, hiz
    if "wav" in mime:
        with wave.open(io.BytesIO(ham)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
            return x.reshape(-1, w.getnchannels()).T, w.getframerate()
    raise Hata(f"Gemini beklenmeyen ses biçimi: {mime}")


# ── Hizalama ──────────────────────────────────────────────────────────────────

def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s)


def _hizala(yol: Path, birimler: list[tuple[list[int], str]], model: str) -> tuple[list[dict], float]:
    from faster_whisper import WhisperModel

    m = WhisperModel(model, device="cpu", compute_type="int8")
    seg, _ = m.transcribe(str(yol), language="es", word_timestamps=True)
    duy = [(w.word.strip(), w.start, w.end) for s in seg for w in (s.words or []) if _norm(w.word)]
    if not duy:
        raise Hata("Whisper İspanyolca seste hiç kelime duymadı")
    kel = [(bi, w) for bi, (_, es) in enumerate(birimler) for w in es.split() if _norm(w)]
    zaman: list[tuple[float, float] | None] = [None] * len(kel)
    sm = SequenceMatcher(None, [_norm(w) for _, w in kel], [_norm(w) for w, _, _ in duy], autojunk=False)
    karsilik: dict[int, int] = {}  # metin kelimesi → Whisper kelimesi
    for b in sm.get_matching_blocks():
        for k in range(b.size):
            zaman[b.a + k] = (duy[b.b + k][1], duy[b.b + k][2])
            karsilik[b.a + k] = b.b + k
    eslesen = len(karsilik) / len(kel)
    # Sonu kesik mi? (Gemini bazen son kelimeleri okumaz: "Alá" kaybolmasın.) Son eşleşen metin kelimesinden sonra
    # en çok 2 kelime eşleşmemiş kalabilir ve Whisper o kısımda en az o kadar kelime duymuş olmalı.
    if not karsilik:
        raise Hata("seslendirme metinle hiç eşleşmedi")
    son_metin = max(karsilik)
    kalan_metin, kalan_duy = len(kel) - 1 - son_metin, len(duy) - 1 - karsilik[son_metin]
    if kalan_metin > 2 or kalan_duy < kalan_metin:
        raise Hata(f"seslendirmenin sonu eksik: '{' '.join(w for _, w in kel[son_metin + 1:])}' seste duyulmadı")
    # eşleşmeyenler: komşular arasında harf sayısıyla dağıt
    i = 0
    while i < len(kel):
        if zaman[i] is not None:
            i += 1
            continue
        j = i
        while j < len(kel) and zaman[j] is None:
            j += 1
        sol = zaman[i - 1][1] if i else duy[0][1]
        sag = zaman[j][0] if j < len(kel) else duy[-1][2]
        toplam = sum(len(kel[x][1]) for x in range(i, j))
        t = sol
        for x in range(i, j):
            d = (sag - sol) * len(kel[x][1]) / toplam
            zaman[x] = (t, t + d * 0.9)
            t += d
        i = j
    sure = wav_sure(yol)
    sonuc = []
    for bi, (nolar, _) in enumerate(birimler):
        k = [(w, *zaman[x]) for x, (b, w) in enumerate(kel) if b == bi]
        sonuc.append({"nolar": nolar, "kelimeler": [{"w": w, "s": round(s, 3), "e": round(e, 3)} for w, s, e in k]})
    # kesim noktası: iki cümle arasındaki sessizliğin ortası
    for bi, b in enumerate(sonuc):
        ilk, son = b["kelimeler"][0]["s"], b["kelimeler"][-1]["e"]
        sol = (sonuc[bi - 1]["kelimeler"][-1]["e"] + ilk) / 2 if bi else 0.0
        sag = (son + sonuc[bi + 1]["kelimeler"][0]["s"]) / 2 if bi + 1 < len(sonuc) else sure
        b["kaynakBas"] = round(max(sol, ilk - 0.08), 3)
        b["kaynakSon"] = round(min(sag, son + 0.15), 3)
    return sonuc, eslesen


def calistir(v: Video) -> str:
    g = v.ayar["gemini"]
    c = oku_json(v.yol("ceviri.json"))
    birimler = [((u["no"] if isinstance(u["no"], list) else [u["no"]]), u["es"].strip()) for u in c["cumleler"]]
    metin = " ".join(es for _, es in birimler)
    ozet = hashlib.sha1(f"{g['model']}|{g['ses']}|{g['dil']}|{metin}".encode()).hexdigest()[:10]
    onbellek = v.yol("ses_onbellek", f"google_{g['ses']}_{ozet}.wav")
    if onbellek.exists():
        not_ = "ses önbellekten (kota harcanmadı)"
    else:
        x, hiz = _gemini(metin, g)
        onbellek.parent.mkdir(exist_ok=True)
        wav_yaz(onbellek, x, hiz)
        not_ = f"Gemini isteği atıldı (bugün {_kota(sinir=g['gunluk_kota'])}/{g['gunluk_kota']})"
    x, hiz = wav_oku(onbellek)
    x = x.mean(0, keepdims=True)
    k = g["hedef_rms"] / max(rms(x), 1e-6)
    x = np.clip(x * min(k, 0.97 / max(np.abs(x).max(), 1e-6)), -1, 1)
    wav_yaz(v.yol("es_ses.wav"), x, hiz)
    sonuc, eslesen = _hizala(v.yol("es_ses.wav"), birimler, v.ayar["whisper"]["es_model"])
    yaz_json(v.yol("es_hizalama.json"), {"sure": round(wav_sure(v.yol("es_ses.wav")), 3), "eslesme": round(eslesen, 3),
                                          "birimler": sonuc})
    return f"{not_} · {wav_sure(v.yol('es_ses.wav')):.1f} sn ses · kelime eşleşmesi %{eslesen * 100:.0f}"


def dogrula(v: Video) -> None:
    h = oku_json(v.yol("es_hizalama.json"))
    c = oku_json(v.yol("ceviri.json"))
    if not h or not v.yol("es_ses.wav").exists():
        raise Hata("es_ses.wav / es_hizalama.json yok")
    if len(h["birimler"]) != len(c["cumleler"]):
        raise Hata("hizalama ile çeviri cümle sayısı tutmuyor (çeviri değişmiş olabilir)")
    if h["eslesme"] < 0.8:
        raise Hata(f"Whisper seslendirmenin yalnız %{h['eslesme'] * 100:.0f}'ini metinle eşleyebildi")
    onceki = 0.0
    for b in h["birimler"]:
        if not (onceki - 0.01 <= b["kaynakBas"] < b["kaynakSon"] <= h["sure"] + 0.01):
            raise Hata(f"cümle {b['nolar']} ses aralığı geçersiz")
        onceki = b["kaynakSon"]
