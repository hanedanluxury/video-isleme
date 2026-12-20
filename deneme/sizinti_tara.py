"""Müzik kanalına sızan konuşmayı ölçer: muzik.wav zarfının konusma.wav zarfıyla korelasyonu,
konuşma anı / sessiz an müzik oranı, ve muzik_ayir'daki yükseltme katsayısı."""
import sys, json, re, glob, os
import numpy as np, soundfile as sf
sys.stdout.reconfigure(encoding='utf-8')
ids = sys.argv[1:] or sorted(os.path.basename(p) for p in glob.glob('is/*') if os.path.exists(p + '/muzik.wav'))
print(f"{'id':22} {'kazanc':>7} {'korel':>6} {'oran':>5}  karar  not")
for i in ids:
    d = f'is/{i}'
    if not os.path.exists(d + '/muzik.wav'): print(f'{i:22} müzik dosyası yok'); continue
    try: notu = json.load(open(d + '/durum.json', encoding='utf-8'))['asamalar']['muzik_ayir'].get('not', '')
    except Exception: notu = ''
    g = re.findall(r'RMS ([\d.]+) → ([\d.]+)', notu)
    kaz = float(g[0][1]) / float(g[0][0]) if g else float('nan')
    m, sr = sf.read(d + '/muzik.wav'); k, _ = sf.read(d + '/konusma.wav')
    m = m.mean(1) if m.ndim > 1 else m; k = k.mean(1) if k.ndim > 1 else k
    n = min(len(m), len(k)); w = sr // 10; idx = np.arange(0, n - w, w)
    E = lambda x: np.sqrt(np.add.reduceat(x[:n] ** 2, idx) / w)
    em, ek = E(m), E(k)
    c = np.corrcoef(em, ek)[0, 1]
    sp = ek > np.percentile(ek, 60); o = em[sp].mean() / max(em[~sp].mean(), 1e-9)
    kar = 'KÖTÜ' if (c > 0.5 or o > 1.35) else ('şüphe' if (c > 0.3 or o > 1.15) else 'iyi')
    print(f'{i:22} {kaz:7.1f} {c:6.2f} {o:5.2f}  {kar:5}  {"müzik YOK" if "kullanılmayacak" in notu or "yok" in notu.split("(")[0] else ""}')
