"""Türkçe gömülü altyazılı videoyu İspanyolca altyazılıya çevirme yardımcısı.
Dış API KULLANMAZ: metni okuyup çeviren Claude'un kendisidir.

ADIM 1  python altyazi_isle.py hazirla girdi.mp4
        → is/araliklar.json      (her altyazının zamanı)
        → is/seritler_1.png ...  (numaralı altyazı şeritleri, 10'arlı)
        Claude PNG'lere bakar, her numaranın Türkçesini okur.

ADIM 2  Claude is/ceviri.json yazar:
        {"baslik": "Titulo corto en espanol",
         "parcalar": [{"no": 1, "tr": "...", "es": "..."}, ...]}
        (aynı Türkçe metni taşıyan ardışık numaralar tek kayıt olabilir:
         {"no": [3,4], ...})

ADIM 3  python altyazi_isle.py bitir girdi.mp4 [cikti_klasoru]
        → Türkçe yazı silinir, İspanyolca aynı yere gömülür.
        → cikti_klasoru/<ispanyolca-baslik>.mp4
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import cv2
import numpy as np

IS = Path("is")


def boyut(video):
    cap = cv2.VideoCapture(str(video))
    w, h = int(cap.get(3)), int(cap.get(4))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    return w, h, fps, n


def maske(kare):
    beyaz = (kare.min(axis=2) > 195).astype(np.uint8)
    gri = cv2.cvtColor(kare, cv2.COLOR_BGR2GRAY)
    kenar = (np.abs(cv2.Laplacian(gri, cv2.CV_16S, ksize=3)) > 60).astype(np.uint8)
    return beyaz & cv2.dilate(kenar, np.ones((3, 3), np.uint8))


def bant_bul(video):
    w, h, fps, n = boyut(video)
    cap = cv2.VideoCapture(str(video))
    maskeler = []
    for i in range(0, n, max(1, int(fps / 2))):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, k = cap.read()
        if not ok:
            break
        m = maske(k)
        m[: int(h * 0.40)] = 0
        maskeler.append(m)
    cap.release()
    if not maskeler:
        return None
    yigin = np.stack(maskeler).astype(np.float32)
    # Logo/filigran gibi hep aynı yerde duran yazıları ele: altyazı değişir
    sabit = yigin.mean(0) > 0.6
    yigin[:, sabit] = 0
    say = len(maskeler)
    satir = yigin.sum(axis=(0, 2)) / say
    sutun = yigin.sum(axis=(0, 1)) / say
    if satir.max() < 3:
        return None
    aktif = np.where(satir > max(0.8, satir.max() * 0.06))[0]
    kumeler, bas = [], aktif[0]
    for a, b in zip(aktif, aktif[1:]):
        if b - a > h * 0.06:
            kumeler.append((bas, a))
            bas = b
    kumeler.append((bas, aktif[-1]))
    y1, y2 = max(kumeler, key=lambda k: satir[k[0]:k[1] + 1].sum())
    xs = np.where(sutun > max(0.5, sutun.max() * 0.05))[0]
    x1, x2 = (xs[0], xs[-1]) if len(xs) else (0, w - 1)
    p = int(h * 0.012)
    return [int(max(0, x1 - p)), int(max(0, y1 - p)), int(min(w, x2 + p)), int(min(h, y2 + p))]


def araliklari_bul(video, bant):
    _, _, fps, _ = boyut(video)
    x1, y1, x2, y2 = bant
    cap = cv2.VideoCapture(str(video))
    out, cur, ref, i = [], None, None, 0
    while True:
        ok, k = cap.read()
        if not ok:
            break
        b = k[y1:y2, x1:x2]
        m = cv2.dilate(maske(b), np.ones((3, 3), np.uint8))
        dolu = m.sum() > max(25, m.size * 0.004)
        if cur is not None:
            ayni = dolu and (m | ref).sum() > 0 and (m & ref).sum() / (m | ref).sum() > 0.55
            if not ayni:
                cur["son"] = i / fps
                out.append(cur)
                cur = None
        if dolu and cur is None:
            cur, ref = {"bas": i / fps, "kareler": []}, m
        if cur is not None:
            cur["kareler"].append(b.copy())
            if len(cur["kareler"]) == 3:
                ref = m
        i += 1
    if cur is not None:
        cur["son"] = i / fps
        out.append(cur)
    cap.release()
    return [{"bas": a["bas"], "son": a["son"], "kare": a["kareler"][len(a["kareler"]) // 2]}
            for a in out if a["son"] - a["bas"] >= 0.25]


def hazirla(video):
    global IS
    IS = Path("is") / Path(video).stem
    IS.mkdir(parents=True, exist_ok=True)
    for f in IS.glob("seritler_*.png"):
        f.unlink()
    bant = bant_bul(video)
    if not bant:
        print("Gömülü altyazı bulunamadı.")
        sys.exit(2)
    ar = araliklari_bul(video, bant)
    w = max(a["kare"].shape[1] for a in ar)
    for g in range(0, len(ar), 10):
        parca = []
        for j, a in enumerate(ar[g:g + 10], start=g + 1):
            k = cv2.resize(a["kare"], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            et = np.zeros((k.shape[0], 70, 3), np.uint8)
            cv2.putText(et, str(j), (6, k.shape[0] // 2 + 10), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
            dolgu = np.zeros((k.shape[0], 2 * w - k.shape[1], 3), np.uint8)
            parca += [np.hstack([et, k, dolgu]), np.full((8, 2 * w + 70, 3), 128, np.uint8)]
        cv2.imwrite(str(IS / f"seritler_{g // 10 + 1}.png"), np.vstack(parca))
    json.dump({"video": str(video), "bant": bant,
               "araliklar": [{"no": i + 1, "bas": round(a["bas"], 3), "son": round(a["son"], 3)}
                             for i, a in enumerate(ar)]},
              open(IS / "araliklar.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(ar)} altyazı aralığı. Şeritler: " +
          ", ".join(str(p) for p in sorted(IS.glob('seritler_*.png'))))


def ad(baslik):
    t = unicodedata.normalize("NFKD", baslik).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "video"


def zaman(t):
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def bitir(video, klasor="espanol"):
    global IS
    IS = Path("is") / Path(video).stem
    bilgi = json.load(open(IS / "araliklar.json", encoding="utf-8"))
    cev = json.load(open(IS / "ceviri.json", encoding="utf-8"))
    zam = {a["no"]: a for a in bilgi["araliklar"]}
    seg = []
    for p in cev["parcalar"]:
        nolar = p["no"] if isinstance(p["no"], list) else [p["no"]]
        if not p.get("es", "").strip():
            continue
        seg.append({"bas": zam[min(nolar)]["bas"], "son": zam[max(nolar)]["son"], "es": p["es"].strip()})
    w, h, fps, _ = boyut(video)
    x1, y1, x2, y2 = bilgi["bant"]
    boy, yan = round(h * 0.034), int(w * 0.07)
    ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}", "WrapStyle: 0",
           "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
           "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
           "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           f"Style: Default,DejaVu Sans,{boy},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,"
           f"0,0,1,{max(1, boy // 12)},1,2,{yan},{yan},{max(int(h * 0.03), h - y2)},1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for s in seg:
        ass.append(f"Dialogue: 0,{zaman(s['bas'])},{zaman(s['son'])},Default,,0,0,0,,"
                   + s["es"].replace("\n", " ").replace("{", "(").replace("}", ")"))
    (IS / "es.ass").write_text("\n".join(ass), encoding="utf-8")
    kl = Path(klasor)
    kl.mkdir(parents=True, exist_ok=True)
    cikti = kl / f"{ad(cev.get('baslik', 'video'))}.mp4"
    n = 2
    while cikti.exists():
        cikti = kl / f"{ad(cev.get('baslik', 'video'))}-{n}.mp4"
        n += 1
    ff = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
         "-r", f"{fps}", "-i", "-", "-i", str(Path(video).resolve()), "-map", "0:v", "-map", "1:a?",
         "-vf", "ass=es.ass", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", "-movflags", "+faststart",
         str(cikti.resolve())], stdin=subprocess.PIPE, cwd=str(IS))
    cap = cv2.VideoCapture(str(video))
    cek = np.ones((5, 5), np.uint8)
    while True:
        ok, k = cap.read()
        if not ok:
            break
        b = k[y1:y2, x1:x2]
        bm = (b.min(axis=2) > 170).astype(np.uint8) * 255
        if bm.any():
            k[y1:y2, x1:x2] = cv2.inpaint(b, cv2.dilate(bm, cek, iterations=2), 5, cv2.INPAINT_TELEA)
        ff.stdin.write(k.tobytes())
    cap.release()
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg hatası")
    print("ÇIKTI:", cikti)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("hazirla", "bitir"):
        sys.exit(__doc__)
    hazirla(sys.argv[2]) if sys.argv[1] == "hazirla" else bitir(sys.argv[2], *sys.argv[3:4])
