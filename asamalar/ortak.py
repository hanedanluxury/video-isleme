"""Hat motorunun ortak parçaları: video kaydı, durum dosyası, iz (hash), günlük, ses dosyası yardımcıları.

FFmpeg komutu YOK: ses PyAV ile çözülür, WAV Python'un `wave` modülüyle yazılır.
"""
from __future__ import annotations

import hashlib
import json
import os
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent.parent
IS = KOK / "is"
LOGLAR = KOK / "loglar"


class Hata(Exception):
    """Aşama başarısız. Mesaj durum.json'a ve günlüğe yazılır."""


class ClaudeBekliyor(Exception):
    """Aşama Claude'un işini bekliyor (çeviri, görsel kontrol, yayın metni)."""


# ── JSON ──────────────────────────────────────────────────────────────────────

def oku_json(yol, varsayilan=None):
    try:
        return json.loads(Path(yol).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return varsayilan


def yaz_json(yol, veri) -> None:
    """Önce geçici dosyaya yazar, sonra yer değiştirir: yarıda kesilse bile dosya bozulmaz."""
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_name(yol.name + ".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(gecici, yol)


def ayarlar() -> dict:
    """ayarlar.json + (varsa) makineye özel ayarlar.yerel.json (sunucu/Colab klasör yolları; üst düzey anahtarları ezer)."""
    a = oku_json(KOK / "ayarlar.json")
    if (KOK / "ayarlar.yerel.json").exists():
        for k, v in oku_json(KOK / "ayarlar.yerel.json").items():  # bölümler (ör. "gemini") tek tek birleşir
            if isinstance(v, dict) and isinstance(a.get(k), dict):
                a[k].update(v)
            else:
                a[k] = v
    return a


def simdi() -> str:
    return datetime.now().isoformat(timespec="seconds")


def kuyruk_guncelle(vid: str, **alanlar) -> None:
    """kuyruk.json'daki bir videonun kaydına alan ekler/değiştirir (ör. bitti=True, cikti=...)."""
    yol = KOK / "kuyruk.json"
    k = oku_json(yol, {"videolar": []})
    for r in k["videolar"]:
        if r["id"] == vid:
            r.update(alanlar)
    yaz_json(yol, k)


def dosya_adi(baslik: str) -> str:
    """İspanyolca başlıktan dosya adı: '¿Un animal o una fábrica perfecta?' → 'un-animal-o-una-fabrica-perfecta'."""
    import re
    import unicodedata
    t = unicodedata.normalize("NFKD", baslik).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "video"


# ── İz (içerik özeti) ─────────────────────────────────────────────────────────

def iz(yollar, ek: str = "") -> str:
    """Dosyaların içeriğinden (klasörlerde dosya adı + boyutundan) kısa özet.
    Girdi izi değişirse aşama yeniden çalışır; değişmezse atlanır."""
    h = hashlib.sha1(ek.encode())
    for y in map(Path, yollar):
        h.update(y.name.encode())
        if y.is_dir():
            for f in sorted(p for p in y.rglob("*") if p.is_file()):
                h.update(f"{f.relative_to(y).as_posix()}:{f.stat().st_size};".encode())
        elif y.is_file():
            with open(y, "rb") as f:
                for parca in iter(lambda: f.read(1 << 20), b""):
                    h.update(parca)
        else:
            h.update(b"<yok>")
    return h.hexdigest()[:16]


# ── Günlük ────────────────────────────────────────────────────────────────────

def log(*parcalar, yalniz_dosya: bool = False) -> None:
    metin = " ".join(str(p) for p in parcalar)
    an = datetime.now()
    if not yalniz_dosya:
        print(f"{an:%H:%M:%S} {metin}", flush=True)
    LOGLAR.mkdir(exist_ok=True)
    with open(LOGLAR / f"{an:%Y-%m-%d}.log", "a", encoding="utf-8") as f:
        f.write(f"{an:%H:%M:%S} {metin}\n")


# ── Video kaydı ───────────────────────────────────────────────────────────────

class Video:
    """Kuyruktaki bir video: is/<id>/ klasörü ve durum.json'u."""

    def __init__(self, kayit: dict, ayar: dict):
        self.kayit = kayit
        self.id = kayit["id"]
        self.ayar = ayar
        self.klasor = IS / self.id
        self.durum_yolu = self.klasor / "durum.json"
        self.durum = oku_json(self.durum_yolu, {"id": self.id, "asamalar": {}})

    def yol(self, *parcalar) -> Path:
        return self.klasor.joinpath(*parcalar)

    def asama(self, ad: str) -> dict:
        return self.durum["asamalar"].get(ad, {})

    def kaydet(self) -> None:
        yaz_json(self.durum_yolu, self.durum)

    def meta(self) -> dict:
        m = oku_json(self.yol("kaynak", "meta.json"))
        if not m:
            raise Hata("kaynak/meta.json yok — önce indir aşaması")
        return m

    def video_yolu(self) -> Path:
        return self.yol(self.meta()["video"])


# ── Ses dosyaları ─────────────────────────────────────────────────────────────

def sesi_wav_yap(kaynak, hedef, hiz: int = 44100) -> None:
    """Herhangi bir ses/video dosyasının ilk ses izini 16 bit stereo WAV'a çözer (PyAV)."""
    import av

    with av.open(str(kaynak)) as c:
        if not c.streams.audio:
            raise Hata(f"ses izi yok: {kaynak}")
        rs = av.AudioResampler(format="s16", layout="stereo", rate=hiz)
        with wave.open(str(hedef), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(hiz)
            for kare in c.decode(audio=0):
                for p in rs.resample(kare):
                    w.writeframes(p.to_ndarray().tobytes())
            for p in rs.resample(None):
                w.writeframes(p.to_ndarray().tobytes())


def wav_oku(yol) -> tuple[np.ndarray, int]:
    """→ (kanal, örnek) float32 [-1, 1], örnekleme hızı."""
    with wave.open(str(yol), "rb") as w:
        if w.getsampwidth() != 2:
            raise Hata(f"yalnız 16 bit WAV okunur: {yol}")
        n, k, hiz = w.getnframes(), w.getnchannels(), w.getframerate()
        x = np.frombuffer(w.readframes(n), "<i2").astype(np.float32) / 32768
    return x.reshape(-1, k).T.copy(), hiz


def wav_yaz(yol, x: np.ndarray, hiz: int) -> None:
    """(kanal, örnek) float dizisini 16 bit WAV olarak yazar."""
    x = np.atleast_2d(np.asarray(x, dtype=np.float32))
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(x.shape[0])
        w.setsampwidth(2)
        w.setframerate(hiz)
        w.writeframes((np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes())


def wav_sure(yol) -> float:
    with wave.open(str(yol), "rb") as w:
        return w.getnframes() / w.getframerate()


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x)))) if x.size else 0.0


def zaman_esnet(x: np.ndarray, hiz: float, sr: int) -> np.ndarray:
    """Konuşmayı TONU KORUYARAK hızlandırır (WSOLA: dalga biçimi benzerliğiyle üst üste bindirme).
    Remotion'un playbackRate'i tonu da yükseltiyordu (2026-12-05 ölçüm: 1,3x'te Charon 110 → 145 Hz) ve
    toneFrequency Windows'ta render'ı çökertti; bu yüzden hızlandırma burada yapılır. x: mono float, hiz ≥ 1."""
    if hiz <= 1.005 or len(x) < sr // 10:
        return x.astype(np.float32)
    n = int(0.03 * sr)                      # 30 ms pencere
    hs = n // 2                             # çıktı adımı
    ha = hs * hiz                           # girdi adımı
    tol = int(0.012 * sr)                   # ±12 ms arama
    pencere = np.hanning(n).astype(np.float32)
    xp = np.concatenate([np.zeros(tol, np.float32), x.astype(np.float32), np.zeros(n + tol, np.float32)])
    hedef_uzunluk = int(round(len(x) / hiz))
    y = np.zeros(hedef_uzunluk + 2 * n, np.float32)
    ag = np.zeros_like(y)
    onceki, k = tol, 0
    while True:
        cikis = k * hs
        ideal = int(round(k * ha)) + tol
        if ideal + n + tol >= len(xp) or cikis + n > len(y):
            break
        if k == 0:
            secilen = ideal
        else:
            devam = xp[onceki + hs:onceki + hs + n]          # bir önceki parçanın doğal devamı
            alt = max(0, ideal - tol)
            aday = xp[alt:ideal + tol + n]
            secilen = alt + int(np.argmax(np.correlate(aday, devam, "valid")))
        y[cikis:cikis + n] += xp[secilen:secilen + n] * pencere
        ag[cikis:cikis + n] += pencere
        onceki, k = secilen, k + 1
    y = y / np.maximum(ag, 1e-3)
    return y[:hedef_uzunluk]
