"""Reels'te koyu (lacivert) zemin + beyaz yazılı tabelayı her karede yeniden bulur; beyaz yazıyı zemin rengiyle siler, yerine
İspanyolcasını yazar (oklar korunur). Kamera dönüşü/kararma olan sahnelerde optik akış yerine kullanılır.
Kullanım: python -I deneme/tabela_lacivert.py <ayar.json> [--test=<klasor>]
ayar: {"video", "araliklar": [[a,b],...], "arama": [x1,y1,x2,y2], "satirlar": ["..",".."], "yazi_orani": 0.74,
       "font": "arialbd.ttf", "min_alan": 6000}"""
import cv2, numpy as np, json, sys, os, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
A = json.load(open(sys.argv[1], encoding='utf-8'))
test = next((a[7:] for a in sys.argv if a.startswith('--test=')), None)
V = A['video']; ax1, ay1, ax2, ay2 = A['arama']; ORAN = A.get('yazi_orani', 0.74)
FONT = 'C:/Windows/Fonts/' + A.get('font', 'arialbd.ttf')
def isle_mi(i): return any(a <= i <= b for a, b in A['araliklar'])

def bul(f):
    r = f[ay1:ay2, ax1:ax2]; hsv = cv2.cvtColor(r, cv2.COLOR_BGR2HSV)
    b, g, rr = [r[..., k].astype(int) for k in range(3)]
    m = ((hsv[..., 0] >= 98) & (hsv[..., 0] <= 116) & (hsv[..., 1] > 90) & (hsv[..., 2] < 120) & (hsv[..., 2] > 6) & (b - rr > 6)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2: return None
    k = 1 + int(np.argmax(st[1:, 4]))
    x, y, w, h, a = st[k]
    if a < A.get('min_alan', 6000) or not (1.6 < w / max(h, 1) < 3.6): return None
    return x + ax1, y + ay1, w, h, (lab == k)

SON = [None]
def isle(f):
    s = bul(f)
    if s is None:
        if SON[0] is None or cv2.cvtColor(f[ay1:ay2, ax1:ax2], cv2.COLOR_BGR2GRAY).mean() > 45:
            SON[0] = None; return f, None
        x, y, w, h = SON[0]; kmask = np.zeros((ay2 - ay1, ax2 - ax1), bool); kmask[y - ay1:y - ay1 + h, x - ax1:x - ax1 + w] = True
    else:
        x, y, w, h, kmask = s; SON[0] = (x, y, w, h)
    f = f.copy()
    roi = f[y:y + h, x:x + w]; g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype(int)
    ic = np.zeros((h, w), bool); ic[int(h * .06):int(h * .94), int(w * .03):int(w * ORAN)] = True
    zemin = np.median(g[kmask[y - ay1:y - ay1 + h, x - ax1:x - ax1 + w] & ic & (g < np.percentile(g[ic], 45))]) if ic.any() else 30
    sec = kmask[y - ay1:y - ay1 + h, x - ax1:x - ax1 + w] & ic & (g < np.percentile(g[ic], 45))
    zemin = np.median(g[sec]) if sec.any() else np.percentile(g[ic], 30)
    ust = np.percentile(g[ic], 99.5); yazi = ic & (g > zemin + max(5, .22 * (ust - zemin)))
    if yazi.sum() < 30 or ust - zemin < 6: return f, (x, y, w, h)
    renk = np.percentile(roi[yazi], 90, axis=0)
    m = cv2.dilate(yazi.astype(np.uint8) * 255, np.ones((7, 7), np.uint8))
    m[~ic] = 0
    roi2 = cv2.inpaint(roi, m, 6, cv2.INPAINT_TELEA)
    # İspanyolca yazı: iki satır, her biri yarı yükseklikte, yazı alanına sığacak boyda
    lay = Image.new('L', (w, h), 0); d = ImageDraw.Draw(lay); n = len(A['satirlar'])
    gw = w * (ORAN - .06); boy = int(h / n * .5)
    while boy > 6 and max(ImageFont.truetype(FONT, boy).getlength(t) for t in A['satirlar']) > gw: boy -= 1
    ft = ImageFont.truetype(FONT, boy)
    for k2, t in enumerate(A['satirlar']):
        d.text((w * .05, h * (k2 + .5) / n), t, font=ft, fill=255, anchor='lm')
    a = cv2.GaussianBlur(np.array(lay).astype(np.float32) / 255, (0, 0), max(.6, h / 150))[..., None]
    roi2 = (roi2 * (1 - a) + renk[None, None, :] * a).astype(np.uint8)
    f[y:y + h, x:x + w] = roi2
    return f, (x, y, w, h)

cap = cv2.VideoCapture(V); FPS = cap.get(5)
if test:
    os.makedirs(test, exist_ok=True); im = []
    for i in A.get('test_kareler', []):
        cap.set(1, i); ok, f = cap.read(); g2, b = isle(f)
        o = f[ay1:ay2, ax1:ax2].copy(); y2_ = g2[ay1:ay2, ax1:ax2].copy()
        cv2.putText(o, f"{i} {'-' if b is None else ''}", (5, 30), 0, 1, (0, 0, 255), 2)
        im.append(cv2.resize(np.hstack([o, y2_]), None, fx=.5, fy=.5))
    while len(im) % 3: im.append(np.zeros_like(im[0]))
    cv2.imwrite(f"{test}/tabela.jpg", np.vstack([np.hstack(im[k:k + 3]) for k in range(0, len(im), 3)])); sys.exit()
d_ = os.path.dirname(V); ad = os.path.basename(V); yedek = os.path.join(d_, 'eski-surum', ad.replace('.mp4', '_tabela-turkce.mp4'))
if not os.path.exists(yedek): shutil.copyfile(V, yedek)
cap = cv2.VideoCapture(yedek); Wd, Hd = int(cap.get(3)), int(cap.get(4)); gec = V.replace('.mp4', '.yeni.mp4')
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{Wd}x{Hd}", "-r", str(FPS), "-i", "-", "-i", yedek,
                      "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", gec], stdin=subprocess.PIPE)
i = 0; bos = []
while True:
    ok, f = cap.read()
    if not ok: break
    if isle_mi(i):
        f, b = isle(f)
        if b is None: bos.append(i)
    p.stdin.write(f.tobytes()); i += 1
p.stdin.close(); p.wait(); shutil.copyfile(gec, V); os.remove(gec); print('kare', i, 'tabela bulunamayan', bos)
