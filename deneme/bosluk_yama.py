"""Altyazı aralıkları arasındaki geçiş karelerinde (temizle'nin 'sabit yazı' şartına uymayan, yarı saydam/kayan yazı)
kalan Türkçe harfleri gevşek beyaz maskeyle inpaint eder, yama/'ya ekler, yama.json'u günceller.
python -I deneme/bosluk_yama.py <id> <kare,kare,a-b,...> [--pay=2]
"""
import sys, json, cv2, numpy as np
from pathlib import Path
sys.path.insert(0, '.')
from asamalar.ortak import iz
vid = sys.argv[1]; d = Path('is') / vid
pay = int(next((a.split('=')[1] for a in sys.argv if a.startswith('--pay=')), 2))
hedef = set()
for r in sys.argv[2].split(','):
    a, _, b = r.partition('-'); a = int(a); b = int(b or a)
    hedef.update(range(a - pay, b + pay + 1))
y = json.load(open(d / 'yama.json', encoding='utf-8'))
x1, y1, x2, y2 = json.load(open(d / 'bant.json', encoding='utf-8'))['bant']
cap = cv2.VideoCapture(str(d / 'kaynak' / 'video.mp4'))
i = 0; yazilan = []
while True:
    ok, k = cap.read()
    if not ok: break
    if i in hedef:
        b = k[y1:y2, x1:x2].copy()
        mn = b.min(2).astype(np.int16); mx = b.max(2).astype(np.int16)
        m = ((mn > 115) & ((mx - mn) < 60)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        m = cv2.dilate(m, np.ones((5, 5), np.uint8), iterations=2)
        if '--tam' in sys.argv:  # yazının kapladığı dikdörtgenin tamamı (soluk/yarı saydam harfler için)
            g = cv2.dilate(((mn > 90) & ((mx - mn) < 70)).astype(np.uint8), np.ones((5, 5), np.uint8), iterations=2)
            ys, xs = np.nonzero(g)
            m = np.zeros_like(g)
            if len(xs) > 30:
                m[max(0, ys.min() - 3):ys.max() + 4, max(0, xs.min() - 4):xs.max() + 5] = 1
        if m.any() and '--tam' in sys.argv:
            src = cv2.imread(str(d / y['dizin'] / f'{i}.jpg')) if (d / y['dizin'] / f'{i}.jpg').exists() else b
            cv2.imwrite(str(d / y['dizin'] / f'{i}.jpg'), cv2.inpaint(b, m, 7, cv2.INPAINT_TELEA), [cv2.IMWRITE_JPEG_QUALITY, 95])
            yazilan.append(i)
        elif m.any():
            onceki = d / y['dizin'] / f'{i}.jpg'
            if onceki.exists():  # temizle'nin yamasının üstünden geç (kalan harfler)
                b2 = cv2.imread(str(onceki))
                mn2 = b2.min(2).astype(np.int16); mx2 = b2.max(2).astype(np.int16)
                m2 = cv2.dilate(((mn2 > 115) & ((mx2 - mn2) < 60)).astype(np.uint8), np.ones((5, 5), np.uint8), iterations=2)
                b, m = b2, m2
            cv2.imwrite(str(d / y['dizin'] / f'{i}.jpg'), cv2.inpaint(b, m, 5, cv2.INPAINT_TELEA), [cv2.IMWRITE_JPEG_QUALITY, 95])
            yazilan.append(i)
    i += 1
y['kareler'] = sorted(set(y['kareler']) | set(yazilan)); y['metinli'] = len(y['kareler'])
y['yama_izi'] = iz([d / y['dizin']])
json.dump(y, open(d / 'yama.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('yama yazılan:', len(yazilan), yazilan)
