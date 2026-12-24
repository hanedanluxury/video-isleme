"""Sahne geçişlerinde 1-2 karelik silinmemiş harf parlamalarını yama/ üzerinde bulur, komşu (geçiş dışı) karenin yamasıyla değiştirir.
python -I deneme/gecis_duzelt.py <id> [--yaz] [--kesme=0] [--ek=a-b,...]     (--yaz yoksa yalnız listeler)
Bulma (yalnız sahne kesmelerinde): yama karesindeki yazı maskesinden ±3 karedeki maskeler çıkarılır; kalan > ESIK ve iki yanı (a-1, b+1) < kalan/3 olan 1-2 karelik dizi.
Düzeltme: her parlayan kare, görüntüce en yakın komşusunun (a-1 ya da b+1) yamasını alır; yama_izi güncellenir → calistir --id (montaj yeniden)."""
import sys, json, shutil, cv2, numpy as np
from pathlib import Path
sys.path.insert(0, '.')
from asamalar.temizle import yazi_maskesi
from asamalar.ortak import iz
ESIK = 120
KESME = float(next((a.split('=')[1] for a in sys.argv if a.startswith('--kesme=')), 0))  # a-1 ile b+1 arası ortalama fark: sahne kesmesi
vid = sys.argv[1]; d = Path('is') / vid
y = json.load(open(d / 'yama.json', encoding='utf-8'))
kl = sorted(y['kareler']); ks = set(kl)
img = {i: cv2.imread(str(d / y['dizin'] / f'{i}.jpg')) for i in kl}
ms = {i: yazi_maskesi(im) > 0 for i, im in img.items() if im is not None}
def kalan(i):
    m = ms[i].copy()
    for j in (i - 3, i + 3):
        if j in ms: m &= ~ms[j]
    return int(m.sum())
s = {i: kalan(i) for i in ms}
duz = []; i = 0; L = max(ms) if ms else 0
while i <= L:
    if s.get(i, 0) > ESIK:
        b = i + 1 if s.get(i + 1, 0) > ESIK else i
        tepe = max(s[i], s.get(b, 0))
        kesme = float(np.abs(img[i - 1].astype(int) - img[b + 1].astype(int)).mean()) if (i - 1) in img and (b + 1) in img else 0
        if s.get(i - 1, 0) < tepe / 3 and s.get(b + 1, 0) < tepe / 3 and kesme > KESME:
            for k in range(i, b + 1):
                fark = {n: float(np.abs(img[k].astype(int) - img[n].astype(int)).mean()) for n in (i - 1, b + 1)}
                duz.append((k, min(fark, key=fark.get), s[k]))
        i = b + 1
    else:
        i += 1
for ek in (a.split('=')[1] for a in sys.argv if a.startswith('--ek=')):   # elle: --ek=3216-3217,500-500
    for r in ek.split(','):
        i, b = map(int, r.split('-'))
        for k in range(i, b + 1):
            if k not in [x[0] for x in duz]:
                fark = {n: float(np.abs(img[k].astype(int) - img[n].astype(int)).mean()) for n in (i - 1, b + 1)}
                duz.append((k, min(fark, key=fark.get), s.get(k, 0)))
print(vid, 'parlama:', [(k, n, v) for k, n, v in duz])
if '--yaz' in sys.argv and duz:
    for k, n, _ in duz:
        shutil.copyfile(d / y['dizin'] / f'{n}.jpg', d / y['dizin'] / f'{k}.jpg')
    y['yama_izi'] = iz([d / y['dizin']])
    # yama_izi yalnız ad+boyuta bakar: kopyalanan kare aynı boyutta olabilir → montaj "değişmedi" sanmasın (2026-12-24, h3il)
    y.setdefault('gecis_duzeltmeleri', []).append({'zaman': __import__('time').strftime('%Y-%m-%d %H:%M:%S'),
                                                   'kareler': [[k, n] for k, n, _ in duz]})
    json.dump(y, open(d / 'yama.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('yazıldı, yama_izi', y['yama_izi'])
