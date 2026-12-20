"""10) teslim — bitmiş videoyu çıktı klasörüne İspanyolca başlıktan türeyen adla koyar, kuyrukta "bitti" işaretler,
büyük ara dosyaları (yama/, ~130 MB) siler.

- Ad: ceviri.json başlığı → 'un-animal-o-una-fabrica-perfecta.mp4'. Aynı adda BAŞKA bir videonun dosyası varsa -2, -3 eklenir;
  bu videonun önceki teslimi varsa (teslim.json) onun üzerine yazılır.
- Kaynak, sesler, kurgu, çeviri ve önbellek kalır (yeniden render ya da düzeltme için).
- Bitti işaretli video otomatik seçilmez; düzeltmek için `hat.py calistir --id ID` (yamalar gerekiyorsa önce `sifirla ID temizle`).

Çıktı: teslim.json {"dosya", "boyut_mb", "zaman"}
"""
from __future__ import annotations

import shutil
from pathlib import Path

from .ortak import Hata, Video, dosya_adi, kuyruk_guncelle, oku_json, simdi, yaz_json

AD = "teslim"
ONCEKI = ["kontrol"]
GIRDILER = ["cikti.mp4", "ceviri.json"]
CIKTILAR = ["teslim.json"]
AYAR = ("cikti_klasoru",)
SURUM = 1


def calistir(v: Video) -> str:
    kl = Path(v.ayar["cikti_klasoru"])
    kl.mkdir(parents=True, exist_ok=True)
    onceki = (oku_json(v.yol("teslim.json")) or {}).get("dosya")
    temel = dosya_adi(oku_json(v.yol("ceviri.json"))["baslik"])
    hedef, n = kl / f"{temel}.mp4", 2
    while hedef.exists() and str(hedef) != onceki:
        hedef, n = kl / f"{temel}-{n}.mp4", n + 1
    gecici = hedef.with_name(hedef.name + ".tmp")
    shutil.copy2(v.yol("cikti.mp4"), gecici)
    gecici.replace(hedef)
    mb = round(hedef.stat().st_size / 1e6, 1)
    yaz_json(v.yol("teslim.json"), {"dosya": str(hedef), "boyut_mb": mb, "zaman": simdi()})
    kuyruk_guncelle(v.id, bitti=True, cikti=hedef.name, bitis=simdi())
    shutil.rmtree(v.yol("yama"), ignore_errors=True)
    # başlık değiştiyse bu videonun eski adlı teslimi SİLİNMEZ (kullanıcının klasörü) — yalnız not düşülür
    eski = f" · ⚠️ eski adlı teslim duruyor: {Path(onceki).name}" if onceki and onceki != str(hedef) and Path(onceki).exists() else ""
    return f"→ {hedef.name} ({mb} MB) · yamalar silindi{eski}"


def dogrula(v: Video) -> None:
    t = oku_json(v.yol("teslim.json"))
    if not t or not Path(t["dosya"]).exists():
        raise Hata("teslim edilen dosya yok")
    if Path(t["dosya"]).stat().st_size != v.yol("cikti.mp4").stat().st_size:
        raise Hata("teslim edilen dosya cikti.mp4 ile aynı değil")
