"""Beyaz harf + kalın SİYAH kenarlı altyazıyı (beyaz gömlek üstünde, GV5vjo777D4) aralık-sabit maskeyle yeniden yamalar.
  python -I deneme/kenar_yama.py <id> [--genis=N] [--zaman=0-20,31-35]
Maske: beyaz harf (temizle.yazi_maskesi) + harfin N px yakınındaki koyu (mx<110) pikseller; her altyazı aralığında karelerin
%50'sinde varsa sabit sayılır (hareketli el/mikrofon kenarı dışarıda kalır). yama.json yama_izi güncellenir.
(2026-12-14: eski elle düzeltme kayıptı, temizle siyah kenarı silemeyip koyu leke + okunur parça bırakıyordu)"""
import sys, json, cv2, numpy as np
from pathlib import Path
sys.path.insert(0, '.')
from asamalar.temizle import yazi_maskesi
from asamalar.ortak import iz
vid = sys.argv[1]; d = Path('is') / vid
N = int(next((a.split('=')[1] for a in sys.argv if a.startswith('--genis=')), 6))
x1, y1, x2, y2 = (b := json.load(open(d / 'bant.json', encoding='utf-8')))['bant']
ar = b['araliklar']
# --zaman=0-20,31-35 : yalnız bu saniye aralıklarıyla kesişen altyazı aralıkları
Z = next((a.split('=')[1] for a in sys.argv if a.startswith('--zaman=')), None)
if Z:
    zl = [tuple(map(float, r.split('-'))) for r in Z.split(',')]
    ar = [a for a in ar if any(a['bas'] < z2 and a['son'] > z1 for z1, z2 in zl)]
cap = cv2.VideoCapture(str(d / 'kaynak' / 'video.mp4')); fps = cap.get(5)
kareler = []
while True:
    ok, k = cap.read()
    if not ok: break
    kareler.append(k[y1:y2, x1:x2].copy())
def tek(bb):
    w = yazi_maskesi(bb)
    yakin = cv2.dilate(w, np.ones((2 * N + 1, 2 * N + 1), np.uint8)) > 0
    koyu = bb.max(axis=2) < 110
    return (w > 0) | (koyu & yakin)
y = json.load(open(d / 'yama.json', encoding='utf-8')); yd = d / y['dizin']
yazilan = []
for a in ar:
    k1, k2 = round(a['bas'] * fps), min(len(kareler), round(a['son'] * fps) + 1)
    if k2 <= k1: continue
    say = sum(tek(kareler[j]).astype(np.uint16) for j in range(k1, k2))
    sabit = (say >= (k2 - k1) * 0.5).astype(np.uint8)
    # tek başına küçük kırıntıları at, harf kümelerini birleştir
    sabit = cv2.morphologyEx(sabit, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    m = cv2.dilate(sabit, np.ones((5, 5), np.uint8), iterations=2) * 255
    for j in range(k1, k2):
        cv2.imwrite(str(yd / f'{j}.jpg'), cv2.inpaint(kareler[j], m, 7, cv2.INPAINT_TELEA), [cv2.IMWRITE_JPEG_QUALITY, 92])
        yazilan.append(j)
y['kareler'] = sorted(set(y['kareler']) | set(yazilan)); y['metinli'] = len(y['kareler']); y['yama_izi'] = iz([yd])
json.dump(y, open(d / 'yama.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('yazılan', len(yazilan), 'yama_izi', y['yama_izi'])
