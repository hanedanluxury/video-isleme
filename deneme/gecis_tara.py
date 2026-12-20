"""Temiz videoda (altyazısız) bant içinde 1-2 karelik yazı parlamalarını bulur (aralık geçişlerinde silinmemiş harfler).
python -I deneme/gecis_tara.py <id> [esik]"""
import sys, json, cv2, numpy as np
sys.path.insert(0, '.')
from asamalar.temizle import yazi_maskesi
vid = sys.argv[1]; esik = int(sys.argv[2]) if len(sys.argv) > 2 else 15
b = json.load(open(f'is/{vid}/bant.json', encoding='utf-8'))['bant']; x1, y1, x2, y2 = b
c = cv2.VideoCapture(f'reels/{vid}/temiz.mp4'); n = []; ms = []
while True:
    ok, k = c.read()
    if not ok: break
    m = yazi_maskesi(k[y1:y2, x1:x2]) > 0; ms.append(m)
N = len(ms); sup = []
for i in range(N):
    # komşu (±3 içinde, kendisi ve ±1 hariç değil) kareler arasında en az ortak yazıya sahip olanla kıyas
    yeni = ms[i].copy()
    for j in (i - 3, i + 3):
        if 0 <= j < N: yeni &= ~ms[j]
    s = int(yeni.sum())
    if s > esik: sup.append((i, s))
print(N, 'kare;', 'şüpheli:', sup)
