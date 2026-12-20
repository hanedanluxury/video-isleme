"""la-prueba-en-tus-ojos reels: 24.3-26.5 sn'deki görüntüye gömülü Türkçe '1 MİLYON 200 BİN' yazısını siler, yerine İspanyolcasını yazar.
Kullanım: python -I deneme/lp_yazi_cevir.py <giris.mp4> <cikis.mp4> [--test=<kare> <png>]"""
import cv2, numpy as np, sys, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter
BAS, SON = 728, 793          # kare aralığı (30 fps)
X1, Y1, X2, Y2 = 240, 420, 820, 690
FONT = "C:/Windows/Fonts/georgiab.ttf"

def isle(f):
    b = f[Y1:Y2, X1:X2]
    g = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    m = (g < 125).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((9, 9), np.uint8))
    f[Y1:Y2, X1:X2] = cv2.inpaint(b, m, 9, cv2.INPAINT_TELEA)
    im = Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    ft = ImageFont.truetype(FONT, 92)
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(gl)
    for y, t in ((455, "1 MILLÓN"), (575, "200 MIL")):
        w = d.textlength(t, font=ft); x = 528 - w / 2
        d.text((x + 4, y + 5), t, font=ft, fill=(60, 35, 20, 150))
    gl = gl.filter(ImageFilter.GaussianBlur(3))
    d = ImageDraw.Draw(gl)
    for y, t in ((455, "1 MILLÓN"), (575, "200 MIL")):
        w = d.textlength(t, font=ft); x = 528 - w / 2
        d.text((x, y), t, font=ft, fill=(92, 58, 28, 255))
    im = Image.alpha_composite(im.convert("RGBA"), gl).convert("RGB")
    return cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)

gir, cik = sys.argv[1], sys.argv[2]
cap = cv2.VideoCapture(gir)
if cik.startswith("--test="):
    k = int(cik[7:]); cap.set(cv2.CAP_PROP_POS_FRAMES, k); ok, f = cap.read(); cv2.imwrite(sys.argv[3], isle(f)); sys.exit()
W, H = int(cap.get(3)), int(cap.get(4))
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                      "-i", gir, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                      "-c:a", "copy", "-movflags", "+faststart", cik], stdin=subprocess.PIPE)
i = 0
while True:
    ok, f = cap.read()
    if not ok: break
    if BAS <= i <= SON: f = isle(f)
    p.stdin.write(f.tobytes()); i += 1
p.stdin.close(); p.wait(); print("kare", i)
