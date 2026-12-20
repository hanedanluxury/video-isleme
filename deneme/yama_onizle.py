"""Kaynak kareye yamayı uygulayıp birkaç kareyi yan yana koyar: python -I deneme/yama_onizle.py <id> <cikti.jpg> [kare...]"""
import json, sys
from pathlib import Path
import cv2, numpy as np
vid, out = sys.argv[1], sys.argv[2]
d = Path('is') / vid
x1, y1, x2, y2 = json.load(open(d / 'bant.json', encoding='utf-8'))['bant']
cap = cv2.VideoCapture(str(d / 'kaynak' / 'video.mp4'))
n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
kareler = [int(a) for a in sys.argv[3:]] or [int(n * f) for f in (0.1, 0.3, 0.5, 0.7, 0.9)]
res = []
for k in kareler:
    cap.set(cv2.CAP_PROP_POS_FRAMES, k); ok, f = cap.read()
    y = d / 'yama' / f'{k}.jpg'
    if y.exists(): f[y1:y2, x1:x2] = cv2.imread(str(y))
    cv2.rectangle(f, (x1, y1), (x2 - 1, y2 - 1), (0, 0, 255), 2)
    res.append(cv2.resize(f[max(0, y1 - 300):min(f.shape[0], y2 + 150)], None, fx=0.35, fy=0.35))
cv2.imwrite(out, np.hstack(res))
