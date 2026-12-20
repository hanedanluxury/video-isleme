"""Reels'te bozuk kare dizilerini (geçiş/parlama karesinde Türkçe gölge, yama dikdörtgeni, kapak dışı başlık) önceki temiz kareyle değiştirir.
Kullanım: python -I deneme/kare_kopya.py <reels.mp4> a-b:kaynak [a-b:~ ...]   (a-b:~ = a-1 ile b+1 arasında yumuşak geçiş; a-b:| = ilk yarı a-1, ikinci yarı b+1 — altyazı değişiyorsa çift yazı olmasın)
Her zaman eski-surum/<ad>_onceki.mp4'ten (ilk hâl) işler: komutu tüm kurallarla yeniden ver.
Asıl dosyanın ilk hâli Reels/eski-surum/<ad>_onceki.mp4 olarak saklanır (varsa üstüne yazılmaz). Ses kopyalanır, görüntü crf 18."""
import cv2, sys, os, shutil, subprocess
yol = sys.argv[1]; kurallar = {}
for a in sys.argv[2:]:
    ar, k = a.split(':'); b, s = (ar.split('-') + [ar])[:2]; b, s = int(b), int(s)
    for i in range(b, s + 1):
        kurallar[i] = ('~', b - 1, s + 1, (i - b + 1) / (s - b + 2)) if k == '~' else (b - 1 if i - b < (s - b + 1) / 2 else s + 1) if k == '|' else int(k)
d = os.path.dirname(yol); ad = os.path.basename(yol)
yedek = os.path.join(d, 'eski-surum', ad.replace('.mp4', '_onceki.mp4'))
if not os.path.exists(yedek): shutil.copyfile(yol, yedek)
cap = cv2.VideoCapture(yedek); fps = cap.get(cv2.CAP_PROP_FPS); W, H = int(cap.get(3)), int(cap.get(4))
gecici = yol.replace('.mp4', '.yeni.mp4')
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                      "-i", yedek, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                      "-c:a", "copy", "-movflags", "+faststart", gecici], stdin=subprocess.PIPE)
sakli = {}; gerek = set()
for r in kurallar.values(): gerek |= {r[1], r[2]} if isinstance(r, tuple) else {r}
on = cv2.VideoCapture(yedek)
for g in sorted(gerek):
    on.set(cv2.CAP_PROP_POS_FRAMES, g); ok, fr = on.read(); sakli[g] = fr
i = 0
while True:
    ok, f = cap.read()
    if not ok: break
    r = kurallar.get(i)
    if isinstance(r, tuple): f = cv2.addWeighted(sakli[r[1]], 1 - r[3], sakli[r[2]], r[3], 0)
    elif r is not None: f = sakli[r]
    p.stdin.write(f.tobytes()); i += 1
p.stdin.close(); p.wait()
shutil.copyfile(gecici, yol); os.remove(gecici); print(ad, 'kare', i, 'degisen', len(kurallar))
