"""Koyu/düz zemin üstünde RENKLİ (turuncu vb.) altyazı kelimeleri için yama: bantta parlak her pikseli sil.

  python -I deneme/yama_renkli.py <id> [esik]
Bandın tamamı, bütün kareler. temizle yalnız beyaz yazıyı tanıdığı için turuncu vurgulu kelimeler kalıyordu (k-aycicegi).
Yalnız bant zemini koyu ve düzse kullan (resim üstünde altyazı varsa resmi de siler).
"""
import json, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, '.')
from asamalar.ortak import iz

vid = sys.argv[1]; esik = int(sys.argv[2]) if len(sys.argv) > 2 else 70
d = Path('is') / vid
x1, y1, x2, y2 = json.load(open(d / 'bant.json', encoding='utf-8'))['bant']
(d / 'yama').mkdir(exist_ok=True)
cap = cv2.VideoCapture(str(d / 'kaynak' / 'video.mp4'))
i = 0; kareler = []
while True:
    ok, k = cap.read()
    if not ok: break
    b = k[y1:y2, x1:x2]
    m = (b.max(axis=2) > esik).astype(np.uint8) * 255
    if m.any():
        m = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=2)
        cv2.imwrite(str(d / 'yama' / f'{i}.jpg'), cv2.inpaint(b, m, 4, cv2.INPAINT_TELEA), [cv2.IMWRITE_JPEG_QUALITY, 92])
        kareler.append(i)
    elif (d / 'yama' / f'{i}.jpg').exists():
        (d / 'yama' / f'{i}.jpg').unlink()
    i += 1
y = json.load(open(d / 'yama.json', encoding='utf-8'))
y['kareler'] = kareler; y['metinli'] = len(kareler); y['yontem'] = f'renkli esik {esik}'
y['yama_izi'] = iz([d / 'yama'])
json.dump(y, open(d / 'yama.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(i, 'kare,', len(kareler), 'yamalı · yama_izi', y['yama_izi'])
