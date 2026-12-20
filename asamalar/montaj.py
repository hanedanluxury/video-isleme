"""9) montaj — Remotion ile son videoyu üretir: temiz görüntü (orijinal + yamalar) + ayrılmış müzik + İspanyolca ses + altyazı.

FFmpeg komutu YOK: `npx remotion render` (montaj/ projesi, kompozisyon "Ceviri", girdi kurgu.json).
Remotion'a yalnız gereken dosyalar verilir: is/<id>/_remotion/ klasörüne sabit bağlantı (hard link; aynı diskte kopya yapmaz).
Boyut: crf + azami bit hızı (ayarlar.json → montaj) — hedef 20-30 MB.

Çıktı: cikti.mp4 (is/<id>/ içinde; teslim aşaması çıktı klasörüne kopyalar)
"""
from __future__ import annotations

import os
import shutil
import subprocess

from .ortak import KOK, Hata, Video, oku_json

AD = "montaj"
ONCEKI = ["kurgu"]
GIRDILER = ["kurgu.json", "@video", "es_ses_kurgu.wav", "muzik.wav", "yama.json"]
CIKTILAR = ["cikti.mp4"]
AYAR = ("montaj",)
SURUM = 1

MONTAJ = KOK / "montaj"


def _bagla(kaynak, hedef) -> None:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(kaynak, hedef)
    except OSError:
        shutil.copy2(kaynak, hedef)


def calistir(v: Video) -> str:
    a = v.ayar["montaj"]
    k = oku_json(v.yol("kurgu.json"))
    pub = v.yol("_remotion")
    shutil.rmtree(pub, ignore_errors=True)
    dosyalar = [k["video"], k["ses"]] + ([k["muzik"]] if k["muzik"] else [])
    if k["yama"]:
        if not v.yol(k["yama"]["dizin"]).exists():
            raise Hata("yama dosyaları teslimden sonra silinmiş — önce: python -I hat.py sifirla " + v.id + " temizle")
        dosyalar += [f"{k['yama']['dizin']}/{n}.jpg" for n in k["yama"]["kareler"]]
    for d in dosyalar:
        _bagla(v.yol(d), pub / d)
    for y in (MONTAJ / "yazitipi").glob("*.ttf"):  # Selawik: her makinede aynı yazı tipi (Ceviri.tsx)
        _bagla(y, pub / "yazitipi" / y.name)

    gecici = v.yol("cikti.tmp.mp4")
    npx = shutil.which("npx") or "npx"
    komut = [npx, "remotion", "render", "src/index.ts", "Ceviri", str(gecici),
             f"--props={v.yol('kurgu.json')}", f"--public-dir={pub}", "--codec=h264",
             f"--crf={a['crf']}", f"--max-rate={a['azami_bitrate']}", f"--buffer-size={a['tampon']}",
             f"--audio-bitrate={a['ses_bitrate']}", "--log=error",
             "--timeout=120000"]  # kare başı bekleme 2 dk: yavaş makinede (Colab 2 çekirdek) yazı tipi/yama yüklemesi 30 sn'yi aşabiliyor
    try:
        r = subprocess.run(komut, cwd=MONTAJ, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=a["zaman_asimi_dk"] * 60)
    except subprocess.TimeoutExpired:
        raise Hata(f"Remotion {a['zaman_asimi_dk']} dakikada bitmedi (bilgisayar uyudu mu?)") from None
    finally:
        shutil.rmtree(pub, ignore_errors=True)
    if r.returncode or not gecici.exists():
        satirlar = [s for s in (r.stderr + r.stdout).replace("\r", "\n").splitlines() if s.strip() and "Rendered " not in s]
        v.yol("montaj_hata.txt").write_text(r.stderr + "\n----\n" + r.stdout, encoding="utf-8")  # tam metin (kırpılmasın)
        raise Hata("Remotion: " + " | ".join(satirlar[-6:])[-600:])
    os.replace(gecici, v.yol("cikti.mp4"))
    mb = v.yol("cikti.mp4").stat().st_size / 1e6
    return f"{mb:.1f} MB · {k['sure']:.1f} sn"


def dogrula(v: Video) -> None:
    import av

    yol = v.yol("cikti.mp4")
    if not yol.exists() or yol.stat().st_size < 500_000:
        raise Hata("cikti.mp4 yok ya da çok küçük")
    k = oku_json(v.yol("kurgu.json"))
    with av.open(str(yol)) as c:
        if not c.streams.video or not c.streams.audio:
            raise Hata("cikti.mp4'te görüntü ya da ses izi eksik")
        if abs(c.duration / 1e6 - k["sure"]) > 0.25:
            raise Hata(f"cikti.mp4 süresi {c.duration / 1e6:.2f} sn, beklenen {k['sure']:.2f} sn")
