"""Hattın işinden ALTYAZISIZ temiz video: kaynak kareler + temizle yamaları (Türkçe altyazı silinmiş, İspanyolca yok).

  python -I reels/scripts/temiz_video.py <is_id> <cikti.mp4> [--yama-uret]
--yama-uret: yama/ teslimde silindiyse temizle aşamasını hattı kilitlemeden yalnız bu video için yeniden çalıştırır
             (durum.json'a dokunmaz). Elle yapılmış yama düzeltmeleri varsa sonra yeniden uygula.
"""
import json, subprocess, sys
from pathlib import Path
import cv2

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
vid, cikti = sys.argv[1], sys.argv[2]
d = KOK / "is" / vid

if "--yama-uret" in sys.argv or (not (d / "yama").exists() and json.load(open(d / "bant.json", encoding="utf-8")).get("bant")):
    import hat
    from asamalar import temizle
    from asamalar.ortak import Video
    v = Video(hat.kayit_bul(hat.kuyruk(), vid), hat.ayarlar())
    print("temizle:", temizle.calistir(v))

# Kapaklar (Türkçe başlık bandı / ayet levhası üstüne İspanyolca kapak): o anlarda kutu bölgesi hattın çıktısından alınır.
c = json.load(open(d / "ceviri.json", encoding="utf-8"))
kapaklar = c.get("kapaklar") or ([c["kapak"]] if c.get("kapak") else [])
kcap = cv2.VideoCapture(str(d / "cikti.mp4")) if kapaklar else None
altyazilar = json.load(open(d / "kurgu.json", encoding="utf-8")).get("altyazilar", []) if kapaklar else []

y = json.load(open(d / "yama.json", encoding="utf-8")) if (d / "yama.json").exists() else {}
bant = json.load(open(d / "bant.json", encoding="utf-8")).get("bant")
if bant:
    x1, y1, x2, y2 = bant
kareler = set(y.get("kareler") or []) if bant else set()  # gömülü altyazı yoksa yama da yok
_tz = {}
def temiz_kapak(kp):
    """Kapak süresinde hattın altyazısının olmadığı ilk anın çıktı karesi (yoksa None)."""
    key = id(kp)
    if key not in _tz:
        _tz[key] = None; t = kp.get("bas", 0)
        while t < kp["son"]:
            if not any(a["bas"] - 0.2 <= t < a["son"] + 0.2 for a in altyazilar):  # pay: altyazı 0,03'te başlıyorsa t=0 seçilmesin (yL1, 2026-12-13)
                c2 = cv2.VideoCapture(str(d / "cikti.mp4")); c2.set(cv2.CAP_PROP_POS_MSEC, (t + 0.05) * 1000)
                ok2, f2 = c2.read(); _tz[key] = f2 if ok2 else None; break
            t += 0.1
    return _tz[key]

cap = cv2.VideoCapture(str(d / "kaynak" / "video.mp4"))
w, h, fps = int(cap.get(3)), int(cap.get(4)), cap.get(5)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps),
                        "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", cikti], stdin=subprocess.PIPE)
i = 0
while True:
    ok, k = cap.read()
    if not ok: break
    if i in kareler:
        p = cv2.imread(str(d / y["dizin"] / f"{i}.jpg"))
        if p is not None: k[y1:y2, x1:x2] = p
    if kcap is not None:
        okk, kk = kcap.read()
        t = i / fps
        if okk:
            for kp in kapaklar:
                if kp.get("bas", 0) <= t < kp["son"]:
                    a1, b1, a2, b2 = kp["kutu"]
                    satir = list(range(b1, b2))
                    if bant and any(a["bas"] <= t < a["son"] + 0.1 for a in altyazilar):  # o an hattın İspanyolca altyazısı bantta: o satırları kopyalama
                        bs = [r for r in satir if y1 - 12 <= r < y2 + 12]
                        satir = [r for r in satir if not (y1 - 12 <= r < y2 + 12)]
                        tz = temiz_kapak(kp)   # bant satırlarını aynı kapağın altyazısız bir anından al (kaynaktaki levha yazısı sızmasın)
                        if bs and tz is not None: k[bs, a1:a2] = tz[bs, a1:a2]
                    if satir: k[satir, a1:a2] = kk[satir, a1:a2]
    enc.stdin.write(k.tobytes()); i += 1
enc.stdin.close(); print("rc", enc.wait(), i, "kare ->", cikti)
