"""1) indir — kaynaktan görüntü + ses (WAV) + meta.

- YouTube: yt-dlp görüntüyü ve sesi AYRI indirir (birleştirme yok → FFmpeg gerekmez), ses PyAV ile WAV'a çözülür.
- Klasör (Hamdi abinin gönderdikleri): dosya kopyalanır, ses PyAV ile WAV'a çözülür.

Çıktı: kaynak/video.<uzantı> · kaynak/ses.wav (44,1 kHz stereo) · kaynak/meta.json
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from .ortak import Hata, Video, iz, oku_json, sesi_wav_yap, wav_sure, yaz_json

AD = "indir"
ONCEKI: list[str] = []
GIRDILER: list[str] = []
CIKTILAR = ["kaynak"]
AYAR = ()
SURUM = 1

GORUNTU = "bv*[ext=mp4][vcodec^=avc1]/bv*[ext=mp4]"
SES = "ba[ext=m4a]/ba"
GORUNTU_HLS = "bv*[protocol^=m3u8][vcodec^=avc1]/bv*[protocol^=m3u8]"
SES_HLS = "ba[protocol^=m3u8]"


def ek_iz(v: Video) -> str:
    # klasör dosyası: yalnız ADI (2026-12-31) — GitHub işçisinde sunucunun giris/ dosyası yok; içerik izi orada "<yok>" verip
    # bitmiş indir'i yeniden çalıştırıyor ve "dosya yok" ile düşüyordu (WhatsApp'tan gelen Hamdi videoları)
    return v.kayit.get("url") or "dosya:" + Path(v.kayit["dosya"]).name


def _ytdlp(*arg: str) -> str:
    r = subprocess.run(["yt-dlp", "-q", "--no-warnings", "--no-progress", "--fixup", "never", *arg],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Hata("yt-dlp: " + (r.stderr.strip().splitlines() or ["?"])[-1])
    return r.stdout


def calistir(v: Video) -> str:
    k = v.yol("kaynak")
    shutil.rmtree(k, ignore_errors=True)
    k.mkdir(parents=True)
    if v.kayit["kaynak"] == "youtube":
        url = v.kayit["url"]
        for ad, bicim, yedek in (("video", GORUNTU, GORUNTU_HLS), ("ses_ham", SES, SES_HLS)):
            try:
                _ytdlp("-f", bicim, "-o", str(k / f"{ad}.%(ext)s"), url)
            except Hata as e:  # bazı videolarda DASH (https) parçaları 403 veriyor, m3u8 iniyor (IiBHOeJVkVg, 2026-12-17)
                if "403" not in str(e):
                    raise
                for p in k.glob(f"{ad}.*"):
                    p.unlink()
                _ytdlp("-f", yedek, "-o", str(k / f"{ad}.%(ext)s"), url)
        meta = json.loads(_ytdlp("--skip-download", "--print",
                                 "%(.{id,title,description,duration,upload_date,channel,webpage_url})j", url))
        ham = next(k.glob("ses_ham.*"))
        sesi_wav_yap(ham, k / "ses.wav")
        ham.unlink()
        video = next(k.glob("video.*"))
    else:
        kaynak = Path(v.kayit["dosya"])
        if not kaynak.exists():
            raise Hata(f"dosya yok: {kaynak}")
        video = k / f"video{kaynak.suffix.lower()}"
        shutil.copy2(kaynak, video)
        sesi_wav_yap(video, k / "ses.wav")
        meta = {"id": v.id, "title": kaynak.stem, "dosya": str(kaynak)}

    import av
    with av.open(str(video)) as c:
        s = c.streams.video[0]
        oran = s.average_rate
        meta.update(video=f"kaynak/{video.name}", genislik=s.codec_context.width, yukseklik=s.codec_context.height,
                    fps=float(oran), fps_kesir=f"{oran.numerator}/{oran.denominator}",
                    sure=round(float(c.duration / 1e6), 3), kodek=s.codec_context.name)
    yaz_json(k / "meta.json", meta)
    return (f"{meta['genislik']}x{meta['yukseklik']} · {meta['fps']:.3f} kare/sn · {meta['sure']:.1f} sn · "
            f"{meta['kodek']} · {meta.get('title', '')}")


def dogrula(v: Video) -> None:
    m = oku_json(v.yol("kaynak", "meta.json"))
    if not m:
        raise Hata("meta.json yok")
    video, ses = v.yol(m["video"]), v.yol("kaynak", "ses.wav")
    if not video.exists() or video.stat().st_size < 10_000:
        raise Hata(f"görüntü dosyası yok ya da boş: {video.name}")
    if not ses.exists():
        raise Hata("ses.wav yok")
    fark = abs(wav_sure(ses) - m["sure"])
    if fark > 0.6:
        raise Hata(f"ses ({wav_sure(ses):.2f} sn) ile görüntü ({m['sure']:.2f} sn) süresi tutmuyor")
    if m["genislik"] < 100 or m["fps"] <= 0:
        raise Hata("görüntü bilgisi geçersiz")
