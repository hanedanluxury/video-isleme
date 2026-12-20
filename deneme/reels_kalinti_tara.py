"""Reels'te sahne geçişlerindeki 1-3 karede kalan Türkçe altyazı kalıntısını bulur ve (isteğe bağlı) düzeltir.

Yöntem: altyazının altındaki bantta (y 1570-1790) beyaz-gri (doygunluğu düşük, açık) piksel sayısı; çevresindeki
±8 karenin ortancasından belirgin sıçrayan kareler = kalıntı. Düzeltme: o karelerin bandı en yakın temiz karenin
bandıyla değiştirilir (görüntünün geri kalanı ve ses aynen kalır; orijinal Reels/eski-surum'a kopyalanır).

Kullanım:
  python -I deneme/reels_kalinti_tara.py <reels.mp4> [...]           -> yalnız tara
  python -I deneme/reels_kalinti_tara.py <reels.mp4> --yaz [--bas=N] -> düzelt; --bas=N: ilk N kare N. kareyle değişir
  --sayfa=<png>  şüpheli karelerin bandından temas sayfası
"""
import sys, subprocess, json, shutil, os
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')
W, H = 1080, 1920
Y1, Y2, X1, X2 = 1570, 1790, 90, 990
PEN = 8


def kareler(yol):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', yol, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.wait()


def beyazlik(bant):
    a = bant.astype(np.int16)
    mn, mx = a.min(2), a.max(2)
    return int(np.count_nonzero((mn > 140) & (mx - mn < 45)))


def tara(yol):
    s = np.array([beyazlik(k[Y1:Y2, X1:X2]) for k in kareler(yol)])
    n = len(s)
    fps = eval(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries',
                                        'stream=r_frame_rate', '-of', 'csv=p=0', yol], text=True).strip())
    son = n - int(4.6 * fps)  # kapanış kartı (telefon) dışarıda
    supheli = []
    for i in range(son):
        a, b = max(0, i - PEN), min(n, i + PEN + 1)
        komsu = np.concatenate([s[a:i], s[i + 1:b]])
        taban = np.median(komsu)
        if s[i] > 2 * taban + 50:
            supheli.append(i)
    return s, supheli


def genislet(supheli, n):
    bozuk = set()
    for i in supheli:
        bozuk.update({i - 1, i, i + 1})
    return sorted(i for i in bozuk if 0 <= i < n)


def duzelt(yol, bozuk, bas):
    eski = os.path.join(os.path.dirname(yol), 'eski-surum', os.path.basename(yol))
    os.makedirs(os.path.dirname(eski), exist_ok=True)
    if not os.path.exists(eski):
        shutil.copy2(yol, eski)
    kaynak = eski  # her zaman orijinalden üret
    n = int(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v', '-count_packets',
                                     '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', kaynak],
                                    text=True).strip())
    bset = set(bozuk)
    temiz = [i for i in range(n) if i not in bset and i >= bas]
    eslem = {i: min(temiz, key=lambda t: (abs(t - i), t < i)) for i in bozuk}
    gerek = set(eslem.values()) | ({bas} if bas else set())
    onb = {}
    for i, k in enumerate(kareler(kaynak)):
        if i in gerek:
            onb[i] = k.copy()
    fps = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries',
                                   'stream=r_frame_rate', '-of', 'csv=p=0', kaynak], text=True).strip()
    gecici = yol + '.tmp.mp4'
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                            '-r', fps, '-i', '-', '-i', kaynak, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264',
                            '-crf', '19', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'copy',
                            '-movflags', '+faststart', gecici], stdin=subprocess.PIPE)
    for i, k in enumerate(kareler(kaynak)):
        if bas and i < bas:
            k = onb[bas]
        elif i in eslem:
            k = k.copy()
            k[Y1:Y2, X1:X2] = onb[eslem[i]][Y1:Y2, X1:X2]
        enc.stdin.write(k.tobytes())
    enc.stdin.close()
    enc.wait()
    if enc.returncode != 0:
        raise SystemExit('ffmpeg hata')
    shutil.copyfile(gecici, yol)  # hedef açık olabilir (rename olmaz)
    os.remove(gecici)


def sayfa(yol, kareler_, cikti):
    if not kareler_:
        return
    k = kareler_[:24]
    sel = '+'.join(f'eq(n\\,{i})' for i in k)
    sat = (len(k) + 3) // 4
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', yol, '-vf',
                    f"select='{sel}',crop={X2 - X1}:{Y2 - Y1}:{X1}:{Y1},scale=450:-1,tile=4x{sat}",
                    '-frames:v', '1', cikti], check=True)


def main():
    yaz = '--yaz' in sys.argv
    bas = 0
    sayfa_yol = None
    yollar = []
    for a in sys.argv[1:]:
        if a.startswith('--bas='):
            bas = int(a[6:])
        elif a.startswith('--sayfa='):
            sayfa_yol = a[8:]
        elif not a.startswith('--'):
            yollar.append(a)
    for yol in yollar:
        tara_yol = yol
        eski = os.path.join(os.path.dirname(yol), 'eski-surum', os.path.basename(yol))
        s, sup = tara(tara_yol)
        print(json.dumps({'dosya': os.path.basename(yol), 'kare': len(s),
                          'supheli': [(i, int(s[i])) for i in sup]}, ensure_ascii=False), flush=True)
        if sayfa_yol:
            sayfa(yol, sup, sayfa_yol)
        if yaz and (sup or bas):
            bozuk = genislet(sup, len(s))
            duzelt(yol, bozuk, bas)
            s2, sup2 = tara(yol)
            print(json.dumps({'duzeltildi': os.path.basename(yol), 'bant_degisen': bozuk, 'bas': bas,
                              'kalan_supheli': [(i, int(s2[i])) for i in sup2]}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
