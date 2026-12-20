"""Belirli kare aralığında yamaları bandın tamamında (satır sınırı olmadan) aralık-sabit yazı maskesiyle yeniden üretir."""
import sys, json, cv2, numpy as np
sys.path.insert(0, '.')
from asamalar.temizle import yazi_maskesi, _harf_boyu
from asamalar.ortak import iz
from pathlib import Path
vid_id, t1, t2 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
ust = int(sys.argv[4]) if len(sys.argv) > 4 else None   # bant içinde bu mutlak y'den aşağısı
d = Path('is') / vid_id
bant = json.load(open(d / 'bant.json', encoding='utf-8'))['bant']
x1, y1, x2, y2 = bant
cap = cv2.VideoCapture(str(d / 'kaynak' / 'video.mp4')); fps = cap.get(5)
k1, k2 = round(t1 * fps), round(t2 * fps)
kareler = {}; i = 0
while True:
    ok, k = cap.read()
    if not ok or i >= k2: break
    if i >= k1: kareler[i] = k[y1:y2, x1:x2].copy()
    i += 1
say = sum(yazi_maskesi(b).astype(np.uint16) for b in kareler.values())
sabit = ((say >= len(kareler) * 0.5).astype(np.uint8) * 255)
sabit = _harf_boyu(sabit, round(1920 * 0.03))
if ust is not None: sabit[:max(0, ust - y1)] = 0
m = cv2.dilate(sabit, np.ones((5, 5), np.uint8), iterations=3)
print('kareler', k1, k2, 'maske piksel', int((sabit > 0).sum()))
cv2.imwrite(str(Path(sys.argv[0]).parent / f'{vid_id}_maske.png'), m)
for j, b in kareler.items():
    cv2.imwrite(str(d / 'yama' / f'{j}.jpg'), cv2.inpaint(b, m, 5, cv2.INPAINT_TELEA), [cv2.IMWRITE_JPEG_QUALITY, 92])
y = json.load(open(d / 'yama.json', encoding='utf-8'))
ek = sorted(set(y['kareler']) | set(kareler)); y['kareler'] = ek; y['metinli'] = len(ek)
y['yama_izi'] = iz([d / 'yama'])
json.dump(y, open(d / 'yama.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('yama_izi', y['yama_izi'])
