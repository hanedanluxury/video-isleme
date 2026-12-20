"""Bitmiş reels'in SESİNİ değiştirir (görüntü aynen kopyalanır). Eski dosya Reels/eski-surum/'e taşınır.
  python -I deneme/reels_ses_degistir.py <id> <reels.mp4> muziksiz        → yalnız İspanyolca anlatım (müzikteki Türkçe sızıntı/cızırtı için)
  python -I deneme/reels_ses_degistir.py <id> <reels.mp4> kes <saniye>    → o saniyeden sonra sesi 0.3 sn'de söndür (anlatım bitince müzikte kalan Türkçe kuyruk)
"""
import sys, os, json, shutil, subprocess, tempfile
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from asamalar.ortak import zaman_esnet

sys.stdout.reconfigure(encoding='utf-8')
vid, reels, kip = sys.argv[1], sys.argv[2], sys.argv[3]
ISD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'is', vid)
tmp = tempfile.mkdtemp()
eski = os.path.join(tmp, 'eski.wav')
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', reels, '-vn', '-ac', '2', '-ar', '44100', eski], check=True)
a, sr = sf.read(eski, dtype='float32')

if kip == 'muziksiz':
    izp = os.path.join(ISD, 'es_ses_kurgu.wav')
    if os.path.exists(izp):
        x, sr2 = sf.read(izp, dtype='float32'); x = x.mean(1) if x.ndim > 1 else x
    else:  # eski kurgu (SURUM 3 öncesi): sesi kurgu.json'a göre yerleştir (kurgu.ses_izi_yaz ile aynı)
        k = json.load(open(os.path.join(ISD, 'kurgu.json'), encoding='utf-8'))
        y, sr2 = sf.read(os.path.join(ISD, k['ses']), dtype='float32'); y = y.mean(1) if y.ndim > 1 else y
        x = np.zeros(int(round(k['sure'] * sr2)) + 1, np.float32); ke = int(0.006 * sr2); yu = np.linspace(0, 1, ke, dtype=np.float32)
        for c in k['cumleler']:
            p = zaman_esnet(y[int(round(c['kaynakBas'] * sr2)):int(round(c['kaynakSon'] * sr2))], c['hiz'], sr2)
            if len(p) > 2 * ke: p[:ke] *= yu; p[-ke:] *= yu[::-1]
            b = int(round(c['bas'] * sr2)); p = p[:max(0, len(x) - b)]; x[b:b + len(p)] += p
    if sr2 != sr:
        import scipy.signal as ss; x = ss.resample_poly(x, sr, sr2).astype(np.float32)
    n = len(a); x = np.pad(x, (0, max(0, n - len(x))))[:n]
    # anlatımın olduğu yerlerde eski sesle aynı yükseklik
    w = sr // 10; idx = np.arange(0, n - w, w)
    ex = np.sqrt(np.add.reduceat(x ** 2, idx) / w); ea = np.sqrt(np.add.reduceat(a.mean(1) ** 2, idx) / w)
    m = ex > np.percentile(ex, 50)
    g = float(np.median(ea[m] / np.maximum(ex[m], 1e-6)))
    yeni = np.clip(np.stack([x * g] * 2, 1), -0.99, 0.99)
    print(f'müziksiz · kazanç {g:.2f}')
elif kip == 'kes':
    t = float(sys.argv[4]); b = int(t * sr); f = int(0.3 * sr)
    yeni = a.copy(); yeni[b:b + f] *= np.linspace(1, 0, len(yeni[b:b + f]), dtype=np.float32)[:, None]; yeni[b + f:] = 0
    print(f'{t} sn sonrası söndürüldü')
else:
    sys.exit('kip: muziksiz | kes <sn>')

yw = os.path.join(tmp, 'yeni.wav'); sf.write(yw, yeni, sr)
arsiv = os.path.join(os.path.dirname(reels), 'eski-surum'); os.makedirs(arsiv, exist_ok=True)
hedef = os.path.join(arsiv, os.path.basename(reels))
if not os.path.exists(hedef): shutil.copy2(reels, hedef)
gecici = os.path.join(tmp, 'out.mp4')
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', hedef, '-i', yw, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k',
                '-shortest', '-movflags', '+faststart', gecici], check=True)
shutil.move(gecici, reels); shutil.rmtree(tmp, ignore_errors=True)
print('yazıldı:', reels, '· eski:', hedef)
