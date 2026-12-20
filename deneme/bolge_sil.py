"""Yama karelerinde (bant içi) belirli bir kutudaki parlak yazıyı inpaint ile siler (ör. mw2j 'BİN', '20' rakamı kalır).
  python -I deneme/bolge_sil.py <id> <bas_sn> <son_sn> x1 y1 x2 y2 [--esik=170] [--genis=2]   (kutu tam kare koordinatında)
Önce yama/'yı yedekler (yama_yedek_bolge/). yama.json yama_izi güncellenir. (2026-12-14)"""
import sys, json, shutil, cv2, numpy as np
from pathlib import Path
sys.path.insert(0, '.')
from asamalar.ortak import iz
vid, t1, t2 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); X1, Y1, X2, Y2 = map(int, sys.argv[4:8])
G = int(next((a.split('=')[1] for a in sys.argv if a.startswith('--genis=')), 2))
E = int(next((a.split('=')[1] for a in sys.argv if a.startswith('--esik=')), 170))
d = Path('is') / vid; y = json.load(open(d / 'yama.json', encoding='utf-8')); yd = d / y['dizin']
bx1, by1, bx2, by2 = json.load(open(d / 'bant.json', encoding='utf-8'))['bant']
fps = cv2.VideoCapture(str(d / 'kaynak' / 'video.mp4')).get(5)
yedek = d / 'yama_yedek_bolge'; yedek.mkdir(exist_ok=True)  # var olan yedeğin üstüne yazmaz
n = 0
for k in range(round(t1 * fps), round(t2 * fps) + 1):
    p = yd / f'{k}.jpg'
    if not p.exists(): print('yama yok', k); continue
    if not (yedek / p.name).exists(): shutil.copy(p, yedek / p.name)
    im = cv2.imread(str(p)); m = np.zeros(im.shape[:2], np.uint8)
    a1, b1, a2, b2 = X1 - bx1, Y1 - by1, X2 - bx1, Y2 - by1
    r = im[b1:b2, a1:a2]; m[b1:b2, a1:a2] = (r.min(axis=2) > E).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((5, 5), np.uint8), iterations=G)
    cv2.imwrite(str(p), cv2.inpaint(im, m, 6, cv2.INPAINT_TELEA), [cv2.IMWRITE_JPEG_QUALITY, 92]); n += 1
y['yama_izi'] = iz([yd]); json.dump(y, open(d / 'yama.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('silinen kare', n, 'yama_izi', y['yama_izi'])
