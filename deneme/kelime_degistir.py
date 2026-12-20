"""Reels'te görüntüye gömülü sabit beyaz bir kelimeyi (ör. Türkçe "BİN") siler, yerine başka kelime yazar.
Kullanım: python -I deneme/kelime_degistir.py <reels.mp4> <is.json> [--test=<png_klasoru>]
is.json: [{"bas":261,"son":305,"kutu":[x1,y1,x2,y2],"metin":"MIL","font":"georgiab.ttf","boy":150,"esik":170,"alt_sinir":null}]
alt_sinir: bu y'den aşağısına dokunma (altyazı bandı). Asıl hâl Reels/eski-surum/<ad>_turkce-kelime.mp4."""
import cv2, numpy as np, json, sys, os, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
V = sys.argv[1]; ISLER = json.load(open(sys.argv[2], encoding='utf-8'))
test = next((a[7:] for a in sys.argv if a.startswith('--test=')), None)
d_ = os.path.dirname(V); ad = os.path.basename(V); yedek = os.path.join(d_, 'eski-surum', ad.replace('.mp4', '_turkce-kelime.mp4'))
if not test and not os.path.exists(yedek): shutil.copyfile(V, yedek)
src = yedek if os.path.exists(yedek) else V
def katman(s, W, H):
    ft = ImageFont.truetype('C:/Windows/Fonts/' + s['font'], s['boy'])
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    x1, y1, x2, y2 = s['kutu']; cx, cy = (x1 + x2) / 2 + s.get('dx', 0), (y1 + y2) / 2 + s.get('dy', 0)
    gol = tuple(s.get('golge', [0, 0, 0, 110]))
    dr.multiline_text((cx + 3, cy + 4), s['metin'], font=ft, fill=gol, anchor='mm', align='center', spacing=s.get('aralik', 4))
    dr.multiline_text((cx, cy), s['metin'], font=ft, fill=tuple(s.get('renk', [248, 248, 244])) + (255,), anchor='mm', align='center', spacing=s.get('aralik', 4))
    return np.array(im)
cap = cv2.VideoCapture(src); FPS = cap.get(5); W, H = int(cap.get(3)), int(cap.get(4))
LAY = [katman(s, W, H) for s in ISLER]
REF = []   # her iş için en çok yazı pikseli (opaklık oranı için)
def isle(i, f):
    for s, L in zip(ISLER, LAY):
        if not (s['bas'] <= i <= s['son']): continue
        x1, y1, x2, y2 = s['kutu']; alt = s.get('alt_sinir') or H
        roi = f[y1:y2, x1:x2]; g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        m = ((g < s['esik']) if s.get('koyu') else (g > s.get('esik', 170))).astype(np.uint8) * 255
        if alt < y2: m[max(alt - y1, 0):] = 0
        n = int((m > 0).sum()); a = min(1.0, n / s['tam']) if s.get('tam') else 1.0
        m = cv2.dilate(m, np.ones((s.get("genislet", 7),) * 2, np.uint8))
        if s.get('tum') and n > 0: m[:] = 255   # kutunun tamamını doldur (düz/bulanık zemin)
        P = 12; X1, Y1, X2, Y2 = max(x1 - P, 0), max(y1 - P, 0), min(x2 + P, W), min(y2 + P, H)
        big = f[Y1:Y2, X1:X2].copy(); mb = np.zeros(big.shape[:2], np.uint8); mb[y1 - Y1:y2 - Y1, x1 - X1:x2 - X1] = m
        r = cv2.inpaint(big, mb, 7, cv2.INPAINT_TELEA)
        if s.get('bulanik'):   # bulanık zeminde inpaint lekesini yumuşat (yumuşak kenarlı)
            k = s['bulanik']; bl = cv2.GaussianBlur(r, (0, 0), k)
            w = cv2.GaussianBlur((mb > 0).astype(np.float32), (0, 0), 8)[..., None]
            r = (r * (1 - w) + bl * w).astype(np.uint8)
        f[Y1:Y2, X1:X2] = r
        al = L[..., 3:4].astype(np.float32) / 255 * a
        if alt < H: al[alt:] = 0
        f[:] = (f * (1 - al) + L[..., 2::-1] * al).astype(np.uint8)
    return f
if test:
    os.makedirs(test, exist_ok=True)
    for s in ISLER:
        for k in (s['bas'], (s['bas'] + s['son']) // 2, s['son']):
            cap.set(1, k); ok, f = cap.read(); cv2.imwrite(f"{test}/k{k}.jpg", np.hstack([f, isle(k, f.copy())])[200:1500:2, ::2])
    sys.exit()
gec = V.replace('.mp4', '.yeni.mp4')
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", src,
                      "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", gec], stdin=subprocess.PIPE)
i = 0
while True:
    ok, f = cap.read()
    if not ok: break
    p.stdin.write(isle(i, f).tobytes()); i += 1
p.stdin.close(); p.wait(); shutil.copyfile(gec, V); os.remove(gec); print(ad, 'kare', i)
