"""ProPainter denemesi için girdi: altyazı bölgesinin kırpılmış videosu + aynı boyda yazı maskesi videosu.

  python -I deneme/propainter_hazirla.py <id> <bas_sn> <son_sn> <y1> <y2> [maske_y1 maske_y2]
Maske, temizle'nin (SURUM 4) kare-kare "kısa süre sabit, harf boyunda beyaz+koyu kenar" kuralıyla aynı; yalnız
inpaint yerine maske yazılır. y1..y2 kırpma (8'in katına yuvarlanır); maske yalnız maske_y1..maske_y2 satırlarında.
Çıktı: is/<id>/pp/kirp.mp4, is/<id>/pp/maske.mp4 (Colab'a yüklenir, ProPainter çıktısı geri yapıştırılır).
"""
import json, subprocess, sys
from collections import deque
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, '.')
from asamalar.temizle import yazi_maskesi, _harf_boyu

vid = sys.argv[1]; bas, son = float(sys.argv[2]), float(sys.argv[3])
y1, y2 = int(sys.argv[4]), int(sys.argv[5])
y2 = y1 + (y2 - y1) // 8 * 8
my1, my2 = (int(sys.argv[6]), int(sys.argv[7])) if len(sys.argv) > 7 else (y1, y2)
d = Path('is') / vid; o = d / 'pp'; o.mkdir(exist_ok=True)
a = json.load(open('ayarlar.json', encoding='utf-8'))['temizle']
cap = cv2.VideoCapture(str(d / 'kaynak' / 'video.mp4')); fps = cap.get(5); W = int(cap.get(3)); H = int(cap.get(4))
azami_y = max(8, round(H * a['azami_harf'])); p = a['pencere']; cek = np.ones((5, 5), np.uint8)
b0, b1 = round(bas * fps), round(son * fps)
def enc(ad, gri=False):
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray' if gri else 'bgr24', '-s', f'{W}x{y2 - y1}',
                             '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-crf', '0' if gri else '12', '-pix_fmt', 'gray' if gri else 'yuv420p',
                             str(o / ad)], stdin=subprocess.PIPE)
ev, em = enc('kirp.mp4'), enc('maske.mp4', True)
son_m = deque(); toplam = None; tampon = deque(); i = 0
def yaz(b, geri, ileri):
    sabit = _harf_boyu(((geri | ileri) * 255).astype(np.uint8), azami_y)
    m = np.zeros(b.shape[:2], np.uint8)
    if np.count_nonzero(sabit) >= a['en_az_piksel']:
        m = cv2.dilate(sabit, cek, iterations=a['genisletme'] + 1)
    m[:my1 - y1] = 0; m[my2 - y1:] = 0
    ev.stdin.write(b.tobytes()); em.stdin.write(m.tobytes())
while True:
    ok, k = cap.read()
    if not ok or i >= b1 + p: break
    if i >= b0 - p:
        b = k[y1:y2].copy(); m = (yazi_maskesi(b) > 0).astype(np.uint8)
        toplam = m.copy() if toplam is None else toplam + m
        son_m.append(m)
        if len(son_m) > p + 1: toplam -= son_m.popleft()
        ps = toplam >= p if len(son_m) == p + 1 else np.zeros(m.shape, bool)
        tampon.append((i, b, ps))
        if len(tampon) > p:
            j, bj, gj = tampon.popleft()
            if b0 <= j < b1: yaz(bj, gj, ps)
    i += 1
for j, bj, gj in tampon:
    if b0 <= j < b1: yaz(bj, gj, gj)
ev.stdin.close(); em.stdin.close(); ev.wait(); em.wait()
json.dump({'bas': bas, 'son': son, 'y1': y1, 'y2': y2, 'fps': fps}, open(o / 'bilgi.json', 'w'))
print('tamam', b1 - b0, 'kare', W, 'x', y2 - y1, [round((o / f).stat().st_size / 1e6, 1) for f in ('kirp.mp4', 'maske.mp4')], 'MB')
