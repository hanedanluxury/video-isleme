"""Altyazı bandında kalan (krem/soluk/yarı saydam) yazıyı beyaz top-hat ile bulur ve inpaint eder.
  python -I deneme/tophat_yama.py <id> tara <video.mp4>            -> bantta top-hat piksel sayısı yüksek kareleri listeler
  python -I deneme/tophat_yama.py <id> yaz <kare,a-b,...>          -> o karelerin yamasını KAYNAKTAN top-hat+inpaint ile yeniden yazar
(k-tavuk-yumurta, 2026-12-14: temizle'nin 'mn>200 beyaz' maskesi krem renkli yazıyı ve geçiş karelerini kaçırdı)"""
import sys, json, cv2, numpy as np
from pathlib import Path
sys.path.insert(0, '.')
from asamalar.ortak import iz
sys.stdout.reconfigure(encoding='utf-8')
vid, kip = sys.argv[1], sys.argv[2]; d = Path('is') / vid
x1, y1, x2, y2 = json.load(open(d / 'bant.json', encoding='utf-8'))['bant']
P = 10
ESIK = int(next((a.split("=")[1] for a in sys.argv if a.startswith("--esik=")), 28))
EL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
def maske(b):
    th = cv2.morphologyEx(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), cv2.MORPH_TOPHAT, EL)
    return (th > ESIK).astype(np.uint8)
if kip == 'tara':
    cap = cv2.VideoCapture(sys.argv[3]); i = 0; s = []
    while True:
        ok, k = cap.read()
        if not ok: break
        m = maske(k[y1:y2, x1:x2])
        # yazı: yatayda yoğun -> satır başına top-hat pikseli; en yoğun 2 satır grubunun toplamı
        s.append(int(m.sum())); i += 1
    s = np.array(s); med = np.median(s)
    print('ortanca', med, 'yüksek (>2x ortanca+80):', [(i, int(v)) for i, v in enumerate(s) if v > 2 * med + 80])
else:
    hedef = set()
    for r in sys.argv[3].split(','):
        a, _, b = r.partition('-'); hedef.update(range(int(a), int(b or a) + 1))
    y = json.load(open(d / 'yama.json', encoding='utf-8'))
    cap = cv2.VideoCapture(str(d / 'kaynak' / 'video.mp4')); i = 0; yaz = []
    H, W = int(cap.get(4)), int(cap.get(3))
    while True:
        ok, k = cap.read()
        if not ok: break
        if i in hedef:
            a1, b1, a2, b2 = max(0, x1 - P), max(0, y1 - P), min(W, x2 + P), min(H, y2 + P)
            b = k[b1:b2, a1:a2]
            m = cv2.dilate(maske(b), np.ones((3, 3), np.uint8), iterations=2)
            r = cv2.inpaint(b, m, 5, cv2.INPAINT_TELEA)
            cv2.imwrite(str(d / y['dizin'] / f'{i}.jpg'), r[y1 - b1:y2 - b1, x1 - a1:x2 - a1], [cv2.IMWRITE_JPEG_QUALITY, 95])
            yaz.append(i)
        i += 1
    y['kareler'] = sorted(set(y['kareler']) | set(yaz)); y['metinli'] = len(y['kareler']); y['yama_izi'] = iz([d / y['dizin']])
    json.dump(y, open(d / 'yama.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('yazılan', len(yaz))
