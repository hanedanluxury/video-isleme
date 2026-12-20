"""Reels'te kamerayla hareket eden bir tabelanın Türkçe yazısını siler, yerine İspanyolcasını yazar (optik akışla takip).
Kullanım: python -I deneme/tabela_cevir.py <ayar.json> [--test=<klasor>]
ayar: {"video": ..., "ref": 300, "bas": 0, "son": 307, "kutu": [x1,y1,x2,y2], "satirlar": ["..",".."], "font": "georgiab.ttf",
       "renk": [35,35,35], "esik": 95, "takip_alan": [x1,y1,x2,y2]}  (kutu/takip_alan ref karede)"""
import cv2, numpy as np, json, sys, os, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
A = json.load(open(sys.argv[1], encoding='utf-8'))
test = next((a[7:] for a in sys.argv if a.startswith('--test=')), None)
V = A['video']; cap = cv2.VideoCapture(V); FPS = cap.get(5)
fr = []
for i in range(A['son'] + 1):
    ok, f = cap.read(); fr.append(f)
ref = A['ref']; x1, y1, x2, y2 = A['kutu']; tx1, ty1, tx2, ty2 = A['takip_alan']
# geriye/ileriye zincirleme benzerlik dönüşümü: T[i] ref->i (2x3)
T = {ref: np.float32([[1, 0, 0], [0, 1, 0]])}
def gri(i): return cv2.cvtColor(fr[i], cv2.COLOR_BGR2GRAY)
def esle(a, b, Ta):
    ga, gb = gri(a), gri(b)
    m = np.zeros_like(ga); pts = cv2.transform(np.float32([[[tx1, ty1]], [[tx2, ty1]], [[tx2, ty2]], [[tx1, ty2]]]), Ta).astype(np.int32)
    cv2.fillConvexPoly(m, pts.reshape(-1, 2), 255)
    p = cv2.goodFeaturesToTrack(ga, 400, 0.01, 7, mask=m)
    q, st, _ = cv2.calcOpticalFlowPyrLK(ga, gb, p, None, winSize=(31, 31), maxLevel=4)
    M, _ = cv2.estimateAffinePartial2D(p[st == 1], q[st == 1], method=cv2.RANSAC, ransacReprojThreshold=2)
    M3 = np.vstack([M, [0, 0, 1]]); Ta3 = np.vstack([Ta, [0, 0, 1]])
    return (M3 @ Ta3)[:2].astype(np.float32)
for i in range(ref - 1, A['bas'] - 1, -1): T[i] = esle(i + 1, i, T[i + 1])
for i in range(ref + 1, A['son'] + 1): T[i] = esle(i - 1, i, T[i - 1])
# İspanyolca yazı katmanı (ref koordinatı)
W, H = x2 - x1, y2 - y1
ft = ImageFont.truetype('C:/Windows/Fonts/' + A.get('font', 'georgiab.ttf'), A.get('boy', 46))
lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); n = len(A['satirlar'])
for k, t in enumerate(A['satirlar']):
    w = d.textlength(t, font=ft); d.text(((W - w) / 2, H * (k + 0.5) / n), t, font=ft, fill=tuple(A['renk']) + (255,), anchor='lm' if False else 'lm')
lay = np.array(lay)
def isle(i):
    f = fr[i].copy(); M = T[i]
    box = cv2.transform(np.float32([[[x1, y1]], [[x2, y1]], [[x2, y2]], [[x1, y2]]]), M).reshape(-1, 2)
    bx1, by1 = np.floor(box.min(0)).astype(int) - 6; bx2, by2 = np.ceil(box.max(0)).astype(int) + 6
    bx1, by1 = max(bx1, 0), max(by1, 0)
    roi = f[by1:by2, bx1:bx2]
    inner = np.zeros(roi.shape[:2], np.uint8); cv2.fillConvexPoly(inner, (box - [bx1, by1]).astype(np.int32), 255)
    inner = cv2.erode(inner, np.ones((7, 7), np.uint8))
    g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    m = ((g < A.get('esik', 95)) & (inner > 0)).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    f[by1:by2, bx1:bx2] = cv2.inpaint(roi, m, 5, cv2.INPAINT_TELEA)
    # yazıyı yerleştir
    M3 = M.copy(); M3[:, 2] += M[:, :2] @ np.float32([x1, y1])
    wl = cv2.warpAffine(lay, M3, (f.shape[1], f.shape[0]), flags=cv2.INTER_LINEAR)
    a = wl[..., 3:4].astype(np.float32) / 255
    f = (f * (1 - a) + wl[..., 2::-1][..., :3] * a).astype(np.uint8)
    return f, box
if test:
    os.makedirs(test, exist_ok=True)
    for i in range(A['bas'], A['son'] + 1, 30):
        f, box = isle(i); o = fr[i].copy(); cv2.polylines(o, [box.astype(np.int32)], True, (0, 0, 255), 2)
        cv2.imwrite(f"{test}/t{i:04d}.jpg", cv2.resize(np.hstack([o, f]), (1080, 960)))
    sys.exit()
d_ = os.path.dirname(V); ad = os.path.basename(V); yedek = os.path.join(d_, 'eski-surum', ad.replace('.mp4', '_tabela-turkce.mp4'))
if not os.path.exists(yedek): shutil.copyfile(V, yedek)
cap = cv2.VideoCapture(yedek); Wd, Hd = int(cap.get(3)), int(cap.get(4)); gec = V.replace('.mp4', '.yeni.mp4')
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{Wd}x{Hd}", "-r", str(FPS), "-i", "-", "-i", yedek,
                      "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", gec], stdin=subprocess.PIPE)
i = 0
while True:
    ok, f = cap.read()
    if not ok: break
    if A['bas'] <= i <= A['son']: f = isle(i)[0]
    p.stdin.write(f.tobytes()); i += 1
p.stdin.close(); p.wait(); shutil.copyfile(gec, V); os.remove(gec); print('kare', i)
